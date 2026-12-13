"""Topics: the model's free-form labels folded into a few themes, in one call.

Extraction labels every decision, commitment and question with a short topic
("pricing", "price", "billing plans"). One call maps those labels to at most
MAX_THEMES themes. The mapping is cached by the labels it saw, and without a
model (or if the call fails) each label is its own theme.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from sovittu.files import load_json, write_private
from sovittu.pipeline.model import Model, ModelError

PROMPT_VERSION = "1"
MAX_THEMES = 8
MAX_LABELS = 600  # the rest fall under "other", as do labels the model leaves out

SYSTEM = f"""You get the topic labels a team's decisions and questions were tagged
with, one per line with how often it was used: <count> <label>

Group them into at most {MAX_THEMES} themes, the areas the team's year was about.
Each theme has a name of one or two lowercase words naming a general area of a
business ("pricing", "hiring", "infrastructure", "roadmap", "customers"). A name
never names a person, customer, partner, product codename or repository. Every
label goes in exactly one theme."""

SCHEMA = {
    "type": "object",
    "properties": {
        "themes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"name": {"type": "string"}, "labels": {"type": "array", "items": {"type": "string"}}},
                "required": ["name", "labels"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["themes"],
    "additionalProperties": False,
}


def _norm(s: str) -> str:
    return " ".join(str(s or "").casefold().split())[:40]


def themes(candidates: list[dict], model: Model | None, cache: Path) -> dict[str, str]:
    """label → theme for every label in `candidates`, saved to topics.json."""
    counts = Counter(_norm(c.get("topic")) for c in candidates)
    counts.pop("", None)
    labels = [k for k, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    mapping = {k: k for k in labels}
    if model is not None and labels:
        sent = labels[:MAX_LABELS]
        text = "\n".join(f"{counts[k]} {k}" for k in sent)
        key = hashlib.sha256(f"{PROMPT_VERSION}\0{model.name}\0{text}".encode()).hexdigest()
        store_path = cache / "topics-calls.json"
        store = load_json(store_path, {})
        got = store.get(key)
        if got is None:
            try:
                got = model.complete_json(SYSTEM, text, SCHEMA, max_tokens=8000).get("themes")
            except ModelError as e:
                if e.fatal:
                    raise
                got = None
            if isinstance(got, list):
                store[key] = got
                write_private(store_path, json.dumps(store, ensure_ascii=False))
        if isinstance(got, list):
            placed: dict[str, str] = {}
            names: list[str] = []
            for t in got:
                if not isinstance(t, dict):
                    continue
                name = _norm(t.get("name").replace(",", " ") if isinstance(t.get("name"), str) else "")
                if not name:
                    continue
                if name not in names:
                    names.append(name)
                for lb in t.get("labels") if isinstance(t.get("labels"), list) else []:
                    lb = _norm(lb)
                    if lb in mapping and lb not in placed:
                        placed[lb] = name
            keep = set(names[:MAX_THEMES])
            for lb in labels:  # left out, or past the limit: "other"
                mapping[lb] = placed[lb] if placed.get(lb) in keep else "other"
    write_private(cache / "topics.json", json.dumps(mapping, ensure_ascii=False))
    return mapping


def load(cache: Path) -> dict[str, str]:
    return load_json(cache / "topics.json", {})


def of(candidates: list[dict], mapping: dict[str, str]) -> str:
    """A cluster's theme: the one most of its mentions carry ("" if none)."""
    votes = Counter(mapping.get(_norm(c.get("topic")), _norm(c.get("topic"))) for c in candidates)
    votes.pop("", None)
    if not votes:
        return ""
    best = max(votes.values())
    return min(k for k, n in votes.items() if n == best)

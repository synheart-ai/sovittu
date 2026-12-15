"""The first stages of `sovittu audit`: filter, pseudonymize, group into units.

The result is written to `<home>/cache/units.jsonl`, one unit per line, holding
only pseudonymized text. That file is exactly what the extraction step will send
to a model, so `--dry-run` can show it before anything is sent. The leak check
then reads it back (see leaks.py).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from sovittu.inputs import emoji as emoji_mod
from sovittu.inputs import ocr
from sovittu.inputs.channels import SelectionError, expand
from sovittu.inputs.export import Channel, ExportError, SlackExport
from sovittu.inputs.units import Unit, group
from sovittu.privacy import leaks
from sovittu.privacy.pseudonyms import Pseudonymizer, load_extra_names, load_key

_MENTION = re.compile(r"<@([UW][A-Z0-9]+)")
# Characters per token of what is sent: chat lines with ids, URLs and a JSON schema
# are denser than prose (English prose is about 4). 2.2 is what a full audit of a
# GitHub, Linear and Slack workspace measured, cached reads counted; the range covers
# text that tokenizes better or worse.
CHARS_PER_TOKEN = 2.2
CHARS_PER_TOKEN_RANGE = (3.0, 2.0)  # (fewest tokens, most tokens) for the same characters


@dataclass
class ChannelSummary:
    name: str
    private: bool
    messages: int
    units: int


@dataclass
class Prepared:
    since: date
    until: date
    channels: list[ChannelSummary] = field(default_factory=list)
    people: int = 0  # everyone in the workspace list (all get pseudonyms)
    people_here: int = 0  # people who wrote or were mentioned in the chosen messages
    images: int = 0  # images stored in the zip for these messages
    images_read: int = 0  # images whose text was read locally
    units: int = 0
    messages: int = 0
    chars: int = 0
    units_path: Path | None = None
    leaks: leaks.LeakReport | None = None
    org_accounts: list[str] = field(default_factory=list)  # named after the organization: not a person's name


def select_channels(export: SlackExport, wanted: list[str], exclude: list[str]) -> list[Channel]:
    """The channels to read, in the order given: names, `all`, or globs like `eng-*`."""
    try:
        names = expand(wanted, exclude, {n: c.archived for n, c in export.channels.items()})
    except SelectionError as e:
        raise ExportError(str(e)) from e
    return [export.channels[n] for n in names]


def _account_label(export: SlackExport, uid: str) -> str:
    """How an account is shown on your screen: its name, or its login."""
    u = export.users.get(uid)
    if u is not None:
        return u.real_name or u.display_name or u.handle or uid
    return min(export.handles.get(uid) or {uid})


def prepare(
    export: SlackExport,
    channels: list[Channel],
    since: date,
    until: date,
    home: Path,
    read_images: bool = True,
    emoji_table: dict[str, str] | None = None,
    name: str = "",
) -> Prepared:
    emoji_table = emoji_table if emoji_table is not None else emoji_mod.table(home)
    if until < since:
        raise ExportError(f"--until {until} is before --since {since}")
    # Read everything first: names met in messages (guests, renamed people) must be
    # known before the first line of text is rewritten.
    read = [(ch, export.messages(ch, since, until)) for ch in channels]
    image_ids = list(dict.fromkeys(f for _, msgs in read for m in msgs for f in m.images if export.has_image(f)))
    texts = _read_images(export, image_ids, private_dir(home / "cache") / "ocr") if read_images else {}
    for _, msgs in read:
        for m in msgs:
            extra = [texts[f] for f in m.images if f in texts]
            if extra:  # the image's text is rewritten and leak-checked like the rest
                m.text += " " + " ".join(f"[text in image: {t}]" for t in extra)
    pseudo = Pseudonymizer(
        load_key(home),
        export.users,
        aliases=export.aliases,
        handles=export.handles,
        extra_ids=export.unknown_authors,
        extra_names=load_extra_names(home),
        org_words=export.org_words,
        org_evidence=export.org_evidence,
        org_name=name,
    )
    cache = private_dir(home / "cache")
    here = set()
    for _, msgs in read:
        for m in msgs:
            if m.user_id and not m.is_bot:
                here.add(m.user_id)
            here.update(_MENTION.findall(m.text))
    out = Prepared(
        since=since,
        until=until,
        people=pseudo.people + len(export.unknown_authors),
        people_here=len(here),
        org_accounts=sorted(_account_label(export, uid) for uid in pseudo.org_accounts),
        units_path=cache / "units.jsonl",
        images=len(image_ids),
        images_read=len(texts),
    )
    # Real names and original text for the private report and review page. Stays
    # on this machine; never read by the extraction step.
    private: dict = {"people": {}, "channels": {}, "text": {}, "since": since.isoformat(), "until": until.isoformat()}
    tmp = out.units_path.with_suffix(".jsonl.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        for ch, msgs in read:
            units = group(ch, msgs)
            out.channels.append(ChannelSummary(ch.name, ch.private, len(msgs), len(units)))
            out.messages += len(msgs)
            out.units += len(units)
            for u in units:
                row = unit_row(u, pseudo, emoji_table)
                private["channels"][u.id] = ch.name
                private["text"][u.id] = {m.ts: f"{author(m, export)}: {pseudo.readable(m.text)}" for m in u.messages}
                out.chars += sum(len(m["text"]) for m in row["messages"])
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(out.units_path)
    private["people"] = pseudo.directory()
    _write_private(cache / "private.json", json.dumps(private, ensure_ascii=False))
    out.leaks = leaks.scan(out.units_path, pseudo)
    leaks.save(out.leaks, cache)
    return out


def _read_images(export: SlackExport, ids: list[str], store: Path) -> dict[str, str]:
    """file ID → text read from the image, 50 images at a time, cached by the
    image's content so re-runs don't read a screenshot twice."""
    if not ids or not ocr.engine():
        return {}  # nothing to read with: cache nothing, so installing a reader later helps
    store.mkdir(exist_ok=True)
    os.chmod(store, 0o700)
    out: dict[str, str] = {}
    todo: dict[str, tuple[bytes, Path]] = {}

    def flush():
        got = ocr.read({fid: data for fid, (data, _) in todo.items()})
        for fid, (_, path) in todo.items():
            _write_private(path, got.get(fid, ""))
            if got.get(fid):
                out[fid] = got[fid]
        todo.clear()

    for fid in ids:
        data = export.image(fid)
        if data is None:
            continue
        path = store / (hashlib.sha256(data).hexdigest() + ".txt")
        if path.exists():
            text = path.read_text(encoding="utf-8")
            if text:
                out[fid] = text
            continue
        todo[fid] = (data, path)
        if len(todo) >= 50:
            flush()
    if todo:
        flush()
    return out


def _write_private(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    tmp.replace(path)


def private_dir(path: Path) -> Path:
    """A directory only the owner can read, its parent too (the key lives there).
    The parent also gets a .gitignore, so none of it is committed by accident."""
    new_home = not path.parent.exists()
    for d in (path.parent, path):
        # Lock down folders Sovittu makes, and .sovittu itself; never a folder
        # you pointed SOVITTU_HOME at that already existed (it may be a project).
        made = not d.exists()
        d.mkdir(parents=True, exist_ok=True)
        if made or d.name in (".sovittu", "cache"):
            os.chmod(d, 0o700)
    ignore = path.parent / ".gitignore"
    # Only in a folder Sovittu made: SOVITTU_HOME=. must not hide a whole project.
    if (new_home or path.parent.name == ".sovittu") and not ignore.exists():
        ignore.write_text("# Sovittu's working files: never commit them.\n*\n")
    return path


def unit_row(u: Unit, pseudo: Pseudonymizer, emoji_table: dict[str, str] | None = None) -> dict:
    """A unit as the model will see it: pseudonyms, no profile data. A reaction with
    a meaning keeps its own name (a teammate named Mark mustn't turn
    `white_check_mark` into something else); any other is rewritten like text."""
    emoji_table = emoji_table if emoji_table is not None else emoji_mod.table()
    return {
        "id": u.id,
        "channel": channel_label(u.channel.name, pseudo),
        "subject": pseudo.text(u.messages[0].subject) if u.parent_missing and u.messages[0].subject else "",
        "thread": u.thread,
        "parent_missing": u.parent_missing,
        "part": u.part,
        "start": u.messages[0].time.isoformat(),
        "end": u.messages[-1].time.isoformat(),
        "messages": [
            {
                "ts": m.ts,
                "who": who(m, pseudo),
                "reply": m.is_reply,
                "text": pseudo.text(m.text),
                "reactions": {
                    (
                        emoji_mod.base(r.name) if emoji_mod.meaning(r.name, emoji_table) else pseudo.label(r.name)
                    ): r.count
                    for r in m.reactions
                },
            }
            for m in u.messages
        ],
    }


def channel_label(name: str, pseudo: Pseudonymizer) -> str:
    """A channel name as the model sees it. A repository (`gh.owner.repo`) keeps its
    shape, with a personal repository's owner replaced like any name."""
    if name.startswith("gh."):
        owner, _, repo = name[3:].partition(".")
        return f"gh.{pseudo.label(owner)}.{pseudo.label(repo)}"
    if name.startswith("linear."):  # a team key, or "projects"
        return f"linear.{pseudo.label(name[7:])}"
    return pseudo.label(name)


def author(m, export: SlackExport) -> str:
    """The author's real name, for the private report only."""
    if m.is_bot:
        return m.bot_name or "bot"
    u = export.users.get(m.user_id)
    return (u and (u.real_name or u.display_name or u.handle)) or m.user_id or "unknown"


def who(m, pseudo: Pseudonymizer) -> str:
    """The author as the model sees it. A bot's display name can be a person's name
    (webhooks often post as one), so it is rewritten like text."""
    if m.is_bot:
        return "bot:" + (pseudo.text(m.bot_name) if m.bot_name else "unknown")
    return pseudo.of(m.user_id) if m.user_id else "unknown"

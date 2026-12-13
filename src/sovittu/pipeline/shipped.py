"""What shipped: merged pull requests, grouped into features.

Read from the prepared (pseudonymized) units, so nothing new leaves the machine
beyond pull request titles and the first lines of their descriptions, which the
extraction step already sends. Two kinds of output:

- numbers, by plain code: pull requests merged, by day and month, the busiest
  week, the longest run of weeks with something merged;
- features, by the model: each batch of a repository's merged pull requests is
  grouped into the things a user or operator would notice, then joining calls
  find the same feature told twice: first within each repository, in time order
  (one feature across two batches), then across repositories, month by month
  (the backend and the app side of one feature), at most JOIN_CHUNK features a call.

The model also suggests whether each feature could appear in a public post. That
is only a suggestion: `sovittu share` asks you about every feature it includes.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sovittu.files import load_json, write_private
from sovittu.pipeline.model import Model, ModelError

PROMPT_VERSION = "3"
WORKERS = 8
BATCH_PRS = 80
BATCH_CHARS = 16_000
BODY_CHARS = 300
JOIN_CHUNK = 300  # features in one joining call
KINDS = ("feature", "improvement", "fix", "infrastructure")

MERGED = re.compile(r"^Merged pull request #(\d+): (.*?)(?:\s+(https?://\S+))?$")
PROJECT_DONE = re.compile(r"^Completed project: (.*?)(?:\s+(https?://\S+))?$")
PROJECT_OPEN = re.compile(r"^Project: ([^\n]*)\n?(.*)", re.DOTALL)
# The pseudonymizer may have turned a team key that is also someone's name ("SAM-12") into
# "P-4b6c-12", so any run of characters may stand before the `-<number>`.
ISSUE_DONE = re.compile(r"^Completed issue (\S+?-\d+): ")
OPENED = re.compile(r"^Pull request #(\d+): ([^\n]*)\n?(.*)", re.DOTALL)

SYSTEM = """You summarize what a software team shipped, from its merged pull requests.

You get merged pull requests from one repository, one per entry:
#<number> <date> <title>
  <the first lines of its description, if any>

Group them into the things the team shipped: a feature, an improvement, or a fix
that someone using or running the product would notice. Several pull requests
often make one item: give each item all of its pull request numbers. A pull
request belongs to at most one item. Leave out routine work entirely: dependency
and version bumps, CI, formatting, refactors, tests, reverts, merges between
branches, releases that only move code from one branch to another.

For each item give:
- title: what shipped, 2 to 6 words, in plain product language ("Dark mode per
  workspace"). No people, no pseudonyms, no ticket or pull request numbers.
- summary: one sentence on what it does for users or the team.
- kind: feature (a new capability), improvement (an existing one made better),
  fix (a notable problem fixed), infrastructure (platform, operations,
  performance, security hardening).
- prs: its pull request numbers, only numbers from the list.
- public: true if the title and summary could appear in a public post about the
  company's year. False if either names a customer, partner, vendor deal or
  person, describes a security weakness, an incident or pricing, or something
  that may not be announced yet. When unsure, false.

Titles and summaries never name a person, pseudonym, customer, the repository or
the organization, and never hold links, emails, ticket or pull request numbers.
People appear only as pseudonyms such as P-3fa1; "[name]" and "[email]" replace
other personal details. Write in the language of the pull requests. When nothing
shipped that a user or operator would notice, return an empty list."""

SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "summary": {"type": "string"},
                    "kind": {"type": "string", "enum": list(KINDS)},
                    "prs": {"type": "array", "items": {"type": "integer"}},
                    "public": {"type": "boolean"},
                },
                "required": ["title", "summary", "kind", "prs", "public"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}

JOIN_SYSTEM = """You get a list of things a software team shipped, from several
repositories and months, one per line: <id> | <repository> | <month> | <title> — <summary>

Find items that are the same piece of work told twice: the backend and the app
side of one feature, or one feature continued in a later month. Return each such
set as a group of two or more ids, with a title (2 to 6 words, plain product
language, no people) and a one-sentence summary for the whole. Leave every other
item out. Different features that merely touch the same area are not the same
work. When unsure, leave them apart. Titles and summaries never name a person,
customer, repository or organization, and hold no links or numbers of tickets.
"""

JOIN_SCHEMA = {
    "type": "object",
    "properties": {
        "groups": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "ids": {"type": "array", "items": {"type": "string"}},
                    "title": {"type": "string"},
                    "summary": {"type": "string"},
                },
                "required": ["ids", "title", "summary"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["groups"],
    "additionalProperties": False,
}


@dataclass
class PullRequest:
    repo: str  # the channel label the model saw: gh.<owner>.<repo>
    number: int
    title: str
    merged_ts: str
    body: str = ""
    url: str = ""
    unit: str = ""
    author: str = ""  # the pseudonym who opened it, if its opening post was read

    @property
    def key(self) -> str:
        return f"{self.repo}#{self.number}"


@dataclass
class Feature:
    id: str
    title: str
    summary: str
    kind: str
    public: bool  # the model's suggestion only
    prs: list[str]  # PullRequest.key values, in merge order
    repos: list[str]
    first_ts: str
    shipped_ts: str  # the last merge, or the project's completion
    projects: list[str] = field(default_factory=list)  # Linear projects completed: their links (or names)


@dataclass
class Project:
    """A Linear project completed in the period: a feature by itself, no model needed."""

    name: str
    done_ts: str
    url: str = ""
    unit: str = ""
    description: str = ""

    @property
    def key(self) -> str:
        return self.url or self.name


@dataclass
class Shipped:
    prs: list[PullRequest] = field(default_factory=list)
    features: list[Feature] = field(default_factory=list)
    projects: list[Project] = field(default_factory=list)
    issues_done: list[str] = field(default_factory=list)  # ts of each Linear issue completed, once per issue
    calls: int = 0
    cached: int = 0
    failed: int = 0  # calls the model didn't answer usefully: asked again next run


def merged_prs(units_path: Path) -> list[PullRequest]:
    """Every merged pull request in the prepared units, once each, in merge order."""
    merged: dict[str, PullRequest] = {}
    bodies: dict[str, str] = {}
    authors: dict[str, str] = {}
    for line in units_path.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        row = json.loads(line)
        repo = row.get("channel", "")
        if not repo.startswith("gh."):
            continue
        for m in row["messages"]:
            text = m.get("text", "")
            if m.get("who", "").startswith("bot:"):
                hit = MERGED.match(text)
                if hit:
                    pr = PullRequest(repo, int(hit[1]), hit[2].strip(), m["ts"], url=hit[3] or "", unit=row["id"])
                    merged.setdefault(pr.key, pr)
                continue
            hit = OPENED.match(text)
            if hit:
                bodies.setdefault(f"{repo}#{hit[1]}", " ".join(hit[3].split())[:BODY_CHARS])
                if str(m.get("who", "")).startswith("P-"):
                    authors.setdefault(f"{repo}#{hit[1]}", m["who"])
    out = sorted(merged.values(), key=lambda p: (float(p.merged_ts), p.key))
    for p in out:
        p.body = bodies.get(p.key, "")
        p.author = authors.get(p.key, "")
    return out


def linear_done(units_path: Path) -> tuple[list[Project], list[str]]:
    """Linear projects and issues completed in the prepared units."""
    projects: dict[str, Project] = {}
    about: dict[str, str] = {}
    issues: dict[str, str] = {}
    for line in units_path.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        row = json.loads(line)
        # "linear." stays whatever the team key became (see audit.channel_label).
        if not row.get("channel", "").startswith("linear."):
            continue
        for m in row["messages"]:
            text = m.get("text", "")
            if m.get("who", "").startswith("bot:"):
                hit = PROJECT_DONE.match(text)
                if hit:
                    pj = Project(hit[1].strip(), m["ts"], hit[2] or "", row["id"])
                    projects.setdefault(pj.key, pj)
                hit = ISSUE_DONE.match(text)
                if hit:
                    issues.setdefault(hit[1].upper(), m["ts"])
                continue
            hit = PROJECT_OPEN.match(text)
            if hit:
                about.setdefault(hit[1].strip(), " ".join(hit[2].split())[:BODY_CHARS])
    out = sorted(projects.values(), key=lambda p: (float(p.done_ts), p.key))
    for pj in out:
        pj.description = about.get(pj.name, "")
    return out, sorted(issues.values(), key=float)


def _project_feature(pj: Project) -> Feature:
    summary = re.split(r"(?<=[.!?])\s", pj.description, maxsplit=1)[0][:200] if pj.description else ""
    fid = "F-" + hashlib.sha256(f"project\0{pj.key}".encode()).hexdigest()[:10]
    return Feature(fid, pj.name, summary, "feature", False, [], [], pj.done_ts, pj.done_ts, [pj.key])


def batches(prs: list[PullRequest]) -> list[list[PullRequest]]:
    """A repository's pull requests in merge order, in batches that fit one call."""
    by_repo: dict[str, list[PullRequest]] = {}
    for p in prs:
        by_repo.setdefault(p.repo, []).append(p)
    out = []
    for repo in sorted(by_repo):
        cur, size = [], 0
        for p in by_repo[repo]:
            n = len(_line(p))
            if cur and (len(cur) >= BATCH_PRS or size + n > BATCH_CHARS):
                out.append(cur)
                cur, size = [], 0
            cur.append(p)
            size += n
        if cur:
            out.append(cur)
    return out


def _line(p: PullRequest) -> str:
    return f"#{p.number} {_day(p.merged_ts)} {p.title}" + (f"\n  {p.body}" if p.body else "")


def _day(ts: str) -> str:
    return datetime.fromtimestamp(float(ts), tz=timezone.utc).date().isoformat()


def _key(model: Model, system: str, text: str) -> str:
    return hashlib.sha256(f"{PROMPT_VERSION}\0{model.name}\0{system}\0{text}".encode()).hexdigest()


def find(units_path: Path, cache: Path, model: Model, *, quiet: bool = False) -> Shipped:
    progress = None if quiet else sys.stderr
    result = Shipped(prs=merged_prs(units_path))
    result.projects, result.issues_done = linear_done(units_path)
    store_path = cache / "shipped-calls.json"
    store: dict = load_json(store_path, {})
    if not result.prs and not result.projects:
        _save(cache, result)
        return result

    groups = batches(result.prs)
    answers: dict[int, list[dict]] = {}
    todo = []
    for k, b in enumerate(groups):
        text = f"Repository: {b[0].repo}\n\n" + "\n".join(_line(p) for p in b)
        key = _key(model, SYSTEM, text)
        if key in store:
            answers[k] = store[key]
            result.cached += 1
        else:
            todo.append((k, b, text, key))

    def run(text: str) -> list[dict]:
        got = model.complete_json(SYSTEM, text, SCHEMA, max_tokens=12000).get("items")
        if not isinstance(got, list) or not all(isinstance(i, dict) for i in got):
            raise ValueError("an answer in the wrong shape")  # not cached: asked again next run
        return got

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(run, text): (k, key) for k, _, text, key in todo}
        try:
            for n, f in enumerate(as_completed(futures), 1):
                k, key = futures[f]
                try:
                    answers[k] = store[key] = f.result()
                except ModelError as e:
                    if e.fatal:
                        raise
                    result.failed += 1
                except Exception:  # an answer we couldn't use: asked again next run
                    result.failed += 1
                if progress:
                    print(f"\r  Reading what shipped ... {n:,}/{len(todo):,}", end="", file=progress, flush=True)
        except BaseException:
            for f in futures:
                f.cancel()
            raise
    result.calls = len(todo)
    if progress and todo:
        print(file=progress)

    features = [_project_feature(pj) for pj in result.projects]
    for k, b in enumerate(groups):
        features += _clean(answers.get(k, []), b)
    features = _join_all(features, result, model, store)
    write_private(store_path, json.dumps(store, ensure_ascii=False))
    result.features = sorted(features, key=lambda f: (float(f.shipped_ts), f.id))
    _save(cache, result)
    return result


def _clean(items: list, batch: list[PullRequest]) -> list[Feature]:
    """The model's items, kept only where they cite pull requests from this batch,
    each pull request in one item at most."""
    by_number = {p.number: p for p in batch}
    used: set[int] = set()
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        title = " ".join(str(it.get("title") or "").split())
        raw = it.get("prs")
        nums = [
            n
            for n in dict.fromkeys(raw if isinstance(raw, list) else [])
            if isinstance(n, int) and not isinstance(n, bool) and n in by_number and n not in used
        ]
        if not title or not nums:
            continue
        used.update(nums)
        prs = sorted((by_number[n] for n in nums), key=lambda p: float(p.merged_ts))
        kind = it.get("kind") if it.get("kind") in KINDS else "improvement"
        out.append(_feature(title, " ".join(str(it.get("summary") or "").split()), kind, it.get("public") is True, prs))
    return out


def _feature(title: str, summary: str, kind: str, public: bool, prs: list[PullRequest]) -> Feature:
    keys = [p.key for p in prs]
    fid = "F-" + hashlib.sha256("\0".join(sorted(keys)).encode()).hexdigest()[:10]
    return Feature(
        fid, title, summary, kind, public, keys, sorted({p.repo for p in prs}), prs[0].merged_ts, prs[-1].merged_ts
    )


def _chunks(features: list[Feature]) -> list[list[Feature]]:
    """Time-ordered pieces of at most JOIN_CHUNK, of near-equal size."""
    fs = sorted(features, key=lambda f: (float(f.shipped_ts), f.id))
    n = -(-len(fs) // JOIN_CHUNK) or 1
    size = -(-len(fs) // n)
    return [fs[k : k + size] for k in range(0, len(fs), size)]


def _join_all(features: list[Feature], result: Shipped, model: Model, store: dict) -> list[Feature]:
    """Join the same feature told twice, in two passes that each fit a call: within a
    repository (Linear projects count as one), then across repositories within a month."""
    by_repo: dict[str, list[Feature]] = {}
    for f in features:
        by_repo.setdefault(f.repos[0] if f.repos else "", []).append(f)
    once = [
        g for repo in sorted(by_repo) for chunk in _chunks(by_repo[repo]) for g in _join(chunk, result, model, store)
    ]
    by_month: dict[str, list[Feature]] = {}
    for f in once:
        by_month.setdefault(_day(f.shipped_ts)[:7], []).append(f)
    return [
        g
        for month in sorted(by_month)
        for chunk in _chunks(by_month[month])
        for g in _join(chunk, result, model, store)
    ]


def _join(features: list[Feature], result: Shipped, model: Model, store: dict) -> list[Feature]:
    """One call: the same feature found more than once among these becomes one."""
    if len(features) < 2:
        return features
    by_id = {f.id: f for f in features}
    text = "\n".join(
        f"{f.id} | {', '.join(f.repos) if f.repos else 'linear project'} | {_day(f.shipped_ts)[:7]} | "
        f"{f.title} — {f.summary}"
        for f in features
    )
    key = _key(model, JOIN_SYSTEM, text)
    if key in store:
        groups = store[key]
    else:
        try:
            got = model.complete_json(JOIN_SYSTEM, text, JOIN_SCHEMA, max_tokens=12000).get("groups")
        except ModelError as e:
            if e.fatal:
                raise
            result.failed += 1
            return features
        result.calls += 1
        if not isinstance(got, list):
            result.failed += 1
            return features
        groups = store[key] = [g for g in got if isinstance(g, dict)]
    prs = {p.key: p for p in result.prs}
    taken: set[str] = set()
    out = []
    for g in groups:
        if not isinstance(g, dict):
            continue
        raw = g.get("ids")
        ids = [
            i
            for i in dict.fromkeys(x for x in (raw if isinstance(raw, list) else []) if isinstance(x, str))
            if i in by_id and i not in taken
        ]
        if len(ids) < 2:
            continue
        taken.update(ids)
        parts = [by_id[i] for i in ids]
        members = sorted((prs[k] for f in parts for k in f.prs), key=lambda p: float(p.merged_ts))
        kinds = Counter(f.kind for f in parts)
        kind = next(k for k in KINDS if kinds[k] == max(kinds.values()))
        title = " ".join(str(g.get("title") or "").split()) or parts[0].title
        summary = " ".join(str(g.get("summary") or "").split()) or parts[0].summary
        projects = sorted({x for f in parts for x in f.projects})
        keys = [p.key for p in members] + [f"project\0{x}" for x in projects]
        out.append(
            Feature(
                "F-" + hashlib.sha256("\0".join(sorted(keys)).encode()).hexdigest()[:10],
                title,
                summary,
                kind,
                all(f.public for f in parts),
                [p.key for p in members],
                sorted({p.repo for p in members}),
                min((f.first_ts for f in parts), key=float),
                max((f.shipped_ts for f in parts), key=float),
                projects,
            )
        )
    return out + [f for f in features if f.id not in taken]


def _save(cache: Path, result: Shipped) -> None:
    write_private(
        cache / "shipped.json",
        json.dumps(
            {
                "prs": [asdict(p) for p in result.prs],
                "features": [asdict(f) for f in result.features],
                "projects": [asdict(p) for p in result.projects],
                "issues_done": result.issues_done,
                "failed": result.failed,
            },
            ensure_ascii=False,
        ),
    )


def load(cache: Path) -> Shipped:
    data = load_json(cache / "shipped.json", None)
    if not data:
        return Shipped()
    return Shipped(
        prs=[PullRequest(**p) for p in data.get("prs", [])],
        features=[Feature(**f) for f in data.get("features", [])],
        projects=[Project(**p) for p in data.get("projects", [])],
        issues_done=data.get("issues_done", []),
        failed=data.get("failed", 0),
    )


# --- numbers: plain code -------------------------------------------------------


@dataclass
class ShippedStats:
    prs_merged: int
    repositories: int
    features: int
    by_kind: dict[str, int]
    by_day: dict[str, int]  # YYYY-MM-DD → pull requests merged
    by_month: dict[str, int]  # YYYY-MM → pull requests merged
    features_by_month: dict[str, int]  # YYYY-MM → features finished
    busiest_week: dict | None  # {"start": YYYY-MM-DD (a Monday), "prs": n}
    longest_streak_weeks: int  # weeks in a row with at least one merge
    projects_completed: int = 0  # Linear
    issues_completed: int = 0  # Linear


def stats(s: Shipped, since: date | None = None, until: date | None = None) -> ShippedStats:
    prs = [p for p in s.prs if _in(p.merged_ts, since, until)]
    days = [datetime.fromtimestamp(float(p.merged_ts), tz=timezone.utc).date() for p in prs]
    by_day = Counter(d.isoformat() for d in days)
    by_month = Counter(d.isoformat()[:7] for d in days)
    weeks = Counter(d - timedelta(days=d.weekday()) for d in days)
    busiest = max(weeks.items(), key=lambda kv: (kv[1], -kv[0].toordinal()), default=None)
    streak = best = 0
    prev = None
    for w in sorted(weeks):
        streak = streak + 1 if prev is not None and (w - prev).days == 7 else 1
        best, prev = max(best, streak), w
    feats = [f for f in s.features if _in(f.shipped_ts, since, until)]
    return ShippedStats(
        prs_merged=len(days),
        repositories=len({p.repo for p in prs}),
        features=len(feats),
        by_kind={k: sum(1 for f in feats if f.kind == k) for k in KINDS},
        by_day=dict(sorted(by_day.items())),
        by_month=dict(sorted(by_month.items())),
        features_by_month=dict(sorted(Counter(_day(f.shipped_ts)[:7] for f in feats).items())),
        busiest_week={"start": busiest[0].isoformat(), "prs": busiest[1]} if busiest else None,
        longest_streak_weeks=best,
        projects_completed=sum(1 for pj in s.projects if _in(pj.done_ts, since, until)),
        issues_completed=sum(1 for t in s.issues_done if _in(t, since, until)),
    )


def _in(ts: str, since: date | None, until: date | None) -> bool:
    d = datetime.fromtimestamp(float(ts), tz=timezone.utc).date()
    return (not since or d >= since) and (not until or d <= until)

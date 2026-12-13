"""`sovittu fetch --linear`: issues and projects from Linear, written as channels.

Each team becomes a channel named `linear.<key>` (lowercase, so `linear.eng`;
Slack names can't hold a dot, so it never clashes with a Slack channel), and each
issue becomes a thread in it:

- the opening post, by the issue's creator: "Issue ENG-12: <title>" and its description;
- replies: the comments, by their authors;
- state changes, as messages from Linear: "Completed issue ENG-12: <title> <url>"
  when the issue was completed in the period, "Canceled issue ENG-12: <title>"
  when it was canceled in it.

Projects go in one channel, `linear.projects`, each as a thread: "Project: <name>"
and its description, by its creator (or else its lead), and "Completed project:
<name> <url>" when it was completed in the period. Only projects of the teams you
chose (or of no team) are read.

`audit` then reads these like any channel: the same pseudonyms, leak check and
extraction.

Privacy:
- The key comes from LINEAR_API_KEY (a personal API key). It goes only to
  https://api.linear.app in an Authorization header and is never printed; a
  redirect is followed only on that host.
- Only the teams you choose are read, and only issues updated in the period;
  trashed issues are skipped.
- Integrations and apps are skipped, and so are the comments they made. An issue
  they opened (an import, a bot) loses only its opening post: its human comments
  and its Completed/Canceled events stay.
- Every person in the workspace's directory is written to the export's users.json,
  so their names are replaced anywhere in the text, even if they wrote nothing.
- A person is matched to a Slack member by email, then by full name, so they keep
  one pseudonym; their Linear name and display name then become handles of that
  member. @mentions of workspace members become ID markup at fetch time, in code
  too.
- Images in descriptions become "[image: …]" notes; they aren't downloaded.
"""

from __future__ import annotations

import contextlib
import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from sovittu.fetch.linking import SlackIndex, fold
from sovittu.fetch.messages import (
    Stamps,
    clean_body,
    counted,
    digits,
    message,
    one_line,
    parse_time,
)
from sovittu.fetch.pool import Gate, Stopped, in_order
from sovittu.fetch.writer import ExportWriter
from sovittu.inputs.channels import Exclude, SelectionError, expand

API = "https://api.linear.app"
PAGE = 50  # issues, projects and comments per query of one issue; see the estimate below
NESTED_COMMENTS = 10  # comments that come with each issue; the rest are paged one issue at a time
USER_PAGE = 100
ATTEMPTS = 6
MAX_WAIT = 900  # longest wait for a rate limit reset, in seconds
TEAM_WORKERS = 4  # teams read at the same time; Linear limits by request and by complexity
LINEAR_BOT = "Linear"
_KEY = re.compile(r"lin_(?:api|oauth)_[A-Za-z0-9]{20,}")
_LOCAL = re.compile(r"http://(127\.0\.0\.1|localhost)(:\d+)?(/.*)?")
_MENTION = re.compile(r"(?<![\w/@.-])@([A-Za-z0-9](?:[\w.-]*\w)?)(?![\w/@-])")
_PROFILE = re.compile(r"(?i)\blinear\.app/[\w-]+/profiles/([A-Za-z0-9](?:[\w.-]*\w)?)")

_USER = "id name displayName email active app"
_PAGEINFO = "pageInfo { hasNextPage endCursor }"


def _comments_field(first: int, after: str) -> str:
    return (
        f"comments(first: {first}, after: {after}) {{ {_PAGEINFO} nodes {{ id body createdAt "
        f"user {{ {_USER} }} botActor {{ name }} }} }}"
    )


# Linear rejects a query whose complexity is over 10,000: 0.1 point per scalar field,
# 1 per object or connection, each multiplied by the `first` of every connection above it.
# One comment: 3 fields (0.3) + node (1) + user (1 + 6 fields: 1.6) + botActor (1 + 0.1) = 4.0.
# One issue: 9 fields (0.9) + creator (1.6) + botActor (1.1) + node (1) + comments (pageInfo 1.2 +
# 10 comments x 4.0 = 40) = about 46, so 50 issues cost about 2,300: under a quarter of the limit.
# With 50 comments nested, as before, it was 50 x (4.5 + 200) = over 10,000.
_COMMENTS = _comments_field(PAGE, "$cafter")
Q_VIEWER = "query Viewer { viewer { name displayName } }"
Q_TEAMS = f"query Teams($after: String) {{ teams(first: {USER_PAGE}, after: $after, includeArchived: true) {{ {_PAGEINFO} nodes {{ id key name private archivedAt }} }} }}"
Q_USERS = (
    f"query Users($after: String) {{ users(first: {USER_PAGE}, after: $after, includeDisabled: true) "
    f"{{ {_PAGEINFO} nodes {{ {_USER} }} }} }}"
)
Q_ISSUES = (
    f"query Issues($filter: IssueFilter, $after: String) {{ issues(first: {PAGE}, after: $after, filter: $filter, "
    f"includeArchived: true, orderBy: createdAt) {{ {_PAGEINFO} nodes {{ id identifier title description url "
    f"createdAt completedAt canceledAt trashed creator {{ {_USER} }} botActor {{ name }} "
    + _comments_field(NESTED_COMMENTS, "null")
    + " } } }"
)
Q_MORE_COMMENTS = f"query IssueComments($id: String!, $cafter: String) {{ issue(id: $id) {{ {_COMMENTS} }} }}"
Q_PROJECTS = (
    f"query Projects($filter: ProjectFilter, $after: String) {{ projects(first: {PAGE}, after: $after, "
    f"filter: $filter, includeArchived: true, orderBy: updatedAt) {{ {_PAGEINFO} nodes {{ id name description "
    f"url createdAt completedAt canceledAt creator {{ {_USER} }} lead {{ {_USER} }} "
    f"teams(first: 50) {{ nodes {{ id key }} }} }} }} }}"
)


class LinearError(Exception):
    pass


class RateLimited(LinearError):
    """Stops the whole fetch: every later request would fail the same way."""


class _SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urllib.parse.urlsplit(req.full_url), urllib.parse.urlsplit(newurl)
        if (new.scheme, new.netloc) != (old.scheme, old.netloc):
            raise LinearError(f"Linear answered with a redirect to another host (HTTP {code}); refusing to follow it")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    def __init__(self, token: str, base: str | None = None, sleep: Callable[[float], None] | None = None):
        token = (token or "").strip()
        if not token:
            raise LinearError("no Linear key: set LINEAR_API_KEY to a personal API key; see docs/linear.md")
        if not _KEY.fullmatch(token):
            raise LinearError("the Linear key doesn't look like one (lin_api_…); check for stray characters around it")
        base = (base or os.environ.get("SOVITTU_LINEAR_API") or API).rstrip("/")
        if base != API and not _LOCAL.fullmatch(base):  # a local server, for tests only
            raise LinearError("SOVITTU_LINEAR_API may only point at a local test server")
        self._token = token
        self._base = base
        self.stop = threading.Event()  # set when the fetch is over: workers send nothing more
        self._sleep = sleep or self._nap
        self._opener = urllib.request.build_opener(_SameHostRedirect())
        self.calls = 0
        self._calls_lock = threading.Lock()
        self._gate = Gate(lambda secs: self._sleep(secs))  # a rate limit holds every worker

    def _nap(self, secs: float) -> None:
        """A wait that ends early once the fetch stops, so a rate limit doesn't hold up Ctrl-C."""
        self.stop.wait(secs)

    def graphql(self, query: str, variables: dict | None = None) -> tuple[dict, list[dict]]:
        """(data, errors) of a GraphQL query. GraphQL can answer with data and
        errors together: each error is for the caller to judge (`check`)."""
        req = urllib.request.Request(
            f"{self._base}/graphql",
            method="POST",
            data=json.dumps({"query": query, "variables": variables or {}}).encode(),
            headers={
                "Authorization": f"Bearer {self._token}" if self._token.startswith("lin_oauth_") else self._token,
                "Content-Type": "application/json",
                "User-Agent": "sovittu",
            },
        )
        why = "no data"
        for attempt in range(ATTEMPTS):
            body, headers = self._send(req)
            body = body if isinstance(body, dict) else {}
            errors = [e for e in body.get("errors") or [] if isinstance(e, dict)]
            if _limited(errors):
                self._rate_limited(headers, attempt)
                continue
            if isinstance(body.get("data"), dict):
                return body["data"], errors
            why = ", ".join(sorted({_code(e) for e in errors})) or why
            if attempt < ATTEMPTS - 1:
                self._sleep(min(60, 2**attempt))
        raise LinearError(f"Linear's API didn't answer the query ({why})")

    def _send(self, req: urllib.request.Request):
        for attempt in range(ATTEMPTS):
            if self.stop.is_set():
                raise Stopped
            self._gate.wait()
            if self.stop.is_set():
                raise Stopped
            try:
                with self._opener.open(req, timeout=60) as resp:
                    with self._calls_lock:
                        self.calls += 1
                    return json.loads(resp.read() or b"null"), resp.headers
            except urllib.error.HTTPError as e:
                try:
                    body = json.loads(e.read() or b"null")
                except (ValueError, OSError, http.client.HTTPException):
                    body = None
                errors = (
                    [x for x in (body or {}).get("errors") or [] if isinstance(x, dict)]
                    if isinstance(body, dict)
                    else []
                )
                if e.code == 429 or _limited(errors):
                    self._rate_limited(e.headers, attempt)
                    continue
                if e.code >= 500:
                    self._sleep(min(60, 2**attempt))
                    continue
                raise LinearError(_explain(e.code, errors)) from e
            except (urllib.error.URLError, OSError, http.client.HTTPException):
                self._sleep(min(60, 2**attempt))
                continue
            except json.JSONDecodeError as e:
                raise LinearError("Linear's answer wasn't JSON") from e
        raise LinearError("Linear didn't answer after several tries; run fetch again later")

    def _rate_limited(self, headers, attempt: int) -> None:
        """Sleep through a rate limit; raises RateLimited when it won't end soon or after the last try."""
        if attempt == ATTEMPTS - 1:
            raise RateLimited("Linear's rate limit didn't reset after several waits; run fetch again later")
        waits: list[float] = []
        retry = headers.get("Retry-After") if headers else None
        if retry:
            with contextlib.suppress(ValueError):
                waits.append(float(retry))
        # The request limit and the complexity limit reset separately: wait for the later one.
        for name in ("X-RateLimit-Requests-Reset", "X-RateLimit-Complexity-Reset"):
            if headers and headers.get(name):
                with contextlib.suppress(ValueError):  # milliseconds since the epoch
                    waits.append(float(headers[name]) / 1000 - time.time() + 1)
        wait = max(waits) if waits else 60
        if wait > MAX_WAIT:
            raise RateLimited(f"Linear's rate limit resets in {int(wait // 60)} minutes; run fetch again then")
        self._gate.pause(max(1.0, wait))

    def pages(self, query: str, field_: str, variables: dict | None = None, what: str = "its data"):
        """Every node of a cursor-paginated top-level connection, errors never dropped."""
        after = None
        while True:
            data, errors = self.graphql(query, {**(variables or {}), "after": after})
            check(errors, what)
            conn = data.get(field_)
            if not isinstance(conn, dict):
                raise LinearError(f"Linear's answer had no {field_} while reading {what}")
            yield from (n for n in conn.get("nodes") or [] if isinstance(n, dict))
            after = _next(conn, what)
            if after is None:
                return


def _code(e: dict) -> str:
    ext = e.get("extensions") if isinstance(e.get("extensions"), dict) else {}
    return str(ext.get("code") or e.get("type") or "error")


def _limited(errors: list[dict]) -> bool:
    return any(_code(e) == "RATELIMITED" for e in errors)


def _explain(code: int, errors: list[dict]) -> str:
    codes = {_code(e) for e in errors}
    if code in (401, 403) or codes & {"AUTHENTICATION_ERROR", "FORBIDDEN"}:
        return "Linear rejected the key: it's missing, revoked, or can't read this"
    msg = "; ".join(str(e.get("message")) for e in errors[:3] if e.get("message"))
    return f"Linear answered HTTP {code}" + (f": {msg}" if msg else "")


def check(errors: list[dict], what: str) -> None:
    """Partial answers are never used quietly: any GraphQL error stops the read of `what`."""
    if errors:
        why = "; ".join(sorted({f"{_code(e)}: {e.get('message')}" if e.get("message") else _code(e) for e in errors}))
        raise LinearError(f"Linear couldn't read all of {what} ({why[:300]})")


def _next(conn: dict, what: str) -> str | None:
    info = conn.get("pageInfo") if isinstance(conn.get("pageInfo"), dict) else {}
    if not info.get("hasNextPage"):
        return None
    if not isinstance(info.get("endCursor"), str):
        raise LinearError(f"Linear gave no way to the rest of {what}")
    return info["endCursor"]


def whoami(client: Client) -> str:
    data, errors = client.graphql(Q_VIEWER)
    check(errors, "your account")
    v = data.get("viewer") if isinstance(data.get("viewer"), dict) else {}
    return str(v.get("displayName") or v.get("name") or "?")


def list_teams(client: Client) -> list[dict]:
    """Teams the key can see, by key."""
    out = {}
    for t in client.pages(Q_TEAMS, "teams", what="the team list"):
        if isinstance(t.get("key"), str) and t["key"] and t.get("id"):
            out[t["key"].casefold()] = t
    return sorted(out.values(), key=lambda t: t["key"])


def channel_name(key: str) -> str:
    return "linear." + key.casefold()


PROJECTS = "linear.projects"


@dataclass
class LinearResult:
    teams: list[str] = field(default_factory=list)  # keys fetched
    archived: list[str] = field(default_factory=list)  # channel names of archived teams fetched
    private: int = 0
    issues: int = 0
    comments: int = 0
    completed: int = 0
    canceled: int = 0
    projects: int = 0
    projects_completed: int = 0
    bots_skipped: int = 0
    people: int = 0
    linked: int = 0  # people matched to a Slack member by email or name
    unknown_people: int = 0
    skipped: dict[str, str] = field(default_factory=dict)  # team → why
    notes: list[str] = field(default_factory=list)  # things that were left out, for the summary
    users: list[dict] = field(default_factory=list)
    handles: dict[str, list[str]] = field(default_factory=dict)  # Slack member ID → Linear names
    public: list[dict] = field(default_factory=list)
    private_meta: list[dict] = field(default_factory=list)


def fetch_into(
    client: Client,
    w: ExportWriter,
    wanted: list[str],
    since: date,
    until: date,
    progress: Callable[[str], None] = lambda s: None,
    slack_users: list[dict] | None = None,
    teams: list[dict] | None = None,
    exclude: Exclude | None = None,
) -> LinearResult:
    teams = teams if teams is not None else list_teams(client)
    by_key = {t["key"].casefold(): t for t in teams}
    try:
        key = lambda x: x.strip().removeprefix("linear.").casefold()  # noqa: E731
        avail = {k: bool(t.get("archivedAt")) for k, t in by_key.items()}
        keys = expand(
            [key(x) for x in wanted],
            (exclude or Exclude()).names(avail, key),
            avail,
            missing="not visible to this Linear key",
            option="--linear",
        )
    except SelectionError as e:
        raise LinearError(str(e)) from e
    start = datetime(since.year, since.month, since.day, tzinfo=timezone.utc)
    end = start + timedelta(days=(until - since).days + 1)
    res = LinearResult()
    people = _People(client, slack_users, res)
    todo = [by_key[key] for key in keys]
    # Teams are read TEAM_WORKERS at a time; results are written in the order asked,
    # so the zip is the same whatever finishes first.
    try:
        for t, got in in_order(lambda t: _team(client, t, start, end, people), todo, TEAM_WORKERS, "linear-team"):
            try:
                if isinstance(got, BaseException):
                    raise got
                msgs, counts = got
            except RateLimited:
                raise
            except LinearError as e:
                res.skipped[t["key"]] = str(e)
                continue
            name = channel_name(t["key"])
            w.messages(name, msgs)
            meta = {
                "id": f"L{digits(str(t['id']))}",
                "name": name,
                "is_archived": bool(t.get("archivedAt")),
                "is_private": bool(t.get("private")),
                "created": 0,
            }
            (res.private_meta if t.get("private") else res.public).append(meta)
            res.teams.append(t["key"])
            if t.get("archivedAt"):
                res.archived.append(name)
            res.private += bool(t.get("private"))
            for k in ("issues", "comments", "completed", "canceled"):
                setattr(res, k, getattr(res, k) + counts[k])
            progress(f"{t['key']}: {counted(counts['issues'], 'issue')}, {counted(counts['comments'], 'comment')}")
    except BaseException:
        client.stop.set()  # teams still being read stop at their next request or wait
        raise
    # People are registered as teams first meet them, which varies with timing.
    res.users.sort(key=lambda u: u["id"])
    for logins in res.handles.values():
        logins.sort()
    res.handles = dict(sorted(res.handles.items()))
    if not res.teams:
        why = "; ".join(f"{n}: {e}" for n, e in res.skipped.items())
        raise LinearError(f"no team fetched ({why})")
    chosen = {k for k in keys if by_key[k]["key"] in res.teams}
    try:
        msgs, counts, private = _projects(client, by_key, chosen, start, end, people)
    except RateLimited:
        raise
    except LinearError as e:
        res.skipped["projects"] = str(e)
        msgs, counts, private = [], {"projects": 0, "completed": 0}, False
    if msgs:
        w.messages(PROJECTS, msgs)
        (res.private_meta if private else res.public).append(
            {"id": "LPROJECTS", "name": PROJECTS, "is_archived": False, "is_private": private, "created": 0}
        )
        res.projects, res.projects_completed = counts["projects"], counts["completed"]
        progress(f"projects: {counted(counts['projects'], 'project')}")
    return res


def _iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _team(client: Client, team: dict, start: datetime, end: datetime, people: _People):
    """A team's issues as threads, with only the messages inside [start, end) kept.
    Every reply carries its issue's title as `sovittu_subject`, so a conversation
    whose opening post is outside the period still has its subject."""
    lo, hi = start.timestamp(), end.timestamp()
    stamps = Stamps()
    out: list[dict] = []
    threads: dict[str, dict] = {}  # opening post ts → post
    counts = {"issues": 0, "comments": 0, "completed": 0, "canceled": 0}
    seen: set[str] = set()  # issue ids: an issue edited while we page can come up twice

    def keep(m: dict | None) -> bool:
        if m and lo <= float(m["ts"]) < hi:
            out.append(m)
            return True
        return False

    flt = {"team": {"id": {"eq": team["id"]}}, "updatedAt": {"gte": _iso(start)}}
    after = None
    what = f"team {team['key']}"
    while True:
        data, errors = client.graphql(Q_ISSUES, {"filter": flt, "after": after})
        check(errors, what)
        conn = data.get("issues")
        if not isinstance(conn, dict):
            raise LinearError(f"Linear's answer had no issues while reading {what}")
        for it in conn.get("nodes") or []:
            if isinstance(it, dict) and it.get("identifier") and it.get("id") not in seen and not it.get("trashed"):
                seen.add(it.get("id"))
                _issue(client, it, lo, hi, stamps, people, keep, threads, counts)
        after = _next(conn, what)
        if after is None:
            break
    out.sort(key=lambda m: float(m["ts"]))
    for p in threads.values():
        p["reply_count"] = sum(1 for m in out if m.get("thread_ts") == p["ts"] and m["ts"] != p["ts"])
    return out, counts


def _issue(client, it, lo, hi, stamps, people, keep, threads, counts) -> None:
    created = parse_time(it.get("createdAt"))
    if created is None or created >= hi:
        return  # opened after the period: nothing of it is in the period
    opened_by_bot = people.is_bot(it.get("creator"))  # an import or an integration: no opening post
    if opened_by_bot:
        people.count_bot()
    ident = str(it["identifier"])
    title = people.markup(one_line(it.get("title")))
    subject = f"Issue {ident}: {title}"
    ts = stamps.at(it.get("createdAt"), ident)
    active = False
    if not opened_by_bot:
        parent = message(
            ts, ts, people.author(it["creator"]), f"{subject}\n{people.markup(clean_body(it.get('description')))}"
        )
        threads[ts] = parent
        active = keep(parent)

    def reply(m):
        nonlocal active
        if m:
            m["sovittu_subject"] = subject
        got = keep(m)
        active = active or got
        return got

    for iso, key, text in (
        (it.get("completedAt"), "completed", f"Completed issue {ident}: {title} {it.get('url') or ''}".strip()),
        (it.get("canceledAt"), "canceled", f"Canceled issue {ident}: {title}"),
    ):
        at = parse_time(iso)
        if at is not None and lo <= at < hi:
            counts[key] += reply(_event(stamps.at(iso, f"{ident}:{key}"), ts, text))
    for c in _comments(client, it, ident):
        if not isinstance(c, dict):
            continue
        if people.is_bot(c.get("user")):
            people.count_bot()
            continue
        at = parse_time(c.get("createdAt"))
        if at is None or not lo <= at < hi:
            continue
        body = people.markup(clean_body(c.get("body")))
        if not body:
            continue
        m = message(stamps.at(c.get("createdAt"), f"{ident}:c{c.get('id')}"), ts, people.author(c["user"]), body)
        if m:
            counts["comments"] += reply(m)
    counts["issues"] += active


def _comments(client: Client, it: dict, ident: str):
    """An issue's comments: those that came with it, then the rest by cursor."""
    conn = it.get("comments") if isinstance(it.get("comments"), dict) else {}
    yield from conn.get("nodes") or []
    after = _next(conn, f"the comments of {ident}")
    while after is not None:
        data, errors = client.graphql(Q_MORE_COMMENTS, {"id": it.get("id"), "cafter": after})
        check(errors, f"the comments of {ident}")
        conn = (data.get("issue") or {}).get("comments") if isinstance(data.get("issue"), dict) else None
        if not isinstance(conn, dict):
            raise LinearError(f"Linear's answer had no comments for {ident}")
        yield from conn.get("nodes") or []
        after = _next(conn, f"the comments of {ident}")


def _projects(client: Client, by_key: dict, chosen: set[str], start: datetime, end: datetime, people: _People):
    """Projects of the chosen teams (or of none) updated in the period, one thread each.
    Also whether any is private: a project of any private team."""
    lo, hi = start.timestamp(), end.timestamp()
    stamps = Stamps()
    out: list[dict] = []
    counts = {"projects": 0, "completed": 0}
    private = False
    ids = {by_key[k]["id"] for k in chosen}
    flt = {"updatedAt": {"gte": _iso(start)}}
    for p in client.pages(Q_PROJECTS, "projects", {"filter": flt}, "projects"):
        tnodes = (
            [n for n in ((p.get("teams") or {}).get("nodes") or []) if isinstance(n, dict)]
            if isinstance(p.get("teams"), dict)
            else []
        )
        if tnodes and not any(n.get("id") in ids for n in tnodes):
            continue  # another team's project
        owner = next((u for u in (p.get("creator"), p.get("lead")) if not people.is_bot(u)), None)
        if owner is None:
            people.count_bot()
            continue
        created = parse_time(p.get("createdAt"))
        if created is None or created >= hi:
            continue
        name = people.markup(one_line(p.get("name")))
        subject = f"Project: {name}"
        ts = stamps.at(p.get("createdAt"), f"p:{p.get('id')}")
        parent = message(ts, ts, people.author(owner), f"{subject}\n{people.markup(clean_body(p.get('description')))}")
        got = [m for m in (parent,) if lo <= float(m["ts"]) < hi]
        at = parse_time(p.get("completedAt"))
        if at is not None and lo <= at < hi:
            ev = _event(
                stamps.at(p["completedAt"], f"p:{p.get('id')}:done"),
                ts,
                f"Completed project: {name} {p.get('url') or ''}".strip(),
            )
            ev["sovittu_subject"] = subject
            got.append(ev)
            counts["completed"] += 1
        if got:
            counts["projects"] += 1
            private = private or any(by_key.get(str(n.get("key")).casefold(), {}).get("private") for n in tnodes)
            parent["reply_count"] = len(got) - (1 if parent in got else 0)
            out += got
    out.sort(key=lambda m: float(m["ts"]))
    return out, counts, private


def _event(ts: str | None, thread_ts: str, text: str) -> dict | None:
    if ts is None:
        return None
    return {
        "type": "message",
        "subtype": "bot_message",
        "bot_id": "BLINEAR",
        "username": LINEAR_BOT,
        "ts": ts,
        "thread_ts": thread_ts,
        "text": text,
    }


class _People:
    """Linear users as Slack-shaped users, each registered once.

    - A person is matched to a Slack member by email, then by full name (see
      `linking`); their Linear name and display name are then handles of that
      member, so each is replaced by the member's pseudonym.
    - Every non-app user of the workspace directory is registered up front, as
      Slack's users.json is, so a name typed in plain text is replaced too.
    - @mentions of workspace members (and links to their profiles) become Slack
      mention markup (`<@ID>`) here, at fetch time, so they are replaced by ID
      whatever their case, in code spans too.
    - Integrations and apps are not people: they, and what they made, are skipped.
    - The workspace's users are read once for the mentions; if that fails, the
      fetch goes on without them and says so."""

    def __init__(self, client: Client, slack_users: list[dict] | None, res: LinearResult):
        self.res = res
        self._lock = threading.RLock()  # teams are read at the same time
        self.slack = SlackIndex(slack_users)
        self.known: dict[str, str] = {}  # Linear user id → user ID
        self.directory: dict[str, dict] = {}  # display name (folded) → user
        try:
            for u in client.pages(Q_USERS, "users", what="the workspace's users"):
                if isinstance(u, dict) and u.get("id") and not u.get("app"):
                    if u.get("displayName"):
                        self.directory.setdefault(fold(u["displayName"]), u)
                    if u.get("name") or u.get("displayName"):
                        self.person(u)
        except RateLimited:
            raise
        except LinearError as e:
            res.notes.append(
                f"couldn't read the workspace's users ({e}): @mentions of people who wrote nothing "
                "won't be replaced automatically"
            )

    def count_bot(self) -> None:
        with self._lock:
            self.res.bots_skipped += 1

    @staticmethod
    def is_bot(user) -> bool:
        return not isinstance(user, dict) or not user.get("id") or bool(user.get("app"))

    def author(self, user) -> str:
        return "" if self.is_bot(user) else self.person(user)

    def person(self, user: dict) -> str:
        with self._lock:
            return self._person(user)

    def _person(self, user: dict) -> str:
        if user["id"] in self.known:
            return self.known[user["id"]]
        name = str(user.get("name") or "").strip()
        handle = str(user.get("displayName") or "").strip()
        email = str(user.get("email") or "").strip()
        slack_id = self.slack.find(email, name)
        if slack_id:
            self.res.linked += 1
            mine = self.res.handles.setdefault(slack_id, [])
            for h in (handle, name):  # what Slack may call them differently
                if h and h not in mine:
                    mine.append(h)
            uid = slack_id
        else:
            uid = f"LN{digits(str(user['id']))}"
            profile = {"real_name": name, "display_name": ""}
            if email:
                profile["email"] = email
            self.res.users.append({"id": uid, "name": handle or name, "real_name": name, "profile": profile})
        self.known[user["id"]] = uid
        self.res.people += 1
        return uid

    def markup(self, text: str) -> str:
        if not text:
            return text
        for slug in _PROFILE.findall(text):
            u = self.directory.get(fold(slug))
            if u:
                self.person(u)
        return self._mentions(text)

    def _mentions(self, s: str) -> str:
        def sub(m: re.Match) -> str:
            u = self.directory.get(fold(m[1]))
            return f"<@{self.person(u)}>" if u else m[0]

        return _MENTION.sub(sub, s)

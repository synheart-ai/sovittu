"""`sovittu fetch --notion`: pages from Notion, written as one channel.

Every page shared with your integration that was edited in the period becomes a
thread in the channel `notion.pages`; a database row is a page, titled by its title
property:

- the opening post, by the page's creator: "Page: <title>" and the page's text,
  placed at the page's creation time if that falls in the period, else at its last
  edit;
- replies: the page's comments, and the comments on its blocks (inline
  discussions), by their authors.

A page is kept when it was created, last edited or commented on in the period (a
page made before the period and edited after it, with a comment in it, is kept);
only the messages that fall inside the period are written. The page's text is its
content today, not as it was in the period.

The text is the rich text of the page's paragraph, heading, list, to-do, quote,
callout, toggle, code and table blocks, and of what sits in columns and synced
blocks, up to three levels of children in, cut at 6,000 characters. The API does
not return resolved comment threads, so those are never fetched.

Choosing: `all` is every page the integration can see. Anything else is a name or
glob matched against a page's title and the titles of the pages and databases it
sits in, so a parent page's name picks everything under it. (Notion's API does not
expose teamspaces, so their names cannot be matched.)

Privacy:
- The token comes from NOTION_TOKEN (an internal integration secret). It goes only
  to https://api.notion.com in a header and is never printed; a redirect is
  followed only on that host.
- The integration reads only the pages it was shared with, and only those you
  choose are fetched. The channel is marked private.
- Bots and integrations are skipped. A person is matched to a Slack member by
  email, then by full name; @mentions of people become ID markup at fetch time,
  in page titles too.
- Images, files and embeds aren't downloaded, and have no text.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from fnmatch import fnmatchcase

from sovittu.fetch.linking import SlackIndex, fold
from sovittu.fetch.messages import (
    Stamps,
    counted,
    digits,
    message,
    one_line,
    parse_time,
)
from sovittu.fetch.writer import ExportWriter
from sovittu.inputs.channels import Exclude

API = "https://api.notion.com/v1"
VERSION = "2022-06-28"
PAGE = 100
ATTEMPTS = 6
MAX_WAIT = 900
MAX_TEXT = 6000  # characters of one page
MAX_LEVELS = 3  # levels of child blocks read below the page
MAX_BLOCK_COMMENTS = 100  # comment requests for the blocks of one page, besides the page's own
MAX_DEPTH = 8  # parents followed to name a page's ancestors
CHANNEL = "notion.pages"
_TOKEN = re.compile(r"(?:secret_|ntn_)[A-Za-z0-9]{20,}")
_LOCAL = re.compile(r"http://(127\.0\.0\.1|localhost)(:\d+)?(/.*)?")
_BLANKS = re.compile(r"\n{3,}")
_TEXT_BLOCKS = {
    "paragraph": "",
    "heading_1": "# ",
    "heading_2": "## ",
    "heading_3": "### ",
    "bulleted_list_item": "- ",
    "numbered_list_item": "- ",
    "quote": "> ",
    "callout": "",
    "toggle": "",
}
# Blocks whose children are read: the text blocks, and containers that hold text without any of their own.
_CONTAINERS = {"column_list", "column", "synced_block", "table"}


class NotionError(Exception):
    pass


class RateLimited(NotionError):
    """Stops the whole fetch: every later request would fail the same way."""


class _SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urllib.parse.urlsplit(req.full_url), urllib.parse.urlsplit(newurl)
        if (new.scheme, new.netloc) != (old.scheme, old.netloc):
            raise NotionError(f"Notion answered with a redirect to another host (HTTP {code}); refusing to follow it")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    def __init__(self, token: str, base: str | None = None, sleep: Callable[[float], None] | None = None):
        token = (token or "").strip()
        if not token:
            raise NotionError("no Notion token: set NOTION_TOKEN to an internal integration secret; see docs/notion.md")
        if not _TOKEN.fullmatch(token):
            raise NotionError(
                "the Notion token doesn't look like one (secret_… or ntn_…); check for stray characters around it"
            )
        base = (base or os.environ.get("SOVITTU_NOTION_API") or API).rstrip("/")
        if base != API and not _LOCAL.fullmatch(base):  # a local server, for tests only
            raise NotionError("SOVITTU_NOTION_API may only point at a local test server")
        self._token = token
        self._base = base
        self._sleep = sleep or time.sleep
        self._opener = urllib.request.build_opener(_SameHostRedirect())
        self.calls = 0

    def _request(self, method: str, path: str, params: dict | None = None, body: dict | None = None):
        q = urllib.parse.urlencode({k: v for k, v in (params or {}).items() if v is not None})
        url = f"{self._base}{path}" + (f"?{q}" if q else "")
        req = urllib.request.Request(
            url,
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={
                "Authorization": f"Bearer {self._token}",
                "Notion-Version": VERSION,
                "Content-Type": "application/json",
                "User-Agent": "sovittu",
            },
        )
        for attempt in range(ATTEMPTS):
            try:
                with self._opener.open(req, timeout=60) as resp:
                    self.calls += 1
                    return json.loads(resp.read() or b"null")
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    self._wait(e.headers, attempt)
                    continue
                if e.code >= 500 or e.code == 409:  # 409: a conflicting write inside Notion; retry
                    self._sleep(min(60, 2**attempt))
                    continue
                raise NotionError(_explain(e.code, path)) from e
            except (urllib.error.URLError, OSError, http.client.HTTPException):
                self._sleep(min(60, 2**attempt))
                continue
            except json.JSONDecodeError as e:
                raise NotionError("Notion's answer wasn't JSON") from e
        raise NotionError("Notion didn't answer after several tries; run fetch again later")

    def _wait(self, headers, attempt: int) -> None:
        if attempt == ATTEMPTS - 1:
            raise RateLimited("Notion's rate limit didn't lift after several waits; run fetch again later")
        try:
            wait = float(headers.get("Retry-After"))
        except (TypeError, ValueError):
            wait = 1.0
        if wait > MAX_WAIT:
            raise RateLimited(f"Notion asks to wait {int(wait // 60)} minutes; run fetch again then")
        self._sleep(max(1.0, wait))

    def get(self, path: str, **params):
        return self._request("GET", path, params)

    def post(self, path: str, body: dict):
        return self._request("POST", path, None, body)

    def results(self, path: str, method: str = "GET", body: dict | None = None, **params):
        """Every item of a cursor-paginated list (`has_more` / `next_cursor`)."""
        cursor, seen = None, set()
        while True:
            if method == "POST":
                got = self.post(
                    path, {**(body or {}), "page_size": PAGE, **({"start_cursor": cursor} if cursor else {})}
                )
            else:
                got = self.get(path, page_size=PAGE, start_cursor=cursor, **params)
            if not isinstance(got, dict):
                return
            yield from (r for r in got.get("results") or [] if isinstance(r, dict))
            cursor = got.get("next_cursor")
            if not got.get("has_more"):
                return
            if not isinstance(cursor, str) or cursor in seen:
                raise NotionError(f"Notion gave no way to the rest of {path}")
            seen.add(cursor)


def _explain(code: int, path: str) -> str:
    if code == 401:
        return "Notion rejected the token: it's missing, revoked or wrong"
    if code == 403:
        return f"the integration isn't allowed to read {path}: give it the matching capability (read content, read comments)"
    if code == 404:
        return f"{path} wasn't found: share the page with the integration"
    return f"Notion answered HTTP {code} to {path}"


def whoami(client: Client) -> str:
    me = client.get("/users/me")
    return str(me.get("name") or "?") if isinstance(me, dict) else "?"


def title_of(obj: dict) -> str:
    """A page's or database's title, as a line."""
    t = obj.get("title")
    if isinstance(t, list):  # a database
        return one_line("".join(str(x.get("plain_text", "")) for x in t if isinstance(x, dict)))
    props = obj.get("properties") if isinstance(obj.get("properties"), dict) else {}
    for p in props.values():  # a page; a database row's title property has any name
        if isinstance(p, dict) and p.get("type") == "title" and isinstance(p.get("title"), list):
            return one_line("".join(str(x.get("plain_text", "")) for x in p["title"] if isinstance(x, dict)))
    return ""


def rich_title(obj: dict, people: _People) -> str:
    """A page's title as a line, through the same rich-text path as its body: a mentioned
    person becomes ID markup and is registered, so no name stays in the subject."""
    props = obj.get("properties") if isinstance(obj.get("properties"), dict) else {}
    for p in props.values():
        if isinstance(p, dict) and p.get("type") == "title" and isinstance(p.get("title"), list):
            return one_line(_rich(p["title"], people))
    return ""


def list_pages(client: Client, since: datetime | None = None) -> list[dict]:
    """Pages shared with the integration, most recently edited first. With `since`,
    stops at the first page of results older than it."""
    out, seen = [], set()
    flt = {
        "filter": {"property": "object", "value": "page"},
        "sort": {"direction": "descending", "timestamp": "last_edited_time"},
    }
    cursor, calls = None, 0
    while True:
        got = client.post("/search", {**flt, "page_size": PAGE, **({"start_cursor": cursor} if cursor else {})})
        if not isinstance(got, dict):
            break
        batch = [
            r for r in got.get("results") or [] if isinstance(r, dict) and r.get("object") == "page" and r.get("id")
        ]
        for r in batch:
            if r["id"] not in seen and not r.get("archived") and not r.get("in_trash"):
                seen.add(r["id"])
                out.append(r)
        cursor = got.get("next_cursor")
        if not got.get("has_more"):
            break
        if not isinstance(cursor, str):
            raise NotionError("Notion gave no way to the rest of the page list")
        if (
            since is not None
            and batch
            and all((parse_time(r.get("last_edited_time")) or 0) < since.timestamp() for r in batch)
        ):
            break
        calls += 1
        if calls > 10_000:
            raise NotionError("Notion's page list didn't end")
    return out


@dataclass
class NotionResult:
    pages: int = 0
    comments: int = 0
    bots_skipped: int = 0
    people: int = 0
    linked: int = 0
    unknown_people: int = 0
    skipped: dict[str, str] = field(default_factory=dict)  # page → why
    notes: list[str] = field(default_factory=list)
    users: list[dict] = field(default_factory=list)
    handles: dict[str, list[str]] = field(default_factory=dict)
    public: list[dict] = field(default_factory=list)
    private_meta: list[dict] = field(default_factory=list)
    archived: list[str] = field(default_factory=list)


def fetch_into(
    client: Client,
    w: ExportWriter,
    wanted: list[str],
    since: date,
    until: date,
    progress: Callable[[str], None] = lambda s: None,
    slack_users: list[dict] | None = None,
    pages: list[dict] | None = None,
    exclude: Exclude | None = None,
) -> NotionResult:
    start = datetime(since.year, since.month, since.day, tzinfo=timezone.utc)
    end = start + timedelta(days=(until - since).days + 1)
    lo, hi = start.timestamp(), end.timestamp()
    wanted = [x.strip() for x in wanted if x.strip()]
    pages = pages if pages is not None else list_pages(client, start)
    res = NotionResult()
    people = _People(client, slack_users, res)
    ancestry = _Ancestry(client)
    patterns = [x for x in wanted if x.casefold() != "all"]
    everything = len(patterns) < len(wanted)
    hit: set[str] = set()
    stamps = Stamps()
    out: list[dict] = []
    for p in pages:
        created, edited = parse_time(p.get("created_time")), parse_time(p.get("last_edited_time"))
        if edited is None or created is None:
            continue
        # Made before the end of the period and edited since its start: its creation, its last
        # edit or a comment may fall inside it (`_page` decides which, and keeps only those).
        if created >= hi or edited < lo:
            continue
        if not everything or (exclude and exclude.items):
            names = [title_of(p), *ancestry.titles(p)]
            got = [x for x in patterns if any(_matches(x, n) for n in names if n)]
            if not got and not everything:
                continue
            hit.update(got)  # found, even if excluded below: not "not visible"
            if exclude and exclude.skips(names, _matches):
                continue
        title = title_of(p) or "Untitled"
        try:
            got_msgs = _page(client, p, lo, hi, created, edited, stamps, people, res)
        except RateLimited:
            raise
        except NotionError as e:
            res.skipped[title] = str(e)
            continue
        if got_msgs:
            out += got_msgs
            res.pages += 1
    missing = [x for x in patterns if x not in hit]
    if missing and not everything:
        raise NotionError(
            f"not visible to this Notion integration, or not edited in the period: {', '.join(missing)}. "
            "Share the page with the integration, or check `sovittu fetch --list`"
        )
    if not out:  # like a Linear team with nothing in the period: written empty, with a note
        res.notes.append(
            "no page was created, edited or commented on in the period"
            if not res.skipped
            else "no page could be read in the period (see the skipped pages)"
        )
    out.sort(key=lambda m: float(m["ts"]))
    w.messages(CHANNEL, out)
    res.private_meta.append(
        {"id": "NOTIONPAGES", "name": CHANNEL, "is_archived": False, "is_private": True, "created": 0}
    )
    progress(f"pages: {counted(res.pages, 'page')}, {counted(res.comments, 'comment')}")
    return res


def _matches(pattern: str, name: str) -> bool:
    """An exact title first, so "[Draft] Plan" (as the picker gives it) matches itself;
    else the pattern as a glob."""
    return fold(name) == fold(pattern) or fnmatchcase(fold(name), fold(pattern))


class _Ancestry:
    """The titles of the pages and databases a page sits in, looked up once each."""

    def __init__(self, client: Client):
        self.client = client
        self.cache: dict[tuple[str, str], tuple[str, dict | None]] = {}

    def titles(self, page: dict) -> list[str]:
        out, parent = [], page.get("parent")
        for _ in range(MAX_DEPTH):
            if not isinstance(parent, dict):
                break
            kind = parent.get("type")
            ident = parent.get(kind) if isinstance(kind, str) else None
            if kind not in ("page_id", "database_id", "block_id") or not isinstance(ident, str):
                break  # the workspace, the top
            title, up = self._lookup(kind, ident)
            if title:
                out.append(title)
            parent = up
        return out

    def _lookup(self, kind: str, ident: str):
        key = (kind, ident)
        if key not in self.cache:
            path = {"page_id": "/pages/", "database_id": "/databases/", "block_id": "/blocks/"}[kind] + ident
            try:
                obj = self.client.get(path)
            except RateLimited:
                raise
            except NotionError:
                obj = None  # a parent the integration can't read: its name can't match
            obj = obj if isinstance(obj, dict) else {}
            self.cache[key] = (title_of(obj) if kind != "block_id" else "", obj.get("parent"))
        return self.cache[key]


def _page(client, p, lo, hi, created, edited, stamps, people, res) -> list[dict]:
    if people.is_bot(p.get("created_by")):
        res.bots_skipped += 1
        return []
    subject = f"Page: {rich_title(p, people) or 'Untitled'}"
    at_iso = p["created_time"] if lo <= created < hi else p["last_edited_time"]
    ts = stamps.at(at_iso, p["id"])
    posted = lo <= float(ts) < hi
    text, block_ids = _text(client, p["id"], people)
    comments = _comments(client, p["id"], block_ids, res)
    inside = [c for c in comments if lo <= (parse_time(c.get("created_time")) or -1) < hi]
    if not (posted or lo <= created < hi or lo <= edited < hi or inside):
        return []  # nothing of this page falls in the period
    parent = message(ts, ts, people.author(p["created_by"]), f"{subject}\n{text}")
    out = [parent] if posted else []
    n = 0
    for c in inside:
        if people.is_bot(c.get("created_by")):
            res.bots_skipped += 1
            continue
        body = _rich(c.get("rich_text"), people).strip()
        if not body:
            continue
        m = message(stamps.at(c["created_time"], f"c:{c.get('id')}"), ts, people.author(c["created_by"]), body)
        m["sovittu_subject"] = subject
        out.append(m)
        n += 1
    if not out:
        return []
    parent["reply_count"] = n
    res.comments += n
    return out


def _comments(client, page_id: str, block_ids: list[str], res: NotionResult) -> list[dict]:
    """The comments of a page and of its blocks (inline discussions), each once. The API
    returns open threads only. The blocks asked are those whose text was read, at most
    MAX_BLOCK_COMMENTS of them; a block whose comments can't be read is counted in a note."""
    out: list[dict] = []
    seen: set[str] = set()
    failed = 0
    for n, ident in enumerate([page_id, *block_ids[:MAX_BLOCK_COMMENTS]]):
        try:
            got = list(client.results("/comments", block_id=ident))
        except RateLimited:
            raise
        except NotionError as e:
            if "isn't allowed" in str(e):
                note = "the integration can't read comments: give it the read comments capability"
                if note not in res.notes:
                    res.notes.append(note)
                return out
            if n == 0:
                raise
            failed += 1
            continue
        for c in got:
            if c.get("id") not in seen:
                seen.add(c.get("id"))
                out.append(c)
    if len(block_ids) > MAX_BLOCK_COMMENTS:
        note = f"comments were read for the first {MAX_BLOCK_COMMENTS} blocks of a page only"
        if note not in res.notes:
            res.notes.append(note)
    if failed:
        note = "the comments of some blocks couldn't be read"
        if note not in res.notes:
            res.notes.append(note)
    return out


def _text(client: Client, page_id: str, people: _People) -> tuple[str, list[str]]:
    """The page's text from its blocks, MAX_LEVELS of children in, cut at MAX_TEXT, and the
    ids of the blocks read (for their comments)."""
    lines: list[str] = []
    ids: list[str] = []
    size = 0

    def put(text: str) -> None:
        nonlocal size
        lines.append(text)
        size += len(text) + 1

    def add(block: dict, indent: str) -> None:
        kind = block.get("type")
        data = block.get(kind) if isinstance(kind, str) and isinstance(block.get(kind), dict) else None
        if data is None:
            return
        if kind == "table_row":
            cells = [_rich(c, people).strip() for c in data.get("cells") or [] if isinstance(c, list)]
            if any(cells):
                put(indent + " | ".join(cells))
        elif kind == "code":
            text = _rich(data.get("rich_text"), people).strip("\n")
            if text.strip():
                put(f"{indent}```\n{text}\n{indent}```")
        elif kind in _TEXT_BLOCKS or kind == "to_do":
            prefix = ("[x] " if data.get("checked") else "[ ] ") if kind == "to_do" else _TEXT_BLOCKS[kind]
            text = _rich(data.get("rich_text"), people).strip()
            if text:
                put(indent + prefix + text)

    def walk(parent_id: str, indent: str, level: int) -> None:
        for b in client.results(f"/blocks/{parent_id}/children"):
            if size >= MAX_TEXT:
                return
            if b.get("id"):
                ids.append(b["id"])
            add(b, indent)
            kind = b.get("type")
            if (
                level < MAX_LEVELS
                and b.get("has_children")
                and size < MAX_TEXT
                and (kind in _TEXT_BLOCKS or kind == "to_do" or kind in _CONTAINERS)
            ):
                src = b.get("synced_block") if kind == "synced_block" else None
                origin = (src or {}).get("synced_from") if isinstance(src, dict) else None
                child = origin.get("block_id") if isinstance(origin, dict) and origin.get("block_id") else b.get("id")
                walk(child, indent + "  " if kind in _TEXT_BLOCKS or kind == "to_do" else indent, level + 1)

    walk(page_id, "", 0)
    s = unicodedata.normalize("NFC", "\n".join(lines))
    s = _BLANKS.sub("\n\n", s).strip()
    return (s if len(s) <= MAX_TEXT else s[:MAX_TEXT].rstrip() + " …(cut)"), ids


def _rich(items, people: _People) -> str:
    out = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        m = it.get("mention")
        if (
            it.get("type") == "mention"
            and isinstance(m, dict)
            and m.get("type") == "user"
            and isinstance(m.get("user"), dict)
        ):
            uid = people.author(m["user"], str(it.get("plain_text") or "").strip().removeprefix("@"))
            if uid:
                out.append(f"<@{uid}>")
                continue
        out.append(str(it.get("plain_text") or ""))
    return "".join(out)


class _People:
    """Notion users as Slack-shaped users, each looked up once (`/users/<id>`).

    - A person is matched to a Slack member by email, then by full name; their
      Notion name then also becomes a handle of that member.
    - A user mentioned in rich text becomes Slack mention markup (`<@ID>`) at fetch
      time, so the name is replaced by ID.
    - Bots (integrations) are skipped. If a user can't be looked up (the
      integration may not read users), any name the API did give is used: the
      user object's own, or a mention's text. Only people with no name at all are
      counted in `unknown_people`; their names have to go in .sovittu/names.txt."""

    def __init__(self, client: Client, slack_users: list[dict] | None, res: NotionResult):
        self.client, self.res = client, res
        self.slack = SlackIndex(slack_users)
        self.known: dict[str, str | None] = {}  # Notion user id → user ID; None for a bot
        self.nameless: dict[str, dict] = {}  # Notion user id → its users.json entry, until a name turns up

    def is_bot(self, user) -> bool:
        if not isinstance(user, dict) or not user.get("id"):
            return True
        return self._person(user) is None

    def author(self, user, hint: str = "") -> str:
        if not isinstance(user, dict) or not user.get("id"):
            return ""
        return self._person(user, hint) or ""

    def _person(self, user: dict, hint: str = "") -> str | None:
        ident = str(user["id"])
        if ident in self.known:
            entry = self.nameless.get(ident)
            if entry is not None and hint:  # a mention named someone we couldn't look up
                _name(entry, hint)
                del self.nameless[ident]
                self.res.unknown_people -= 1
            return self.known[ident]
        try:
            body = self.client.get(f"/users/{urllib.parse.quote(ident)}")
        except RateLimited:
            raise
        except NotionError:
            body = None
        if not isinstance(body, dict) or not body.get("id"):
            body = {"id": ident, "name": "", "type": "person"}
        if body.get("type") == "bot":
            self.known[ident] = None
            return None
        name = str(body.get("name") or user.get("name") or hint or "").strip()
        person = body.get("person") if isinstance(body.get("person"), dict) else {}
        email = str(person.get("email") or "").strip()
        slack_id = self.slack.find(email, name)
        if slack_id:
            self.res.linked += 1
            mine = self.res.handles.setdefault(slack_id, [])
            if name and name not in mine:
                mine.append(name)
            uid = slack_id
        else:
            uid = f"NT{digits(ident)}"
            profile = {"real_name": name, "display_name": ""}
            if email:
                profile["email"] = email
            entry = {"id": uid, "name": name, "real_name": name, "profile": profile}
            self.res.users.append(entry)
            if not name:
                self.nameless[ident] = entry
                self.res.unknown_people += 1
        self.known[ident] = uid
        self.res.people += 1
        return uid


def _name(entry: dict, name: str) -> None:
    entry["name"] = entry["real_name"] = entry["profile"]["real_name"] = name

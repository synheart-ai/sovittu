"""`sovittu fetch`: read channels through the Slack API into an export-shaped zip.

A standard export on Free and Pro plans has public channels only. With a token
from a Slack app installed in your own workspace, this reads public and private
channels the token can see, and writes the same layout an export has
(channels.json, groups.json, users.json, one folder per channel with a file per
day), so `sovittu audit` reads it like any export.

- The token comes from SLACK_TOKEN only, is checked for shape, and is never
  printed. It goes only to https://slack.com, in a header; redirects are refused.
- Direct messages and group DMs are never requested.
- Threads that started before the period are found by looking back
  `lookback_days`, so their replies inside the period aren't lost; messages
  outside the period aren't written.
- People who aren't in the workspace's user list (Slack Connect guests from other
  organizations) are looked up with users.info, so their names get pseudonymized.
- Rate limits are respected; network errors and Slack's 5xx are retried.
- The zip holds raw messages with names. It's written owner-only, channel by
  channel, and removed if the fetch fails. Delete it when you're done.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sovittu.fetch.pool import Gate, Stopped, in_order
from sovittu.fetch.writer import ExportWriter
from sovittu.inputs.channels import Exclude, SelectionError, expand

API = "https://slack.com/api"
SCOPES = "channels:read, channels:history, groups:read, groups:history, users:read, files:read"
MAX_IMAGE = 10 << 20  # bytes
PAGE = 200
MAX_WAIT = 120  # longest single wait for a rate limit, in seconds
ATTEMPTS = 8
LOOKBACK_DAYS = 90
CHANNEL_WORKERS = 4  # channels read at the same time; Slack limits each method per workspace
LOOKUP_WORKERS = 4  # people looked up at the same time
_TOKEN = re.compile(r"xox[a-z]-[A-Za-z0-9-]{10,}")
_MENTION = re.compile(r"<@([UW][A-Z0-9]+)(?:\|[^>]*)?>")
_LOCAL = re.compile(r"http://(127\.0\.0\.1|localhost)(:\d+)?(/.*)?")


class SlackError(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise SlackError(f"Slack answered with a redirect (HTTP {code}); refusing to follow it with the token")


@dataclass
class FetchResult:
    path: Path
    channels: list[str] = field(default_factory=list)
    private: int = 0
    messages: int = 0
    external_people: int = 0
    unknown_people: int = 0  # authors or mentions Slack wouldn't describe: names in text may stay
    skipped: dict[str, str] = field(default_factory=dict)  # channel → why
    failed_threads: int = 0
    images: int = 0
    images_failed: int = 0


class Client:
    def __init__(self, token: str, base: str | None = None, sleep: Callable[[float], None] | None = None):
        token = (token or "").strip()
        if not token:
            raise SlackError(
                "set SLACK_TOKEN to a Slack user token (xoxp-…) or bot token (xoxb-…); "
                "see docs/slack-export.md, 'Private channels through the API'"
            )
        if not _TOKEN.fullmatch(token):
            raise SlackError(
                "SLACK_TOKEN doesn't look like a Slack token (xoxp-… or xoxb-…); check for stray characters around it"
            )
        base = (base or os.environ.get("SOVITTU_SLACK_API") or API).rstrip("/")
        if base != API and not _LOCAL.fullmatch(base):  # a local server, for tests only
            raise SlackError("SOVITTU_SLACK_API may only point at a local test server")
        self._token = token
        self.kind = token[:4]  # xoxp (user), xoxb (bot), ...
        self._base = base
        self.stop = threading.Event()  # set when the fetch is over: workers send nothing more
        self._sleep = sleep or self._nap
        self._gate = Gate(lambda secs: self._sleep(secs))  # a rate limit holds every worker
        self._opener = urllib.request.build_opener(_NoRedirect())

    def _nap(self, secs: float) -> None:
        """A wait that ends early once the fetch stops, so a rate limit doesn't hold up Ctrl-C."""
        self.stop.wait(secs)

    def call(self, method: str, **params) -> dict:
        data = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None}).encode()
        req = urllib.request.Request(
            f"{self._base}/{method}",
            data=data,
            headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/x-www-form-urlencoded"},
        )
        for attempt in range(ATTEMPTS):
            if self.stop.is_set():
                raise Stopped
            self._gate.wait()
            if self.stop.is_set():
                raise Stopped
            try:
                with self._opener.open(req, timeout=60) as resp:
                    body = json.loads(resp.read())
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    self._gate.pause(_retry_after(e.headers.get("Retry-After")))
                    continue
                if e.code >= 500:
                    self._sleep(min(MAX_WAIT, 2**attempt))
                    continue
                raise SlackError(f"Slack answered HTTP {e.code} to {method}") from e
            except (urllib.error.URLError, OSError, http.client.HTTPException):
                # Dropped connections, timeouts, truncated answers: try again.
                self._sleep(min(MAX_WAIT, 2**attempt))
                continue
            except json.JSONDecodeError as e:
                raise SlackError(f"Slack's answer to {method} wasn't JSON") from e
            if not isinstance(body, dict):
                raise SlackError(f"Slack's answer to {method} wasn't an object")
            if body.get("ok"):
                return body
            err = str(body.get("error", "unknown_error"))
            if err == "ratelimited":
                self._gate.pause(30)
                continue
            raise SlackError(_explain(method, err, body))
        raise SlackError(f"Slack didn't answer {method} after {ATTEMPTS} tries; run fetch again later")

    def download(self, url, max_bytes: int) -> bytes | None:
        """A file from Slack's file host, with the token; None if it can't be had."""
        if not isinstance(url, str):
            return None
        host = urllib.parse.urlsplit(url)
        local = self._base != API and host.hostname in ("127.0.0.1", "localhost")
        if not local and (host.scheme != "https" or host.hostname not in ("files.slack.com", "slack-files.com")):
            return None  # the token goes to Slack's file host only
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self._token}"})
        for _attempt in range(3):
            if self.stop.is_set():
                raise Stopped
            self._gate.wait()
            if self.stop.is_set():
                raise Stopped
            try:
                with self._opener.open(req, timeout=60) as resp:
                    if not str(resp.headers.get("Content-Type", "")).startswith("image/"):
                        return None  # a sign-in page: the token lacks files:read
                    data = resp.read(max_bytes + 1)
                    return data if len(data) <= max_bytes else None
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    self._gate.pause(_retry_after(e.headers.get("Retry-After")))
                    continue
                return None
            except (SlackError, urllib.error.URLError, OSError, http.client.HTTPException):
                return None
        return None

    def pages(self, method: str, key: str, **params):
        cursor, seen = None, set()
        while True:
            body = self.call(method, limit=PAGE, cursor=cursor, **params)
            items = body.get(key)
            yield from items if isinstance(items, list) else []
            meta = body.get("response_metadata")
            cursor = meta.get("next_cursor") if isinstance(meta, dict) else None
            if not cursor or cursor in seen:
                return
            seen.add(cursor)


def _retry_after(value) -> float:
    try:
        wait = float(value)
    except (TypeError, ValueError):
        return 30.0
    return min(MAX_WAIT, max(1.0, wait))


def _explain(method: str, err: str, body: dict) -> str:
    if err in ("invalid_auth", "not_authed", "token_revoked", "token_expired", "account_inactive"):
        return "Slack rejected SLACK_TOKEN: it's missing, revoked or expired"
    if err == "missing_scope":
        need = body.get("needed") or SCOPES
        return f"the token lacks a scope for {method}: add {need} to the Slack app and reinstall it"
    if err in ("not_in_channel", "channel_not_found"):
        return "you're not a member of this channel: join it in Slack, then fetch again"
    return f"Slack error from {method}: {err}"


def list_channels(client: Client) -> list[dict]:
    """Public and private channels the token can see. Never DMs or group DMs."""
    out = []
    for c in client.pages(
        "conversations.list", "channels", types="public_channel,private_channel", exclude_archived="false"
    ):
        if not isinstance(c, dict) or c.get("is_im") or c.get("is_mpim") or not c.get("name") or not c.get("id"):
            continue
        out.append(c)
    return out


def fetch(
    client: Client,
    out_path: Path,
    wanted: list[str],
    since: date,
    until: date,
    progress: Callable[[str], None] = lambda s: None,
    lookback_days: int = LOOKBACK_DAYS,
    images: bool = False,
) -> FetchResult:
    """Slack channels alone into a zip at `out_path`."""
    with ExportWriter(out_path) as w:
        got = fetch_into(client, w, wanted, since, until, progress, lookback_days, images)
        w.finish(
            got.public, got.private_meta, got.users, about={"since": since.isoformat(), "until": until.isoformat()}
        )
    return got.result


@dataclass
class Fetched:
    result: FetchResult
    users: list[dict]  # Slack's user records, guests from other workspaces included
    public: list[dict]  # channels.json entries
    private_meta: list[dict]  # groups.json entries


def list_users(client: Client) -> list[dict]:
    """The workspace's members: what the other sources link people to."""
    return [u for u in client.pages("users.list", "members") if isinstance(u, dict) and u.get("id")]


def fetch_into(
    client: Client,
    w: ExportWriter,
    wanted: list[str],
    since: date,
    until: date,
    progress: Callable[[str], None] = lambda s: None,
    lookback_days: int = LOOKBACK_DAYS,
    images: bool = False,
    exclude: Exclude | None = None,
    users: list[dict] | None = None,
) -> Fetched:
    """Slack channels into an open writer; the caller finishes it (maybe with GitHub too)."""
    listed = list_channels(client)
    channels: dict[str, dict] = {}
    for c in listed:
        if c["name"] in channels and channels[c["name"]]["id"] != c["id"]:
            raise SlackError(f"two channels are named #{c['name']}; Sovittu can't tell them apart")
        channels[c["name"]] = c
    try:
        avail = {n: bool(c.get("is_archived")) for n, c in channels.items()}
        names = expand(wanted, (exclude or Exclude()).names(avail), avail, missing="not visible to this token")
    except SelectionError as e:
        raise SlackError(str(e)) from e
    start = datetime(since.year, since.month, since.day, tzinfo=timezone.utc).timestamp()
    end = (datetime(until.year, until.month, until.day, tzinfo=timezone.utc) + timedelta(days=1)).timestamp()

    users = list(users) if users is not None else list_users(client)
    known = {u["id"] for u in users}
    seen_people: set[str] = set()
    result = FetchResult(path=w.path)
    fetched = []
    # Channels are read CHANNEL_WORKERS at a time; results are written in the order
    # asked, so the zip is the same whatever finishes first.
    todo = [channels[n] for n in names]
    # Images wait on disk, not in memory, until their channel's turn to be written: a
    # private folder for this fetch, removed however the fetch ends.
    spool = Path(tempfile.mkdtemp(prefix="sovittu-images-")) if images else None
    try:
        for c, got in in_order(
            lambda c: _channel(client, c["id"], start, end, lookback_days * 86400, spool),
            todo,
            CHANNEL_WORKERS,
            "slack",
        ):
            name = c["name"]
            if isinstance(got, SlackError):
                result.skipped[name] = str(got)
                continue
            if isinstance(got, BaseException):
                raise got
            msgs, failed, pages, files, files_failed = got
            result.failed_threads += failed
            for m in msgs:
                seen_people.update(_people(m))
            w.messages(name, msgs)
            for fid, path in files:
                w.file(f"files/{fid}", path.read_bytes())
                path.unlink()
            result.images += len(files)
            result.images_failed += files_failed
            fetched.append(c)
            result.channels.append(name)
            result.private += bool(c.get("is_private"))
            result.messages += len(msgs)
            progress(
                f"#{name}: {len(msgs):,} message{'' if len(msgs) == 1 else 's'} "
                f"({pages} page{'s' if pages != 1 else ''} of history)"
                + (f" ({failed} thread{'s' if failed != 1 else ''} couldn't be read)" if failed else "")
            )
    except BaseException:
        client.stop.set()  # channels still being read stop at their next request or wait
        raise
    finally:
        if spool is not None:
            shutil.rmtree(spool, ignore_errors=True)

    # People Slack's user list doesn't include: guests from other organizations.
    def lookup(uid: str):
        try:
            return client.call("users.info", user=uid).get("user")
        except SlackError:
            return None

    lookups = sorted(seen_people - known)
    try:
        for _uid, u in in_order(lookup, lookups, LOOKUP_WORKERS, "slack-user"):
            if isinstance(u, BaseException):
                raise u
            if isinstance(u, dict) and u.get("id"):
                users.append(u)
                result.external_people += 1
            else:
                result.unknown_people += 1
    except BaseException:
        client.stop.set()
        raise
    if not fetched:
        why = "; ".join(f"#{n}: {w_}" for n, w_ in result.skipped.items())
        raise SlackError(f"nothing fetched, so no zip written ({why})")
    return Fetched(
        result,
        users,
        [_channel_meta(c) for c in fetched if not c.get("is_private")],
        [_channel_meta(c) for c in fetched if c.get("is_private")],
    )


def _channel(client: Client, channel_id: str, start: float, end: float, lookback: float, spool: Path | None):
    """One channel, read on a worker: (messages, threads that couldn't be read, pages
    of history, [(file id, path of the image in `spool`)], images that couldn't be
    had). Images are fetched only with a spool folder. Nothing is written to the zip
    here; the caller writes channels in the order asked."""
    msgs, failed, pages = _history(client, channel_id, start, end, lookback)
    files, files_failed = [], 0
    if spool is not None:
        folder = spool / re.sub(r"[^A-Za-z0-9]", "_", channel_id)
        kept: set[str] = set()
        for m in msgs:
            for f in m.get("files") or []:
                if not (isinstance(f, dict) and str(f.get("mimetype", "")).startswith("image/")):
                    continue
                fid = str(f.get("id") or "")
                if fid in kept:
                    continue  # the same file shared in two messages: written once
                data = client.download(f.get("url_private_download") or f.get("url_private"), MAX_IMAGE)
                if data is None or not fid.replace("_", "").isalnum():
                    files_failed += 1
                    continue
                folder.mkdir(exist_ok=True)
                path = folder / fid
                path.write_bytes(data)
                del data
                kept.add(fid)
                files.append((fid, path))
    return msgs, failed, pages, files, files_failed


def _history(client: Client, channel_id: str, start: float, end: float, lookback: float):
    """The channel's messages in [start, end), with every reply in the period of
    threads that started up to `lookback` seconds before it. Returns (messages,
    threads that couldn't be read, pages of history read)."""
    out: dict[str, dict] = {}
    parents: list[dict] = []
    pages = [0]
    for m in _history_pages(client, channel_id, start - lookback, end - 1e-6, pages):
        if not isinstance(m, dict) or not m.get("ts"):
            continue
        t = _t(m["ts"])
        if t is None:
            continue
        if start <= t < end:
            out[m["ts"]] = m
        if m.get("reply_count") and m.get("thread_ts"):
            latest_reply = _t(m.get("latest_reply")) or end
            if latest_reply >= start:  # a thread with replies in the period
                parents.append(m)
    failed = 0
    for p in parents:
        try:
            for r in client.pages(
                "conversations.replies",
                "messages",
                channel=channel_id,
                ts=p["thread_ts"],
                oldest=f"{start:.6f}",
                latest=f"{end - 1e-6:.6f}",
                inclusive="true",
            ):
                if isinstance(r, dict) and r.get("ts") and (t := _t(r["ts"])) is not None and start <= t < end:
                    out.setdefault(r["ts"], r)
        except SlackError:
            failed += 1  # the channel's other messages still count
    return sorted(out.values(), key=lambda m: float(m["ts"])), failed, pages[0]


def _history_pages(client: Client, channel_id: str, oldest: float, latest: float, counter: list[int] | None = None):
    """Every message in [oldest, latest], newest first. Follows Slack's cursor; if
    Slack says there's more but sends no cursor, steps back from the oldest
    message seen instead of stopping early."""
    cursor, seen_cursors = None, set()
    while True:
        body = client.call(
            "conversations.history",
            channel=channel_id,
            limit=PAGE,
            cursor=cursor,
            oldest=f"{oldest:.6f}",
            latest=f"{latest:.6f}",
            inclusive="true" if cursor is None else None,
        )
        if counter is not None:
            counter[0] += 1
        msgs = [m for m in body.get("messages") or [] if isinstance(m, dict)]
        yield from msgs
        meta = body.get("response_metadata")
        nxt = meta.get("next_cursor") if isinstance(meta, dict) else None
        if not msgs or not (body.get("has_more") or nxt):
            break
        if nxt and nxt not in seen_cursors:
            seen_cursors.add(nxt)
            cursor = nxt
            continue
        oldest_seen = min((t for m in msgs if (t := _t(m.get("ts"))) is not None), default=None)
        if oldest_seen is None or oldest_seen >= latest:
            break
        cursor, latest = None, oldest_seen - 1e-6  # step back past what we have


def _t(ts) -> float | None:
    try:
        return float(ts)
    except (TypeError, ValueError):
        return None


def _people(m: dict) -> set[str]:
    ids = {m["user"]} if isinstance(m.get("user"), str) else set()
    ids.update(u for u in m.get("reply_users") or [] if isinstance(u, str))
    if isinstance(m.get("text"), str):
        ids.update(_MENTION.findall(m["text"]))
    return {i for i in ids if i[:1] in "UW"}


def _channel_meta(c: dict) -> dict:
    return {
        "id": c["id"],
        "name": c["name"],
        "is_archived": bool(c.get("is_archived")),
        "is_private": bool(c.get("is_private")),
        "created": c.get("created"),
    }

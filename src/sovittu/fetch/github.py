"""`sovittu fetch --repos`: pull requests and issues from GitHub, written as channels.

Each repository becomes a channel named `gh.<owner>.<repo>` (Slack names can't
hold a dot, so it never clashes with a Slack channel), and each pull request or
issue becomes a thread in it:

- the opening post: "Pull request #12: <title>" (or "Issue #12: …") and its description;
- replies: conversation comments, review comments (with the file they're on) and
  reviews ("Approved the pull request: …", "Requested changes: …");
- the outcome, as a message from GitHub: "Merged pull request #12: <title> <url>",
  "Closed pull request #12 without merging", "Closed issue #12 as completed" or
  "… as not planned". A merge is the strongest sign a decision was carried out,
  and the merged PR's link is what the evidence step counts.

`audit` then reads these like any channel: the same pseudonyms, leak check,
extraction and evidence. A decision made in Slack and shipped in a PR is linked
by its subject, as with any other channel.

Privacy:
- The token comes from GITHUB_TOKEN or GH_TOKEN, or from the GitHub CLI's
  github.com login (`gh auth token --hostname github.com`, never an Enterprise
  host's). It goes only to https://api.github.com in a header and is never
  printed; a redirect is followed only on that host (a renamed repository).
- Only the repositories you choose are read, and only items updated in the period.
- Bots (Dependabot, CI, preview deploys) are skipped: their posts are noise.
- Every person who wrote, was @mentioned, owns a personal repository or appears
  in a github.com link is looked up (`/users/<login>`), so their login and profile
  name are replaced in the text; @mentions become ID markup at fetch time (see
  `_People`). Someone whose GitHub profile name matches exactly one Slack
  member's full name is treated as that member, so they keep one pseudonym.
- Images in descriptions become "[image: …]" notes; they aren't downloaded.
"""

from __future__ import annotations

import contextlib
import http.client
import json
import os
import re
import shutil
import subprocess
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from sovittu.fetch.messages import (
    Stamps,
    clean_body,
    counted,
    digits,
    message,
    one_line,
    parse_time,
)
from sovittu.fetch.pool import Gate, Stopped
from sovittu.fetch.pool import in_order as _in_order
from sovittu.fetch.writer import ExportWriter
from sovittu.inputs.channels import Exclude, SelectionError, expand

API = "https://api.github.com"
PAGE = 100
ATTEMPTS = 6
MAX_WAIT = 900  # longest wait for a rate limit reset, in seconds
REPO_WORKERS = 8  # repositories read at the same time; GitHub's secondary limits dislike many more
MAX_LOOKUPS = 500  # people looked up per fetch
REVIEW_BATCH = 50  # pull requests whose reviews one GraphQL query asks for
REVIEW_PAGE = 100  # reviews per pull request per query (GitHub's most)
_TOKEN = re.compile(r"(gh[pousr]_[A-Za-z0-9]{20,255}|github_pat_[A-Za-z0-9_]{20,255}|[0-9a-f]{40})")
_LOCAL = re.compile(r"http://(127\.0\.0\.1|localhost)(:\d+)?(/.*)?")
_LOGIN = re.compile(r"(?<![\w/@.`-])@([A-Za-z0-9](?:[A-Za-z0-9_-]{0,38}))(?![\w/-])")
GITHUB_BOT = "GitHub"


class GitHubError(Exception):
    pass


class _SameHostRedirect(urllib.request.HTTPRedirectHandler):
    """GitHub redirects a renamed repository to its new address on the same API
    host; following that is safe. A redirect anywhere else is refused, so the
    token never leaves the API."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urllib.parse.urlsplit(req.full_url), urllib.parse.urlsplit(newurl)
        if (new.scheme, new.netloc) != (old.scheme, old.netloc):
            raise GitHubError(f"GitHub answered with a redirect to another host (HTTP {code}); refusing to follow it")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def find_token() -> tuple[str, str]:
    """(token, where it came from). GITHUB_TOKEN first, then the GitHub CLI."""
    for var in ("GITHUB_TOKEN", "GH_TOKEN"):
        env = os.environ.get(var, "").strip()
        if env:
            return env, var
    gh = shutil.which("gh")
    if gh:
        try:
            out = subprocess.run(
                [gh, "auth", "token", "--hostname", "github.com"], capture_output=True, text=True, timeout=10
            )
            tok = out.stdout.strip()
            if out.returncode == 0 and tok:
                return tok, "the GitHub CLI (gh)"
        except (OSError, subprocess.SubprocessError):
            pass
    return "", ""


class Client:
    def __init__(self, token: str, base: str | None = None, sleep: Callable[[float], None] | None = None):
        token = (token or "").strip()
        if not token:
            raise GitHubError(
                "no GitHub token: set GITHUB_TOKEN to a read-only token, or sign in with "
                "`gh auth login`; see docs/github.md"
            )
        if not _TOKEN.fullmatch(token):
            raise GitHubError(
                "the GitHub token doesn't look like one (ghp_…, github_pat_…, gho_…); "
                "check for stray characters around it"
            )
        base = (base or os.environ.get("SOVITTU_GITHUB_API") or API).rstrip("/")
        if base != API and not _LOCAL.fullmatch(base):  # a local server, for tests only
            raise GitHubError("SOVITTU_GITHUB_API may only point at a local test server")
        self._token = token
        self._base = base
        # Waits end early once the fetch stops, so a rate-limit wait doesn't hold up Ctrl-C.
        self._sleep = sleep or (lambda secs: self.stop.wait(secs))
        self._opener = urllib.request.build_opener(_SameHostRedirect())
        self.calls = 0
        self._calls_lock = threading.Lock()  # repositories are read at the same time
        self.stop = threading.Event()
        self._gate = Gate(lambda secs: self._sleep(secs))  # a rate limit holds every worker

    def _url(self, path: str, params: dict) -> str:
        q = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        return f"{self._base}{path}" + (f"?{q}" if q else "")

    def get(self, path_or_url: str, **params):
        """(JSON body, response headers). Paths only; `pages` follows GitHub's own links."""
        url = path_or_url if path_or_url.startswith(self._base + "/") else self._url(path_or_url, params)
        if not url.startswith(self._base + "/"):
            raise GitHubError("refusing to send the token outside the GitHub API")
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {self._token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "sovittu",
            },
        )
        return self._send(req, url)

    def graphql(self, query: str, variables: dict) -> tuple[dict, list[dict]]:
        """(data, errors) of a GraphQL query, on the same host as the REST calls.

        GraphQL answers HTTP 200 even when parts failed: those come back in
        `errors`, each with the `path` it left empty, for the caller to judge.
        A query with no data at all is retried, then an error."""
        req = urllib.request.Request(
            f"{self._base}/graphql",
            method="POST",
            data=json.dumps({"query": query, "variables": variables}).encode(),
            headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
                "User-Agent": "sovittu",
            },
        )
        why = "no data"
        for attempt in range(ATTEMPTS):
            body, headers = self._send(req, f"{self._base}/graphql")
            body = body if isinstance(body, dict) else {}
            errors = [e for e in body.get("errors") or [] if isinstance(e, dict)]
            if any(e.get("type") == "RATE_LIMITED" for e in errors):
                if attempt == ATTEMPTS - 1:
                    raise RateLimited(
                        "GitHub's GraphQL rate limit didn't reset after several waits; run fetch again later"
                    )
                if not self._wait_for_limit(headers):
                    self._gate.pause(60)
                continue
            if isinstance(body.get("data"), dict):
                return body["data"], errors
            # No data at all, often a query timeout: wait a little and ask again.
            why = ", ".join(sorted({str(e.get("type") or "error") for e in errors})) or why
            if attempt < ATTEMPTS - 1:
                self._sleep(min(60, 2**attempt))
        raise GitHubError(f"GitHub's GraphQL API didn't answer the query ({why})")

    def _send(self, req: urllib.request.Request, url: str):
        for attempt in range(ATTEMPTS):
            if self.stop.is_set():  # the fetch is over (an error elsewhere, Ctrl-C): no more requests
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
                if e.code in (403, 429) and self._wait_for_limit(e.headers):
                    continue
                if e.code >= 500:
                    self._sleep(min(60, 2**attempt))
                    continue
                raise GitHubError(_explain(e.code, url[len(self._base) :].split("?")[0])) from e
            except (urllib.error.URLError, OSError, http.client.HTTPException):
                self._sleep(min(60, 2**attempt))
                continue
            except json.JSONDecodeError as e:
                raise GitHubError("GitHub's answer wasn't JSON") from e
        raise GitHubError("GitHub didn't answer after several tries; run fetch again later")

    def _wait_for_limit(self, headers) -> bool:
        """Sleep through a rate limit and say so; False if this isn't one."""
        retry = headers.get("Retry-After")
        if retry:
            try:
                self._gate.pause(min(MAX_WAIT, max(1.0, float(retry))))
                return True
            except ValueError:
                pass
        if headers.get("X-RateLimit-Remaining") == "0":
            try:
                wait = float(headers.get("X-RateLimit-Reset", "0")) - time.time() + 1
            except ValueError:
                wait = 60
            if wait > MAX_WAIT:
                raise RateLimited(f"GitHub's rate limit resets in {int(wait // 60)} minutes; run fetch again then")
            self._gate.pause(max(1.0, wait))
            return True
        return False

    def pages(self, path: str, **params):
        url, seen = self._url(path, {"per_page": PAGE, **params}), set()
        while url and url not in seen:
            seen.add(url)
            body, headers = self.get(url)
            yield from body if isinstance(body, list) else []
            url = _next_link(headers.get("Link", ""))


def _next_link(link: str) -> str | None:
    for part in link.split(","):
        m = re.match(r'\s*<([^>]+)>\s*;\s*rel="next"', part)
        if m:
            return m[1]
    return None


def _explain(code: int, path: str) -> str:
    if code == 401:
        return "GitHub rejected the token: it's missing, revoked or expired"
    if code == 403:
        return (
            f"the token isn't allowed to read {path}: give it read access to that repository's issues and pull requests"
        )
    if code == 404:
        return f"{path} wasn't found, or the token can't see it"
    return f"GitHub answered HTTP {code} to {path}"


def whoami(client: Client) -> str:
    body, _ = client.get("/user")
    return str(body.get("login", "?")) if isinstance(body, dict) else "?"


def list_repos(client: Client) -> list[dict]:
    """Repositories the token can read, most recently pushed first."""
    out, seen = [], set()
    for r in client.pages("/user/repos", sort="pushed", affiliation="owner,collaborator,organization_member"):
        if isinstance(r, dict) and isinstance(r.get("full_name"), str) and r["full_name"] not in seen:
            seen.add(r["full_name"])
            out.append(r)
    return out


def channel_name(full_name: str) -> str:
    return "gh." + full_name.replace("/", ".", 1)


@dataclass
class GitHubResult:
    repos: list[str] = field(default_factory=list)
    archived: list[str] = field(default_factory=list)  # channel names of archived repositories fetched
    private: int = 0
    pulls: int = 0
    issues: int = 0
    comments: int = 0
    merged: int = 0
    bots_skipped: int = 0
    people: int = 0
    linked: int = 0  # people matched to a Slack member by name
    unknown_people: int = 0
    skipped: dict[str, str] = field(default_factory=dict)  # repo → why
    users: list[dict] = field(default_factory=list)
    handles: dict[str, list[str]] = field(default_factory=dict)  # Slack member ID → GitHub logins
    public: list[dict] = field(default_factory=list)
    private_meta: list[dict] = field(default_factory=list)


class RateLimited(GitHubError):
    """Stops the whole fetch: every later request would fail the same way."""


def fetch_into(
    client: Client,
    w: ExportWriter,
    wanted: list[str],
    since: date,
    until: date,
    progress: Callable[[str], None] = lambda s: None,
    slack_users: list[dict] | None = None,
    repos: list[dict] | None = None,
    exclude: Exclude | None = None,
) -> GitHubResult:
    repos = repos if repos is not None else list_repos(client)
    by_name = {r["full_name"]: r for r in repos}
    # GitHub's list can leave out repositories the token can still read (some
    # organization and team grants): ask for each plain name it didn't list.
    for w_ in wanted:
        w_ = w_.strip()
        if "/" in w_ and w_ not in by_name and not any(ch in w_ for ch in "*?["):
            try:
                body, _ = client.get(f"/repos/{w_}")
            except RateLimited:
                raise
            except GitHubError:
                continue
            if isinstance(body, dict) and isinstance(body.get("full_name"), str):
                by_name[w_] = body
                if body["full_name"].casefold() != w_.casefold():
                    progress(f"{w_} is now {body['full_name']} on GitHub: fetching it under its new name")
    try:
        avail = {n: bool(r.get("archived")) for n, r in by_name.items()}
        names = expand(
            wanted,
            (exclude or Exclude()).names(avail),
            avail,
            missing="not visible to this GitHub token",
            option="--repos",
        )
    except SelectionError as e:
        raise GitHubError(str(e)) from e
    start = datetime(since.year, since.month, since.day, tzinfo=timezone.utc)
    end = start + timedelta(days=(until - since).days + 1)
    res = GitHubResult()
    people = _People(client, slack_users or [], res)
    todo, done = [], set()
    for asked in names:
        r = by_name[asked]
        full = r["full_name"]
        if full.casefold() in done:  # asked twice (old and new name, or `all` and a name)
            continue
        done.add(full.casefold())
        owner = r.get("owner") if isinstance(r.get("owner"), dict) else {}
        if owner.get("type") == "User" and owner.get("login"):
            people.person(str(owner["login"]))  # a personal repository's name carries its owner's login
        todo.append(r)
    # Repositories are read REPO_WORKERS at a time; results are written in the order
    # asked, so the zip is the same whatever finishes first.
    try:
        for r, got in _in_order(lambda r: _repo(client, r["full_name"], start, end, people), todo, REPO_WORKERS):
            full = r["full_name"]
            try:
                if isinstance(got, BaseException):
                    raise got
                msgs, counts = got
            except RateLimited:
                raise
            except GitHubError as e:
                res.skipped[full] = str(e)
                continue
            name = channel_name(full)
            w.messages(name, msgs)
            meta = {
                "id": f"R{r.get('id') or digits(full)}",
                "name": name,
                "is_archived": bool(r.get("archived")),
                "is_private": bool(r.get("private")),
                "created": 0,
            }
            (res.private_meta if r.get("private") else res.public).append(meta)
            res.repos.append(full)
            if r.get("archived"):
                res.archived.append(name)
            res.private += bool(r.get("private"))
            for k in ("pulls", "issues", "comments", "merged"):
                setattr(res, k, getattr(res, k) + counts[k])
            progress(
                f"{full}: {counted(counts['pulls'], 'pull request')}, {counted(counts['issues'], 'issue')}, "
                f"{counted(counts['comments'], 'comment')}"
            )
    except BaseException:
        client.stop.set()  # repositories still being read stop at their next request or wait
        raise
    # People are registered as repositories first meet them, which varies with timing.
    res.users.sort(key=lambda u: u["id"])
    for logins in res.handles.values():
        logins.sort()
    res.handles = dict(sorted(res.handles.items()))
    if not res.repos:
        why = "; ".join(f"{n}: {e}" for n, e in res.skipped.items())
        raise GitHubError(f"no repository fetched ({why})")
    return res


def _repo(client: Client, full: str, start: datetime, end: datetime, people: _People):
    """A repository's pull requests and issues as threads, with only the messages
    inside [start, end) kept. Every reply carries its item's title as
    `sovittu_subject`, so a conversation whose opening post is outside the period
    (or outside a narrower audit) still has its subject."""
    since_iso = start.strftime("%Y-%m-%dT%H:%M:%SZ")
    lo, hi = start.timestamp(), end.timestamp()
    stamps = Stamps()
    threads: dict[int, dict] = {}  # number → opening post
    kinds: dict[str, str] = {}  # opening post ts → "pulls" | "issues"
    out: list[dict] = []
    merged = 0
    pulls: dict[int, tuple[str, str]] = {}  # number → (opening post ts, subject)

    def keep(m: dict | None) -> bool:
        if m and lo <= float(m["ts"]) < hi:
            out.append(m)
            return True
        return False

    for it in client.pages(f"/repos/{full}/issues", state="all", since=since_iso, sort="updated", direction="asc"):
        if not isinstance(it, dict) or not isinstance(it.get("number"), int):
            continue
        if _is_bot(it.get("user")):
            people.count_bot()
            continue
        created = parse_time(it.get("created_at"))
        if created is None or created >= hi:
            continue  # opened after the period: nothing of it is in the period
        is_pr = isinstance(it.get("pull_request"), dict)
        n = it["number"]
        title = people.markup(one_line(it.get("title")))
        kind = "Pull request" if is_pr else "Issue"
        subject = f"{kind} #{n}: {title}"
        ts = stamps.at(it.get("created_at"), f"{n}")
        parent = message(
            ts,
            ts,
            people.author(it.get("user")),
            f"{subject}\n{people.markup(clean_body(it.get('body')))}",
            it.get("reactions"),
        )
        threads[n] = parent
        kinds[ts] = "pulls" if is_pr else "issues"
        keep(parent)

        def reply(m, subject=subject):
            if m:
                m["sovittu_subject"] = subject
            return keep(m)

        merged_at = (it.get("pull_request") or {}).get("merged_at") if is_pr else None
        if merged_at:
            url = (it.get("pull_request") or {}).get("html_url") or it.get("html_url") or ""
            people.urls(url)
            merged += reply(
                _event(stamps.at(merged_at, f"{n}:merged"), ts, f"Merged pull request #{n}: {title} {url}".strip())
            )
        elif it.get("state") == "closed" and it.get("closed_at"):
            if is_pr:
                text = f"Closed pull request #{n} without merging: {title}"
            elif it.get("state_reason") == "not_planned":
                text = f"Closed issue #{n} as not planned: {title}"
            else:
                text = f"Closed issue #{n} as completed: {title}"
            reply(_event(stamps.at(it["closed_at"], f"{n}:closed"), ts, text))
        if is_pr:
            pulls[n] = (ts, subject)

    # Reviews for every pull request at once: 50 per GraphQL query, not one REST call each.
    for n, reviews in _reviews(client, full, list(pulls)).items():
        ts, subject = pulls[n]
        for rv in reviews:
            if not isinstance(rv, dict) or _is_bot(rv.get("user")):
                continue
            at = parse_time(rv.get("submitted_at"))
            if at is None or not lo <= at < hi:
                continue
            body = people.markup(clean_body(rv.get("body")))
            state = rv.get("state")
            if state == "APPROVED":
                text = "Approved the pull request" + (f": {body}" if body else "")
            elif state == "CHANGES_REQUESTED":
                text = "Requested changes" + (f": {body}" if body else "")
            elif body:
                text = f"Review: {body}"
            else:
                continue
            m = message(
                stamps.at(rv.get("submitted_at"), f"{n}:r{rv.get('id')}"), ts, people.author(rv.get("user")), text
            )
            if m:
                m["sovittu_subject"] = subject
                keep(m)

    for path, field_ in (
        (f"/repos/{full}/issues/comments", "issue_url"),
        (f"/repos/{full}/pulls/comments", "pull_request_url"),
    ):
        for c in client.pages(path, since=since_iso, sort="updated", direction="asc"):
            if not isinstance(c, dict):
                continue
            if _is_bot(c.get("user")):
                people.count_bot()
                continue
            at = parse_time(c.get("created_at"))
            if at is None or not lo <= at < hi:
                continue
            try:
                n = int(str(c.get(field_, "")).rstrip("/").rsplit("/", 1)[-1])
            except ValueError:
                continue
            parent = threads.get(n)
            if parent is None:
                continue  # its item was a bot's, or opened after the period
            body = people.markup(clean_body(c.get("body")))
            if not body:
                continue
            if field_ == "pull_request_url" and c.get("path"):
                body = f"(on {c['path']}) {body}"
            m = message(
                stamps.at(c.get("created_at"), f"{n}:c{c.get('id')}"),
                parent["ts"],
                people.author(c.get("user")),
                body,
                c.get("reactions"),
            )
            m["sovittu_subject"] = parent["text"].split("\n", 1)[0]
            keep(m)
    out.sort(key=lambda m: float(m["ts"]))
    active = {m.get("thread_ts") for m in out}
    counts = {
        "pulls": sum(1 for t, k in kinds.items() if k == "pulls" and t in active),
        "issues": sum(1 for t, k in kinds.items() if k == "issues" and t in active),
        "comments": sum(1 for m in out if m.get("thread_ts") != m["ts"] and m.get("user")),
        "merged": merged,
    }
    for p in threads.values():
        p["reply_count"] = sum(1 for m in out if m.get("thread_ts") == p["ts"] and m["ts"] != p["ts"])
    return out, counts


_REVIEW_FIELDS = (
    "pageInfo { hasNextPage endCursor } nodes { databaseId state body submittedAt "
    "fullDatabaseId author { __typename login } }"
)


def _reviews(client: Client, full: str, numbers: list[int]) -> dict[int, list[dict]]:
    """Each pull request's reviews, in the REST API's shape, REVIEW_BATCH pull
    requests per GraphQL query; one with more than REVIEW_PAGE reviews comes
    back for the rest in a later query."""
    owner, name = full.split("/", 1)
    out: dict[int, list[dict]] = {n: [] for n in numbers}
    todo: list[tuple[int, str | None]] = [(n, None) for n in numbers]
    size = REVIEW_BATCH
    while todo:
        batch, todo = todo[:size], todo[size:]
        parts = [
            f"p{n}: pullRequest(number: {int(n)}) {{ reviews(first: {REVIEW_PAGE}"
            + (f", after: {json.dumps(after)}" if after else "")
            + f") {{ {_REVIEW_FIELDS} }} }}"
            for n, after in batch
        ]
        try:
            data, errors = client.graphql(
                "query($owner: String!, $name: String!) { repository(owner: $owner, "
                "name: $name) { " + " ".join(parts) + " } }",
                {"owner": owner, "name": name},
            )
        except RateLimited:
            raise
        except GitHubError:
            if size == 1:
                raise
            size = max(1, size // 2)  # too big to answer in time: ask for fewer at once
            todo = batch + todo
            continue
        repo = data.get("repository")
        if not isinstance(repo, dict):  # listed through REST, yet GraphQL can't see it: don't drop reviews quietly
            raise GitHubError(
                f"GitHub's GraphQL API can't read {full} with this token, so its reviews can't be "
                "fetched (for an organization with SSO, authorize the token for it)"
            )
        gone: set[str] = set()  # aliases GitHub says don't exist (a pull request deleted meanwhile)
        for e in errors:
            path = e.get("path") if isinstance(e.get("path"), list) else []
            if e.get("type") == "NOT_FOUND" and len(path) == 2 and path[0] == "repository":
                gone.add(str(path[1]))
            elif not path or path[0] == "repository":  # anything else would quietly drop reviews
                raise GitHubError(
                    f"GitHub's GraphQL API couldn't read some reviews of {full} "
                    f"({e.get('type') or 'error'}); run fetch again"
                )
        for n, _ in batch:
            if f"p{n}" in gone:
                continue
            pr = repo.get(f"p{n}") if isinstance(repo.get(f"p{n}"), dict) else {}
            conn = pr.get("reviews") if isinstance(pr.get("reviews"), dict) else {}
            out[n] += [_rest_review(rv) for rv in conn.get("nodes") or [] if isinstance(rv, dict)]
            page = conn.get("pageInfo") if isinstance(conn.get("pageInfo"), dict) else {}
            if page.get("hasNextPage"):
                if not isinstance(page.get("endCursor"), str):
                    raise GitHubError(f"GitHub's GraphQL API gave no way to the rest of #{n}'s reviews in {full}")
                todo.append((n, page["endCursor"]))
    return out


def _rest_review(rv: dict) -> dict:
    a = rv.get("author")
    user = None  # a deleted account, as in the REST API
    if isinstance(a, dict) and a.get("login"):
        # Only a User is a person. Bots, apps and Mannequins (placeholders from an
        # import, whose login may belong to someone else) are skipped like bots.
        user = {"login": a["login"], "type": "User" if a.get("__typename") == "User" else "Bot"}
    rid = rv.get("fullDatabaseId") or rv.get("databaseId")  # fullDatabaseId: a BigInt, sent as a string
    with contextlib.suppress(TypeError, ValueError):
        rid = int(rid)
    return {
        "id": rid,
        "user": user,
        "state": rv.get("state"),
        "body": rv.get("body"),
        "submitted_at": rv.get("submittedAt"),
    }


def _event(ts: str | None, thread_ts: str, text: str) -> dict | None:
    if ts is None:
        return None
    return {
        "type": "message",
        "subtype": "bot_message",
        "bot_id": "BGITHUB",
        "username": GITHUB_BOT,
        "ts": ts,
        "thread_ts": thread_ts,
        "text": text,
    }


def _is_bot(user) -> bool:
    if not isinstance(user, dict):
        return True  # a deleted account ("ghost") or an app: nothing to attribute
    return user.get("type") == "Bot" or str(user.get("login", "")).endswith("[bot]")


# Paths on github.com that aren't accounts.
_NOT_ACCOUNTS = frozenset(
    {
        "orgs",
        "settings",
        "features",
        "apps",
        "marketplace",
        "sponsors",
        "topics",
        "search",
        "notifications",
        "pulls",
        "issues",
        "explore",
        "login",
        "about",
        "pricing",
        "enterprise",
        "collections",
        "trending",
        "new",
        "organizations",
        "users",
        "codespaces",
        "security",
        "site",
        "contact",
        "github",
        "user-attachments",
        "advisories",
        "readme",
        "events",
    }
)
_URL_ACCOUNT = re.compile(r"(?i)\bgithub\.com/([A-Za-z0-9](?:[A-Za-z0-9_-]{0,38}))(?=[/?#\s)\]>\"']|$)")
_CODE = re.compile(r"```.*?(?:```|\Z)|`[^`\n]*`", re.S)


class _People:
    """GitHub accounts as Slack-shaped users, each looked up once.

    - A person's login is their handle (never split at hyphens, so `carol-api`
      doesn't make "api" a name); their profile name is their real name.
    - @mentions become Slack mention markup (`<@ID>`) here, at fetch time, so they
      are replaced by ID whatever their case or spelling and whatever period audit
      reads. Mentions inside code (`@param`, `@Override`) are left alone.
    - Only real people count: an organization, a bot, or a name GitHub doesn't
      know is not registered, so words such as "media" never become names.
    - Someone whose profile name is exactly one Slack member's full name (two
      words or more) is that member: their login is written to `handles` for that
      member's ID, so they keep one pseudonym.
    - Logins met only in github.com links (forks, profiles) are registered too, so
      the name rewriting catches them inside the link."""

    def __init__(self, client: Client, slack_users: list[dict], res: GitHubResult):
        self.client, self.res = client, res
        self._lock = threading.RLock()
        self.slack: dict[str, str] = {}
        dup: set[str] = set()
        for u in slack_users:
            if not isinstance(u, dict) or u.get("is_bot") or u.get("deleted"):
                continue
            p = u.get("profile") if isinstance(u.get("profile"), dict) else {}
            name = _fold(p.get("real_name") or u.get("real_name"))
            if len(name.split()) < 2:
                continue  # one-word names are too common to match on
            if name in self.slack:
                dup.add(name)
            self.slack[name] = u["id"]
        for d in dup:
            del self.slack[d]
        self.known: dict[str, str | None] = {}  # login (folded) → user ID, None if not a person

    def author(self, user) -> str:
        if not isinstance(user, dict) or not user.get("login"):
            return ""
        return self.person(str(user["login"]), sure=user.get("type") == "User") or ""

    def markup(self, text: str) -> str:
        if not text:
            return text
        self.urls(text)
        out, at = [], 0
        for m in _CODE.finditer(text):
            out.append(self._mentions(text[at : m.start()]))
            out.append(m[0])
            at = m.end()
        out.append(self._mentions(text[at:]))
        return "".join(out)

    def _mentions(self, s: str) -> str:
        def sub(m: re.Match) -> str:
            uid = self.person(m[1])
            return f"<@{uid}>" if uid else m[0]

        return _LOGIN.sub(sub, s)

    def urls(self, text: str) -> None:
        for login in _URL_ACCOUNT.findall(text or ""):
            if login.casefold() not in _NOT_ACCOUNTS:
                self.person(login)

    def count_bot(self) -> None:
        with self._lock:
            self.res.bots_skipped += 1

    def person(self, login: str, sure: bool = False) -> str | None:
        """The user ID for a login, looking it up once; None if it isn't a person.
        `sure`: GitHub already said it's a user (an author), so a failed lookup
        still registers the login. Repositories are fetched at the same time: one
        lookup at a time, so a login is looked up and registered once."""
        with self._lock:
            return self._person(login, sure)

    def _person(self, login: str, sure: bool) -> str | None:
        key = login.casefold()
        if key in self.known:
            return self.known[key]
        body = None
        # Past MAX_LOOKUPS, logins are no longer looked up, and which ones those are depends
        # on the order repositories (read at the same time) first meet them: a fetch of more
        # than MAX_LOOKUPS people may differ between runs. Making it fixed would mean
        # collecting every login first and looking them up in sorted order.
        if len(self.known) < MAX_LOOKUPS:
            try:
                body, _ = self.client.get(f"/users/{urllib.parse.quote(login)}")
            except RateLimited:
                raise
            except GitHubError:
                body = None
        if not isinstance(body, dict) or not body.get("login"):
            if not sure:
                self.known[key] = None  # a team, a typo, a decorator: not a person
                return None
            self.res.unknown_people += 1
            body = {"login": login, "id": digits(login), "name": "", "type": "User"}
        if body.get("type") != "User":
            self.known[key] = None
            return None
        login = str(body["login"])
        name = str(body.get("name") or "").strip()
        slack_id = self.slack.get(_fold(name)) if name else None
        if slack_id:
            self.res.linked += 1
            self.res.handles.setdefault(slack_id, []).append(login)
            uid = slack_id
        else:
            uid = f"GH{body.get('id')}"
            self.res.users.append(
                {"id": uid, "name": login, "real_name": name, "profile": {"real_name": name, "display_name": ""}}
            )
        self.known[key] = uid
        self.res.people += 1
        return uid


def _fold(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or ""))
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).casefold().split())

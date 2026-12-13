"""`sovittu fetch --linear` against a fake Linear GraphQL API."""

import json
import sys
import threading
import time
import zipfile
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import ClassVar

import pytest

from sovittu.fetch import linear as linear_api
from sovittu.fetch.writer import ExportWriter

KEY = "lin_api_" + "a" * 40


def user(i, name, display, email=None, app=False):
    return {"id": i, "name": name, "displayName": display, "email": email, "active": True, "app": app}


SARAH = user("u-sarah", "Sarah Lee", "sarah", "sarah@acme.test")
WILL = user("u-will", "Will Kim", "will.k", "will@acme.test")
OLGA = user("u-olga", "Olga Petrova", "olgap", "olga@acme.test")
DMITRI = user("u-dmitri", "Dmitri Volkov", "dmitri", "dmitri@acme.test")
BOT = user("u-bot", "Deploy Bot", "deploybot", None, app=True)
TEAMS = [
    {"id": "t1", "key": "ENG", "name": "Engineering", "private": False, "archivedAt": None},
    {"id": "t2", "key": "SEC", "name": "Security", "private": True, "archivedAt": None},
    {"id": "t3", "key": "OLD", "name": "Legacy", "private": False, "archivedAt": "2025-01-01T00:00:00Z"},
]
USERS = [SARAH, WILL, OLGA, DMITRI, BOT]


def comment(i, by, at, body, bot=False):
    return {
        "id": i,
        "body": body,
        "createdAt": at,
        "user": None if bot else by,
        "botActor": {"name": "Zap"} if bot else None,
    }


ISSUES = [
    {
        "team": "t1",
        "updatedAt": "2026-03-12T10:00:00Z",
        "id": "i1",
        "identifier": "ENG-1",
        "title": "Move the job queue to SQS",
        "description": "<!-- template -->\nWe decided on SQS. cc @dmitri\n![queue diagram](https://uploads.linear.app/x.png)",
        "url": "https://linear.app/acme/issue/ENG-1",
        "createdAt": "2026-03-10T09:00:00Z",
        "completedAt": "2026-03-12T09:00:00Z",
        "canceledAt": None,
        "creator": SARAH,
        "botActor": None,
        "comments": [
            comment("c1", WILL, "2026-03-11T09:00:00Z", "LGTM, @sarah ship it"),
            comment("c2", None, "2026-03-11T09:01:00Z", "Synced from Slack", bot=True),
            comment("c3", OLGA, "2026-03-11T09:02:00Z", "Do we need a dead-letter queue?"),
            comment("c4", WILL, "2027-06-01T09:00:00Z", "reopened talk, after the period"),
            comment("c5", BOT, "2026-03-11T09:03:00Z", "Deployed"),
        ],
    },
    {
        "team": "t1",
        "updatedAt": "2026-04-03T10:00:00Z",
        "id": "i2",
        "identifier": "ENG-2",
        "title": "Rate limiting design",
        "description": "Old proposal",
        "url": "https://linear.app/acme/issue/ENG-2",
        "createdAt": "2025-11-01T09:00:00Z",
        "completedAt": None,
        "canceledAt": "2026-04-03T09:00:00Z",
        "creator": WILL,
        "botActor": None,
        "comments": [comment("c6", OLGA, "2026-04-02T09:00:00Z", "Agreed: token bucket, 100 per minute")],
    },
    {
        "team": "t1",
        "updatedAt": "2026-05-01T10:00:00Z",
        "id": "i3",
        "identifier": "ENG-3",
        "title": "Bump lodash",
        "description": "Opened by an integration",
        "url": "u",
        "createdAt": "2026-05-01T09:00:00Z",
        "completedAt": None,
        "canceledAt": None,
        "creator": None,
        "botActor": {"name": "Dependabot"},
        "comments": [comment("c7", WILL, "2026-05-02T09:00:00Z", "belongs to a skipped issue")],
    },
    {
        "team": "t1",
        "updatedAt": "2027-01-02T10:00:00Z",
        "id": "i4",
        "identifier": "ENG-4",
        "title": "Next year",
        "description": "later",
        "url": "u",
        "createdAt": "2027-01-02T09:00:00Z",
        "completedAt": None,
        "canceledAt": None,
        "creator": SARAH,
        "botActor": None,
        "comments": [],
    },
    {
        "team": "t1",
        "updatedAt": "2026-06-01T10:00:00Z",
        "id": "i5",
        "identifier": "ENG-5",
        "title": "Old and done",
        "description": "",
        "url": "u",
        "createdAt": "2025-10-01T09:00:00Z",
        "completedAt": "2025-12-01T09:00:00Z",
        "canceledAt": None,
        "creator": OLGA,
        "botActor": None,
        "comments": [comment("c8", WILL, "2026-06-01T09:00:00Z", "one more thing")],
    },
    {
        "team": "t2",
        "updatedAt": "2026-04-01T10:00:00Z",
        "id": "i6",
        "identifier": "SEC-1",
        "title": "Rotate keys",
        "description": "Quarterly",
        "url": "https://linear.app/acme/issue/SEC-1",
        "createdAt": "2026-04-01T09:00:00Z",
        "completedAt": None,
        "canceledAt": None,
        "creator": OLGA,
        "botActor": None,
        "comments": [],
    },
]
PROJECTS = [
    {
        "updatedAt": "2026-05-01T10:00:00Z",
        "id": "p1",
        "name": "Queue migration",
        "description": "Move to SQS.",
        "url": "https://linear.app/acme/project/queue",
        "createdAt": "2026-02-01T09:00:00Z",
        "completedAt": "2026-05-01T09:00:00Z",
        "canceledAt": None,
        "creator": SARAH,
        "lead": WILL,
        "teams": {"nodes": [{"id": "t1", "key": "ENG"}]},
    },
    {
        "updatedAt": "2026-05-01T10:00:00Z",
        "id": "p2",
        "name": "Key rotation",
        "description": "Rotate.",
        "url": "https://linear.app/acme/project/keys",
        "createdAt": "2026-02-02T09:00:00Z",
        "completedAt": None,
        "canceledAt": None,
        "creator": OLGA,
        "lead": None,
        "teams": {"nodes": [{"id": "t2", "key": "SEC"}]},
    },
    {
        "updatedAt": "2026-05-02T10:00:00Z",
        "id": "p3",
        "name": "Integration project",
        "description": "By a bot, led by Olga",
        "url": "https://linear.app/acme/project/int",
        "createdAt": "2026-02-03T09:00:00Z",
        "completedAt": None,
        "canceledAt": None,
        "creator": BOT,
        "lead": OLGA,
        "teams": {"nodes": []},
    },
]


class FakeLinear(BaseHTTPRequestHandler):
    queries: ClassVar[list] = []
    headers_seen: ClassVar[list] = []
    limited: ClassVar[list] = []  # HTTP answers to give before the real one: "429" or "graphql"
    partial = False
    per_page = 2
    keys: ClassVar[list] = []  # the Authorization values accepted; KEY, bare, unless a test says otherwise
    repeat = False  # an issue edited while paging: its first node comes up again on later pages
    issue_queries: ClassVar[list] = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        FakeLinear.headers_seen.append(self.headers.get("Authorization"))
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        q, v = req["query"], req["variables"]
        FakeLinear.queries.append((q.split("(")[0].split("{")[0].strip(), v))
        if self.headers.get("Authorization") not in (FakeLinear.keys or [KEY]):
            return self._send(400, {"errors": [{"message": "bad key", "extensions": {"code": "AUTHENTICATION_ERROR"}}]})
        if FakeLinear.limited:
            how = FakeLinear.limited.pop(0)
            if how == "429":
                return self._send(429, {}, {"Retry-After": "7"})
            if how == "complexity":  # the complexity limit resets 30 s from now, the request limit long ago
                return self._send(
                    400,
                    {"errors": [{"message": "rate", "extensions": {"code": "RATELIMITED"}}]},
                    {
                        "X-RateLimit-Requests-Reset": "1",
                        "X-RateLimit-Complexity-Reset": str(int((time.time() + 30) * 1000)),
                    },
                )
            return self._send(
                400,
                {"errors": [{"message": "rate", "extensions": {"code": "RATELIMITED"}}]},
                {"X-RateLimit-Requests-Reset": "1"},
            )
        op = q.split("(")[0].split("{")[0].strip()
        if op == "query Viewer":
            return self._send(200, {"data": {"viewer": {"name": "Sarah Lee", "displayName": "sarah"}}})
        if op == "query Teams":
            teams = TEAMS if "includeArchived: true" in q else [t for t in TEAMS if not t["archivedAt"]]
            return self._send(200, {"data": {"teams": self._page(teams, v.get("after"))}})
        if op == "query Users":
            return self._send(200, {"data": {"users": self._page(USERS, v.get("after"))}})
        if op == "query Issues":
            f = v["filter"]
            items = [
                i for i in ISSUES if i["team"] == f["team"]["id"]["eq"] and i["updatedAt"] >= f["updatedAt"]["gte"]
            ]
            out = self._page(items, v.get("after"))
            FakeLinear.issue_queries.append(q)
            out["nodes"] = [self._issue(i) for i in out["nodes"]]
            if FakeLinear.repeat and v.get("after"):
                out["nodes"].insert(0, self._issue(items[0]))
            body = {"data": {"issues": out}}
            if FakeLinear.partial:
                body["errors"] = [
                    {
                        "message": "internal",
                        "path": ["issues", "nodes", 0, "comments"],
                        "extensions": {"code": "INTERNAL_SERVER_ERROR"},
                    }
                ]
            return self._send(200, body)
        if op == "query IssueComments":
            issue = next(i for i in ISSUES if i["id"] == v["id"])
            return self._send(200, {"data": {"issue": {"comments": self._page(issue["comments"], v.get("cafter"))}}})
        if op == "query Projects":
            items = [p for p in PROJECTS if p["updatedAt"] >= v["filter"]["updatedAt"]["gte"]]
            return self._send(200, {"data": {"projects": self._page(items, v.get("after"))}})
        return self._send(200, {"errors": [{"message": "unknown query"}]})

    def _page(self, items, after):
        n = int(after or 0)
        chunk = items[n : n + FakeLinear.per_page]
        more = n + FakeLinear.per_page < len(items)
        return {
            "pageInfo": {"hasNextPage": more, "endCursor": str(n + FakeLinear.per_page) if more else None},
            "nodes": chunk,
        }

    def _issue(self, i):
        out = {k: v for k, v in i.items() if k not in ("team", "updatedAt")}
        out["comments"] = self._page(i["comments"], None)
        return out

    def _send(self, code, obj, headers=None):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(b)


@pytest.fixture
def linear(monkeypatch):
    FakeLinear.queries, FakeLinear.headers_seen, FakeLinear.limited, FakeLinear.partial = [], [], [], False
    FakeLinear.keys, FakeLinear.repeat, FakeLinear.issue_queries = [], False, []
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeLinear)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("SOVITTU_LINEAR_API", f"http://127.0.0.1:{srv.server_address[1]}")
    monkeypatch.setenv("LINEAR_API_KEY", KEY)
    yield FakeLinear
    srv.shutdown()


def read_zip(path):
    with zipfile.ZipFile(path) as z:
        chans = {}
        for n in z.namelist():
            if "/" in n:
                chans.setdefault(n.split("/")[0], []).extend(json.loads(z.read(n)))
        meta = {k: json.loads(z.read(k)) for k in ("channels.json", "groups.json", "users.json")}
    return chans, meta


def run(tmp_path, wanted, since="2026-01-01", until="2026-12-31", slack_users=None, client=None, **kw):
    client = client or linear_api.Client(KEY, sleep=kw.pop("sleep", lambda s: None))
    with ExportWriter(tmp_path / "x.zip") as w:
        res = linear_api.fetch_into(
            client, w, wanted, date.fromisoformat(since), date.fromisoformat(until), slack_users=slack_users, **kw
        )
        w.finish(res.public, res.private_meta, res.users)
    chans, meta = read_zip(tmp_path / "x.zip")
    return res, chans, meta, meta["users.json"]


SLACK_USERS = [
    {"id": "U1", "name": "sarah", "profile": {"real_name": "Sarah Lee", "display_name": "sarah"}},
    {"id": "U2", "name": "will", "profile": {"real_name": "W. Kim", "display_name": "w", "email": "WILL@acme.test"}},
    {"id": "B1", "is_bot": True, "profile": {"real_name": "Olga Petrova"}},
]


def test_team_threads_events_and_exact_texts(linear, tmp_path):
    res, chans, meta, users = run(tmp_path, ["eng"], slack_users=SLACK_USERS)
    msgs = chans["linear.eng"]
    texts = [m["text"] for m in msgs]
    opening = next(m for m in msgs if m["text"].startswith("Issue ENG-1:"))
    assert opening["text"].startswith("Issue ENG-1: Move the job queue to SQS\nWe decided on SQS. cc <@")
    assert "template" not in opening["text"] and "[image: queue diagram]" in opening["text"]
    assert "Completed issue ENG-1: Move the job queue to SQS https://linear.app/acme/issue/ENG-1" in texts
    done = next(m for m in msgs if m["text"].startswith("Completed issue ENG-1"))
    assert done["subtype"] == "bot_message" and done["username"] == "Linear" and done["thread_ts"] == opening["ts"]
    assert "Canceled issue ENG-2: Rate limiting design" in texts
    assert not any(t.startswith("Completed issue ENG-5") for t in texts)  # completed before the period
    # An issue opened before the period keeps its comments, with the subject, but has no opening post.
    assert not any(t.startswith("Issue ENG-2") for t in texts)
    orphan = next(m for m in msgs if m["text"] == "Agreed: token bucket, 100 per minute")
    assert orphan["sovittu_subject"] == "Issue ENG-2: Rate limiting design"
    # Comments are replies from their authors, inside the period only.
    reply = next(m for m in msgs if m["text"].startswith("LGTM"))
    assert reply["thread_ts"] == opening["ts"] and reply["user"] == "U2"  # Will Kim, matched by email
    assert opening["user"] == "U1"  # Sarah Lee, matched by name
    assert not any("after the period" in t or "Next year" in t for t in texts)
    # Integrations and what they made are skipped; an issue one opened loses only its opening post.
    assert not any("lodash" in t or "Synced from Slack" in t or t == "Deployed" for t in texts)
    assert "belongs to a skipped issue" in texts
    kept = next(m for m in msgs if m["text"] == "belongs to a skipped issue")
    assert kept["sovittu_subject"] == "Issue ENG-3: Bump lodash" and kept["user"] == "U2"
    assert opening["reply_count"] == 3  # two comments and the completion
    assert (res.issues, res.comments, res.completed, res.canceled) == (4, 5, 1, 1)
    assert res.bots_skipped == 3 and res.linked == 2
    assert "sarah" in res.handles["U1"]
    # Mentions became ID markup; the mentioned person is registered even though he wrote nothing.
    assert any(u["name"] == "dmitri" and u["real_name"] == "Dmitri Volkov" for u in users)
    assert not any(u["name"] == "deploybot" for u in users)
    assert any(u["name"] == "olgap" for u in users)  # B1 is a bot in Slack: never matched, so a Linear-only person
    assert [c["name"] for c in meta["channels.json"]] == ["linear.eng", "linear.projects"] and meta["groups.json"] == []


def test_projects_channel_and_private_teams(linear, tmp_path):
    res, chans, meta, _ = run(tmp_path, ["all"])
    assert set(chans) == {"linear.eng", "linear.sec", "linear.projects"}  # `all` leaves the archived team out
    assert {g["name"] for g in meta["groups.json"]} == {"linear.sec", "linear.projects"}  # SEC's project is private
    p = chans["linear.projects"]
    texts = [m["text"] for m in p]
    assert "Project: Queue migration\nMove to SQS." in texts
    assert "Completed project: Queue migration https://linear.app/acme/project/queue" in texts
    opening = next(m for m in p if m["text"].startswith("Project: Queue"))
    assert opening["user"].startswith("LN")  # its creator, Sarah
    ev = next(m for m in p if m["text"].startswith("Completed project"))
    assert ev["username"] == "Linear" and ev["subtype"] == "bot_message" and ev["thread_ts"] == opening["ts"]
    lead = next(m for m in p if m["text"].startswith("Project: Integration project"))
    assert (
        lead["user"] != ""
        and lead["user"] == next(m for m in chans["linear.sec"] if m["text"].startswith("Issue SEC-1"))["user"]
    )
    assert (res.projects, res.projects_completed) == (3, 1)
    # One team: only its projects (and those of no team).
    res, chans, meta, _ = run(tmp_path, ["ENG"])
    assert {m["text"].split("\n")[0] for m in chans["linear.projects"] if m["text"].startswith("Project")} == {
        "Project: Queue migration",
        "Project: Integration project",
    }
    assert meta["groups.json"] == []


def test_period_is_half_open_and_per_message(linear, tmp_path):
    # Only March 11: the comments of that day, not the opening post (the 10th) or the completion (the 12th).
    _res, chans, _meta, _ = run(tmp_path, ["eng"], since="2026-03-11", until="2026-03-11")
    texts = [m["text"] for m in chans["linear.eng"]]
    assert "LGTM, <@" in texts[0] or texts[0].startswith("LGTM")
    assert not any(t.startswith(("Issue ENG-1", "Completed", "Canceled")) for t in texts)
    assert len(texts) == 2
    # Midnight exactly: [since, until) over whole days, the until day included.
    _res, chans, _, _ = run(tmp_path, ["eng"], since="2026-03-12", until="2026-03-12")
    assert [m["text"] for m in chans["linear.eng"]] == [
        "Completed issue ENG-1: Move the job queue to SQS https://linear.app/acme/issue/ENG-1"
    ]


def test_paging_follows_cursors(linear, tmp_path):
    run(tmp_path, ["eng"])
    ops = [q for q, _ in linear.queries]
    assert ops.count("query Teams") == 2 and ops.count("query Users") == 3  # 3 teams, 5 users, 2 per page
    assert ops.count("query Issues") == 3  # 5 issues, 2 per page
    assert ops.count("query IssueComments") == 2  # ENG-1 has 5 comments: 2 came with it, 2 + 1 more by cursor
    assert all(h == KEY for h in linear.headers_seen)  # the key, as given, to the fake only
    issue_vars = [v for q, v in linear.queries if q == "query Issues"]
    assert issue_vars[0]["after"] is None and issue_vars[1]["after"] == "2"
    assert issue_vars[0]["filter"]["updatedAt"]["gte"] == "2026-01-01T00:00:00Z"
    assert any(p["text"].startswith("Do we need a dead-letter") for p in run(tmp_path, ["eng"])[1]["linear.eng"])


def test_rate_limits_wait_and_resume(linear, tmp_path):
    waits = []
    linear.limited = ["429", "graphql", "429"]
    client = linear_api.Client(KEY, sleep=waits.append)
    assert linear_api.whoami(client) == "sarah"
    assert waits[0] == 7.0 and len(waits) == 3 and waits[1] == 1.0
    linear.limited = ["429"] * 99
    with pytest.raises(linear_api.RateLimited):
        linear_api.whoami(linear_api.Client(KEY, sleep=waits.append))
    linear.limited = ["graphql"] * 99
    with pytest.raises(linear_api.RateLimited):
        linear_api.whoami(linear_api.Client(KEY, sleep=waits.append))
    # Too long a wait stops instead of hanging.
    linear.limited = ["429"]
    monkey_wait = linear_api.Client(KEY, sleep=waits.append)
    linear_api.MAX_WAIT, old = 3, linear_api.MAX_WAIT
    try:
        with pytest.raises(linear_api.RateLimited, match="run fetch again then"):
            linear_api.whoami(monkey_wait)
    finally:
        linear_api.MAX_WAIT = old


def test_partial_graphql_errors_are_never_silent(linear, tmp_path):
    linear.partial = True
    with pytest.raises(
        linear_api.LinearError, match=r"no team fetched.*couldn't read all of team ENG.*INTERNAL_SERVER_ERROR"
    ):
        run(tmp_path, ["eng"])
    assert not (tmp_path / "x.zip").exists()


def test_errors_are_clear(linear, tmp_path):
    with pytest.raises(linear_api.LinearError, match="rejected the key"):
        linear_api.list_teams(linear_api.Client("lin_api_" + "b" * 40))
    with pytest.raises(linear_api.LinearError, match="doesn't look like"):
        linear_api.Client("nope")
    with pytest.raises(linear_api.LinearError, match="no Linear key"):
        linear_api.Client("")
    with pytest.raises(linear_api.LinearError, match="zzz"):
        run(tmp_path, ["zzz"])
    with pytest.raises(linear_api.LinearError, match="local test server"):
        linear_api.Client(KEY, base="https://evil.test")


def test_unreadable_users_still_fetches_and_says_so(linear, tmp_path, monkeypatch):
    real = linear_api.Q_USERS
    monkeypatch.setattr(linear_api, "Q_USERS", real.replace("query Users", "query Nope"))
    res, chans, _, _ = run(tmp_path, ["eng"])
    assert any("couldn't read the workspace's users" in n for n in res.notes)
    assert "linear.eng" in chans


def test_emails_and_names_never_link_two_people(linear, tmp_path):
    twins = [*SLACK_USERS, {"id": "U9", "name": "sarah2", "profile": {"real_name": "Sarah Lee"}}]
    _res, chans, _, _ = run(tmp_path, ["eng"], slack_users=twins)
    opening = next(m for m in chans["linear.eng"] if m["text"].startswith("Issue ENG-1"))
    assert opening["user"].startswith("LN")  # two Slack members called Sarah Lee: matched to neither


def test_issue_query_stays_under_the_complexity_limit():
    """Linear's formula: 0.1 per field, 1 per object, times the `first` of each connection above."""
    q = linear_api.Q_ISSUES
    assert "comments(first: 10," in q and "issues(first: 50," in q and "orderBy: createdAt" in q and "trashed" in q
    comment = 3 * 0.1 + 1 + (1 + 6 * 0.1) + (1 + 0.1)
    issue = 9 * 0.1 + 1 + (1 + 0.6) + (1 + 0.1) + 1 + 2 * 0.1 + 10 * comment
    assert 50 * issue < 3_000  # nested at 50 comments it was over 10,000
    assert "comments(first: 50, after: $cafter)" in linear_api.Q_MORE_COMMENTS  # the rest, per issue


def test_rate_limit_waits_for_the_later_of_the_two_resets(linear):
    waits = []
    linear.limited = ["complexity"]
    assert linear_api.whoami(linear_api.Client(KEY, sleep=waits.append)) == "sarah"
    assert 28 < waits[0] < 32  # the complexity reset, not the long-past request reset


def test_oauth_tokens_are_sent_as_bearer_and_api_keys_bare(linear):
    oauth = "lin_oauth_" + "c" * 40
    linear.keys = [f"Bearer {oauth}"]
    assert linear_api.whoami(linear_api.Client(oauth)) == "sarah"
    linear.keys = [KEY]
    assert linear_api.whoami(linear_api.Client(KEY)) == "sarah"


def test_archived_teams_are_listed(linear):
    assert [t["key"] for t in linear_api.list_teams(linear_api.Client(KEY))] == ["ENG", "OLD", "SEC"]


def test_issues_are_paged_by_creation_and_not_counted_twice(linear, tmp_path):
    linear.repeat = True
    res, chans, _, _ = run(tmp_path, ["eng"])
    texts = [m["text"] for m in chans["linear.eng"]]
    assert sum(t.startswith(("Issue ENG-1:", "Issue ENG-2:")) for t in texts) == 1
    assert sum(t.startswith("Completed issue ENG-1") for t in texts) == 1 and res.completed == 1


def test_trashed_issues_are_skipped(linear, tmp_path, monkeypatch):
    monkeypatch.setitem(ISSUES[0], "trashed", True)
    _, chans, _, _ = run(tmp_path, ["eng"])
    assert not any("ENG-1" in m["text"] for m in chans["linear.eng"])


def test_a_project_of_any_private_team_is_private(linear, tmp_path, monkeypatch):
    mixed = {
        **PROJECTS[0],
        "id": "p9",
        "name": "Both",
        "teams": {"nodes": [{"id": "t1", "key": "ENG"}, {"id": "t2", "key": "SEC"}]},
    }
    monkeypatch.setattr(sys.modules[__name__], "PROJECTS", [mixed])
    _, _, meta, _ = run(tmp_path, ["all"])
    assert "linear.projects" in {g["name"] for g in meta["groups.json"]}


def test_every_workspace_person_and_both_names_of_a_linked_person_are_recorded(linear, tmp_path):
    res, _, _, users = run(tmp_path, ["eng"], slack_users=SLACK_USERS)
    assert {u["real_name"] for u in users} >= {"Dmitri Volkov", "Olga Petrova"}  # also people who wrote nothing
    assert set(res.handles["U2"]) == {"will.k", "Will Kim"}  # Slack calls him "W. Kim"

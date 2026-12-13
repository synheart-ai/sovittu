"""`sovittu fetch --repos` against a fake GitHub API, and the arrow-key picker."""

import json
import re
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import ClassVar
from urllib.parse import parse_qs, urlsplit

import pytest
from test_slack_api import slack  # noqa: F401  (the fake Slack, for the combined fetch)

from sovittu.cli import main, picker
from sovittu.fetch import github as github_api

GH_TOKEN = "ghp_" + "a" * 36
REPOS = [
    {"id": 11, "full_name": "acme/api", "private": True, "archived": False, "pushed_at": "2026-11-30T10:00:00Z"},
    {"id": 12, "full_name": "acme/web", "private": False, "archived": False, "pushed_at": "2026-10-01T10:00:00Z"},
    {"id": 13, "full_name": "acme/old", "private": False, "archived": True, "pushed_at": "2025-01-01T10:00:00Z"},
]
PEOPLE = {
    "sarahl": {"login": "sarahl", "id": 101, "name": "Sarah Lee", "type": "User"},
    "willk": {"login": "willk", "id": 102, "name": "Will Kim", "type": "User"},
    "olgap": {"login": "olgap", "id": 103, "name": "Olga Petrova", "type": "User"},
    "dmitri-v": {"login": "dmitri-v", "id": 104, "name": "Dmitri Volkov", "type": "User"},
}
USER = lambda login: {"login": login, "type": "Bot" if login.endswith("[bot]") else "User"}  # noqa: E731
ISSUES = [
    {
        "number": 1,
        "title": "Move the job queue to SQS",
        "user": USER("sarahl"),
        "created_at": "2026-03-10T09:00:00Z",
        "body": "<!-- PR template: describe the change -->\nWe decided on SQS, see thread. cc @dmitri-v\n"
        "![queue diagram](https://github.com/user-attachments/assets/x.png)",
        "state": "closed",
        "closed_at": "2026-03-12T09:00:00Z",
        "reactions": {"+1": 2, "rocket": 1, "-1": 0},
        "pull_request": {"merged_at": "2026-03-12T09:00:00Z", "html_url": "https://github.com/acme/api/pull/1"},
    },
    {
        "number": 2,
        "title": "Login fails on Safari",
        "user": USER("olgap"),
        "created_at": "2026-04-01T09:00:00Z",
        "body": "Steps: open login, click. Olga",
        "state": "closed",
        "closed_at": "2026-04-03T09:00:00Z",
        "state_reason": "completed",
    },
    {
        "number": 4,
        "title": "Rate limiting design",
        "user": USER("willk"),
        "created_at": "2025-11-01T09:00:00Z",
        "body": "Old proposal",
        "state": "open",
    },
    {
        "number": 3,
        "title": "Bump lodash",
        "user": USER("dependabot[bot]"),
        "created_at": "2026-05-01T09:00:00Z",
        "body": "Bumps lodash",
        "state": "open",
        "pull_request": {"merged_at": None},
    },
]
COMMENTS = [
    {
        "id": 501,
        "issue_url": "https://api.github.com/repos/acme/api/issues/1",
        "user": USER("willk"),
        "created_at": "2026-03-11T09:00:00Z",
        "body": "LGTM, @sarahl ship it",
    },
    {
        "id": 502,
        "issue_url": "https://api.github.com/repos/acme/api/issues/1",
        "user": USER("vercel[bot]"),
        "created_at": "2026-03-11T09:01:00Z",
        "body": "Preview deployed",
    },
]
COMMENTS.append(
    {
        "id": 503,
        "issue_url": "https://api.github.com/repos/acme/api/issues/4",
        "user": USER("olgap"),
        "created_at": "2026-06-01T09:00:00Z",
        "body": "Agreed: token bucket, 100 per minute",
    }
)
REVIEW_COMMENTS = [
    {
        "id": 601,
        "pull_request_url": "https://api.github.com/repos/acme/api/pulls/1",
        "user": USER("willk"),
        "created_at": "2026-03-11T10:00:00Z",
        "path": "queue/sqs.py",
        "body": "Use a dead-letter queue here",
    }
]
REVIEWS = {
    1: [{"id": 701, "user": USER("willk"), "state": "APPROVED", "body": "", "submitted_at": "2026-03-11T11:00:00Z"}]
}


TOOL_ISSUES = []


class FakeGitHub(BaseHTTPRequestHandler):
    calls: ClassVar[list] = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        FakeGitHub.calls.append((u.path, q, self.headers.get("Authorization")))
        if self.headers.get("Authorization") != f"Bearer {GH_TOKEN}":
            return self._send(401, {"message": "Bad credentials"})
        p = u.path
        if p == "/user":
            return self._send(200, {"login": "sarahl"})
        if p == "/user/repos":
            return self._send(200, REPOS)
        if p.startswith("/users/"):
            who = PEOPLE.get(p.rsplit("/", 1)[-1])
            return self._send(200, who) if who else self._send(404, {"message": "Not Found"})
        if p == "/repos/acme/api/issues":
            # Two pages, to follow GitHub's Link header.
            if q.get("page") == "2":
                return self._send(200, ISSUES[2:])
            base = f"http://{self.headers['Host']}"
            return self._send(200, ISSUES[:2], {"Link": f'<{base}/repos/acme/api/issues?page=2>; rel="next"'})
        if p == "/repos/acme/api/issues/comments":
            return self._send(200, COMMENTS)
        if p == "/repos/acme/api/pulls/comments":
            return self._send(200, REVIEW_COMMENTS)
        if p.startswith("/repos/acme/api/pulls/") and p.endswith("/reviews"):
            return self._send(200, REVIEWS.get(int(p.split("/")[-2]), []))
        if p == "/repos/acme/renamed":  # GitHub's answer for a renamed repository
            self.send_response(301)
            self.send_header("Location", f"http://{self.headers['Host']}/repositories/11")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        if p == "/repos/acme/elsewhere":
            self.send_response(301)
            self.send_header("Location", "https://evil.test/steal")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        if p == "/repositories/11":
            return self._send(200, REPOS[0])
        if p == "/repos/kmoss/tool/issues":
            return self._send(200, TOOL_ISSUES)
        if p.startswith(("/repos/acme/web/", "/repos/kmoss/tool/")):
            return self._send(200, [])
        return self._send(404, {"message": "Not Found"})

    graphql_queries: ClassVar[list] = []
    graphql_limited = 0  # answer this many queries with RATE_LIMITED first

    def do_POST(self):
        """GitHub's GraphQL API, for the batched reviews query: aliases p<N> per pull request."""
        if self.headers.get("Authorization") != f"Bearer {GH_TOKEN}":
            return self._send(401, {"message": "Bad credentials"})
        if urlsplit(self.path).path != "/graphql":
            return self._send(404, {"message": "Not Found"})
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeGitHub.graphql_queries.append(req)
        if FakeGitHub.graphql_limited:
            FakeGitHub.graphql_limited -= 1
            return self._send(200, {"errors": [{"type": "RATE_LIMITED", "message": "limit"}]}, {"Retry-After": "1"})
        v = req["variables"]
        if (v["owner"], v["name"]) != ("acme", "api"):
            return self._send(200, {"data": {"repository": None}, "errors": [{"type": "NOT_FOUND"}]})
        repo = {}
        for alias, n, rest in re.findall(
            r"(p\d+): pullRequest\(number: (\d+)\) \{ reviews\(first: (\d+[^)]*)\)", req["query"]
        ):
            first = int(rest.split(",")[0])
            after = int(m[1]) if (m := re.search(r'after: "(\d+)"', rest)) else 0
            items = REVIEWS.get(int(n), [])
            chunk = items[after : after + first]
            more = after + first < len(items)
            repo[alias] = {
                "reviews": {
                    "pageInfo": {"hasNextPage": more, "endCursor": str(after + first) if more else None},
                    "nodes": [
                        {
                            "databaseId": r["id"],
                            "state": r["state"],
                            "body": r["body"],
                            "submittedAt": r["submitted_at"],
                            "author": {
                                "__typename": r["user"]["type"],
                                "login": r["user"]["login"].removesuffix("[bot]"),
                                "databaseId": 1,
                            },
                        }
                        for r in chunk
                    ],
                }
            }
        return self._send(200, {"data": {"repository": repo}})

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
def github(monkeypatch):
    FakeGitHub.calls = []
    FakeGitHub.graphql_queries, FakeGitHub.graphql_limited = [], 0
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeGitHub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("SOVITTU_GITHUB_API", f"http://127.0.0.1:{srv.server_address[1]}")
    monkeypatch.setenv("GITHUB_TOKEN", GH_TOKEN)
    yield FakeGitHub
    srv.shutdown()


def test_github_and_slack_fetch_into_one_zip_audit_reads(slack, github, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert (
        main(["fetch", "--channels", "eng", "--repos", "acme/*", "--since", "2026-01-01", "--until", "2026-12-31"]) == 0
    )
    got = capsys.readouterr()
    out = got.out
    assert "acme/old: skipped" in got.err  # archived, matched by the glob, not readable here
    assert (
        "GitHub: 1 pull request (1 merged in the period), 2 issues and 4 comments and reviews from 2 repositories (1 private)"
        in out
    )
    assert "2 bot posts skipped" in out and "2 matched to a Slack member by name" in out
    assert "Next:  sovittu audit sovittu-export.zip --dry-run" in out
    assert all(a == f"Bearer {GH_TOKEN}" for _, _, a in github.calls)  # the token went to GitHub only
    with zipfile.ZipFile(tmp_path / "sovittu-export.zip") as z:
        names = z.namelist()
        groups = json.loads(z.read("groups.json"))
        users = json.loads(z.read("users.json"))
        msgs = [m for n in names if n.startswith("gh.acme.api/") for m in json.loads(z.read(n))]
    assert {g["name"] for g in groups} == {"gh.acme.api"}  # the private repository
    assert not any(n.startswith("gh.acme.old/") for n in names)
    texts = [m["text"] for m in msgs]
    assert any(t.startswith("Pull request #1: Move the job queue to SQS") for t in texts)
    assert "PR template" not in " ".join(texts) and "[image: queue diagram]" in " ".join(texts)
    assert any(
        t == "Merged pull request #1: Move the job queue to SQS https://github.com/acme/api/pull/1" for t in texts
    )
    assert any(t == "Closed issue #2 as completed: Login fails on Safari" for t in texts)
    assert any(t == "Approved the pull request" for t in texts)
    assert any(t.startswith("(on queue/sqs.py) Use a dead-letter queue") for t in texts)
    orphan = next(m for m in msgs if m["text"] == "Agreed: token bucket, 100 per minute")
    assert orphan["sovittu_subject"] == "Issue #4: Rate limiting design"  # opened before the period
    assert not any(t.startswith("Issue #4") for t in texts)
    assert not any("lodash" in t or "Preview deployed" in t for t in texts)  # bots skipped
    pr = next(m for m in msgs if m["text"].startswith("Pull request #1"))
    assert pr["user"] == "U1"  # Sarah Lee on GitHub is Sarah Lee in Slack: one person, one pseudonym
    assert {"name": "+1", "count": 2} in pr["reactions"]
    assert any(u["id"] == "GH103" and u["name"] == "olgap" for u in users)  # someone only on GitHub
    assert any(u["name"] == "dmitri-v" for u in users)  # only @mentioned: still looked up

    assert (
        main(
            [
                "audit",
                "sovittu-export.zip",
                "--channels",
                "all",
                "--since",
                "2026-01-01",
                "--until",
                "2026-12-31",
                "--dry-run",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Leak check: clean" in out
    units = (tmp_path / ".sovittu" / "cache" / "units.jsonl").read_text()
    for name in ("Sarah", "Olga", "olgap", "sarahl", "willk", "dmitri", "Volkov"):
        assert name not in units, name
    assert "Merged pull request #1" in units
    from sovittu.pipeline.extract import render

    row = next(json.loads(line) for line in units.splitlines() if '"gh.acme.api"' in line)
    assert render(row).startswith("GitHub repository: acme/api (a pull request or issue")


def test_github_errors_are_clear(github, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["fetch", "--repos", "acme/nope"]) == 2
    assert "acme/nope" in capsys.readouterr().err
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_" + "b" * 36)
    assert main(["fetch", "--repos", "acme/api"]) == 2
    assert "GitHub rejected the token" in capsys.readouterr().err
    monkeypatch.setenv("GITHUB_TOKEN", "not-a-token")
    assert main(["fetch", "--repos", "acme/api"]) == 2
    assert "doesn't look like one" in capsys.readouterr().err
    assert not (tmp_path / "sovittu-export.zip").exists()


def test_github_list_and_token_stays_local(github, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SLACK_TOKEN", raising=False)
    assert main(["fetch", "--list"]) == 0
    out = capsys.readouterr().out
    assert "✔ GitHub token from GITHUB_TOKEN for @sarahl" in out
    assert "acme/api (private · pushed Nov 30)" in out and "acme/old (archived" in out
    with pytest.raises(github_api.GitHubError, match="outside the GitHub API"):
        github_api.Client(GH_TOKEN).get("https://evil.test/x")
    with pytest.raises(github_api.GitHubError, match="local test server"):
        github_api.Client(GH_TOKEN, base="https://evil.test")


def test_clean_body():
    assert (
        github_api.clean_body('<!-- hi -->\n\n\n\nA <img alt="shot" src=x> and ![](y)') == "A [image: shot] and [image]"
    )
    assert github_api.clean_body("x" * 5000).endswith("…(cut)")


def _p():
    cs = [
        picker.Choice("eng", "#eng", "Slack channels", "private"),
        picker.Choice("locked", "#locked", "Slack channels", blocked="join it in Slack first"),
        picker.Choice("acme/api", "acme/api", "GitHub repositories", "pushed Nov 30"),
        picker.Choice("acme/web", "acme/web", "GitHub repositories"),
    ]
    return picker.Picker(cs, "What should Sovittu fetch?", "Jan 1 – Dec 31")


def test_picker_keys():
    p = _p()
    assert p.key("enter") is None and "Nothing selected" in p.message
    p.key("space")  # selects #eng and moves down
    assert [c.key for c in p.selected()] == ["eng"] and p.cursor == 1
    p.key("space")  # #locked can't be chosen
    assert "join it in Slack first" in p.message and len(p.selected()) == 1
    for ch in "acme":
        p.key(ch)
    assert [p.choices[i].key for i in p.shown()] == ["acme/api", "acme/web"]
    p.key("tab")
    assert {c.key for c in p.selected()} == {"eng", "acme/api", "acme/web"}
    p.key("tab")  # again: clears what's shown, keeps the rest
    assert [c.key for c in p.selected()] == ["eng"]
    p.key("esc")  # clears the filter first
    assert p.filter == "" and len(p.shown()) == 4
    p.key("down"), p.key("down"), p.key("down"), p.key("down")
    assert p.cursor == 3
    assert p.key("enter") == "done"
    assert _p().key("esc") == "cancel" and _p().key("ctrl-c") == "cancel"


def test_picker_frame_fits_the_terminal():
    p = picker.Picker([picker.Choice(f"c{i}", f"#channel-{i}", "Slack channels", "x" * 80) for i in range(100)])
    p.cursor = 60
    lines = p.frame(60, 20, color=False)
    assert len(lines) <= 20 and all(len(line) <= 60 for line in lines)
    assert any("#channel-60" in line and line.startswith("❯") for line in lines)
    assert any("↓ 32 more" in line for line in lines) and any("↑ 53 more" in line for line in lines)
    small = _p().frame(80, 30, color=False)
    assert small[0].startswith("? What should Sovittu fetch?") and any(
        line.strip().startswith("Slack channels 1/2") or "Slack channels  0/2" in line for line in small
    )
    assert not any("more" in line for line in small)


def test_picker_summary_and_colors():
    p = _p()
    p.key("space"), p.key("tab")
    assert p.summary(80, color=False) == "✔ What should Sovittu fetch? … #eng, acme/api, acme/web"
    assert p.summary(50, color=False).endswith("+2 more")
    assert p.summary(80, color=False, cancelled=True) == "✖ What should Sovittu fetch? … cancelled"
    colored = "".join(p.frame(100, 30, color=True))
    assert "\x1b[95m#eng" in colored and "\x1b[94macme/api" in colored  # one colour per source


def test_keys_from_the_terminal():
    assert picker.parse(b"\x1b[A\x1b[B\x1bOA\x1bOB")[0] == ["up", "down", "up", "down"]
    # The mouse wheel, as SGR and X10 reports: moves, never letters in the filter.
    assert picker.parse(b"\x1b[<64;10;5M\x1b[<65;10;5M\x1b[<0;3;4M\x1b[<0;3;4m")[0] == ["wheel-up", "wheel-down"]
    assert picker.parse(b"\x1b[M`!!\x1b[Ma!!")[0] == ["wheel-up", "wheel-down"]
    assert picker.parse(b"\x1b[5~\x1b[1;5A x\r\t\x7f\x01")[0] == [
        "pgup",
        "up",
        "space",
        "x",
        "enter",
        "tab",
        "backspace",
        "ctrl-a",
    ]
    # Cut off by a read: kept as a tail and finished by the next read.
    assert picker.parse(b"a\x1b[<6") == (["a"], b"\x1b[<6")
    assert picker.parse(b"\x1b[<64;1;1M")[0] == ["wheel-up"]
    assert picker.parse("é".encode()[:1]) == ([], "é".encode()[:1])
    assert picker.parse("é".encode())[0] == ["é"]
    assert picker.parse(b"\x1b") == ([], b"\x1b") and picker.parse(b"\x1b", final=True) == (["esc"], b"")
    # Option+←/→ and Option+Backspace (ESC b, ESC f, ESC DEL) do nothing: they used to cancel.
    assert picker.parse(b"\x1bb\x1bf\x1b\x7fx")[0] == ["x"] and picker.parse(b"\x1b\x1b")[0] == ["esc"]
    assert picker.parse(b"\xe2ab")[0] == ["a", "b"]  # a broken character doesn't swallow keys
    assert picker.parse(b"\x1b[\x1b[A")[0] == ["up"] and picker.parse(b"\x1b[1\x1bOA")[0] == ["up"]
    p = _p()
    for k in picker.parse(b"\x1b[<65;1;1M\x1b[<65;1;1M")[0]:
        p.key(k)
    assert p.cursor == 2 and p.filter == ""


def test_wide_labels_fit_in_columns():
    p = picker.Picker(
        [
            picker.Choice(f"c{i}", f"#開発チーム-{i}", "Slack channels", "private · 14 members in the team")
            for i in range(20)
        ],
        "What should Sovittu fetch?",
    )
    for width in (40, 25, 12):
        assert all(picker._visible_len(line) < width for line in p.frame(width, 16, color=True))
    p.key("tab")
    assert picker._visible_len(p.summary(40, color=False)) < 40
    blocked = picker.Picker([picker.Choice("x", "#x", "Slack channels", blocked="join it in Slack first")])
    blocked.key("enter")
    assert "can be chosen" in blocked.message


def test_confirm():
    c = picker.Confirm("Screenshots too?")
    assert c.key("wheel-down") is None and c.value is True  # the wheel doesn't flip the answer
    assert c.key("right") is None and c.value is False
    assert c.key("enter") == "done" and c.value is False
    assert picker.Confirm("x").key("n") == "done" and picker.Confirm("x").key("esc") == "cancel"
    c = picker.Confirm("Screenshots too?")
    assert "Yes" in c.frame(80, 5, color=False)[0]
    assert c.summary(80, color=False) == "✔ Screenshots too? … yes"


def test_github_renamed_repository_is_followed_on_the_api_host_only(github, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SLACK_TOKEN", raising=False)
    assert main(["fetch", "--repos", "acme/renamed", "--since", "2026-01-01", "--until", "2026-12-31"]) == 0
    out = capsys.readouterr().out
    assert "acme/renamed is now acme/api on GitHub" in out
    with zipfile.ZipFile(tmp_path / "sovittu-export.zip") as z:
        assert any(n.startswith("gh.acme.api/") for n in z.namelist())
    with pytest.raises(github_api.GitHubError, match="another host"):
        github_api.Client(GH_TOKEN).get("/repos/acme/elsewhere")


def test_github_identifiers_never_reach_the_model(slack, github, tmp_path, monkeypatch, capsys):
    """The review's leak cases: a matched person who wrote only before the period,
    lowercase common-word and underscore logins, a login in a title, in a link, a
    personal repository's owner, a hyphenated login, and @words in code."""
    import test_github as g

    people = dict(
        PEOPLE,
        sam={"login": "sam", "id": 201, "name": "Sam Ortiz", "type": "User"},
        jdoe_acme={"login": "jdoe_acme", "id": 202, "name": "Jane Doe", "type": "User"},
        kmoss={"login": "kmoss", "id": 203, "name": "Kim Moss", "type": "User"},
        zed={"login": "zed", "id": 204, "name": "Zed Ali", "type": "User"},
        **{
            "carol-api": {"login": "carol-api", "id": 205, "name": "Carol Diaz", "type": "User"},
            "acme-org": {"login": "acme-org", "id": 206, "name": "Acme", "type": "Organization"},
        },
    )
    issues = [
        {
            "number": 1,
            "title": "Queue to SQS",
            "user": USER("sarahl"),
            "created_at": "2025-12-20T09:00:00Z",
            "body": "old",
            "state": "open",
            "pull_request": {"merged_at": None},
        },
        {
            "number": 2,
            "title": "Revert @zed change",
            "user": USER("olgap"),
            "created_at": "2025-12-01T09:00:00Z",
            "body": "old",
            "state": "open",
        },
        {
            "number": 3,
            "title": "Slow responses",
            "user": USER("carol-api"),
            "created_at": "2026-03-20T09:00:00Z",
            "body": "The api is slow. Use `@param` docs; ask @acme-org.",
            "state": "open",
        },
    ]
    comments = [
        {
            "id": 1,
            "issue_url": "https://x/issues/1",
            "user": USER("willk"),
            "created_at": "2026-03-11T09:00:00Z",
            "body": "@sarahl please merge, cc @sam and @jdoe_acme; fork at https://github.com/kmoss/fork/tree/x (thanks sarahl)",
        },
        {
            "id": 2,
            "issue_url": "https://x/issues/2",
            "user": USER("olgap"),
            "created_at": "2026-03-15T09:00:00Z",
            "body": "agreed, we revert",
        },
    ]
    monkeypatch.setattr(g, "PEOPLE", people)
    monkeypatch.setattr(g, "ISSUES", issues)
    monkeypatch.setattr(g, "COMMENTS", comments)
    monkeypatch.setattr(g, "REVIEW_COMMENTS", [])
    monkeypatch.setattr(
        g,
        "REPOS",
        [*REPOS, {"id": 14, "full_name": "kmoss/tool", "private": False, "owner": {"login": "kmoss", "type": "User"}}],
    )
    monkeypatch.setattr(
        g,
        "TOOL_ISSUES",
        [
            {
                "number": 1,
                "title": "Tool crash",
                "user": USER("willk"),
                "created_at": "2026-04-01T09:00:00Z",
                "body": "crashes",
                "state": "open",
            }
        ],
    )
    monkeypatch.chdir(tmp_path)
    assert (
        main(
            [
                "fetch",
                "--channels",
                "eng",
                "--repos",
                "acme/api,kmoss/tool",
                "--since",
                "2025-11-01",
                "--until",
                "2026-12-31",
            ]
        )
        == 0
    )
    capsys.readouterr()
    # A narrower audit than the fetch: the opening posts of #1 and #2 are outside it.
    assert (
        main(
            [
                "audit",
                "sovittu-export.zip",
                "--channels",
                "all",
                "--since",
                "2026-03-01",
                "--until",
                "2026-12-31",
                "--dry-run",
            ]
        )
        == 0
    )
    assert "Leak check: clean" in capsys.readouterr().out
    units = (tmp_path / ".sovittu" / "cache" / "units.jsonl").read_text()
    low = units.lower()
    for leak in ("sarahl", "@sam", "jdoe", "jane", "kmoss", "moss", "@zed", "zed ali", "carol", "ortiz"):
        assert leak not in low, leak
    assert "The api is slow" in units  # a hyphenated login doesn't make "api" a name
    assert "`@param`" in units and "@acme-org" in units  # code and organizations aren't people
    rows = [json.loads(line) for line in units.splitlines()]
    revert = next(r for r in rows if any(m["text"] == "agreed, we revert" for m in r["messages"]))
    assert revert["parent_missing"] and revert["subject"].startswith("Issue #2: Revert @P-")
    assert any(r["channel"].startswith("gh.P-") and r["channel"].endswith(".tool") for r in rows)
    from sovittu.pipeline.extract import render

    assert "It was: Issue #2: Revert @P-" in render(revert)


def test_reviews_come_in_batches_and_pages(github, monkeypatch):
    """Reviews arrive through GraphQL, several pull requests per query, and a pull
    request with more reviews than one page is asked again for the rest."""
    monkeypatch.setattr(github_api, "REVIEW_BATCH", 2)
    monkeypatch.setattr(github_api, "REVIEW_PAGE", 1)
    monkeypatch.setitem(
        REVIEWS,
        1,
        REVIEWS[1]
        + [
            {
                "id": 702,
                "user": USER("olgap"),
                "state": "COMMENTED",
                "body": "nit",
                "submitted_at": "2026-03-11T12:00:00Z",
            },
            {
                "id": 703,
                "user": USER("renovate[bot]"),
                "state": "APPROVED",
                "body": "",
                "submitted_at": "2026-03-11T12:00:00Z",
            },
        ],
    )
    monkeypatch.setitem(
        REVIEWS,
        5,
        [
            {
                "id": 704,
                "user": USER("willk"),
                "state": "CHANGES_REQUESTED",
                "body": "no",
                "submitted_at": "2026-03-11T12:00:00Z",
            }
        ],
    )
    got = github_api._reviews(github_api.Client(GH_TOKEN), "acme/api", [1, 5, 6])
    assert [r["id"] for r in got[1]] == [701, 702, 703] and [r["id"] for r in got[5]] == [704] and got[6] == []
    assert got[1][2]["user"]["type"] == "Bot" and got[1][0]["user"] == {"login": "willk", "type": "User"}
    # Queries of two: [1, 5], [6, 1's second page], [1's third page]; never a REST call per pull request.
    assert len(FakeGitHub.graphql_queries) == 3
    assert not any(p.endswith("/reviews") for p, _, _ in FakeGitHub.calls)


def test_graphql_rate_limit_waits_and_errors_are_explained(github):
    waits = []
    FakeGitHub.graphql_limited = 1
    client = github_api.Client(GH_TOKEN, sleep=waits.append)
    assert [r["id"] for r in github_api._reviews(client, "acme/api", [1])[1]] == [701]
    assert waits == [1.0]
    with pytest.raises(github_api.GitHubError, match="can't read acme/gone"):
        github_api._reviews(client, "acme/gone", [1])
    assert github_api._reviews(client, "acme/gone", []) == {}


class _CannedGraphQL:
    """A client whose GraphQL answers are given in order; records the PRs each query asked for."""

    def __init__(self, *answers):
        self.answers, self.asked = list(answers), []

    def graphql(self, query, variables):
        self.asked.append([int(n) for n in re.findall(r"pullRequest\(number: (\d+)\)", query)])
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a


def _rv(i, typename="User", login="willk", full=None):
    return {
        "databaseId": i,
        "fullDatabaseId": full,
        "state": "APPROVED",
        "body": "",
        "submittedAt": "2026-03-11T11:00:00Z",
        "author": {"__typename": typename, "login": login},
    }


def _conn(*nodes, more=False, cursor=None):
    return {"reviews": {"pageInfo": {"hasNextPage": more, "endCursor": cursor}, "nodes": list(nodes)}}


def test_graphql_review_errors_are_never_silent():
    # A pull request left empty by an error fails the repository rather than reading as "no reviews".
    c = _CannedGraphQL(
        ({"repository": {"p1": None, "p2": _conn()}}, [{"type": "INTERNAL", "path": ["repository", "p1"]}])
    )
    with pytest.raises(github_api.GitHubError, match="couldn't read some reviews"):
        github_api._reviews(c, "acme/api", [1, 2])
    # More pages with no cursor to reach them: an error too.
    c = _CannedGraphQL(({"repository": {"p1": _conn(_rv(1), more=True)}}, []))
    with pytest.raises(github_api.GitHubError, match="no way to the rest"):
        github_api._reviews(c, "acme/api", [1])
    # A pull request deleted since the list was read has no reviews to lose.
    c = _CannedGraphQL(
        ({"repository": {"p1": None, "p2": _conn(_rv(7))}}, [{"type": "NOT_FOUND", "path": ["repository", "p1"]}])
    )
    assert github_api._reviews(c, "acme/api", [1, 2]) == {1: [], 2: [github_api._rest_review(_rv(7))]}


def test_graphql_review_ids_authors_and_timeouts(monkeypatch):
    # Ids past 32 bits come as fullDatabaseId strings and keep the REST id, so timestamps don't change.
    assert github_api._rest_review(_rv(None, full="6256925231"))["id"] == 6256925231
    # Only a User is a person: Mannequins (imported placeholders) and apps are skipped like bots.
    assert github_api._is_bot(github_api._rest_review(_rv(1, "Mannequin", "jdoe"))["user"])
    assert github_api._is_bot(github_api._rest_review(_rv(1, "Bot", "renovate"))["user"])
    assert not github_api._is_bot(github_api._rest_review(_rv(1))["user"])
    # A query too big to answer in time is asked again in halves.
    monkeypatch.setattr(github_api, "REVIEW_BATCH", 2)
    c = _CannedGraphQL(
        github_api.GitHubError("timeout"),
        ({"repository": {"p1": _conn(_rv(1))}}, []),
        ({"repository": {"p2": _conn()}}, []),
    )
    assert [r["id"] for r in github_api._reviews(c, "acme/api", [1, 2])[1]] == [1]
    assert c.asked == [[1, 2], [1], [2]]
    c = _CannedGraphQL(github_api.RateLimited("later"))
    with pytest.raises(github_api.RateLimited):
        github_api._reviews(c, "acme/api", [1, 2])


def test_graphql_rate_limit_running_out_stops_the_fetch(github, monkeypatch):
    waits = []
    FakeGitHub.graphql_limited = 99
    with pytest.raises(github_api.RateLimited):
        github_api.Client(GH_TOKEN, sleep=waits.append).graphql("query { x }", {})
    assert len(waits) == github_api.ATTEMPTS - 1  # no pointless wait after the last try


def test_a_pull_request_restated_as_a_decision_is_left_out():
    from sovittu.pipeline.extract import describes_work

    def msg(ts, text, reply=True):
        return {"ts": ts, "text": text, "reply": reply, "who": "P-1", "reactions": {}}

    by_ts = {
        m["ts"]: m
        for m in [
            msg("1.0", "Pull request #12: Move jobs to SQS\nSwitches the worker to SQS instead of Redis.", reply=False),
            msg("2.0", "Approved the pull request"),
            msg("3.0", "Merged pull request #12: Move jobs to SQS https://github.com/o/r/pull/12"),
            msg("4.0", "Pull request #13: Logging\nFrom now on all new services log as JSON.", reply=False),
            msg("5.0", "Should we keep Redis for the cache? I'd rather we drop it."),
            msg("6.0", "Issue ENG-4: Queue design\nWhat the queue does.", reply=False),
        ]
    }

    def dec(*sources, channel="gh.o.r", typ="decision"):
        return {"type": typ, "channel": channel, "sources": list(sources)}

    assert describes_work(dec("1.0"), by_ts)  # the description says what the change does
    assert describes_work(dec("1.0", "2.0", "3.0"), by_ts)  # plus its approval and merge
    assert not describes_work(dec("4.0"), by_ts)  # sets a rule beyond this change
    assert not describes_work(dec("1.0", "5.0"), by_ts)  # the discussion weighed options
    assert describes_work(dec("6.0", channel="linear.eng"), by_ts)
    assert not describes_work(dec("1.0", channel="eng"), by_ts)  # Slack is never filtered this way
    assert not describes_work(dec("1.0", typ="commitment"), by_ts)
    assert not describes_work(dec("9.9"), by_ts)  # a source the unit doesn't have: left to `clean`


# Repositories are read several at a time.


class _Writer:
    def __init__(self):
        self.written = []

    def messages(self, folder, msgs):
        self.written.append((folder, msgs))


def _repos(*names):
    return [{"id": 100 + k, "full_name": n, "private": False, "archived": False} for k, n in enumerate(names)]


def _counts(**kw):
    return {"pulls": 1, "issues": 0, "comments": 0, "merged": 0, **kw}


def _fetch(names, wanted=None, progress=None, client=None):
    from datetime import date

    w = _Writer()
    client = client or github_api.Client(GH_TOKEN)
    kw = {"progress": progress} if progress else {}
    res = github_api.fetch_into(
        client, w, wanted or ["acme/*"], date(2026, 1, 1), date(2026, 12, 31), repos=_repos(*names), **kw
    )
    return res, w, client


def test_repositories_land_in_the_order_asked_whatever_finishes_first(monkeypatch):
    import time

    finished = []

    def fake_repo(client, full, start, end, people):
        if full == "acme/a":
            time.sleep(0.3)  # the first repository is the slowest
        finished.append(full)
        return [{"ts": "1767225600.000001", "text": f"from {full}"}], _counts()

    monkeypatch.setattr(github_api, "_repo", fake_repo)
    res, w, _ = _fetch(["acme/a", "acme/b", "acme/c"])
    assert finished[-1] == "acme/a"  # it did finish last
    assert res.repos == ["acme/a", "acme/b", "acme/c"]
    assert [f for f, _ in w.written] == ["gh.acme.a", "gh.acme.b", "gh.acme.c"]
    assert [m[0]["text"] for _, m in w.written] == ["from acme/a", "from acme/b", "from acme/c"]
    assert res.pulls == 3


def test_repositories_are_read_at_the_same_time(monkeypatch):
    monkeypatch.setattr(github_api, "REPO_WORKERS", 3)  # read by the pool when it is made
    barrier = threading.Barrier(3, timeout=5)  # only passes if three run together

    def fake_repo(client, full, start, end, people):
        barrier.wait()
        return [], _counts()

    monkeypatch.setattr(github_api, "_repo", fake_repo)
    res, _, _ = _fetch(["acme/a", "acme/b", "acme/c"])
    assert res.repos == ["acme/a", "acme/b", "acme/c"]


def test_a_repository_that_fails_is_skipped_and_the_others_land(monkeypatch):
    def fake_repo(client, full, start, end, people):
        if full == "acme/b":
            raise github_api.GitHubError("GitHub answered 500")
        return [], _counts()

    monkeypatch.setattr(github_api, "_repo", fake_repo)
    res, w, client = _fetch(["acme/a", "acme/b", "acme/c"])
    assert res.repos == ["acme/a", "acme/c"] and res.skipped == {"acme/b": "GitHub answered 500"}
    assert [f for f, _ in w.written] == ["gh.acme.a", "gh.acme.c"]
    assert not client.stop.is_set()


def test_every_repository_failing_is_an_error(monkeypatch):
    def fake_repo(client, full, start, end, people):
        raise github_api.GitHubError("boom")

    monkeypatch.setattr(github_api, "_repo", fake_repo)
    with pytest.raises(github_api.GitHubError, match="no repository fetched"):
        _fetch(["acme/a", "acme/b"])


def test_an_escaping_error_stops_the_repositories_still_being_read(monkeypatch):
    monkeypatch.setattr(github_api, "REPO_WORKERS", 2)
    waiting, stopped_early = threading.Event(), threading.Event()

    def fake_repo(client, full, start, end, people):
        if full == "acme/a":
            assert waiting.wait(5)
            raise github_api.RateLimited("out of requests")
        waiting.set()
        if client.stop.wait(5):  # stands in for the next request or wait: it ends when the fetch stops
            stopped_early.set()
        return [], _counts()

    monkeypatch.setattr(github_api, "_repo", fake_repo)
    client = github_api.Client(GH_TOKEN)
    with pytest.raises(github_api.RateLimited):
        _fetch(["acme/a", "acme/b"], client=client)
    assert client.stop.is_set()
    assert stopped_early.wait(5)


def test_a_base_exception_from_progress_stops_the_fetch(monkeypatch):
    def fake_repo(client, full, start, end, people):
        if full != "acme/a":
            client.stop.wait(5)
        return [], _counts()

    monkeypatch.setattr(github_api, "_repo", fake_repo)
    client = github_api.Client(GH_TOKEN)

    def progress(line):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        _fetch(["acme/a", "acme/b"], progress=progress, client=client)
    assert client.stop.is_set()


def test_a_stopped_client_sends_nothing_and_its_waits_end(monkeypatch):
    import time

    client = github_api.Client(GH_TOKEN)
    client.stop.set()
    with pytest.raises(github_api.Stopped):
        client.get("/user")
    assert client.calls == 0
    assert not issubclass(github_api.Stopped, Exception)  # never mistaken for a repository's own error
    t = time.monotonic()
    client._sleep(30)
    assert time.monotonic() - t < 1


def test_a_login_in_two_repositories_registers_one_user(monkeypatch):
    lookups = []

    def get(self, path, **kw):
        lookups.append(path)
        return PEOPLE["willk"], {}

    monkeypatch.setattr(github_api.Client, "get", get)
    barrier = threading.Barrier(2, timeout=5)

    def fake_repo(client, full, start, end, people):
        barrier.wait()  # both repositories ask for the same person at once
        uid = people.person("willk", sure=True)
        return [{"ts": "1767225600.000001", "user": uid, "text": full}], _counts()

    monkeypatch.setattr(github_api, "_repo", fake_repo)
    res, w, _ = _fetch(["acme/a", "acme/b"])
    assert lookups == ["/users/willk"]
    assert [u["name"] for u in res.users] == ["willk"] and res.people == 1
    assert {m[0]["user"] for _, m in w.written} == {"GH102"}


def test_bot_counts_from_parallel_repositories_add_up(monkeypatch):
    def fake_repo(client, full, start, end, people):
        for _ in range(500):
            people.count_bot()
        return [], _counts()

    monkeypatch.setattr(github_api, "_repo", fake_repo)
    res, _, _ = _fetch(["acme/a", "acme/b", "acme/c", "acme/d"])
    assert res.bots_skipped == 2000


def test_real_fetch_in_parallel_matches_the_fake_servers_answers(github):
    res, w, _ = _fetch(["acme/api", "acme/web"], wanted=["acme/api", "acme/web"], client=github_api.Client(GH_TOKEN))
    assert res.repos == ["acme/api", "acme/web"]
    assert [f for f, _ in w.written] == ["gh.acme.api", "gh.acme.web"]


def test_in_order_keeps_order_uses_daemon_threads_and_hands_back_errors():
    """Results come back in the order given whatever finishes first; workers are daemon
    threads, so an interrupted fetch never waits for them at exit."""
    import threading
    import time as time_mod

    seen_daemon = []

    def fn(x):
        seen_daemon.append(threading.current_thread().daemon)
        time_mod.sleep(0.05 * (3 - x))  # the first finishes last
        if x == 1:
            raise github_api.GitHubError("nope")
        return x * 10

    got = list(github_api._in_order(fn, [0, 1, 2], 3))
    assert [i for i, _ in got] == [0, 1, 2]
    assert got[0][1] == 0 and isinstance(got[1][1], github_api.GitHubError) and got[2][1] == 20
    assert seen_daemon and all(seen_daemon)

"""`sovittu fetch --notion` against a fake Notion REST API."""

import json
import sys
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import ClassVar
from urllib.parse import parse_qs, urlsplit

import pytest
from test_linear import read_zip

from sovittu.fetch import notion as notion_api
from sovittu.fetch.writer import ExportWriter

TOKEN = "ntn_" + "a" * 40


def rt(text, **extra):
    return {"type": "text", "plain_text": text, **extra}


def mention(uid, name):
    return {
        "type": "mention",
        "plain_text": f"@{name}",
        "mention": {"type": "user", "user": {"object": "user", "id": uid}},
    }


def block(i, kind, *texts, children=False, **data):
    return {
        "object": "block",
        "id": i,
        "type": kind,
        "has_children": children,
        kind: {"rich_text": [t if isinstance(t, dict) else rt(t) for t in texts], **data},
    }


def page(i, title, created, edited, by, parent=None, prop="title"):
    return {
        "object": "page",
        "id": i,
        "created_time": created,
        "last_edited_time": edited,
        "created_by": {"object": "user", "id": by},
        "archived": False,
        "parent": parent or {"type": "workspace", "workspace": True},
        "properties": {prop: {"id": "t", "type": "title", "title": [rt(title)]}},
    }


PEOPLE = {
    "u-sarah": {"id": "u-sarah", "type": "person", "name": "Sarah Lee", "person": {"email": "sarah@acme.test"}},
    "u-will": {"id": "u-will", "type": "person", "name": "Will Kim", "person": {"email": "will@acme.test"}},
    "u-olga": {"id": "u-olga", "type": "person", "name": "Olga Petrova", "person": {"email": "olga@acme.test"}},
    "u-bot": {"id": "u-bot", "type": "bot", "name": "Zapier", "bot": {}},
}
PAGES = [
    page("pg1", "Queue design", "2026-03-01T09:00:00.000Z", "2026-03-10T09:00:00.000Z", "u-sarah"),
    page(
        "pg2",
        "Retro notes",
        "2025-12-01T09:00:00.000Z",
        "2026-04-02T09:00:00.000Z",
        "u-olga",
        {"type": "page_id", "page_id": "pg1"},
    ),
    page(
        "pg3",
        "Ship the queue",
        "2026-05-01T09:00:00.000Z",
        "2026-05-02T09:00:00.000Z",
        "u-will",
        {"type": "database_id", "database_id": "db1"},
        prop="Name",
    ),
    page("pg4", "Ancient", "2024-01-01T09:00:00.000Z", "2025-01-01T09:00:00.000Z", "u-sarah"),
    page("pg5", "Synced by a bot", "2026-06-01T09:00:00.000Z", "2026-06-01T09:00:00.000Z", "u-bot"),
    page("pg6", "Long page", "2026-07-01T09:00:00.000Z", "2026-07-02T09:00:00.000Z", "u-will"),
    page("pg7", "Made now, edited later", "2026-12-30T09:00:00.000Z", "2027-02-01T09:00:00.000Z", "u-sarah"),
]
DATABASES = {
    "db1": {
        "object": "database",
        "id": "db1",
        "title": [rt("Roadmap DB")],
        "parent": {"type": "workspace", "workspace": True},
    }
}
BLOCKS = {
    "pg1": [
        block("b1", "heading_1", "Decision"),
        block("b2", "paragraph", "We pick SQS. ", rt("ask "), mention("u-olga", "Olga Petrova")),
        block("b3", "bulleted_list_item", "dead-letter queue", children=True),
        block("b4", "to_do", "write the runbook", checked=True),
        block("b5", "to_do", "page oncall", checked=False),
        block("b6", "quote", "slow is fine"),
        block("b7", "callout", "careful"),
        block("b8", "toggle", "details", children=True),
        {"object": "block", "id": "b9", "type": "image", "has_children": False, "image": {"type": "file"}},
        block("b10", "code", "ignored code"),
    ],
    "b3": [block("c1", "paragraph", "after three failures", children=True)],
    "b8": [block("c2", "paragraph", "the toggle body")],
    "c1": [block("d1", "paragraph", "level two", children=True)],
    "d1": [block("h1", "paragraph", "level three", children=True)],
    "h1": [block("i1", "paragraph", "level four")],
    "pg2": [block("e1", "paragraph", "What went well")],
    "pg3": [block("f1", "paragraph", "A row of the roadmap")],
    "pg6": [block(f"g{i}", "paragraph", "x" * 2000) for i in range(5)],
    "pg7": [],
    "pg5": [],
    "pg4": [],
}
COMMENTS = {
    "pg2": [
        {
            "id": "k1",
            "created_by": {"id": "u-will"},
            "created_time": "2026-04-03T09:00:00.000Z",
            "rich_text": [rt("Agreed, ship it")],
        },
        {
            "id": "k2",
            "created_by": {"id": "u-bot"},
            "created_time": "2026-04-03T09:01:00.000Z",
            "rich_text": [rt("Synced")],
        },
        {
            "id": "k3",
            "created_by": {"id": "u-sarah"},
            "created_time": "2026-04-04T09:00:00.000Z",
            "rich_text": [rt("cc "), mention("u-olga", "Olga Petrova")],
        },
        {
            "id": "k4",
            "created_by": {"id": "u-will"},
            "created_time": "2027-04-03T09:00:00.000Z",
            "rich_text": [rt("later")],
        },
        {"id": "k5", "created_by": {"id": "u-will"}, "created_time": "2026-04-05T09:00:00.000Z", "rich_text": []},
    ]
}


class FakeNotion(BaseHTTPRequestHandler):
    calls: ClassVar[list] = []
    limited = 0  # answer this many requests with 429 first
    comments_forbidden = False
    users_forbidden = False
    per_page = 2

    def log_message(self, *a):
        pass

    def do_GET(self):
        self._go("GET", None)

    def do_POST(self):
        self._go("POST", json.loads(self.rfile.read(int(self.headers["Content-Length"]))))

    def _go(self, method, body):
        u = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        FakeNotion.calls.append((method, u.path, q, body, dict(self.headers)))
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self._send(401, {"object": "error", "code": "unauthorized"})
        assert self.headers.get("Notion-Version") == "2022-06-28"
        if FakeNotion.limited:
            FakeNotion.limited -= 1
            return self._send(429, {"object": "error"}, {"Retry-After": "3"})
        p = u.path
        if p == "/users/me":
            return self._send(200, {"object": "user", "type": "bot", "name": "Sovittu"})
        if p.startswith("/users/"):
            who = PEOPLE.get(p.rsplit("/", 1)[-1])
            if FakeNotion.users_forbidden or who is None:
                return self._send(403 if FakeNotion.users_forbidden else 404, {"object": "error"})
            return self._send(200, who)
        if p == "/search":
            assert body["sort"] == {"direction": "descending", "timestamp": "last_edited_time"}
            items = sorted(PAGES, key=lambda x: x["last_edited_time"], reverse=True)
            return self._send(200, self._page(items, body.get("start_cursor")))
        if p.startswith("/pages/"):
            return self._send(200, next(x for x in PAGES if x["id"] == p.rsplit("/", 1)[-1]))
        if p.startswith("/databases/"):
            return self._send(200, DATABASES[p.rsplit("/", 1)[-1]])
        if p.startswith("/blocks/") and p.endswith("/children"):
            return self._send(200, self._page(BLOCKS.get(p.split("/")[2], []), q.get("start_cursor")))
        if p == "/comments":
            if FakeNotion.comments_forbidden:
                return self._send(403, {"object": "error", "code": "restricted_resource"})
            return self._send(200, self._page(COMMENTS.get(q["block_id"], []), q.get("start_cursor")))
        return self._send(404, {"object": "error"})

    def _page(self, items, cursor):
        n = int(cursor or 0)
        more = n + FakeNotion.per_page < len(items)
        return {
            "object": "list",
            "results": items[n : n + FakeNotion.per_page],
            "has_more": more,
            "next_cursor": str(n + FakeNotion.per_page) if more else None,
        }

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
def notion(monkeypatch):
    FakeNotion.calls, FakeNotion.limited = [], 0
    FakeNotion.comments_forbidden = FakeNotion.users_forbidden = False
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeNotion)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("SOVITTU_NOTION_API", f"http://127.0.0.1:{srv.server_address[1]}")
    monkeypatch.setenv("NOTION_TOKEN", TOKEN)
    yield FakeNotion
    srv.shutdown()


SLACK_USERS = [
    {"id": "U1", "name": "sarah", "profile": {"real_name": "Sarah Lee", "display_name": "sarah"}},
    {"id": "U2", "name": "will", "profile": {"real_name": "W. Kim", "email": "Will@Acme.test"}},
]


def run(tmp_path, wanted, since="2026-01-01", until="2026-12-31", slack_users=None, waits=None, **kw):
    client = notion_api.Client(TOKEN, sleep=(waits.append if waits is not None else lambda s: None))
    with ExportWriter(tmp_path / "x.zip") as w:
        res = notion_api.fetch_into(
            client, w, wanted, date.fromisoformat(since), date.fromisoformat(until), slack_users=slack_users, **kw
        )
        w.finish(res.public, res.private_meta, res.users)
    chans, meta = read_zip(tmp_path / "x.zip")
    return res, chans.get("notion.pages", []), meta


def test_pages_become_threads_with_text_and_comments(notion, tmp_path):
    res, msgs, meta = run(tmp_path, ["all"], slack_users=SLACK_USERS)
    by = {m["text"].split("\n")[0]: m for m in msgs if m["text"].startswith("Page: ")}
    assert set(by) == {
        "Page: Queue design",
        "Page: Retro notes",
        "Page: Ship the queue",
        "Page: Long page",
        "Page: Made now, edited later",
    }
    q = by["Page: Queue design"]
    assert q["text"].startswith(
        "Page: Queue design\n# Decision\nWe pick SQS. ask <@"
    )  # Olga, a mention, becomes markup
    assert "- dead-letter queue\n  after three failures" in q["text"]
    assert "[x] write the runbook\n[ ] page oncall\n> slow is fine\ncareful\ndetails\n  the toggle body" in q["text"]
    assert "level three" in q["text"] and "level four" not in q["text"]  # three levels of children, no more
    assert "```\nignored code\n```" in q["text"]  # code blocks are read
    assert q["user"] == "U1" and q["ts"].split(".")[0] == str(int(_ts("2026-03-01T09:00:00Z")))  # created in the period
    r = by["Page: Retro notes"]  # created in 2025: placed at its last edit
    assert (
        r["ts"].split(".")[0] == str(int(_ts("2026-04-02T09:00:00Z")))
        and r["text"] == "Page: Retro notes\nWhat went well"
    )
    assert (
        by["Page: Ship the queue"]["text"] == "Page: Ship the queue\nA row of the roadmap"
    )  # a database row, by its title property
    assert by["Page: Ship the queue"]["user"] == "U2"  # matched by email, any case
    replies = [m for m in msgs if m.get("thread_ts") == r["ts"] and m is not r]
    assert (
        replies[0]["text"] == "Agreed, ship it"
        and replies[1]["text"].startswith("cc <@")
        and replies[1]["user"] == "U1"
    )
    assert replies[0]["user"] == "U2" and replies[0]["sovittu_subject"] == "Page: Retro notes"
    assert len(replies) == 2 and r["reply_count"] == 2  # the bot, the later comment and the empty one are out
    # Bots, the stale page and ... the made-now page is in because it was created in the period.
    assert "Page: Synced by a bot" not in by and "Page: Ancient" not in by
    assert by["Page: Made now, edited later"]["ts"].split(".")[0] == str(int(_ts("2026-12-30T09:00:00Z")))
    assert (res.pages, res.comments, res.bots_skipped, res.linked) == (5, 2, 2, 2)
    assert meta["groups.json"][0]["name"] == "notion.pages" and meta["channels.json"] == []
    assert any(
        u["real_name"] == "Olga Petrova" and u["profile"]["email"] == "olga@acme.test" for u in meta["users.json"]
    )
    assert not any(u["real_name"] == "Zapier" for u in meta["users.json"])


def _ts(iso):
    from datetime import datetime

    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def test_text_is_capped(notion, tmp_path):
    _, msgs, _ = run(tmp_path, ["all"])
    long = next(m for m in msgs if m["text"].startswith("Page: Long page"))
    body = long["text"].split("\n", 1)[1]
    assert len(body) <= notion_api.MAX_TEXT + len(" …(cut)") and body.endswith("…(cut)")
    # It stopped reading blocks once it had enough.
    asked = [c for c in notion.calls if c[1] == "/blocks/pg6/children"]
    assert len(asked) <= 3


def test_period_filtering(notion, tmp_path):
    # April 3 only: pg2 was last edited on the 2nd, before the period, so it isn't read; nothing is
    # written empty, with a note, not a failure.
    res, msgs, _ = run(tmp_path, ["all"], since="2026-04-03", until="2026-04-03")
    assert msgs == [] and res.notes
    res, msgs, meta = run(tmp_path, ["all"], since="2026-08-01", until="2026-08-31")
    assert msgs == [] and res.pages == 0 and any("no page was created, edited or commented" in n for n in res.notes)
    assert meta["groups.json"][0]["name"] == "notion.pages"
    res, msgs, _ = run(tmp_path, ["all"], since="2026-04-02", until="2026-04-02")
    assert [m["text"] for m in msgs if m["text"].startswith("Page:")] == ["Page: Retro notes\nWhat went well"]
    assert not any(m["text"].startswith("Agreed") for m in msgs)  # the comment is on the 3rd


def test_search_paging_and_early_stop(notion, tmp_path):
    run(tmp_path, ["all"], since="2026-06-30", until="2026-07-31", pages=None)
    searches = [c for c in notion.calls if c[1] == "/search"]
    # Sorted by last edit, newest first, 2 a page: stops after the first batch older than the period.
    cursors = [c[3].get("start_cursor") for c in searches]
    assert cursors[0] is None and len(searches) < 4
    assert all(c[3]["filter"] == {"property": "object", "value": "page"} for c in searches)
    notion.calls.clear()
    pages = notion_api.list_pages(notion_api.Client(TOKEN))
    assert (
        len(pages) == 7 and len([c for c in notion.calls if c[1] == "/search"]) == 4
    )  # a full listing follows every cursor
    assert all(c[4]["Authorization"] == f"Bearer {TOKEN}" for c in notion.calls)


def test_names_match_pages_and_their_parents(notion, tmp_path):
    # A parent page's name picks its sub-pages too; a database's name picks its rows.
    _, msgs, _ = run(tmp_path, ["Queue design"])
    assert {m["text"].split("\n")[0] for m in msgs if m["text"].startswith("Page:")} == {
        "Page: Queue design",
        "Page: Retro notes",
    }
    _, msgs, _ = run(tmp_path, ["road*"])
    assert {m["text"].split("\n")[0] for m in msgs if m["text"].startswith("Page:")} == {"Page: Ship the queue"}
    _, msgs, _ = run(tmp_path, ["Queue design", "Retro*", "Long*"])
    assert len([m for m in msgs if m["text"].startswith("Page:")]) == 3
    with pytest.raises(notion_api.NotionError, match="Nope"):
        run(tmp_path, ["Queue design", "Nope"])


def test_rate_limit_waits_with_retry_after(notion, tmp_path):
    waits = []
    notion.limited = 2
    _, msgs, _ = run(tmp_path, ["all"], waits=waits)
    assert waits == [3.0, 3.0] and msgs
    notion.limited = 99
    with pytest.raises(notion_api.RateLimited):
        notion_api.whoami(notion_api.Client(TOKEN, sleep=waits.append))
    assert len(waits) == 2 + notion_api.ATTEMPTS - 1  # no pointless wait after the last try


def test_unreadable_comments_and_users_are_said_not_hidden(notion, tmp_path):
    notion.comments_forbidden = True
    res, msgs, _ = run(tmp_path, ["all"])
    assert any("read comments" in n for n in res.notes) and res.comments == 0 and len(res.notes) == 1
    assert any(m["text"].startswith("Page: Retro notes") for m in msgs)
    notion.comments_forbidden, notion.users_forbidden = False, True
    res, msgs, meta = run(tmp_path, ["all"])
    assert res.unknown_people >= 3 and any(m["text"].startswith("Page: Queue design") for m in msgs)
    assert all(u["id"].startswith("NT") for u in meta["users.json"])  # registered by id, nameless


def test_errors_and_local_only(notion, tmp_path):
    with pytest.raises(notion_api.NotionError, match="rejected the token"):
        notion_api.whoami(notion_api.Client("ntn_" + "b" * 40))
    with pytest.raises(notion_api.NotionError, match="doesn't look like"):
        notion_api.Client("bad")
    with pytest.raises(notion_api.NotionError, match="no Notion token"):
        notion_api.Client("")
    with pytest.raises(notion_api.NotionError, match="local test server"):
        notion_api.Client(TOKEN, base="https://evil.test")
    assert not (tmp_path / "x.zip").exists()


def test_page_made_before_and_edited_after_the_period_keeps_its_comments(notion, tmp_path, monkeypatch):
    # pg1: created March 1, edited March 10; a comment on March 5 is all that falls in March 5.
    monkeypatch.setitem(
        COMMENTS,
        "pg1",
        [
            {
                "id": "k9",
                "created_by": {"id": "u-will"},
                "created_time": "2026-03-05T09:00:00.000Z",
                "rich_text": [rt("a note in the period")],
            }
        ],
    )
    res, msgs, _ = run(tmp_path, ["all"], since="2026-03-05", until="2026-03-05")
    assert [(m["text"], m["sovittu_subject"]) for m in msgs] == [("a note in the period", "Page: Queue design")]
    assert not any(m["text"].startswith("Page:") for m in msgs)  # the opening post is outside the period
    assert (res.pages, res.comments) == (1, 1)


def test_block_level_comments_are_read_and_capped(notion, tmp_path, monkeypatch):
    monkeypatch.setitem(
        COMMENTS,
        "b2",
        [
            {
                "id": "k7",
                "created_by": {"id": "u-will"},
                "created_time": "2026-03-05T09:00:00.000Z",
                "rich_text": [rt("inline thought")],
            }
        ],
    )
    res, msgs, _ = run(tmp_path, ["Queue design"], since="2026-03-01", until="2026-03-31")
    inline = next(m for m in msgs if m["text"] == "inline thought")
    top = next(m for m in msgs if m["text"].startswith("Page: Queue design"))
    assert inline["thread_ts"] == top["ts"] and inline["sovittu_subject"] == "Page: Queue design"
    asked = [c[2]["block_id"] for c in notion.calls if c[1] == "/comments"]
    assert "pg1" in asked and "b2" in asked and "c1" in asked  # the page, a block, a nested block
    notion.calls.clear()
    monkeypatch.setattr(notion_api, "MAX_BLOCK_COMMENTS", 2)
    res, msgs, _ = run(tmp_path, ["Queue design"], since="2026-03-01", until="2026-03-31")
    assert len([c for c in notion.calls if c[1] == "/comments" and c[2]["block_id"] in ("pg1", "b1", "b2", "b3")]) == 3
    assert any("first 2 blocks" in n for n in res.notes)


def test_more_block_kinds_are_read(notion, tmp_path, monkeypatch):
    blocks = {
        **BLOCKS,
        "pg1": [
            {"object": "block", "id": "cl", "type": "column_list", "has_children": True, "column_list": {}},
            {"object": "block", "id": "tb", "type": "table", "has_children": True, "table": {"table_width": 2}},
            {
                "object": "block",
                "id": "sy",
                "type": "synced_block",
                "has_children": True,
                "synced_block": {"synced_from": {"block_id": "orig"}},
            },
            block("cd", "code", "x = 1"),
        ],
        "cl": [{"object": "block", "id": "co", "type": "column", "has_children": True, "column": {}}],
        "co": [block("cp", "paragraph", "in a column")],
        "tb": [
            {
                "object": "block",
                "id": "r1",
                "type": "table_row",
                "has_children": False,
                "table_row": {"cells": [[rt("a")], [rt("b")]]},
            }
        ],
        "orig": [block("op", "paragraph", "synced text")],
    }
    monkeypatch.setattr(sys.modules[__name__], "BLOCKS", blocks)
    _, msgs, _ = run(tmp_path, ["Queue design"], since="2026-03-01", until="2026-03-31")
    text = next(m["text"] for m in msgs if m["text"].startswith("Page: Queue design"))
    assert text == "Page: Queue design\nin a column\na | b\nsynced text\n```\nx = 1\n```"


def test_title_mentions_and_unnamed_people(notion, tmp_path, monkeypatch):
    # A title with a user mention: the subject carries ID markup, and the person is registered.
    pg = page("pg8", "x", "2026-03-20T09:00:00.000Z", "2026-03-20T09:00:00.000Z", "u-will")
    pg["properties"]["title"]["title"] = [rt("1:1 with "), mention("u-olga", "Olga Petrova")]
    monkeypatch.setattr(sys.modules[__name__], "PAGES", [*PAGES, pg])
    monkeypatch.setitem(BLOCKS, "pg8", [])
    res, msgs, meta = run(tmp_path, ["all"], since="2026-03-20", until="2026-03-20")
    assert msgs[0]["text"].startswith("Page: 1:1 with <@NT") and "Olga" not in msgs[0]["text"]
    assert any(u["real_name"] == "Olga Petrova" for u in meta["users.json"])
    # Users that can't be looked up keep the name the API did give (a mention's text).
    notion.users_forbidden = True
    res, msgs, meta = run(tmp_path, ["all"], since="2026-03-20", until="2026-03-20")
    assert any(u["real_name"] == "Olga Petrova" for u in meta["users.json"])
    assert res.unknown_people == 1  # Will, created the page, has no name anywhere


def test_glob_characters_in_a_picked_title_match_itself(notion, tmp_path, monkeypatch):
    pg = page("pg9", "[Draft] Plan", "2026-03-21T09:00:00.000Z", "2026-03-21T09:00:00.000Z", "u-will")
    monkeypatch.setattr(sys.modules[__name__], "PAGES", [*PAGES, pg])
    monkeypatch.setitem(BLOCKS, "pg9", [])
    _, msgs, _ = run(tmp_path, ["[Draft] Plan"], since="2026-03-21", until="2026-03-21")
    assert [m["text"] for m in msgs] == ["Page: [Draft] Plan"]

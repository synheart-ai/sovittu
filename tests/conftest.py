import json
import os
import socket
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pytest


def ts(iso: str, micro: int = 0) -> str:
    """A Slack ts for a UTC time like '2026-03-04T10:00'."""
    t = datetime.fromisoformat(iso).replace(tzinfo=timezone.utc).timestamp()
    return f"{t:.0f}.{micro:06d}"


USERS = [
    {
        "id": "U1",
        "name": "sarah",
        "real_name": "Sarah Lee",
        "profile": {
            "real_name": "Sarah Lee",
            "display_name": "sarah",
            "first_name": "Sarah",
            "email": "sarah@acme.test",
        },
    },
    {
        "id": "U2",
        "name": "will.k",
        "real_name": "Will Kim",
        "profile": {"real_name": "Will Kim", "display_name": "Will", "first_name": "Will"},
    },
    {
        "id": "U3",
        "name": "sarah.b",
        "real_name": "Sarah Bloom",
        "profile": {"real_name": "Sarah Bloom", "display_name": "", "first_name": "Sarah"},
    },
    {"id": "B1", "name": "github", "is_bot": True, "profile": {"real_name": "GitHub"}},
]

CHANNELS = [
    {"id": "C1", "name": "eng"},
    {"id": "C2", "name": "random"},
    {"id": "C3", "name": "old", "is_archived": True},
]
GROUPS = [{"id": "G1", "name": "leads"}]
DMS = [{"id": "D1", "members": ["U1", "U2"]}]


def make_export(path, files: dict[str, list], *, prefix: str = "", groups=True, dms=True):
    with zipfile.ZipFile(path, "w") as z:

        def put(name, obj):
            z.writestr(prefix + name, json.dumps(obj))

        put("channels.json", CHANNELS)
        put("users.json", USERS)
        if groups:
            put("groups.json", GROUPS)
        if dms:
            put("dms.json", DMS)
        for name, msgs in files.items():
            put(name, msgs)
    return path


@pytest.fixture
def export_zip(tmp_path):
    t_parent = ts("2026-03-04T10:00")
    files = {
        "eng/2026-03-04.json": [
            {
                "type": "message",
                "user": "U1",
                "ts": t_parent,
                "thread_ts": t_parent,
                "reply_count": 2,
                "text": "Should we move to <https://github.com/acme/api/pull/12|PR 12>? cc <@U2>",
                "reactions": [{"name": "+1", "users": ["U2", "U3"], "count": 2}],
            },
            {
                "type": "message",
                "subtype": "channel_join",
                "user": "U3",
                "ts": ts("2026-03-04T10:01"),
                "text": "<@U3> has joined",
            },
            {
                "type": "message",
                "user": "U2",
                "ts": ts("2026-03-04T10:05"),
                "thread_ts": t_parent,
                "text": "Agreed, let's go with Postgres. Sarah, can you own it &amp; ping sarah@acme.test?",
            },
            {
                "type": "message",
                "user": "U1",
                "ts": ts("2026-03-04T10:07"),
                "thread_ts": t_parent,
                "text": "Yes, I will. Will said the same yesterday.",
            },
            {"type": "message", "user": "U3", "ts": ts("2026-03-04T11:00"), "text": "lunch?"},
            {"type": "message", "user": "U1", "ts": ts("2026-03-04T11:10"), "text": "sure"},
            {"type": "message", "user": "U2", "ts": ts("2026-03-04T15:00"), "text": "Deploy done <!here>"},
        ],
        "eng/2026-03-05.json": [
            {
                "type": "message",
                "subtype": "bot_message",
                "bot_id": "B1",
                "username": "GitHub",
                "ts": ts("2026-03-05T09:00"),
                "text": "PR #12 merged",
            },
            {"type": "message", "user": "U2", "ts": ts("2026-03-05T09:01"), "text": "   "},
        ],
        "eng/2025-12-31.json": [
            {"type": "message", "user": "U1", "ts": ts("2025-12-31T12:00"), "text": "last year"},
        ],
        "random/2026-03-04.json": [{"type": "message", "user": "U1", "ts": ts("2026-03-04T12:00"), "text": "cat pic"}],
        "leads/2026-03-04.json": [{"type": "message", "user": "U1", "ts": ts("2026-03-04T12:00"), "text": "private"}],
        "D1/2026-03-04.json": [{"type": "message", "user": "U1", "ts": ts("2026-03-04T12:00"), "text": "secret DM"}],
    }
    return make_export(tmp_path / "export.zip", files)


@pytest.fixture(autouse=True)
def _no_real_github(monkeypatch):
    """Tests never reach the real GitHub: no token from the environment or the gh CLI."""
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    from sovittu.fetch import github as github_api

    monkeypatch.setattr(github_api, "find_token", lambda: (os.environ.get("GITHUB_TOKEN", ""), "GITHUB_TOKEN"))


@pytest.fixture(autouse=True)
def _no_real_linear_or_notion(monkeypatch):
    """Tests never reach the real Linear or Notion: no keys from the environment, and
    the API addresses point at a closed local port unless a test starts a fake server."""
    for var in ("LINEAR_API_KEY", "NOTION_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("SOVITTU_LINEAR_API", "http://127.0.0.1:9")
    monkeypatch.setenv("SOVITTU_NOTION_API", "http://127.0.0.1:9")


@pytest.fixture(autouse=True)
def _loopback_only(monkeypatch):
    """No test opens a connection to anything but this machine: a stray request to
    Linear, Notion, Slack, GitHub or Anthropic fails the test instead of leaving it."""
    real = socket.socket.connect

    def connect(self, address):
        host = address[0] if isinstance(address, tuple) else None
        if host is not None and host not in ("127.0.0.1", "::1", "localhost"):
            raise AssertionError(f"a test tried to reach {host}: only local fake servers are allowed")
        return real(self, address)

    monkeypatch.setattr(socket.socket, "connect", connect)


def page_data(path):
    """The report inside a page Sovittu wrote (index.html or story.html), and the page's view."""
    import json as _json
    import re as _re

    page = Path(path).read_text()
    raw = _re.search(r'<script type="application/json" id="sovittu-data">(.*?)</script>', page, _re.S)[1]
    view = _re.search(r'<html[^>]*data-view="([a-z]+)"', page)
    return _json.loads(raw), (view[1] if view else "story")

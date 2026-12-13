"""`sovittu fetch` against a fake Slack Web API."""

import json
import os
import stat
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import ClassVar
from urllib.parse import parse_qs

import pytest
from conftest import ts

from sovittu.cli import main
from sovittu.fetch import slack as slack_api

TOKEN = "xoxp-test-token"
CHANNELS = [
    {"id": "C1", "name": "eng", "is_private": False},
    {"id": "G1", "name": "leads", "is_private": True},
    {"id": "D1", "name": "", "is_im": True},
    {"id": "G2", "name": "mpdm-a--b-1", "is_mpim": True},
    {"id": "C2", "name": "locked", "is_private": False, "is_member": False},
]
USERS = [
    {"id": "U1", "name": "sarah", "profile": {"real_name": "Sarah Lee", "display_name": "sarah"}},
    {"id": "U2", "name": "will.k", "profile": {"real_name": "Will Kim", "display_name": "Will"}},
]
P = ts("2026-03-04T10:00")
OLD = ts("2025-12-20T10:00")  # a thread that started before the period
HISTORY = {
    "C1": [
        {
            "type": "message",
            "user": "U1",
            "ts": OLD,
            "thread_ts": OLD,
            "reply_count": 1,
            "text": "Kafka or SQS?",
            "latest_reply": ts("2026-01-05T10:00"),
        },
        {
            "type": "message",
            "user": "W0EXT00001",
            "ts": ts("2026-02-01T10:00"),
            "text": "Priya Raman here from Acme",
            "reply_users": ["W0GONE0001"],
        },
        {
            "type": "message",
            "user": "U1",
            "ts": P,
            "thread_ts": P,
            "reply_count": 1,
            "text": "let's go with Postgres, <@U2>?",
        },
        {"type": "message", "user": "U2", "ts": ts("2026-03-05T09:00"), "text": "Sarah, the PR is up"},
        {"type": "message", "user": "U1", "ts": ts("2026-03-06T09:00"), "text": "third"},
    ],
    "G1": [{"type": "message", "user": "U2", "ts": ts("2026-04-01T09:00"), "text": "leads only: hiring plan agreed"}],
}
REPLIES = {
    OLD: [
        HISTORY["C1"][0],
        {
            "type": "message",
            "user": "U2",
            "ts": ts("2026-01-05T10:00"),
            "thread_ts": OLD,
            "text": "We decided to drop Kafka, going with SQS",
        },
    ],
    P: [
        HISTORY["C1"][0],
        {"type": "message", "user": "U2", "ts": ts("2026-03-04T10:05"), "thread_ts": P, "text": "agreed"},
    ],
}


class FakeSlack(BaseHTTPRequestHandler):
    calls: ClassVar[list] = []
    limited_once = False

    def log_message(self, *a):
        pass

    def do_GET(self):
        ok = self.headers.get("Authorization") == f"Bearer {TOKEN}"
        if self.path.endswith("/files/F1") and ok:
            body, ctype = b"\x89PNG fake image bytes", "image/png"
        else:
            body, ctype = b"<html>sign in</html>", "text/html"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        method = self.path.rsplit("/", 1)[-1]
        params = {k: v[0] for k, v in parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode()).items()}
        FakeSlack.calls.append((method, params, self.headers.get("Authorization"), self.path))
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self._json({"ok": False, "error": "invalid_auth"})
        if method == "conversations.history" and not FakeSlack.limited_once:
            FakeSlack.limited_once = True
            self.send_response(429)
            self.send_header("Retry-After", "1")
            self.end_headers()
            return None
        cursor = params.get("cursor") or ""
        if method == "conversations.list":
            page = CHANNELS[:2] if not cursor else CHANNELS[2:]
            return self._json(
                {"ok": True, "channels": page, "response_metadata": {"next_cursor": "" if cursor else "p2"}}
            )
        if method == "auth.test":
            return self._json({"ok": True, "user": "sarah", "team": "Acme"})
        if method == "users.list":
            return self._json({"ok": True, "members": USERS})
        if method == "conversations.history":
            if params["channel"] == "C2":
                return self._json({"ok": False, "error": "not_in_channel"})
            msgs = [
                m
                for m in HISTORY.get(params["channel"], [])
                if float(params["oldest"]) <= float(m["ts"]) <= float(params["latest"])
            ]
            first, rest = (msgs[:3], msgs[3:]) if not cursor else (msgs[3:], [])
            return self._json(
                {
                    "ok": True,
                    "messages": first,
                    "response_metadata": {"next_cursor": "h2" if rest and not cursor else ""},
                }
            )
        if method == "users.info":
            if params["user"] == "W0EXT00001":
                return self._json(
                    {"ok": True, "user": {"id": "W0EXT00001", "name": "priya", "profile": {"real_name": "Priya Raman"}}}
                )
            return self._json({"ok": False, "error": "user_not_found"})
        if method == "conversations.replies":
            return self._json({"ok": True, "messages": REPLIES.get(params["ts"], [])})
        self._json({"ok": False, "error": "unknown_method"})
        return None

    def _json(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)


@pytest.fixture
def slack(monkeypatch):
    FakeSlack.calls = []
    FakeSlack.limited_once = False
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeSlack)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("SOVITTU_SLACK_API", f"http://127.0.0.1:{srv.server_address[1]}/api")
    monkeypatch.setenv("SLACK_TOKEN", TOKEN)
    monkeypatch.setattr(slack_api.Client, "_nap", lambda self, secs: None)
    yield FakeSlack
    srv.shutdown()


def test_fetch_writes_an_export_audit_can_read(slack, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert (
        main(
            [
                "fetch",
                "--channels",
                "eng,leads,locked",
                "--since",
                "2026-01-01",
                "--until",
                "2026-12-31",
                "--out",
                "api.zip",
            ]
        )
        == 0
    )
    out = capsys.readouterr()
    # #eng: the in-period reply of the old thread, the guest's message, the thread, 2 more; #leads: 1
    assert "7 messages from 2 channels (1 private)" in out.out
    assert "#leads: 1 message (1 page of history)" in out.out and "#eng: 6 messages (2 pages of history)" in out.out
    assert "#locked: skipped (you're not a member" in out.err
    assert "Looked up 1 person from outside the workspace" in out.out
    assert "1 person couldn't be looked up" in out.err
    assert TOKEN not in out.out + out.err

    z = tmp_path / "api.zip"
    assert stat.S_IMODE(os.stat(z).st_mode) == 0o600
    with zipfile.ZipFile(z) as f:
        names = set(f.namelist())
        assert {"channels.json", "groups.json", "users.json"} <= names
        assert json.loads(f.read("groups.json"))[0]["name"] == "leads"
        assert any(n.startswith("leads/") for n in names) and not any(n.startswith("mpdm") for n in names)

    # DMs and group DMs are never asked for; the token never goes in a URL
    asked = [(m, p.get("channel")) for m, p, _, _ in slack.calls]
    assert ("conversations.history", "D1") not in asked and ("conversations.history", "G2") not in asked
    assert all(TOKEN not in path for *_, path in slack.calls)
    assert any(m == "conversations.replies" for m, _ in asked)
    assert sum(1 for m, p, _, _ in slack.calls if m == "conversations.history" and p["channel"] == "C1") >= 2  # paged

    capsys.readouterr()
    assert (
        main(
            [
                "audit",
                "api.zip",
                "--channels",
                "eng,leads",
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
    assert "#leads (private): 1 message" in out and "#eng: 6 messages" in out
    assert "Leak check: clean" in out
    units = (tmp_path / ".sovittu" / "cache" / "units.jsonl").read_text()
    assert "Sarah" not in units and "U2" not in units
    assert "Priya" not in units and "Raman" not in units  # a Slack Connect guest, looked up with users.info
    assert "drop Kafka" in units and "Kafka or SQS" not in units  # the old thread's reply, not its parent


def test_fetch_list_and_bad_token(slack, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["fetch", "--list"]) == 0
    out = capsys.readouterr().out
    assert "#leads (private)" in out and "#eng" in out and "mpdm" not in out
    assert "#locked (not a member: join it in Slack to fetch it)" in out
    assert "✔ Slack user token for @sarah in Acme" in out
    monkeypatch.setenv("SLACK_TOKEN", "xoxp-wrong-token-123")
    assert main(["fetch", "--channels", "eng"]) == 2
    assert "rejected SLACK_TOKEN" in capsys.readouterr().err
    monkeypatch.delenv("SLACK_TOKEN")
    assert main(["fetch", "--list"]) == 2
    assert "set SLACK_TOKEN" in capsys.readouterr().err


def test_fetch_unknown_channel(slack, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["fetch", "--channels", "nope"]) == 2
    assert "not visible to this token: nope" in capsys.readouterr().err


def test_review_token_shape_and_api_override(monkeypatch, capsys):
    monkeypatch.delenv("SOVITTU_SLACK_API", raising=False)
    assert slack_api.Client("xoxp-SECRET-1234567890\r\n")._token == "xoxp-SECRET-1234567890"  # no call made
    monkeypatch.setenv("SLACK_TOKEN", "xoxp-SECRET-12\n34567890")
    assert main(["fetch", "--list"]) == 2
    err = capsys.readouterr().err
    assert "doesn't look like a Slack token" in err and "SECRET" not in err
    monkeypatch.setenv("SLACK_TOKEN", TOKEN)
    monkeypatch.setenv("SOVITTU_SLACK_API", "http://evil.test/api")
    assert main(["fetch", "--list"]) == 2
    assert "local test server" in capsys.readouterr().err


def test_review_retry_after_values():
    assert slack_api._retry_after("1.5") == 1.5
    assert slack_api._retry_after("-3") == 1.0
    assert slack_api._retry_after("Wed, 21 Oct 2026 07:28:00 GMT") == 30.0
    assert slack_api._retry_after("99999") == slack_api.MAX_WAIT


def test_review_duplicate_channel_names_fetched_once(slack, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["fetch", "--channels", "eng,eng", "--since", "2026-01-01", "--until", "2026-12-31"]) == 0
    assert "6 messages from 1 channel" in capsys.readouterr().out


def test_manifest_asks_for_exactly_the_scopes_fetch_uses():
    from pathlib import Path

    text = (Path(__file__).parent.parent / "slack-app-manifest.yaml").read_text()
    scopes = {line.strip()[2:] for line in text.splitlines() if line.startswith("      - ")}
    assert scopes == {s.strip() for s in slack_api.SCOPES.split(",")}
    assert not any(s.startswith(("im:", "mpim:", "users:read.email", "chat:")) for s in scopes)
    assert "bot:" not in text  # user scopes only


def test_nothing_fetched_writes_no_zip(slack, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["fetch", "--channels", "locked"]) == 2
    err = capsys.readouterr().err
    assert "nothing fetched, so no zip written" in err and "not a member" in err
    assert not list(tmp_path.glob("*.zip*"))


def test_history_steps_back_when_slack_sends_no_cursor():
    pages = []

    class NoCursor:
        def call(self, method, **p):
            latest = float(p["latest"])
            msgs = [{"ts": f"{t}.000000"} for t in range(1000, 0, -1) if t <= latest][:200]
            pages.append(len(msgs))
            return {"ok": True, "messages": msgs, "has_more": len(msgs) == 200}

    got = list(slack_api._history_pages(NoCursor(), "C1", 0, 2000))
    assert len(got) == 1000 and len({m["ts"] for m in got}) == 1000
    assert pages[:5] == [200] * 5


def test_fetch_images_and_read_their_text_locally(slack, tmp_path, monkeypatch, capsys):
    import os as _os

    base = _os.environ["SOVITTU_SLACK_API"].rsplit("/api", 1)[0]
    shot = {
        "type": "message",
        "user": "U1",
        "ts": ts("2026-05-01T10:00"),
        "text": "",
        "files": [
            {"id": "F1", "mimetype": "image/png", "title": "bug.png", "url_private_download": f"{base}/files/F1"},
            {"id": "F2", "mimetype": "image/png", "title": "other.png", "url_private_download": f"{base}/files/F2"},
            {"id": "F3", "mimetype": "image/png", "url_private_download": "https://evil.test/F3"},
        ],
    }
    again = {**shot, "ts": ts("2026-05-01T10:05"), "files": shot["files"][:1]}
    monkeypatch.setitem(HISTORY, "G1", HISTORY["G1"] + [shot, again])
    import tempfile

    spool = tmp_path / "tmp"
    spool.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(spool))
    monkeypatch.chdir(tmp_path)
    assert main(["fetch", "--channels", "leads", "--images", "--since", "2026-01-01", "--until", "2026-12-31"]) == 0
    out = capsys.readouterr().out
    assert "1 image downloaded, 2 couldn't be" in out  # F2 is a sign-in page, F3 isn't Slack's file host
    with zipfile.ZipFile(tmp_path / "sovittu-export.zip") as z:
        assert z.read("files/F1").startswith(b"\x89PNG")
        assert z.namelist().count("files/F1") == 1  # shared twice, written once
    assert spool.is_dir() and not any(spool.iterdir())  # images waited on disk, and are gone
    from sovittu.inputs import ocr

    monkeypatch.setattr(ocr, "engine", lambda: "stub")  # CI machines have neither Vision nor Tesseract
    monkeypatch.setattr(ocr, "read", lambda imgs: dict.fromkeys(imgs, "Sarah Lee: login button is broken"))
    assert (
        main(
            [
                "audit",
                "sovittu-export.zip",
                "--channels",
                "leads",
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
    assert "Read the text in 1 of 1 image on this machine" in out and "Leak check: clean" in out
    units = (tmp_path / ".sovittu" / "cache" / "units.jsonl").read_text()
    assert "[text in image:" in units and "login button is broken" in units and "Sarah" not in units

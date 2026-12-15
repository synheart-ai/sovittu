"""`sovittu review`: a local page to confirm, merge, split or reject what audit found.

Served on 127.0.0.1 only. Every request must carry a random token made when the
command starts and a localhost Host header, so other sites open in your browser
can't read the page or post to it. Choices are saved to `.sovittu/cache/review.json`
as you make them; Build report (or Ctrl+C) rebuilds the report.
"""

from __future__ import annotations

import errno
import json
import secrets
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from sovittu.analysis.results import CONFIRMED, PENDING, REJECTED, load_review, resolve, save_review
from sovittu.files import load_json
from sovittu.outputs import agent as agent_export
from sovittu.outputs import report as report_mod
from sovittu.outputs.report import Names, day, status_label

MAX_BODY = 1 << 20


class ReviewError(Exception):
    """The review page couldn't start; the message says why and what to do."""


def items_json(cache: Path) -> dict:
    with _lock:
        settings, items = resolve(cache)
    names = Names(load_json(cache / "private.json", {}))
    out = []
    for i in items:
        c = i.cluster
        out.append(
            {
                "id": i.id,
                "type": c.type,
                "status": i.status,
                "settled": i.settled,
                "open": i.open,
                "statement": names.name(c.first["statement"]),
                "subject": names.name(c.first["subject"]),
                "scope": c.first.get("scope", ""),
                "date": day(c.first["ts"]),
                "channels": sorted({names.channel(x["unit"], x["channel"]) for x in c.candidates}),
                "reopenings": len(c.reopenings),
                "evidence": status_label(i) if c.type != "question" else "",
                "proof": i.proof_status,  # one of classify.STATUS, "" for questions
                "title": names.name(i.labels.title) if i.labels and i.labels.title else "",
                "line": names.name(i.labels.line) if i.labels and i.labels.line else "",
                "area": i.labels.area if i.labels else "",
                "kind": i.labels.kind if i.labels else "",
                "conflicts": c.conflicts,
                "merged_from": i.merged_from,
                "confidence": c.first["confidence"],
                "who": " → ".join(
                    x for x in (names.name(c.first.get("debtor", "")), names.name(c.first.get("creditor", ""))) if x
                ),
                "due": c.first.get("due", ""),
                "mentions": [
                    {
                        "id": x["id"],
                        "stance": x["stance"],
                        "date": day(x["ts"]),
                        "channel": names.channel(x["unit"], x["channel"]),
                        "statement": names.name(x["statement"]),
                        "by": names.name(x.get("made_by", "")),
                        "quotes": [q for q in (names.message(x["unit"], ts) for ts in x["sources"]) if q],
                    }
                    for x in c.candidates
                ],
            }
        )
    return {"settings": settings, "items": out}


_lock = threading.Lock()  # one choice at a time: each is load, change, save


def apply(cache: Path, action: dict) -> None:
    if not isinstance(action, dict):
        raise ValueError("expected a JSON object")
    with _lock:
        _apply(cache, action)


def _apply(cache: Path, action: dict) -> None:
    review = load_review(cache)
    kind = action.get("action")
    raw_ids = action.get("ids", [])
    if not isinstance(raw_ids, list):
        raise ValueError("ids must be a list")
    ids = [x for x in raw_ids if isinstance(x, str)]
    if kind in ("confirm", "reject"):
        for i in ids:
            review["status"][i] = CONFIRMED if kind == "confirm" else REJECTED
    elif kind == "reset":
        for i in ids:
            review["status"].pop(i, None)
            review["settled"].pop(i, None)
    elif kind in ("settled", "unsettled", "unmark"):
        for i in ids:
            if kind == "unmark":
                review["settled"].pop(i, None)
            else:
                review["settled"][i] = kind == "settled"
    elif kind == "restore":  # undo: put back exactly what was there before
        status, settled = action.get("status"), action.get("settled")
        if status not in (PENDING, CONFIRMED, REJECTED) or not (settled is None or isinstance(settled, bool)):
            raise ValueError("restore needs status pending|confirmed|rejected and settled true|false|null")
        for i in ids:
            if status == PENDING:
                review["status"].pop(i, None)
            else:
                review["status"][i] = status
            if settled is None:
                review["settled"].pop(i, None)
            else:
                review["settled"][i] = settled
    elif kind == "take_back":  # undo a merge or split: drop the last ops, if they are the ones given
        want = action.get("ops")
        if not isinstance(want, list) or not want or review["ops"][-len(want) :] != want:
            raise ValueError("that merge or split is no longer the last change")
        del review["ops"][-len(want) :]
    elif kind == "confirm_pending":
        _, items = resolve(cache)
        for it in items:
            if it.status == PENDING:
                review["status"][it.id] = CONFIRMED
    elif kind == "merge":
        if len(ids) < 2:
            raise ValueError("pick at least two items to merge")
        if len({i[:2] for i in ids}) > 1:
            raise ValueError("only items of one type can be merged (decisions, commitments or questions)")
        keep = ids[0]
        for gone in ids[1:]:
            review["ops"].append(["merge", keep, gone])
            review["status"].pop(gone, None)
            review["settled"].pop(gone, None)
    elif kind == "split":
        cid = str(action.get("id", ""))
        raw = action.get("members", [])
        if not isinstance(raw, list):
            raise ValueError("members must be a list")
        members = [m for m in raw if isinstance(m, str)]
        if cid and members:
            review["ops"].append(["split", cid, members])
    else:
        raise ValueError(f"unknown action {kind!r}")
    save_review(cache, review)


def serve(cache: Path, out_dir: Path, port: int = 7337, open_browser: bool = True) -> None:
    resolve(cache)  # fail early, before a server starts, if there's nothing to review
    token = secrets.token_urlsafe(24)
    hosts: set[str] = set()  # filled in once the port is bound

    class Handler(BaseHTTPRequestHandler):
        server_version = "sovittu"

        def log_message(self, *args):  # no request logs: they'd hold nothing useful
            pass

        def _allowed(self) -> bool:
            q = parse_qs(urlparse(self.path).query)
            got = self.headers.get("X-Sovittu-Token") or (q.get("t") or [""])[0]
            return self.headers.get("Host") in hosts and secrets.compare_digest(
                got.encode("utf-8", "replace"), token.encode()
            )

        def _send(self, status: int, body: bytes, ctype: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                "img-src data:; font-src data:; connect-src 'self'; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, status=200):
            self._send(status, json.dumps(obj, ensure_ascii=False).encode(), "application/json")

        def do_GET(self):
            if not self._allowed():
                return self._send(HTTPStatus.FORBIDDEN, b"Open the link printed by `sovittu review`.", "text/plain")
            path = urlparse(self.path).path
            if path == "/":
                return self._send(200, page(token).encode(), "text/html; charset=utf-8")
            if path == "/api/items":
                try:
                    return self._json(items_json(cache))
                except FileNotFoundError as e:
                    return self._json({"error": str(e)}, 409)
            self._send(HTTPStatus.NOT_FOUND, b"not found", "text/plain")
            return None

        def do_POST(self):
            if not self._allowed() or self.headers.get("Content-Type") != "application/json":
                return self._send(HTTPStatus.FORBIDDEN, b"forbidden", "text/plain")
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return self._json({"error": "bad Content-Length"}, 400)
            if n < 0 or n > MAX_BODY:
                return self._send(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, b"too large", "text/plain")
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except json.JSONDecodeError:
                return self._json({"error": "bad JSON"}, 400)
            path = urlparse(self.path).path
            try:
                if path == "/api/action":
                    apply(cache, body)
                    return self._json(items_json(cache))
                if path == "/api/build":
                    with _lock:
                        out = report_mod.build(cache, out_dir)
                        _refresh_export(cache)  # the agent files follow your review too
                    # A page served over http can't open a file:// link, so the server opens it.
                    opened = open_browser and _open(out.resolve().as_uri())
                    return self._json({"report": str(out.resolve()), "opened": opened})
            except FileNotFoundError as e:
                return self._json({"error": str(e)}, 409)
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            self._send(HTTPStatus.NOT_FOUND, b"not found", "text/plain")
            return None

    httpd = _bind(Handler, port)
    if port and httpd.server_address[1] != port:
        print(f"\n  Port {port} is in use (another `sovittu review`?), so this one uses {httpd.server_address[1]}.")
    port = httpd.server_address[1]
    hosts.update({f"127.0.0.1:{port}", f"localhost:{port}"})
    url = f"http://127.0.0.1:{port}/?t={token}"
    print(f"\n  Review page: {url}\n  Choices are saved as you go. Ctrl+C builds the report and stops.\n")
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    out = report_mod.build(cache, out_dir)
    _refresh_export(cache)  # the agent files follow your review too
    print(f"\n  Report: {out}")


def _bind(handler, port: int) -> ThreadingHTTPServer:
    """The server on `port`, or on the next free one when it is taken (most often by
    another `sovittu review`); port 0 lets the system pick."""
    last = min(port + 19, 65535) if port else 0
    for p in range(port, last + 1):
        try:
            return ThreadingHTTPServer(("127.0.0.1", p), handler)
        except OSError as e:
            if e.errno != errno.EADDRINUSE:
                raise ReviewError(f"can't listen on port {p} ({e.strerror}); pick another with --port") from e
            if p == last:
                busy = f"ports {port}-{last} are all in use" if port else "no free port was found"
                raise ReviewError(f"{busy} (is another `sovittu review` running?); pick one with --port") from e
    raise AssertionError("not reached")


def _open(url: str) -> bool:
    """Open `url` in a new browser tab; False when no browser could be started."""
    try:
        return webbrowser.open_new_tab(url)
    except webbrowser.Error:
        return False


def page(token: str) -> str:
    """The web bundle in its review view: no report inside (the page asks the API),
    the token for its requests, and a policy that lets it call this server."""
    from sovittu.outputs import web_report

    html = web_report.embed(web_report.page(), None, view="review")
    html = html.replace("default-src 'none';", "default-src 'none'; connect-src 'self';", 1)
    html = html.replace("<title>Sovittu · every decision</title>", "<title>Sovittu · review</title>", 1)
    return html.replace("</head>", f'<meta name="sovittu-token" content="{token}"></head>', 1)


def _refresh_export(cache: Path) -> None:
    """Write the last agent export again; a failure is said, never raised, since the
    report is already built."""
    import sys

    try:
        agent_export.refresh(cache)
    except Exception as e:
        print(f"  Warning: the agent export couldn't be refreshed ({e}); run `sovittu export` again", file=sys.stderr)

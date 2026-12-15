"""The rebuilt review page: what the API now gives it, undo actions, and how the page is served."""

import json
import re
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer

import pytest
from test_pipeline import FakeModel, run_audit, workspace  # noqa: F401  (workspace is a fixture)

from sovittu import review
from sovittu.analysis.results import load_review


@pytest.fixture
def cache(workspace, tmp_path, monkeypatch):
    assert run_audit(workspace, tmp_path, monkeypatch, FakeModel()) == 0
    return tmp_path / ".sovittu" / "cache"


def items(cache):
    return {i["id"]: i for i in review.items_json(cache)["items"]}


def decisions(cache):
    return [i for i in items(cache).values() if i["type"] == "decision"]


# --- items_json ---------------------------------------------------------------------


def test_items_carry_proof_title_line_area_kind(cache):
    got = items(cache)
    assert len(got) == 4
    for i in got.values():
        assert (i["title"], i["line"], i["area"], i["kind"]) == (
            "Short title",
            "A short line.",
            "engineering",
            "change",
        )
    by_subject = {i["subject"]: i["proof"] for i in got.values()}
    assert by_subject == {
        "primary database": "done",
        "dark mode": "reversed",
        "release cadence": "not_found",
        "incident runbook": "not_found",
    }


def test_unlabelled_items_give_empty_strings(cache):
    (cache / "labels.json").unlink()
    for i in items(cache).values():
        assert (i["title"], i["line"], i["area"], i["kind"]) == ("", "", "", "")
        assert isinstance(i["proof"], str)


def test_title_and_line_have_names_mapped(cache):
    people = json.loads((cache / "private.json").read_text())["people"]
    (p1, n1), (p2, n2) = [(k, v) for k, v in people.items() if k != "P-?"][:2]
    path = cache / "labels.json"
    labels = json.loads(path.read_text())
    for v in labels.values():
        v["title"], v["line"] = f"{p1} owns it", f"Ask {p2}"
    path.write_text(json.dumps(labels))
    for i in items(cache).values():
        assert (i["title"], i["line"]) == (f"{n1} owns it", f"Ask {n2}")


def test_missing_title_or_line_alone_is_empty(cache):
    path = cache / "labels.json"
    labels = json.loads(path.read_text())
    for v in labels.values():
        v["title"] = ""
        v.pop("line", None)
    path.write_text(json.dumps(labels))
    for i in items(cache).values():
        assert i["title"] == "" and i["line"] == ""
        assert i["area"] == "engineering"


# --- restore ------------------------------------------------------------------------


def test_restore_sets_status_and_settled_on_several_ids(cache):
    a, b, c = (i["id"] for i in decisions(cache))
    review.apply(cache, {"action": "restore", "ids": [a, b], "status": "confirmed", "settled": True})
    r = load_review(cache)
    assert r["status"] == {a: "confirmed", b: "confirmed"} and r["settled"] == {a: True, b: True}
    review.apply(cache, {"action": "restore", "ids": [b, c], "status": "rejected", "settled": False})
    r = load_review(cache)
    assert r["status"] == {a: "confirmed", b: "rejected", c: "rejected"}
    assert r["settled"] == {a: True, b: False, c: False}


def test_restore_pending_and_null_remove_the_entries(cache):
    a, b, _ = (i["id"] for i in decisions(cache))
    review.apply(cache, {"action": "restore", "ids": [a, b], "status": "rejected", "settled": True})
    review.apply(cache, {"action": "restore", "ids": [a], "status": "pending", "settled": None})
    r = load_review(cache)
    assert a not in r["status"] and a not in r["settled"]
    assert r["status"][b] == "rejected" and r["settled"][b] is True
    review.apply(cache, {"action": "restore", "ids": [b], "status": "confirmed", "settled": None})
    r = load_review(cache)
    assert r["status"][b] == "confirmed" and b not in r["settled"]
    assert items(cache)[a]["status"] == "pending"


@pytest.mark.parametrize(
    "extra",
    [
        {"status": "done", "settled": None},
        {"status": None, "settled": None},
        {"settled": None},
        {"status": "confirmed", "settled": "yes"},
        {"status": "confirmed", "settled": 1.5},
        {"status": ["pending"], "settled": None},
    ],
)
def test_restore_rejects_bad_values_and_changes_nothing(cache, extra):
    a = decisions(cache)[0]["id"]
    review.apply(cache, {"action": "confirm", "ids": [a]})
    before = load_review(cache)
    with pytest.raises(ValueError):
        review.apply(cache, {"action": "restore", "ids": [a], **extra})
    assert load_review(cache) == before


def test_restore_undoes_a_session_of_choices(cache):
    a, _b, _ = (i["id"] for i in decisions(cache))
    review.apply(cache, {"action": "confirm", "ids": [a]})
    review.apply(cache, {"action": "settled", "ids": [a]})
    review.apply(cache, {"action": "restore", "ids": [a], "status": "pending", "settled": None})
    r = load_review(cache)
    assert a not in r["status"] and a not in r["settled"]


# --- take_back ----------------------------------------------------------------------


def test_take_back_a_merge_removes_exactly_its_ops(cache):
    a, b, c = (i["id"] for i in decisions(cache))
    review.apply(cache, {"action": "merge", "ids": [a, b, c]})
    assert load_review(cache)["ops"] == [["merge", a, b], ["merge", a, c]]
    assert len(items(cache)) == 2
    review.apply(cache, {"action": "take_back", "ops": [["merge", a, b], ["merge", a, c]]})
    assert load_review(cache)["ops"] == []
    assert {a, b, c} <= set(items(cache))


def test_take_back_only_the_last_merge_keeps_earlier_ones(cache):
    a, b, c = (i["id"] for i in decisions(cache))
    review.apply(cache, {"action": "merge", "ids": [a, b]})
    review.apply(cache, {"action": "merge", "ids": [a, c]})
    review.apply(cache, {"action": "take_back", "ops": [["merge", a, c]]})
    assert load_review(cache)["ops"] == [["merge", a, b]]


def test_take_back_a_split(cache):
    merged = next(i for i in decisions(cache) if len(i["mentions"]) > 1)
    members = [merged["mentions"][0]["id"]]
    review.apply(cache, {"action": "split", "id": merged["id"], "members": members})
    assert load_review(cache)["ops"] == [["split", merged["id"], members]]
    review.apply(cache, {"action": "take_back", "ops": [["split", merged["id"], members]]})
    assert load_review(cache)["ops"] == []
    assert len(items(cache)[merged["id"]]["mentions"]) == len(merged["mentions"])


def test_take_back_refuses_when_not_the_last_ops_and_changes_nothing(cache):
    a, b, c = (i["id"] for i in decisions(cache))
    review.apply(cache, {"action": "merge", "ids": [a, b]})
    review.apply(cache, {"action": "merge", "ids": [a, c]})
    before = load_review(cache)
    for ops in (
        [["merge", a, b]],  # not the last op
        [["merge", a, c], ["merge", a, b]],  # wrong order
        [["merge", a, b], ["merge", a, c], ["merge", a, c]],  # longer than what is there
        [["merge", a, "D-nope"]],
        [["split", a, [b]]],
    ):
        with pytest.raises(ValueError):
            review.apply(cache, {"action": "take_back", "ops": ops})
        assert load_review(cache) == before


@pytest.mark.parametrize("ops", [None, [], "merge", {"0": ["merge", "a", "b"]}, 3])
def test_take_back_refuses_empty_or_malformed_ops(cache, ops):
    a, b, _ = (i["id"] for i in decisions(cache))
    review.apply(cache, {"action": "merge", "ids": [a, b]})
    before = load_review(cache)
    action = {"action": "take_back"} if ops is None else {"action": "take_back", "ops": ops}
    with pytest.raises(ValueError):
        review.apply(cache, action)
    assert load_review(cache) == before


def test_take_back_with_no_ops_at_all_refuses(cache):
    with pytest.raises(ValueError):
        review.apply(cache, {"action": "take_back", "ops": [["merge", "a", "b"]]})


# --- the page -----------------------------------------------------------------------


def test_page_is_the_review_view_with_a_token_and_no_report():
    html = review.page("tok-123_abc")
    assert re.search(r'<html[^>]*data-view="review"', html)
    assert '<meta name="sovittu-token" content="tok-123_abc">' in html
    assert "<title>Sovittu · review</title>" in html
    assert '<script type="application/json" id="sovittu-data">null</script>' in html
    csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]*)"', html)[1]
    assert "connect-src 'self'" in csp
    assert "default-src 'none'" in csp and "script-src 'unsafe-inline'" in csp
    assert "img-src data:" in csp and "font-src data:" in csp


def test_page_token_is_not_the_placeholder_of_another_call():
    assert "tok-A" in review.page("tok-A") and "tok-A" not in review.page("tok-B")


@pytest.fixture
def server(cache, tmp_path, monkeypatch):
    servers = []
    real = ThreadingHTTPServer.__init__

    def capture(self, *a, **k):
        real(self, *a, **k)
        servers.append(self)

    monkeypatch.setattr(ThreadingHTTPServer, "__init__", capture)
    monkeypatch.setattr(review.secrets, "token_urlsafe", lambda n: "tok")
    th = threading.Thread(target=review.serve, args=(cache, tmp_path / "out", 0, False), daemon=True)
    th.start()
    deadline = time.time() + 5
    while not servers and time.time() < deadline:
        time.sleep(0.01)
    assert servers
    yield f"http://127.0.0.1:{servers[0].server_address[1]}"
    servers[0].shutdown()


def test_served_page_and_api_carry_the_font_and_image_csp(server):
    req = urllib.request.Request(server + "/?t=tok")
    with urllib.request.urlopen(req) as r:
        csp = r.headers["Content-Security-Policy"]
        body = r.read().decode()
    assert "font-src data:" in csp and "img-src data:" in csp
    assert "connect-src 'self'" in csp and "default-src 'none'" in csp and "frame-ancestors 'none'" in csp
    assert 'data-view="review"' in body and 'content="tok"' in body


def test_served_api_returns_the_new_fields(server):
    req = urllib.request.Request(server + "/api/items", headers={"X-Sovittu-Token": "tok"})
    got = json.loads(urllib.request.urlopen(req).read())["items"]
    assert got and all({"proof", "title", "line", "area", "kind"} <= set(i) for i in got)


def _post(server, path, body):
    req = urllib.request.Request(
        server + path,
        data=json.dumps(body).encode(),
        headers={"X-Sovittu-Token": "tok", "Content-Type": "application/json"},
        method="POST",
    )
    return json.loads(urllib.request.urlopen(req).read())


def test_build_without_browser_opening_opens_nothing(server, monkeypatch):
    opened = []
    monkeypatch.setattr(review.webbrowser, "open_new_tab", lambda url: opened.append(url) or True)
    got = _post(server, "/api/build", {})
    assert got["opened"] is False and got["report"].endswith("index.html")
    assert opened == []


@pytest.fixture
def browsing_server(cache, tmp_path, monkeypatch):
    """A server started with browser opening on; no real browser is started."""
    opened: list[str] = []
    monkeypatch.setattr(review.webbrowser, "open", lambda url: opened.append(url) or True)
    monkeypatch.setattr(review.webbrowser, "open_new_tab", lambda url: opened.append(url) or True)
    servers = []
    real = ThreadingHTTPServer.__init__

    def capture(self, *a, **k):
        real(self, *a, **k)
        servers.append(self)

    monkeypatch.setattr(ThreadingHTTPServer, "__init__", capture)
    monkeypatch.setattr(review.secrets, "token_urlsafe", lambda n: "tok")
    th = threading.Thread(target=review.serve, args=(cache, tmp_path / "out", 0, True), daemon=True)
    th.start()
    deadline = time.time() + 5
    while not servers and time.time() < deadline:
        time.sleep(0.01)
    assert servers
    yield f"http://127.0.0.1:{servers[0].server_address[1]}", opened
    servers[0].shutdown()


def test_build_opens_the_report_in_a_new_tab(browsing_server, tmp_path):
    server, opened = browsing_server
    got = _post(server, "/api/build", {})
    report = tmp_path / "out" / "index.html"
    assert got == {"report": str(report.resolve()), "opened": True}
    assert opened[0].startswith(server) and opened[1:] == [report.resolve().as_uri()]


def test_a_taken_port_moves_to_the_next_free_one():
    with ThreadingHTTPServer(("127.0.0.1", 0), review.BaseHTTPRequestHandler) as taken:
        port = taken.server_address[1]
        httpd = review._bind(review.BaseHTTPRequestHandler, port)
        try:
            assert httpd.server_address[1] != port
            assert port < httpd.server_address[1] <= port + 19
        finally:
            httpd.server_close()


def test_every_port_taken_says_to_pick_one(monkeypatch):
    def busy(self, *a, **k):
        raise OSError(review.errno.EADDRINUSE, "Address already in use")

    monkeypatch.setattr(ThreadingHTTPServer, "__init__", busy)
    with pytest.raises(review.ReviewError, match=r"ports 7337-7356 are all in use .*--port"):
        review._bind(review.BaseHTTPRequestHandler, 7337)


def test_review_command_prints_one_line_when_it_cannot_listen(monkeypatch, capsys):
    from sovittu.cli import main

    def fail(*a, **k):
        raise review.ReviewError(
            "ports 7337-7356 are all in use (is another `sovittu review` running?); pick one with --port"
        )

    monkeypatch.setattr(review, "serve", fail)
    assert main(["review", "--no-open"]) == 2
    err = capsys.readouterr().err
    assert err.strip().splitlines() == [
        "sovittu: ports 7337-7356 are all in use (is another `sovittu review` running?); pick one with --port"
    ]

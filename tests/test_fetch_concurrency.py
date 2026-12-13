"""Channels and teams are read at the same time; a rate limit holds every worker."""

import io
import json
import threading
import time
import urllib.error
from datetime import date

import pytest

from sovittu.fetch import linear as linear_api
from sovittu.fetch import slack as slack_api
from sovittu.fetch.pool import Gate, Stopped, in_order

SLACK_TOKEN = "xoxp-test-token"
LINEAR_KEY = "lin_api_" + "a" * 30


class _Writer:
    path = "x.zip"

    def __init__(self):
        self.written, self.files = [], []

    def messages(self, folder, msgs):
        self.written.append((folder, msgs))

    def file(self, name, data):
        self.files.append((name, data))


class _SlackStub:
    """Lists channels and no users; `_channel` is replaced by the tests."""

    stop = threading.Event()

    def pages(self, method, key, **params):
        if method == "conversations.list":
            return iter([{"id": f"C{i}", "name": n} for i, n in enumerate("abcd")])
        return iter([])

    def call(self, method, **params):
        raise slack_api.SlackError("no")


def _slack(monkeypatch, workers, fake):
    monkeypatch.setattr(slack_api, "CHANNEL_WORKERS", workers)
    monkeypatch.setattr(slack_api, "_channel", fake)
    w, lines = _Writer(), []
    got = slack_api.fetch_into(_SlackStub(), w, ["all"], date(2026, 1, 1), date(2026, 1, 31), lines.append, users=[])
    return got, w, lines


def _slow_first(client, cid, start, end, lookback, images):
    if cid == "C0":
        time.sleep(0.3)  # the first channel finishes last
    return [{"ts": "1767225600.000001", "text": f"from {cid}"}], 0, 1, [], 0


def test_slack_channels_land_in_the_order_asked_whatever_finishes_first(monkeypatch):
    seq, w1, l1 = _slack(monkeypatch, 1, _slow_first)
    par, w2, l2 = _slack(monkeypatch, 4, _slow_first)
    assert w2.written == w1.written and l2 == l1
    assert [f for f, _ in w2.written] == ["a", "b", "c", "d"]
    assert [x.split(":")[0] for x in l2] == ["#a", "#b", "#c", "#d"]  # whole lines, in order
    assert par.result.channels == seq.result.channels and par.result.messages == 4


def test_slack_channels_are_read_at_the_same_time(monkeypatch):
    barrier = threading.Barrier(4, timeout=5)  # passes only if four run together

    def fake(client, cid, *a):
        barrier.wait()
        return [{"ts": "1767225600.000001", "text": cid}], 0, 1, [], 0

    got, _, _ = _slack(monkeypatch, 4, fake)
    assert len(got.result.channels) == 4


def test_slack_channel_that_fails_is_skipped_and_other_errors_stop_the_fetch(monkeypatch):
    def fake(client, cid, *a):
        if cid == "C1":
            raise slack_api.SlackError("not in channel")
        return [{"ts": "1767225600.000001", "text": cid}], 0, 1, [], 0

    got, w, _ = _slack(monkeypatch, 4, fake)
    assert got.result.skipped == {"b": "not in channel"} and [f for f, _ in w.written] == ["a", "c", "d"]

    def boom(client, cid, *a):
        raise RuntimeError("bug")

    stub = _SlackStub()
    stub.stop = threading.Event()
    monkeypatch.setattr(slack_api, "_channel", boom)
    with pytest.raises(RuntimeError):
        slack_api.fetch_into(stub, _Writer(), ["all"], date(2026, 1, 1), date(2026, 1, 31), users=[])
    assert stub.stop.is_set()  # the other channels are told to stop


def test_linear_teams_land_in_the_order_asked_whatever_finishes_first(monkeypatch):
    teams = [{"id": f"t{i}", "key": k, "name": k} for i, k in enumerate(["AAA", "BBB", "CCC"])]

    class Stub:
        def pages(self, *a, **k):
            return iter([])

    def fake_team(client, team, start, end, people):
        if team["key"] == "AAA":
            time.sleep(0.3)
        people.person({"id": f"u-{team['key']}", "name": team["key"]})  # registered in completion order
        return [{"ts": "1767225600.000001", "text": team["key"]}], {
            "issues": 1,
            "comments": 0,
            "completed": 0,
            "canceled": 0,
        }

    def run(workers):
        monkeypatch.setattr(linear_api, "TEAM_WORKERS", workers)
        monkeypatch.setattr(linear_api, "_team", fake_team)
        monkeypatch.setattr(linear_api, "_projects", lambda *a: ([], {"projects": 0, "completed": 0}, False))
        w, lines = _Writer(), []
        res = linear_api.fetch_into(
            Stub(), w, ["all"], date(2026, 1, 1), date(2026, 1, 31), lines.append, slack_users=[], teams=teams
        )
        return res, w.written, lines

    r1, w1, l1 = run(1)
    r3, w3, l3 = run(3)
    assert w3 == w1 and l3 == l1 and r3.teams == ["AAA", "BBB", "CCC"]
    assert [u["id"] for u in r3.users] == [u["id"] for u in r1.users]  # people in a fixed order too


def test_in_order_stops_starting_items_when_closed():
    started = []

    def fn(x):
        started.append(x)
        time.sleep(0.05)
        return x

    it = in_order(fn, list(range(50)), 2)
    assert next(it) == (0, 0)
    it.close()
    time.sleep(0.3)
    assert len(started) < 10


def test_gate_holds_other_workers_while_one_waits():
    release, entered, slept = threading.Event(), threading.Event(), []

    def sleep(secs):
        slept.append(secs)
        entered.set()
        release.wait(5)

    gate = Gate(sleep)
    a = threading.Thread(target=gate.pause, args=(30,))
    a.start()
    assert entered.wait(5)
    entered.clear()
    b = threading.Thread(target=gate.wait)
    b.start()
    assert entered.wait(5)  # B waits too, for what is left of A's 30 s
    assert slept[0] == 30 and 0 < slept[1] <= 30
    release.set()
    a.join(5)
    b.join(5)
    gate.wait()  # the pause is over: no more sleeping
    assert len(slept) == 2


class _Resp:
    def __init__(self, body):
        self.body = body
        self.headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n=-1):
        return json.dumps(self.body).encode()


class _Opener:
    """The first request is refused with 429; the rest are answered."""

    def __init__(self):
        self.opened, self.lock = 0, threading.Lock()

    def open(self, req, timeout=None):
        with self.lock:
            self.opened += 1
            first = self.opened == 1
        if first:
            raise urllib.error.HTTPError(req.full_url, 429, "slow down", {"Retry-After": "7"}, io.BytesIO(b""))
        return _Resp({"ok": True, "n": self.opened})


def test_a_429_on_one_worker_holds_the_others_and_every_call_then_succeeds():
    release, in_sleep, slept = threading.Event(), threading.Event(), []

    def sleep(secs):
        slept.append(secs)
        in_sleep.set()
        release.wait(5)

    client = slack_api.Client(SLACK_TOKEN, sleep=sleep)
    client._opener = opener = _Opener()
    results = []

    def call():
        results.append(client.call("auth.test"))

    first = threading.Thread(target=call)
    first.start()
    assert in_sleep.wait(5) and opener.opened == 1 and slept == [7.0]
    others = [threading.Thread(target=call) for _ in range(3)]
    for t in others:
        t.start()
    deadline = time.monotonic() + 5
    while len(slept) < 4 and time.monotonic() < deadline:
        time.sleep(0.01)
    assert len(slept) == 4 and opener.opened == 1  # three more workers are waiting, none sent a request
    release.set()
    for t in [first, *others]:
        t.join(5)
    assert len(results) == 4 and all(r["ok"] for r in results)
    assert opener.opened == 5  # the refused try and four answered ones


def test_a_stopped_slack_client_sends_nothing():
    client = slack_api.Client(SLACK_TOKEN)
    client.stop.set()
    client._opener = opener = _Opener()
    with pytest.raises(Stopped):
        client.call("auth.test")
    assert opener.opened == 0
    assert not issubclass(Stopped, Exception)


def test_in_order_bounds_run_ahead_while_the_first_item_is_slow():
    alive, peak, lock = set(), [0], threading.Lock()
    gate = threading.Event()

    def fn(x):
        if x == 0:
            gate.wait(5)
        with lock:
            alive.add(x)
            peak[0] = max(peak[0], len(alive))
        return x

    it = in_order(fn, list(range(100)), 3)
    threading.Timer(0.3, gate.set).start()
    for k, got in it:
        assert got == k
        with lock:
            alive.discard(k)
    assert peak[0] <= 2 * 3 + 1


def test_in_order_close_with_workers_waiting_for_permits_leaves_no_threads():
    release = threading.Event()

    def fn(x):
        if x == 0:
            release.wait(5)
        return x

    it = in_order(fn, list(range(50)), 2, "bounded-test")
    threading.Timer(0.2, release.set).start()
    assert next(it) == (0, 0)
    it.close()
    time.sleep(0.3)
    assert not [t for t in threading.enumerate() if t.name == "bounded-test"]


def test_gate_wait_covers_a_pause_extended_while_waiting():
    now = [0.0]
    gate = Gate(lambda secs: None, clock=lambda: now[0])
    gate._until = 10.0
    slept = []

    def sleep(secs):
        slept.append(secs)
        if len(slept) == 1:
            now[0] = 10.0
            gate._until = 25.0  # another worker was told to wait longer meanwhile
        else:
            now[0] = 25.0

    gate._sleep = sleep
    gate.wait()
    assert slept == [10.0, 15.0]


def test_gate_wait_returns_when_its_sleep_ends_early():
    # A stop-aware sleep returns at once once the fetch stops: wait must not spin.
    gate = Gate(lambda secs: None, clock=lambda: 0.0)
    gate._until = 60.0
    gate.wait()


def test_gate_pause_sleeps_exactly_what_it_was_told():
    # (now + secs) - now isn't always secs in floating point.
    slept = []
    Gate(slept.append, clock=lambda: 1013.7920836604272).pause(30)
    assert slept == [30]

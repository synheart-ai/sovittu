"""Topics, clashes, open questions, decision of the year, style and three calls."""

import json
import re

from conftest import make_export, page_data, ts

from sovittu import review
from sovittu.cli import main
from sovittu.outputs import share as story
from sovittu.pipeline import model as model_mod

D = {"type": "decision", "scope": "whole company", "systems": [], "stance": "new"}
SCRIPT = {
    "annual plans only": dict(D, subject="billing period", statement="Annual-only plans from April", topic="pricing"),
    "should we keep monthly": dict(
        D, subject="billing period", statement="Reconsider annual-only", topic="price", stance="questions"
    ),
    "startups keep monthly": dict(
        D, subject="startup billing period discount", statement="Keep monthly for startups", topic="pricing"
    ),
    "hire two SREs": dict(D, subject="sre hiring", statement="Hire two SREs in Q2", topic="hiring"),
    "do we support on-prem": {
        "type": "question",
        "subject": "on-prem support",
        "statement": "Do we support on-prem?",
        "topic": "customers",
        "scope": "",
        "systems": [],
        "stance": "new",
    },
    "on-prem again": {
        "type": "question",
        "subject": "on-prem support",
        "statement": "On-prem, yes or no?",
        "topic": "customers",
        "scope": "",
        "systems": [],
        "stance": "new",
    },
    "who owns partnerships": {
        "type": "question",
        "subject": "partnership ownership",
        "statement": "Who owns partnerships?",
        "topic": "partners",
        "scope": "",
        "systems": [],
        "stance": "new",
    },
    "partnerships go to": dict(
        D, subject="partnership ownership", statement="One owner for partnerships", topic="partners"
    ),
}


class StoryModel:
    name = "fake:story"

    def __init__(self):
        self.usage = model_mod.Usage()
        self.topic_calls = 0

    def complete_json(self, system, user, schema, max_tokens=8000):
        self.usage.calls += 1
        props = schema["properties"]
        if "relation" in props:
            return {"relation": "conflict" if "startup" in user and "Annual" in user else "different"}
        if "themes" in props:
            self.topic_calls += 1
            return {
                "themes": [
                    {"name": "pricing", "labels": ["pricing", "price"]},
                    {"name": "hiring", "labels": ["hiring"]},
                    {"name": "customers", "labels": ["customers", "partners"]},
                ]
            }
        if "verdicts" in props:
            return {
                "verdicts": [
                    {"item": m[1], "verdict": "done" if "done, both signed" in m[2] else "unrelated", "why": ""}
                    for m in re.finditer(r"^\[(D\d+\.\d+)\] (.*)$", user, re.M)
                ]
            }
        if "items" in props or "groups" in props:
            return {"items": [], "groups": []}
        out, conv = [], 1
        for line in user.splitlines():
            h = re.match(r"### Conversation (\d+)", line)
            if h:
                conv = int(h[1])
                continue
            m = re.match(r"\[ts ([\d.]+)\] (P-[0-9a-f?]+)[^:]*: (.*)", line)
            if not m:
                continue
            for cue, c in SCRIPT.items():
                if cue in m[3]:
                    out.append(
                        {
                            "conversation": conv,
                            "confidence": "high",
                            "made_by": m[2],
                            "debtor": "",
                            "creditor": "",
                            "owed": "",
                            "due": "",
                            "sources": [m[1]],
                            **c,
                        }
                    )
        return {"candidates": out}


def msg(user, iso, text, **kw):
    return {"type": "message", "user": user, "ts": ts(iso), "text": text, **kw}


def test_story(tmp_path, monkeypatch, capsys):
    hire = ts("2026-03-10T10:00")
    z = make_export(
        tmp_path / "e.zip",
        {
            "eng/2026-01-10.json": [msg("U1", "2026-01-10T10:00", "annual plans only from April")],
            "eng/2026-02-20.json": [msg("U2", "2026-02-20T10:00", "should we keep monthly after all?")],
            "eng/2026-03-05.json": [msg("U3", "2026-03-05T10:00", "startups keep monthly, with a discount")],
            "eng/2026-03-10.json": [
                msg("U1", "2026-03-10T10:00", "hire two SREs this quarter", thread_ts=hire),
                msg("U2", "2026-03-24T10:00", "done, both signed", thread_ts=hire),
            ],
            "eng/2026-04-01.json": [msg("U2", "2026-04-01T10:00", "do we support on-prem?")],
            "eng/2026-05-01.json": [msg("U3", "2026-05-01T10:00", "on-prem again: anyone?")],
            "eng/2026-06-01.json": [msg("U1", "2026-06-01T10:00", "who owns partnerships?")],
            "eng/2026-06-20.json": [msg("U2", "2026-06-20T10:00", "partnerships go to Will from now on")],
        },
    )
    monkeypatch.chdir(tmp_path)
    fake = StoryModel()
    monkeypatch.setattr(model_mod, "load", lambda spec: fake)
    assert main(["audit", str(z), "--channels", "eng", "--since", "2026-01-01", "--until", "2026-12-31"]) == 0
    out = capsys.readouterr().out
    assert "2 open questions, in 3 topics" in out and fake.topic_calls == 1

    cache = tmp_path / ".sovittu" / "cache"
    from sovittu.analysis import results

    items = results.resolve(cache)[1]
    review.apply(cache, {"action": "confirm", "ids": [i.id for i in items]})

    from sovittu.analysis import insights
    from sovittu.pipeline import topics as topics_mod

    def ins():
        settings, items = results.resolve(cache)
        return insights.build(items, topics_mod.load(cache), settings), {i.id: i for i in items}

    data, by_id = ins()
    assert [(t, len(ids)) for t, ids in data.topics] == [("pricing", 2), ("customers", 1), ("hiring", 1)]
    assert data.top_topic_by_quarter == {"2026-Q1": "pricing", "2026-Q2": "customers"}
    assert data.on_repeat["topic"] == "pricing" and data.on_repeat["plays"] == 1
    assert [t["kind"] for t in data.on_repeat["tracks"]] == ["decided", "reopened", "decided"]

    assert len(data.clashes) == 1
    clash = data.clashes[0]
    assert clash.topic == "pricing" and clash.open and not clash.three_way
    assert {by_id[x].cluster.first["statement"] for x in clash.ids} == {
        "Annual-only plans from April",
        "Keep monthly for startups",
    }

    def question(q) -> str:
        return by_id[q.id].cluster.candidates[-1]["statement"]

    assert [(question(q), q.raised) for q in data.open_questions] == [("On-prem, yes or no?", 2)]
    assert len(set(data.open_questions[0].askers)) == 2
    assert data.answered_questions == 1  # partnerships: decided later

    doy = by_id[data.decision_of_the_year]
    assert doy.cluster.first["statement"] == "Hire two SREs in Q2"
    assert doy.evidence.items[0]["kind"] == "confirmed" and round(doy.evidence.days_to_evidence) == 14
    assert next(t for t, ids in data.topics if doy.id in ids) == "hiring"

    assert data.style["line"] and set(data.style["scores"]) == {
        "pace",
        "follow_through",
        "revisits",
        "breadth",
        "open_questions",
    }
    kinds = [c["kind"] for c in data.three_calls]
    assert kinds[0] == "clash" and "question" in kinds
    assert any(
        c["kind"] == "question" and question(by_id[c["ids"][0]]) == "On-prem, yes or no?" for c in data.three_calls
    )

    # share: numbers, and only the topic name you approved
    assert main(["share", "--features", "topic:pricing"]) == 0
    share = json.loads((tmp_path / "sovittu-share" / "share.json").read_text())
    d = share["decisions"]
    assert d["topics"] == [{"name": "pricing", "count": 2}, {"name": None, "count": 1}, {"name": None, "count": 1}]
    assert d["top_topic_by_quarter"] == {"2026-Q1": "pricing", "2026-Q2": None}
    assert d["on_repeat"] == {"topic": "pricing", "plays": 1, "tracks": 3}
    assert d["by_source"] == {"slack": d["total"], "github": 0, "linear": 0, "notion": 0}
    assert d["clashes"] == {"total": 1, "topics": 1, "three_way": 0, "open": 1, "settled": 0}
    assert share["questions"] == {"open": 1, "raised": 2, "answered": 1}
    assert d["style"]["line"]
    text = json.dumps(share)
    for bad in ("on-prem", "On-prem", "SRE", "Annual", "partnership", "Sarah", "Will", "customers", "hiring"):
        assert bad not in text

    # marking the question answered in review closes it; settling both sides settles the clash
    q = next(i for i in items if i.cluster.type == "question" and "on-prem" in i.cluster.first["subject"])
    review.apply(cache, {"action": "settled", "ids": [q.id]})
    review.apply(cache, {"action": "settled", "ids": clash.ids})
    data, _ = ins()
    assert data.open_questions == [] and data.answered_questions == 2
    # "Still open" wins over a matching decision
    p = next(i for i in items if i.cluster.type == "question" and "partnership" in i.cluster.first["subject"])
    review.apply(cache, {"action": "unsettled", "ids": [p.id]})
    assert [question(q) for q in ins()[0].open_questions] == ["Who owns partnerships?"]
    review.apply(cache, {"action": "unmark", "ids": [p.id]})
    # an unconfirmed decision answers nothing
    d = next(i for i in items if i.cluster.type == "decision" and "partnership" in i.cluster.first["subject"])
    review.apply(cache, {"action": "reject", "ids": [d.id]})
    assert "Who owns partnerships?" in [question(q) for q in ins()[0].open_questions]
    review.apply(cache, {"action": "confirm", "ids": [d.id]})
    assert not data.clashes[0].open
    from sovittu.outputs import report

    explorer, view = page_data(report.build(cache, tmp_path / "sovittu-report"))
    assert view == "explorer" and any("Hire two SREs" in d["statement"] for d in explorer["decisions"])
    data, _ = ins()
    open_now = len(data.open_questions)
    assert (
        explorer["questions"] and sum(q["open"] for q in explorer["questions"]) == open_now
    )  # answered ones listed too
    assert data.answered_questions == 2

    # the web story gets the same numbers, inside the page
    page = (tmp_path / "sovittu-report" / "story.html").read_text()
    raw = re.search(r'<script type="application/json" id="sovittu-data">(.*?)</script>', page, re.S)[1]
    assert "<" not in raw
    web = json.loads(raw)
    wm = web["metrics"]
    m = results.metrics(results.resolve(cache)[1])
    assert web["schemaVersion"] == 1 and web["workspace"] == {"name": "Your team", "sample": False}
    assert wm["decisionsMade"] == len(web["decisions"]) == len(m.decisions)
    assert sum(wm["decisionsByMonth"]) == wm["decisionsMade"] == sum(wm["decisionsByDay"].values())
    assert wm["threeToSettle"] == m.to_settle
    assert wm["reopened"]["reopenings"] == m.reopenings
    assert wm["commitments"]["made"] == len(m.commitments) == len(web["commitments"])
    assert wm["potentialConflicts"]["flagged"] == len(web["conflicts"])
    for d in web["decisions"]:
        assert {
            "id",
            "subject",
            "statement",
            "scope",
            "firstDate",
            "channels",
            "state",
            "reopenings",
            "evidence",
            "sources",
        } <= d.keys()
        assert (d["state"] == "open") == ("openReason" in d)
    assert "Hire two SREs" in raw
    assert not any(k in raw for k in ("made_by", "asked_by"))


def test_answers_and_themes(tmp_path):
    from sovittu.analysis import insights
    from sovittu.pipeline import topics

    def c(subject, systems=()):
        return {"subject": subject, "systems": list(systems), "scope": ""}

    assert insights.answers_question(c("on-prem deployment"), c("on-prem deployment plan", ["Kubernetes"]))
    assert insights.answers_question(c("partnership ownership"), c("ownership of partnerships"))
    assert not insights.answers_question(c("pricing"), c("pricing page design"))
    assert not insights.answers_question(c("on-prem support"), c("hiring plan"))

    class Few:
        name = "fake:themes"

        def complete_json(self, system, user, schema, max_tokens=8000):
            return {"themes": [{"name": f"t{k}, x", "labels": [f"l{k}"]} for k in range(10)]}

    cands = [{"topic": f"l{k}"} for k in range(12)]
    m = topics.themes(cands, Few(), tmp_path)
    assert len(set(m.values())) == 9 and m["l11"] == "other" and m["l9"] == "other"  # 8 themes and other
    assert m["l0"] == "t0 x"  # no commas: names can be passed to --features


def test_by_source_counts_every_connector(monkeypatch):
    from types import SimpleNamespace as N

    chans = ["eng", "gh.org.api", "linear.ENG", "linear.projects", "notion.pages"]
    items = [N(id=str(n), cluster=N(first={"channel": c, "ts": "1767225600"})) for n, c in enumerate(chans)]
    from sovittu.pipeline.classify import STATUS

    m = N(
        decisions=[i.id for i in items],
        evidence={"decision": {s: [] for s in STATUS}},
        median_days={"decision": None},
        reopened=[],
        reopenings=0,
        open_decisions=[],
        commitments=[],
        commitments_with_evidence=[],
        commitments_checkable=[],
    )
    monkeypatch.setattr(story, "metrics", lambda _: m)
    block = story.decisions_block({"since": "2026-01-01", "until": "2026-12-31"}, items)
    assert block["by_source"] == {"slack": 1, "github": 1, "linear": 2, "notion": 1}

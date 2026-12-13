"""What shipped, in the private explorer and share.json, with a scripted model."""

import json
import re
import zipfile
from datetime import date
from typing import ClassVar

from conftest import CHANNELS, USERS, page_data, ts
from test_pipeline import FakeModel

from sovittu.cli import main
from sovittu.outputs import share as story
from sovittu.pipeline import model as model_mod
from sovittu.pipeline import shipped

REPO = {"id": "C9", "name": "gh.acme.api"}


def pr(n, opened, merged, title, body, user="U1"):
    t = ts(opened)
    out = [{"type": "message", "user": user, "ts": t, "thread_ts": t, "text": f"Pull request #{n}: {title}\n{body}"}]
    if merged:
        out.append(
            {
                "type": "message",
                "subtype": "bot_message",
                "bot_id": "BGITHUB",
                "username": "GitHub",
                "ts": ts(merged),
                "thread_ts": t,
                "text": f"Merged pull request #{n}: {title} https://github.com/acme/api/pull/{n}",
            }
        )
    return out


def export(path):
    files = {
        "gh.acme.api/2026-03-02.json": pr(
            1,
            "2026-03-02T10:00",
            "2026-03-03T10:00",
            "Add dark mode toggle",
            "Lets each project choose where its data lives.",
        ),
        "gh.acme.api/2026-03-04.json": pr(2, "2026-03-04T10:00", "2026-03-04T12:00", "Bump deps", ""),
        "gh.acme.api/2026-03-09.json": pr(
            3, "2026-03-09T10:00", "2026-03-10T10:00", "Fix login for Kim", "Kim couldn't sign in with SSO."
        ),
        "gh.acme.api/2026-04-20.json": pr(
            4, "2026-04-20T10:00", "2026-04-21T10:00", "Dark mode toggle in the app", "The app side of dark mode."
        ),
        "gh.acme.api/2026-05-01.json": pr(5, "2026-05-01T10:00", None, "Never merged", "Still open."),
        "eng/2026-03-05.json": [
            {"type": "message", "user": "U2", "ts": ts("2026-03-05T10:00"), "text": "weekly releases from now on"}
        ],
    }
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("channels.json", json.dumps([*CHANNELS, REPO]))
        z.writestr("users.json", json.dumps(USERS))
        for name, msgs in files.items():
            z.writestr(name, json.dumps(msgs))
    return path


class ShipModel(FakeModel):
    def __init__(self):
        super().__init__()
        self.shipped_calls = []

    def complete_json(self, system, user, schema, max_tokens=8000):
        props = schema["properties"]
        if "items" in props:
            self.usage.calls += 1
            self.shipped_calls.append(user)
            nums = {int(n) for n in re.findall(r"^#(\d+) ", user, re.MULTILINE)}
            who = re.search(r"Fix login for (\S+)", user)
            items = [
                {
                    "title": "Dark mode per workspace",
                    "summary": "Projects choose where their data lives.",
                    "kind": "feature",
                    "prs": [1, 99],
                    "public": True,
                },  # 99 isn't in the batch
                {
                    "title": "Dark mode in the app",
                    "summary": "The app lets you switch to dark mode.",
                    "kind": "feature",
                    "prs": [4, 1],
                    "public": True,
                },  # 1 is taken: only 4 stays
                {
                    "title": f"Login fix for {who[1] if who else 'x'}",
                    "summary": "SSO sign-in works again for Kim.",
                    "kind": "fix",
                    "prs": [3],
                    "public": False,
                },
                {"title": "", "summary": "no title", "kind": "fix", "prs": [2], "public": True},
            ]
            return {"items": [i for i in items if set(i["prs"]) & nums]}
        if "groups" in props:
            self.usage.calls += 1
            ids = re.findall(r"^(F-[0-9a-f]+) \| .*Dark mode", user, re.MULTILINE)
            return {
                "groups": [{"ids": ids, "title": "Dark mode", "summary": "Dark colours in the API docs and the app."}]
                if len(ids) == 2
                else []
            }
        return super().complete_json(system, user, schema, max_tokens)


def run(tmp_path, monkeypatch, fake):
    z = export(tmp_path / "e.zip")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(model_mod, "load", lambda spec: fake)
    return main(["audit", str(z), "--channels", "eng,gh.acme.api", "--since", "2026-01-01", "--until", "2026-12-31"])


def test_shipped_features_explorer_and_share(tmp_path, monkeypatch, capsys):
    fake = ShipModel()
    assert run(tmp_path, monkeypatch, fake) == 0
    out = capsys.readouterr().out
    assert "What shipped: 4 merged pull requests grouped into 2 features" in out
    # the model saw pseudonyms, never the name
    assert fake.shipped_calls and not any("Kim" in c for c in fake.shipped_calls)
    assert "#5 " not in fake.shipped_calls[0]  # never merged

    cache = tmp_path / ".sovittu" / "cache"
    s = shipped.load(cache)
    titles = {f.title: f for f in s.features}
    assert set(titles) == {"Dark mode", next(t for t in titles if t.startswith("Login fix"))}
    dark = titles["Dark mode"]
    assert [k.rsplit("#", 1)[1] for k in dark.prs] == ["1", "4"] and dark.kind == "feature" and dark.public

    got = page_data(tmp_path / "sovittu-report" / "index.html")[0]["shipped"]
    fix = next(f for f in got["features"] if f["kind"] == "fix")
    assert "Will Kim" in fix["title"]  # the private explorer: real names
    assert got["repositories"] == 1 and fix["prs"] == 1
    assert got["prsMerged"] == 4 and len(got["features"]) == 2

    # without a terminal: listed as they would be shared, nothing written
    assert main(["share"]) == 0
    listing = capsys.readouterr().out
    assert "Dark mode — Dark colours in the API docs" in listing and "[not asked]" in listing
    assert not (tmp_path / "sovittu-share").exists()

    # share: only what was named, no people, no repository
    assert main(["share", "--features", dark.id]) == 0
    data = json.loads((tmp_path / "sovittu-share" / "share.json").read_text())
    text = json.dumps(data)
    assert data["schema"] == "sovittu.share/2"
    assert data["shipped"]["highlights"] == [
        {
            "title": "Dark mode",
            "summary": "Dark colours in the API docs and the app.",
            "kind": "feature",
            "month": "2026-04",
            "prs": 2,
        }
    ]
    assert data["shipped"]["prs_merged"] == 4 and data["shipped"]["features"] == 2
    assert data["shipped"]["by_day"] is None and data["shipped"]["busiest_week"] is None  # one author: no daily log
    assert data["shipped"]["by_month"] == {"2026-03": 3, "2026-04": 1}
    assert data["decisions"] is None and data["not_reviewed"] >= 1  # nothing confirmed yet
    for bad in ("Kim", "Will", "acme", "P-", "github.com", "gh."):
        assert bad not in text

    # the fix, chosen by hand: its name is taken out of title and summary
    fid = fix["id"]
    assert main(["share", "--features", f"approved,{fid}"]) == 0
    data = json.loads((tmp_path / "sovittu-share" / "share.json").read_text())
    h = data["shipped"]["highlights"]
    assert [x["kind"] for x in h] == ["feature", "fix"]
    assert "Kim" not in json.dumps(h) and "P-" not in json.dumps(h)

    # an approval is for the wording seen: reworded, it needs asking again
    raw = json.loads((cache / "shipped.json").read_text())
    for f in raw["features"]:
        if f["id"] == dark.id:
            f["summary"] = "Dark colours in the API docs, now with a new name."
    (cache / "shipped.json").write_text(json.dumps(raw))
    assert main(["share", "--features", "approved"]) == 0
    data = json.loads((tmp_path / "sovittu-share" / "share.json").read_text())
    assert [x["kind"] for x in data["shipped"]["highlights"]] == ["fix"]
    assert main(["share", "--features", "none,approved"]) == 2

    # a second audit sends nothing again
    fake2 = ShipModel()
    assert run(tmp_path, monkeypatch, fake2) == 0
    assert fake2.shipped_calls == []
    assert "0 calls, 1 from cache" in capsys.readouterr().out


def test_merged_prs_are_not_decisions_in_the_prompt():
    from sovittu.pipeline.extract import SYSTEM

    assert "merging a pull request" in SYSTEM and "is work being done, not a decision" in SYSTEM


def test_stats_weeks_and_months():
    def p(n, iso):
        return shipped.PullRequest("gh.a.b", n, "t", ts(iso))

    s = shipped.Shipped(
        prs=[
            p(1, "2026-03-02T10:00"),
            p(2, "2026-03-03T10:00"),
            p(3, "2026-03-11T10:00"),
            p(4, "2026-03-18T10:00"),
            p(5, "2026-04-15T10:00"),
            p(6, "2025-12-30T10:00"),
        ]
    )
    st = shipped.stats(s, date(2026, 1, 1), date(2026, 12, 31))
    assert st.prs_merged == 5 and st.by_month == {"2026-03": 4, "2026-04": 1}
    assert st.busiest_week == {"start": "2026-03-02", "prs": 2}
    assert st.longest_streak_weeks == 3


def test_full_months_and_rhythm():
    assert story._full_months(date(2026, 1, 15), date(2026, 4, 30)) == ["2026-02", "2026-03", "2026-04"]
    assert story._full_months(date(2026, 1, 1), date(2026, 12, 8))[-1] == "2026-11"
    r = story._rhythm([date(2026, 3, 10), date(2026, 3, 10), date(2026, 5, 5)], date(2026, 1, 1), date(2026, 6, 30))
    assert r["busiest_day"] == {"date": "2026-03-10", "count": 2}
    assert r["most_active_weekday"] == "Tuesday" and r["busiest_month"] == "2026-03"
    assert r["quietest_full_month"] == "2026-01"


def test_public_text_redaction():
    r = story.Redactor(
        names={"sarah", "lee", "will", "kim", "li", "josé"},
        phrases=["globex corp"],
        orgs={"acme-inc", "acme", "acme-payments"},
    )
    c = r.clean
    assert c("Acme-payments rate limits for Globex Corp (ENG-123, #42)") == "rate limits for"
    assert (
        c("SSO for Sarah's team, see https://github.com/x/y/pull/1 or mail bob@globex.com")
        == "SSO for team, see or mail"
    )
    assert c("Users will pick rate limits in gh.acme-inc.payments-api") == "Users will pick rate limits in"
    assert c("Limits (ENG-1), fast") == "Limits, fast"
    assert c("Will Kim and Li shipped it") == "and shipped it"  # capitalized: a name
    assert c("Jose\u0301 fixed P-3fa1's bug") == "fixed bug"  # decomposed accents, pseudonyms
    assert c("Acme\u2019s tenant dashboards") == "tenant dashboards"
    assert not r.found("rate limits for") and r.found("ask Sarah")
    assert c("Faster sync") == "Faster sync"


def test_a_bad_answer_never_stops_the_audit(tmp_path, monkeypatch, capsys):
    class Odd(ShipModel):
        def complete_json(self, system, user, schema, max_tokens=8000):
            if "items" in schema["properties"]:
                self.shipped_calls.append(user)
                return {"items": [{"title": "x", "summary": "", "kind": "fix", "prs": 1, "public": True}]}
            if "groups" in schema["properties"]:
                return {"groups": [{"ids": {"a": 1}, "title": "t", "summary": "s"}]}
            return super().complete_json(system, user, schema, max_tokens)

    assert run(tmp_path, monkeypatch, Odd()) == 0
    assert "grouped into 0 features" in capsys.readouterr().out

    class Broke(ShipModel):
        name = "fake:broke"

        def complete_json(self, system, user, schema, max_tokens=8000):
            if "items" in schema["properties"]:
                raise model_mod.ModelError("out of credit", fatal=True)
            return super().complete_json(system, user, schema, max_tokens)

    assert run(tmp_path, monkeypatch, Broke()) == 0
    err = capsys.readouterr().err
    assert "What shipped: skipped (out of credit)" in err
    assert (tmp_path / "sovittu-report" / "index.html").exists()
    assert not (tmp_path / ".sovittu" / "cache" / "shipped.json").exists()

    class Shapeless(ShipModel):
        name = "fake:shapeless"

        def complete_json(self, system, user, schema, max_tokens=8000):
            if "items" in schema["properties"]:
                self.shipped_calls.append(user)
                return {"items": "nope"}
            return super().complete_json(system, user, schema, max_tokens)

    assert run(tmp_path, monkeypatch, Shapeless()) == 0
    assert "1 failed: run audit again" in capsys.readouterr().out
    again = Shapeless()
    assert run(tmp_path, monkeypatch, again) == 0
    assert again.shipped_calls  # the bad answer wasn't cached


def test_linear_projects_and_issues_count_as_shipped(tmp_path, monkeypatch, capsys):
    t = ts("2026-02-01T10:00")
    i = ts("2026-02-03T10:00")
    files = {
        "linear.projects/2026-02-01.json": [
            {
                "type": "message",
                "user": "U1",
                "ts": t,
                "thread_ts": t,
                "text": "Project: Status page\nA public page showing uptime. Later: incidents.",
            },
            {
                "type": "message",
                "subtype": "bot_message",
                "bot_id": "BLINEAR",
                "username": "Linear",
                "ts": ts("2026-05-02T10:00"),
                "thread_ts": t,
                "text": "Completed project: Status page https://linear.app/acme/project/status-page-1",
            },
        ],
        "linear.eng/2026-02-03.json": [
            {
                "type": "message",
                "user": "U2",
                "ts": i,
                "thread_ts": i,
                "text": "Issue ENG-7: Fix the export\nIt breaks.",
            },
            {
                "type": "message",
                "subtype": "bot_message",
                "bot_id": "BLINEAR",
                "username": "Linear",
                "ts": ts("2026-02-04T10:00"),
                "thread_ts": i,
                "text": "Completed issue ENG-7: Fix the export https://linear.app/acme/issue/ENG-7",
            },
        ],
    }
    with zipfile.ZipFile(tmp_path / "l.zip", "w") as z:
        z.writestr(
            "channels.json",
            json.dumps([*CHANNELS, {"id": "C7", "name": "linear.projects"}, {"id": "C8", "name": "linear.eng"}]),
        )
        z.writestr("users.json", json.dumps(USERS))
        for name, msgs in files.items():
            z.writestr(name, json.dumps(msgs))
    monkeypatch.chdir(tmp_path)
    fake = ShipModel()
    monkeypatch.setattr(model_mod, "load", lambda spec: fake)
    assert (
        main(
            [
                "audit",
                str(tmp_path / "l.zip"),
                "--channels",
                "linear.projects,linear.eng",
                "--since",
                "2026-01-01",
                "--until",
                "2026-12-31",
            ]
        )
        == 0
    )
    assert "0 merged pull requests and 1 completed Linear project grouped into 1 feature" in capsys.readouterr().out
    assert fake.shipped_calls == []  # a completed project needs no model
    got = page_data(tmp_path / "sovittu-report" / "index.html")[0]["shipped"]
    (f,) = got["features"]
    assert f["title"] == "Status page" and f["summary"] == "A public page showing uptime."
    st = shipped.stats(shipped.load(tmp_path / ".sovittu" / "cache"))
    assert st.projects_completed == 1 and st.issues_completed == 1
    assert got["prsMerged"] == st.prs_merged == 0
    assert main(["share", "--features", f["id"]]) == 0
    share = json.loads((tmp_path / "sovittu-share" / "share.json").read_text())
    assert share["shipped"]["highlights"][0]["title"] == "Status page"
    assert "linear.app" not in json.dumps(share)


def test_join_runs_in_chunks_within_repositories_then_across_by_month(monkeypatch):
    def P(repo, n, day):
        return shipped.PullRequest(
            repo=repo,
            number=n,
            title=f"t{n}",
            merged_ts=f"{1767225600 + day * 86400}.0",
            body="",
            url="",
            unit="u",
            author="",
        )

    prs = [P("o/api", n, n) for n in range(1, 8)] + [P("o/app", 100, 3)]
    feats = [shipped._feature(f"api {p.number}", "s", "feature", True, [p]) for p in prs[:7]]
    feats.append(shipped._feature("app side", "s", "feature", True, [prs[7]]))
    result = shipped.Shipped(prs=prs)

    class Joiner:
        name = "fake:joiner"
        calls: ClassVar[list] = []

        def complete_json(self, system, user, schema, max_tokens=8000):
            lines = [line.split(" | ") for line in user.splitlines()]
            self.calls.append([(x[1], x[3].split(" — ")[0]) for x in lines])
            # joins features 1 and 2 of the API (one feature across batches), and the
            # API's feature 3 with the app side shipped the same month
            want = [{"api 1", "api 2"}, {"api 3", "app side"}]
            groups = []
            for w in want:
                ids = [x[0] for x in lines if x[3].split(" — ")[0] in w]
                if len(ids) == 2:
                    groups.append({"ids": ids, "title": " + ".join(sorted(w)), "summary": "joined"})
            return {"groups": groups}

    monkeypatch.setattr(shipped, "JOIN_CHUNK", 4)
    m = Joiner()
    out = shipped._join_all(feats, result, m, {})
    titles = sorted(f.title for f in out)
    assert "api 1 + api 2" in titles and "api 3 + app side" in titles and len(out) == 6
    assert all(len(c) <= 4 for c in m.calls)
    assert {repo for c in m.calls[:2] for repo, _ in c} == {"o/api"}  # first pass: one repository at a time
    joined = next(f for f in out if f.title == "api 3 + app side")
    assert joined.repos == ["o/api", "o/app"] and len(joined.prs) == 2
    # every call is cached: a second run asks nothing
    store: dict = {}
    shipped._join_all(feats, result, Joiner(), store)
    m2 = Joiner()
    m2.calls = []
    assert len(shipped._join_all(feats, result, m2, store)) == 6 and m2.calls == []

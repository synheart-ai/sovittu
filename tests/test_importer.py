import json
import os
import stat
from datetime import date

import pytest
from conftest import make_export, ts

from sovittu.cli import main
from sovittu.inputs.export import ExportError, SlackExport
from sovittu.inputs.units import group
from sovittu.pipeline.prepare import prepare, select_channels
from sovittu.privacy.pseudonyms import AMBIGUOUS, Pseudonymizer, load_key

YEAR = (date(2026, 1, 1), date(2026, 12, 31))


def read_units(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


# --- reading the export -------------------------------------------------------


def test_reads_channels_users_and_private_groups(export_zip):
    with SlackExport(export_zip) as ex:
        assert set(ex.channels) == {"eng", "random", "old", "leads"}
        assert ex.channels["leads"].private and not ex.channels["eng"].private
        assert ex.channels["old"].archived
        assert ex.users["B1"].is_bot


def test_messages_filtered_by_date_and_subtype(export_zip):
    with SlackExport(export_zip) as ex:
        msgs = ex.messages(ex.channels["eng"], *YEAR)
    texts = [m.text for m in msgs]
    assert "last year" not in texts  # before --since
    assert not any("has joined" in t for t in texts)  # channel_join
    assert not any(not t.strip() for t in texts)  # empty
    assert "PR #12 merged" in texts
    assert [float(m.ts) for m in msgs] == sorted(float(m.ts) for m in msgs)


def test_until_is_inclusive_and_day_edges_use_message_time(tmp_path):
    files = {
        "eng/2026-03-04.json": [
            {"type": "message", "user": "U1", "ts": ts("2026-03-04T23:59"), "text": "late on the 4th"},
            {"type": "message", "user": "U1", "ts": ts("2026-03-05T00:01"), "text": "early on the 5th"},
        ]
    }
    z = make_export(tmp_path / "e.zip", files)
    with SlackExport(z) as ex:
        msgs = ex.messages(ex.channels["eng"], date(2026, 3, 4), date(2026, 3, 4))
    assert [m.text for m in msgs] == ["late on the 4th"]


def test_export_nested_in_a_folder(tmp_path):
    z = make_export(tmp_path / "e.zip", {"Acme Slack export/eng/2026-03-04.json": []}, prefix="")
    # put everything under a folder this time
    z2 = make_export(
        tmp_path / "e2.zip",
        {"eng/2026-03-04.json": [{"type": "message", "user": "U1", "ts": ts("2026-03-04T10:00"), "text": "hi"}]},
        prefix="Acme Slack export/",
    )
    with SlackExport(z2) as ex:
        assert [m.text for m in ex.messages(ex.channels["eng"], *YEAR)] == ["hi"]
    assert z.exists()


def test_not_an_export(tmp_path):
    bad = tmp_path / "x.zip"
    bad.write_bytes(b"not a zip")
    with pytest.raises(ExportError):
        SlackExport(bad)
    import zipfile

    with zipfile.ZipFile(tmp_path / "empty.zip", "w") as z:
        z.writestr("readme.txt", "hi")
    with pytest.raises(ExportError, match=r"channels\.json"):
        SlackExport(tmp_path / "empty.zip")


def test_dm_folders_are_never_channels(export_zip):
    with SlackExport(export_zip) as ex:
        assert "D1" not in ex.channels
        with pytest.raises(ExportError, match="not in this export: D1"):
            select_channels(ex, ["D1"], [])


# --- choosing channels --------------------------------------------------------


def test_select_channels_order_exclude_and_unknown(export_zip):
    with SlackExport(export_zip) as ex:
        chosen = select_channels(ex, ["#random", "eng", "eng", "leads"], ["leads"])
        assert [c.name for c in chosen] == ["random", "eng"]
        with pytest.raises(ExportError, match="not in this export: nope"):
            select_channels(ex, ["eng", "nope"], [])
        with pytest.raises(ExportError, match="nothing left"):
            select_channels(ex, ["eng"], ["eng"])


# --- pseudonyms ---------------------------------------------------------------


def test_key_is_created_once_with_owner_only_permissions(tmp_path):
    k1 = load_key(tmp_path / "h")
    k2 = load_key(tmp_path / "h")
    assert k1 == k2 and len(k1) == 32
    if os.name == "posix":
        assert stat.S_IMODE((tmp_path / "h" / "key").stat().st_mode) == 0o600


def test_pseudonyms_are_stable_keyed_and_unique(export_zip, tmp_path):
    with SlackExport(export_zip) as ex:
        a = Pseudonymizer(b"k" * 32, ex.users)
        b = Pseudonymizer(b"k" * 32, ex.users)
        c = Pseudonymizer(b"j" * 32, ex.users)
    assert a.of("U1") == b.of("U1") != c.of("U1")
    ids = {a.of(u) for u in ("U1", "U2", "U3", "B1")}
    assert len(ids) == 4
    assert all(p.startswith("P-") and len(p) >= 6 for p in ids)
    assert a.of("UGUEST").startswith("P-")  # not in users.json
    assert a.people == 3


def test_collisions_widen_pseudonyms(monkeypatch):
    from sovittu.privacy import pseudonyms

    fake = {"A": "abcd11ff", "B": "abcd22ff", "C": "9999aaaa"}
    monkeypatch.setattr(pseudonyms, "_digest", lambda key, uid: fake[uid])
    out = pseudonyms._unique_pseudonyms(b"k", fake)
    assert out == {"A": "P-abcd11", "B": "P-abcd22", "C": "P-9999"}


def test_text_replaces_names_spelled_with_entities(export_zip):
    with SlackExport(export_zip) as ex:
        p = Pseudonymizer(b"k" * 32, ex.users)
    u1 = p.of("U1")
    plain = p.text("Sarah Lee said hi")
    assert plain == f"{u1} said hi"
    for raw in (
        "&#xFF33;arah Lee said hi",  # a full-width S, numeric
        "&#65331;arah Lee said hi",  # the same, decimal
        "&amp;#xFF33;arah Lee said hi",  # doubly escaped
        "&#xFF33;&#xFF41;rah Lee said hi",
        "Sarah&#x20;Lee said hi",
    ):
        assert p.text(raw) == plain, raw
    assert p.text("a &amp; b &lt;c&gt; &#x41;") == "a & b <c> A"  # other entities are as before


def test_text_replaces_mentions_names_and_emails(export_zip):
    with SlackExport(export_zip) as ex:
        p = Pseudonymizer(b"k" * 32, ex.users)
    u1, u2 = p.of("U1"), p.of("U2")

    assert p.text("cc <@U2>") == f"cc @{u2}"
    assert p.text("cc <@U2|will.k>") == f"cc @{u2}"
    # full names win over first names; a first name two people share is ambiguous
    assert p.text("Sarah Lee and Sarah Bloom and Sarah") == f"{u1} and {p.of('U3')} and {AMBIGUOUS}"
    # a name that is a common word is replaced only when capitalized
    assert p.text("I will. Will said so") == f"I will. {u2} said so"
    # handles, case-insensitive
    assert p.text("ask sarah.b") == f"ask {p.of('U3')}"
    assert p.text("mail sarah@acme.test or <mailto:x@y.test|x@y.test>") == "mail [email] or [email]"
    assert p.text("a &amp; b &lt;c&gt;") == "a & b <c>"
    assert p.text("<!here> <#C1|eng> <!subteam^S1|@leads>") == "@here #eng @leads"
    assert (
        p.text("see <https://x.test/pr/1|PR 1> and <https://x.test>")
        == "see PR 1 (https://x.test/pr/1) and https://x.test"
    )
    # parts of other words are left alone; digits and underscores don't protect a name
    assert p.text("Sarahs Willow sarah_x will2") == f"{AMBIGUOUS}'s Willow {AMBIGUOUS}_x will2"  # possessive too
    assert p.text("ping sarah.b2") == f"ping {p.of('U3')}2"
    assert u1 not in p.text("bot GitHub posted")


# --- grouping -----------------------------------------------------------------


def test_threads_and_time_gaps(export_zip):
    with SlackExport(export_zip) as ex:
        ch = ex.channels["eng"]
        units = group(ch, ex.messages(ch, *YEAR))
    shapes = [(u.thread, [m.text[:10] for m in u.messages]) for u in units]
    assert shapes == [
        (True, ["Should we ", "Agreed, le", "Yes, I wil"]),
        (False, ["lunch?", "sure"]),
        (False, ["Deploy don"]),
        (False, ["PR #12 mer"]),
    ]
    assert units[0].id == f"C1:{units[0].messages[0].ts}"


def test_thread_with_parent_before_the_period(tmp_path):
    parent = ts("2025-12-30T10:00")
    files = {
        "eng/2025-12-30.json": [
            {"type": "message", "user": "U1", "ts": parent, "thread_ts": parent, "text": "old question"}
        ],
        "eng/2026-01-02.json": [
            {"type": "message", "user": "U2", "ts": ts("2026-01-02T10:00"), "thread_ts": parent, "text": "late answer"}
        ],
    }
    z = make_export(tmp_path / "e.zip", files)
    with SlackExport(z) as ex:
        ch = ex.channels["eng"]
        units = group(ch, ex.messages(ch, *YEAR))
    assert len(units) == 1 and units[0].thread and units[0].parent_missing


def test_long_runs_are_split(tmp_path):
    msgs = [{"type": "message", "user": "U1", "ts": ts("2026-02-01T10:00", i), "text": f"m{i}"} for i in range(45)]
    z = make_export(tmp_path / "e.zip", {"eng/2026-02-01.json": msgs})
    with SlackExport(z) as ex:
        ch = ex.channels["eng"]
        units = group(ch, ex.messages(ch, *YEAR))
    assert [len(u.messages) for u in units] == [40, 5]


# --- prepare + CLI --------------------------------------------------------------


def test_prepare_writes_only_pseudonymized_text(export_zip, tmp_path):
    home = tmp_path / ".sovittu"
    with SlackExport(export_zip) as ex:
        out = prepare(ex, select_channels(ex, ["eng"], []), *YEAR, home)
    rows = read_units(out.units_path)
    assert out.units == len(rows) == 4 and out.messages == 7
    blob = out.units_path.read_text()
    for leaked in ("Sarah", "sarah", "Will Kim", "U1", "U2", "acme.test", "secret DM", "private"):
        assert leaked not in blob.replace(rows[0]["id"], ""), leaked
    first = rows[0]["messages"][0]
    assert first["reactions"] == {"+1": 2} and first["reply"] is False
    assert rows[0]["messages"][1]["reply"] is True
    assert rows[-1]["messages"][0]["who"] == "bot:GitHub"
    assert out.chars > 0


def test_until_before_since(export_zip, tmp_path):
    with SlackExport(export_zip) as ex, pytest.raises(ExportError, match="before"):
        prepare(ex, select_channels(ex, ["eng"], []), date(2026, 5, 1), date(2026, 4, 1), tmp_path)


def test_cli_dry_run_and_clean(export_zip, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert (
        main(
            [
                "audit",
                str(export_zip),
                "--channels",
                "eng,random",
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
    assert "#eng: 7 messages in 4 conversations" in out
    assert "Dry run: nothing was sent" in out
    assert "Sarah" not in out
    assert (tmp_path / ".sovittu" / "cache" / "units.jsonl").exists()

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    assert main(["audit", str(export_zip), "--channels", "eng"]) == 2  # past the leak check, no model set
    assert "no model set" in capsys.readouterr().err

    assert main(["audit", str(export_zip), "--channels", "nope", "--dry-run"]) == 2
    assert "not in this export: nope" in capsys.readouterr().err

    assert main(["clean"]) == 0
    assert not (tmp_path / ".sovittu" / "cache").exists()
    assert (tmp_path / ".sovittu" / "key").exists()
    assert main(["clean", "--all"]) == 0
    assert not (tmp_path / ".sovittu" / "key").exists()


def test_cli_without_channels_off_a_terminal(export_zip, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    assert main(["audit", str(export_zip), "--dry-run"]) == 2
    err = capsys.readouterr().err
    assert "pass --channels" in err and "eng" in err and "old" not in err


def test_export_file_is_not_modified(export_zip, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    before = export_zip.read_bytes()
    main(["audit", str(export_zip), "--channels", "eng", "--dry-run"])
    assert export_zip.read_bytes() == before


# --- findings of the first break-it review ----------------------------------------


def _pseudo(users_extra=(), aliases=None):
    from conftest import USERS

    from sovittu.inputs.export import User

    users = {}
    for u in list(USERS) + list(users_extra):
        p = u.get("profile") or {}
        users[u["id"]] = User(
            id=u["id"],
            handle=u.get("name", ""),
            real_name=p.get("real_name", ""),
            display_name=p.get("display_name", ""),
            first_name=p.get("first_name", ""),
            last_name=p.get("last_name", ""),
            is_bot=bool(u.get("is_bot")),
            real_name_normalized=p.get("real_name_normalized", ""),
        )
    return Pseudonymizer(b"k" * 32, users, aliases=aliases or {})


def test_review_name_forms():
    gass = {"id": "U7", "name": "mg", "profile": {"real_name": "Marta Gaßner", "real_name_normalized": "Marta Gassner"}}
    li = {"id": "U8", "name": "li.w", "profile": {"real_name": "Li Wei"}}
    jose = {"id": "U9", "name": "jj", "profile": {"real_name": "José Núñez", "real_name_normalized": "Jose Nunez"}}
    p = _pseudo([gass, li, jose])
    s, g, lo, j = p.of("U1"), p.of("U7"), p.of("U8"), p.of("U9")
    assert p.text("cc @will.k please") == f"cc @{p.of('U2')} please"
    assert p.text("cc @sarah please") == f"cc @{AMBIGUOUS} please"  # handle of one Sarah, first name of two
    assert p.text("Sarah Lee-approved, see Sarah-Lee-notes") == f"{s}-approved, see {AMBIGUOUS}-{p.text('Lee')}-notes"
    assert "Sarah" not in p.text("#sarah-lee-1on1") and "sarah" not in p.text("#sarah-lee-1on1")
    assert p.text("Gaßner said; GASSNER too") == f"{g} said; {g} too"
    assert p.text("Jose agreed, ask Nunez, Ms. Núñez") == f"{j} agreed, ask {j}, Ms. {j}"
    assert p.text("ask Lee") == f"ask {s}" and p.text("ask Bloom") == f"ask {p.of('U3')}"
    assert p.text("Li owns it; li is lowercase") == f"{lo} owns it; li is lowercase"
    assert p.text("It is in") == "It is in"
    no_norm = _pseudo([{"id": "U6", "name": "ab", "profile": {"real_name": "Zoë Ångström"}}])
    assert (
        no_norm.text("Zoe and Angstrom") == f"{no_norm.of('U6')} and {no_norm.of('U6')}"
    )  # two-letter English words are never names


def test_review_escapes_ids_and_emails():
    p = _pseudo([{"id": "U0ABCDEF12", "name": "zed", "profile": {"real_name": "Zed Okafor"}}])
    u1, uz = p.of("U1"), p.of("U0ABCDEF12")
    assert p.text("&lt;@U1&gt; said") == f"@{u1} said"
    assert (
        p.text("profile acme.slack.com/team/U0ABCDEF12 and U0ABCDEF12") == f"profile acme.slack.com/team/{uz} and {uz}"
    )
    assert p.text("UNKNOWN123 stays") == "UNKNOWN123 stays"  # only IDs the export knows
    assert p.text("sarah%40acme.test and o'lee@x.test") == "[email] and [email]"
    assert p.text("if a <b> c") == "if a <b> c"  # not Slack markup


def test_review_guest_names_from_user_profile_and_bots(tmp_path):
    files = {
        "eng/2026-03-04.json": [
            {
                "type": "message",
                "user": "UGUEST1",
                "ts": ts("2026-03-04T10:00"),
                "text": "hello from Priya",
                "user_profile": {"real_name": "Priya Raman", "display_name": "priya"},
            },
            {"type": "message", "user": "U2", "ts": ts("2026-03-04T10:01"), "text": "thanks Priya, and Raman"},
            {
                "type": "message",
                "subtype": "bot_message",
                "bot_id": "B9",
                "username": "Sarah Lee <sarah@acme.test>",
                "ts": ts("2026-03-04T10:02"),
                "text": "build ok",
                "reactions": [{"name": "sarah_lee_face", "count": 1}, {"name": "+1", "count": "two", "users": ["U1"]}],
            },
        ]
    }
    z = make_export(tmp_path / "e.zip", files)
    with SlackExport(z) as ex:
        out = prepare(ex, select_channels(ex, ["eng"], []), *YEAR, tmp_path / "h")
    blob = out.units_path.read_text()
    for leaked in ("Priya", "Raman", "Sarah", "sarah", "acme.test", "UGUEST1"):
        assert leaked not in blob, leaked
    rows = read_units(out.units_path)
    msgs = rows[0]["messages"]
    assert msgs[0]["who"].startswith("P-")
    assert msgs[2]["who"].startswith("bot:P-")
    assert msgs[2]["reactions"]["+1"] == 1


def test_review_group_dms_are_never_channels(tmp_path):
    import zipfile as zf

    path = tmp_path / "e.zip"
    with zf.ZipFile(path, "w") as z:
        z.writestr("channels.json", json.dumps([{"id": "C1", "name": "eng"}]))
        z.writestr("users.json", "[]")
        z.writestr(
            "groups.json",
            json.dumps(
                [
                    {"id": "G9", "name": "mpdm-sarah--bob-1", "is_mpim": True},
                    {"id": "G8", "name": "listed-in-mpims"},
                    {"id": "G7", "name": "leads"},
                ]
            ),
        )
        z.writestr("mpims.json", json.dumps([{"id": "G8", "name": "listed-in-mpims"}]))
        z.writestr(
            "mpdm-sarah--bob-1/2026-03-04.json",
            json.dumps([{"type": "message", "user": "U1", "ts": ts("2026-03-04T10:00"), "text": "secret"}]),
        )
    with SlackExport(path) as ex:
        assert set(ex.channels) == {"eng", "leads"}


def test_review_malformed_input_is_an_export_error_or_skipped(tmp_path):
    import zipfile as zf

    path = tmp_path / "e.zip"
    with zf.ZipFile(path, "w") as z:
        z.writestr("channels.json", json.dumps([{"id": "C1", "name": "eng"}, {"id": 5, "name": None}]))
        z.writestr("users.json", json.dumps([{"id": "U1", "profile": "x"}, "junk"]))
        z.writestr(
            "eng/2026-03-04.json",
            json.dumps(
                [
                    {"type": "message", "user": "U1", "ts": ts("2026-03-04T10:00"), "text": 5},
                    {"type": "message", "user": "U1", "ts": ts("2026-03-04T10:01"), "text": "ok", "reactions": "x"},
                ]
            ),
        )
        z.writestr("eng/2026-06-05.json", b"\xff\xfe not utf8")
    with SlackExport(path) as ex:
        ch = ex.channels["eng"]
        assert set(ex.channels) == {"eng"} and ex.users["U1"].real_name == ""
        assert [(m.text, m.reactions) for m in ex.messages(ch, date(2026, 3, 1), date(2026, 3, 31))] == [("ok", [])]
        with pytest.raises(ExportError, match="not valid JSON"):
            ex.messages(ch, *YEAR)


def test_review_two_exports_in_one_zip(tmp_path):
    import zipfile as zf

    path = tmp_path / "e.zip"
    with zf.ZipFile(path, "w") as z:
        for root in ("a", "b"):
            z.writestr(f"{root}/channels.json", "[]")
    with pytest.raises(ExportError, match="more than one export"):
        SlackExport(path)


def test_review_parent_missing_and_long_threads(tmp_path):
    parent = ts("2026-03-04T10:00")
    files = {
        "eng/2026-03-04.json": [
            {"type": "message", "user": "U1", "ts": parent, "thread_ts": parent, "text": ""},
            {"type": "message", "user": "U2", "ts": ts("2026-03-04T10:01"), "thread_ts": parent, "text": "reply"},
        ]
    }
    with SlackExport(make_export(tmp_path / "a.zip", files)) as ex:
        units = group(ex.channels["eng"], ex.messages(ex.channels["eng"], *YEAR))
    assert units[0].parent_missing

    p2 = ts("2026-04-01T10:00")
    msgs = [{"type": "message", "user": "U1", "ts": p2, "thread_ts": p2, "text": "q"}] + [
        {"type": "message", "user": "U2", "ts": ts("2026-04-01T10:01", i), "thread_ts": p2, "text": f"r{i}"}
        for i in range(1, 320)
    ]
    with SlackExport(make_export(tmp_path / "b.zip", {"eng/2026-04-01.json": msgs})) as ex:
        units = group(ex.channels["eng"], ex.messages(ex.channels["eng"], *YEAR))
    assert [len(u.messages) for u in units] == [150, 150, 22]
    assert all(u.messages[0].text == "q" for u in units)
    assert [u.part for u in units] == [1, 2, 3] and len({u.id for u in units}) == 3


def test_parent_without_thread_ts_still_heads_its_thread(tmp_path):
    parent = ts("2026-02-01T10:00")
    files = {
        "eng/2026-02-01.json": [
            {"type": "message", "user": "U1", "ts": parent, "text": "let's go with Postgres"},
            {"type": "message", "user": "U2", "ts": ts("2026-02-01T10:05"), "thread_ts": parent, "text": "agreed"},
        ],
        "eng/2026-02-09.json": [
            {"type": "message", "user": "U2", "ts": ts("2026-02-09T10:00"), "thread_ts": parent, "text": "shipped"}
        ],
    }
    z = make_export(tmp_path / "e.zip", files)
    with SlackExport(z) as ex:
        ch = ex.channels["eng"]
        units = group(ch, ex.messages(ch, *YEAR))
    assert len(units) == 1 and units[0].thread and not units[0].parent_missing
    assert [m.text for m in units[0].messages] == ["let's go with Postgres", "agreed", "shipped"]


def test_screenshots_become_notes(tmp_path):
    files = {
        "eng/2026-02-01.json": [
            {
                "type": "message",
                "user": "U1",
                "ts": ts("2026-02-01T10:00"),
                "text": "",
                "files": [{"mimetype": "image/png", "title": "login error.png"}],
            },
            {
                "type": "message",
                "user": "U2",
                "ts": ts("2026-02-01T10:01"),
                "text": "see this",
                "files": [{"mimetype": "application/pdf", "name": "spec.pdf"}, {}],
            },
        ]
    }
    with SlackExport(make_export(tmp_path / "e.zip", files)) as ex:
        msgs = ex.messages(ex.channels["eng"], *YEAR)
    assert [m.text for m in msgs] == ["[image: login error.png]", "see this [file: spec.pdf] [file]"]


def test_channel_patterns():
    from sovittu.inputs.channels import SelectionError, expand

    avail = {"eng": False, "eng-mobile": False, "eng-old": True, "product": False, "hr": False}
    assert expand(["all"], ["hr"], avail) == ["eng", "eng-mobile", "product"]  # archived left out of all
    assert expand(["eng-*", "product"], [], avail) == ["eng-mobile", "eng-old", "product"]
    assert expand(["#eng", "eng"], [], avail) == ["eng"]
    assert expand(["all"], ["eng*"], avail) == ["hr", "product"]
    with pytest.raises(SelectionError, match="not in this export: sales-\\*"):
        expand(["sales-*"], [], avail)


def test_trim_url_survives_a_malformed_link_and_still_drops_the_query():
    from sovittu.privacy.pseudonyms import trim_url

    assert trim_url("http://[fe80::1/x?token=secret#frag") == "http://[fe80::1/x"
    assert trim_url("https://me:pw@[bad/path?email=a@b.c") == "https://[bad/path"


def test_possessive_names_are_pseudonymized_and_placeholders_are_not_names():
    from sovittu.inputs.export import User
    from sovittu.privacy.pseudonyms import Pseudonymizer

    users = {
        "U1": User("U1", "sarah", "Sarah Lee", "Sarah", "Sarah", False, "Lee"),
        "U2": User("U2", "ghost", "Deactivated User", "", "Deactivated", False, "User"),
    }
    p = Pseudonymizer(b"k" * 32, users)
    out = p.text("sarahs plan and Sarah's notes for the users")
    assert "sarah" not in out.casefold() and out.endswith("for the users")
    assert out.count("'s") == 2


def test_the_organizations_name_is_not_a_persons():
    """An account named after the organization (a shared login, an org-wide GitHub
    account) must not make the organization's name count as someone's: "Acme Cloud"
    stays readable. A word any person goes by stays a name, in every form."""
    from sovittu.inputs.export import User, org_words
    from sovittu.privacy.pseudonyms import Pseudonymizer

    staff = [f"p{i}@acme-corp.co.uk" for i in range(4)]
    assert org_words([*staff, "x@gmail.com", "y@gmail.com", "z@solo.io"]) == {"acme"}  # "corp" is filler
    # Only the domain most people use: guests' universities and ISPs are a minority.
    assert org_words([*staff, "a@brown.edu", "b@brown.edu"]) == {"acme"}
    assert org_words(["a@brown.edu", "b@brown.edu", *[f"u{i}@gmail.com" for i in range(9)]]) == frozenset()
    assert org_words(["k@kowalski.dev", "K@kowalski.dev "]) == frozenset()  # one person, two accounts
    words = frozenset({"acme"})

    def user(uid, handle, real, first="", last=""):
        return User(uid, handle, real, "", first, False, last)

    admin = user("U2", "acme", "Acme")  # the shared admin login
    sarah = user("U1", "sarah", "Sarah Lee", "Sarah", "Lee")
    # A name alone could be a person's ("Ada" at ada.com): it takes more to call it the organization's.
    p = Pseudonymizer(b"k" * 32, {"U1": sarah, "U2": admin}, org_words=words, handles={"GH9": {"acme"}})
    assert "Acme Cloud" not in p.text("Acme Cloud") and not p.org_accounts
    # Your --name says so, or its address (admin@, acme@), or a role word in its name.
    for kw in ({"org_name": "Acme"}, {"org_evidence": {"U2", "GH9"}}):
        p = Pseudonymizer(b"k" * 32, {"U1": sarah, "U2": admin}, org_words=words, handles={"GH9": {"acme"}}, **kw)
        out = p.text("Sarah ships Acme Cloud")
        assert "Acme Cloud" in out and "Sarah" not in out and "acme" not in p.spellings, kw
        assert p.org_accounts == {"U2", "GH9"}  # listed in the dry run, so a person among them can be spotted
    # Neither a first-name address nor a --name that isn't the domain's: Ada at ada.com, "Kim's team".
    ada = user("U8", "ada", "Ada")
    assert "Ada" not in Pseudonymizer(b"k" * 32, {"U8": ada}, org_words={"ada"}).text("Ada is late")
    kim = user("U9", "kim", "Kim")
    assert "Kim" not in Pseudonymizer(b"k" * 32, {"U9": kim}, org_name="Kim's team").text("Kim is late")
    team = user("L1", "acme-support", "Acme Support")
    p = Pseudonymizer(b"k" * 32, {"U1": sarah, "L1": team}, org_words=words)
    assert "Acme Cloud" in p.text("Acme Cloud") and "Acme Support" not in p.text("ask Acme Support")
    # Words that are also people's names aren't roles: Dev Kumar at kumar.com is a person.
    dev = user("U7", "dev.kumar", "Dev Kumar", "Dev", "Kumar")
    p = Pseudonymizer(b"k" * 32, {"U7": dev}, org_words={"kumar"})
    assert "Kumar" not in p.text("Kumar approved") and not p.org_accounts
    # Someone whose name it is: a person beats the organization, in every form.
    jo = user("U3", "jo", "Jo Acme", "Jo", "Acme")
    p = Pseudonymizer(b"k" * 32, {"U1": sarah, "U2": admin, "U3": jo}, org_words=words)
    for text in ("Acme said no", "Acme, Jo", "Acme's call", "ask acme"):
        assert "acme" not in p.text(text).casefold(), text
    harvey = user("U4", "harvey", "Harvey", "Harvey")  # one name, the company's
    p = Pseudonymizer(b"k" * 32, {"U4": harvey, "U5": user("U5", "harvey-ai", "Harvey")}, org_words={"harvey"})
    assert "Harvey" not in p.text("Harvey is out today")
    # Accents: either spelling of the organization's account is exempt, and only that.
    p = Pseudonymizer(b"k" * 32, {"U6": user("U6", "muller", "Müller")}, org_words={"müller"}, org_name="Müller")
    assert "Muller" in p.text("Muller Cloud") and "Müller" in p.text("Müller Cloud")
    # A name you list is replaced whatever the organization is called.
    p = Pseudonymizer(b"k" * 32, {"U2": admin}, org_words=words, org_name="Acme", extra_names=["Acme"])
    assert "Acme" not in p.text("Acme Cloud")
    # Without organization words, the shared login's name is a name, as before.
    assert "Acme Cloud" not in Pseudonymizer(b"k" * 32, {"U2": admin}).text("Acme Cloud")


def test_only_role_addresses_say_an_account_is_the_organizations(tmp_path):
    import zipfile

    from sovittu.inputs.export import SlackExport

    users = [
        {"id": "U1", "name": "admin", "profile": {"real_name": "Acme", "email": "admin@acme.com"}},
        {"id": "U2", "name": "ada", "profile": {"real_name": "Ada", "email": "ada@acme.com"}},
        {"id": "U3", "name": "ops", "profile": {"real_name": "Acme Ops", "email": "ops.kim@acme.com"}},
    ]
    z = tmp_path / "e.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("channels.json", "[]")
        f.writestr("users.json", __import__("json").dumps(users))
    with SlackExport(str(z)) as e:
        assert e.org_words == {"acme"} and e.org_evidence == {"U1"}

import json
import os
import stat

from conftest import make_export, ts
from test_importer import YEAR, _pseudo

from sovittu.cli import main
from sovittu.inputs.export import SlackExport
from sovittu.pipeline.prepare import prepare, select_channels
from sovittu.privacy import leaks


def _units(path, *rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path


def _row(uid="C1:1.0", who="P-abcd", text="", reactions=None, channel="eng"):
    return {
        "id": uid,
        "channel": channel,
        "thread": False,
        "parent_missing": False,
        "part": 0,
        "start": "2026-01-01T00:00:00+00:00",
        "end": "2026-01-01T00:00:00+00:00",
        "messages": [{"ts": "1.0", "who": who, "reply": False, "text": text, "reactions": reactions or {}}],
    }


def test_fixture_export_is_clean(export_zip, tmp_path):
    with SlackExport(export_zip) as ex:
        out = prepare(ex, select_channels(ex, ["eng", "random"], []), *YEAR, tmp_path / ".sovittu")
    assert out.leaks.hits == []
    assert out.leaks.kept_lowercase == 1  # "I will."
    assert (tmp_path / ".sovittu" / "cache" / "leaks.json").exists()


def test_scan_finds_what_rewriting_missed(tmp_path):
    p = _pseudo()
    path = _units(
        tmp_path / "u.jsonl",
        _row("C1:1", who="Sarah", text="fine"),
        _row("C1:2", text="ask SARAH LEE or U1, or U0ZZZZZZ99"),
        _row("C1:3", text="mail sarah (at) acme.test", reactions={"sarah_face": 1}),
        _row("C1:4", who="bot:Will Kim", text="ok", channel="will-kim-notes"),
        _row("C1:5", text="we will ship UTF8 and U12 and P-3fa1"),
    )
    r = leaks.scan(path, p)
    got = {(h.unit, h.kind, h.term) for h in r.hits}
    assert ("C1:1", "author", "Sarah") in got
    assert {("C1:2", "name", "SARAH LEE"), ("C1:2", "user ID", "U1"), ("C1:2", "user ID", "U0ZZZZZZ99")} <= got
    assert ("C1:3", "email", "sarah (at) acme.test") in got
    assert ("C1:3", "name", "sarah") in got  # in the reaction name
    assert ("C1:4", "name", "Will Kim") in got
    assert ("C1:4", "name", "kim") in got  # the channel name; lowercase "will" is a kept common word
    assert not any(h.unit == "C1:5" for h in r.hits)
    assert r.kept_lowercase >= 1


def test_capitalized_words_and_names_file(tmp_path):
    msgs = [
        {"type": "message", "user": "U1", "ts": ts("2026-02-01T10:00", i), "text": t}
        for i, t in enumerate(
            ["we asked Bexie about the Postgres move", "and bexie said ok", "Bexie agreed", "Postgres it is, per Bexie"]
        )
    ]
    z = make_export(tmp_path / "e.zip", {"eng/2026-02-01.json": msgs})
    home = tmp_path / ".sovittu"
    with SlackExport(z) as ex:
        out = prepare(ex, select_channels(ex, ["eng"], []), *YEAR, home)
    assert out.leaks.hits == []  # unknown names can't be hits ...
    assert "Bexie" in dict(out.leaks.words)  # ... but they are listed to look over

    (home / "names.txt").write_text("# nicknames\nBexie\n")
    with SlackExport(z) as ex:
        out = prepare(ex, select_channels(ex, ["eng"], []), *YEAR, home)
    blob = out.units_path.read_text()
    assert "bexie" not in blob.lower() and blob.count("[name]") == 4
    assert "Bexie" not in dict(out.leaks.words)


def test_cache_is_owner_only(export_zip, tmp_path):
    home = tmp_path / ".sovittu"
    with SlackExport(export_zip) as ex:
        prepare(ex, select_channels(ex, ["eng"], []), *YEAR, home)
    for p, mode in (
        (home, 0o700),
        (home / "cache", 0o700),
        (home / "key", 0o600),
        (home / "cache" / "units.jsonl", 0o600),
        (home / "cache" / "leaks.json", 0o600),
    ):
        assert stat.S_IMODE(os.stat(p).st_mode) == mode, p


def test_dry_run_prints_no_message_text_unless_asked(export_zip, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    args = ["audit", str(export_zip), "--channels", "eng", "--dry-run"]
    assert main(args) == 0
    out = capsys.readouterr().out
    assert "Leak check: clean" in out and "lowercase common word" in out
    assert "Postgres" not in out and "lunch" not in out
    assert main([*args, "--preview"]) == 0
    assert "Postgres" in capsys.readouterr().out


def test_hits_stop_extraction_until_accepted(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    secret = "U0ZZZZZZ99"  # an ID-shaped token users.json doesn't know: rewriting leaves it
    msgs = [{"type": "message", "user": "U1", "ts": ts("2026-02-01T10:00"), "text": f"see {secret} and Postgres"}]
    z = make_export(tmp_path / "e.zip", {"eng/2026-02-01.json": msgs})
    audit = ["audit", str(z), "--channels", "eng"]

    assert main([*audit, "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "Leak check: 1 user ID in 1 conversation: C1:" in out
    assert secret not in out and "Postgres" not in out  # counts and IDs only

    assert main(audit) == 4
    assert "leak check found something" in capsys.readouterr().err

    assert main(["leaks"]) == 0
    out = capsys.readouterr().out
    assert secret in out and "don't paste" in out  # the user's own terminal

    assert main(["leaks", "--accept"]) == 0
    assert "Approved 1 new hit" in capsys.readouterr().out
    accepted = (tmp_path / ".sovittu" / "cache" / "accepted").read_text()
    assert secret not in accepted
    assert main(audit) == 2  # past the gate; no model is set in tests
    out = capsys.readouterr()
    assert "1 approved hit" in out.out and "no model set" in out.err

    assert main(["clean"]) == 0
    assert main(["leaks"]) == 2  # approvals go with the cache


def test_extra_names_any_case():
    from sovittu.inputs.export import User
    from sovittu.privacy.pseudonyms import Pseudonymizer

    p = Pseudonymizer(
        b"k" * 32,
        {"U1": User(id="U1", handle="will", real_name="Will Kim", display_name="", first_name="Will", is_bot=False)},
        extra_names=["will", "Acme Corp"],
    )
    # a name you list is replaced in any case; a user's own name keeps its pseudonym
    assert p.text("we will call acme corp") == f"we {p.of('U1')} call [name]"


# --- findings of the leak-check break-it review -----------------------------------


def _prep(tmp_path, users_extra, texts, *, names_txt=None, bot=None):
    import conftest

    msgs = [{"type": "message", "user": "U1", "ts": ts("2026-02-01T10:00", i), "text": t} for i, t in enumerate(texts)]
    if bot:
        msgs.append(
            {
                "type": "message",
                "subtype": "bot_message",
                "bot_id": "B9",
                "username": bot,
                "ts": ts("2026-02-01T10:01"),
                "text": "ticket opened",
            }
        )
    saved = list(conftest.USERS)
    conftest.USERS[:] = saved + list(users_extra)
    try:
        z = make_export(tmp_path / "e.zip", {"eng/2026-02-01.json": msgs})
    finally:
        conftest.USERS[:] = saved
    home = tmp_path / ".sovittu"
    if names_txt is not None:
        home.mkdir(exist_ok=True)
        (home / "names.txt").write_bytes(names_txt)
    with SlackExport(z) as ex:
        out = prepare(ex, select_channels(ex, ["eng"], []), *YEAR, home)
    return out, out.units_path.read_text()


def test_review_names_the_rewriting_used_to_miss(tmp_path):
    users = [
        {"id": "U7", "name": "taro", "profile": {"real_name": "田中 太郎"}},
        {"id": "U8", "name": "cob", "profile": {"real_name": "Ciara O'Brien", "last_name": "O'Brien"}},
        {"id": "U9", "name": "asj", "profile": {"real_name": "Ana Smith-Jones"}},
        {"id": "U10", "name": "pk", "profile": {"real_name": "Priya Kumar", "display_name": "Priya | Platform"}},
    ]
    out, blob = _prep(
        tmp_path,
        users,
        [
            "田中さんに聞いてください",
            "ask O’Brien",
            "ask Smith and Jones too",
            "react :priyakumar:",
            "the Platform team agreed",
            "mail jdoe＠acme.test or ops@intranet or jdoe&amp;#64;acme.test",
        ],
    )
    for leaked in ("田中", "Brien", "Smith", "Jones", "priyakumar", "jdoe", "ops@", "intranet"):
        assert leaked not in blob, leaked
    assert "Platform team" in blob  # a display name's suffix is not a name
    assert out.leaks.hits == []


def test_review_check_is_stricter_than_rewriting(tmp_path):
    users = [{"id": "U7", "name": "jg", "profile": {"real_name": "Jose Garcia"}}]
    out, _blob = _prep(tmp_path, users, ["José said yes", "Sarahs laptop", "write jdoe at acme dot com"])
    terms = {(h.kind, h.term.casefold()) for h in out.leaks.hits}
    assert ("name", "josé") in terms or ("name", "jose") in terms
    assert "sarahs" not in _blob.lower()  # a possessive is rewritten, not only flagged
    assert ("email", "jdoe at acme dot com") in terms


def test_review_bot_names_listed_and_names_file_bom(tmp_path):
    out, blob = _prep(
        tmp_path,
        [],
        ["we met Kebede", "kebede agreed", "kebede again", "kebede thrice", "Łukasz too"],
        bot="Jane Customer",
    )
    words = dict(out.leaks.words)
    assert {"Jane", "Customer", "Kebede", "Łukasz"} <= set(words)

    out, blob = _prep(tmp_path, [], ["ask Bexie now"], names_txt="﻿Bexie\nC# team\n".encode())
    assert "Bexie" not in blob and "[name]" in blob


def test_review_names_file_not_utf8(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    z = make_export(
        tmp_path / "e.zip",
        {"eng/2026-02-01.json": [{"type": "message", "user": "U1", "ts": ts("2026-02-01T10:00"), "text": "hi"}]},
    )
    (tmp_path / ".sovittu").mkdir()
    (tmp_path / ".sovittu" / "names.txt").write_bytes("Zoë\n".encode("latin-1"))
    assert main(["audit", str(z), "--channels", "eng", "--dry-run"]) == 2
    assert "isn't UTF-8" in capsys.readouterr().err


def test_review_approval_covers_only_what_was_seen(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    parent = ts("2026-02-01T10:00")
    first = [{"type": "message", "user": "U1", "ts": parent, "thread_ts": parent, "text": "see U0ZZZZZZ99"}]
    z = make_export(tmp_path / "e.zip", {"eng/2026-02-01.json": first})
    audit = ["audit", str(z), "--channels", "eng"]
    main([*audit, "--dry-run"])
    main(["leaks", "--accept"])
    assert main(audit) == 2  # past the gate

    later = [
        *first,
        {
            "type": "message",
            "user": "U2",
            "ts": ts("2026-02-01T10:05"),
            "thread_ts": parent,
            "text": "U0ZZZZZZ99 is the contractor, phone 555",
        },
    ]
    make_export(tmp_path / "e.zip", {"eng/2026-02-01.json": later})
    capsys.readouterr()
    assert main(audit) == 4  # the new mention needs its own approval
    assert "Leak check: 1 user ID in 1 conversation" in capsys.readouterr().out


def test_review_bad_timestamps_are_skipped(tmp_path):
    msgs = [{"type": "message", "user": "U1", "ts": t, "text": "x"} for t in ("nan", "1e300", "inf", "-5")]
    msgs.append({"type": "message", "user": "U1", "ts": ts("2026-02-01T10:00"), "text": "ok"})
    z = make_export(tmp_path / "e.zip", {"eng/2026-02-01.json": msgs})
    with SlackExport(z) as ex:
        assert [m.text for m in ex.messages(ex.channels["eng"], *YEAR)] == ["ok"]


def test_review_preview_needs_dry_run_and_home_is_gitignored(export_zip, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["audit", str(export_zip), "--channels", "eng", "--preview"]) == 2
    assert main(["audit", str(export_zip), "--channels", "eng", "--dry-run"]) == 0
    assert (tmp_path / ".sovittu" / ".gitignore").read_text().strip().endswith("*")


# --- findings of the second break-it review --------------------------------------


def test_review2_ordinary_words_are_not_hits(tmp_path):
    users = [
        {"id": f"U{i}0", "name": h, "profile": {"real_name": n}}
        for i, (h, n) in enumerate(
            [("ann", "Ann Chan"), ("lin", "Lin Park"), ("eve", "Eve Price"), ("ali", "Ali Hall")]
        )
    ]
    out, blob = _prep(
        tmp_path,
        users,
        [
            "we should announce the annual change to the channel",
            "the parking line limit is fine, down the hallway",
            "every event this evening, align the alias",
            "the price is right, walk to the hall",
            "Lins laptop; ask Price",
        ],
    )
    assert "the price is right, walk to the hall" in blob  # surnames that are also words
    assert "Price" not in blob
    assert "Lins" not in blob and not out.leaks.hits  # the possessive is rewritten too


def test_review2_cjk_given_and_family_names(tmp_path):
    users = [
        {"id": "U70", "name": "ms", "profile": {"real_name": "김민수"}},
        {"id": "U71", "name": "tt", "profile": {"real_name": "田中太郎"}},
    ]
    _out, blob = _prep(tmp_path, users, ["민수에게 물어보세요", "田中さんと太郎くん"])
    for leaked in ("민수", "田中", "太郎"):
        assert leaked not in blob, leaked


def test_review2_extra_names_with_dotted_i_and_accents():
    from sovittu.privacy.pseudonyms import Pseudonymizer

    p = Pseudonymizer(b"k" * 32, {}, extra_names=["İpek", "Işık"])
    assert p.text("ask İpek, IPEK, Isik and ISIK") == "ask [name], [name], [name] and [name]"


def test_review2_versions_are_not_emails():
    p = _pseudo()
    assert p.text("bump react@18.2.0 and node@20; mail ops@intranet") == "bump react@18.2.0 and node@20; mail [email]"


def test_review2_gitignore_only_in_sovittu_own_folder(export_zip, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOVITTU_HOME", str(tmp_path))
    assert main(["audit", str(export_zip), "--channels", "eng", "--dry-run"]) == 0
    assert not (tmp_path / ".gitignore").exists()


# --- findings of the third break-it review ----------------------------------------


def test_review3_lowercase_surnames_and_family_name_first(tmp_path):
    users = [
        {"id": "U80", "name": "tk", "profile": {"real_name": "Tesfaye Kebede"}},
        {"id": "U81", "name": "mg", "profile": {"real_name": "Maria García", "last_name": "García"}},
        {"id": "U82", "name": "ww", "profile": {"real_name": "Wang Wei"}},
        {"id": "U83", "name": "sl", "profile": {"real_name": "Lee, Sarah"}},
        {"id": "U84", "name": "ep", "profile": {"real_name": "Eve Price"}},
    ]
    out, blob = _prep(
        tmp_path,
        users,
        ["talk to kebede", "garcia owns it", "ask wei about it", "the price is right", "the Kebedes agreed"],
    )
    for leaked in ("talk to kebede", "garcia", "wei"):
        assert leaked not in blob.lower(), leaked
    assert "the price is right" in blob
    # a possessive without an apostrophe is rewritten as well, so nothing stops the run
    assert "kebedes" not in blob.lower() and not out.leaks.hits

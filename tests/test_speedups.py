"""The quick paths in front of the leak check and the evidence scan give what the
plain regexes and functions they stand in for give, on strings built from the
tricky parts: other scripts, letters that ignore case as ASCII ones, possessives."""

import random
import re
import unicodedata

from sovittu.pipeline import evidence as ev
from sovittu.pipeline import extract
from sovittu.pipeline.cues import may_match
from sovittu.pipeline.group import norm
from sovittu.privacy import leaks
from sovittu.privacy import pseudonyms as ps


def _plain_fold(s):
    s = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", s).casefold())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").translate(ps._PLAIN)
    return unicodedata.normalize("NFC", s).replace("’", "'").replace("ʼ", "'")


def test_fold_matches_the_plain_steps():
    rnd = random.Random(1)
    pool = [chr(i) for i in range(0x20, 0x250)] + list("̧́ıłŁøØđĐħĦßİﬁ’ʼ'ǅ①Ⅳ가힣田中‍") + ["Zoë", "ÅB"]
    for _ in range(20000):
        s = "".join(rnd.choice(pool) for _ in range(rnd.randint(0, 10)))
        assert leaks.fold(s) == _plain_fold(s), repr(s)
    for cp in range(0x110000):
        if not 0xD800 <= cp < 0xE000:
            s = "a" + chr(cp) + "B"
            assert leaks.fold(s) == _plain_fold(s), hex(cp)


def test_user_id_patterns_skip_ahead_without_changing_matches():
    old_user = re.compile(r"(?<!\w)[UW][A-Z0-9]{6,}(?!\w)")
    old_any = re.compile(r"(?<![A-Za-z0-9])[UW](?=[A-Z0-9]*\d)[A-Z0-9]{8,11}(?![A-Za-z0-9])")
    rnd = random.Random(2)
    toks = [
        "U",
        "W",
        "UABCDEF12",
        "W0123456789",
        "ab",
        "A",
        "1",
        " ",
        "_",
        "é",
        "uabcdefg",
        "U1234567",
        "UAAAAAAAA1",
        "<@",
        ">",
    ]
    for _ in range(20000):
        s = "".join(rnd.choice(toks) for _ in range(rnd.randint(0, 9)))
        assert [m.span() for m in ps._USER_ID.finditer(s)] == [m.span() for m in old_user.finditer(s)], s
        assert [m.span() for m in leaks._ANY_USER_ID.finditer(s)] == [m.span() for m in old_any.finditer(s)], s


def test_email_forms_searched_are_the_ones_the_string_has():
    whole = re.compile("|".join(leaks._EMAIL_FORMS), re.IGNORECASE)
    rnd = random.Random(3)
    toks = [
        "a",
        "B",
        " ",
        "\n",
        "_",
        "é",
        "@",
        "%40",
        ".",
        "-",
        "+",
        "'",
        "(at)",
        "[AT]",
        " at ",
        " dot ",
        "com",
        "x.y",
        " ",
        "ſ",
    ]
    for _ in range(20000):
        s = "".join(rnd.choice(toks) for _ in range(rnd.randint(0, 9)))
        pat = leaks._email_pattern(s)
        assert [m.span() for m in (pat.finditer(s) if pat else ())] == [m.span() for m in whole.finditer(s)], s


def test_names_filter_never_hides_a_match():
    rnd = random.Random(4)
    pieces = [
        "sarah",
        "lee",
        "will",
        "josé",
        "ı",
        "ſarah",
        "Kim",
        "İsmet",
        "kim",
        "o'brien",
        "o’brien",
        "김민수",
        "7even",
        "_bob",
        "ünal",
    ]
    noise = [
        "Sarah",
        "SARAH",
        "sarahs",
        "Sarah's",
        "Will",
        "kim",
        "KIM",
        "ısmet",
        "ismet",
        "Jose",
        "ſarah",
        "7even",
        "x",
        " ",
        ",",
        "_",
        "1",
        "é",
        "O'Brien",
        "obrien",
        "sarah lee",
        "田中",
        "'",
    ]
    shapes = [
        {"start": ps.NOT_AFTER_LETTER, "end": ps.NOT_BEFORE_LETTER},
        {"start": ps.NOT_AFTER_LETTER, "end": "(?:'?s)?" + ps.NOT_BEFORE_LETTER},
    ]
    matched = skipped = 0
    for _ in range(150):
        names = {rnd.choice(pieces) + rnd.choice(["", "", " lee", ".b", "-x", "2"]) for _ in range(rnd.randint(1, 6))}
        names |= {n.casefold() for n in names}
        pats = [ps.names_pattern(names, **kw) for kw in shapes] + [ps._name_pattern(names)]
        may = ps.may_hold_name(names)
        for pat in pats:
            for _ in range(40):
                s = "".join(rnd.choice(noise + list(names)) for _ in range(rnd.randint(0, 6)))
                found = bool(pat.search(s))
                assert may(s) or not found, (names, s)
                matched += found
                skipped += not may(s)
    assert matched and skipped  # the test sees both


def test_word_list_cues_match_the_patterns_they_front():
    rnd = random.Random(5)
    toks = [
        "shipped",
        "Done",
        "it's live",
        "its live",
        "REVERTED",
        "rolling back",
        "no longer using",
        "we decided",
        "Let's go with",
        "i'll",
        " ",
        "not ",
        "é",
        "ſhipped",
        "undone",
        ".",
    ]
    for pattern in (ev.DONE, ev.CONTRA, extract.CUES):
        may = may_match(pattern)
        for _ in range(5000):
            s = "".join(rnd.choice(toks) for _ in range(rnd.randint(0, 7)))
            assert may(s) or not pattern.search(s), s
    for _ in range(5000):
        s = "".join(rnd.choice(toks) for _ in range(rnd.randint(0, 7)))
        old = any(not ev.NEGATION.search(s[max(0, m.start() - 40) : m.start()]) for m in ev.DONE.finditer(s))
        assert ev._signal(ev.DONE, s) == old, s


def test_known_ids_as_whole_runs():
    ids = frozenset({"U0001ABCD", "W0002EFGH"})
    for s in ["see U0001ABCD.", "xU0001ABCD", "U0001ABCDx", "<@W0002EFGH> and U0001ABCD", "é U0001ABCD é", ""]:
        old = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(map(re.escape, ids)) + r")(?![A-Za-z0-9])")
        assert [m.span() for m in leaks._known_ids(ids).finditer(s)] == [m.span() for m in old.finditer(s)]
    assert leaks._known_ids(frozenset()) is None
    assert isinstance(leaks._known_ids(frozenset({"U1", "gh-login"})), re.Pattern)  # not plain IDs: the regex


def test_norm_is_cached_but_unchanged():
    assert norm("Databases") == "database" and norm("Databases") == "database"
    assert norm("the") is None

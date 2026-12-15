"""Replace people with keyed pseudonyms before any text reaches a model.

A pseudonym is `P-` and the first hex characters of HMAC-SHA256(key, Slack user
ID): 4 characters, 2 more for every collision among the workspace's users. The key
is 32 random bytes made on first run and kept in `.sovittu/key`; without it the
pseudonyms can't be tied back to anyone.

Message text is rewritten too, after HTML entities are decoded and the text is
NFKC-normalized (fullwidth `＠` becomes `@`):
- Slack's `<@U123>` mentions, and bare user IDs the export knows;
- every name a person goes by: real, display and first names, their normalized
  and accent-free forms, each word of the real name (split at spaces and
  hyphens, so surnames too), the full name written as one word, the handle, and
  names seen in messages' `user_profile` (guests from other workspaces, renamed
  people). Straight and curly apostrophes match each other. A name is matched as a
  whole word: no letter may touch it, while digits, `_`, `-`, `@`, `/` and other
  punctuation may. Names in scripts written without spaces (Chinese, Japanese,
  Korean, Thai and others) are matched anywhere. Names that are also common
  words, and two-letter names, are replaced only when capitalized; one-letter
  names and two-letter English words never. A name two people share becomes `P-?`.
  An account named after the organization (its email domain most accounts share)
  doesn't make the organization's name a person's; a word anyone else goes by
  stays a name;
- extra names you list in `.sovittu/names.txt` (nicknames, clients, people
  outside the workspace) become `[name]` in any case;
- email addresses, including URL-encoded ones and ones on hosts without a dot
  (`ops@intranet`), become `[email]`.
Bot names and reaction names go through the same rewriting.
"""

from __future__ import annotations

import hashlib
import hmac
import html
import os
import re
import secrets
import unicodedata
import urllib.parse
from collections.abc import Callable
from functools import cache
from pathlib import Path

from sovittu.inputs.export import ROLE_WORDS, User
from sovittu.inputs.links import WORK_LINK

KEY_BYTES = 32
AMBIGUOUS = "P-?"
EXTRA = "[name]"
# Two-letter words that are never treated as names, even capitalized.
TWO_LETTER_WORDS = frozenset(
    [
        "am",
        "an",
        "as",
        "at",
        "be",
        "by",
        "do",
        "go",
        "he",
        "hi",
        "if",
        "in",
        "is",
        "it",
        "me",
        "my",
        "no",
        "of",
        "ok",
        "on",
        "or",
        "so",
        "to",
        "up",
        "us",
        "we",
        "ai",
        "pr",
        "qa",
        "ui",
        "ux",
        "ci",
        "cd",
        "db",
        "id",
        "io",
        "os",
        "pm",
        "ip",
        "js",
        "ts",
        "vs",
        "eu",
        "uk",
        "tv",
        "hr",
        "ad",
    ]
)

# Common words that are also first names or surnames. These are replaced only when
# capitalized, so "we will ship" keeps its "will" and "the price is right" its
# "price", while "Will said" and "ask Price" lose the name. Every other name is
# replaced in any case: people write "ask nguyen".
COMMON_WORDS = frozenset(
    [
        "will",
        "may",
        "mark",
        "bill",
        "grace",
        "hope",
        "joy",
        "art",
        "rose",
        "dawn",
        "faith",
        "june",
        "april",
        "august",
        "max",
        "sky",
        "summer",
        "amber",
        "ray",
        "pat",
        "rob",
        "sue",
        "frank",
        "jack",
        "guy",
        "drew",
        "chase",
        "hunter",
        "page",
        "sage",
        "reed",
        "wade",
        "dean",
        "earl",
        "bob",
        "bud",
        "cliff",
        "gene",
        "herb",
        "lane",
        "miles",
        "ken",
        "don",
        "sam",
        "ben",
        "dan",
        "tim",
        "tom",
        "ted",
        "ron",
        "jay",
        "kay",
        "lee",
        "win",
        "case",
        "rich",
        "young",
        "long",
        "king",
        "love",
        "star",
        "rock",
        "river",
        "storm",
        "holly",
        "ivy",
        "iris",
        "lily",
        "daisy",
        "violet",
        "hazel",
        "ruby",
        "pearl",
        "crystal",
        "jewel",
        "penny",
        "autumn",
        "winter",
        "gray",
        "grey",
        "brown",
        "green",
        "white",
        "black",
        "bishop",
        "major",
        "nick",
        "bo",
        "dev",
        "admin",
        "team",
        "bot",
        "ops",
        "eng",
        "test",
        "support",
        "help",
        "info",
        "price",
        "hall",
        "park",
        "cook",
        "bell",
        "wood",
        "hill",
        "stone",
        "baker",
        "miller",
        "banks",
        "barnes",
        "bird",
        "booth",
        "bush",
        "butler",
        "carter",
        "church",
        "clay",
        "cole",
        "cross",
        "dale",
        "day",
        "fair",
        "field",
        "fields",
        "fisher",
        "ford",
        "fox",
        "frost",
        "glass",
        "gold",
        "good",
        "grant",
        "hand",
        "hart",
        "hay",
        "hicks",
        "holt",
        "house",
        "hunt",
        "keen",
        "kemp",
        "key",
        "knight",
        "lake",
        "lamb",
        "law",
        "lord",
        "mann",
        "marsh",
        "mason",
        "mills",
        "moon",
        "moss",
        "nash",
        "north",
        "oak",
        "palmer",
        "parker",
        "pierce",
        "pike",
        "pool",
        "porter",
        "post",
        "power",
        "powers",
        "rice",
        "ridge",
        "rivers",
        "road",
        "rush",
        "salt",
        "sands",
        "sharp",
        "short",
        "silver",
        "small",
        "snow",
        "spring",
        "strong",
        "summers",
        "swan",
        "sweet",
        "temple",
        "tower",
        "turner",
        "wall",
        "walls",
        "ward",
        "warren",
        "way",
        "well",
        "wells",
        "west",
        "wild",
        "wise",
        "wolf",
        "woods",
        "best",
        "brand",
        "brook",
        "burns",
        "cash",
        "dove",
        "duke",
        "fry",
        "gates",
        "golden",
        "hardy",
        "light",
        "little",
        "lock",
        "pace",
        "pope",
        "reader",
        "savage",
        "seal",
        "shepherd",
        "steel",
        "street",
        "stout",
        "swift",
        "tanner",
    ]
)

# A host whose last label has a letter: "163.com" and "intranet" are hosts, while
# "react@18.2.0" and "node@20" are versions.
_HOST = r"(?:[\w-]+\.)*[\w-]*[^\W\d_][\w-]*"
_EMAIL = re.compile(r"[\w.+'-]+(?:@|%40)" + _HOST, re.IGNORECASE)
# `(?<!\w)` is checked after the first letter, so the search can skip ahead to a U or W.
_USER_ID = re.compile(r"[UW](?<!\w[UW])[A-Z0-9]{6,}(?!\w)")
_TOKEN_SPLIT = re.compile(r"[\s_\-.]+")
_SLACK_LINK = re.compile(r"<([^<>]+)>")
# Lookarounds for "no letter touches this": [^\W\d_] is a letter in any script.
NOT_AFTER_LETTER = r"(?<![^\W\d_])"
NOT_BEFORE_LETTER = r"(?![^\W\d_])"
# Scripts written without spaces between words: a name there has no boundary.
_NO_SPACES = re.compile(
    "[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uf900-\ufaff]"
)
_APOSTROPHES = "'\u2019\u02bc"
# Where a display name stops being a name: "Sarah | Platform", "Mark - OOO", "Li (she/her)".
_DISPLAY_SUFFIX = re.compile(r"\s+[-\u2013\u2014|/(\[]|[|(\[]")


def load_key(home: Path) -> bytes:
    """The pseudonym key in home/key, made with owner-only permissions if missing."""
    path = home / "key"
    if path.exists():
        key = path.read_bytes()
        if len(key) != KEY_BYTES:
            raise KeyFileError(f"{path} is not a Sovittu key; delete it with `sovittu clean --all` to start over")
        return key
    if not home.exists():
        home.mkdir(parents=True)
        os.chmod(home, 0o700)
    key = secrets.token_bytes(KEY_BYTES)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key)
    return key


class KeyFileError(ValueError):
    pass


class NamesFileError(ValueError):
    pass


def load_extra_names(home: Path) -> list[str]:
    """Names from home/names.txt: one per line; a line starting with `#` is a comment."""
    path = home / "names.txt"
    if not path.exists():
        return []
    try:
        text = path.read_text(encoding="utf-8-sig")  # a BOM must not become part of the first name
    except UnicodeDecodeError as e:
        raise NamesFileError(f"{path} isn't UTF-8 text; save it as UTF-8 and run again") from e
    lines = (ln.strip() for ln in text.splitlines())
    return [ln for ln in lines if ln and not ln.startswith("#")]


class Pseudonymizer:
    def __init__(
        self,
        key: bytes,
        users: dict[str, User],
        *,
        aliases: dict[str, set[str]] | None = None,
        extra_ids=(),
        extra_names=(),
        handles: dict[str, set[str]] | None = None,
        org_words=frozenset(),
        org_evidence=frozenset(),
        org_name: str = "",
    ):
        """aliases: more names per user ID (from messages' user_profile). extra_ids:
        user IDs seen in the export but missing from users.json, so they get stable
        pseudonyms under the same collision rule. extra_names: more names to replace
        with `[name]`, whatever their case. handles: more handles per user ID
        (GitHub logins), replaced whole like Slack handles, never split. org_words:
        words naming the organization (see `export.org_words`): not names when only
        accounts named after the organization go by them. org_evidence: accounts
        whose address says they are the organization's (`admin@`). org_name: the
        name you gave with `--name`: its words that are also the email domain's say an
        account named after them is the organization's ("Kim's team" says nothing)."""
        self._key = key
        self._users = users
        self._ids = _unique_pseudonyms(key, set(users) | set(aliases or ()) | set(extra_ids) | set(handles or ()))
        # Accounts named after the organization, whose names aren't treated as a person's.
        self.org_accounts: set[str] = set()
        declared = frozenset(
            k
            for w in re.split(r"[^\w]+", org_name)
            for k in {_key(w), _key(_strip_accents(w))}
            if len(k) >= 3 and k.isalpha()
        )
        self._names_map, spellings = _names_to_pseudonyms(
            users,
            aliases or {},
            self._ids,
            handles or {},
            frozenset(map(_key, org_words)),
            self.org_accounts,
            set(org_evidence),
            declared & {k for w in org_words for k in (_key(w), _key(_strip_accents(w)))},
        )
        self._forced: set[str] = set()
        for name in extra_names:
            name = unicodedata.normalize("NFKC", name).strip()
            for form in {f for n in (name, _strip_accents(name)) for f in _apostrophe_forms(n)}:
                k = _key(form)
                if len(k) < 2:
                    continue
                spellings.update({k, form})
                self._forced.add(k)
                self._names_map.setdefault(k, EXTRA)
        self.spellings = frozenset(spellings)
        self._names = _name_pattern(spellings)
        self._may_hold_name = may_hold_name(spellings)

    def of(self, user_id: str) -> str:
        """The pseudonym of a user ID, including IDs missing from users.json."""
        if user_id not in self._ids:
            # An ID first met inside message text. Same width rule, widening only
            # this one so pseudonyms already written stay unchanged.
            d, width = _digest(self._key, user_id), 4
            taken = set(self._ids.values())
            while "P-" + d[:width] in taken:
                width += 2
            self._ids[user_id] = "P-" + d[:width]
        return self._ids[user_id]

    @property
    def known_ids(self) -> frozenset[str]:
        return frozenset(self._ids)

    def kept_lowercase(self, word: str) -> bool:
        """True for a name the rules leave alone: a common word or a two-letter
        name, written lowercase."""
        key = _key(word)
        return key not in self._forced and (key in COMMON_WORDS or len(key) <= 2) and word[:1].islower()

    @property
    def people(self) -> int:
        return sum(1 for u in self._users.values() if not u.is_bot)

    def text(self, raw: str) -> str:
        """Slack markup → plain text with every person replaced."""
        # Entities can spell letters NFKC rewrites (`&#xFF33;` is a full-width S): decode
        # them, then normalise again, so the name rewrite below sees plain letters.
        out = unicodedata.normalize("NFKC", _unescape(unicodedata.normalize("NFKC", raw)))
        # Each rewrite is skipped when the text lacks the characters it needs.
        if "<" in out:
            out = _SLACK_LINK.sub(self._link, out)
        if "://" in out:
            out = _BARE_URL.sub(lambda m: trim_url(m[0]), out)
        if "@" in out or "%40" in out:
            out = _EMAIL.sub("[email]", out)
        out = _USER_ID.sub(lambda m: self._ids.get(m[0], m[0]), out)
        if self._names is not None and self._may_hold_name(out):
            out = self._names.sub(self._name, out)
        return out

    def label(self, raw: str) -> str:
        """A short label such as a reaction name (`sarah_lee_face`): each word that
        is a name is replaced."""
        words = _TOKEN_SPLIT.split(raw)
        if any(self._names_map.get(_key(w)) for w in words if w):
            return "-".join(self._names_map.get(_key(w), w) for w in words if w)
        return self.text(raw)

    def readable(self, raw: str) -> str:
        """Slack markup → plain text with real names, for the private report only.
        Never sent to a model."""
        out = _unescape(unicodedata.normalize("NFC", raw))
        return _SLACK_LINK.sub(lambda m: self._link(m, real=True), out)

    def directory(self) -> dict[str, str]:
        """pseudonym → name, for showing names back in the private report."""
        out = {}
        for uid, pid in self._ids.items():
            u = self._users.get(uid)
            out[pid] = (u and (u.real_name or u.display_name or u.handle)) or uid
        return out

    def _link(self, m: re.Match, real: bool = False) -> str:
        body = m[1]
        target, _, label = body.partition("|")
        if target.startswith("@"):  # <@U123> or <@U123|name>
            if real:
                u = self._users.get(target[1:])
                return "@" + ((u and (u.real_name or u.display_name or u.handle)) or label or target[1:])
            return "@" + self.of(target[1:])
        if target.startswith("#"):  # <#C123|general>
            return "#" + (label or target[1:])
        if target.startswith("!subteam^"):  # <!subteam^S123|@eng>
            return label or "@group"
        if target.startswith("!"):  # <!here>, <!channel>, <!date^...|fallback>
            return label or "@" + target[1:].split("^")[0]
        if target.startswith("mailto:"):
            return label or target[7:] if real else "[email]"
        if "://" not in target:  # not markup: text that held < and > of its own
            return m[0]
        # A URL. The label is dropped when it repeats the URL.
        if not real:
            target = trim_url(target)
        return target if not label or label == target else f"{label} ({target})"

    def _name(self, m: re.Match) -> str:
        word = m[0]
        key = _key(word)
        pid = self._names_map.get(key)
        if pid is None:  # a possessive: "Sarahs", "Sarah's"
            stem = re.sub(r"'?s$", "", word, flags=re.IGNORECASE)
            pid = self._names_map.get(_key(stem)) if stem != word else None
            if pid is None or self.kept_lowercase(stem):
                return word
            return f"{pid}'s"
        if self.kept_lowercase(word):
            return word
        return pid


_BARE_URL = re.compile(r"(?<![\w(])https?://[^\s<>()\"']+")


def trim_url(url: str) -> str:
    """What a model may see of a link: pull request and issue links whole (they're
    evidence), anything else as scheme, host and path only. Query strings carry
    emails, user IDs, meeting passwords and calendar IDs."""

    if WORK_LINK.match(url):
        return url
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:  # malformed, e.g. a stray "[" in the host: cut it the same way by hand
        head = re.split(r"[?#]", url, maxsplit=1)[0]
        scheme, sep, rest = head.partition("://")
        host, slash, path = rest.partition("/")
        return f"{scheme}{sep}{host.rsplit('@', 1)[-1]}{slash}{path}" if sep else head
    if not parts.scheme or not parts.netloc:
        return url
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc.rsplit("@", 1)[-1], parts.path, "", ""))


def _key(name: str) -> str:
    return unicodedata.normalize("NFKC", name).strip().casefold()


def _unescape(s: str) -> str:
    """HTML entities, decoded until stable: `&amp;#64;` is an `@` too."""
    for _ in range(3):
        out = html.unescape(s)
        if out == s:
            break
        s = out
    return s


def _apostrophe_forms(name: str) -> set[str]:
    if not any(a in name for a in _APOSTROPHES):
        return {name}
    return {re.sub(f"[{_APOSTROPHES}]", a, name) for a in _APOSTROPHES}


# Letters that don't decompose into a base letter and an accent, but are typed as one.
_PLAIN = str.maketrans("ıłŁøØđĐħĦ", "ilLoOdDhH")


def _strip_accents(name: str) -> str:
    return unicodedata.normalize(
        "NFC", "".join(c for c in unicodedata.normalize("NFD", name) if unicodedata.category(c) != "Mn")
    ).translate(_PLAIN)


def _digest(key: bytes, user_id: str) -> str:
    return hmac.new(key, user_id.encode(), hashlib.sha256).hexdigest()


def _unique_pseudonyms(key: bytes, user_ids) -> dict[str, str]:
    digests = {uid: _digest(key, uid) for uid in user_ids}
    width = dict.fromkeys(digests, 4)
    while True:
        seen: dict[str, list[str]] = {}
        for uid, d in digests.items():
            seen.setdefault(d[: width[uid]], []).append(uid)
        clashes = [uids for uids in seen.values() if len(uids) > 1]
        if not clashes:
            return {uid: "P-" + d[: width[uid]] for uid, d in digests.items()}
        for uids in clashes:
            for uid in uids:
                width[uid] += 2


def _display(name: str) -> str:
    return _DISPLAY_SUFFIX.split(name, 1)[0].strip()


# Slack's stand-in for an account it no longer names (deleted, or gone from a shared
# channel). Its words are no one's name, so they aren't searched for: "users" stays.
PLACEHOLDER_NAMES = frozenset({"deactivated user"})


def _user_names(u: User) -> set[str]:
    if " ".join(f"{u.first_name} {u.last_name}".split()).casefold() in PLACEHOLDER_NAMES or (
        u.real_name.strip().casefold() in PLACEHOLDER_NAMES
    ):
        return {u.handle} if u.handle else set()
    names = {
        u.real_name,
        u.real_name_normalized,
        _display(u.display_name),
        _display(u.display_name_normalized),
        u.first_name,
        u.last_name,
        u.handle,
    }
    for full in (u.real_name, u.real_name_normalized, _display(u.display_name)):
        names |= _name_words(full)
    return names


def _name_words(full: str) -> set[str]:
    """Each word of a name (split at spaces, commas and hyphens), the name as one
    word and, for names in scripts without spaces, its likely given name and
    family name."""
    words = [w.strip(".,()") for w in re.split(r"[\s,\-\u2010\u2013]+", full) if w.strip(".,()")]
    out = set(words)
    if len(words) > 1:
        out.add("".join(words))  # "sarahlee", as in reaction names and handles
    if len(words) == 1 and _NO_SPACES.search(words[0]) and len(words[0]) in (3, 4):
        # 김민수, 田中太郎: colleagues go by the given name (the last two characters);
        # a four-character name also has a two-character family name.
        w = words[0]
        out.add(w[-2:])
        if len(w) == 4:
            out.add(w[:2])
    return out


def _names_to_pseudonyms(
    users: dict[str, User],
    aliases: dict[str, set[str]],
    ids: dict[str, str],
    handles: dict[str, set[str]] | None = None,
    org_words: frozenset[str] = frozenset(),
    org_accounts: set[str] | None = None,
    evidence: set[str] = frozenset(),
    declared: frozenset[str] = frozenset(),
) -> tuple[dict[str, str], set[str]]:
    """casefolded name → pseudonym (AMBIGUOUS when two people share it), and every
    spelling to search for: NFKC as written, and casefolded ("Gaßner", "gassner")."""
    out: dict[str, str] = {}
    spellings: set[str] = set()
    org_accounts = org_accounts if org_accounts is not None else set()
    people = {uid: _user_names(u) for uid, u in users.items() if not u.is_bot}
    for uid, extra in aliases.items():
        if uid in users and users[uid].is_bot:
            continue
        people.setdefault(uid, set()).update(_display(n) for n in extra)
        for full in extra:
            people[uid] |= _name_words(_display(full))
    for uid, logins in (handles or {}).items():
        if not (uid in users and users[uid].is_bot):
            people.setdefault(uid, set()).update(logins)
    exempt, accounts = _org_only_words(people, org_words, evidence, declared)
    org_accounts.update(accounts)
    for uid, names in people.items():
        names = names | {_strip_accents(n) for n in names}  # "José" is often typed "Jose"
        names = {f for n in names for f in _apostrophe_forms(n)}
        for name in names:
            key = _key(name)
            if len(key) < 2 or key in TWO_LETTER_WORDS or key in exempt:
                continue
            spellings.add(key)
            spellings.add(unicodedata.normalize("NFKC", name).strip())
            if key in out and out[key] != ids[uid]:
                out[key] = AMBIGUOUS
            else:
                out[key] = ids[uid]
    return out, spellings


def _single_words(names: set[str]) -> set[str]:
    return {k for n in names for k in {_key(n), _key(_strip_accents(n))} if len(k) >= 2 and " " not in k}


def _org_only_words(
    people: dict[str, set[str]], org_words: frozenset[str], evidence: set[str], declared: frozenset[str]
) -> tuple[frozenset[str], set[str]]:
    """The organization's words that only accounts named after it go by, and those
    accounts. An account is the organization's own when every word of its names is
    the organization's or a role, and something says so beyond its name: a role word
    in it ("Acme Support", `acme-ops`), an address like `admin@` (`evidence`), or a
    word of both your `--name` and the email domain (`declared`). An account named only "Ada" at
    ada.com could be Ada, so without that it is a person. A word any person goes by
    stays a name: a person beats the organization, so "Harvey" at harvey.ai is still
    replaced."""
    if not org_words:
        return frozenset(), set()
    org = org_words | {_key(_strip_accents(w)) for w in org_words}
    own = org | ROLE_WORDS

    def parts(word: str) -> list[str]:  # "acme-support" → acme, support; "acmesupport" too
        out = []
        for piece in filter(None, re.split(r"[-_.]+", word)):
            if piece in own:
                out.append(piece)
                continue
            cut = next((i for i in range(2, len(piece) - 1) if piece[:i] in own and piece[i:] in own), None)
            if cut is None:
                return []
            out += [piece[:cut], piece[cut:]]
        return out

    taken: set[str] = set()
    accounts = set()
    for uid, names in people.items():
        mine = _single_words(names)
        split = [parts(w) for w in mine]
        words = {x for ps in split for x in ps}
        ours = bool(mine & org) and all(split)
        backed = bool(words & ROLE_WORDS) or uid in evidence or (bool(words & org) and words & org <= declared)
        if ours and backed:
            accounts.add(uid)
        else:  # a person, not the organization's own account
            taken |= mine
    exempt = frozenset(org - taken)
    return exempt, {uid for uid in accounts if _single_words(people[uid]) & exempt}


def possessive_names(spellings) -> set[str]:
    """Names long and rare enough that a trailing "s" or "'s" is still the name
    ("Sarahs", "the Nguyens"): three letters or more and not a common word."""
    return {n for n in spellings if len(n) >= 3 and n.casefold() not in COMMON_WORDS}


def _name_pattern(spellings: set[str]) -> re.Pattern | None:
    """Whole words: no other letter may touch the name, so "sarah_lee" and "sarah2"
    are left alone; a possessive "s" or "'s" is part of it for possessive_names.
    Names in scripts without spaces match anywhere."""
    plain = names_pattern(spellings, start=NOT_AFTER_LETTER, end=NOT_BEFORE_LETTER)
    owned = names_pattern(possessive_names(spellings), start=NOT_AFTER_LETTER, end="(?:'?s)" + NOT_BEFORE_LETTER)
    if plain is None or owned is None:
        return plain or owned
    return re.compile(f"{owned.pattern}|{plain.pattern}", re.IGNORECASE)


def names_pattern(names, *, start: str, end: str) -> re.Pattern | None:
    """One case-insensitive regex for many names, built as a trie so a year of text
    is scanned once rather than once per name. The longest name wins ("Sarah Lee"
    over "Sarah"). `start` and `end` are lookarounds around names in scripts that
    use spaces."""
    bounded = {n for n in names if n and not _NO_SPACES.search(n)}
    anywhere = {n for n in names if n and _NO_SPACES.search(n)}
    parts = []
    if bounded:
        parts.append(f"{start}{_trie(bounded)}{end}")
    if anywhere:
        parts.append(_trie(anywhere))
    return re.compile("|".join(parts), re.IGNORECASE) if parts else None


_LOWERCASE = frozenset("abcdefghijklmnopqrstuvwxyz")
_ASCII_WORD = re.compile(r"[a-z]+")


@cache
def _ascii_matches(c: str) -> frozenset[str]:
    """The lowercase ASCII characters that character `c` of a name matches in
    `names_pattern`, as IGNORECASE reads it: "i" for "ı" and "İ", "s" for "ſ"."""
    low = c.lower()
    rx = re.compile(re.escape(low if len(low) == 1 else c), re.IGNORECASE)
    return frozenset(a.lower() for a in map(chr, range(128)) if rx.fullmatch(a))


def may_hold_name(names) -> Callable[[str], bool]:
    """A cheap test for `names_pattern(names, ...)`, which it must never fail:
    False means no name can match the string, so the pattern needn't be run.

    A name starts at the start of a run of letters, so it can match ASCII text only
    when a run of letters in it is the name's leading letters (the whole run, since
    the name goes on with something that is not a letter, or ends and is followed by
    no letter or by a possessive "s"). A name that doesn't start with letters is
    looked for as it is, anywhere. Text with other characters is not told apart:
    always True."""
    starts: set[str] = set()
    loose: list[str] = []
    for name in names:
        if not name:
            continue
        options = [_ascii_matches(c) for c in name]
        if not all(options):  # has a character no ASCII text has
            continue
        runs = [""]
        for o in options:
            if o <= _LOWERCASE and len(runs) <= 64:
                runs = [r + c for r in runs for c in o]
            elif o.isdisjoint(_LOWERCASE):
                break
            else:  # letters and others, or too many spellings: don't try
                runs = [""]
                break
        if runs[0]:
            starts.update(runs)
            starts.update(r + "s" for r in runs)
        else:
            loose.append(name)
    anywhere = re.compile("|".join(map(re.escape, loose)), re.IGNORECASE) if loose else None

    def may(s: str) -> bool:
        return (
            not s.isascii()
            or not starts.isdisjoint(_ASCII_WORD.findall(s.lower()))
            or (anywhere is not None and anywhere.search(s) is not None)
        )

    return may


def _trie(words: set[str]) -> str:
    root: dict = {}
    for w in words:
        node = root
        for c in w:
            # Merge case per character, so "Sarah" and "sarah.b" share a branch and
            # the longest still wins. A character whose lowercase is longer ("İ")
            # stays as it is; IGNORECASE matches its case.
            low = c.lower()
            node = node.setdefault(low if len(low) == 1 else c, {})
        node[""] = {}
    return _trie_regex(root)


def _trie_regex(node: dict) -> str:
    ends = "" in node
    branches = [re.escape(c) + _trie_regex(child) for c, child in sorted(node.items()) if c]
    if not branches:
        return ""
    body = branches[0] if len(branches) == 1 else "(?:" + "|".join(branches) + ")"
    if ends:  # a name ends here, but a longer one may go on: try the longer first
        return "(?:" + body + ")?" if len(branches) == 1 else body + "?"
    return body

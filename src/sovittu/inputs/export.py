"""Read a standard Slack workspace export without unpacking it.

An export is a zip holding `channels.json`, `users.json` and one folder per
channel with one JSON file per day (`general/2026-03-04.json`). Private channels
(`groups.json`), DMs (`dms.json`) and group DMs (`mpims.json`) appear only in some
plans' exports. DMs and group DMs are never read: they are not offered as channels
and their folders are not opened, including group DMs that older exports list in
`groups.json`. Private channels are read only when chosen by name.

Some tools re-zip an export inside a top-level folder; the root is wherever
`channels.json` sits.
"""

from __future__ import annotations

import json
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import PurePosixPath

DAY_FILE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})\.json$")

# Housekeeping messages that carry no conversation.
SKIPPED_SUBTYPES = frozenset(
    {
        "channel_join",
        "channel_leave",
        "channel_topic",
        "channel_purpose",
        "channel_name",
        "channel_archive",
        "channel_unarchive",
        "channel_convert_to_private",
        "channel_convert_to_public",
        "group_join",
        "group_leave",
        "group_topic",
        "group_purpose",
        "group_name",
        "group_archive",
        "group_unarchive",
        "pinned_item",
        "unpinned_item",
        "reminder_add",
        "tombstone",
    }
)

MAX_MEMBER_BYTES = 64 * 1024 * 1024  # one day of one channel; far above any real file


class ExportError(Exception):
    """The file is not a Slack export Sovittu can read, or a request on it is invalid."""


@dataclass(frozen=True)
class Channel:
    id: str
    name: str
    private: bool
    archived: bool


@dataclass(frozen=True)
class User:
    id: str
    handle: str
    real_name: str
    display_name: str
    first_name: str
    is_bot: bool
    last_name: str = ""
    real_name_normalized: str = ""
    display_name_normalized: str = ""


@dataclass(frozen=True)
class Reaction:
    name: str
    count: int


@dataclass
class Message:
    channel_id: str
    ts: str
    user_id: str  # "" for messages with no author (some bot and integration posts)
    text: str
    thread_ts: str  # "" when the message is not part of a thread
    is_bot: bool
    bot_name: str
    reactions: list[Reaction] = field(default_factory=list)
    images: list[str] = field(default_factory=list)  # Slack file IDs of attached images
    subject: str = ""  # a GitHub reply's item ("Pull request #12: title"), from sovittu fetch

    @property
    def time(self) -> datetime:
        return ts_time(self.ts)

    @property
    def is_reply(self) -> bool:
        return bool(self.thread_ts) and self.thread_ts != self.ts


def ts_time(ts: str) -> datetime:
    return datetime.fromtimestamp(float(ts), tz=timezone.utc)


# Free mail providers: a domain many people share there says nothing about their organization.
PUBLIC_MAIL = frozenset(
    [
        "gmail",
        "googlemail",
        "outlook",
        "hotmail",
        "live",
        "msn",
        "yahoo",
        "ymail",
        "icloud",
        "me",
        "mac",
        "aol",
        "proton",
        "protonmail",
        "pm",
        "gmx",
        "web",
        "mail",
        "yandex",
        "zoho",
        "fastmail",
        "hey",
        "qq",
        "163",
        "126",
        "naver",
    ]
)
# Words often in an organization's name or domain that are no one's name either way.
_ORG_FILLER = frozenset(
    [
        "inc",
        "llc",
        "ltd",
        "gmbh",
        "corp",
        "company",
        "group",
        "labs",
        "lab",
        "hq",
        "app",
        "apps",
        "dev",
        "team",
        "tech",
        "the",
        "official",
    ]
)
# Words that, beside the organization's name, show an account is the organization's
# own ("Acme Support", `acme-ops`, `admin@`), not a person's. Words that are also
# common given names or surnames (Dev, Main, Sales…) are left out.
ROLE_WORDS = frozenset(
    [
        "admin",
        "admins",
        "support",
        "team",
        "research",
        "design",
        "engineering",
        "ops",
        "operations",
        "info",
        "hello",
        "devops",
        "bot",
        "bots",
        "hr",
        "people",
        "marketing",
        "platform",
        "product",
        "products",
        "finance",
        "legal",
        "security",
        "office",
        "billing",
        "accounts",
        "account",
        "notifications",
        "notify",
        "noreply",
        "ci",
        "test",
        "testing",
        "qa",
        "data",
        "infra",
        "mobile",
        "web",
        "app",
        "apps",
        "cloud",
        "labs",
        "lab",
        "studio",
        "official",
        "community",
        "help",
        "contact",
        "jobs",
        "careers",
        "news",
        "service",
        "services",
        "system",
        "systems",
        "shared",
        "workspace",
        "org",
        "core",
        "internal",
        "external",
    ]
)
_SECOND_LEVEL = frozenset({"co", "com", "org", "net", "ac", "gov", "edu", "ne", "or"})


def org_words(emails) -> frozenset[str]:
    """Words naming the organization: those of the email domain most accounts use
    (free mail providers aside), when it is at least a quarter of the distinct
    addresses and two or more of them. Guests', clients' and ISP domains are a
    minority; only the organization's own is shared that widely. The pseudonymizer
    still replaces these words in anyone's name but an account named after the
    organization (see `Pseudonymizer`)."""
    addresses = {e.strip().casefold() for e in emails if "@" in e}
    domains: dict[str, int] = {}
    for e in addresses:
        labels = e.rsplit("@", 1)[1].strip(".").split(".")
        if len(labels) > 1:
            labels = labels[:-1]  # the top-level domain
        if len(labels) > 1 and labels[-1] in _SECOND_LEVEL:
            labels = labels[:-1]  # acme.co.uk
        domains[labels[-1]] = domains.get(labels[-1], 0) + 1
    shared = [(n, d) for d, n in domains.items() if d not in PUBLIC_MAIL]
    if not shared:
        return frozenset()
    n, top = max(shared)
    if n < 2 or n * 4 < len(addresses):
        return frozenset()
    words = re.split(r"[-_]+", top)
    return frozenset(w for w in words if len(w) >= 3 and w.isalpha() and w not in _ORG_FILLER)


class SlackExport:
    """An open export. Use as a context manager, or call close()."""

    def __init__(self, path: str):
        try:
            self._zip = zipfile.ZipFile(path)
        except (OSError, zipfile.BadZipFile) as e:
            raise ExportError(f"{path}: not a readable zip file ({e})") from e
        self._root = self._find_root()
        self.users = self._read_users()
        self.channels = self._read_channels()
        # What `sovittu fetch` wrote this zip from ({"since", "until"}), or None for a Slack export.
        try:
            about = self._json("sovittu.json", None)
        except ExportError:  # unreadable: treat it as a plain export, never refuse a good zip over it
            about = None
        self.fetched: dict | None = (
            about if isinstance(about, dict) and about.get("written_by") == "sovittu fetch" else None
        )
        # Filled as messages are read: names from each message's user_profile, and
        # authors missing from users.json.
        self.aliases: dict[str, set[str]] = {}
        self.unknown_authors: set[str] = set()
        # GitHub logins of Slack members (`sovittu fetch` matched them by name):
        # replaced whole, as handles are, never split at hyphens.
        self.handles: dict[str, set[str]] = {}
        for uid, logins in (
            (self._json("sovittu-handles.json", {}) or {}).items()
            if isinstance(self._json("sovittu-handles.json", {}), dict)
            else ()
        ):
            if isinstance(uid, str) and isinstance(logins, list):
                self.handles[uid] = {x for x in logins if isinstance(x, str) and x}
        self.org_words = org_words(self._emails())
        # Accounts whose address says they are the organization's own: admin@, support@.
        # Not acme@: Ada at ada.com may well be ada@ada.com.
        self.org_evidence: set[str] = {
            uid
            for uid, e in self._emails_by_user().items()
            if (local := [w for w in re.split(r"[-_.+]+", e.split("@", 1)[0].casefold()) if w])
            and all(w in ROLE_WORDS for w in local)
        }

    def __enter__(self) -> SlackExport:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        self._zip.close()

    def _find_root(self) -> PurePosixPath:
        roots = [
            PurePosixPath(n).parent
            for n in self._zip.namelist()
            if PurePosixPath(n).name == "channels.json" and "__MACOSX" not in n
        ]
        if not roots:
            raise ExportError("no channels.json in the zip: is this a Slack workspace export?")
        depth = min(len(p.parts) for p in roots)
        top = [p for p in roots if len(p.parts) == depth]
        if len(top) > 1:
            raise ExportError(
                "the zip holds more than one export ("
                + ", ".join(sorted(map(str, top)))
                + "); give Sovittu one export at a time"
            )
        return top[0]

    def has_image(self, file_id: str) -> bool:
        if not file_id.replace("_", "").isalnum():
            return False
        try:
            self._zip.getinfo(self._member("files", file_id))
            return True
        except KeyError:
            return False

    def image(self, file_id: str, max_bytes: int = 10 << 20) -> bytes | None:
        """An image `sovittu fetch --images` stored in the zip, or None."""
        if not file_id.replace("_", "").isalnum():
            return None
        try:
            info = self._zip.getinfo(self._member("files", file_id))
        except KeyError:
            return None
        if info.file_size > max_bytes:
            return None
        try:
            return self._zip.read(info)
        except (OSError, zipfile.BadZipFile, ValueError):
            return None

    def _member(self, *parts: str) -> str:
        return str(self._root.joinpath(*parts))

    def _json(self, name: str, default):
        member = self._member(name)
        try:
            self._zip.getinfo(member)
        except KeyError:
            return default
        return self._load(member)

    def _load(self, member: str):
        info = self._zip.getinfo(member)
        if info.file_size > MAX_MEMBER_BYTES:
            raise ExportError(f"{member}: {info.file_size:,} bytes is too large for one export file")
        try:
            return json.loads(self._zip.read(member))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            raise ExportError(f"{member}: not valid JSON ({e})") from e
        except (zipfile.BadZipFile, OSError) as e:
            raise ExportError(f"{member}: can't be read from the zip ({e})") from e

    def _read_channels(self) -> dict[str, Channel]:
        conversations = set()  # DMs and group DMs, by ID and by name
        for name in ("dms.json", "mpims.json"):
            for c in _list(self._json(name, [])):
                if isinstance(c, dict):
                    conversations.update(str(c[k]) for k in ("id", "name") if c.get(k))
        out: dict[str, Channel] = {}
        for private, name in ((False, "channels.json"), (True, "groups.json")):
            for c in _list(self._json(name, [])):
                if not isinstance(c, dict) or not isinstance(c.get("id"), str) or not isinstance(c.get("name"), str):
                    continue
                if (
                    c.get("is_mpim")
                    or c.get("is_im")
                    or c["name"].startswith("mpdm-")
                    or c["id"] in conversations
                    or c["name"] in conversations
                ):
                    continue
                out[c["name"]] = Channel(
                    id=c["id"], name=c["name"], private=private, archived=bool(c.get("is_archived"))
                )
        return out

    def _read_users(self) -> dict[str, User]:
        out: dict[str, User] = {}
        for u in _list(self._json("users.json", [])):
            if not isinstance(u, dict) or not isinstance(u.get("id"), str):
                continue
            p = u.get("profile") if isinstance(u.get("profile"), dict) else {}
            out[u["id"]] = User(
                id=u["id"],
                handle=_str(u.get("name")),
                real_name=_str(p.get("real_name")) or _str(u.get("real_name")),
                display_name=_str(p.get("display_name")),
                first_name=_str(p.get("first_name")),
                last_name=_str(p.get("last_name")),
                real_name_normalized=_str(p.get("real_name_normalized")),
                display_name_normalized=_str(p.get("display_name_normalized")),
                is_bot=bool(u.get("is_bot")) or u["id"] == "USLACKBOT",
            )
        return out

    def _emails_by_user(self) -> dict[str, str]:
        out = {}
        for u in _list(self._json("users.json", [])):
            p = u.get("profile") if isinstance(u, dict) and isinstance(u.get("profile"), dict) else {}
            if isinstance(p.get("email"), str) and isinstance(u.get("id"), str):
                out[u["id"]] = p["email"]
        return out

    def _emails(self) -> list[str]:
        return list(self._emails_by_user().values())

    def day_files(self, channel: Channel) -> list[tuple[date, str]]:
        """The channel's day files, oldest first."""
        prefix = self._member(channel.name) + "/"
        out = []
        for n in self._zip.namelist():
            if not n.startswith(prefix) or "/" in n[len(prefix) :]:
                continue
            m = DAY_FILE.match(n[len(prefix) :])
            if m:
                out.append((date(int(m[1]), int(m[2]), int(m[3])), n))
        return sorted(out)

    def messages(self, channel: Channel, since: date, until: date) -> list[Message]:
        """The channel's messages posted on days since..until (inclusive, UTC), in time order.

        A day file's name need not match the UTC date of every message in it, so
        files one day either side are read and each message is kept by its own
        timestamp.
        """
        lo = datetime.combine(since, datetime.min.time(), tzinfo=timezone.utc)
        hi = datetime.combine(until + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
        out: list[Message] = []
        for day, member in self.day_files(channel):
            if day < since - timedelta(days=1) or day > until + timedelta(days=1):
                continue
            for m in _list(self._load(member)):
                msg = self._message(channel, m)
                if msg and lo <= msg.time < hi:
                    out.append(msg)
        out.sort(key=lambda m: float(m.ts))
        return _dedupe(out)

    def _message(self, channel: Channel, m) -> Message | None:
        if not isinstance(m, dict) or m.get("type", "message") != "message" or not m.get("ts"):
            return None
        if m.get("subtype") in SKIPPED_SUBTYPES:
            return None
        try:
            t = float(m["ts"])
        except (TypeError, ValueError):
            return None
        if not 0 <= t < 1e11:  # also rules out nan and inf
            return None
        text = _str(m.get("text"))
        # Apps (GitHub's "PR merged", CI) often post only an attachment.
        for att in _list(m.get("attachments")):
            if isinstance(att, dict):
                bits = [_str(att.get(k)).strip() for k in ("pretext", "title", "text")]
                bits = [b for b in bits if b and b not in text] or (
                    [_str(att.get("fallback")).strip()] if _str(att.get("fallback")).strip() not in text else []
                )
                text = " ".join(x for x in [text.strip(), *bits] if x)
        # Attachments become a note in the text ("[image: login error.png]"): a
        # screenshot is often the request itself. The file is never read or sent.
        files = [f for f in _list(m.get("files")) if isinstance(f, dict)]
        notes = [_file_note(f) for f in files]
        images = [
            _str(f.get("id")) for f in files if _str(f.get("mimetype")).startswith("image/") and _str(f.get("id"))
        ]
        text = " ".join(x for x in [text.strip(), *notes] if x)
        if not text:
            return None
        user_id = _str(m.get("user"))
        user = self.users.get(user_id)
        is_bot = bool(m.get("bot_id")) or m.get("subtype") == "bot_message" or bool(user and user.is_bot)
        bot_profile = m.get("bot_profile") if isinstance(m.get("bot_profile"), dict) else {}
        bot_name = (_str(m.get("username")) or _str(bot_profile.get("name"))) if is_bot else ""
        if user_id and not is_bot:
            if user is None:
                self.unknown_authors.add(user_id)
            profile = m.get("user_profile") if isinstance(m.get("user_profile"), dict) else {}
            names = {_str(profile.get(k)) for k in ("real_name", "display_name", "first_name", "name")}
            names.discard("")
            if names:
                self.aliases.setdefault(user_id, set()).update(names)
        reactions = []
        for r in _list(m.get("reactions")):
            if not isinstance(r, dict) or not _str(r.get("name")):
                continue
            count = r.get("count")
            if not isinstance(count, int) or isinstance(count, bool):
                count = len(_list(r.get("users")))
            reactions.append(Reaction(r["name"], count))
        thread_ts = _str(m.get("thread_ts"))
        return Message(
            channel_id=channel.id,
            ts=str(m["ts"]),
            user_id=user_id,
            text=text,
            thread_ts=thread_ts,
            is_bot=is_bot,
            bot_name=bot_name,
            reactions=reactions,
            images=images,
            subject=_str(m.get("sovittu_subject"))[:400],
        )


def _file_note(f: dict) -> str:
    kind = "image" if _str(f.get("mimetype")).startswith("image/") else "file"
    title = (_str(f.get("title")) or _str(f.get("name"))).strip()[:120]
    return f"[{kind}: {title}]" if title else f"[{kind}]"


def _str(v) -> str:
    return v if isinstance(v, str) else ""


def _list(v) -> list:
    return v if isinstance(v, list) else []


def _dedupe(msgs: list[Message]) -> list[Message]:
    """Drop repeats of one ts (a thread broadcast can appear in two day files)."""
    seen: set[str] = set()
    out = []
    for m in msgs:
        if m.ts not in seen:
            seen.add(m.ts)
            out.append(m)
    return out

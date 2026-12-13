"""What reactions mean.

Teams answer with emoji as often as with words: ✅ on a request means it's done,
👀 means someone is on it, ❌ means it won't happen. Each reaction name maps to
one meaning:

  done       the thing was done             → evidence it happened
  blocked    no, won't do, rejected         → contrary evidence on a commitment
  agreed     yes, approved, +1              → a hint that a decision was made
  looking    seen, on it, in progress       → a hint only
  question   unclear, needs an answer       → a hint only
  thanks     thanks, celebration, acked     → a hint only

The model sees the meanings next to the reactions; the evidence step uses "done"
and "blocked". Your team's own emoji go in `.sovittu/emoji.txt`, one per line:

  orange_heart = done
  shipit-parrot = done
  nope = blocked

Skin tones are ignored: `+1::skin-tone-4` is `+1`.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

MEANINGS = ("done", "blocked", "agreed", "looking", "question", "thanks")

DEFAULT: dict[str, tuple[str, ...]] = {
    "done": (
        "white_check_mark",
        "heavy_check_mark",
        "ballot_box_with_check",
        "check",
        "checkmark",
        "green_check",
        "white_tick",
        "done",
        "done_",
        "done-check",
        "fixed",
        "resolved",
        "completed",
        "complete",
        "merged",
        "shipit",
        "ship",
        "shipped",
        "deployed",
        "checkered_flag",
        "white_check",
        "approved_and_done",
    ),
    "blocked": (
        "x",
        "no_entry",
        "no_entry_sign",
        "octagonal_sign",
        "-1",
        "thumbsdown",
        "negative_squared_cross_mark",
        "heavy_multiplication_x",
        "wontfix",
        "won't_do",
        "blocked",
        "rejected",
        "nope",
        "stop",
    ),
    "agreed": (
        "+1",
        "thumbsup",
        "ok_hand",
        "100",
        "heavy_plus_sign",
        "ok",
        "yes",
        "approved",
        "agree",
        "lgtm",
        "raised_hands",
        "handshake",
        "saluting_face",
        "muscle",
    ),
    "looking": (
        "eyes",
        "mag",
        "mag_right",
        "hourglass",
        "hourglass_flowing_sand",
        "loading",
        "spinner",
        "working-on-it",
        "working_on_it",
        "in-progress",
        "in_progress",
        "wip",
        "construction",
        "on_it",
        "eyes_shaking",
        "male-detective",
        "female-detective",
    ),
    "question": (
        "question",
        "grey_question",
        "thinking_face",
        "face_with_monocle",
        "face_with_raised_eyebrow",
        "interrobang",
        "confused",
    ),
    "thanks": (
        "pray",
        "heart",
        "orange_heart",
        "yellow_heart",
        "green_heart",
        "blue_heart",
        "purple_heart",
        "black_heart",
        "white_heart",
        "sparkling_heart",
        "heart_eyes",
        "hugging_face",
        "star-struck",
        "star_struck",
        "tada",
        "partying_face",
        "clap",
        "fire",
        "rocket",
        "sparkles",
        "star",
        "smile",
        "joy",
        "slightly_smiling_face",
        "grinning",
        "laughing",
    ),
}


class EmojiFileError(ValueError):
    pass


def base(name: str) -> str:
    return name.split("::")[0].strip(":").strip()


def table(home: Path | None = None, extra_done: list[str] = ()) -> dict[str, str]:
    """name → meaning: the defaults, then `.sovittu/emoji.txt`, then --done-emoji."""
    out = {n: meaning for meaning, names in DEFAULT.items() for n in names}
    path = home / "emoji.txt" if home else None
    if path and path.exists():
        try:
            lines = path.read_text(encoding="utf-8-sig").splitlines()
        except UnicodeDecodeError as e:
            raise EmojiFileError(f"{path} isn't UTF-8 text") from e
        for n, line in enumerate(lines, 1):
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            name, sep, meaning = (x.strip() for x in line.partition("="))
            if not sep or not name or meaning not in MEANINGS:
                raise EmojiFileError(
                    f"{path}, line {n}: write it as `emoji_name = meaning`, "
                    f"with a meaning out of: {', '.join(MEANINGS)}"
                )
            out[base(name)] = meaning
    for name in extra_done:
        if base(name):
            out[base(name)] = "done"
    return out


def meaning(name: str, emoji_table: dict[str, str]) -> str | None:
    return emoji_table.get(base(name))


def digest(emoji_table: dict[str, str]) -> str:
    """Changes when a meaning changes, so cached model answers are redone."""
    return hashlib.sha256(json.dumps(emoji_table, sort_keys=True).encode()).hexdigest()[:12]

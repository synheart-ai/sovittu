"""Group a channel's messages into units: the smallest piece of conversation in
which a decision can be read in context.

- A thread (its parent and every reply) is one unit. A thread longer than
  `max_thread_messages` is cut into consecutive parts, each repeating the parent
  first so every part keeps its question.
- Messages outside threads are grouped while each comes within `gap` of the one
  before, up to `max_messages`; a longer silence or a full unit starts a new one.
- A thread whose parent isn't among the messages (posted before the period, or
  dropped because it had no text) is marked `parent_missing`, so the model knows
  context is missing.

A unit's id is `<channel id>:<ts of its first message>`, which is also enough to
build a Slack permalink to it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from sovittu.inputs.channels import is_external
from sovittu.inputs.export import Channel, Message

DEFAULT_GAP = timedelta(minutes=30)
DEFAULT_MAX_MESSAGES = 40
DEFAULT_MAX_THREAD_MESSAGES = 150


@dataclass
class Unit:
    channel: Channel
    messages: list[Message]
    thread: bool
    parent_missing: bool = False
    part: int = 0  # 0 unless a long thread was cut; then 1, 2, ...

    @property
    def id(self) -> str:
        base = f"{self.channel.id}:{self.messages[0].ts}"
        return f"{base}#{self.part}" if self.part else base


def group(
    channel: Channel,
    messages: list[Message],
    *,
    gap: timedelta = DEFAULT_GAP,
    max_messages: int = DEFAULT_MAX_MESSAGES,
    max_thread_messages: int = DEFAULT_MAX_THREAD_MESSAGES,
) -> list[Unit]:
    """Units for one channel's messages (in time order), ordered by first message."""
    threads: dict[str, list[Message]] = {}
    loose: list[Message] = []
    # A message that replies point to is a thread's parent, even when the export
    # left its own thread_ts out (older exports, some bots).
    parents = {m.thread_ts for m in messages if m.thread_ts and m.thread_ts != m.ts}
    for m in messages:
        key = m.thread_ts or (m.ts if m.ts in parents else None)
        if key:
            threads.setdefault(key, []).append(m)
        else:
            loose.append(m)

    units: list[Unit] = []
    for thread_ts, msgs in threads.items():
        has_parent = any(m.ts == thread_ts for m in msgs)
        if len(msgs) == 1 and has_parent and not is_external(channel.name):
            # A parent whose replies all fall outside the period, or a message Slack
            # tagged with its own thread_ts and no replies: an ordinary message.
            loose.append(msgs[0])
            continue
        # A GitHub pull request or issue is one conversation even alone: grouping
        # unrelated items opened close together would mix their subjects.
        if len(msgs) <= max_thread_messages:
            units.append(Unit(channel, msgs, thread=True, parent_missing=not has_parent))
            continue
        head, rest = (msgs[:1], msgs[1:]) if has_parent else ([], msgs)
        step = max_thread_messages - len(head)
        for i in range(0, len(rest), step):
            units.append(
                Unit(channel, head + rest[i : i + step], thread=True, parent_missing=not has_parent, part=i // step + 1)
            )

    loose.sort(key=lambda m: float(m.ts))
    run: list[Message] = []
    for m in loose:
        if run and (m.time - run[-1].time > gap or len(run) >= max_messages):
            units.append(Unit(channel, run, thread=False))
            run = []
        run.append(m)
    if run:
        units.append(Unit(channel, run, thread=False))

    units.sort(key=lambda u: float(u.messages[0].ts))
    return units

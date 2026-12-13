"""Arrow-key prompts drawn in place in the terminal, used by `sovittu fetch` and `audit`.

`Picker` (a multi-select) and `Confirm` (yes/no) hold the state and turn keys
into changes; `run`/`confirm` draw them under the cursor, in the scrollback like
`npm create`, and read keys. State and drawing are apart so both are testable
without a terminal, and `parse` (bytes to keys) is a pure function for the same
reason.

Picker keys: ↑/↓ or the mouse wheel move, PgUp/PgDn page, space selects, Tab
or Ctrl-A selects (or clears) everything shown, typing filters, Backspace and
Ctrl-U edit the filter, Enter confirms, Esc clears the filter or cancels,
Ctrl-C cancels. The wheel is read as mouse reports (xterm SGR or X10), so it
never arrives as stray letters. Standard library only; on a terminal without
termios (Windows) `available()` is False and callers ask for flags instead.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import sys
import unicodedata
from dataclasses import dataclass, field

# One colour per group, in order (bright magenta, bright blue, bright yellow, bright cyan).
_GROUP_COLORS = ("95", "94", "93", "96")


@dataclass
class Choice:
    key: str  # what --channels or --repos takes
    label: str  # as shown: "#engineering", "acme/api"
    group: str  # "Slack channels", "GitHub repositories"
    note: str = ""  # "private · 14 members"
    blocked: str = ""  # why it can't be chosen ("join it in Slack first")
    selected: bool = False


@dataclass
class Picker:
    choices: list[Choice]
    title: str = ""
    subtitle: str = ""
    filter: str = ""
    cursor: int = 0  # position in shown()
    message: str = ""
    groups: list[str] = field(default_factory=list)

    def __post_init__(self):
        if not self.groups:
            self.groups = list(dict.fromkeys(c.group for c in self.choices))

    def shown(self) -> list[int]:
        """Indexes of the choices the filter lets through, grouped in order."""
        words = self.filter.casefold().split()
        hits = [i for i, c in enumerate(self.choices) if all(w in (c.label + " " + c.note).casefold() for w in words)]
        order = {g: n for n, g in enumerate(self.groups)}
        return sorted(hits, key=lambda i: (order.get(self.choices[i].group, 99), i))

    def selected(self) -> list[Choice]:
        return [c for c in self.choices if c.selected]

    def key(self, k: str) -> str | None:
        """Apply one key. Returns "done", "cancel" or None (keep going)."""
        shown = self.shown()
        last = max(0, len(shown) - 1)
        self.message = ""
        if k in ("up", "ctrl-p", "wheel-up"):
            self.cursor = max(0, self.cursor - 1)
        elif k in ("down", "ctrl-n", "wheel-down"):
            self.cursor = min(last, self.cursor + 1)
        elif k == "pgup":
            self.cursor = max(0, self.cursor - 10)
        elif k == "pgdn":
            self.cursor = min(last, self.cursor + 10)
        elif k == "home":
            self.cursor = 0
        elif k == "end":
            self.cursor = last
        elif k == "space":
            if shown:
                c = self.choices[shown[self.cursor]]
                if c.blocked:
                    self.message = f"{c.label}: {c.blocked}"
                else:
                    c.selected = not c.selected
                    self.cursor = min(last, self.cursor + 1)
        elif k in ("tab", "ctrl-a"):
            open_ = [self.choices[i] for i in shown if not self.choices[i].blocked]
            on = not all(c.selected for c in open_)
            for c in open_:
                c.selected = on
            if open_:
                self.message = f"{'Selected' if on else 'Cleared'} {len(open_)} shown"
        elif k == "enter":
            if self.selected():
                return "done"
            self.message = (
                "Nothing selected yet: space selects, Tab selects everything shown"
                if any(not c.blocked for c in self.choices)
                else "Nothing here can be chosen: " + (self.choices[0].blocked if self.choices else "the list is empty")
            )
        elif k == "esc":
            if not self.filter:
                return "cancel"
            self.filter, self.cursor = "", 0
        elif k == "ctrl-c":
            return "cancel"
        elif k == "backspace":
            self.filter, self.cursor = self.filter[:-1], 0
        elif k == "ctrl-u":
            self.filter, self.cursor = "", 0
        elif len(k) == 1 and k.isprintable():
            self.filter, self.cursor = self.filter + k, 0
        self.cursor = min(self.cursor, max(0, len(self.shown()) - 1))
        return None

    def _color(self, group: str) -> str:
        n = self.groups.index(group) if group in self.groups else 0
        return _GROUP_COLORS[n % len(_GROUP_COLORS)]

    def frame(self, width: int, height: int, color: bool = True) -> list[str]:
        """The prompt as lines, at most `height` of them, each under `width` wide."""
        st = _Style(color)
        width = max(12, width)
        shown = self.shown()
        sel = self.selected()
        counts = " · ".join(_plural(sum(1 for c in sel if c.group == g), _noun(g)) for g in self.groups)
        head = [
            st.cyan("?") + " " + st.bold(self.title) + " " + st.dim("› " + self.subtitle if self.subtitle else "›"),
            _pad(
                "  " + st.cyan("› ") + (self.filter + st.cyan("▏") if self.filter else st.dim("type to filter")),
                st.green(f"{len(sel)} selected") + (st.dim(f" · {counts}") if len(self.groups) > 1 else ""),
                width,
            ),
        ]
        foot = [st.dim("  ↑↓ move · space select · tab all shown · enter confirm · esc cancel")]
        if self.message:
            foot.append("  " + st.yellow(self.message))

        rows: list[tuple[str, int]] = []  # ("group", n) or ("choice", position in shown)
        last = None
        for pos, i in enumerate(shown):
            g = self.choices[i].group
            if g != last:
                rows.append(("group", self.groups.index(g) if g in self.groups else 0))
                last = g
            rows.append(("choice", pos))
        room = max(3, height - len(head) - len(foot))
        top, end, above, below = 0, len(rows), "", ""
        if len(rows) > room:
            room -= 2  # a "↑ n more" and a "↓ n more" line
            at = next((n for n, (kind, v) in enumerate(rows) if kind == "choice" and v == self.cursor), 0)
            top = min(max(0, at - room // 2), len(rows) - room)
            end = top + room
            hidden_above = sum(1 for kind, _ in rows[:top] if kind == "choice")
            hidden_below = sum(1 for kind, _ in rows[end:] if kind == "choice")
            above = st.dim(f"  ↑ {hidden_above} more") if hidden_above else ""
            below = st.dim(f"  ↓ {hidden_below} more") if hidden_below else ""

        clipped = top > 0 or end < len(rows)
        body = [above] if clipped else []  # kept even when empty, so the list doesn't jump
        label_w = min(42, max((_width(self.choices[i].label) for i in shown), default=10) + 2)
        for kind, v in rows[top:end]:
            if kind == "group":
                g = self.groups[v]
                total = [c for c in self.choices if c.group == g]
                body.append(
                    "  " + st.c(self._color(g), st.bold(g)) + st.dim(f"  {sum(c.selected for c in total)}/{len(total)}")
                )
                continue
            c = self.choices[shown[v]]
            here = v == self.cursor
            text = _clip(c.label, label_w - 1)
            pad = " " * (label_w - _width(text))
            if c.blocked:
                mark, label = st.dim("⊘"), st.dim(text)
            else:
                mark = st.green("◉") if c.selected else st.dim("◯")
                label = st.c(self._color(c.group), text)
                if c.selected:
                    label = st.bold(label)
                if here:
                    label = st.underline(label)
            body.append(f"{st.cyan('❯') if here else ' '} {mark} {label}{pad}" + st.dim(c.blocked or c.note))
        if clipped:
            body.append(below)
        if not shown:
            body.append(st.dim("  nothing matches the filter (Esc clears it)"))
        return [_cut(line, width, st) for line in (head + body + foot)[:height]]

    def summary(self, width: int, color: bool = True, cancelled: bool = False) -> str:
        st = _Style(color)
        if cancelled:
            return _cut(st.red("✖") + " " + st.bold(self.title) + " " + st.dim("… cancelled"), width, st)
        sel = self.selected()
        shown, used = [], 0
        for n, c in enumerate(sel):
            more = len(sel) - n - 1
            room = width - _width(self.title) - 8 - (len(f" +{more} more") if more else 0)
            if shown and used + _width(c.label) + 2 > room:
                break
            shown.append(st.c(self._color(c.group), c.label))
            used += _width(c.label) + 2
        rest = len(sel) - len(shown)
        return _cut(
            st.green("✔")
            + " "
            + st.bold(self.title)
            + " "
            + st.dim("… ")
            + ", ".join(shown)
            + (st.dim(f" +{rest} more") if rest else ""),
            width,
            st,
        )


@dataclass
class Confirm:
    question: str
    value: bool = True

    def key(self, k: str) -> str | None:
        if k in ("left", "right", "up", "down", "tab", "h", "l"):  # not the wheel: a flick sends any number
            self.value = not self.value
        elif k in ("y", "Y"):
            self.value = True
            return "done"
        elif k in ("n", "N"):
            self.value = False
            return "done"
        elif k == "enter":
            return "done"
        elif k in ("esc", "ctrl-c"):
            return "cancel"
        return None

    def frame(self, width: int, height: int, color: bool = True) -> list[str]:
        st = _Style(color)
        yes = st.underline(st.cyan("Yes")) if self.value else st.dim("Yes")
        no = st.underline(st.cyan("No")) if not self.value else st.dim("No")
        width = max(12, width)
        return [
            _cut(line, width, st)
            for line in (
                st.cyan("?") + " " + st.bold(self.question) + " " + st.dim("› ") + yes + st.dim(" / ") + no,
                st.dim("  ←→ switch · y/n · enter confirm"),
            )
        ][:height]

    def summary(self, width: int, color: bool = True, cancelled: bool = False) -> str:
        st = _Style(color)
        mark = st.red("✖") if cancelled else st.green("✔")
        said = "cancelled" if cancelled else "yes" if self.value else "no"
        return _cut(
            mark + " " + st.bold(self.question) + " " + st.dim("… ") + (st.dim(said) if cancelled else st.cyan(said)),
            max(12, width),
            st,
        )


class _Style:
    def __init__(self, on: bool):
        self.on = on

    def c(self, code: str, s: str) -> str:
        return f"\x1b[{code}m{s}\x1b[0m" if self.on and s else s

    def bold(self, s):
        return self.c("1", s)

    def dim(self, s):
        return self.c("2", s)

    def underline(self, s):
        return self.c("4", s)

    def red(self, s):
        return self.c("31", s)

    def green(self, s):
        return self.c("32", s)

    def yellow(self, s):
        return self.c("33", s)

    def cyan(self, s):
        return self.c("36", s)


def color_on(stream=None) -> bool:
    stream = stream or sys.stdout
    return stream.isatty() and not os.environ.get("NO_COLOR") and os.environ.get("TERM") != "dumb"


def done(label: str, detail: str = "") -> str:
    """A finished-step line in the prompts' style: "✔ Slack · user token for @x"."""
    st = _Style(color_on())
    return st.green("✔") + " " + st.bold(label) + (" " + st.dim(detail) if detail else "")


def _plural(n: int, noun: str) -> str:
    if n == 1:
        return f"1 {noun}"
    return f"{n} {noun[:-1] + 'ies' if noun.endswith('y') else noun + 's'}"


def _noun(group: str) -> str:
    """ "Slack channels" -> "channel", "GitHub repositories" -> "repository"."""
    if group == "Notion":
        return "page"
    w = group.split()[-1].lower()
    return w[:-3] + "y" if w.endswith("ies") else w[:-1] if w.endswith("s") else w


def _cw(ch: str) -> int:
    """Columns a character takes: 2 for wide (CJK, most emoji), 0 for combining marks."""
    if unicodedata.combining(ch) or ch in "\u200d\ufe0f":
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def _width(s: str) -> int:
    """Columns plain text takes."""
    return sum(_cw(ch) for ch in s)


def _clip(s: str, cols: int) -> str:
    """Plain text cut to at most `cols` columns."""
    out, n = [], 0
    for ch in s:
        n += _cw(ch)
        if n > cols:
            break
        out.append(ch)
    return "".join(out)


def _visible_len(s: str) -> int:
    """Columns a styled line takes on screen (escape codes take none)."""
    n, esc = 0, False
    for ch in s:
        if ch == "\x1b":
            esc = True
        elif esc:
            esc = ch != "m"
        else:
            n += _cw(ch)
    return n


def _cut(s: str, width: int, st: _Style) -> str:
    """At most width-1 visible characters, so a line never wraps and redraws stay aligned."""
    if _visible_len(s) < width:
        return s
    out, n, esc = [], 0, False
    for ch in s:
        if ch == "\x1b":
            esc = True
        if esc:
            out.append(ch)
            esc = ch != "m"
            continue
        if n + _cw(ch) > width - 2:
            break
        out.append(ch)
        n += _cw(ch)
    return "".join(out) + ("\x1b[0m" if st.on else "") + "…"


def _pad(left: str, right: str, width: int) -> str:
    gap = width - 1 - _visible_len(left) - _visible_len(right)
    return left + " " * max(2, gap) + right if right else left


def available() -> bool:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return False
    try:
        import termios  # noqa: F401
        import tty  # noqa: F401
    except ImportError:
        return False
    return os.environ.get("TERM") != "dumb"


# --- keys ------------------------------------------------------------------

_CSI = {"A": "up", "B": "down", "C": "right", "D": "left", "H": "home", "F": "end", "Z": "shift-tab"}
_TILDE = {"1": "home", "7": "home", "4": "end", "8": "end", "5": "pgup", "6": "pgdn", "3": "delete"}
_CTRL = {
    "\r": "enter",
    "\n": "enter",
    " ": "space",
    "\t": "tab",
    "\x7f": "backspace",
    "\x08": "backspace",
    "\x03": "ctrl-c",
    "\x04": "ctrl-c",
    "\x01": "ctrl-a",
    "\x10": "ctrl-p",
    "\x0e": "ctrl-n",
    "\x15": "ctrl-u",
}


def _wheel(button: int) -> str:
    """xterm mouse button code to a key: 64 is the wheel up, 65 down; the rest is ignored."""
    b = button & ~(4 | 8 | 16)  # shift, alt, ctrl held
    return "wheel-up" if b == 64 else "wheel-down" if b == 65 else ""


def parse(buf: bytes, final: bool = False) -> tuple[list[str], bytes]:
    """Turn bytes from the terminal into keys. Returns (keys, an unfinished tail).

    A tail is an escape sequence or UTF-8 character cut off by the read; the
    caller reads a little more and parses tail + more. With final=True there is
    no more: a lone ESC is the Esc key and a cut-off sequence is dropped.
    """
    keys: list[str] = []
    i, n = 0, len(buf)
    while i < n:
        b = buf[i]
        if b == 0x1B:
            if i + 1 >= n:
                if not final:
                    break
                keys.append("esc")
                i += 1
                continue
            nxt = buf[i + 1]
            if nxt == ord("["):
                if i + 2 < n and buf[i + 2] == ord("M"):  # X10 mouse: ESC [ M button x y
                    if i + 6 > n:
                        if not final:
                            break
                        i = n
                        continue
                    keys.append(_wheel(buf[i + 3] - 32))
                    i += 6
                    continue
                j = i + 2
                while j < n and not 0x40 <= buf[j] <= 0x7E and buf[j] != 0x1B:
                    j += 1
                if j < n and buf[j] == 0x1B:  # cut short by another sequence: drop it
                    i = j
                    continue
                if j >= n:
                    if not final:
                        break
                    i = n
                    continue
                body, fin = buf[i + 2 : j].decode("ascii", "replace"), chr(buf[j])
                if body.startswith("<"):  # SGR mouse: ESC [ < button ; x ; y M (press) or m (release)
                    with contextlib.suppress(ValueError):
                        keys.append(_wheel(int(body[1:].split(";")[0])) if fin == "M" else "")
                elif fin == "~":
                    keys.append(_TILDE.get(body.split(";")[0], ""))
                else:
                    keys.append(_CSI.get(fin, ""))  # "1;5A" (Ctrl+↑) is still ↑
                i = j + 1
                continue
            if nxt == ord("O"):  # SS3: what some terminals send for arrows and Home/End
                if i + 2 >= n:
                    if not final:
                        break
                    i = n
                    continue
                keys.append(_CSI.get(chr(buf[i + 2]), ""))
                i += 3
                continue
            if nxt == 0x1B:  # Esc pressed twice
                keys.append("esc")
                i += 1
                continue
            i += 2  # Alt/Option + key (Option+← is ESC b in Terminal.app): ignored, as before
            if nxt >= 0xC0:  # Alt + a multi-byte character: skip the rest of it
                while i < n and 0x80 <= buf[i] < 0xC0:
                    i += 1
            continue
        if b >= 0x80:
            if b < 0xC0:  # a stray continuation byte
                i += 1
                continue
            need = 2 if b < 0xE0 else 3 if b < 0xF0 else 4
            have = 1
            while have < need and i + have < n and 0x80 <= buf[i + have] < 0xC0:
                have += 1
            if have < need and i + have >= n and not final:
                break  # the rest of the character is still on its way
            if have == need:
                keys.append(buf[i : i + need].decode("utf-8", "replace"))
            i += have  # a broken character is dropped; the bytes after it are still keys
            continue
        ch = chr(b)
        keys.append(_CTRL.get(ch, ch if ch.isprintable() else ""))
        i += 1
    return [k for k in keys if k], buf[i:]


def _read_keys(fd: int) -> list[str]:
    import select

    buf = os.read(fd, 4096)
    if not buf:
        return ["ctrl-c"]
    keys: list[str] = []
    while True:
        got, buf = parse(buf)
        keys += got
        if not buf:
            return keys
        if not select.select([fd], [], [], 0.05)[0]:
            return keys + parse(buf, final=True)[0]
        more = os.read(fd, 4096)
        if not more:
            return keys + parse(buf, final=True)[0]
        buf += more


# --- drawing ---------------------------------------------------------------


def run(picker: Picker) -> list[Choice] | None:
    """Show the picker until Enter (the chosen items) or Esc/Ctrl-C (None)."""
    return _run(picker, picker.selected)


def confirm(question: str, default: bool = True) -> bool | None:
    """Yes or no, arrow keys or y/n; None if cancelled. Falls back to input() off a terminal."""
    if not available():
        answer = input(f"  {question} [{'Y/n' if default else 'y/N'}] ").strip().lower()
        return default if not answer else answer in ("y", "yes")
    c = Confirm(question, default)
    return _run(c, lambda: c.value)


def _run(prompt, result):
    import select
    import signal
    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    out = sys.stdout
    color = color_on(out)
    drawn: list[int] = []  # visible width of each line on screen

    def size():
        return shutil.get_terminal_size((80, 24))

    def clear():
        if drawn:
            cols = max(1, size().columns)
            rows = sum(max(1, -(-w // cols)) for w in drawn)  # lines rewrap if the terminal narrowed
            out.write("\r" + (f"\x1b[{rows - 1}A" if rows > 1 else "") + "\x1b[J")
            drawn.clear()

    def _stop(signum, frame):
        raise KeyboardInterrupt  # unwinds through `finally`, which restores the terminal

    saved = {s: signal.signal(s, _stop) for s in (signal.SIGTERM, signal.SIGHUP)}
    # Hide the cursor; report the mouse (1000) in SGR form (1006) so the wheel moves the cursor.
    out.write("\x1b[?25l\x1b[?1000h\x1b[?1006h")
    status = None
    try:
        tty.setcbreak(fd)
        attrs = termios.tcgetattr(fd)
        attrs[3] &= ~termios.ISIG  # Ctrl-C arrives as a key, so the terminal is restored first
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        shape, dirty = None, True
        while status is None:
            now = size()
            if dirty or now != shape:
                lines = prompt.frame(now.columns, max(1, min(now.lines - 1, 24)), color)
                clear()
                out.write("\n".join(lines))
                out.flush()
                drawn[:] = [_visible_len(line) for line in lines]
                shape, dirty = now, False
            if not select.select([fd], [], [], 0.25)[0]:
                continue  # nothing typed: look for a resize
            for k in _read_keys(fd):
                status = prompt.key(k)
                if status:
                    break
            dirty = True
    finally:
        clear()
        out.write(prompt.summary(size().columns, color, cancelled=status != "done") + "\n")
        out.write("\x1b[?1006l\x1b[?1000l\x1b[?25h")
        out.flush()
        try:  # wheel reports still in flight (trackpad momentum) must not reach the next reader
            import time

            time.sleep(0.05)
            termios.tcflush(fd, termios.TCIFLUSH)
        except (OSError, termios.error):
            pass
        for s, h in saved.items():
            signal.signal(s, h)
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
    return result() if status == "done" else None

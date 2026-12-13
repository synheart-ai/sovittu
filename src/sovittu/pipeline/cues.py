"""A quick test in front of a case-insensitive word-list regex."""

from __future__ import annotations

import re
from collections.abc import Callable


def may_match(pattern: re.Pattern) -> Callable[[str], bool]:
    """For a `\\b(a|b|…)\\b` pattern compiled with IGNORECASE: a test that is False only
    when the pattern cannot match the text. It looks for the words alone in the
    lowercased text; that search skips ahead to the letter a word starts with, which
    one that ignores case can't. Text with non-ASCII characters is always True, as
    IGNORECASE reads some of them as ASCII letters."""
    if not pattern.flags & re.IGNORECASE:
        raise ValueError("the pattern must ignore case")
    src = pattern.pattern
    # The words are searched in lowercased text: one with a capital or a non-ASCII
    # letter, or a pattern of another shape, would silently never match.
    if not (src.startswith(r"\b(") and src.endswith(r")\b") and src.isascii() and src == src.lower()):
        raise ValueError(r"the pattern must be \b(lowercase ASCII words)\b")
    words = re.compile(src.removeprefix(r"\b(").removesuffix(r")\b"))
    return lambda text: not text.isascii() or words.search(text.lower()) is not None

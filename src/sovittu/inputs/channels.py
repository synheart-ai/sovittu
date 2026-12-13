"""Channel selection shared by `audit` and `fetch`: names, `all`, and globs."""

from __future__ import annotations

from fnmatch import fnmatchcase


class SelectionError(ValueError):
    pass


def match(items: list[str], available: dict[str, bool]) -> tuple[list[str], list[str]]:
    """The names `items` select, in the order asked, and the items that select nothing.

    - `all` is every name that isn't archived;
    - an item with `*`, `?` or `[` is a glob (`eng-*`), matching archived ones too;
    - a plain item must be a name."""
    out, missing = [], []
    for raw in items:
        w = raw.strip().lstrip("#")
        if not w:
            continue
        if w.lower() == "all":
            hits = sorted(n for n, archived in available.items() if not archived)
        elif any(ch in w for ch in "*?["):
            hits = sorted(n for n in available if fnmatchcase(n, w))
        else:
            hits = [w] if w in available else []
        if not hits:
            missing.append(w)
        out.extend(hits)
    return list(dict.fromkeys(out)), missing


def expand(
    wanted: list[str],
    exclude: list[str],
    available: dict[str, bool],
    missing: str = "not in this export",
    option: str = "--channels",
) -> list[str]:
    """Names in the order asked (see `match`); `available` maps name → archived.
    `exclude` takes the same forms. Asking for something that matches nothing is an
    error, not a silent skip."""

    def resolve(items: list[str], what: str) -> list[str]:
        hits, missing_names = match(items, available)
        if missing_names:
            found = sorted(available)
            sample = ", ".join(found[:12]) + (f" … and {len(found) - 12} more" if len(found) > 12 else "")
            raise SelectionError(f"{missing}: {', '.join(missing_names)} ({what}). Found: {sample}")
        return hits

    skip = set(resolve(exclude, "--exclude"))
    names = [n for n in resolve(wanted, option) if n not in skip]
    if not names:
        raise SelectionError("nothing left to read after --exclude")
    return names


class Exclude:
    """`fetch --exclude`: one list for every source. Each source skips the entries that
    match its own names (channels, `owner/name` repositories, Linear team keys, Notion
    page titles); `unused` is what matched nothing anywhere, most likely a typo."""

    def __init__(self, items: list[str] | None = None):
        self.items = [x.strip().lstrip("#") for x in items or [] if x.strip()]
        self.used: set[str] = set()

    def names(self, available: dict[str, bool], norm=lambda x: x) -> list[str]:
        """The names in `available` to skip; `norm` turns an entry into the source's form."""
        out = []
        for x in self.items:
            hits, _ = match([norm(x)], available)
            if hits:
                self.used.add(x)
                out += hits
        return out

    def skips(self, names: list[str], matches) -> bool:
        """Whether any entry matches any of `names` by `matches(entry, name)`."""
        hit = [x for x in self.items if any(n and matches(x, n) for n in names)]
        self.used.update(hit)
        return bool(hit)

    def unused(self) -> list[str]:
        return [x for x in self.items if x not in self.used]


# Channels that come from other tools, by their name's prefix: never Slack channels.
GITHUB_GROUP, LINEAR_GROUP, NOTION_GROUP, SLACK_GROUP = (
    "GitHub repositories",
    "Linear teams",
    "Notion",
    "Slack channels",
)


def is_external(name: str) -> bool:
    """A channel made by `fetch` from GitHub, Linear or Notion rather than Slack."""
    return name.startswith(("gh.", "linear.", "notion."))


def source_group(name: str) -> str:
    """The picker group a channel belongs to."""
    return (
        GITHUB_GROUP
        if name.startswith("gh.")
        else LINEAR_GROUP
        if name.startswith("linear.")
        else NOTION_GROUP
        if name.startswith("notion.")
        else SLACK_GROUP
    )


def display(name: str) -> str:
    """A channel as people know it: `#eng`, `owner/repo` for a GitHub repository,
    `Linear ENG` for a Linear team and `Notion pages`."""
    if name.startswith("gh."):
        return name[3:].replace(".", "/", 1)
    if name == "linear.projects":
        return "Linear projects"
    if name.startswith("linear."):
        return "Linear " + name[7:].upper()
    if name.startswith("notion."):
        return "Notion " + name[7:]
    return "#" + name

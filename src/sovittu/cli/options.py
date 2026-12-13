"""Argument types and the option groups `fetch`, `audit` and `run` share."""

from __future__ import annotations

import argparse
import os
from datetime import date
from pathlib import Path


def home_dir() -> Path:
    """Where Sovittu keeps its cache, key and choices: SOVITTU_HOME, or .sovittu here."""
    return Path(os.environ.get("SOVITTU_HOME") or ".sovittu")


def parse_day(s: str) -> date:
    try:
        return date.fromisoformat(s)
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"{s!r} is not a date (YYYY-MM-DD)") from e


def days(s: str) -> int:
    n = int(s)
    if n < 1:
        raise argparse.ArgumentTypeError("must be 1 or more days")
    return n


def csv(s: str) -> list[str]:
    return [p for p in (x.strip() for x in s.split(",")) if p]


def add_fetch_options(f: argparse.ArgumentParser) -> None:
    """What to fetch: shared by fetch and run."""
    today = date.today()
    f.add_argument(
        "--channels", type=csv, help="Slack channels: names, `all`, or globs like 'eng-*' (token in SLACK_TOKEN)"
    )
    f.add_argument(
        "--repos",
        type=csv,
        help="GitHub repositories: owner/name, `all`, or globs like 'my-org/*' "
        "(token in GITHUB_TOKEN, or the GitHub CLI's)",
    )
    f.add_argument("--linear", type=csv, help="Linear teams: keys like ENG, `all`, or globs (key in LINEAR_API_KEY)")
    f.add_argument(
        "--notion",
        type=csv,
        help="Notion pages: `all` (every page shared with the integration), or page "
        "titles and the titles of their parents, or globs (token in NOTION_TOKEN)",
    )
    f.add_argument(
        "--exclude",
        type=csv,
        default=[],
        help="skip these even if selected: channels, owner/name repositories, Linear team keys or Notion "
        "page titles, or globs like '*-alerts' (the same forms as above)",
    )
    f.add_argument("--since", type=parse_day, default=date(today.year, 1, 1), help="start date (default Jan 1)")
    f.add_argument("--until", type=parse_day, default=today, help="end date (default today)")
    f.add_argument(
        "--images",
        action="store_true",
        help="also download images (screenshots) so audit can read their text locally; needs files:read",
    )
    f.add_argument(
        "--full",
        action="store_true",
        help="read everything again; by default, when the last zip was fetched with the same choices, "
        "only the days since its end are read and the rest is kept",
    )


def add_model_options(a: argparse.ArgumentParser) -> None:
    """How audit reads: shared by audit and run."""
    a.add_argument("--model", help="anthropic:<model> or local:<model> (see `sovittu models`)")
    a.add_argument(
        "--extract-model",
        help="a model for finding decisions only (the step with the most text), "
        "e.g. a cheaper one; grouping, topics and what shipped use --model",
    )
    a.add_argument(
        "--triage-model",
        help="a small model that first sorts out pull request and issue descriptions "
        "with no discussion, so only the ones that might hold a decision get the full "
        "read (default with an Anthropic model: anthropic:claude-haiku-5-5)",
    )
    a.add_argument("--no-triage", action="store_true", help="read every pull request description in full")
    a.add_argument(
        "--reopen-gap",
        type=days,
        default=14,
        metavar="DAYS",
        help="minimum days before a revisit counts as a reopening (default 14)",
    )
    a.add_argument(
        "--evidence-horizon",
        type=days,
        default=180,
        metavar="DAYS",
        help="how long after a decision to look for evidence (default 180)",
    )
    a.add_argument("--name", default="", help='your team\'s name, shown on the story (default: "Your team")')
    a.add_argument(
        "--done-emoji",
        type=csv,
        default=[],
        metavar="NAMES",
        help="more reactions that mean done, e.g. orange_heart (see .sovittu/emoji.txt for all meanings)",
    )
    a.add_argument("-y", "--yes", action="store_true", help="send without asking after the estimate")

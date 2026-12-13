"""`sovittu leaks`: what the leak check found, shown in your terminal only."""

from __future__ import annotations

from sovittu.cli.options import home_dir
from sovittu.cli.text import plural
from sovittu.inputs.export import ExportError
from sovittu.privacy import leaks
from sovittu.privacy.pseudonyms import load_key


def leak_summary(report: leaks.LeakReport, open_hits: list[leaks.Hit]) -> bool:
    """Counts and conversation IDs only, never text. True when extraction must stop."""
    if not open_hits:
        done = f" ({plural(len(report.hits), 'approved hit')})" if report.hits else ""
        print(f"  Leak check: clean{done}")
    else:
        kinds = leaks.LeakReport(hits=open_hits).counts()
        units = sorted({h.unit for h in open_hits})
        print(
            f"  Leak check: {', '.join(plural(n, k) for k, n in sorted(kinds.items()))} "
            f"in {plural(len(units), 'conversation')}: {', '.join(units[:5])}{' …' if len(units) > 5 else ''}"
        )
    if report.kept_lowercase:
        n = report.kept_lowercase
        print(f"    {plural(n, 'lowercase common word')} that {'is' if n == 1 else 'are'} also a name, left as is")
    if report.words:
        print(f"    {plural(len(report.words), 'capitalized word')} to look over for names: `sovittu leaks --words`")
    return bool(open_hits)


def show_leaks(args) -> int:
    home = home_dir()
    cache = home / "cache"
    report = leaks.load(cache)
    if report is None:
        raise ExportError("nothing prepared yet: run `sovittu audit <export> --dry-run` first")
    key = load_key(home)
    ok = leaks.accepted(cache)
    print("  This shows message text. Keep it in this terminal: don't paste it into chats,")
    print("  tickets or AI tools.\n")
    if not report.hits:
        print("  No hits.")
    for h in report.hits:
        mark = "approved" if leaks.fingerprint(key, h) in ok else h.kind
        print(f"  [{mark}] {h.unit}  {h.term!r}\n      {h.context}")
    if args.words:
        print(
            "\n  Capitalized words (times seen). Add real names to "
            f"{home / 'names.txt'}, one per line, then run audit again:"
        )
        for w, n in report.words:
            print(f"    {w} ({n})")
    if args.accept and report.hits:
        n = leaks.accept(report, key, cache)
        print(f"\n  Approved {plural(n, 'new hit')}. They will be sent to the model as they are.")
    elif report.hits:
        print(f"\n  To fix: add names to {home / 'names.txt'}, or leave the channel out, then run audit again.")
        print("  To send them anyway: `sovittu leaks --accept`.")
    return 0

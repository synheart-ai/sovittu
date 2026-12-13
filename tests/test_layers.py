"""Each package imports only from the layers below it, so no cycle between packages can come back."""

import re
from pathlib import Path

SRC = Path(__file__).parent.parent / "src" / "sovittu"
# Lowest first. A package may import from any package before it in this list.
ORDER = ["files", "inputs", "fetch", "privacy", "pipeline", "analysis", "outputs", "review", "cli"]


def test_packages_import_only_from_lower_layers():
    bad = []
    for path in SRC.rglob("*.py"):
        own = path.relative_to(SRC).parts[0].removesuffix(".py")
        if own not in ORDER:
            continue
        text = path.read_text()
        used_all = set(re.findall(r"^\s*(?:from|import) sovittu\.([a-z_]+)", text, flags=re.M))
        for names in re.findall(r"^\s*from sovittu import ([^\n]+)", text, flags=re.M):
            used_all |= {n.split(" as ")[0].strip() for n in names.split(",")}
        for used in used_all:
            if used != own and used in ORDER and ORDER.index(used) > ORDER.index(own):
                bad.append(f"{path.relative_to(SRC)} imports sovittu.{used}")
    assert not bad, "imports from a higher layer:\n" + "\n".join(sorted(bad))

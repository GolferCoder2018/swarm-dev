"""Check that every relative Markdown link and heading anchor resolves."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def anchors(text: str) -> set[str]:
    headings = re.findall(r"^#+ (.+)$", text, re.MULTILINE)
    return {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in headings}


def main() -> int:
    checked, broken = 0, []
    for page in sorted(ROOT.rglob("*.md")):
        if {".git", ".venv"} & set(page.parts):
            continue
        for link in re.findall(r"\]\(([^)\s]+)\)", page.read_text(encoding="utf-8")):
            if re.match(r"[a-z]+:", link):
                continue
            path, _, anchor = link.partition("#")
            target = (page.parent / path).resolve() if path else page
            checked += 1
            missing_anchor = (
                anchor
                and target.suffix == ".md"
                and target.exists()
                and anchor not in anchors(target.read_text(encoding="utf-8"))
            )
            if not target.exists() or missing_anchor:
                broken.append(f"{page.relative_to(ROOT)}: {link}")
    print("\n".join(broken) or f"All {checked} relative links resolve.")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())

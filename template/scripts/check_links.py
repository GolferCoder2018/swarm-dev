"""Check Markdown links, heading anchors and unlinked documents.

Every page under docs/ needs a link from another page, except progress files.
Uses the standard library only.

Usage: python scripts/check_links.py [folder]
"""

import re
import sys
from pathlib import Path

SKIP = {".git", ".venv", "node_modules"}
LINK = re.compile(r"\]\(([^)\s]+)\)")
FENCE = re.compile(r"^(`{3,}|~{3,}).*?^\1", re.MULTILINE | re.DOTALL)


def anchors(text: str) -> set[str]:
    found = set()
    for heading in re.findall(r"^#+ (.+)$", FENCE.sub("", text), re.MULTILINE):
        plain = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", heading)
        found.add(re.sub(r"[^\w\- ]", "", plain.lower()).strip().replace(" ", "-"))
    return found


def check(root: Path) -> tuple[int, list[str]]:
    root = root.resolve()
    pages = {
        path: path.read_text(encoding="utf-8")
        for path in sorted(root.rglob("*.md"))
        if not SKIP & set(path.relative_to(root).parts)
    }
    checked, problems, linked = 0, [], set()
    for page, text in pages.items():
        for link in LINK.findall(FENCE.sub("", text)):
            if re.match(r"[a-z]+:", link):
                continue
            checked += 1
            path, _, anchor = link.partition("#")
            target = (page.parent / path).resolve() if path else page
            if target != page:
                linked.add(target)
            missing_anchor = anchor and target in pages and anchor not in anchors(pages[target])
            if not target.exists() or missing_anchor:
                problems.append(f"{page.relative_to(root)}: broken link {link}")
    for page in pages:
        name = page.relative_to(root).as_posix()
        needs_link = name.startswith("docs/") and not name.startswith("docs/progress/")
        if needs_link and page not in linked:
            problems.append(f"{name}: nothing links to this document")
    return checked, problems


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
    checked, problems = check(root)
    for problem in problems:
        print(f"::error::{problem}")
    if not problems:
        print(f"All {checked} relative links resolve, and every document is linked.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

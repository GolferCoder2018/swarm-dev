"""Find the page that describes an assistant."""

import re
from pathlib import Path

ASSISTANTS = Path(__file__).resolve().parents[1] / "assistants"
OTHER_NAMES = {"dots": "dot", "openaidot": "dot", "clawdbot": "openclaw", "moltbot": "openclaw"}


def assistant_page(name: str) -> Path | None:
    """Find the page for an assistant, however its name is typed."""
    key = re.sub(r"[^a-z0-9]", "", name.lower())
    pages = {path.stem.replace("-", ""): path for path in ASSISTANTS.glob("*.md")}
    pages.pop("README", None)
    return pages.get(OTHER_NAMES.get(key, key))

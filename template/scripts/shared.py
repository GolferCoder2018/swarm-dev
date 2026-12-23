"""What the workflow scripts share: running commands, and reading pages from main."""

import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = "docs/coordination/settings.toml"
OWNERSHIP = "docs/track_ownership.toml"


class Refused(Exception):
    """The step isn't allowed yet. Holds every reason."""

    def __init__(self, *reasons: str):
        super().__init__("\n".join(reasons))
        self.reasons = reasons


def command(*args: str, root: Path = ROOT) -> subprocess.CompletedProcess:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GH_PROMPT_DISABLED": "1"}
    try:
        return subprocess.run(
            args, cwd=root, env=env, check=False, capture_output=True, text=True, timeout=60
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as error:
        return subprocess.CompletedProcess(args, 1, "", str(error))


def latest_main(root: Path = ROOT, strict: bool = True) -> tuple[str | None, str]:
    """Return the ref to read main from, and a warning if it may be out of date.

    The ref is None when the project has no remote, so its own files are the only copy.
    """
    if command("git", "remote", "get-url", "origin", root=root).returncode:
        return None, ""
    old = ""
    if command("git", "fetch", "--quiet", "origin", root=root).returncode:
        if strict:
            raise Refused("can't fetch main, so the current settings are unknown")
        old = "Couldn't fetch main, so this may be out of date."
    for ref in ("origin/HEAD", "origin/main"):
        found = command("git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", root=root)
        if not found.returncode:
            return ref, old
    raise Refused("there is no main branch on GitHub yet. Push the setup first.")


def read(page: str, ref: str | None, root: Path = ROOT) -> str | None:
    """Read one page from a ref, or from the working files. None means it isn't there."""
    if ref is None:
        path = root / page
        return path.read_text(encoding="utf-8") if path.is_file() else None
    result = command("git", "show", f"{ref}:{page}", root=root)
    return None if result.returncode else result.stdout


def section(text: str, title: str) -> str:
    """Return the text under a second-level heading, or nothing."""
    found = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    return found[1].strip() if found else ""

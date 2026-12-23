"""What the workflow scripts share: running commands, and editing rules and settings."""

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
            args,
            cwd=root,
            env=env,
            check=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as error:
        return subprocess.CompletedProcess(args, 1, "", str(error))


def section(text: str, title: str) -> str:
    """Return the text under a second-level heading, or nothing."""
    found = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    return found[1].strip() if found else ""


def replace_once(path: Path, pattern: str, text: str) -> None:
    before = path.read_text(encoding="utf-8")
    after, count = re.subn(pattern, lambda _: text, before, flags=re.MULTILINE | re.DOTALL)
    if count != 1:
        raise Refused(f"{path.name} no longer has the part this script edits")
    path.write_text(after, encoding="utf-8")


def set_permission(root: Path, title: str, body: str, setting: str, choice: str) -> None:
    """Write one standing permission to AGENTS.md, and its setting to match."""
    pattern = rf"^## {re.escape(title)}\n.*?(?=^## |\Z)"
    replace_once(root / "AGENTS.md", pattern, f"## {title}\n\n{body}\n\n")
    replace_once(root / SETTINGS, rf'^{setting} = "\w+"$', f'{setting} = "{choice}"')

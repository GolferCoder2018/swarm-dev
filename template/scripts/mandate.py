#!/usr/bin/env python3
"""Print an agent's mandate card: its job, files, limits, assignment and when to stop.

  python scripts/mandate.py api

Agents run this when they start, when their chat has been condensed or resumed, and before
they publish. It reads the main branch, so a branch can't change its own mandate. The card's
number changes when the mandate or AGENTS.md changes, so an old card is easy to spot.

Without a name, it works out the track from the branch or the clone folder.
Exit codes: 0 done, 1 can't tell. With --hook it always exits 0, so it never blocks a chat.
"""

import argparse
import hashlib
import re
import sys
from pathlib import Path

if sys.version_info < (3, 11):  # noqa: UP036 - explains the problem on an older Python
    print("Reread AGENTS.md and your track brief. The mandate card needs Python 3.11 or later.")
    sys.exit(0 if "--hook" in sys.argv else 1)

import tomllib

from shared import OWNERSHIP, ROOT, SETTINGS, Refused, command, latest_main, read, section

UNKNOWN = "Can't tell which track this is. Run scripts/mandate.py with your track or role."


def wave_record(planner: str, ref: str | None, root: Path) -> tuple[int, str]:
    """Return the number and text of the newest wave record, or 0 and nothing."""
    folder = "docs/progress"
    if ref is None:
        names = [p.relative_to(root).as_posix() for p in (root / folder).rglob("*.md")]
    else:
        names = command("git", "ls-tree", "-r", "--name-only", ref, folder, root=root)
        names = names.stdout.splitlines()
    waves = [
        (int(found[1]), name)
        for name in names
        if (found := re.search(rf"/[\d-]+-{re.escape(planner)}-tik-(\d+)\.md$", name))
    ]
    if not waves:
        return 0, ""
    number, name = max(waves)
    return number, read(name, ref, root) or ""


def assignment(record: str, role: str) -> list[str]:
    """Return this track's row of the assignments table, one line per column."""
    rows = [
        [cell.replace("\\|", "|").strip() for cell in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        for line in section(record, "Assignments").splitlines()
        if line.strip().startswith("|")
    ]
    for row in rows[2:]:
        # The name may be a link, such as [API](../tracks/API.md).
        if re.sub(r"\(.*?\)|[^a-z]", "", row[0].lower()) == role:
            return [f"- {name}: {value}" for name, value in zip(rows[0][1:], row[1:], strict=False)]
    return []


def card(role: str, ref: str | None, root: Path = ROOT) -> tuple[str, str] | None:
    """Return the card's number and text, or None if the role has no brief."""
    if not re.fullmatch(r"[a-z]+", role):
        return None
    brief = read(f"docs/tracks/{role.upper()}.md", ref, root)
    rules, settings, ownership = (read(p, ref, root) for p in ("AGENTS.md", SETTINGS, OWNERSHIP))
    if brief is None or None in (rules, settings, ownership):
        return None
    authority = tomllib.loads(settings)["authority"]
    ownership = tomllib.loads(ownership)
    planner, track = ownership["planner"], ownership["tracks"].get(role)

    if not track:
        publish = "Not part of this role."
    elif authority.get("open_draft_pr") == "allowed":
        publish = f"{role}/ branches and draft PRs, as the standing permission in AGENTS.md says."
    else:
        publish = "The owner approves each push and each PR."
    needs = [name.replace("_", " ") for name, choice in authority.items() if choice != "allowed"]

    parts = [("Scope", section(brief, "Scope"))]
    if core := section(brief, "Core rules"):
        parts.append(("Core rules", core))
    if track:
        parts.append(("Files you may edit", "\n".join(f"- {path}" for path in track["owns"])))
    if track and role != planner:
        number, record = wave_record(planner, ref, root)
        lines = assignment(record, role) or ["None. Report that you are idle, and stop."]
        source = f"Assignment from TIK-{number}" if number else "Assignment"
        parts.append((source, "\n".join(lines)))
    else:
        parts.append(("Assignment", "Your brief, for the wave in your start message."))
    parts += [
        ("Publishing", publish),
        ("Only with the owner's approval", ", ".join(needs)),
        ("Gates", section(brief, "Gates")),
        ("Done when", section(brief, "Done criteria")),
    ]
    title = brief.splitlines()[0].removeprefix("# Track ")
    body = "\n\n".join(f"{name}\n{text}" for name, text in parts if text)
    number = hashlib.sha256(f"{title}\n{body}\n{rules}".encode()).hexdigest()[:8]
    text = (
        f"MANDATE | {title}\nCard {number}\n\n{body}\n\n"
        "Compare this with what you are doing. If your work is outside it, stop and report it.\n"
        f"Put card {number} in your start receipt and final report. This card sums up your\n"
        "brief and AGENTS.md. It gives no permission of its own."
    )
    return number, text


def guess(root: Path) -> str | None:
    """Work out the track from the branch, then the folder. Never guess between two roles."""
    ownership = tomllib.loads((root / OWNERSHIP).read_text(encoding="utf-8"))
    tracks = ownership["tracks"].keys() - {ownership["planner"]}
    branch = command("git", "branch", "--show-current", root=root).stdout.strip()
    if "/" in branch:
        name = branch.partition("/")[0]
    else:
        name = root.name.rpartition("-")[2]
    return name if name in tracks else None


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("role", nargs="?", help="your track or role, such as api or fidelity")
    parser.add_argument("--hook", action="store_true", help="run by a tool when a chat starts")
    args = parser.parse_args(argv)
    failed = 0 if args.hook else 1
    try:
        role = args.role.lower() if args.role else guess(root)
        if not role:
            print(UNKNOWN)
            return failed
        try:
            ref, warning = latest_main(root, strict=False)
        except Refused as error:
            ref, warning = None, f"Read from this folder, because {error}"
        found = card(role, ref, root)
    except (OSError, KeyError, tomllib.TOMLDecodeError) as error:
        print(f"Can't build the mandate card: {error}. Reread AGENTS.md and your brief.")
        return failed
    if not found:
        print(f"There is no brief for {role} on main. See docs/tracks/README.md.")
        return failed
    print("\n\n".join(part for part in (found[1], warning) if part))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Print an agent's mandate card: its job, files, limits, assignment and when to stop.

  python scripts/mandate.py api

Agents run this when they start, when their chat has been condensed or resumed, and before
they publish. It reads the main line, so an agent can't change its own mandate. The card's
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

import spec_gap
from shared import OWNERSHIP, ROOT, SETTINGS, Refused, section
from version_control import Folder, system

COVERAGE = "docs/agent_coverage.md"
UNKNOWN = "Can't tell which track this is. Run scripts/mandate.py with your track or role."


def wave_names(planner: str, version: str | None, source: Folder) -> list[tuple[int, str]]:
    """Return the number and page of every wave record."""
    names = source.names("docs/progress", version)
    return [
        (int(found[1]), name)
        for name in names
        if (found := re.search(rf"/[\d-]+-{re.escape(planner)}-tik-(\d+)\.md$", name))
    ]


def wave_record(planner: str, version: str | None, source: Folder) -> tuple[int, str]:
    """Return the number and text of the newest wave record, or 0 and nothing."""
    waves = wave_names(planner, version, source)
    if not waves:
        return 0, ""
    number, name = max(waves)
    return number, source.read(name, version) or ""


def assignments(record: str) -> dict[str, dict[str, str]]:
    """Return each track's row of the assignments table, by column."""
    rows = [
        [cell.replace("\\|", "|").strip() for cell in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        for line in section(record, "Assignments").splitlines()
        if line.strip().startswith("|")
    ]
    # The name may be a link, such as [API](../tracks/API.md).
    return {
        re.sub(r"\(.*?\)|[^a-z]", "", row[0].lower()): dict(zip(rows[0][1:], row[1:], strict=False))
        for row in rows[2:]
    }


def card(role: str, version: str | None, source: Folder) -> tuple[str, str] | None:
    """Return the card's number and text, or None if the role has no brief."""
    if not re.fullmatch(r"[a-z]+", role):
        return None
    brief = source.read(f"docs/tracks/{role.upper()}.md", version)
    rules, settings, ownership = (
        source.read(page, version) for page in ("AGENTS.md", SETTINGS, OWNERSHIP)
    )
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
        files = [f"- {path}" for path in track["owns"]]
        files += [f"- Not {path}. Another track owns it." for path in track.get("except", [])]
        parts.append(("Files you may edit", "\n".join(files)))
        rows = spec_gap.table(source.read(COVERAGE, version) or "", "Now")
        mine = [f"- {row[0]}" for row in rows if len(row) > 2 and row[2].lower() == role]
        parts.append(("Parts of the spec you answer for", "\n".join(mine)))
    if track and role != planner:
        number, record = wave_record(planner, version, source)
        row = assignments(record).get(role, {})
        lines = [f"- {name}: {value}" for name, value in row.items()]
        lines = lines or ["None. Report that you are idle, and stop."]
        title = f"Assignment from TIK-{number}" if number else "Assignment"
        parts.append((title, "\n".join(lines)))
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


def guess(root: Path, source: Folder) -> str | None:
    """Work out the track from the branch, then the folder. Never guess between two roles."""
    ownership = tomllib.loads((root / OWNERSHIP).read_text(encoding="utf-8"))
    tracks = ownership["tracks"].keys() - {ownership["planner"]}
    task = source.task()
    if "/" in task:
        name = task.partition("/")[0]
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
        source = system(root)
        role = args.role.lower() if args.role else guess(root, source)
        if not role:
            print(UNKNOWN)
            return failed
        version, warning = source.latest(strict=False)
        found = card(role, version, source)
    except (OSError, KeyError, Refused, tomllib.TOMLDecodeError) as error:
        print(f"Can't build the mandate card: {error}. Reread AGENTS.md and your brief.")
        return failed
    if not found:
        print(f"There is no brief for {role} on main. See docs/tracks/README.md.")
        return failed
    print("\n\n".join(part for part in (found[1], warning) if part))
    return 0


if __name__ == "__main__":
    sys.exit(main())

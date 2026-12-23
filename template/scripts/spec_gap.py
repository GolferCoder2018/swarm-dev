#!/usr/bin/env python3
"""Measure the gap between the spec and the code, and show whether it is shrinking.

Agents judge whether code meets a requirement. This script keeps that measurement complete:
it lists what must be measured, spots a requirement that changed after it was measured, and
counts how each gap opened and closed. Uses the standard library only.

  scripts/spec_gap.py status              What FIDELITY must measure at this TIK
  scripts/spec_gap.py record --tik 3 --main abc1234
                                          RECORDER: check the table and add this TIK's totals
  scripts/spec_gap.py trend               Whether gaps are closing, for the scorecard
  scripts/spec_gap.py changes             ARCHITECTURE: which requirements this work changes
  scripts/spec_gap.py check               Look for mistakes. scripts/test.sh runs this.
"""

import argparse
import hashlib
import re
import sys
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path

from shared import ROOT, Refused, section
from version_control import system

SPEC = "docs/requirements.md"
DECISIONS = "docs/decisions.md"
GAP = "docs/spec_gap.md"
MET = "Met"
STATUSES = (MET, "Partly met", "Not built", "Unverified")
ID = r"[A-Z]+-?\d+"
EMPTY = {"", "—", "-"}
COLUMNS = ("Requirement", "Spec", "Status", "Evidence", "Open since", "Decision")
TOTALS = (
    *("TIK", "Main", "Total", "Met", "Open"),
    *("Opened by spec", "Opened by code", "Closed by code", "Closed by spec", "Oldest"),
)


@dataclass
class Requirement:
    spec: str  # A number that changes when what is required changes.
    decision: str | None


def requirements(text: str) -> dict[str, Requirement]:
    """Read each requirement. Its title and decision don't count as a change to the spec."""
    found = {}
    for part in re.split(r"^## ", text, flags=re.MULTILINE)[1:]:
        if not (name := re.match(rf"({ID})\b", part)):
            continue
        if name[1] in found:
            raise Refused(f"{SPEC}: {name[1]} is listed twice")
        body = part.partition("\n")[2]
        decided = re.search(r"^- \*\*Decided in:\*\*(.*)$", body, re.MULTILINE)
        required = " ".join(
            re.sub(r"^- \*\*Decided in:\*\*.*$", "", body, flags=re.MULTILINE).split()
        )
        number = hashlib.sha256(required.encode()).hexdigest()[:8]
        found[name[1]] = Requirement(number, decided[1].strip() if decided else None)
    return found


def table(text: str, title: str) -> list[list[str]]:
    """Return the rows of the table in a section, without its heading."""
    rows = [
        [cell.replace("\\|", "|").strip() for cell in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        for line in section(text, title).splitlines()
        if line.strip().startswith("|")
    ]
    return rows[2:]


def measured(text: str) -> dict[str, dict[str, str]]:
    """Read the measurement of each requirement."""
    found = {}
    for row in table(text, "Now"):
        if len(row) != len(COLUMNS):
            raise Refused(f"{GAP}: this row needs {len(COLUMNS)} columns: {' | '.join(row)}")
        if row[0] in found:
            raise Refused(f"{GAP}: {row[0]} is listed twice")
        found[row[0]] = dict(zip(COLUMNS, row, strict=True))
    return found


def history(text: str) -> list[dict[str, str]]:
    return [dict(zip(TOTALS, row, strict=True)) for row in table(text, "Trend")]


def to_measure(spec: dict[str, Requirement], rows: dict[str, dict]) -> dict[str, str]:
    """Return the requirements whose measurement is missing or out of date, and why."""
    found = {}
    for name, need in spec.items():
        if name not in rows:
            found[name] = "new"
        elif rows[name]["Spec"] != need.spec:
            found[name] = "the requirement changed"
    return found


def opened_and_closed(before: dict[str, dict], after: dict[str, dict]) -> dict[str, list[str]]:
    """Say why each gap opened or closed: the code changed, or the spec did."""
    found = {name: [] for name in TOTALS[5:9]}
    for name in sorted(before.keys() | after.keys()):
        old, new = before.get(name), after.get(name)
        was_open = old is not None and old["Status"] != MET
        is_open = new is not None and new["Status"] != MET
        if was_open == is_open:
            continue
        same_spec = old and new and old["Spec"] == new["Spec"]
        what, why = "Opened" if is_open else "Closed", "code" if same_spec else "spec"
        found[f"{what} by {why}"].append(name)
    return found


def waves_open(row: dict[str, str]) -> int:
    found = re.fullmatch(r"TIK-(\d+)", row["Open since"])
    return int(found[1]) if found else 0


def render(columns: tuple[str, ...], rows: list[dict[str, str]]) -> str:
    lines = [columns, ["---"] * len(columns), *([row[c] for c in columns] for row in rows)]
    return "\n".join(
        "| " + " | ".join(cell.replace("|", "\\|") for cell in line) + " |" for line in lines
    )


def replace_table(text: str, title: str, new: str, name: str = GAP) -> str:
    old = "\n".join(line for line in section(text, title).splitlines() if line.startswith("|"))
    if not old or text.count(old) != 1:
        raise Refused(f"{name} needs one table under ## {title}")
    return text.replace(old, new)


def record(text: str, before: str, spec: dict[str, Requirement], tik: int, main: str) -> str:
    """Fill in how long each gap has been open, and add this TIK to the trend."""
    rows, old = measured(text), measured(before)
    rows = {name: row for name, row in rows.items() if name in spec}
    if waiting := to_measure(spec, rows):
        reasons = [f"{name}: {why}. Add what FIDELITY measured." for name, why in waiting.items()]
        raise Refused(*reasons, "if it wasn't measured, use Unverified and the number from status")
    for name, row in rows.items():
        if row["Status"] == MET:
            row["Open since"] = "—"
        elif name in old and old[name]["Status"] != MET and waves_open(old[name]):
            row["Open since"] = old[name]["Open since"]
        else:
            row["Open since"] = f"TIK-{tik}"
    gaps = {name: row for name, row in rows.items() if row["Status"] != MET}
    moved = opened_and_closed(old, rows)
    oldest = min(gaps, key=lambda name: waves_open(gaps[name]), default=None)
    totals = {
        "TIK": str(tik),
        "Main": main[:12],
        "Total": str(len(rows)),
        "Met": str(len(rows) - len(gaps)),
        "Open": str(len(gaps)),
        **{name: ", ".join(found) or "—" for name, found in moved.items()},
        "Oldest": f"{oldest} ({gaps[oldest]['Open since']})" if oldest else "—",
    }
    # Running it again replaces this TIK's line instead of adding another.
    lines = [line for line in history(before) if int(line["TIK"]) < tik]
    text = replace_table(text, "Now", render(COLUMNS, list(rows.values())))
    return replace_table(text, "Trend", render(TOTALS, [*lines, totals]))


def verdict(lines: list[dict[str, str]]) -> list[str]:
    """Say whether the loop is closing gaps, and what the owner should look at."""
    if not lines:
        return ["Nothing has been measured yet."]
    last = lines[-1]
    found = [
        f"TIK-{last['TIK']}: {last['Met']}/{last['Total']} requirements met, at {last['Main']}"
    ]
    found += [f"{name}: {last[name]}" for name in TOTALS[5:9]]
    found.append(f"Still open: {last['Open']}. Oldest: {last['Oldest']}")
    if last["Closed by spec"] not in EMPTY:
        found.append("CHECK: a gap closed because the spec changed. Did the owner decide that?")
    recent = lines[-3:]
    steady = all(line["Opened by spec"] in EMPTY for line in recent[1:])
    if len(recent) == 3 and steady and int(last["Open"]) >= max(1, int(recent[0]["Open"])):
        found.append("NOT CONVERGING: no fewer gaps after two waves, and no new spec explains it.")
    return found


def spec_owner(ownership: dict) -> str | None:
    """Return the track that writes the requirements."""
    for name, track in ownership["tracks"].items():
        if any(fnmatchcase(SPEC, path) for path in track.get("owns", [])):
            return name
    return None


def conflicts(assigned: dict[str, set[str]], owner: str | None) -> list[str]:
    """Find requirements that would be built while the track that owns the spec changes them."""
    changing = assigned.get(owner, set())
    return [
        f"{track} would build {', '.join(sorted(both))} while {owner} changes it"
        for track, wanted in assigned.items()
        if track != owner and (both := wanted & changing)
    ]


def mistakes(spec_text: str, gap_text: str, decisions: str) -> tuple[list[str], list[str]]:
    """Return errors and warnings in the spec and its measurement."""
    spec, rows = requirements(spec_text), measured(gap_text)
    history(gap_text)
    approved = {row[0]: row[-1] for row in table(decisions, "Decisions")}
    errors, warnings = [], []
    for name, need in spec.items():
        if not need.decision:
            warnings.append(f"{name} doesn't say which decision it comes from")
        elif not need.decision.startswith("<"):
            for cited in re.findall(ID, need.decision) or [need.decision]:
                state = approved.get(cited)
                if state is None:
                    errors.append(f"{name} cites {cited}, which isn't in {DECISIONS}")
                elif state.lower() != "approved":
                    errors.append(f"{name} cites {cited}, which is {state}, not Approved")
    for name, row in rows.items():
        if row["Status"] not in STATUSES:
            errors.append(f"{name}: status must be one of: {', '.join(STATUSES)}")
        elif row["Status"] == MET and row["Evidence"] in EMPTY:
            errors.append(f"{name} is Met, but no evidence is given")
        if name not in spec:
            warnings.append(f"{name} was measured, but it is no longer in the spec")
    warnings += [f"{name} needs measuring: {why}" for name, why in to_measure(spec, rows).items()]
    return errors, warnings


def page(root: Path, name: str) -> str:
    path = root / name
    if not path.is_file():
        raise Refused(f"{name} is missing")
    return path.read_text(encoding="utf-8")


def on_main(root: Path, name: str, copy: str | None) -> str:
    """Read a page as it was before this work, from the main line or a copy of it."""
    if copy:
        return Path(copy).read_text(encoding="utf-8")
    source = system(root)
    version = source.latest()[0]
    if version is None:
        raise Refused(f"can't read the main line. Add --before with its copy of {name}")
    return source.read(name, version) or ""


def run(args: argparse.Namespace, root: Path) -> int:
    spec = requirements(page(root, SPEC))
    if args.command == "changes":
        before = requirements(on_main(root, SPEC, args.before))
        for name in sorted(spec.keys() | before.keys()):
            old, new = before.get(name), spec.get(name)
            if old and new and old.spec == new.spec:
                continue
            what = "changed" if old and new else "added" if new else "removed"
            print(f"{name}: {what}. Decided in: {(new and new.decision) or 'not given'}")
        return 0
    text = page(root, GAP)
    if args.command == "check":
        errors, warnings = mistakes(page(root, SPEC), text, page(root, DECISIONS))
        for warning in warnings:
            print(f"::warning::{warning}")
        for error in errors:
            print(f"::error::{error}")
        if not errors:
            print(f"The spec and its measurement have no mistakes. Requirements: {len(spec)}.")
        return 1 if errors else 0
    if args.command == "trend":
        print("\n".join(verdict(history(text))))
        return 0
    if args.command == "record":
        done = record(text, on_main(root, GAP, args.before), spec, args.tik, args.main)
        (root / GAP).write_text(done, encoding="utf-8")
        print("\n".join(verdict(history(done))))
        return 0
    rows = measured(text)
    waiting = to_measure(spec, rows)
    for name, need in spec.items():
        row = rows.get(name)
        if name in waiting:
            print(f"measure  {name}  {need.spec}  {waiting[name]}")
        elif row["Status"] != MET:
            print(f"measure  {name}  {need.spec}  {row['Status']} since {row['Open since']}")
        else:
            print(f"met      {name}  {need.spec}  measure again if its code changed")
    for name in rows.keys() - spec.keys():
        print(f"removed  {name}  no longer in the spec")
    return 0


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "trend", "check"):
        commands.add_parser(name)
    changing, recording = commands.add_parser("changes"), commands.add_parser("record")
    for command in (changing, recording):
        command.add_argument("--before", help="a copy of the page from the main line")
    recording.add_argument("--tik", type=int, required=True, help="this TIK's number")
    recording.add_argument("--main", required=True, help="the main version FIDELITY measured")
    try:
        return run(parser.parse_args(argv), root)
    except (OSError, Refused, ValueError) as error:
        print("\n".join(f"spec_gap: {line}" for line in str(error).splitlines()))
        return 1


if __name__ == "__main__":
    sys.exit(main())

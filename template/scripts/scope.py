#!/usr/bin/env python3
"""Keep each track's scope clear: one track for every part of the spec, and no overlap.

SCOPE judges whether a track's scope still makes sense. This script finds what nobody covers, shows
how busy each track is, and moves duties. Whatever one track gains, another loses in the same step,
so two agents never share a scope. It never starts an agent. Changes count once the owner merges the
TIK PR. Uses the standard library only.

  scripts/scope.py status                     What to look at in this TIK
  scripts/scope.py assign R4 "architecture.md: Data" --to api
                                              Make a track responsible, or confirm that it still is
  scripts/scope.py assign R5 --to web --from api --files "src/api/pages/*" --reason "<evidence>"
                                              Hand part of a track's scope to another one
  scripts/scope.py add search --outcome "find any note" --files "src/api/search/*" --covers R5
      --from api --reason "<evidence>"        Set up a new track, with part of another's scope
  scripts/scope.py check                      Look for mistakes. scripts/test.sh runs this.
"""

import argparse
import copy
import hashlib
import itertools
import json
import re
import sys
import tomllib
from collections.abc import Callable
from fnmatch import fnmatchcase
from pathlib import Path

import mandate
import spec_gap
from shared import OWNERSHIP, ROOT, SETTINGS, Refused
from version_control import Folder, system

PAGE = mandate.COVERAGE
TEMPLATE = "docs/tracks/TRACK_TEMPLATE.md"
ROSTER = "docs/tracks/README.md"
COLUMNS = ("Section", "Spec", "Track", "Reason")
NOBODY = "None"
# Names that already mean something in docs/tracks/.
RESERVED = {"coordinator", "track", "readme", "none"}
DEFAULTS = {"documents": ["docs/architecture.md"], "max_new_tracks": 1}
# How many waves to look back, and how long is too long.
WAVES = 3
Read = Callable[[str], str | None]


def options(settings: dict) -> dict:
    return {**DEFAULTS, **settings.get("agents", {})}


def document_sections(name: str, text: str) -> dict[str, str]:
    """Return a number for each second-level section. It changes when the text does."""
    found, title, fence = {}, None, ""
    for line in text.splitlines():
        if mark := re.match(r"\s*(`{3,}|~{3,})", line):
            fence = "" if fence and mark[1].startswith(fence) else fence or mark[1]
        elif not fence and (heading := re.match(r"## +(.+?)[ #]*$", line)):
            title = f"{name}: {heading[1]}"
            if title in found:
                raise Refused(f"{name} has two sections called {heading[1]!r}")
            found[title] = []
            continue
        if title:
            found[title].append(line)
    # A document without sections counts as one.
    found = found or {name: text.splitlines()}
    return {
        title: hashlib.sha256(" ".join(" ".join(lines).split()).encode()).hexdigest()[:8]
        for title, lines in found.items()
    }


def sections(read: Read, documents: list[str]) -> dict[str, str]:
    """Return every part of the spec that needs a track, with a number for its text."""
    if (spec := read(spec_gap.SPEC)) is None:
        raise Refused(f"{spec_gap.SPEC} is missing")
    found = {name: need.spec for name, need in spec_gap.requirements(spec).items()}
    for page in documents:
        if (text := read(page)) is None:
            raise Refused(f"{page} is in the settings under [agents], but it is missing")
        found |= document_sections(page.removeprefix("docs/"), text)
    return found


def covered(text: str) -> dict[str, dict[str, str]]:
    """Read which track is responsible for each section."""
    found = {}
    for row in spec_gap.table(text, "Now"):
        if len(row) != len(COLUMNS):
            raise Refused(f"{PAGE}: this row needs {len(COLUMNS)} columns: {' | '.join(row)}")
        if row[0] in found:
            raise Refused(f"{PAGE}: {row[0]} is listed twice")
        found[row[0]] = dict(zip(COLUMNS, row, strict=True))
    return found


def is_requirement(name: str) -> bool:
    return bool(re.fullmatch(spec_gap.ID, name))


def cannot_cover(name: str, track: str, reason: str, ownership: dict) -> str | None:
    """Say why a track can't be responsible for a section, or None if it can."""
    if track == NOBODY.lower():
        if is_requirement(name):
            return "every requirement needs a track"
        return None if reason not in spec_gap.EMPTY else f"{NOBODY} needs a reason"
    if track not in ownership["tracks"]:
        return f"there is no track {track.upper()}"
    planners = (ownership["planner"], spec_gap.spec_owner(ownership))
    if is_requirement(name) and track in planners:
        return f"{track.upper()} doesn't build requirements"
    return None


def to_review(
    parts: dict[str, str], rows: dict[str, dict], ownership: dict
) -> tuple[dict[str, str], dict[str, str]]:
    """Return the sections that need a look because the spec moved, and those that are wrong."""
    moved, wrong = {}, {}
    for name, number in parts.items():
        if not (row := rows.get(name)):
            moved[name] = "no track is responsible for it"
        elif why := cannot_cover(name, row["Track"].lower(), row["Reason"], ownership):
            wrong[name] = why
        elif row["Spec"] != number:
            moved[name] = f"it changed after {row['Track']} was chosen"
    return moved, wrong


def problems(read_spec: Read, read: Read, settings: dict, ownership: dict) -> list[str]:
    """Return why the agents don't cover the spec yet. TOK waits for these.

    Projects that don't use this stage or page aren't checked.
    """
    text = read(PAGE)
    if text is None or "scope" not in settings["phases"]["tik"]:
        return []
    parts = sections(read_spec, options(settings)["documents"])
    moved, wrong = to_review(parts, covered(text), ownership)
    return [f"{name} has no settled track: {why}" for name, why in (moved | wrong).items()]


def overlaps(one: str, two: str) -> bool:
    return fnmatchcase(one, two) or fnmatchcase(two, one)


def keeps(entry: dict, path: str) -> bool:
    """Say whether a track left this path to another one."""
    return not any(fnmatchcase(path, left) for left in entry.get("except", []))


def owned(entry: dict, files: list[str]) -> set[str]:
    """Return the files a track owns, without those it left to others."""
    return {
        name
        for name in files
        if any(fnmatchcase(name, path) for path in entry.get("owns", [])) and keeps(entry, name)
    }


def clash(path: str, entry: dict, files: list[str]) -> bool:
    """Say whether a path, or a file under it, is in a track's scope."""
    inside = keeps(entry, path) and any(overlaps(path, own) for own in entry.get("owns", []))
    return inside or any(fnmatchcase(name, path) for name in owned(entry, files))


def fixed(ownership: dict) -> set[str | None]:
    """Return the tracks that plan or write the spec. Their files never move."""
    return {ownership["planner"], spec_gap.spec_owner(ownership)}


def hand_over(
    ownership: dict, track: str, paths: list[str], sources: set[str], files: list[str]
) -> tuple[dict, set[str]]:
    """Give paths to a track, and take them out of the scope of the tracks that had them.

    Returns the new map, and the tracks that gave something up.
    """
    ownership, found, gave = copy.deepcopy(ownership), [], set()
    tracks = ownership["tracks"]
    mine = tracks.setdefault(track, {"owns": []})
    shared = {"owns": [*ownership.get("hotspots", {}).get("paths", []), "docs/progress/*"]}
    for path in paths:
        if path.startswith(("/", "~")) or "\\" in path or {"", ".", ".."} & set(path.split("/")):
            found.append(f"write {path} from the project folder, like src/search/*")
            continue
        if clash(path, shared, files):
            found.append(f"{path} includes files that every track shares")
        for name, entry in tracks.items():
            if name == track or not clash(path, entry, files):
                continue
            if name in fixed(ownership):
                found.append(f"{path} belongs to {name.upper()}, which keeps its files")
            elif name not in sources:
                found.append(
                    f"{path} is in the scope of {name.upper()}. Add --from {name} to take it out "
                    "of there, or choose other files."
                )
            else:
                gave.add(name)
                entry["owns"] = [own for own in entry["owns"] if not fnmatchcase(own, path)]
                left = [*entry.get("except", []), path]
                # Leave out exceptions that no longer matter.
                entry["except"] = [
                    one
                    for one in dict.fromkeys(left)
                    if any(overlaps(one, own) for own in entry["owns"])
                ]
                if not entry["except"]:
                    del entry["except"]
                if not entry["owns"]:
                    found.append(f"{name.upper()} would have no files left. Suggest retiring it.")
        # Files that come back to a track are no longer an exception.
        if "except" in mine:
            mine["except"] = [one for one in mine["except"] if not fnmatchcase(one, path)]
            if not mine["except"]:
                del mine["except"]
        if not keeps(mine, path):
            found.append(f"{path} is part of a larger path that {track.upper()} left to others")
        if not any(fnmatchcase(path, own) for own in mine["owns"]):
            mine["owns"].append(path)
    if found:
        raise Refused(*found)
    return ownership, gave


def scope_problems(ownership: dict, files: list[str]) -> list[str]:
    """Return where two tracks share a scope, or files were left to nobody."""
    tracks, found = ownership["tracks"], []
    for (one, first), (two, second) in itertools.combinations(tracks.items(), 2):
        found += [
            f"{one.upper()} and {two.upper()} both own {mine if len(mine) > len(theirs) else theirs}"
            for mine in first.get("owns", [])
            for theirs in second.get("owns", [])
            if overlaps(mine, theirs) and keeps(first, theirs) and keeps(second, mine)
        ]
    for name, entry in tracks.items():
        others = [other for key, other in tracks.items() if key != name]
        found += [
            f"{name.upper()} leaves {left} to another track, but none owns it"
            for left in entry.get("except", [])
            if not any(clash(left, other, files) for other in others)
        ]
    return found


def owns_line(key: str, ownership: dict) -> str:
    """Say in words what a track owns, and who has the rest."""
    tracks = ownership["tracks"]
    text = ", ".join(f"`{path}`" for path in tracks[key]["owns"])
    for left in tracks[key].get("except", []):
        now = [
            name.upper() for name, entry in tracks.items() if name != key and clash(left, entry, [])
        ]
        text += f", except `{left}`, which belongs to {' and '.join(now) or 'another track'}"
    return f"- **Owns:** {text}"


def with_scope(text: str, page: str, line: str) -> str:
    """Bring the Owns line of a brief in step with the ownership map."""
    after, count = re.subn(
        r"^- \*\*Owns:\*\*.*(?:\n  .*)*$", lambda _: line, text, flags=re.MULTILINE
    )
    if count != 1:
        raise Refused(f"{page} needs one line that starts with - **Owns:**")
    return after


def brief(template: str, key: str, outcome: str, ownership: dict, review: str = "") -> str:
    """Fill in a new track's brief. Each placeholder must be there, so a change is noticed."""
    block = re.search(r"```markdown\n(.*?)```", template, re.DOTALL)
    if not block:
        raise Refused(f"{TEMPLATE} has no brief to copy")
    text = block[1]
    for old, new in (
        ("<NAME> — <the outcome it delivers>", f"{key.upper()} — {outcome}"),
        ("<key>", key),
        ("- **Owns:** <files and tests>", owns_line(key, ownership)),
        (
            "<nearby work that belongs to another track>",
            "Edit another track's files or change requirements.",
        ),
        (
            "1. `<slug>` — <one outcome, and what it depends on>",
            "None yet. INTEGRATOR adds items at each TIK.",
        ),
        (
            "- <gate ID, what it blocks and who clears it, or none>",
            "See [decisions and gates](../decisions.md#gates).",
        ),
        (
            "- <input, action and expected result>\n- <a failure case>",
            (
                "- The assigned requirement's check passes, including its failure case.\n"
                "- `scripts/test.sh` and the ownership check pass."
            ),
        ),
        ("\n**Review this role** when <date or condition>.\n", review),
    ):
        if text.count(old) != 1:
            raise Refused(f"{TEMPLATE} no longer contains {old!r} exactly once")
        text = text.replace(old, new)
    return text


def with_tracks(text: str, ownership: dict) -> str:
    """Write the tracks that changed into the ownership map, and nothing else."""
    before = tomllib.loads(text)["tracks"]
    changed = {k: entry for k, entry in ownership["tracks"].items() if before.get(k) != entry}
    for key, entry in changed.items():
        lines = [f"{name} = {json.dumps(v, ensure_ascii=False)}" for name, v in entry.items()]
        block = "\n".join([f"[tracks.{key}]", *lines])
        blocks = list(
            re.finditer(r"^\[tracks\.(\w+)\]\n(?:(?![\[#]).+\n?|\n)*", text, re.MULTILINE)
        )
        if not blocks:
            raise Refused(f"{OWNERSHIP} has no tracks to add to")
        old = next((found for found in blocks if found[1] == key), None)
        start, end = old.span() if old else (blocks[-1].end(), blocks[-1].end())
        text = f"{text[:start].rstrip()}\n\n{block}\n\n{text[end:]}".rstrip() + "\n"
    if tomllib.loads(text) != ownership:
        raise Refused(f"can't change {OWNERSHIP} safely. Edit it by hand, then run check.")
    return text


def with_roster_row(text: str, key: str, outcome: str) -> str:
    """Add a track to the list of briefs, after the last one."""
    rows = list(re.finditer(r"^\| \[\w+\]\(\w+\.md\) \|.*\|\n", text, re.MULTILINE))
    if not rows:
        raise Refused(f"{ROSTER} has no list of tracks to add to")
    name, end = key.upper(), rows[-1].end()
    outcome = outcome.replace("|", "\\|")
    return f"{text[:end]}| [{name}]({name}.md) | `{key}` | TOK | {outcome} |\n{text[end:]}"


class Project:
    """The files on the TIK branch, with the owner's rules from the main line."""

    def __init__(self, root: Path):
        self.root = root
        self.source: Folder = system(root)
        self.settings = tomllib.loads(self.page(SETTINGS))
        self.ownership = tomllib.loads(self.page(OWNERSHIP))
        self.parts = sections(self.read, options(self.settings)["documents"])
        self.rows = covered(self.page(PAGE))

    def read(self, name: str) -> str | None:
        return self.source.read(name, None)

    def page(self, name: str) -> str:
        if (text := self.read(name)) is None:
            raise Refused(f"{name} is missing")
        return text

    def write(self, pages: dict[str, str]) -> None:
        for name, text in pages.items():
            (self.root / name).write_text(text, encoding="utf-8")

    def from_main(self, name: str) -> dict:
        """Read the main line's copy, so a branch can't loosen its own rules."""
        text = self.source.read(name, self.source.latest()[0])
        if text is None:
            raise Refused(f"{name} isn't on the main line yet. Merge the setup first.")
        return tomllib.loads(text)

    def coverage(
        self, names: list[str], track: str, reason: str, sources: set[str], ownership: dict
    ) -> tuple[str, set[str]]:
        """Give these sections to a track. Returns the page, and the tracks that lost one."""
        found, gave = [], set()
        for name in names:
            if name not in self.parts:
                found.append(f"there is no section {name!r}. Copy the name from status.")
                continue
            old = self.rows.get(name, {})
            before = old.get("Track", "").lower()
            note = reason or (old.get("Reason", "") if before == track else "")
            if before in ownership["tracks"] and before != track:
                gave.add(before)
                if before not in sources:
                    found.append(
                        f"{name} is in the scope of {before.upper()}. Add --from {before} to take "
                        "it out of there."
                    )
                if not reason:
                    found.append(f"say why {name} moves with --reason")
            if why := cannot_cover(name, track, note, ownership):
                found.append(f"{name}: {why}")
            shown = NOBODY if track == NOBODY.lower() else track.upper()
            row = (name, self.parts[name], shown, note or "—")
            self.rows[name] = dict(zip(COLUMNS, row, strict=True))
        if found:
            raise Refused(*found)
        # Keep the order of the spec, and leave out what is no longer in it.
        kept = [self.rows[name] for name in self.parts if name in self.rows]
        table = spec_gap.render(COLUMNS, kept)
        return spec_gap.replace_table(self.page(PAGE), "Now", table, PAGE), gave

    def change(
        self, track: str, names: list[str], reason: str, paths: list[str], sources: set[str]
    ) -> tuple[dict, dict[str, str], list[str]]:
        """Move sections and files to a track, out of the scope of the tracks that had them.

        Returns the new map, the pages to write, and what to do by hand.
        """
        unknown = sources - self.ownership["tracks"].keys()
        if unknown or track in sources:
            wrong = ", ".join(sorted(unknown or {track})).upper()
            raise Refused(f"--from needs another track that exists, not {wrong}")
        ownership, lost_files = self.ownership, set()
        if paths:
            files = self.source.files()
            ownership, lost_files = hand_over(ownership, track, paths, sources, files)
        text, lost_sections = self.coverage(names, track, reason, sources, ownership)
        if idle := sources - lost_files - lost_sections:
            raise Refused(f"nothing here comes from {', '.join(sorted(idle)).upper()}")
        pages = {PAGE: text}
        if paths:
            pages[OWNERSHIP] = with_tracks(self.page(OWNERSHIP), ownership)
        # The track that gains is new, or needs its own brief brought up to date too.
        gained = {track} & self.ownership["tracks"].keys() if paths else set()
        for name in sorted(lost_files | gained):
            page = f"docs/tracks/{name.upper()}.md"
            pages[page] = with_scope(self.page(page), page, owns_line(name, ownership))
        notes = []
        for name in sorted(lost_files | lost_sections):
            notes.append(
                f"{name.upper()} no longer has this in its scope. Check that it has no open PR for "
                f"it, and move its queue items for it to {track.upper()} unchanged."
            )
        return ownership, pages, notes

    def gaps(self) -> dict[str, dict]:
        """Return the measurement of each requirement that isn't met."""
        rows = spec_gap.measured(self.page(spec_gap.GAP))
        return {name: row for name, row in rows.items() if row["Status"] != spec_gap.MET}

    def recent_waves(self) -> list[tuple[int, dict[str, dict]]]:
        """Return the newest waves that have assignments, oldest first."""
        found = {}
        for number, name in mandate.wave_names(self.ownership["planner"], None, self.source):
            if rows := mandate.assignments(self.page(name)):
                found[number] = rows
        return sorted(found.items())[-WAVES:]


def assign(project: Project, args: argparse.Namespace) -> str:
    track, reason = args.to.lower(), " ".join(args.reason.split())
    sources = {name.lower() for name in args.sources}
    if args.files and track in {*fixed(project.ownership), NOBODY.lower()}:
        raise Refused(f"{track.upper()} can't take over files")
    if args.files and track not in project.ownership["tracks"]:
        raise Refused(f"there is no track {track.upper()}. Use add to set up a new one.")
    _, pages, notes = project.change(track, args.sections, reason, args.files, sources)
    project.write(pages)
    who = "No track needs to act on" if track == NOBODY.lower() else f"{track.upper()} answers for"
    return "\n".join([f"{who}: {', '.join(args.sections)}", *notes])


def add(project: Project, args: argparse.Namespace) -> str:
    """Check that a new track is allowed and useful, then write its files."""
    key, sources = args.track.lower(), {name.lower() for name in args.sources}
    outcome, reason = " ".join(args.outcome.split()), " ".join(args.reason.split())
    settings, on_main = project.from_main(SETTINGS), project.from_main(OWNERSHIP)
    choice = settings["authority"].get("add_track", "ask")
    limit = options(settings)["max_new_tracks"]
    added = project.ownership["tracks"].keys() - on_main["tracks"].keys()
    page = f"docs/tracks/{key.upper()}.md"
    gaps, measured = project.gaps(), spec_gap.measured(project.page(spec_gap.GAP))
    has_work = any(
        is_requirement(name) and (name in gaps or name not in measured) for name in args.covers
    )
    known = {*settings["phases"]["tik"], *RESERVED, *project.ownership["tracks"]}
    ask = (
        "the owner approves each new track. Suggest it in the wave record, and give the work to "
        "the closest track for now. Once they agree, add --words with what they said."
    )
    already = f"this TIK already added {', '.join(sorted(added)).upper() or 'none'}"
    checks = (
        (re.fullmatch(r"[a-z]+", key), f"{args.track!r} must use letters A to Z only"),
        (key not in known, f"{key.upper()} is already a track, or a name the workflow uses"),
        (project.read(page) is None, f"{page} already exists"),
        (choice != "owner", "only the owner may add a track. Suggest it in the wave record."),
        (choice != "ask" or args.words, ask),
        (len(added) < limit, f"{already}, and the limit is {limit}"),
        (outcome and reason, "give an outcome and a reason"),
        (has_work, "a new track needs a requirement that isn't met yet. Use assign for the rest."),
    )
    if found := [why for holds, why in checks if not holds]:
        raise Refused(*found)
    review = (
        "\n**Review this role** after three waves. Keep it only if it closed gaps that would "
        "have waited\notherwise.\n"
    )
    # Work out every page before writing any, so a refusal leaves nothing half done.
    ownership, pages, notes = project.change(key, args.covers, reason, args.files, sources)
    pages[ROSTER] = with_roster_row(project.page(ROSTER), key, outcome)
    pages[page] = brief(project.page(TEMPLATE), key, outcome, ownership, review)
    project.write(pages)
    covers = ", ".join(args.covers)
    taken = f" Taken from {', '.join(sorted(sources)).upper()}." if sources else ""
    lines = [
        f"Set up {key.upper()}. Changed: {', '.join(sorted(pages))}.",
        "It starts only after the owner merges the TIK PR and INTEGRATOR gives it work.",
        f"Add to the wave record: new track {key.upper()}, covering {covers}.{taken} {reason}",
        *notes,
    ]
    if args.words:
        lines.append(f"Approved by the owner: {args.words!r}")
    return "\n".join(lines)


def signs(project: Project) -> list[str]:
    """Describe each track, and point out what may need a change. SCOPE judges the rest."""
    gaps, waves = project.gaps(), project.recent_waves()
    files, found = project.source.files(), []
    newest = waves[-1][0] if waves else 0
    for track, entry in project.ownership["tracks"].items():
        if track in fixed(project.ownership):
            continue
        mine = [name for name, row in project.rows.items() if row["Track"].lower() == track]
        waiting = [name for name in mine if name in gaps]
        busy = [
            number
            for number, rows in waves
            if rows.get(track, {}).get("State", "").lower().startswith("assigned")
        ]
        found.append(
            f"track    {track.upper()}  {len(mine)} sections, {len(waiting)} open gaps, "
            f"{len(owned(entry, files))} files, assigned in {len(busy)} of the last {len(waves)} waves"
        )
        if not mine:
            found.append(f"look     {track.upper()}  it isn't responsible for anything")
        if len(waves) == WAVES and not busy:
            found.append(f"look     {track.upper()}  no work in {WAVES} waves")
        old = [
            name for name in waiting if 0 < spec_gap.waves_open(gaps[name]) <= newest - WAVES + 1
        ]
        if old:
            found.append(f"look     {track.upper()}  open for {WAVES} waves: {', '.join(old)}")
    return found


def status(project: Project) -> str:
    moved, wrong = to_review(project.parts, project.rows, project.ownership)
    lines = [f"review   {name}  {why}" for name, why in (moved | wrong).items()]
    lines += [
        f"covered  {name}  {project.rows[name]['Track']}"
        for name in project.parts
        if name not in moved | wrong
    ]
    lines += [f"removed  {name}  no longer in the spec" for name in gone(project)]
    lines += (tracks := signs(project))
    if not moved and not wrong and not any(line.startswith("look") for line in tracks):
        lines.append("Nothing needs a change. Record that, and end this stage.")
    return "\n".join(lines)


def gone(project: Project) -> list[str]:
    return [name for name in project.rows if name not in project.parts]


def check(project: Project) -> tuple[str, int]:
    moved, wrong = to_review(project.parts, project.rows, project.ownership)
    lines = [f"::warning::{name} needs a track: {why}" for name, why in moved.items()]
    lines += [f"::warning::{name} has a track, but left the spec" for name in gone(project)]
    shared = scope_problems(project.ownership, project.source.files())
    lines += [f"::error::{PAGE}: {name}: {why}" for name, why in wrong.items()]
    lines += [f"::error::{OWNERSHIP}: {why}" for why in shared]
    if not (failed := wrong or shared):
        lines.append(f"Agent scopes have no mistakes. Sections: {len(project.parts)}.")
    return "\n".join(lines), 1 if failed else 0


def parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status")
    commands.add_parser("check")
    giving, adding = commands.add_parser("assign"), commands.add_parser("add")
    giving.add_argument("sections", nargs="+", help="names from status, such as R4")
    giving.add_argument("--to", required=True, help="a track, or none if no agent needs to act")
    giving.add_argument("--reason", default="", help="why. Needed for a move, and for none")
    adding.add_argument("track", help="its key, in letters only, such as search")
    adding.add_argument("--outcome", required=True, help="what it delivers, in a few words")
    adding.add_argument("--files", nargs="+", required=True, help="files that only it may edit")
    giving.add_argument("--files", nargs="+", default=[], help="files that move with the sections")
    for command in (giving, adding):
        command.add_argument(
            "--from",
            dest="sources",
            nargs="+",
            default=[],
            metavar="TRACK",
            help="tracks that give this up. Their scope shrinks in the same step",
        )
    adding.add_argument("--covers", nargs="+", required=True, help="names from status")
    adding.add_argument("--reason", required=True, help="the evidence that no other track fits")
    adding.add_argument("--words", default="", help="the owner's words, if the settings say ask")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    args = parse(argv)
    try:
        project, code = Project(root), 0
        if args.command == "check":
            text, code = check(project)
        elif args.command == "status":
            text = status(project)
        else:
            text = {"assign": assign, "add": add}[args.command](project, args)
        print(text)
        return code
    except (OSError, KeyError, Refused, ValueError) as error:
        print("\n".join(f"scope: {line}" for line in str(error).splitlines()))
        return 1


if __name__ == "__main__":
    sys.exit(main())

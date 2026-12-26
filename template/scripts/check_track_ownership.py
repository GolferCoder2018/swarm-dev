"""Check that a pull request edits only files its track owns.

The track comes from the progress file the PR adds or changes:
docs/progress/YYYY-MM-DD-<track>-<slug>.md. Moves count as a delete plus an add, so
a track cannot move another track's file. The map is read from the base branch, so a
PR cannot grant itself files. Uses the standard library only.

Usage:
  python scripts/check_track_ownership.py --base origin/main [--branch api/search]
  python scripts/check_track_ownership.py --changes changes.txt
  python scripts/check_track_ownership.py --staged
  python scripts/check_track_ownership.py --validate

--changes works with any version control system. Each line is A, M or D, a space and a path.
Use - to read them from a pipe. For Perforce, --changelist reads them from a pending changelist.

--staged checks a Git commit before it is made. .githooks/pre-commit runs it. The track comes
from the branch name, because the progress file may not exist yet.
"""

import argparse
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAP = "docs/track_ownership.toml"
SETTINGS = "docs/coordination/settings.toml"
PROGRESS = re.compile(r"^docs/progress/\d{4}-\d{2}-\d{2}-([a-z]+)-[^/]+\.md$")


@dataclass
class Ownership:
    planner: str
    tracks: dict[str, list[str]]
    strict: set[str] = field(default_factory=set)
    hotspots: list[str] = field(default_factory=list)
    # Paths inside a track's own that it left to another track.
    excepts: dict[str, list[str]] = field(default_factory=dict)

    def owners(self, path: str) -> list[str]:
        return [
            name
            for name, patterns in self.tracks.items()
            if any(fnmatchcase(path, pattern) for pattern in patterns)
            and not any(fnmatchcase(path, left) for left in self.excepts.get(name, []))
        ]

    def is_hotspot(self, path: str) -> bool:
        return any(fnmatchcase(path, pattern) for pattern in self.hotspots)


@dataclass
class Result:
    track: str | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def load_map(text: str | None = None) -> Ownership:
    data = tomllib.loads(text or (ROOT / MAP).read_text(encoding="utf-8"))
    tracks = data["tracks"]
    return Ownership(
        planner=data["planner"],
        tracks={name: spec["owns"] for name, spec in tracks.items()},
        strict={name for name, spec in tracks.items() if spec.get("strict", False)},
        hotspots=data.get("hotspots", {}).get("paths", []),
        excepts={name: spec["except"] for name, spec in tracks.items() if "except" in spec},
    )


def check(
    changes: list[tuple[str, str]], ownership: Ownership, branch: str | None = None
) -> Result:
    """Check (status, path) pairs, where status is a Git letter such as A, M or D."""
    result = Result()
    named = {
        match.group(1)
        for status, path in changes
        if status != "D" and (match := PROGRESS.match(path))
    }
    if len(named) != 1 or not named <= ownership.tracks.keys():
        result.errors.append(
            "add a progress file for exactly one track, named "
            "docs/progress/YYYY-MM-DD-<track>-<slug>.md "
            f"(tracks: {', '.join(sorted(ownership.tracks))}); "
            f"found {', '.join(sorted(named)) or 'none'}"
        )
        return result
    result.track = track = named.pop()
    if branch and branch.split("/")[0] != track:
        result.errors.append(f"branch {branch} must start with {track}/ to match its progress file")

    check_files(changes, ownership, track, result)
    return result


def check_files(
    changes: list[tuple[str, str]], ownership: Ownership, track: str, result: Result
) -> None:
    """Add what is wrong with this track changing these files."""
    for status, path in changes:
        if match := PROGRESS.match(path):
            # Only the planner archives other tracks' progress files.
            if status == "D" and track not in (ownership.planner, match.group(1)):
                result.errors.append(f"{path}: only {ownership.planner} may remove this")
            continue
        owners = ownership.owners(path)
        if len(owners) > 1:
            result.errors.append(f"{path}: the map lists several owners: {', '.join(owners)}")
        elif owners and owners[0] != track:
            result.errors.append(f"{path}: owned by {owners[0]}, not {track}")
        elif not owners:
            shared = ownership.is_hotspot(path)
            reason = "shared hotspot, follow its rule" if shared else "not in the ownership map"
            target = result.errors if track in ownership.strict else result.warnings
            target.append(f"{path}: {reason}")


def validate(files: list[str], ownership: Ownership) -> Result:
    """Check the map itself against the files in the repository."""
    result = Result()
    if ownership.planner not in ownership.tracks:
        result.errors.append(f"planner {ownership.planner!r} is not a track")
    for name in ownership.tracks:
        if not re.fullmatch(r"[a-z]+", name):
            result.errors.append(f"track key {name!r} must use lowercase letters only")
    for path in files:
        if PROGRESS.match(path):
            continue
        owners = ownership.owners(path)
        if len(owners) > 1:
            result.errors.append(f"{path}: several owners: {', '.join(owners)}")
        elif owners and ownership.is_hotspot(path):
            result.errors.append(f"{path}: both a hotspot and owned by {owners[0]}")
        elif not owners and not ownership.is_hotspot(path):
            result.warnings.append(f"{path}: not in the ownership map")
    return result


def git(*args: str) -> list[str]:
    result = subprocess.run(["git", *args], cwd=ROOT, check=False, capture_output=True, text=True)
    if result.returncode:
        detail = (result.stderr.strip() or "no answer").splitlines()[0]
        sys.exit(
            f"ownership: git {args[0]} failed: {detail}\n"
            "Use --base with your main branch, such as --base main if there is no remote."
        )
    return [item for item in result.stdout.split("\0") if item]


def base_map(base: str) -> Ownership | None:
    """Read the map as it was where the PR branched off, or None if there was none."""
    fork = git("merge-base", base, "HEAD")[0].strip()
    if not git("ls-tree", "--name-only", "-z", fork, "--", MAP):
        return None
    return load_map("".join(git("show", f"{fork}:{MAP}")))


def changed_files(base: str) -> list[tuple[str, str]]:
    items = git("diff", "--name-status", "--no-renames", "-z", f"{base}...HEAD")
    return list(zip(items[::2], items[1::2], strict=True))


def found(*args: str) -> str:
    """Ask Git something that may have no answer."""
    result = subprocess.run(["git", *args], cwd=ROOT, check=False, capture_output=True, text=True)
    return "" if result.returncode else result.stdout.strip()


def check_staged() -> int:
    """Check the files about to be committed, using the rules where this branch left main.

    It never fetches, so it is quick and works offline. It says nothing when there is no track to
    check: on a person's own branch, while a merge is being finished, or before main exists.
    """
    track, slash, _ = found("symbolic-ref", "--quiet", "--short", "HEAD").partition("/")
    main_line = workflow().settings(ROOT)["main"]
    refs = (f"refs/remotes/origin/{main_line}", f"refs/heads/{main_line}")
    base = next((ref for ref in refs if found("rev-parse", "--verify", "--quiet", ref)), None)
    fork = found("merge-base", base, "HEAD") if base else ""
    rules = found("show", f"{fork}:{MAP}") if fork else ""
    if not slash or not rules or found("rev-parse", "--verify", "--quiet", "MERGE_HEAD"):
        return 0
    ownership = load_map(rules)
    settings = tomllib.loads(found("show", f"{fork}:{SETTINGS}"))
    choice = settings.get("commits", {}).get("outside_scope", "block")
    if track not in ownership.tracks or choice == "off":
        return 0

    items = git("diff", "--cached", "--name-status", "--no-renames", "-z")
    changes = list(zip(items[::2], items[1::2], strict=True))
    result = Result(track)
    check_files(changes, ownership, track, result)
    for status, path in changes:
        if status != "D" and (match := PROGRESS.match(path)) and match.group(1) != track:
            result.errors.append(f"{path}: names {match.group(1)}, but this branch is {track}'s")
    if not result.errors:
        return 0
    print(f"commit: this is outside {track}'s scope:", file=sys.stderr)
    for error in result.errors:
        print(f"  {error}", file=sys.stderr)
    print(
        "Take each one out with: git restore --staged <file>\n"
        "If your assignment needs it, stop and report that. CI refuses these files too.",
        file=sys.stderr,
    )
    return 0 if choice == "warn" else 1


def workflow():
    """Load the project's version control settings.

    CI runs a copy of this file from the base branch, so checking a Git PR never needs them.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import version_control

    return version_control


def listed_changes(text: str) -> list[tuple[str, str]]:
    """Read lines such as "M src/api/routes.py"."""
    found = []
    for line in filter(None, map(str.strip, text.splitlines())):
        status, _, path = line.partition(" ")
        if status not in ("A", "M", "D") or not path.strip():
            sys.exit(f"ownership: each line needs A, M or D, then a path. Found: {line}")
        path = path.strip()
        # Another spelling of a path would slip past the patterns in the map.
        if path.startswith("/") or "\\" in path or {"", ".", ".."} & set(path.split("/")):
            sys.exit(f"ownership: write the path from the project folder, like src/a.py: {path}")
        found.append((status, path))
    if not found:
        sys.exit("ownership: the list of changes is empty")
    return found


def changelist_changes(number: str) -> list[tuple[str, str]]:
    """Read the open files in a pending Perforce changelist."""
    main_line = workflow().settings(ROOT)["main"]
    result = subprocess.run(
        ["p4", "opened", "-c", number], cwd=ROOT, check=False, capture_output=True, text=True
    )
    files = re.findall(r"^(//.+?)#\d+ - (\S+) ", result.stdout, re.MULTILINE)
    if not files:
        sys.exit(f"ownership: no open files in changelist {number}. {result.stderr.strip()}")
    found = []
    for path, action in files:
        if not path.startswith(f"{main_line}/"):
            sys.exit(f"ownership: {path} isn't under {main_line}")
        status = {"add": "A", "branch": "A", "move/add": "A", "import": "A"}.get(action, "M")
        status = "D" if action in ("delete", "move/delete", "purge") else status
        found.append((status, path.removeprefix(f"{main_line}/")))
    return found


def main_map() -> Ownership | None:
    """Read the map from the main line, or None if it isn't there yet."""
    source = workflow().system(ROOT)
    version, warning = source.latest()
    if warning:
        print(f"::warning::{warning}")
    text = source.read(MAP, version)
    return load_map(text) if text else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--branch", help="PR branch, which must start with its track key")
    parser.add_argument("--changes", help="file that lists the changes, or - for a pipe")
    parser.add_argument("--changelist", help="pending Perforce changelist to check")
    parser.add_argument(
        "--staged", action="store_true", help="check a Git commit before it is made"
    )
    parser.add_argument("--validate", action="store_true", help="check the map, not a PR")
    args = parser.parse_args(argv)
    if args.staged:
        return check_staged()
    if args.validate:
        result = validate(workflow().system(ROOT).files(), load_map())
        summary = "Ownership map is valid."
    else:
        elsewhere = args.changes or args.changelist
        ownership = main_map() if elsewhere else base_map(args.base)
        if ownership is None:
            print(
                "::warning::the main line has no ownership map yet, so there is nothing to enforce"
            )
            return 0
        if args.changelist:
            changes = changelist_changes(args.changelist)
        elif args.changes:
            piped = args.changes == "-"
            text = sys.stdin.read() if piped else Path(args.changes).read_text(encoding="utf-8")
            changes = listed_changes(text)
        else:
            changes = changed_files(args.base)
        result = check(changes, ownership, args.branch)
        summary = f"Ownership check passed for track {result.track}."
    for warning in result.warnings:
        print(f"::warning::{warning}")
    for error in result.errors:
        print(f"::error::{error}")
    if not result.errors:
        print(summary)
    return 1 if result.errors else 0


if __name__ == "__main__":
    sys.exit(main())

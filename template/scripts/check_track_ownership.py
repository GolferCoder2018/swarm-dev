"""Check that a pull request edits only files its track owns.

The track comes from the progress file the PR adds or changes:
docs/progress/YYYY-MM-DD-<track>-<slug>.md. Moves count as a delete plus an add, so
a track cannot move another track's file. The map is read from the base branch, so a
PR cannot grant itself files. Uses the standard library only.

Usage:
  python scripts/check_track_ownership.py --base origin/main [--branch api/search]
  python scripts/check_track_ownership.py --validate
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
PROGRESS = re.compile(r"^docs/progress/\d{4}-\d{2}-\d{2}-([a-z]+)-[^/]+\.md$")


@dataclass
class Ownership:
    coordinator: str
    tracks: dict[str, list[str]]
    strict: set[str] = field(default_factory=set)
    hotspots: list[str] = field(default_factory=list)

    def owners(self, path: str) -> list[str]:
        return [
            name
            for name, patterns in self.tracks.items()
            if any(fnmatchcase(path, pattern) for pattern in patterns)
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
        coordinator=data["coordinator"],
        tracks={name: spec["owns"] for name, spec in tracks.items()},
        strict={name for name, spec in tracks.items() if spec.get("strict", False)},
        hotspots=data.get("hotspots", {}).get("paths", []),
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

    for status, path in changes:
        if match := PROGRESS.match(path):
            # Only the coordinator archives other tracks' progress files.
            if status == "D" and track not in (ownership.coordinator, match.group(1)):
                result.errors.append(f"{path}: only {ownership.coordinator} may remove this")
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
    return result


def validate(files: list[str], ownership: Ownership) -> Result:
    """Check the map itself against the files in the repository."""
    result = Result()
    if ownership.coordinator not in ownership.tracks:
        result.errors.append(f"coordinator {ownership.coordinator!r} is not a track")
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
    output = subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout
    return [item for item in output.split("\0") if item]


def base_map(base: str) -> Ownership | None:
    """Read the map as it was where the PR branched off, or None if there was none."""
    fork = git("merge-base", base, "HEAD")[0].strip()
    if not git("ls-tree", "--name-only", "-z", fork, "--", MAP):
        return None
    return load_map("".join(git("show", f"{fork}:{MAP}")))


def changed_files(base: str) -> list[tuple[str, str]]:
    items = git("diff", "--name-status", "--no-renames", "-z", f"{base}...HEAD")
    return list(zip(items[::2], items[1::2], strict=True))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--branch", help="PR branch, which must start with its track key")
    parser.add_argument("--validate", action="store_true", help="check the map, not a PR")
    args = parser.parse_args(argv)
    if args.validate:
        result = validate(git("ls-files", "-z"), load_map())
        summary = "Ownership map is valid."
    else:
        ownership = base_map(args.base)
        if ownership is None:
            print(
                f"::warning::{args.base} has no ownership map yet, so there is nothing to enforce"
            )
            return 0
        result = check(changed_files(args.base), ownership, args.branch)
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

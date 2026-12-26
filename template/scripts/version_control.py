"""Read the project's files and history, whichever version control system it uses.

The settings name one system in [version_control]. To add another, write a class with the
same six methods as Git, add it to SYSTEMS, and describe it in
docs/coordination/version-control.md. Reviews and CI are separate. See reviews.py.
"""

import os
import re
import tomllib
from pathlib import Path

from shared import ROOT, SETTINGS, Refused, command

SKIP = {".git", ".venv", "node_modules", "__pycache__", ".coordination", ".pytest_cache"}
FROM_FOLDER = "This was read from this folder, not from the main line."


def walk(root: Path, folder: str = "") -> list[str]:
    """List the files on disk, for systems that aren't asked which ones they track."""
    found = []
    for place, folders, names in os.walk(root / folder):
        folders[:] = sorted(set(folders) - SKIP)
        found += [(Path(place) / name).relative_to(root).as_posix() for name in sorted(names)]
    return found


class Folder:
    """Any other system. It reads this folder, so it can't tell whether main differs."""

    def __init__(self, root: Path, main: str):
        self.root, self.main = root, main

    def latest(self, strict: bool = True) -> tuple[str | None, str]:
        """Return the main line's newest version, and a warning if it may not be current.

        The version is None when only this folder can be read. With strict, a main line that
        should be there but can't be reached is refused.
        """
        return None, FROM_FOLDER

    def read(self, page: str, version: str | None) -> str | None:
        """Return a page at that version, or None if it isn't there."""
        path = self.root / page
        return path.read_text(encoding="utf-8") if path.is_file() else None

    def names(self, folder: str, version: str | None) -> list[str]:
        """List the files under a folder at that version."""
        return walk(self.root, folder)

    def files(self) -> list[str]:
        """List the project's files here, including new ones."""
        return walk(self.root)

    def task(self) -> str:
        """Return the name of the current branch or task, if the system has one."""
        return ""

    def change(self, name: str) -> str:
        """Return the exact version of a finished local change, or refuse if it isn't one."""
        raise Refused(
            "this version control system can't show a local change to this script",
            "check it yourself, then add --seen with what you saw",
        )


class Git(Folder):
    """Git, with or without a remote. Without one, it reads the local main branch."""

    def git(self, *args: str):
        return command("git", *args, root=self.root)

    def latest(self, strict: bool = True) -> tuple[str | None, str]:
        old = ""
        if self.git("remote", "get-url", "origin").returncode:
            refs = [f"refs/heads/{self.main}"]
        else:
            refs = [f"origin/{self.main}", "origin/HEAD"]
            if self.git("fetch", "--quiet", "origin").returncode:
                if strict:
                    raise Refused("can't fetch main, so the current settings are unknown")
                old = "Couldn't fetch main, so this may be out of date."
        for ref in refs:
            found = self.git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
            if not found.returncode:
                return found.stdout.strip(), old
        if strict:
            place = "the remote" if len(refs) > 1 else "this repository"
            raise Refused(f"{place} has no {self.main} branch yet. Store the setup there first.")
        return None, FROM_FOLDER

    def read(self, page: str, version: str | None) -> str | None:
        if version is None:
            return super().read(page, version)
        result = self.git("show", f"{version}:{page}")
        return None if result.returncode else result.stdout

    def names(self, folder: str, version: str | None) -> list[str]:
        if version is None:
            return super().names(folder, version)
        listed = self.git("ls-tree", "-r", "--name-only", "-z", version, "--", f"{folder}/")
        return [name for name in listed.stdout.split("\0") if name]

    def files(self) -> list[str]:
        listed = self.git("ls-files", "-z")
        if listed.returncode:
            raise Refused(f"can't list files with Git: {listed.stderr.strip()}")
        return [name for name in listed.stdout.split("\0") if name]

    def task(self) -> str:
        return self.git("branch", "--show-current").stdout.strip()

    def change(self, name: str) -> str:
        if not re.fullmatch(r"[0-9a-f]{7,64}", name):
            raise Refused(f"{name!r} isn't a commit. Give the commit that holds the change")
        found = self.git("rev-parse", "--verify", "--quiet", f"{name}^{{commit}}")
        if found.returncode:
            raise Refused(
                f"this clone has no commit {name}",
                "check it in the agent's own clone, then add --seen with what you saw",
            )
        commit, main = found.stdout.strip(), self.latest()[0]
        if not self.git("merge-base", "--is-ancestor", commit, main).returncode:
            raise Refused(f"{name} is already on {self.main}, so it isn't a new change")
        if not self.git("diff", "--quiet", f"{main}...{commit}").returncode:
            raise Refused(f"{name} changes no files")
        return commit


class Perforce(Folder):
    """Perforce (P4). The main line is a depot path, and a version is a changelist number."""

    def latest(self, strict: bool = True) -> tuple[str | None, str]:
        result = command(
            "p4", "changes", "-m", "1", "-s", "submitted", f"{self.main}/...", root=self.root
        )
        if found := re.match(r"Change (\d+) ", result.stdout):
            return found[1], ""
        problem = (result.stderr.strip() or "nothing is submitted there yet").splitlines()[0]
        if strict:
            raise Refused(f"can't read {self.main} in Perforce: {problem}")
        return None, f"Couldn't read Perforce ({problem}). {FROM_FOLDER}"

    def read(self, page: str, version: str | None) -> str | None:
        if version is None:
            return super().read(page, version)
        # p4 can report a missing file and still exit with 0.
        result = command("p4", "print", "-q", f"{self.main}/{page}@{version}", root=self.root)
        return None if result.returncode or result.stderr.strip() else result.stdout

    def names(self, folder: str, version: str | None) -> list[str]:
        if version is None:
            return super().names(folder, version)
        listed = command("p4", "files", "-e", f"{self.main}/{folder}/...@{version}", root=self.root)
        start = re.escape(self.main)
        return re.findall(rf"^{start}/(.+)#\d+ - ", listed.stdout, re.MULTILINE)


SYSTEMS = {"git": Git, "perforce": Perforce, "other": Folder}


def settings(root: Path = ROOT) -> dict:
    """Return the version control settings. Projects from before they existed use GitHub."""
    page = tomllib.loads((root / SETTINGS).read_text(encoding="utf-8"))
    return {"system": "git", "main": "main", "reviews": "github", **page.get("version_control", {})}


def problems(chosen: dict, services: set[str]) -> list[str]:
    """Return what is wrong with the settings."""
    system, main, reviews = chosen["system"], chosen["main"], chosen["reviews"]
    found = []
    if system not in SYSTEMS:
        found.append(f"system must be one of: {', '.join(SYSTEMS)}")
    if reviews not in services:
        found.append(f"reviews must be one of: {', '.join(sorted(services))}")
    if reviews == "github" and system != "git":
        found.append("reviews can be github only when system is git")
    if system == "perforce" and not re.fullmatch(r"//[^\s@#%*]*[^\s@#%*/.]", main):
        found.append("main must be a depot path, such as //depot/my-project/main")
    if system == "git" and not re.fullmatch(r"[A-Za-z0-9][\w./-]*", main):
        found.append("main must be a branch name, such as main")
    return found


def system(root: Path = ROOT) -> Folder:
    chosen = settings(root)
    if chosen["system"] not in SYSTEMS:
        raise Refused(f"unknown version control system in the settings: {chosen['system']}")
    return SYSTEMS[chosen["system"]](root, chosen["main"])

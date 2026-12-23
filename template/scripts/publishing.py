#!/usr/bin/env python3
"""Turn the owner's standing permission to publish on or off.

  check   Say whether the project is ready for it. Changes nothing.
  allow   Write it to AGENTS.md and the settings, if the project is ready.
  ask     Remove it, so agents ask before each push and PR.

With it, agents may push their own branches and open draft PRs without asking each time.
The permission belongs in AGENTS.md because agents' tools may not accept it from another
file, or from COORDINATOR.

It speaks for the owner, so only the owner decides to run allow, and the owner commits or
merges the change. Nothing here pushes, commits or changes GitHub.

Exit codes: 0 ready or done, 1 not ready, 2 wrong usage.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

if sys.version_info < (3, 11):  # noqa: UP036 - explains the problem on an older Python
    sys.exit("publishing: needs Python 3.11 or later. Try python3.12 scripts/publishing.py")

import tomllib

from shared import OWNERSHIP, ROOT, SETTINGS, Refused, command, section

TITLE = "Standing permission to publish"
OFF = "None. The owner approves each push and each PR."
SAMPLES = "The api and web tracks are samples."


def repository_name(text: str) -> str | None:
    """Return owner/name from a GitHub address or from owner/name itself."""
    found = re.fullmatch(
        r"(?:(?:https://|ssh://git@)github\.com/|git@github\.com:)?([\w.-]+/[\w.-]+?)(?:\.git)?/?",
        text.strip(),
    )
    return found[1] if found else None


def github(path: str) -> tuple[object, str]:
    """Return GitHub's answer, or None and the reason."""
    result = command("gh", "api", path)
    if not result.returncode:
        return json.loads(result.stdout), ""
    return None, (result.stderr.strip() or "no answer").splitlines()[-1].removeprefix("gh: ")


def check_repository(name: str) -> tuple[dict | None, list[tuple[str, str]]]:
    """Ask GitHub about a repository. Returns its facts, and what is ready or missing."""
    repo, error = github(f"repos/{name}")
    if repo is None:
        advice = "Create it on GitHub, or sign in with gh auth login"
        return None, [("missing", f"can't read {name} on GitHub: {error}. {advice}")]
    name, branch = repo["full_name"], repo["default_branch"]
    facts = {
        "name": name,
        "branch": branch,
        "public": not repo["private"],
        "clone_url": repo["clone_url"],
        "ssh_url": repo["ssh_url"],
    }
    found = [("ok", f"{name} is on GitHub")]
    rights = repo.get("permissions") or {}
    if repo["archived"]:
        found.append(("missing", f"{name} is archived, so nothing can be pushed to it"))
    elif not rights.get("push"):
        found.append(("missing", f"this GitHub account can't push to {name}"))
    elif not rights.get("admin"):
        found.append(("missing", f"this account doesn't administer {name}. Ask someone who does."))
    else:
        found.append(("ok", "this GitHub account administers it and can push"))
    if facts["public"]:
        found.append(("warning", f"{name} is public, so everyone can read what agents push"))
    else:
        found.append(("ok", "it is private"))
    found.append(check_protection(name, branch))
    return facts, found


def check_protection(name: str, branch: str) -> tuple[str, str]:
    """Say whether GitHub would stop a direct push to the main branch."""
    where = quote(branch, safe="")
    known, error = github(f"repos/{name}/branches/{where}")
    rules, refused = github(f"repos/{name}/rules/branches/{where}")
    if (known or {}).get("protected") or any(r["type"] == "pull_request" for r in rules or []):
        return "ok", f"{branch} is protected"
    if "Upgrade" in refused:
        fix = "GitHub needs a paid plan to protect it in a private repository"
    elif known is None:
        fix = f"check it after the first push ({error})"
    else:
        fix = "require pull requests and passing checks in the repository's settings"
    return "warning", f"{branch} isn't protected, so only rules keep agents off it: {fix}"


def check_project(root: Path) -> list[tuple[str, str]]:
    """Check that each agent has its own track, so its branches have a name."""
    text = (root / OWNERSHIP).read_text(encoding="utf-8")
    ownership = tomllib.loads(text)
    tracks = ownership["tracks"].keys() - {ownership["planner"], "architecture"}
    if SAMPLES in text or not tracks:
        return [("missing", f"your own tracks aren't in {OWNERSHIP} yet")]
    return [("ok", f"tracks are set: {', '.join(sorted(tracks))}")]


def permission(facts: dict) -> str:
    """Write the permission in the owner's words. It names one repository and its limits."""
    name, branch = facts["name"], facts["branch"]
    if facts["public"]:
        place = "It is public. I accept that everyone can read this project's code there."
    else:
        place = "It is private, and I trust it as a destination for this project's code."
    return f"""\
I administer https://github.com/{name}.
{place}

For assigned work, once your checks pass, you may do these without asking me again:

- Push any commit to a branch in that repository that starts with your own track key and a
  slash, such as `integrator/tik-1`.
- Open a draft PR from that branch to `{branch}`, and update it.

This covers future commits and branches. It doesn't cover force pushes, pushing to
`{branch}`, merging, deploying, spending money, using real data, changing access or deleting
data. Never push secrets or personal data.

Only I change this section. Don't edit it unless I ask you for that exact change."""


def replace_once(path: Path, pattern: str, text: str) -> None:
    before = path.read_text(encoding="utf-8")
    after, count = re.subn(pattern, lambda _: text, before, flags=re.MULTILINE | re.DOTALL)
    if count != 1:
        raise Refused(f"{path.name} no longer has the part this script edits")
    path.write_text(after, encoding="utf-8")


def write(root: Path, facts: dict | None) -> None:
    """Write the permission, or remove it, in both places that mention it."""
    body, choice = (permission(facts), "allowed") if facts else (OFF, "ask")
    replace_once(root / "AGENTS.md", rf"^## {TITLE}\n.*?(?=^## |\Z)", f"## {TITLE}\n\n{body}\n\n")
    replace_once(root / SETTINGS, r'^open_draft_pr = "\w+"$', f'open_draft_pr = "{choice}"')


def check(root: Path) -> tuple[dict | None, list[tuple[str, str]]]:
    found = check_project(root)
    origin = command("git", "remote", "get-url", "origin", root=root)
    name = repository_name(origin.stdout) if not origin.returncode else None
    if not name:
        problem = "this folder isn't connected to a repository on github.com"
        return None, [*found, ("missing", f"{problem}. Add it with git remote add origin.")]
    facts, more = check_repository(name)
    return facts, found + more


def current(root: Path) -> str:
    return section((root / "AGENTS.md").read_text(encoding="utf-8"), TITLE)


def run(args: argparse.Namespace, root: Path) -> int:
    if args.command == "ask":
        write(root, None)
        print("Off. Agents ask before each push and PR. The owner commits or merges this.")
        return 0
    facts, found = check(root)
    missing = [text for state, text in found if state == "missing"]
    if args.command == "allow" and facts and facts["public"] and not args.public:
        missing.append("add --public if the owner accepts that everyone can read every push")
        found.append(("missing", missing[-1]))
    if not current(root):
        missing.append(f"AGENTS.md has no section called {TITLE!r}. Copy it from the template")
        found.append(("missing", missing[-1]))
    elif args.command == "check" and facts and current(root) not in (OFF, permission(facts)):
        missing.append(
            "the permission in AGENTS.md no longer matches the repository. Ask the owner"
        )
        found.append(("missing", missing[-1]))
    for state, text in found:
        print(f"{state:<9}{text}")
    if missing:
        print("Not ready. Nothing was changed.")
        return 1
    if args.command == "check":
        print(f"Ready. The standing permission is {'off' if current(root) == OFF else 'on'}.")
        return 0
    write(root, facts)
    print(f"On, in AGENTS.md and {SETTINGS}. The owner reads it, then commits or merges it.")
    return 0


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")
    commands.add_parser("check", help="say whether the project is ready")
    allow = commands.add_parser("allow", help="write the permission, if the project is ready")
    allow.add_argument("--public", action="store_true", help="the owner accepts public pushes")
    commands.add_parser("ask", help="remove the permission")
    try:
        return run(parser.parse_args(argv), root)
    except Refused as error:
        print(f"publishing: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

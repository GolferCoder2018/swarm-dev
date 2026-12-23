#!/usr/bin/env python3
"""Turn the owner's standing permission to publish on or off.

  check   Say whether the project is ready for it. Changes nothing.
  allow   Write it to AGENTS.md and the settings, if the project is ready.
  ask     Remove it, so agents ask before each push and PR.
  protection
          Say whether anything would stop a merge the owner didn't approve.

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

from shared import OWNERSHIP, ROOT, SETTINGS, Refused, command, section, set_permission
from version_control import settings

TITLE = "Standing permission to publish"
OFF = "None. The owner approves each push and each PR."
PLAN = "a private repository needs a paid GitHub plan for this. Upgrade, or make it public"
# How projects work until the owner chooses otherwise.
UNPROTECTED = {"blocked_by": "rules", "agent_account": ""}
LOGIN = r"[A-Za-z0-9](?:-?[A-Za-z0-9]){0,38}"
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


def check_repository(
    name: str, chosen: dict[str, str]
) -> tuple[dict | None, list[tuple[str, str]]]:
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
    found += check_protection(name, branch, chosen)
    return facts, found


def protection(root: Path) -> dict[str, str]:
    """Return who blocks a merge the owner didn't approve, and which account agents use."""
    page = tomllib.loads((root / SETTINGS).read_text(encoding="utf-8"))
    return {**UNPROTECTED, **page.get("main_protection", {})}


def protection_problems(chosen: dict[str, str]) -> list[str]:
    found = []
    if chosen["blocked_by"] not in ("host", "rules"):
        found.append("blocked_by must be host or rules")
    if chosen["agent_account"] and not re.fullmatch(LOGIN, chosen["agent_account"]):
        found.append("agent_account must be a GitHub user name, without @ or an email address")
    return found


def review_rules(name: str, branch: str) -> tuple[dict | None, str]:
    """Return what GitHub requires before a merge, from rulesets and branch protection.

    The first value is None if nothing requires a pull request. Then the second says why.
    """
    where = quote(branch, safe="")
    rules, refused = github(f"repos/{name}/rules/branches/{where}")
    classic, error = github(f"repos/{name}/branches/{where}/protection")
    if "Upgrade" in refused + error:
        return None, PLAN
    found, bypass = [], set()
    for rule in rules or []:
        if rule["type"] == "pull_request":
            found.append(rule.get("parameters") or {})
            ruleset, _ = github(f"repos/{name}/rulesets/{rule.get('ruleset_id')}")
            if "bypass_actors" not in (ruleset or {}):
                bypass.add("accounts GitHub didn't name")
                continue
            for actor in ruleset["bypass_actors"] or []:
                # Role 5 is the repository's administrators. The agents' account can't be one.
                if (actor["actor_type"], actor["actor_id"]) != ("RepositoryRole", 5):
                    bypass.add(actor["actor_type"])
    if reviews := (classic or {}).get("required_pull_request_reviews"):
        found.append(
            {
                **reviews,
                "dismiss_stale_reviews_on_push": reviews.get("dismiss_stale_reviews"),
                "require_code_owner_review": reviews.get("require_code_owner_reviews"),
            }
        )
        for kind, actors in (reviews.get("bypass_pull_request_allowances") or {}).items():
            bypass |= {actor.get("login") or kind for actor in actors}
    if not found:
        known, _ = github(f"repos/{name}/branches/{where}")
        return None, (
            "require pull requests with your approval in the repository's settings"
            if known
            else "protect it after the first push"
        )

    def on(*keys: str) -> bool:
        return any(rule.get(key) for rule in found for key in keys)

    return {
        "approvals": max(rule.get("required_approving_review_count") or 0 for rule in found),
        "fresh": on("dismiss_stale_reviews_on_push", "require_last_push_approval"),
        "code_owner": on("require_code_owner_review"),
        "bypass": bypass,
    }, ""


def check_protection(name: str, branch: str, chosen: dict[str, str]) -> list[tuple[str, str]]:
    """Say whether GitHub would stop a merge the owner didn't approve.

    What is lacking is only a warning, unless the owner chose to have the host block it.
    """
    rules, why = review_rules(name, branch)
    lacking, found = [], []
    if rules is None:
        lacking.append(f"nothing blocks a merge into {branch}: {why}")
    else:
        found.append(("ok", f"{branch} needs a pull request"))
        if not rules["approvals"]:
            lacking.append(f"{branch} can be merged into without an approval")
        elif not rules["fresh"]:
            lacking.append(
                "an agent could push more after your approval, then merge. Dismiss approvals "
                "when new commits are pushed"
            )
        if rules["approvals"] and not rules["code_owner"]:
            found.append(
                (
                    "warning",
                    "anyone who can push may approve. Require code owners to if that isn't you",
                )
            )
    if agent := chosen["agent_account"]:
        rights, error = github(f"repos/{name}/collaborators/{agent}/permission")
        if rights is None:
            lacking.append(f"can't check what {agent} may do in {name}: {error}")
        elif rights["permission"] == "admin":
            lacking.append(f"{agent} administers {name}, so it can get past the protection")
        elif rights["permission"] != "write":
            lacking.append(f"{agent} can't push to {name}")
        else:
            found.append(("ok", f"agents use {agent}, which can push but isn't an administrator"))
        if rules and agent in rules["bypass"]:
            lacking.append(f"{agent} is allowed to bypass the protection")
    else:
        lacking.append(
            "agents share your GitHub account, so GitHub can't tell their merges from yours"
        )
    if rules and (others := rules["bypass"] - {agent}):
        found.append(("warning", f"these may bypass the protection: {', '.join(sorted(others))}"))
    state = "missing" if chosen["blocked_by"] == "host" else "warning"
    return found + [(state, text) for text in lacking]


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


def write(root: Path, facts: dict | None) -> None:
    """Write the permission, or remove it, in both places that mention it."""
    body, choice = (permission(facts), "allowed") if facts else (OFF, "ask")
    set_permission(root, TITLE, body, "open_draft_pr", choice)


def connected(root: Path) -> str | None:
    """Return owner/name of the GitHub repository this folder pushes to."""
    origin = command("git", "remote", "get-url", "origin", root=root)
    return repository_name(origin.stdout) if not origin.returncode else None


def check(root: Path) -> tuple[dict | None, list[tuple[str, str]]]:
    found = check_project(root)
    if settings(root)["reviews"] != "github":
        return None, [*found, ("missing", "only a GitHub repository can be checked, so agents ask")]
    chosen = protection(root)
    if wrong := protection_problems(chosen):
        return None, [*found, *(("missing", f"{SETTINGS}: {text}") for text in wrong)]
    name = connected(root)
    if not name:
        problem = "this folder isn't connected to a repository on github.com"
        return None, [*found, ("missing", f"{problem}. Add it with git remote add origin.")]
    facts, more = check_repository(name, chosen)
    return facts, found + more


def show_protection(root: Path) -> int:
    """Print only what would stop a merge the owner didn't approve."""
    chosen = protection(root)
    if wrong := protection_problems(chosen):
        raise Refused(*wrong)
    name = connected(root) if settings(root)["reviews"] == "github" else None
    if name:
        repo, error = github(f"repos/{name}")
        if repo is None:
            raise Refused(f"can't read {name} on GitHub: {error}")
        found = check_protection(repo["full_name"], repo["default_branch"], chosen)
    else:
        page = "docs/coordination/version-control.md"
        print(f"Not checked. This works only with GitHub. Check it yourself, as {page} says.")
        return 1
    for state, text in found:
        print(f"{state:<9}{text}")
    if all(state != "missing" for state, _ in found) and chosen["blocked_by"] == "host":
        print(
            "GitHub's settings should block an unapproved merge. No real project has tested this yet."
        )
        print("Confirm it once: have the agents' account try to merge a harmless pull request.")
        return 0
    if chosen["blocked_by"] == "host":
        print(
            "Not in place yet. Until it is, only the rules in AGENTS.md keep agents from merging."
        )
        return 1
    print("The settings rely on the rules in AGENTS.md to keep agents from merging.")
    return 0


def current(root: Path) -> str:
    return section((root / "AGENTS.md").read_text(encoding="utf-8"), TITLE)


def run(args: argparse.Namespace, root: Path) -> int:
    if args.command == "protection":
        return show_protection(root)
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
    commands.add_parser("protection", help="say whether an unapproved merge is blocked")
    try:
        return run(parser.parse_args(argv), root)
    except Refused as error:
        print(f"publishing: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

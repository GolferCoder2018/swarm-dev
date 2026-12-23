#!/usr/bin/env python3
"""Check the machines the project runs on, and whether agents may deploy to test ones.

  check   Say whether each target is ready. Changes nothing.
  allow   Let agents deploy to the test targets without asking each time, if they are ready.
  ask     Take that away, so agents ask before each deployment.

Targets are in docs/coordination/targets.toml. A target marked production always needs the
owner, whatever is set here. This script never deploys. For an SSH target it only tests that
it can sign in.

The permission speaks for the owner, so only the owner decides to run allow, and the owner
commits or merges the change.

Exit codes: 0 ready or done, 1 not ready, 2 wrong usage.
"""

import argparse
import ipaddress
import re
import shlex
import sys
from pathlib import Path

if sys.version_info < (3, 11):  # noqa: UP036 - explains the problem on an older Python
    sys.exit("targets: needs Python 3.11 or later. Try python3.12 scripts/targets.py")

import tomllib

from shared import ROOT, Refused, command, section, set_permission

PAGE = "docs/coordination/targets.toml"
TITLE = "Standing permission to deploy to test machines"
OFF = "None. The owner approves each deployment."
KINDS = ("local", "ssh", "other")
COMMANDS = ("deploy", "check", "undo")


def is_address(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def problems(targets: dict) -> list[str]:
    """Return what is wrong with the settings, without contacting any machine."""
    found = [] if targets else ["there are no targets"]
    for name, target in targets.items():
        if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
            found.append(f"{name!r} must use lowercase letters, numbers and dashes")
        if extra := target.keys() - {"kind", "host", "production", *COMMANDS}:
            found.append(f"{name}: unknown setting {', '.join(sorted(extra))}")
        if target.get("kind") not in KINDS:
            found.append(f"{name}: kind must be one of: {', '.join(KINDS)}")
        if type(target.get("production")) is not bool:
            found.append(f"{name}: production must be true or false")
        host = target.get("host", "")
        if target.get("kind") != "ssh":
            if host:
                found.append(f"{name}: only an ssh target has a host")
        elif is_address(host) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", host):
            found.append(
                f"{name}: host must be a name from ~/.ssh/config, without a user or address"
            )
        for part in COMMANDS:
            text = target.get(part, "")
            if not isinstance(text, str) or "\n" in text or "`" in text:
                found.append(f"{name}: {part} must be one line, without backquotes")
    return found


def load(root: Path) -> dict:
    try:
        targets = tomllib.loads((root / PAGE).read_text(encoding="utf-8")).get("targets", {})
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise Refused(f"can't read {PAGE}: {error}") from error
    if found := problems(targets):
        raise Refused(*found)
    return targets


def can_sign_in(host: str) -> str | None:
    """Return why SSH can't sign in without a password, or None if it can."""
    result = command("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "--", host, "true")
    if not result.returncode:
        return None
    return (result.stderr.strip() or "no answer").splitlines()[-1]


def check_target(name: str, target: dict, root: Path) -> list[tuple[str, str]]:
    """Say what is ready or missing for one target."""
    found = []
    for part in COMMANDS:
        text = target.get(part, "").strip()
        if not text:
            advice = ", so a bad deployment is hard to reverse" if part == "undo" else " yet"
            state = "warning" if part == "undo" else "missing"
            found.append((state, f"{name} has no {part} command{advice}"))
            continue
        try:
            program = shlex.split(text)[0]
        except ValueError as error:
            found.append(("missing", f"{name}: the {part} command can't be read: {error}"))
            continue
        if "/" in program and not (root / program).exists():
            found.append(("missing", f"{name}: {program} doesn't exist"))
    if target["kind"] == "ssh":
        if problem := can_sign_in(target["host"]):
            found.append(("missing", f"{name}: can't sign in to {target['host']}: {problem}"))
        else:
            found.append(("ok", f"{name}: SSH can sign in to {target['host']}"))
    if all(state != "missing" for state, _ in found):
        about = "production, so the owner approves each deployment"
        found.append(("ok", f"{name} is ready ({about if target['production'] else 'test'})"))
    return found


def permission(targets: dict) -> str:
    """Write the permission in the owner's words. It names each machine and command."""
    lines = []
    for name, target in targets.items():
        if target["production"]:
            continue
        where = f"SSH host `{target['host']}`" if target["kind"] == "ssh" else target["kind"]
        undo = f"`{target['undo']}`" if target.get("undo") else "none, so stop and tell me"
        lines.append(
            f"- **{name}** ({where}). Deploy: `{target['deploy']}`. Check: `{target['check']}`. "
            f"Undo: {undo}."
        )
    machines = "\n".join(lines)
    return f"""\
When your assignment says to deploy, you may deploy to these test machines without asking me
again. None of them is production.

{machines}

Deploy only a commit that is on the main branch and whose CI passed. Run only these commands.
Then run the check, and report the commit and the result. If the check fails, undo it.

This covers future commits. It doesn't cover production, any other machine or command, changing
access or secrets, spending money, using real data or deleting data.

Only I change this section. Don't edit it unless I ask you for that exact change."""


def current(root: Path) -> str:
    return section((root / "AGENTS.md").read_text(encoding="utf-8"), TITLE)


def write(root: Path, targets: dict | None) -> None:
    body, choice = (permission(targets), "allowed") if targets else (OFF, "ask")
    set_permission(root, TITLE, body, "deploy_test", choice)


def check(root: Path) -> tuple[dict, list[tuple[str, str]]]:
    """Return the test targets, and what is ready or missing for every target."""
    targets = load(root)
    found = [line for name in targets for line in check_target(name, targets[name], root)]
    return {name: t for name, t in targets.items() if not t["production"]}, found


def run(args: argparse.Namespace, root: Path) -> int:
    if args.command == "ask":
        write(root, None)
        print("Off. Agents ask before each deployment. The owner commits or merges this.")
        return 0
    targets, found = check(root)
    if args.command == "allow" and not targets:
        found.append(("missing", "every target is production, so the owner approves each one"))
    if not current(root):
        found.append(("missing", f"AGENTS.md has no section called {TITLE!r}. Copy the template's"))
    elif args.command == "check" and current(root) != OFF:
        ready = all(target.get("deploy") and target.get("check") for target in targets.values())
        if not ready or current(root) != permission(targets):
            text = "the permission in AGENTS.md no longer matches the targets. Ask the owner"
            found.append(("missing", text))
    for state, text in found:
        print(f"{state:<9}{text}")
    if any(state == "missing" for state, _ in found):
        print("Not ready. Nothing was changed.")
        return 1
    if args.command == "check":
        print(f"Ready. Standing permission is {'off' if current(root) == OFF else 'on'}.")
        return 0
    write(root, targets)
    print(f"On for {', '.join(targets)}. The owner reads AGENTS.md, then commits or merges it.")
    return 0


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")
    commands.add_parser("check", help="say whether each target is ready")
    commands.add_parser("allow", help="let agents deploy to test targets without asking")
    commands.add_parser("ask", help="take that away")
    try:
        return run(parser.parse_args(argv), root)
    except Refused as error:
        for reason in error.reasons:
            print(f"targets: {reason}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

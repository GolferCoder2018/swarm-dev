"""Turn a set of answers into a new repository."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

import features
from questions import (
    QUESTIONS,
    SYSTEMS,
    applies,
    contact_hours,
    deploy_targets,
    machines,
    publishing,
    time_zone,
    track_key,
    track_paths,
    version_control_of,
)

from assistants import assistant_page

SWARM_DEV = Path(__file__).resolve().parents[1]
TEMPLATE = SWARM_DEV / "template"
VERSION_CONTROL = SWARM_DEV / "version-control"
HOOK = SWARM_DEV / "hooks/refresh.json"
HOOK_PAGES = {"codex": ".codex/hooks.json", "claude": ".claude/settings.json"}


class WizardError(Exception):
    """A problem the person or agent can fix."""


def cell(text: str) -> str:
    """Make text safe for one Markdown table cell."""
    return " ".join(text.split()).replace("|", "\\|")


def line(text: str) -> str:
    return " ".join(text.split())


def bullets(entries: list[str]) -> str:
    return "\n".join(f"- {line(entry)}" for entry in entries)


def quoted(value: str | int | bool | list[str]) -> str:
    """Write text, a number or a list of text as TOML."""
    return json.dumps(value, ensure_ascii=False)


def open_link(page: str) -> str:
    folder = "" if page.startswith("docs/") else "docs/"
    return f"Not decided yet. See the [open questions]({folder}decisions.md#open-questions)."


class Project:
    def __init__(self, root: Path, answers: dict):
        self.root = root
        self.answers = answers
        self.tracks = [
            {**track, "key": track_key(track["name"]), "paths": track_paths(track)}
            for track in answers["tracks"]
        ]

    def fill(self, page: str, *changes: tuple[str, str]) -> None:
        """Replace template text. Each piece must appear once, so a template change is noticed."""
        path = self.root / page
        text = path.read_text(encoding="utf-8")
        for old, new in changes:
            if text.count(old) != 1:
                raise WizardError(f"template/{page} no longer contains {old!r} exactly once")
            text = text.replace(old, new)
        path.write_text(text, encoding="utf-8")

    def text(self, question: str, page: str) -> str:
        return self.answers.get(question, "").strip() or open_link(page)

    def write(self) -> None:
        self.root_files()
        self.architecture()
        self.guide()
        self.requirements()
        self.roadmap()
        self.decisions()
        self.coordination()
        self.targets()
        self.version_control()
        self.track_files()
        self.scripts()

    def root_files(self) -> None:
        run = self.answers.get("run_command")
        self.fill(
            "README.md",
            ("<Project name>", line(self.answers["name"])),
            ("<One sentence: what this is and who it is for.>", line(self.answers["summary"])),
            (
                (
                    "<Two or three sentences: the change this makes for its users, and the question "
                    "it helps\nthem answer. When a choice is unclear, pick the option that serves "
                    "this.>"
                ),
                self.answers["north_star"].strip()
                + "\n\nWhen a choice is unclear, pick the option that serves this.",
            ),
            ("<what to refuse, even when it looks useful>", line(self.answers["never"])),
            (
                "<How to run the project locally.>",
                f"Run it locally:\n\n```bash\n{run.strip()}\n```"
                if run
                else "There is no code yet.",
            ),
        )
        contact = self.answers.get("security_contact")
        self.fill(
            "SECURITY.md",
            (
                (
                    "Don't open a public issue. Contact <private channel> with the steps to reproduce "
                    "it and\nits likely impact. Expect a reply within <time>."
                ),
                f"Don't open a public issue. Contact {line(contact)} with the steps to reproduce "
                "it and\nits likely impact."
                if contact
                else f"Don't open a public issue. Where to report it: {open_link('SECURITY.md')}",
            ),
            ("<Which versions get fixes.>", "There is no release yet."),
        )
        if self.answers.get("license") == "MIT":
            text = (SWARM_DEV / "LICENSE").read_text(encoding="utf-8")
            notice = f"Copyright (c) {date.today().year} {line(self.answers['license_holder'])}"
            text = re.sub(r"^Copyright .*$", lambda _: notice, text, flags=re.MULTILINE)
            (self.root / "LICENSE").write_text(text, encoding="utf-8")

    def architecture(self) -> None:
        page = "docs/architecture.md"
        if source := self.answers.get("architecture_file"):
            text = Path(source).expanduser().read_text(encoding="utf-8").strip()
            if not re.search(r"^# ", text, re.MULTILINE):
                text = f"# Architecture\n\n{text}"
            (self.root / page).write_text(text + "\n", encoding="utf-8")
            return
        services = self.answers.get("services")
        rows = "\n".join(
            f"| {t['key'].upper()} | {cell(t['covers'])} | {t['key'].upper()} |"
            for t in self.tracks
        )
        self.fill(
            page,
            (
                "<The main parts, and how data moves between them.>",
                self.text("architecture", page),
            ),
            ("| <part> | <what it does> | <track> |", rows),
            ("<Languages, frameworks and versions, and why.>", self.text("stack", page)),
            (
                "- <service, what it is for, and what happens when it is down>",
                bullets(services) if services else "None planned.",
            ),
            (
                "<What is stored, where, how sensitive it is and how long it is kept.>",
                self.text("data", page),
            ),
        )

    def guide(self) -> None:
        page = "docs/repository-guide.md"
        run, rules = self.answers.get("run_command"), self.answers.get("rules")
        self.fill(
            page,
            ("<Languages, versions and services you need.>", self.text("stack", page)),
            (
                "<Commands and the address to open.>",
                f"```bash\n{run.strip()}\n```" if run else "There is no code yet.",
            ),
            ("<product code>", "Product code, with one folder per track"),
            (
                (
                    "- <a domain rule every change must keep, and why>\n"
                    "- <a security or privacy rule>\n"
                    "- <a dependency or performance limit>"
                ),
                bullets(rules) if rules else "None recorded yet.",
            ),
            (
                "<Steps, who approves, how to check it worked and how to undo it.>",
                self.text("release", page),
            ),
        )

    def requirements(self) -> None:
        path = self.root / "docs/requirements.md"
        intro, found, _ = path.read_text(encoding="utf-8").partition("## R1 ")
        if not found:
            raise WizardError("template/docs/requirements.md no longer has an R1 section")
        parts = []
        for number, need in enumerate(self.answers["requirements"], 1):
            failure = line(need.get("failure") or "") or "Not decided yet."
            parts.append(
                f"## R{number} — {line(need['name'])}\n\n- **Must:** {line(need['must'])}\n"
                f"- **Check:** {line(need['check'])}\n- **Failure case:** {failure}\n"
                "- **Decided in:** D1\n"
            )
        path.write_text(intro + "\n".join(parts), encoding="utf-8")

    def roadmap(self) -> None:
        rows = []
        for number, step in enumerate(self.answers["milestones"], 1):
            waits = step.get("depends_on") or []
            rows.append(
                f"| M{number} | {cell(step['outcome'])} "
                f"| {track_key(step.get('track') or '').upper() or 'Not assigned'} "
                f"| {'Blocked by ' + ', '.join(waits) if waits else 'Open'} "
                f"| {', '.join(waits) or 'None'} | {step.get('target') or 'None'} "
                f"| {cell(step['check'])} | None yet |"
            )
        self.fill(
            "docs/roadmap.md",
            (
                (
                    "| M1 | <what a user can do> | <track> | <state> | <IDs or none> | <date or none> "
                    "| <action and visible result> | <link> |"
                ),
                "\n".join(rows),
            ),
            ("<commit>", "not recorded yet"),
            ("<number>", "none"),
            (
                "| <TRACK> | <what works now> | <what doesn't> |",
                "\n".join(
                    f"| {t['key'].upper()} | Nothing yet | Everything |" for t in self.tracks
                ),
            ),
        )
        self.fill(
            "docs/known_gaps.md",
            (
                "| K1 | <what is wrong> | <who it affects> | <or none> | <evidence> |",
                "| — | None recorded yet | | | |",
            ),
        )
        self.fill(
            "docs/reviews/README.md",
            (
                "| <date> | <link> | <accepted findings, or none> |",
                "| — | None yet | — |",
            ),
        )

    def open_questions(self) -> list[tuple[str, str]]:
        has_spec = "architecture_file" in self.answers
        waiting = [
            (question.ask, question.needed_for)
            for question in QUESTIONS
            if question.needed_for
            and question.id not in self.answers
            and applies(question, self.answers)
            and not (has_spec and question.id in ("architecture", "data"))
        ]
        waiting += [
            (f"R{number}: what should happen when it fails?", f"Building R{number}")
            for number, need in enumerate(self.answers["requirements"], 1)
            if not need.get("failure")
        ]
        waiting += [
            (f"Does this work here? {name} is untested", "Relying on it")
            for name in features.untested(self.answers)
        ]
        return waiting

    def decisions(self) -> None:
        today = date.today().isoformat()
        decided = [f"| D1 | {today} | Set up the project with the first requirements | Approved |"]
        decided += [
            f"| D{number} | {today} | Assumed during setup: {cell(text)} | Proposed |"
            for number, text in enumerate(self.answers.get("assumptions", []), 2)
        ]
        questions = [
            f"| Q{number} | {cell(ask)} | {cell(needed)} |"
            for number, (ask, needed) in enumerate(self.open_questions(), 1)
        ]
        gates = [
            f"| G{number} | {cell(gate['blocks'])} | {cell(gate['evidence'])} | Owner | Open |"
            for number, gate in enumerate(self.answers.get("gates", []), 1)
        ]
        self.fill(
            "docs/decisions.md",
            (
                "| D1 | <date> | <what was decided, and why> | <proposed, approved or deferred> |",
                "\n".join(decided),
            ),
            (
                "| Q1 | <what is undecided> | <the work that waits on it> |",
                "\n".join(questions) or "| — | None | — |",
            ),
            (
                "| G1 | <item or release> | <observable proof> | Owner | Open |",
                "\n".join(gates) or "| — | None recorded yet | — | Owner | — |",
            ),
        )

    def coordination(self) -> None:
        name = line(self.answers.get("coordinator", ""))
        hours = self.answers.get("contact_hours")
        start, end = contact_hours(hours) if hours else (None, None)
        changes = {
            'assistant = "none"': name,
            'start = "00:00"': start,
            'end = "24:00"': end,
            'time_zone = "UTC"': time_zone(self.answers["time_zone"]) if hours else None,
            'days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]': (
                self.answers.get("contact_days")
            ),
            "urgent = []": self.answers.get("urgent_messages"),
            'blocked_by = "rules"': self.answers.get("main_protection"),
            'agent_account = ""': line(self.answers.get("agent_account", "")),
            "max_parallel_tok = 3": self.answers.get("parallel_tracks"),
            "every_minutes = 5": self.answers.get("check_minutes"),
            "stalled_after_minutes = 30": self.answers.get("stalled_minutes"),
            "refresh_mandate_after_minutes = 120": self.answers.get("refresh_minutes"),
            'send = ["phase_update", "decision_request", "merge_notice", "scorecard"]': (
                self.answers.get("reports")
            ),
        }
        self.fill(
            "docs/coordination/settings.toml",
            *(
                (old, f"{old.partition(' = ')[0]} = {quoted(new)}" if new else old)
                for old, new in changes.items()
            ),
        )
        for tool in self.answers.get("agent_tools", []):
            page = self.root / HOOK_PAGES[tool]
            page.parent.mkdir(exist_ok=True)
            shutil.copyfile(HOOK, page)
        if name:
            page = "docs/coordination/assistant.md"
            if known := assistant_page(name):
                shutil.copyfile(known, self.root / page)
            else:
                self.fill(page, ("# Assistant: <name>", f"# Assistant: {name}"))

    def version_control(self) -> None:
        """Describe the chosen system, and take out what only works with another one."""
        chosen = version_control_of(self.answers)
        if chosen == "github":
            return
        system, reviews = SYSTEMS[chosen]
        self.fill(
            "docs/coordination/settings.toml",
            ('system = "git"', f"system = {quoted(system)}"),
            ('main = "main"', f"main = {quoted(self.answers.get('depot_path', 'main'))}"),
            ('reviews = "github"', f"reviews = {quoted(reviews)}"),
        )
        text = (VERSION_CONTROL / f"{chosen}.md").read_text(encoding="utf-8")
        text = text.replace("(../template/docs/coordination/", "(")
        page = self.root / "docs/coordination/version-control.md"
        page.write_text(text, encoding="utf-8")
        shutil.rmtree(self.root / ".github")
        if system != "git":
            shutil.rmtree(self.root / ".githooks")
        if system == "perforce":
            (self.root / ".gitignore").rename(self.root / ".p4ignore")

    def targets(self) -> None:
        if not (targets := deploy_targets(self.answers)):
            return
        path = self.root / machines.PAGE
        intro, found, _ = path.read_text(encoding="utf-8").partition("[targets.local]")
        if not found:
            raise WizardError(f"template/{machines.PAGE} no longer has its first target")
        order = ("kind", "host", "production", *machines.COMMANDS)
        entries = []
        for name, target in targets.items():
            settings = {**dict.fromkeys(machines.COMMANDS, ""), **target}
            lines = [f"{key} = {quoted(settings[key])}" for key in order if key in settings]
            entries.append("\n".join([f"[targets.{name}]", *lines]) + "\n")
        path.write_text(intro + "\n".join(entries), encoding="utf-8")

    def track_files(self) -> None:
        tracks = self.root / "docs/tracks"
        for sample in ("API.md", "WEB.md"):
            (tracks / sample).unlink()
        template = (tracks / "TRACK_TEMPLATE.md").read_text(encoding="utf-8")
        block = re.search(r"```markdown\n(.*?)```", template, re.DOTALL)
        if not block:
            raise WizardError("template/docs/tracks/TRACK_TEMPLATE.md has no brief to copy")
        for track in self.tracks:
            name = track["key"].upper()
            owned = ", ".join(f"`{path}`" for path in track["paths"])
            page = f"docs/tracks/{name}.md"
            (self.root / page).write_text(block.group(1), encoding="utf-8")
            self.fill(
                page,
                ("<NAME> — <the outcome it delivers>", f"{name} — {line(track['covers'])}"),
                ("<key>", track["key"]),
                ("<files and tests>", owned),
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
                (
                    "\n**Review this role** when <date or condition>.\n",
                    "",
                ),
            )
        self.fill(
            "docs/tracks/README.md",
            (
                (
                    "| [API](API.md) | `api` | TOK | Sample track. Replace it. |\n"
                    "| [WEB](WEB.md) | `web` | TOK | Sample track. Replace it. |"
                ),
                "\n".join(
                    f"| [{t['key'].upper()}]({t['key'].upper()}.md) | `{t['key']}` | TOK "
                    f"| {cell(t['covers'])} |"
                    for t in self.tracks
                ),
            ),
        )
        entries = "\n\n".join(
            f"[tracks.{t['key']}]\nowns = {quoted(t['paths'])}" for t in self.tracks
        )
        self.fill(
            "docs/track_ownership.toml",
            ("# The api and web tracks are samples. Replace them with your own.\n", ""),
            (
                (
                    '[tracks.api]\nowns = ["src/api/*", "tests/api/*"]\n\n'
                    '[tracks.web]\nowns = ["src/web/*", "tests/web/*"]'
                ),
                entries,
            ),
        )
        layout = "\n".join(
            f"{path}    {t['key'].upper()}" for t in self.tracks for path in t["paths"]
        )
        self.fill(
            "src/README.md",
            ("src/\n  api/    owned by API\n  web/    owned by WEB", layout),
        )

    def scripts(self) -> None:
        for page, question, old in (
            (
                "scripts/setup.sh",
                "setup_command",
                "# Add your project's setup here, such as installing locked dependencies.",
            ),
            (
                "scripts/test.sh",
                "test_command",
                "# Add your project's linters and tests here. Block network access in them.",
            ),
        ):
            if command := self.answers.get(question):
                off = "\n".join(f"# {part}" for part in command.strip().splitlines())
                note = "# Turn this on once there is code for it. Until then it would fail."
                self.fill(page, (old, f"{old}\n{note}\n{off}"))


def run(command: list[str], folder: Path, env: dict | None = None) -> None:
    result = subprocess.run(
        command, cwd=folder, env=env, check=False, capture_output=True, text=True
    )
    if result.returncode:
        output = (result.stdout + result.stderr).strip()
        raise WizardError(f"{' '.join(command)} failed in the new project:\n{output}")


def protection_of(answers: dict) -> dict[str, str]:
    return {
        "blocked_by": answers.get("main_protection", "rules"),
        "agent_account": answers.get("agent_account", "").strip(),
    }


def ready_to_publish(answers: dict) -> tuple[dict | None, bool, list[str]]:
    """Ask GitHub about the repository, if one was named.

    Returns its facts, whether agents may publish without asking, and what to tell the owner.
    """
    wanted, name = answers.get("draft_prs") == "allowed", answers.get("github_repo")
    if wanted and version_control_of(answers) != "github":
        return None, False, ["Agents will ask before each push. Only GitHub can be checked."]
    if not name:
        later = "Agents will ask before each push, because no GitHub repository was named."
        return None, False, [later] if wanted else []
    facts, found = publishing.check_repository(
        publishing.repository_name(name), protection_of(answers)
    )
    missing = [text for state, text in found if state == "missing"]
    if facts and facts["public"] and wanted and answers.get("public_pushes") != "yes":
        missing.append("it is public, and public_pushes isn't yes")
    notes = [f"GitHub: {text}." for state, text in found if state != "ok"]
    if facts and publishing.github(f"repos/{facts['name']}/commits?per_page=1")[0]:
        notes.append(
            f"{facts['name']} already has commits, so a first push would be refused. Use an empty "
            "repository, or follow docs/adopting.md in swarm-dev to add this to it."
        )
    allowed = wanted and not missing
    if wanted and missing:
        why = missing[-1] if facts else "the repository couldn't be checked"
        notes.append(f"Agents will ask before each push: {why}.")
    return facts, allowed, notes


def ready_to_deploy(root: Path, answers: dict) -> tuple[dict | None, list[str]]:
    """Check the machines, if any were named. Returns the test ones agents may deploy to."""
    if "targets" not in answers:
        return None, []
    targets, found = machines.check(root)
    notes = [f"Machines: {text}." for state, text in found if state != "ok"]
    if answers.get("test_deploys") != "allowed":
        return None, notes
    if any(state == "missing" for state, _ in found):
        return None, [*notes, "Agents will ask before each deployment until that is fixed."]
    return targets, notes


def connect(root: Path, facts: dict, env: dict) -> None:
    """Name the repository as origin. Nothing is sent to it."""
    protocol = publishing.command("gh", "config", "get", "git_protocol").stdout.strip()
    address = facts["ssh_url"] if protocol == "ssh" else facts["clone_url"]
    run(["git", "remote", "add", "origin", address], root, env)


def create(target: Path, answers: dict) -> tuple[bool, bool, list[str]]:
    """Build and check the project in a temporary folder, then move it into place.

    Returns whether agents may publish and deploy to test machines without asking, and what the
    owner should know.
    """
    target = target.expanduser().resolve()
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise WizardError(
            f"{target} already has files in it. Choose a new folder. To add the template to an "
            "existing project, see docs/adopting.md."
        )
    facts, allowed, notes = ready_to_publish(answers)
    target.parent.mkdir(parents=True, exist_ok=True)
    # Git hooks can set GIT_DIR, which would point these commands at another repository.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["PYTHON"] = sys.executable
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".new-repo-") as folder:
        root = Path(folder) / "project"
        shutil.copytree(TEMPLATE, root, ignore=shutil.ignore_patterns("__pycache__", ".ruff_cache"))
        Project(root, answers).write()
        if allowed:
            publishing.write(root, facts)
        test_targets, more = ready_to_deploy(root, answers)
        if test_targets:
            machines.write(root, test_targets)
        if SYSTEMS[version_control_of(answers)][0] == "git":
            run(["git", "init", "-b", "main"], root, env)
            if facts:
                connect(root, facts, env)
            run(["git", "add", "-A"], root, env)
        run(["bash", "scripts/setup.sh"], root, env)
        run(["bash", "scripts/test.sh"], root, env)
        if target.exists():
            target.rmdir()
        root.rename(target)
    return allowed, bool(test_targets), notes + more

"""Create real projects with the wizard, and check that bad answers are refused."""

import contextlib
import copy
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from types import MappingProxyType
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "wizard"))

import features
import new_repo
import publishing
from questions import (
    BY_ID,
    QUESTIONS,
    SYSTEMS,
    contact_hours,
    deploy_targets,
    machines,
    problems,
    time_zone,
)

from assistants import assistant_page

EXAMPLE = json.loads((ROOT / "examples/new-repo-answers.json").read_text(encoding="utf-8"))
MINIMAL = {
    "name": "Notes",
    "summary": "Notes for one person.",
    "north_star": "Nothing worth keeping is lost.",
    "never": "A team tool.",
    "tracks": [{"name": "app", "covers": "Everything"}],
    "requirements": [{"name": "Save", "must": "Save a note.", "check": "Reload and see it."}],
    "milestones": [{"outcome": "Someone can save a note", "check": "Save one."}],
}
WANTED = {**MINIMAL, "github_repo": "https://github.com/sam/notes", "draft_prs": "allowed"}
# Pages whose placeholders stay on purpose: forms to copy, and naming patterns.
FORMS = {
    "docs/tracks/TRACK_TEMPLATE.md",
    "docs/progress/README.md",
    "docs/reviews/README.md",
    "docs/tracks/README.md",
    "docs/coordination/assistant.md",
    "docs/coordination/messages.md",
    "docs/coordination/state.md",
    "docs/coordination/version-control.md",
    "docs/tracks/INTEGRATOR.md",
    "docs/tracks/RECORDER.md",
    "docs/tracks/SCOPE.md",
    "docs/workstreams.md",
    "tests/README.md",
    "CONTRIBUTING.md",
    ".github/pull_request_template.md",
}


class WizardTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        self.target = self.folder / "project"
        # No test contacts a machine.
        patch = mock.patch.object(machines, "can_sign_in", lambda host: "no such machine")
        patch.start()
        self.addCleanup(patch.stop)

    def run_wizard(self, *args, typed=None):
        """Return the exit code and everything printed. Typed answers mean a person is there."""
        output = io.StringIO()
        entries = iter(typed or [])

        def answer(prompt=""):
            output.write(prompt)
            try:
                return next(entries)
            except StopIteration:
                raise EOFError from None

        with (
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(output),
            mock.patch("builtins.input", answer),
            mock.patch.object(sys.stdin, "isatty", lambda: typed is not None, create=True),
        ):
            code = new_repo.main([str(arg) for arg in args])
        self.left_over = list(entries)
        return code, output.getvalue()

    def create(self, answers):
        path = self.folder / "answers.json"
        path.write_text(json.dumps(answers), encoding="utf-8")
        return self.run_wizard(self.target, "--answers", path, "--no-input")

    def read(self, page):
        return (self.target / page).read_text(encoding="utf-8")


class Creating(WizardTest):
    def assert_no_placeholders(self):
        for page in self.target.rglob("*.md"):
            name = page.relative_to(self.target).as_posix()
            if name not in FORMS:
                self.assertEqual(re.findall(r"<[A-Za-z][^>\n]*>", self.read(name)), [], name)

    def project_check(self, script, *args):
        command = [sys.executable, f"scripts/{script}", *args]
        result = subprocess.run(
            command, cwd=self.target, check=True, capture_output=True, text=True
        )
        return result.stdout

    def test_the_example_becomes_a_complete_project(self):
        code, output = self.create(EXAMPLE)
        self.assertEqual(code, 0, output)
        self.assert_no_placeholders()
        self.assertIn(EXAMPLE["north_star"], self.read("README.md"))
        # Every requirement counts as a gap from the start, and comes from an approved decision.
        self.assertEqual(self.read("docs/requirements.md").count("- **Decided in:** D1\n"), 2)
        self.assertIn("R2 needs measuring: new", self.project_check("spec_gap.py", "check"))
        self.assertIn(EXAMPLE["architecture"], self.read("docs/architecture.md"))
        self.assertIn(
            "| M2 | A family can share one box | WEB | Blocked by M1 | M1 | 2030-03-15 |",
            self.read("docs/roadmap.md"),
        )
        decisions = self.read("docs/decisions.md")
        self.assertIn("SQLite is enough for the first two milestones. | Proposed |", decisions)
        self.assertIn("R2: what should happen when it fails?", decisions)
        self.assertIn("How should people report a security problem privately?", decisions)
        self.assertIn("# make test", self.read("scripts/test.sh"))
        self.assertFalse((self.target / "LICENSE").exists())

    def test_the_fewest_answers_still_make_a_working_project(self):
        code, output = self.create(MINIMAL)
        self.assertEqual(code, 0, output)
        self.assert_no_placeholders()
        tracks = tomllib.loads(self.read("docs/track_ownership.toml"))["tracks"]
        self.assertEqual(tracks["app"]["owns"], ["src/app/*", "tests/app/*"])
        self.assertEqual(tracks.keys(), {"integrator", "architecture", "app"})
        self.assertFalse((self.target / "docs/tracks/API.md").exists())
        self.assertIn("(decisions.md#open-questions)", self.read("docs/architecture.md"))

    def test_the_named_assistant_gets_its_page_and_settings(self):
        code, output = self.create(EXAMPLE)
        self.assertEqual(code, 0, output)
        settings = tomllib.loads(self.read("docs/coordination/settings.toml"))
        self.assertEqual(settings["assistant"], "DOT")
        contact = settings["contact"]
        self.assertEqual((contact["start"], contact["end"]), ("08:00", "20:30"))
        self.assertEqual(contact["time_zone"], "America/Los_Angeles")
        self.assertEqual(contact["days"], EXAMPLE["contact_days"])
        self.assertEqual(contact["urgent"], ["decision_request"])
        # The example wants draft PRs without asking, but names no repository to check.
        self.assertEqual(settings["authority"]["open_draft_pr"], "ask")
        self.assertIn("no GitHub repository was named", output)
        self.assertIn("run scripts/publishing.py check, then allow", output)
        self.assertEqual(settings["authority"]["merge"], "owner")
        targets = tomllib.loads(self.read("docs/coordination/targets.toml"))["targets"]
        self.assertEqual(targets["test"]["host"], "recipe-box-test")
        self.assertIs(targets["test"]["production"], False)
        # Its deploy script and machine don't exist yet, so agents still ask.
        self.assertEqual(settings["authority"]["deploy_test"], "ask")
        self.assertIn("scripts/deploy.sh doesn't exist", output)
        self.assertIn("run scripts/targets.py check, then allow", output)
        self.assertEqual(settings["checks"]["refresh_mandate_after_minutes"], 90)
        self.assertIn("scripts/mandate.py", self.read(".codex/hooks.json"))
        self.assertFalse((self.target / ".claude").exists())
        self.assertEqual(settings["phases"]["max_parallel_tok"], 2)
        self.assertEqual(settings["checks"]["every_minutes"], 10)
        self.assertEqual(settings["checks"]["stalled_after_minutes"], 45)
        self.assertEqual(settings["contact"]["send"], EXAMPLE["reports"])
        page = (ROOT / "assistants/dot.md").read_text(encoding="utf-8")
        self.assertEqual(self.read("docs/coordination/assistant.md"), page)

    def test_an_unknown_assistant_gets_the_blank_page(self):
        code, output = self.create({**MINIMAL, "coordinator": 'My "Bot" \\ 2'})
        self.assertEqual(code, 0, output)
        settings = tomllib.loads(self.read("docs/coordination/settings.toml"))
        self.assertEqual(settings["assistant"], 'My "Bot" \\ 2')
        self.assertEqual(settings["authority"]["open_draft_pr"], "ask")
        self.assertIn("<channel>", self.read("docs/coordination/assistant.md"))

    def test_nothing_is_committed_and_the_hook_is_on(self):
        self.create(MINIMAL)

        def git(*args):
            return subprocess.run(
                ["git", *args], cwd=self.target, check=False, capture_output=True, text=True
            )

        self.assertNotEqual(git("rev-parse", "--verify", "HEAD").returncode, 0)
        self.assertEqual(git("config", "core.hooksPath").stdout.strip(), ".githooks")

    def test_a_spec_file_becomes_the_architecture_document(self):
        spec = self.folder / "spec.md"
        spec.write_text("# My design\n\nOne process, one file.\n", encoding="utf-8")
        code, output = self.create({**MINIMAL, "architecture_file": str(spec)})
        self.assertEqual(code, 0, output)
        self.assertEqual(self.read("docs/architecture.md"), spec.read_text(encoding="utf-8"))
        self.assertNotIn("How does it fit together?", self.read("docs/decisions.md"))

    def test_text_with_table_and_script_characters_is_safe(self):
        answers = copy.deepcopy(MINIMAL)
        answers["name"] = 'Pipes | $(touch hacked) & \\1 "quotes"'
        answers["milestones"][0]["outcome"] = "Use a | b\nacross lines"
        answers["test_command"] = "touch hacked\ntouch hacked2"
        answers |= {"license": "MIT", "license_holder": "A \\1 B"}
        code, output = self.create(answers)
        self.assertEqual(code, 0, output)
        self.assertIn("| M1 | Use a \\| b across lines |", self.read("docs/roadmap.md"))
        self.assertIn("A \\1 B", self.read("LICENSE"))
        self.assertEqual(list(self.folder.rglob("hacked*")), [])


class StandingPermission(WizardTest):
    """What the wizard does with GitHub's answers, which are made up here."""

    def create_with(self, answers, repo=None, blocked="Not Found (HTTP 404)", **change):
        known = {
            "full_name": "sam/notes",
            "default_branch": "main",
            "private": True,
            "archived": False,
            "clone_url": "https://github.com/sam/notes.git",
            "ssh_url": "git@github.com:sam/notes.git",
            "permissions": {"admin": True, "push": True},
            **change,
        }

        def github(path):
            if repo == "missing":
                return None, "Not Found (HTTP 404)"
            if "/collaborators/" in path:
                return {"permission": "write"}, ""
            if path.endswith("/protection") or "/rules/" in path:
                return None, blocked
            if "/commits" in path:
                return ([{}], "") if repo == "used" else (None, "Git Repository is empty.")
            return known, ""

        with mock.patch.object(publishing, "github", github):
            code, output = self.create(answers)
        self.assertEqual(code, 0, output)
        settings = tomllib.loads(self.read("docs/coordination/settings.toml"))
        return settings["authority"]["open_draft_pr"], publishing.current(self.target), output

    def origin(self):
        return subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=self.target,
            check=False,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def test_a_ready_repository_gets_it(self):
        choice, text, output = self.create_with(WANTED)
        self.assertEqual(choice, "allowed")
        self.assertIn("https://github.com/sam/notes.\nIt is private", text)
        self.assertIn("It speaks for you", output)
        self.assertIn("nothing blocks a merge into main", output)
        self.assertIn("Only the rules in AGENTS.md", output)
        self.assertIn("sam/notes", self.origin())
        self.assertNotIn("already has commits", output)

    def test_choosing_the_host_waits_until_it_blocks_merges(self):
        answers = {**WANTED, "main_protection": "host", "agent_account": "notes-agent"}
        choice, text, output = self.create_with(answers, blocked="Upgrade to GitHub Pro (HTTP 403)")
        self.assertEqual((choice, text), ("ask", publishing.OFF))
        self.assertIn("needs a paid GitHub plan", output)
        self.assertIn("scripts/publishing.py protection", output)
        self.assertEqual(
            publishing.protection(self.target),
            {"blocked_by": "host", "agent_account": "notes-agent"},
        )

    def test_a_missing_repository_does_not(self):
        choice, text, output = self.create_with(WANTED, repo="missing")
        self.assertEqual((choice, text), ("ask", publishing.OFF))
        self.assertIn("can't read sam/notes", output)
        self.assertEqual(self.origin(), "")

    def test_a_public_repository_needs_its_own_yes(self):
        choice, text, output = self.create_with(WANTED, private=False)
        self.assertEqual((choice, text), ("ask", publishing.OFF))
        self.assertIn("public_pushes isn't yes", output)

    def test_a_public_repository_with_a_yes_gets_it(self):
        choice, text, _ = self.create_with({**WANTED, "public_pushes": "yes"}, private=False)
        self.assertEqual(choice, "allowed")
        self.assertIn("everyone can read", text)

    def test_it_is_never_given_unasked(self):
        answers = {**MINIMAL, "github_repo": "sam/notes"}
        choice, text, output = self.create_with(answers, repo="used")
        self.assertIn("already has commits", output)
        self.assertEqual((choice, text), ("ask", publishing.OFF))

    def test_agents_can_see_that_only_the_owner_may_answer(self):
        questions = {q["id"]: q for q in new_repo.as_json()["questions"]}
        names = ("draft_prs", "public_pushes", "test_deploys", "main_protection", "agent_account")
        for name in names:
            self.assertTrue(questions[name]["owner_only"])
        self.assertNotIn("owner_only", questions["name"])


class Machines(WizardTest):
    LOCAL = MappingProxyType(
        {"name": "Local", "kind": "local", "production": "no", "deploy": "true", "check": "true"}
    )

    def settings(self):
        text = self.read("docs/coordination/settings.toml")
        return tomllib.loads(text)["authority"]["deploy_test"]

    def test_a_ready_test_machine_can_be_opened_to_agents(self):
        live = {"name": "live", "kind": "other", "production": "yes", "deploy": "x", "check": "x"}
        answers = {**MINIMAL, "targets": [dict(self.LOCAL), live], "test_deploys": "allowed"}
        code, output = self.create(answers)
        self.assertEqual(code, 0, output)
        self.assertEqual(self.settings(), "allowed")
        text = machines.current(self.target)
        self.assertIn("**local**", text)
        self.assertNotIn("**live**", text)
        self.assertIn("It speaks for you", output)

    def test_a_person_can_describe_a_machine(self):
        later = {"targets", "test_deploys"}
        answers = {q.id: "x" for q in QUESTIONS if q.id not in later}
        box = ("y", "Test", "SSH", "my-box", "No", "make deploy", "make check", "", "n")
        bad = ("y", "Test", "ssh", "sam@my-box", "no", "", "", "", "n")
        with (
            mock.patch("builtins.input", side_effect=[*bad, *box, "allowed"]),
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            new_repo.interview(answers, self.folder / "saved.json")
        self.assertIn("without a user or address", output.getvalue())
        self.assertEqual(answers["test_deploys"], "allowed")
        self.assertEqual(
            deploy_targets(answers)["test"],
            {
                "kind": "ssh",
                "host": "my-box",
                "production": False,
                "deploy": "make deploy",
                "check": "make check",
            },
        )

    def test_it_is_never_opened_unasked(self):
        code, output = self.create({**MINIMAL, "targets": [dict(self.LOCAL)]})
        self.assertEqual(code, 0, output)
        self.assertEqual((self.settings(), machines.current(self.target)), ("ask", machines.OFF))

    def test_a_project_without_a_repository_or_machine_says_so(self):
        code, output = self.create(MINIMAL)
        self.assertEqual(code, 0, output)
        decisions = self.read("docs/decisions.md")
        self.assertIn("Which GitHub repository will hold this project?", decisions)
        self.assertIn("Which machines will it run on?", decisions)
        self.assertIn("docs/coordination/targets.toml", output)


class VersionControl(WizardTest):
    def make(self, chosen, **more):
        """Create a project. The wizard runs the project's own checks before it finishes."""
        code, output = self.create({**MINIMAL, "version_control": chosen, **more})
        self.assertEqual(code, 0, output)
        settings = tomllib.loads(self.read("docs/coordination/settings.toml"))
        self.assertFalse((self.target / ".github").exists())
        decisions = self.read("docs/decisions.md").replace("Git without GitHub is untested", "")
        self.assertNotIn("GitHub", decisions)
        self.assertNotIn("Standing permission", decisions)
        self.assertIn("docs/coordination/version-control.md", output)
        self.assertNotIn("push them to a GitHub", output)
        return settings, output

    def page(self):
        return self.read("docs/coordination/version-control.md").splitlines()[0]

    def test_git_without_github(self):
        settings, output = self.make("git", draft_prs="allowed")
        self.assertEqual(
            settings["version_control"], {"system": "git", "main": "main", "reviews": "none"}
        )
        self.assertEqual(self.page(), "# Version control: Git without GitHub")
        self.assertTrue((self.target / ".git").is_dir())
        self.assertTrue((self.target / ".githooks/pre-push").is_file())
        # The permission can only be checked on GitHub, so agents still ask.
        self.assertEqual(settings["authority"]["open_draft_pr"], "ask")
        self.assertIn("Only GitHub can be checked", output)

    def test_perforce(self):
        settings, _ = self.make("perforce", depot_path="//depot/notes/main")
        self.assertEqual(
            settings["version_control"],
            {"system": "perforce", "main": "//depot/notes/main", "reviews": "none"},
        )
        self.assertEqual(self.page(), "# Version control: Perforce")
        self.assertIn(".coordination/", self.read(".p4ignore"))
        for name in (".git", ".githooks", ".gitignore"):
            self.assertFalse((self.target / name).exists(), name)

    def test_another_system(self):
        settings, _ = self.make("other")
        self.assertEqual(settings["version_control"]["system"], "other")
        self.assertEqual(self.page(), "# Version control: another system")
        self.assertFalse((self.target / ".git").exists())

    def test_a_person_is_asked_only_what_fits(self):
        ids = {"version_control", "depot_path", "github_repo", "draft_prs", "public_pushes"}
        ids |= {"main_protection", "agent_account"}
        for typed, expected in (
            (
                ["perforce", "depot", "//depot/notes", "host", "ask"],
                {"depot_path": "//depot/notes"},
            ),
            (["git", "", "ask"], {}),
            (["", "sam/notes", "host", "a@b", "bot", "ask"], {"github_repo": "sam/notes"}),
        ):
            answers = {q.id: "x" for q in QUESTIONS if q.id not in ids}
            with (
                mock.patch("builtins.input", side_effect=typed),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                new_repo.interview(answers, self.folder / "saved.json")
            found = {k: v for k, v in answers.items() if k in ("depot_path", "github_repo")}
            self.assertEqual(found, expected)

    def test_every_choice_has_a_page_that_explains_the_same_words(self):
        folder = ROOT / "version-control"
        index = (folder / "README.md").read_text(encoding="utf-8")

        def words(path):
            text = path.read_text(encoding="utf-8").partition("## What the scripts check")[0]
            return re.findall(r"^\| ([^|]+) \|", text, re.MULTILINE)

        used = ROOT / "template/docs/coordination/version-control.md"
        for name in SYSTEMS:
            with self.subTest(name):
                self.assertEqual(words(folder / f"{name}.md"), words(used))
                self.assertIn(f"({name}.md)", index)
        self.assertEqual(
            (folder / "github.md")
            .read_text(encoding="utf-8")
            .replace("(../template/docs/coordination/", "("),
            used.read_text(encoding="utf-8"),
        )


class Features(WizardTest):
    LABEL = "**Untested.**"

    def section(self, link):
        """Return the part of a page that a link leads to."""
        page, _, anchor = link.partition("#")
        text = (features.PAGE.parent / page).resolve().read_text(encoding="utf-8")
        parts = re.split(r"^(?=#{1,2} )", text, flags=re.MULTILINE)
        for part in parts:
            title = part.partition("\n")[0].lstrip("# ").lower()
            slug = re.sub(r"[^a-z0-9 -]", "", title).replace(" ", "-")
            if part.startswith("#") and anchor in ("", slug):
                return part
        self.fail(f"{link} leads nowhere")

    def test_every_page_carries_the_label_its_feature_has_in_the_list(self):
        text = features.PAGE.read_text(encoding="utf-8")
        rows = features.ROW.findall(text)
        self.assertEqual(len(rows), text.count("\n| ["), "a row can't be read")
        for name, link, state, evidence in rows:
            with self.subTest(name):
                self.assertIn(state, ("Tested", "Untested"))
                self.assertGreater(len(evidence), 10)
                self.assertEqual(self.LABEL in self.section(link), state == "Untested")
        heading = text.index("\n## Untested\n")
        for name, _, state, _ in rows:
            self.assertEqual(text.index(f"| [{name}]") > heading, state == "Untested", name)

    def test_no_label_is_left_without_a_feature(self):
        listed = [
            link
            for _, link, state, _ in features.ROW.findall(features.PAGE.read_text(encoding="utf-8"))
            if state == "Untested"
        ]
        labels = sum(
            path.read_text(encoding="utf-8").count(self.LABEL)
            for folder in ("assistants", "docs", "template", "version-control", "wizard")
            for path in (ROOT / folder).rglob("*.md")
        )
        # The GitHub page has two labels, and an identical copy in the template.
        self.assertEqual(labels, len(listed) + 2)

    def test_everything_the_wizard_offers_is_in_the_list(self):
        states = features.states()
        for question_id, offered in features.OFFERED.items():
            self.assertIn(question_id, {q.id for q in QUESTIONS})
            for name in offered.values():
                self.assertIn(name, states)
        self.assertEqual(features.OFFERED["version_control"].keys(), SYSTEMS.keys())
        pages = {path.stem for path in (ROOT / "assistants").glob("*.md")} - {"README"}
        self.assertEqual(features.OFFERED["coordinator"].keys(), pages)

    def test_the_tables_of_choices_agree_with_the_list(self):
        listed = {
            link.removeprefix("../"): state
            for _, link, state, _ in features.ROW.findall(features.PAGE.read_text(encoding="utf-8"))
        }
        for folder in ("assistants", "version-control"):
            text = (ROOT / folder / "README.md").read_text(encoding="utf-8")
            rows = re.findall(r"^\| \[[^\]]+\]\(([\w-]+\.md)\).* \| (\w+) \|$", text, re.MULTILINE)
            self.assertTrue(rows)
            for page, state in rows:
                self.assertEqual(listed[f"{folder}/{page}"], state, page)

    def test_the_owner_is_told_which_choices_are_untested(self):
        answers = {**MINIMAL, "main_protection": "host", "coordinator": "Clawdbot"}
        self.assertEqual(features.untested(answers), ["Blocking unapproved merges", "OpenClaw"])
        self.assertIn("Untested features: Blocking", new_repo.summary(answers, self.target))
        _, output = self.create(answers)
        self.assertIn("no real project has yet: Blocking unapproved merges, OpenClaw", output)
        questions = self.read("docs/decisions.md").partition("## Open questions")[2]
        self.assertIn("Blocking unapproved merges is untested", questions)
        asked = {q["id"]: q.get("untested") for q in new_repo.as_json()["questions"]}
        self.assertEqual(asked["main_protection"], "Untested: host.")
        self.assertEqual(asked["coordinator"], "Untested, except DOT.")
        self.assertIsNone(asked["name"])
        printed = io.StringIO()
        with (
            mock.patch("builtins.input", return_value=""),
            contextlib.redirect_stdout(printed),
        ):
            new_repo.ask(next(q for q in QUESTIONS if q.id == "main_protection"))
        self.assertIn("Untested: host.", printed.getvalue())

    def test_the_owner_chooses_whether_agents_may_be_added(self):
        for answers, choice in (
            (MINIMAL, "allowed"),
            ({**MINIMAL, "new_agents": "ask"}, "ask"),
        ):
            with self.subTest(choice), tempfile.TemporaryDirectory() as folder:
                self.target = Path(folder) / "project"
                code, output = self.create(answers)
                self.assertEqual(code, 0, output)
                settings = tomllib.loads(self.read("docs/coordination/settings.toml"))
                self.assertEqual(settings["authority"]["add_track"], choice)
                self.assertIn("scope", settings["phases"]["tik"])
        self.assertTrue(BY_ID["new_agents"].owner_only)
        self.assertEqual(features.warning("new_agents"), "Untested.")

    def test_the_owner_chooses_what_happens_to_out_of_scope_commits(self):
        name = "Catching out-of-scope commits"
        for answers, choice in ((MINIMAL, "block"), ({**MINIMAL, "commit_scope": "warn"}, "warn")):
            with self.subTest(choice), tempfile.TemporaryDirectory() as folder:
                self.target = Path(folder) / "project"
                code, output = self.create(answers)
                self.assertEqual(code, 0, output)
                settings = tomllib.loads(self.read("docs/coordination/settings.toml"))
                self.assertEqual(settings["commits"]["outside_scope"], choice)
                self.assertTrue(os.access(self.target / ".githooks/pre-commit", os.X_OK))
        self.assertTrue(BY_ID["commit_scope"].owner_only)
        self.assertEqual(features.untested({"commit_scope": "warn"}), [name])
        self.assertEqual(features.untested({"commit_scope": "off"}), [])

    def test_tested_choices_bring_no_warning(self):
        answers = {**MINIMAL, "version_control": "github", "coordinator": "DOT"}
        self.assertEqual(features.untested({**answers, "main_protection": "rules"}), [])
        self.assertEqual(features.untested({"coordinator": "Something new"}), ["Something new"])


class Refusing(WizardTest):
    def test_existing_files_are_never_touched(self):
        self.target.mkdir()
        (self.target / "mine.txt").write_text("keep", encoding="utf-8")
        code, output = self.create(MINIMAL)
        self.assertEqual(code, 1)
        self.assertIn("already has files", output)
        self.assertEqual([p.name for p in self.target.iterdir()], ["mine.txt"])

    def test_a_failed_check_leaves_nothing_behind(self):
        spec = self.folder / "spec.md"
        spec.write_text("# Design\n\nSee [more](missing.md).\n", encoding="utf-8")
        code, output = self.create({**MINIMAL, "architecture_file": str(spec)})
        self.assertEqual(code, 1)
        self.assertIn("broken link missing.md", output)
        self.assertEqual(
            sorted(path.name for path in self.folder.iterdir()), ["answers.json", "spec.md"]
        )

    def test_bad_answers_are_explained(self):
        track = {"name": "api", "covers": "x"}
        step = {"outcome": "x", "check": "x"}
        box = {"name": "test", "kind": "ssh", "host": "box", "production": "no"}
        cases = {
            "unknown question": ({"colour": "red"}, "is not a question"),
            "wrong type": ({"name": ["x"]}, "must be text"),
            "empty text": ({"never": "  "}, "must be text"),
            "zero": ({"check_minutes": 0}, "above zero"),
            "number as text": ({"parallel_tracks": "3"}, "whole number"),
            "unknown report": ({"reports": ["daily"]}, "daily is not one of"),
            "hours": ({"contact_hours": "mornings", "time_zone": "UTC"}, "a start and an end"),
            "no zone": ({"contact_hours": "8am to 8pm"}, "required with contact_hours"),
            "zone": ({"contact_hours": "8am to 8pm", "time_zone": "Mars"}, "not a known time"),
            "days only": ({"contact_days": ["mon"]}, "needs contact_hours"),
            "urgent": (
                {
                    "contact_hours": "8am to 8pm",
                    "time_zone": "UTC",
                    "reports": ["scorecard"],
                    "urgent_messages": ["merge_notice"],
                },
                "merge_notice is not in reports",
            ),
            "repository": ({"github_repo": "my project"}, "owner/name"),
            "system": ({"version_control": "svn"}, "must be one of"),
            "no depot": ({"version_control": "perforce"}, "required with version_control"),
            "bad depot": (
                {"version_control": "perforce", "depot_path": "//depot/notes/..."},
                "must be a depot path",
            ),
            "protection": ({"main_protection": "yes"}, "must be one of"),
            "agent account": (
                {"main_protection": "host", "agent_account": "sam@example.com"},
                "GitHub user name",
            ),
            "stray account": ({"agent_account": "notes-agent"}, "only for main_protection host"),
            "stray depot": ({"depot_path": "//depot/notes"}, "only for version_control perforce"),
            "stray repository": (
                {"version_control": "git", "github_repo": "sam/notes"},
                "only for version_control github",
            ),
            "machine kind": ({"targets": [{**box, "kind": "vm"}]}, "kind must be one of"),
            "machine address": ({"targets": [{**box, "host": "203.0.113.7"}]}, "host must be"),
            "machine use": ({"targets": [{**box, "production": "maybe"}]}, "true or false"),
            "same machine": ({"targets": [box, box]}, "same name"),
            "only production": (
                {"targets": [{**box, "production": "yes"}], "test_deploys": "allowed"},
                "isn't production",
            ),
            "no machine": ({"test_deploys": "allowed"}, "needs a machine"),
            "commit check": (
                {"version_control": "other", "commit_scope": "warn"},
                "only for Git",
            ),
            "tool": ({"agent_tools": ["vim"]}, "vim is not one of"),
            "bad license": ({"license": "WTF"}, "must be one of"),
            "missing holder": ({"license": "MIT"}, "required for the MIT license"),
            "missing field": ({"tracks": [{"name": "api"}]}, "needs covers"),
            "unknown field": ({"tracks": [{**track, "own": "x"}]}, "unknown field: own"),
            "track name": ({"tracks": [{**track, "name": "web-app"}]}, "letters A to Z"),
            "reserved": ({"tracks": [{**track, "name": "Fidelity"}]}, "already uses"),
            "twice": ({"tracks": [track, {**track, "name": "API"}]}, "listed twice"),
            "outside": ({"tracks": [{**track, "paths": ["../x/*"]}]}, "inside the project"),
            "workflow files": ({"tracks": [{**track, "paths": ["scripts/*"]}]}, "manages"),
            "overlap": (
                {"tracks": [track, {"name": "web", "covers": "x", "paths": ["src/api/ui/*"]}]},
                "overlaps with files owned by api",
            ),
            "date": ({"milestones": [{**step, "target": "2030-02-30"}]}, "real date"),
            "vague date": ({"milestones": [{**step, "target": "spring"}]}, "real date"),
            "later step": ({"milestones": [{**step, "depends_on": ["M2"]}, step]}, "earlier"),
            "unknown lead": ({"milestones": [{**step, "track": "ios"}]}, "not one of your tracks"),
            "no spec": ({"architecture_file": "gone.md"}, "no Markdown file"),
        }
        self.assertEqual(problems(MINIMAL), [])
        for name, (change, expected) in cases.items():
            with self.subTest(name):
                self.assertIn(expected, str(problems({**MINIMAL, **change})))

    def test_check_reports_everything_missing_and_creates_nothing(self):
        path = self.folder / "answers.json"
        path.write_text("{}", encoding="utf-8")
        code, output = self.run_wizard("--check", "--answers", path)
        self.assertEqual(code, 1)
        for needed in MINIMAL:
            self.assertIn(f"{needed}: is required", output)
        path.write_text("{oops", encoding="utf-8")
        self.assertIn("not valid JSON", self.run_wizard("--check", "--answers", path)[1])
        self.assertEqual([p.name for p in self.folder.iterdir()], ["answers.json"])


class Assistants(unittest.TestCase):
    def test_a_page_is_found_however_the_name_is_typed(self):
        names = {
            "DOT": "dot.md",
            "GROK-BOT": "grok-bot.md",
            "Grok Bot": "grok-bot.md",
            "Clawd-BOT": "openclaw.md",
            "OpenClaw": "openclaw.md",
        }
        for name, page in names.items():
            self.assertEqual(assistant_page(name).name, page)
        for name in ("Readme", "Someone else", "!"):
            self.assertIsNone(assistant_page(name))

    def test_every_page_covers_the_same_abilities_and_trial(self):
        def parts(path):
            text = path.read_text(encoding="utf-8")
            rows = re.findall(r"^\| ([^|]+) \|", text, re.MULTILINE)
            return rows, text.partition("## Before real work")[2]

        blank = parts(ROOT / "template/docs/coordination/assistant.md")
        index = (ROOT / "assistants/README.md").read_text(encoding="utf-8")
        for page in (ROOT / "assistants").glob("*.md"):
            if page.name != "README.md":
                with self.subTest(page.name):
                    self.assertEqual(parts(page), blank)
                    self.assertIn(f"({page.name})", index)


class Asking(WizardTest):
    PURPOSE = ("Notes", "Notes for one person.", "Nothing is lost.", "A team tool.")
    # Version control, repository, protection, machines, spec file, description, technology,
    # services, data and rules are all skipped.
    SKIP_ARCHITECTURE = ("",) * 10
    REST = (
        *("app", "Everything", "", "n"),
        *("Save", "Save a note.", "Reload and see it.", "", "n"),
        *("Someone can save", "Save one.", "", "", "", "n"),
        # No gates. Release, coordination, commands, contact and license are skipped.
        "n",
        *("",) * 17,
    )

    def test_a_person_can_answer_and_create(self):
        typed = [*self.PURPOSE, *self.SKIP_ARCHITECTURE, *self.REST, "y"]
        code, output = self.run_wizard(self.target, typed=typed)
        self.assertEqual(code, 0, output)
        self.assertEqual(self.left_over, [])
        self.assertIn("# Notes\n", self.read("README.md"))

    def test_stopping_keeps_answers_and_the_next_run_continues(self):
        code, output = self.run_wizard(self.target, typed=self.PURPOSE)
        self.assertEqual(code, 130)
        self.assertFalse(self.target.exists())
        typed = [*self.SKIP_ARCHITECTURE, *self.REST, "y"]
        code, output = self.run_wizard(self.target, typed=typed)
        self.assertEqual(code, 0, output)
        self.assertIn("Continuing from", output)
        self.assertEqual(self.left_over, [])

    def test_hours_are_read_the_way_people_type_them(self):
        cases = {
            "530am to 10pm": ("05:30", "22:00"),
            "5:30 AM - 10 PM": ("05:30", "22:00"),
            "05:30 to 22:00": ("05:30", "22:00"),
            "12am to 12pm": ("00:00", "12:00"),
            "10pm until 6am": ("22:00", "06:00"),
            "00:00 to 24:00": ("00:00", "24:00"),
        }
        for typed, expected in cases.items():
            self.assertEqual(contact_hours(typed), expected, typed)
        for typed in (
            "8 to 5",
            "13pm to 2pm",
            "24:00 to 8:00",
            "8am",
            "8am to 8am",
            "8:75 to 9:00",
        ):
            self.assertIsNone(contact_hours(typed), typed)
        self.assertEqual(time_zone("europe/paris"), "Europe/Paris")

    def test_hours_lead_to_the_questions_that_depend_on_them(self):
        later = {"contact_hours", "time_zone", "contact_days", "urgent_messages"}
        for typed, expected in (
            ([""], {}),
            (
                ["530am to 10pm", "", "pacific", "Mon, tue", ""],
                {
                    "contact_hours": "530am to 10pm",
                    "time_zone": "pacific",
                    "contact_days": ["mon", "tue"],
                },
            ),
        ):
            answers = {q.id: "x" for q in QUESTIONS if q.id not in later}
            with (
                mock.patch("builtins.input", side_effect=typed),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                new_repo.interview(answers, self.folder / "saved.json")
            self.assertEqual({k: v for k, v in answers.items() if k in later}, expected)

    def test_a_number_is_read_and_checked(self):
        question = BY_ID["check_minutes"]
        answers = {q.id: "x" for q in QUESTIONS if q.id != question.id}
        with (
            mock.patch("builtins.input", side_effect=["often", "0", "15"]),
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            new_repo.interview(answers, self.folder / "saved.json")
        self.assertEqual(answers["check_minutes"], 15)
        self.assertEqual(output.getvalue().count("whole number above zero"), 2)

    def test_a_bad_answer_is_asked_again(self):
        bad = ("web-app", "Everything", "", "n")
        typed = ["", *self.PURPOSE, *self.SKIP_ARCHITECTURE, *bad, *self.REST, "n"]
        code, output = self.run_wizard(self.target, typed=typed)
        self.assertEqual(code, 0, output)
        self.assertIn("This one is needed", output)
        self.assertIn("letters A to Z only", output)
        self.assertIn("Nothing created", output)
        self.assertFalse(self.target.exists())


if __name__ == "__main__":
    unittest.main()

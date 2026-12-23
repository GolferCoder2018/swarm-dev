"""Create real projects with the wizard, and check that bad answers are refused."""

import contextlib
import copy
import io
import json
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "wizard"))

import new_repo
import publishing
from generate import assistant_page
from questions import BY_ID, QUESTIONS, contact_hours, problems, time_zone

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
    "docs/tracks/INTEGRATOR.md",
    "docs/tracks/RECORDER.md",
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

    def test_the_example_becomes_a_complete_project(self):
        code, output = self.create(EXAMPLE)
        self.assertEqual(code, 0, output)
        self.assert_no_placeholders()
        self.assertIn(EXAMPLE["north_star"], self.read("README.md"))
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

    def create_with(self, answers, repo=None, **change):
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
            if "/commits" in path:
                return ([{}], "") if repo == "used" else (None, "Git Repository is empty.")
            return ([] if "/rules/" in path else {**known, "protected": False}), ""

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
        self.assertIn("main isn't protected", output)
        self.assertIn("sam/notes", self.origin())
        self.assertNotIn("already has commits", output)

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
        for name in ("draft_prs", "public_pushes"):
            self.assertTrue(questions[name]["owner_only"])
        self.assertNotIn("owner_only", questions["name"])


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
    # Spec file, description, technology, services, data and rules are all skipped.
    SKIP_ARCHITECTURE = ("",) * 6
    REST = (
        *("app", "Everything", "", "n"),
        *("Save", "Save a note.", "Reload and see it.", "", "n"),
        *("Someone can save", "Save one.", "", "", "", "n"),
        # No gates. Release, coordination, commands, contact and license are skipped.
        "n",
        *("",) * 16,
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

"""Tests for scripts/publishing.py. GitHub's answers are made up here."""

import contextlib
import io
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import publishing

REPO = {
    "full_name": "sam/notes",
    "default_branch": "main",
    "private": True,
    "archived": False,
    "clone_url": "https://github.com/sam/notes.git",
    "ssh_url": "git@github.com:sam/notes.git",
    "permissions": {"admin": True, "push": True},
}


@unittest.skipUnless(shutil.which("git"), "Git isn't installed")
class Publishing(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for page in ("AGENTS.md", publishing.SETTINGS, publishing.OWNERSHIP):
            (self.root / page).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / page, self.root / page)
        # Start from a project with its own tracks and no permission, whatever this one has.
        ownership = self.root / publishing.OWNERSHIP
        text = ownership.read_text(encoding="utf-8").replace(publishing.SAMPLES, "")
        ownership.write_text(text + "\n[tracks.sample]\nowns = []\n", encoding="utf-8")
        self.on("git", "main", "github")
        publishing.write(self.root, None)
        self.before = self.pages()
        self.git("init", "-q")
        self.git("remote", "add", "origin", "git@github.com:sam/notes.git")
        self.repo = {**REPO}
        self.protected, self.rules = {"protected": True}, ([], "")
        patch = mock.patch.object(publishing, "github", self.github)
        patch.start()
        self.addCleanup(patch.stop)

    def on(self, *chosen):
        """Name the version control system, main line and review service in the settings."""
        page = self.root / publishing.SETTINGS
        text = page.read_text(encoding="utf-8")
        for name, value in zip(("system", "main", "reviews"), chosen, strict=True):
            text = re.sub(rf'^{name} = ".*"$', f'{name} = "{value}"', text, flags=re.MULTILINE)
        page.write_text(text, encoding="utf-8")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def github(self, path):
        if "/rules/" in path:
            return self.rules
        if "/branches/" in path:
            return self.protected, "Not Found (HTTP 404)"
        return (self.repo, "") if self.repo else (None, "Not Found (HTTP 404)")

    def pages(self):
        return [
            (self.root / page).read_text(encoding="utf-8")
            for page in ("AGENTS.md", publishing.SETTINGS)
        ]

    def run_command(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = publishing.main(list(args), self.root)
        return code, output.getvalue()

    def refused(self, reason, *args):
        code, output = self.run_command(*(args or ["allow"]))
        self.assertEqual(code, 1, output)
        self.assertIn(reason, output)
        self.assertEqual(self.pages(), self.before)

    def test_the_permission_is_written_in_both_places_and_can_be_removed(self):
        code, output = self.run_command("allow")
        self.assertEqual(code, 0, output)
        rules, settings = self.pages()
        self.assertEqual(tomllib.loads(settings)["authority"]["open_draft_pr"], "allowed")
        text = publishing.current(self.root)
        for part in ("https://github.com/sam/notes.", "It is private", "future commits"):
            self.assertIn(part, text)
        for limit in ("force pushes", "merging", "deploying", "real data", "deleting"):
            self.assertIn(limit, text)
        self.assertIn("\n## Never without the owner's explicit approval\n", rules)
        self.assertIn("permission is on", self.run_command("check")[1])
        self.assertEqual(self.run_command("ask")[0], 0)
        self.assertEqual(self.pages(), self.before)

    def test_check_changes_nothing(self):
        code, output = self.run_command("check")
        self.assertEqual(code, 0, output)
        self.assertIn("permission is off", output)
        self.assertEqual(self.pages(), self.before)

    def test_it_is_refused_until_the_project_is_ready(self):
        cases = {
            "can't push": {"permissions": {"admin": False, "push": False}},
            "doesn't administer": {"permissions": {"admin": False, "push": True}},
            "is archived": {"archived": True},
            "add --public": {"private": False},
        }
        for reason, change in cases.items():
            with self.subTest(reason):
                self.repo = {**REPO, **change}
                self.refused(reason)
        self.repo = None
        self.refused("can't read sam/notes on GitHub")

    def test_other_systems_always_ask(self):
        for chosen in (("git", "main", "none"), ("perforce", "//depot/notes", "none")):
            self.on(*chosen)
            code, output = self.run_command("allow")
            self.assertEqual(code, 1, output)
            self.assertIn("only a GitHub repository can be checked", output)
            self.assertEqual(publishing.current(self.root), publishing.OFF)

    def test_it_needs_a_github_repository(self):
        self.git("remote", "set-url", "origin", "https://gitlab.com/sam/notes.git")
        self.refused("isn't connected to a repository on github.com")
        self.git("remote", "remove", "origin")
        self.refused("isn't connected to a repository on github.com")

    def test_it_needs_real_tracks(self):
        ownership = self.root / publishing.OWNERSHIP
        text = ownership.read_text(encoding="utf-8")
        ownership.write_text(f"# {publishing.SAMPLES}\n{text}", encoding="utf-8")
        self.refused("your own tracks aren't in")

    def test_a_public_repository_needs_the_owner_to_accept_it(self):
        self.repo["private"] = False
        code, output = self.run_command("allow", "--public")
        self.assertEqual(code, 0, output)
        self.assertIn("everyone can read", publishing.current(self.root))

    def test_check_notices_when_the_repository_changes(self):
        self.run_command("allow")
        for change in ({"private": False}, {"full_name": "sam/other"}):
            with self.subTest(change):
                self.repo = {**REPO, **change}
                code, output = self.run_command("check")
                self.assertEqual(code, 1)
                self.assertIn("no longer matches", output)

    def test_an_unprotected_main_branch_is_a_warning(self):
        self.protected = {"protected": False}
        for rules, expected in (
            ((None, "Upgrade to GitHub Pro"), "paid plan"),
            (([], ""), "require pull requests"),
            (([{"type": "pull_request"}], ""), "main is protected"),
        ):
            self.rules = rules
            code, output = self.run_command("check")
            self.assertEqual(code, 0, output)
            self.assertIn(expected, output)
        self.protected, self.rules = None, ([], "")
        self.assertIn("after the first push", self.run_command("check")[1])

    def test_a_page_without_the_section_is_reported(self):
        page = self.root / "AGENTS.md"
        page.write_text("# Rules\n", encoding="utf-8")
        self.before = self.pages()
        self.refused("has no section called", "allow")
        self.refused("has no section called", "check")

    def test_repository_names_are_read_in_every_usual_form(self):
        for text in (
            "sam/notes",
            "https://github.com/sam/notes",
            "https://github.com/sam/notes.git\n",
            "git@github.com:sam/notes.git",
            "ssh://git@github.com/sam/notes.git",
        ):
            self.assertEqual(publishing.repository_name(text), "sam/notes", text)
        for text in ("notes", "https://gitlab.com/sam/notes", "a/b/c", "https://evil.com/a/b", ""):
            self.assertIsNone(publishing.repository_name(text), text)


class ThisProject(unittest.TestCase):
    def test_agents_and_settings_agree_about_the_permission(self):
        settings = tomllib.loads((ROOT / publishing.SETTINGS).read_text(encoding="utf-8"))
        allowed = settings["authority"]["open_draft_pr"] == "allowed"
        text = publishing.current(ROOT)
        self.assertTrue(text, "AGENTS.md needs its section about the standing permission")
        self.assertEqual(allowed, text != publishing.OFF, "change both with scripts/publishing.py")


if __name__ == "__main__":
    unittest.main()

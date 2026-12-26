"""Tests for the ownership checker. Most use a sample map, so yours can change."""

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "check_track_ownership", ROOT / "scripts" / "check_track_ownership.py"
)
checker = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = checker
spec.loader.exec_module(checker)

SAMPLE = checker.Ownership(
    planner="integrator",
    tracks={
        "integrator": ["docs/roadmap.md", "docs/progress/archive/*"],
        "docs": ["docs/requirements.md"],
        "api": ["src/api/*"],
        "web": ["src/web/*"],
    },
    strict={"docs"},
    hotspots=["package.json"],
)
KEYLESS = {"coordinator", "fidelity", "recorder", "scope"}
API_NOTE = ("A", "docs/progress/2030-01-02-api-search.md")
TIK_NOTE = ("A", "docs/progress/2030-01-02-integrator-tik-1.md")


def run(*changes, branch=None):
    return checker.check(list(changes), SAMPLE, branch)


class Rules(unittest.TestCase):
    def test_owned_files_pass(self):
        result = run(API_NOTE, ("M", "src/api/search.py"))
        self.assertEqual(result.track, "api")
        self.assertEqual(result.errors + result.warnings, [])

    def test_editing_or_deleting_another_tracks_file_fails(self):
        for status in ("A", "M", "D"):
            self.assertTrue(run(API_NOTE, (status, "src/web/page.js")).errors)

    def test_exactly_one_known_track_is_required(self):
        self.assertTrue(run(("M", "src/api/search.py")).errors)
        self.assertTrue(run(API_NOTE, ("A", "docs/progress/2030-01-02-web-page.md")).errors)
        self.assertTrue(run(("A", "docs/progress/2030-01-02-unknown-x.md")).errors)

    def test_hotspots_and_unmapped_files_warn_or_fail_when_strict(self):
        paths = [("M", "package.json"), ("A", "src/other.py")]
        result = run(API_NOTE, *paths)
        self.assertEqual((len(result.errors), len(result.warnings)), (0, 2))
        strict = run(("A", "docs/progress/2030-01-02-docs-x.md"), *paths)
        self.assertEqual(len(strict.errors), 2)

    def test_only_the_planner_archives_other_tracks_progress(self):
        removed = ("D", "docs/progress/2030-01-01-web-page.md")
        archived = ("A", "docs/progress/archive/2030-01-01-web-page.md")
        self.assertEqual(run(TIK_NOTE, removed, archived).errors, [])
        self.assertTrue(run(API_NOTE, removed).errors)

    def test_overlapping_owners_fail(self):
        overlap = checker.Ownership("api", {"api": ["src/*"], "web": ["src/web/*"]})
        self.assertTrue(checker.check([API_NOTE, ("M", "src/web/page.js")], overlap).errors)
        self.assertTrue(checker.validate(["src/web/page.js"], overlap).errors)

    def test_branch_must_match_the_progress_file(self):
        self.assertEqual(run(TIK_NOTE, branch="integrator/tik-1").errors, [])
        self.assertTrue(run(TIK_NOTE, branch="api/search").errors)


@unittest.skipUnless(shutil.which("git"), "Git isn't installed")
class GitHistory(unittest.TestCase):
    """Run the checker against small temporary repositories."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        patch = mock.patch.object(checker, "ROOT", self.root)
        patch.start()
        self.addCleanup(patch.stop)
        # Git hooks can set GIT_DIR, which would point these commands at the real repository.
        clean = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        environment = mock.patch.dict(os.environ, clean, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        self.git("init", "-b", "main")

    def git(self, *args):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        command = ["git", *identity, "-c", "core.hooksPath=/dev/null", *args]
        subprocess.run(command, cwd=self.root, check=True, capture_output=True)

    def write(self, path, text="one\ntwo\nthree\n"):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def commit(self, *extra):
        self.git("add", "-A")
        self.git("commit", *extra, "-m", "change")

    def run_checker(self):
        output = StringIO()
        with redirect_stdout(output):
            code = checker.main(["--base", "main"])
        return code, output.getvalue()

    def ownership_map(self, integrator, api):
        self.write(
            checker.MAP,
            'planner = "integrator"\n'
            f'[tracks.integrator]\nowns = ["{integrator}"]\n[tracks.api]\nowns = ["{api}"]\n',
        )

    def test_a_pr_cannot_grant_itself_files(self):
        self.ownership_map("docs/*", "src/api/*")
        self.commit()
        self.git("switch", "-c", "api/grab")
        self.ownership_map("nothing", "*")
        self.write("docs/progress/2030-01-02-api-grab.md")
        self.commit()
        code, output = self.run_checker()
        self.assertEqual(code, 1)
        self.assertIn("owned by integrator, not api", output)

    def test_moving_another_tracks_file_fails(self):
        self.ownership_map("src/web/*", "src/api/*")
        self.write("src/web/page.js")
        self.commit()
        self.git("switch", "-c", "api/move")
        self.write("docs/progress/2030-01-02-api-move.md", "note")
        (self.root / "src/api").mkdir()
        self.git("mv", "src/web/page.js", "src/api/page.js")
        self.commit()
        code, output = self.run_checker()
        self.assertEqual(code, 1)
        self.assertIn("src/web/page.js: owned by integrator, not api", output)

    def test_a_missing_base_is_explained(self):
        self.ownership_map("docs/*", "src/api/*")
        self.commit()
        with self.assertRaisesRegex(SystemExit, "--base main if there is no remote"):
            checker.main(["--base", "origin/main"])

    def test_the_pr_that_adds_the_map_passes(self):
        self.commit("--allow-empty")
        self.git("switch", "-c", "add-workflow")
        self.ownership_map("docs/*", "src/api/*")
        self.commit()
        self.assertEqual(self.run_checker()[0], 0)


@unittest.skipUnless(shutil.which("git"), "Git isn't installed")
@unittest.skipUnless((ROOT / ".githooks/pre-commit").is_file(), "only for Git")
class CommitCheck(unittest.TestCase):
    """A small project with a web and an api track.

    Most tests call the check directly, which is faster. Those with hook=True use the real hook.
    """

    @classmethod
    def setUpClass(cls):
        """Make the project once. Each test works in its own copy."""
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.start = Path(folder.name).resolve() / "start"
        maker = cls()
        maker.root = cls.start
        (cls.start / "scripts").mkdir(parents=True)
        for script in (ROOT / "scripts").glob("*.py"):
            shutil.copy(script, cls.start / "scripts")
        maker.choose("block")
        maker.write(
            checker.MAP,
            'planner = "integrator"\n[tracks.integrator]\nowns = ["docs/*"]\n'
            '[tracks.api]\nowns = ["src/api/*"]\nstrict = true\n'
            '[tracks.web]\nowns = ["src/web/*"]\n[hotspots]\npaths = ["package.json"]\n',
        )
        maker.write("src/web/page.js")
        maker.git("init", "-q", "-b", "main")
        maker.git("config", "core.hooksPath", str(ROOT / ".githooks"))
        maker.commit_unchecked()

    def __init__(self, *args):
        super().__init__(*args)
        # Git sets these while it runs a hook, such as the push check that runs these tests.
        clean = {name: text for name, text in os.environ.items() if not name.startswith("GIT_")}
        self.env = {**clean, "PYTHON": sys.executable, "GIT_CONFIG_GLOBAL": os.devnull}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "notes"
        shutil.copytree(self.start, self.root)
        for patch in (
            mock.patch.object(checker, "ROOT", self.root),
            mock.patch.dict(os.environ, self.env, clear=True),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def git(self, *args, code=0):
        name = ("-c", "user.name=Test", "-c", "user.email=test@example.invalid")
        result = subprocess.run(
            ["git", *name, *args],
            cwd=self.root,
            env=self.env,
            check=False,
            capture_output=True,
            text=True,
        )
        if code is not None:
            self.assertEqual(result.returncode, code, result.stderr)
        return result

    def write(self, path, text="one\n"):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def choose(self, choice):
        self.write(checker.SETTINGS, f'[commits]\noutside_scope = "{choice}"\n')

    def commit(self, hook=False):
        self.git("add", "-A")
        if hook:
            result = self.git("commit", "-q", "-m", "change", code=None)
            return result.returncode, result.stderr
        output = StringIO()
        with redirect_stderr(output):
            code = checker.main(["--staged"])
        if not code:
            self.commit_unchecked()
        return code, output.getvalue()

    def commit_unchecked(self):
        """Commit without the check, as on main."""
        self.git("add", "-A")
        self.git("-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "change")

    def refused(self, reason, hook=False):
        before = self.git("rev-parse", "HEAD").stdout
        code, output = self.commit(hook)
        self.assertNotEqual(code, 0)
        self.assertIn(reason, output)
        self.assertEqual(self.git("rev-parse", "HEAD").stdout, before)
        self.git("reset", "-q", "--hard")

    def test_a_track_commits_its_own_files_without_a_word(self):
        self.git("switch", "-q", "-c", "api/search")
        self.write("src/api/search.py")
        self.assertEqual(self.commit(hook=True), (0, ""))
        self.write("docs/progress/2030-01-02-api-search.md")
        self.assertEqual(self.commit(), (0, ""))

    def test_another_tracks_file_is_refused(self):
        self.git("switch", "-q", "-c", "api/search")
        self.write("src/web/page.js", "two\n")
        self.refused("src/web/page.js: owned by web, not api", hook=True)
        self.git("rm", "-q", "src/web/page.js")
        self.refused("src/web/page.js: owned by web, not api")
        (self.root / "src/api").mkdir()
        self.git("mv", "src/web/page.js", "src/api/page.js")
        self.refused("src/web/page.js: owned by web, not api")
        self.write("docs/progress/2030-01-02-web-page.md")
        self.refused("names web, but this branch is api's")

    def test_only_what_is_staged_counts(self):
        self.git("switch", "-q", "-c", "api/search")
        self.write("src/web/page.js", "two\n")
        self.write("src/api/search.py")
        self.git("add", "src/api/search.py")
        self.git("commit", "-q", "-m", "mine")
        self.git("commit", "-q", "-m", "all of it", "-a", code=1)

    def test_shared_files_stop_only_a_strict_track(self):
        self.git("switch", "-q", "-c", "web/page")
        self.write("package.json")
        self.assertEqual(self.commit(), (0, ""))
        self.git("switch", "-q", "-c", "api/search", "main")
        self.write("package.json")
        self.refused("shared hotspot")

    def test_a_branch_cannot_loosen_the_rules(self):
        self.git("switch", "-q", "-c", "integrator/tik-1")
        self.choose("off")
        self.write(checker.MAP, 'planner = "integrator"\n[tracks.integrator]\nowns = ["*"]\n')
        self.assertEqual(self.commit()[0], 0)
        self.write("src/web/page.js", "two\n")
        self.refused("owned by web, not integrator")

    def test_the_owner_can_choose_a_warning_or_nothing(self):
        for choice, told in (("warn", True), ("off", False)):
            with self.subTest(choice):
                self.git("switch", "-q", "main")
                self.choose(choice)
                self.commit_unchecked()
                self.git("switch", "-q", "-c", f"api/{choice}")
                self.write("src/web/page.js", choice)
                code, output = self.commit()
                self.assertEqual(code, 0)
                self.assertEqual("owned by web, not api" in output, told)

    def test_a_missing_or_misspelled_choice_blocks(self):
        for number, page in enumerate(('[commits]\noutside_scope = "wran"\n', "[phases]\n")):
            with self.subTest(page):
                self.git("switch", "-q", "main")
                self.write(checker.SETTINGS, page)
                self.commit_unchecked()
                self.git("switch", "-q", "-c", f"api/{number}")
                self.write("src/web/page.js", "two\n")
                self.refused("owned by web, not api")

    def test_a_persons_branch_and_a_detached_commit_are_left_alone(self):
        for name in (["-c", "my-idea"], ["-c", "ideas/web"], ["--detach"]):
            self.git("switch", "-q", *name, "main")
            self.write("src/web/page.js", name[-1])
            self.assertEqual(self.commit(), (0, ""))

    def test_finishing_a_merge_from_main_is_allowed(self):
        self.write("src/api/search.py", "main\n")
        self.git("switch", "-q", "-c", "api/search")
        self.write("src/api/search.py", "api\n")
        self.assertEqual(self.commit()[0], 0)
        self.git("switch", "-q", "main")
        self.write("src/api/search.py", "main\n")
        self.write("src/web/page.js", "two\n")
        self.commit_unchecked()
        self.git("switch", "-q", "api/search")
        self.git("merge", "-q", "main", code=1)
        self.write("src/api/search.py", "both\n")
        self.assertEqual(self.commit()[0], 0)

    def test_the_shared_main_wins_over_the_local_one(self):
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.choose("off")
        self.commit_unchecked()
        self.git("switch", "-q", "-c", "api/search")
        self.write("src/web/page.js", "two\n")
        self.refused("owned by web, not api")

    def test_an_old_python_says_so_and_leaves_it_to_ci(self):
        self.git("switch", "-q", "-c", "api/search")
        self.env["PYTHON"] = "false"
        self.write("src/web/page.js", "two\n")
        code, output = self.commit(hook=True)
        self.assertEqual(code, 0)
        self.assertIn("wasn't checked", output)


class ThisRepository(unittest.TestCase):
    def test_every_track_has_a_brief_and_a_roster_entry(self):
        roster = (ROOT / "docs/tracks/README.md").read_text(encoding="utf-8")
        for key in [*checker.load_map().tracks, *KEYLESS]:
            self.assertTrue((ROOT / "docs/tracks" / f"{key.upper()}.md").is_file(), key)
            self.assertIn(f"({key.upper()}.md)", roster)

    def test_roles_that_own_no_files_have_no_ownership_key(self):
        self.assertFalse(KEYLESS & checker.load_map().tracks.keys())


if __name__ == "__main__":
    unittest.main()

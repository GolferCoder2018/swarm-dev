"""Keep the repository's own safeguards from quietly disappearing."""

import os
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


class RepositoryRules(unittest.TestCase):
    def test_ci_and_the_hook_run_the_same_checks(self):
        workflow = read(".github/workflows/ci.yml")
        self.assertIn("scripts/test.sh", workflow)
        self.assertIn("pull_request:", workflow)
        self.assertIn("scripts/test.sh", read(".githooks/pre-push"))

    def test_the_test_script_runs_every_repository_check(self):
        script = read("scripts/test.sh")
        for command in ("tests/workflow", "check_track_ownership.py --validate", "check_links.py"):
            self.assertIn(command, script)

    def test_ci_judges_a_pr_by_the_base_branch_rules(self):
        workflow = read(".github/workflows/track-ownership.yml")
        self.assertIn('git checkout "$BASE" -- scripts/check_track_ownership.py', workflow)
        self.assertIn('--branch "$BRANCH"', workflow)

    def test_scripts_are_executable(self):
        for path in (
            "scripts/setup.sh",
            "scripts/test.sh",
            "scripts/wave.py",
            "scripts/mandate.py",
            "scripts/publishing.py",
            ".githooks/pre-push",
        ):
            self.assertTrue(os.access(ROOT / path, os.X_OK), path)

    def test_agents_share_one_set_of_rules(self):
        self.assertEqual(read("CLAUDE.md").strip(), "@AGENTS.md")

    def test_the_readme_has_a_north_star(self):
        self.assertRegex(read("README.md"), re.compile(r"^## North Star$", re.MULTILINE))

    def test_env_files_are_not_tracked(self):
        tracked = subprocess.run(
            ["git", "ls-files"], cwd=ROOT, check=True, capture_output=True, text=True
        ).stdout.splitlines()
        names = {Path(path).name for path in tracked}
        secrets = {n for n in names if n == ".env" or n.startswith(".env.")} - {".env.example"}
        self.assertEqual(secrets, set())


if __name__ == "__main__":
    unittest.main()

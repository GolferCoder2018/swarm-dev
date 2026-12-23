"""Check the coordination settings, so a typo can't quietly change who may do what."""

import re
import subprocess
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "docs/coordination"
CHOICES = {"allowed", "ask", "owner"}
# The owner approves each of these every time, whatever else the settings allow.
NEVER_ALLOWED = (
    "merge",
    "deploy",
    "spend_money",
    "use_real_data",
    "change_access",
    "delete_data",
)


def load(name: str) -> dict:
    return tomllib.loads((FOLDER / name).read_text(encoding="utf-8"))


class Coordination(unittest.TestCase):
    def setUp(self):
        self.settings = load("settings.toml")

    def test_authority_uses_known_values(self):
        for action, choice in self.settings["authority"].items():
            self.assertIn(choice, CHOICES, action)

    def test_high_risk_actions_always_need_the_owner(self):
        for action in NEVER_ALLOWED:
            self.assertIn(self.settings["authority"].get(action), CHOICES - {"allowed"}, action)

    def test_every_tik_stage_has_a_brief_and_runs_once(self):
        stages = self.settings["phases"]["tik"]
        self.assertTrue(stages)
        self.assertEqual(len(stages), len(set(stages)))
        for stage in stages:
            self.assertTrue((ROOT / "docs/tracks" / f"{stage.upper()}.md").is_file(), stage)

    def test_every_message_to_the_owner_has_a_template(self):
        messages = (FOLDER / "messages.md").read_text(encoding="utf-8")
        templates = set(re.findall(r"^### `(\w+)`$", messages, re.MULTILINE))
        self.assertLessEqual(set(self.settings["contact"]["send"]), templates)

    def test_limits_are_whole_numbers_above_zero(self):
        checks = self.settings["checks"]
        for value in (
            self.settings["phases"]["max_parallel_tok"],
            checks["every_minutes"],
            checks["stalled_after_minutes"],
        ):
            self.assertIs(type(value), int)
            self.assertGreater(value, 0)

    def test_the_private_state_record_stays_out_of_git(self):
        self.assertIn(".coordination/", (ROOT / ".gitignore").read_text(encoding="utf-8"))
        tracked = subprocess.run(
            ["git", "ls-files", ".coordination"], cwd=ROOT, check=True, capture_output=True
        )
        self.assertEqual(tracked.stdout, b"")

    def test_the_example_state_record_is_valid(self):
        self.assertIn(load("state.example.toml")["phase"], {"TIK", "TOK", "IDLE"})


if __name__ == "__main__":
    unittest.main()

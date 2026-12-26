"""Check the coordination settings, so a typo can't quietly change who may do what."""

import re
import sys
import tomllib
import unittest
from pathlib import Path
from zoneinfo import available_timezones

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import publishing
import reviews
import version_control

FOLDER = ROOT / "docs/coordination"
CHOICES = {"allowed", "ask", "owner"}
# The owner approves each of these every time, whatever else the settings allow.
NEVER_ALLOWED = (
    "override_step",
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

    def test_contact_hours_can_be_read(self):
        contact = self.settings["contact"]
        self.assertRegex(contact["start"], r"^([01]\d|2[0-3]):[0-5]\d$")
        self.assertRegex(contact["end"], r"^(([01]\d|2[0-3]):[0-5]\d|24:00)$")
        self.assertIn(contact["time_zone"], available_timezones())
        self.assertTrue(contact["days"])
        self.assertLessEqual(
            set(contact["days"]), {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}
        )
        self.assertLessEqual(set(contact["urgent"]), set(contact["send"]))

    def test_limits_are_whole_numbers_above_zero(self):
        checks = self.settings["checks"]
        for value in (
            self.settings["phases"]["max_parallel_tok"],
            self.settings["agents"]["max_new_tracks"],
            checks["every_minutes"],
            checks["stalled_after_minutes"],
            checks["confirm_start_within_minutes"],
            checks["refresh_mandate_after_minutes"],
            *checks["after_owner_message"],
        ):
            self.assertIs(type(value), int)
            self.assertGreater(value, 0)

    def test_the_private_state_record_stays_out_of_version_control(self):
        chosen = version_control.settings(ROOT)["system"]
        if chosen == "other":
            self.skipTest("see docs/coordination/version-control.md")
        ignored = (ROOT / {"git": ".gitignore", "perforce": ".p4ignore"}[chosen]).read_text("utf-8")
        self.assertIn(".coordination/", ignored)
        tracked = version_control.system(ROOT).files()
        self.assertEqual([name for name in tracked if name.startswith(".coordination")], [])

    def test_the_main_protection_settings_make_sense(self):
        self.assertEqual(publishing.protection_problems(publishing.protection(ROOT)), [])

    def test_the_commit_check_uses_a_known_choice(self):
        self.assertIn(self.settings["commits"]["outside_scope"], {"block", "warn", "off"})

    def test_the_version_control_settings_make_sense(self):
        chosen = version_control.settings(ROOT)
        self.assertEqual(version_control.problems(chosen, set(reviews.SERVICES)), [])


if __name__ == "__main__":
    unittest.main()

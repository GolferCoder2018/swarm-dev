"""Tests for scripts/mandate.py, in a small made-up project."""

import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import mandate

PAGES = {
    "AGENTS.md": "# Rules\n\nBe careful.\n",
    "docs/coordination/settings.toml": (
        '[authority]\nstart_assigned_work = "allowed"\nopen_draft_pr = "ask"\nmerge = "owner"\n'
    ),
    "docs/track_ownership.toml": (
        'planner = "integrator"\n[tracks.integrator]\nowns = ["docs/*"]\n'
        '[tracks.api]\nowns = ["src/api/*"]\n[tracks.web]\nowns = ["src/web/*"]\n'
    ),
    "docs/tracks/API.md": (
        "# Track API — server\n\n## Scope\n\n- **Never:** Edit the pages.\n\n## Queue\n\n"
        "1. `later` — not now\n\n## Gates\n\n- G1\n\n## Done criteria\n\n- Saving works.\n"
    ),
    "docs/tracks/WEB.md": "# Track WEB — pages\n\n## Scope\n\n- Pages\n",
    "docs/tracks/FIDELITY.md": "# Track FIDELITY — check\n\n## Scope\n\n- Read-only\n",
}
RECORD = """# TIK

## Assignments

| Track | State | Outcome | Files |
| --- | --- | --- | --- |
| [API](../tracks/API.md) | Assigned | {outcome} | `src/api/a\\|b.py` |

## Next

| API | Not an assignment |
"""


@unittest.skipUnless(shutil.which("git"), "Git isn't installed")
class Mandate(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.root = self.home / "notes-api"
        for page, text in PAGES.items():
            self.write(page, text)
        self.git("init", "-q", "-b", "main")

    def write(self, page, text):
        path = self.root / page
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def git(self, *args):
        name = ("-c", "user.name=Test", "-c", "user.email=test@example.com")
        subprocess.run(["git", *name, *args], cwd=self.root, check=True, capture_output=True)

    def publish(self):
        """Put the current files on a main branch at a second folder, used as origin."""
        self.git("init", "-q", "--bare", "-b", "main", str(self.home / "origin.git"))
        self.git("remote", "add", "origin", str(self.home / "origin.git"))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "Setup")
        self.git("push", "-q", "origin", "main")

    def run_command(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = mandate.main(list(args), self.root)
        return code, output.getvalue()

    def card(self, role="api"):
        code, output = self.run_command(role)
        self.assertEqual(code, 0, output)
        return output

    def number(self, role="api"):
        return self.card(role).splitlines()[1]

    def test_a_card_says_what_the_agent_needs(self):
        self.write("docs/progress/2030-01-02-integrator-tik-2.md", RECORD.format(outcome="Save"))
        text = self.card()
        for part in (
            "MANDATE | API — server",
            "**Never:** Edit the pages.",
            "- src/api/*",
            "Assignment from TIK-2\n- State: Assigned\n- Outcome: Save\n- Files: `src/api/a|b.py`",
            "approves each push",
            "open draft pr, merge",
            "- G1",
            "- Saving works.",
            "gives no permission",
        ):
            self.assertIn(part, text)
        self.assertNotIn("not now", text)
        self.assertNotIn("Not an assignment", text)

    def test_the_newest_wave_counts_even_when_archived(self):
        self.write("docs/progress/2030-01-09-integrator-tik-9.md", RECORD.format(outcome="Old"))
        self.write(
            "docs/progress/archive/2030-01-10-integrator-tik-10.md", RECORD.format(outcome="New")
        )
        self.assertIn("Outcome: New", self.card())

    def test_an_unassigned_track_is_told_to_stop(self):
        self.write("docs/progress/2030-01-02-integrator-tik-2.md", RECORD.format(outcome="Save"))
        self.assertIn("Report that you are idle", self.card("web"))

    def test_only_a_track_can_have_the_standing_permission(self):
        page = "docs/coordination/settings.toml"
        self.write(page, PAGES[page].replace('open_draft_pr = "ask"', 'open_draft_pr = "allowed"'))
        self.assertIn("api/ branches and draft PRs", self.card())
        self.assertIn("Not part of this role", self.card("fidelity"))

    def test_the_number_changes_only_with_the_mandate(self):
        first = self.number()
        self.write("docs/tracks/WEB.md", "# Track WEB — other\n")
        self.write("docs/tracks/API.md", PAGES["docs/tracks/API.md"].replace("not now", "never"))
        self.assertEqual(self.number(), first)
        self.write("AGENTS.md", "# Rules\n\nBe very careful.\n")
        second = self.number()
        self.assertNotEqual(second, first)
        self.write("docs/progress/2030-01-02-integrator-tik-2.md", RECORD.format(outcome="Save"))
        self.assertNotEqual(self.number(), second)

    def test_a_branch_cannot_change_its_own_mandate(self):
        self.publish()
        first = self.number()
        self.write("docs/tracks/API.md", PAGES["docs/tracks/API.md"].replace("Never", "Always"))
        self.git("commit", "-q", "-a", "-m", "Loosen")
        self.assertEqual(self.number(), first)

    def test_without_a_connection_the_last_known_card_is_marked(self):
        self.publish()
        first = self.number()
        (self.home / "origin.git").rename(self.home / "gone.git")
        text = self.card()
        self.assertIn(first, text)
        self.assertIn("may be out of date", text)

    def test_the_track_comes_from_the_branch_or_the_folder(self):
        self.assertIn("MANDATE | API", self.run_command()[1])
        self.git("checkout", "-q", "-b", "web/page")
        self.assertIn("MANDATE | WEB", self.run_command()[1])

    def test_it_never_guesses_between_roles_that_share_a_folder(self):
        self.git("checkout", "-q", "-b", "integrator/tik-1")
        self.assertEqual(self.run_command(), (1, mandate.UNKNOWN + "\n"))

    def test_a_hook_never_blocks_a_chat(self):
        self.git("checkout", "-q", "-b", "other/thing")
        self.assertEqual(self.run_command("--hook"), (0, mandate.UNKNOWN + "\n"))
        self.assertEqual(self.run_command("nobody", "--hook")[0], 0)
        self.write("docs/coordination/settings.toml", "oops")
        code, output = self.run_command("api", "--hook")
        self.assertEqual(code, 0)
        self.assertIn("Reread AGENTS.md", output)

    def test_a_name_cannot_reach_other_files(self):
        for name in ("nobody", "../api", "readme"):
            self.assertEqual(self.run_command(name)[0], 1, name)


class ThisProject(unittest.TestCase):
    def test_every_track_and_stage_has_a_card(self):
        ownership = mandate.tomllib.loads((ROOT / mandate.OWNERSHIP).read_text(encoding="utf-8"))
        settings = mandate.tomllib.loads((ROOT / mandate.SETTINGS).read_text(encoding="utf-8"))
        for role in {*ownership["tracks"], *settings["phases"]["tik"], "coordinator"}:
            with self.subTest(role):
                number, text = mandate.card(role, None, mandate.system(ROOT))
                self.assertRegex(number, r"^[0-9a-f]{8}$")
                self.assertIn("\nScope\n", text)

    def test_hooks_run_the_mandate_card(self):
        for page in (".claude/settings.json", ".codex/hooks.json"):
            if (ROOT / page).exists():
                text = json.dumps(json.loads((ROOT / page).read_text(encoding="utf-8")))
                self.assertIn("scripts/mandate.py", text)


if __name__ == "__main__":
    unittest.main()

"""Tests for scripts/targets.py. No machine is contacted here."""

import contextlib
import io
import shutil
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import targets
from shared import SETTINGS

TEST = """
[targets.test]
kind = "ssh"
host = "notes-test"
production = false
deploy = "scripts/deploy.sh test"
check = "curl -fsS https://test.example.com/health"
undo = "scripts/deploy.sh test --previous"
"""
LIVE = """
[targets.live]
kind = "other"
production = true
deploy = "make release"
check = "make smoke"
undo = "make rollback"
"""


class Targets(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for page in ("AGENTS.md", SETTINGS):
            (self.root / page).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / page, self.root / page)
        targets.write(self.root, None)
        self.before = self.pages()
        (self.root / "scripts").mkdir()
        (self.root / "scripts/deploy.sh").touch()
        self.define(TEST + LIVE)
        self.ssh = None
        patch = mock.patch.object(targets, "can_sign_in", lambda host: self.ssh)
        patch.start()
        self.addCleanup(patch.stop)

    def define(self, text):
        (self.root / targets.PAGE).write_text(text, encoding="utf-8")

    def pages(self):
        return [(self.root / p).read_text(encoding="utf-8") for p in ("AGENTS.md", SETTINGS)]

    def run_command(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = targets.main(list(args), self.root)
        return code, output.getvalue()

    def refused(self, reason, command="allow"):
        code, output = self.run_command(command)
        self.assertEqual(code, 1, output)
        self.assertIn(reason, output)
        self.assertEqual(self.pages(), self.before)

    def test_the_permission_names_test_machines_only(self):
        code, output = self.run_command("allow")
        self.assertEqual(code, 0, output)
        authority = tomllib.loads(self.pages()[1])["authority"]
        self.assertEqual((authority["deploy_test"], authority["deploy"]), ("allowed", "owner"))
        text = targets.current(self.root)
        self.assertIn("**test** (SSH host `notes-test`). Deploy: `scripts/deploy.sh test`", text)
        self.assertIn("doesn't cover production", text)
        self.assertNotIn("make release", text)
        self.assertIn("permission is on", self.run_command("check")[1])
        self.assertEqual(self.run_command("ask")[0], 0)
        self.assertEqual(self.pages(), self.before)

    def test_production_alone_can_never_be_allowed(self):
        self.define(LIVE)
        self.assertEqual(self.run_command("check")[0], 0)
        self.refused("every target is production")

    def test_the_permission_leaves_production_out_even_if_it_is_passed_in(self):
        text = targets.permission(targets.load(self.root))
        self.assertIn("**test**", text)
        self.assertNotIn("**live**", text)

    def test_changing_a_machine_ends_the_permission(self):
        self.run_command("allow")
        for old, new in (
            ("deploy.sh test", "deploy.sh other"),
            ("notes-test", "notes-live"),
            ("production = false", "production = true"),
        ):
            with self.subTest(new):
                self.define(TEST.replace(old, new) + LIVE)
                code, output = self.run_command("check")
                self.assertEqual(code, 1)
                self.assertIn("no longer matches the targets", output)

    def test_it_is_refused_until_the_machine_is_ready(self):
        self.ssh = "Permission denied (publickey)."
        self.refused("can't sign in to notes-test: Permission denied")
        self.ssh = None
        for part in ("deploy", "check"):
            kept = [line for line in TEST.splitlines() if not line.startswith(part)]
            self.define("\n".join(kept))
            self.refused(f"test has no {part} command yet")
        self.define(TEST.replace('scripts/deploy.sh test"', 'scripts/gone.sh test"', 1))
        self.refused("scripts/gone.sh doesn't exist")

    def test_a_missing_undo_is_a_warning_the_permission_mentions(self):
        self.define("\n".join(line for line in TEST.splitlines() if not line.startswith("undo")))
        code, output = self.run_command("allow")
        self.assertEqual(code, 0, output)
        self.assertIn("test has no undo command", output)
        self.assertIn("Undo: none, so stop and tell me", targets.current(self.root))

    def test_unsafe_or_unclear_settings_are_refused(self):
        cases = {
            "without a user or address": ('host = "notes-test"', 'host = "root@notes"'),
            "host must be": ('host = "notes-test"', 'host = "203.0.113.7"'),
            "test: host": ('host = "notes-test"', 'host = "-oProxyCommand=x"'),
            "true or false": ("production = false", 'production = "no"'),
            "production must": ("production = false", ""),
            "kind must be": ('kind = "ssh"', 'kind = "vm"'),
            "only an ssh target": ('kind = "ssh"', 'kind = "local"'),
            "unknown setting password": ('kind = "ssh"', 'kind = "ssh"\npassword = "x"'),
            "lowercase": ("[targets.test]", '[targets."My Box"]'),
            "without backquotes": ('undo = "', 'undo = "`x` '),
            "can't read": ('kind = "ssh"', "kind = ssh"),
        }
        for reason, (old, new) in cases.items():
            for command in ("check", "allow"):
                with self.subTest(reason, command=command):
                    self.define(TEST.replace(old, new))
                    self.refused(reason, command)


class SigningIn(unittest.TestCase):
    def test_it_never_waits_for_a_password_and_only_runs_true(self):
        with mock.patch.object(targets, "command") as command:
            command.return_value = mock.Mock(returncode=255, stderr="Warning\nNo route\n")
            self.assertEqual(targets.can_sign_in("box"), "No route")
            command.return_value = mock.Mock(returncode=0)
            self.assertIsNone(targets.can_sign_in("box"))
        self.assertIn("BatchMode=yes", command.call_args.args)
        self.assertEqual(command.call_args.args[-3:], ("--", "box", "true"))


class ThisProject(unittest.TestCase):
    def test_the_targets_can_be_read(self):
        self.assertTrue(targets.load(ROOT))

    def test_agents_settings_and_targets_agree_about_the_permission(self):
        settings = tomllib.loads((ROOT / SETTINGS).read_text(encoding="utf-8"))
        text = targets.current(ROOT)
        if settings["authority"]["deploy_test"] == "allowed":
            tests = {n: t for n, t in targets.load(ROOT).items() if not t["production"]}
            self.assertEqual(text, targets.permission(tests), "run scripts/targets.py allow")
        else:
            self.assertEqual(text, targets.OFF, "change both with scripts/targets.py")


if __name__ == "__main__":
    unittest.main()

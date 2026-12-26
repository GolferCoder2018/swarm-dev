"""Check each version control system. Perforce is a stand-in that follows its documentation."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import check_track_ownership as checker
import mandate
import reviews
import version_control
from shared import OWNERSHIP, SETTINGS, Refused

NOTES = "//depot/notes/main"
MAP = """planner = "integrator"
[tracks.integrator]
owns = ["docs/*"]
[tracks.api]
owns = ["src/api/*"]
"""
# It answers like the examples in Perforce's command reference, from a file of submitted work.
FAKE_P4 = """#!{python}
import json, os, sys
depot = json.load(open(os.environ["FAKE_DEPOT"]))
command, args = sys.argv[1], sys.argv[2:]
if depot.get("down"):
    sys.exit("Perforce client error:\\n\\tConnect to server failed; check $P4PORT.")
def newest(path, limit):
    known = [r for r in depot["files"].get(path, []) if r[0] <= limit]
    return (len(known), *known[-1]) if known else None
if command == "changes":
    assert args[:4] == ["-m", "1", "-s", "submitted"], args
    start = args[4].removesuffix("...")
    numbers = [r[0] for p, all in depot["files"].items() if p.startswith(start) for r in all]
    if numbers:
        print(f"Change {{max(numbers)}} on 2030/01/02 by sam@notes 'Save a note '")
elif command == "print":
    path, _, limit = args[1].rpartition("@")
    found = newest(path, int(limit))
    if args[0] == "-q" and found and found[2] != "delete":
        sys.stdout.write(found[3])
    else:
        print(f"{{args[1]}} - no such file(s).", file=sys.stderr)
elif command == "files":
    spec, _, limit = args[1].rpartition("@")
    for path in sorted(depot["files"]):
        found = newest(path, int(limit))
        if path.startswith(spec.removesuffix("...")) and found and found[2] != "delete":
            print(f"{{path}}#{{found[0]}} - {{found[2]}} change {{found[1]}} (text)")
elif command == "opened":
    for path, action in depot["opened"].get(args[1], []):
        print(f"{{path}}#1 - {{action}} change {{args[1]}} (text)")
"""


class Project(unittest.TestCase):
    chosen = ("git", "main", "none")

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.root = self.home / "notes-api"
        system, main, service = self.chosen
        self.write(
            SETTINGS,
            f'[version_control]\nsystem = "{system}"\nmain = "{main}"\nreviews = "{service}"\n'
            '[authority]\nmerge = "owner"\n',
        )
        self.write(OWNERSHIP, MAP)
        self.write("AGENTS.md", "# Rules\n")
        self.write("docs/tracks/API.md", "# Track API — server\n\n## Scope\n\n- Saving\n")
        # Git hooks can set GIT_DIR, which would point these commands at the real repository.
        clean = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        for patch in (
            mock.patch.dict(os.environ, clean, clear=True),
            mock.patch.object(checker, "ROOT", self.root),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def write(self, page, text):
        path = self.root / page
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def source(self):
        return version_control.system(self.root)

    def card(self):
        output = StringIO()
        with redirect_stdout(output):
            code = mandate.main(["api"], self.root)
        self.assertEqual(code, 0, output.getvalue())
        return output.getvalue()

    def ownership(self, *args):
        output = StringIO()
        with redirect_stdout(output):
            code = checker.main(list(args))
        return code, output.getvalue()


@unittest.skipUnless(shutil.which("git"), "Git isn't installed")
class LocalGit(Project):
    def git(self, *args):
        name = ("-c", "user.name=Test", "-c", "user.email=test@example.invalid")
        command = ["git", *name, "-c", "core.hooksPath=/dev/null", *args]
        result = subprocess.run(command, cwd=self.root, check=True, capture_output=True, text=True)
        return result.stdout.strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")
        return self.git("rev-parse", "HEAD")

    def test_a_branch_cannot_change_the_rules_without_a_remote(self):
        self.git("init", "-q", "-b", "main")
        with self.assertRaisesRegex(Refused, "no main branch yet"):
            self.source().latest()
        main = self.commit()
        before = self.card()
        self.git("switch", "-q", "-c", "api/loosen")
        self.write("AGENTS.md", "# No rules\n")
        self.write("docs/extra.md", "new")
        self.commit()
        source = self.source()
        self.assertEqual(source.latest(), (main, ""))
        self.assertEqual(source.read("AGENTS.md", main), "# Rules\n")
        self.assertNotIn("docs/extra.md", source.names("docs", main))
        self.assertEqual(self.card(), before)
        self.assertEqual(source.task(), "api/loosen")

    def test_a_shared_repository_wins_over_the_local_branch(self):
        self.git("init", "-q", "-b", "main")
        shared = self.commit()
        self.git("init", "-q", "--bare", "-b", "main", str(self.home / "shared.git"))
        self.git("remote", "add", "origin", str(self.home / "shared.git"))
        with self.assertRaisesRegex(Refused, "the remote has no main branch"):
            self.source().latest()
        self.git("push", "-q", "origin", "main")
        self.write("AGENTS.md", "# Local only\n")
        self.commit()
        self.assertEqual(self.source().latest(), (shared, ""))
        (self.home / "shared.git").rename(self.home / "gone.git")
        with self.assertRaisesRegex(Refused, "can't fetch"):
            self.source().latest()

    def test_a_finished_local_change_is_a_new_commit_with_files(self):
        self.git("init", "-q", "-b", "main")
        main = self.commit()
        self.git("switch", "-q", "-c", "api/search")
        self.git("commit", "-q", "--allow-empty", "-m", "nothing")
        empty = self.git("rev-parse", "HEAD")
        self.write("src/api/search.py", "new")
        done = self.commit()
        source = self.source()
        self.assertEqual(source.change(done[:8]), done)
        for name, reason in {
            main: "already on main",
            empty: "changes no files",
            "f" * 40: "has no commit",
            "api/search": "isn't a commit",
            "--all": "isn't a commit",
        }.items():
            with self.subTest(name), self.assertRaisesRegex(Refused, reason):
                source.change(name)


class Perforce(Project):
    chosen = ("perforce", NOTES, "none")

    def setUp(self):
        super().setUp()
        tool = self.home / "bin/p4"
        tool.parent.mkdir()
        tool.write_text(FAKE_P4.format(python=sys.executable), encoding="utf-8")
        tool.chmod(0o755)
        self.depot = {"files": {}, "opened": {}}
        for page in (SETTINGS, OWNERSHIP, "AGENTS.md", "docs/tracks/API.md"):
            text = (self.root / page).read_text(encoding="utf-8")
            self.depot["files"][f"{NOTES}/{page}"] = [[7, "add", text]]
        self.save()
        paths = {"PATH": f"{tool.parent}{os.pathsep}{os.environ['PATH']}"}
        patch = mock.patch.dict(os.environ, {**paths, "FAKE_DEPOT": str(self.home / "depot.json")})
        patch.start()
        self.addCleanup(patch.stop)

    def save(self, **change):
        self.depot |= change
        (self.home / "depot.json").write_text(json.dumps(self.depot), encoding="utf-8")

    def test_it_reads_submitted_work_and_not_the_workspace(self):
        before = self.card()
        self.write("AGENTS.md", "# No rules\n")
        self.write("docs/extra.md", "new")
        source = self.source()
        self.assertEqual(source.latest(), ("7", ""))
        self.assertEqual(source.read("AGENTS.md", "7"), "# Rules\n")
        self.assertIsNone(source.read("docs/extra.md", "7"))
        self.assertEqual(
            sorted(source.names("docs", "7")), sorted([SETTINGS, OWNERSHIP, "docs/tracks/API.md"])
        )
        self.assertEqual(self.card(), before)

    def test_a_later_submit_counts_from_its_own_changelist(self):
        self.depot["files"][f"{NOTES}/AGENTS.md"].append([9, "edit", "# New rules\n"])
        self.depot["files"][f"{NOTES}/docs/tracks/API.md"].append([10, "delete", ""])
        self.save()
        source = self.source()
        self.assertEqual(source.latest()[0], "10")
        self.assertEqual(source.read("AGENTS.md", "8"), "# Rules\n")
        self.assertEqual(source.read("AGENTS.md", "10"), "# New rules\n")
        self.assertIsNone(source.read("docs/tracks/API.md", "10"))
        self.assertNotIn("docs/tracks/API.md", source.names("docs", "10"))

    def test_an_unreachable_server_is_refused_or_marked(self):
        self.save(down=True)
        with self.assertRaisesRegex(Refused, "can't read //depot/notes/main"):
            self.source().latest()
        self.assertIn("not from the main line", self.card())

    def test_an_empty_depot_path_is_refused(self):
        self.save(files={})
        with self.assertRaisesRegex(Refused, "nothing is submitted there yet"):
            self.source().latest()

    def test_a_changelist_is_held_to_the_submitted_map(self):
        note = f"{NOTES}/docs/progress/2030-01-02-api-save.md"
        self.depot["opened"] = {
            "12": [[note, "add"], [f"{NOTES}/src/api/save.py", "edit"]],
            "13": [[note, "add"], [f"{NOTES}/docs/roadmap.md", "delete"]],
            "14": [[note, "add"], ["//depot/other/main/a.py", "edit"]],
        }
        self.save()
        self.write(OWNERSHIP, MAP.replace("src/api/*", "*").replace("docs/*", "none"))
        self.assertEqual(self.ownership("--changelist", "12")[0], 0)
        code, output = self.ownership("--changelist", "13")
        self.assertEqual(code, 1)
        self.assertIn("docs/roadmap.md: owned by integrator, not api", output)
        for number, reason in (("14", "isn't under"), ("15", "no open files")):
            with self.assertRaisesRegex(SystemExit, reason):
                self.ownership("--changelist", number)


class AnotherSystem(Project):
    chosen = ("other", "main", "none")

    def test_local_changes_are_checked_by_hand(self):
        for name in ("perforce", "other"):
            with self.assertRaisesRegex(Refused, "add --seen"):
                version_control.SYSTEMS[name](self.root, NOTES).change("12")

    def test_it_reads_this_folder_and_says_so(self):
        source = self.source()
        self.assertEqual(source.latest(), (None, version_control.FROM_FOLDER))
        self.assertIn(version_control.FROM_FOLDER, self.card())
        self.write(".coordination/state.json", "{}")
        self.assertNotIn(".coordination/state.json", source.files())
        self.assertIn("AGENTS.md", source.files())

    def test_a_list_of_changes_is_checked(self):
        note = "A docs/progress/2030-01-02-api-save.md"
        changes = self.home / "changes.txt"
        for line, code in (("M src/api/a.py", 0), ("D docs/roadmap.md", 1)):
            changes.write_text(f"{note}\n\n{line}\n", encoding="utf-8")
            result, output = self.ownership("--changes", str(changes))
            self.assertEqual(result, code, output)
            self.assertIn(version_control.FROM_FOLDER, output)
        with mock.patch.object(sys, "stdin", StringIO(f"{note}\nD docs/roadmap.md\n")):
            self.assertEqual(self.ownership("--changes", "-")[0], 1)

    def test_a_path_cannot_be_disguised(self):
        for line in (
            "M ./docs/roadmap.md",
            "M src/api/../../docs/roadmap.md",
            "M docs//roadmap.md",
            "M /docs/roadmap.md",
            "M docs\\roadmap.md",
            "R docs/roadmap.md",
            "docs/roadmap.md",
            "",
        ):
            with self.subTest(line), self.assertRaises(SystemExit):
                checker.listed_changes(line)


class Settings(unittest.TestCase):
    def test_older_projects_keep_using_github(self):
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / SETTINGS
            page.parent.mkdir(parents=True)
            page.write_text('assistant = "none"\n', encoding="utf-8")
            self.assertEqual(
                version_control.settings(Path(folder)),
                {"system": "git", "main": "main", "reviews": "github"},
            )

    def test_mistakes_are_explained(self):
        def found(system, main, service):
            chosen = {"system": system, "main": main, "reviews": service}
            return " ".join(version_control.problems(chosen, set(reviews.SERVICES)))

        for good in (("git", "main", "github"), ("git", "main", "none"), ("other", "", "none")):
            self.assertEqual(found(*good), "")
        self.assertEqual(found("perforce", NOTES, "none"), "")
        self.assertIn("system must be one of", found("svn", "main", "none"))
        self.assertIn("reviews must be one of", found("git", "main", "gitlab"))
        self.assertIn("only when system is git", found("perforce", NOTES, "github"))
        for path in ("main", "//depot/notes/...", "//depot/notes/", "//depot/a b", "//depot/a@7"):
            self.assertIn("depot path", found("perforce", path, "none"), path)
        self.assertIn("branch name", found("git", "--upload-pack=x", "none"))


class GitHubReviews(unittest.TestCase):
    def review(self, number="7", base="main", merged=False):
        answers = {
            "/pulls/7": {
                "head": {"ref": "integrator/tik-1", "sha": "p" * 40},
                "base": {"ref": base},
                "merged": merged,
                "merged_at": "2030-01-02T03:04:05Z" if merged else None,
                "changed_files": 3,
                "state": "closed" if merged else "open",
            },
            "": {"default_branch": "main"},
        }
        with mock.patch.object(reviews, "github", answers.__getitem__):
            return reviews.GitHub().review(number)

    def test_a_pr_is_described(self):
        self.assertEqual(
            self.review(),
            {
                "task": "integrator/tik-1",
                "version": "p" * 40,
                "for_main": True,
                "state": "open",
                "merged_at": None,
                "files": 3,
            },
        )
        self.assertEqual(self.review(merged=True)["merged_at"], "2030-01-02T03:04:05Z")
        self.assertEqual(self.review(merged=True)["state"], "merged")
        self.assertFalse(self.review(base="old")["for_main"])
        with self.assertRaisesRegex(Refused, "isn't a PR number"):
            self.review("7/../8")


if __name__ == "__main__":
    unittest.main()

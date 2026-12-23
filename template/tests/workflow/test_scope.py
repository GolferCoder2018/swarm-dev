"""Check that every part of the spec gets a track, and that a new one is added safely."""

import contextlib
import io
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

import wave

import check_track_ownership
import mandate
import scope
import spec_gap
from shared import Refused
from version_control import system

SPEC = """# Requirements

## R1 — Save

- **Must:** Save a note.

## R2 — Find

- **Must:** Find a note.
"""
ARCHITECTURE = """# Architecture

## Overview

One page and one server.

```text
## Not a section
```

## Data

Notes.
"""
SETTINGS = """[version_control]
system = "git"
main = "main"

[phases]
tik = ["fidelity", "recorder", "scope", "integrator"]

[agents]
documents = ["docs/architecture.md"]
max_new_tracks = 1

[authority]
add_track = "allowed"
open_draft_pr = "ask"
"""
OWNERSHIP = """planner = "integrator"

[tracks.integrator]
owns = [
  "docs/tracks/*",
  "scripts/*",
]

[tracks.architecture]
strict = true
owns = ["docs/requirements.md", "docs/architecture.md"]

[tracks.api]
owns = ["src/api/*"]

[tracks.web]
owns = ["src/web/*"]

# Shared by everyone.
[hotspots]
paths = ["package.json"]
"""
ALL = ["R1", "R2", "architecture.md: Overview", "architecture.md: Data"]
SEARCH = {
    "--outcome": ["find any note"],
    "--files": ["src/search/*", "tests/search/*"],
    "--covers": ["R2"],
    "--reason": ["API had R2 for two waves and never reached it"],
}


def gap_page(**statuses):
    needs = spec_gap.requirements(SPEC)
    rows = [
        dict(zip(spec_gap.COLUMNS, (name, needs[name].spec, *state, ""), strict=True))
        for name, state in statuses.items()
    ]
    table = spec_gap.render(spec_gap.COLUMNS, rows)
    return f"## Now\n\n{table}\n\n## Trend\n\n{spec_gap.render(spec_gap.TOTALS, [])}\n"


@unittest.skipUnless(shutil.which("git"), "Git isn't installed")
class ScopeTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        for page, text in {
            "docs/requirements.md": SPEC,
            "docs/architecture.md": ARCHITECTURE,
            "docs/coordination/settings.toml": SETTINGS,
            "docs/track_ownership.toml": OWNERSHIP,
            "docs/agent_coverage.md": f"## Now\n\n{spec_gap.render(scope.COLUMNS, [])}\n",
            "docs/spec_gap.md": gap_page(
                R1=("Met", "a test", "—"), R2=("Not built", "none", "TIK-1")
            ),
            "docs/tracks/API.md": "# Track API — server\n\n## Scope\n\n- Server\n",
            "AGENTS.md": "# Rules\n",
            "src/api/notes.py": "",
            "src/api/find.py": "",
            "package.json": "{}",
        }.items():
            self.write(page, text)
        for page in (scope.TEMPLATE, scope.ROSTER):
            self.write(page, (ROOT / page).read_text(encoding="utf-8"))
        self.git("init", "-q", "-b", "main")
        self.commit()

    def write(self, page, text):
        path = self.root / page
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def read(self, page):
        return (self.root / page).read_text(encoding="utf-8")

    def edit(self, page, old, new):
        text = self.read(page)
        self.assertEqual(text.count(old), 1, old)
        self.write(page, text.replace(old, new))

    def git(self, *args):
        name = ("-c", "user.name=Test", "-c", "user.email=test@example.com")
        subprocess.run(["git", *name, *args], cwd=self.root, check=True, capture_output=True)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "Change", "--allow-empty")

    def run_command(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = scope.main(list(args), self.root)
        return code, output.getvalue()

    def ok(self, *args):
        code, output = self.run_command(*args)
        self.assertEqual(code, 0, output)
        return output

    def refused(self, reason, *args):
        """The command is refused for this reason, and no file changes."""

        def files():
            return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

        before = files()
        code, output = self.run_command(*args)
        self.assertEqual(code, 1, output)
        self.assertIn(reason, output)
        self.assertEqual(files(), before)

    def cover_all(self):
        self.ok("assign", *ALL, "--to", "api")

    def search(self, key="search", **changes):
        given = {**SEARCH, **{f"--{name}": value for name, value in changes.items()}}
        return ["add", key, *(part for name, value in given.items() for part in (name, *value))]


class Coverage(ScopeTest):
    def test_every_section_is_listed_until_it_has_a_track(self):
        text = self.ok("status")
        for name in ALL:
            self.assertIn(f"review   {name}  no track", text)
        self.assertNotIn("Not a section", text)
        self.cover_all()
        text = self.ok("status")
        self.assertNotIn("review ", text)
        self.assertIn("covered  architecture.md: Data  API", text)

    def test_a_changed_section_is_looked_at_again_until_confirmed(self):
        self.cover_all()
        self.edit("docs/requirements.md", "Find a note", "Find a shared note")
        self.edit("docs/architecture.md", "Notes.", "Notes and people.")
        text = self.ok("status")
        self.assertIn("review   R2  it changed after API was chosen", text)
        self.assertIn("review   architecture.md: Data  it changed", text)
        self.assertIn("covered  R1  API", text)
        self.ok("assign", "R2", "architecture.md: Data", "--to", "api")
        self.assertNotIn("review ", self.ok("status"))

    def test_text_in_a_code_block_belongs_to_its_section(self):
        before = scope.document_sections("a.md", ARCHITECTURE)
        after = scope.document_sections("a.md", ARCHITECTURE.replace("## Not", "## Still not"))
        self.assertEqual(list(before), ["a.md: Overview", "a.md: Data"])
        self.assertNotEqual(before["a.md: Overview"], after["a.md: Overview"])
        self.assertEqual(before["a.md: Data"], after["a.md: Data"])
        self.assertEqual(list(scope.document_sections("b.md", "Just text")), ["b.md"])
        with self.assertRaisesRegex(Refused, "two sections"):
            scope.document_sections("a.md", "## A\n\n## A\n")

    def test_a_move_needs_a_reason_and_keeps_it(self):
        self.cover_all()
        self.refused("Add --from api", "assign", "R2", "--to", "web", "--reason", "x")
        self.refused("say why R2 moves", "assign", "R2", "--to", "web", "--from", "api")
        move = ("assign", "R2", "--to", "web", "--from", "api", "--reason", "WEB has | room")
        text = self.ok(*move)
        self.assertIn("API no longer has this in its scope", text)
        self.assertIn("| WEB | WEB has \\| room |", self.read(scope.PAGE))
        self.ok("assign", "R2", "--to", "web")
        self.assertIn("WEB has \\| room", self.read(scope.PAGE))

    def test_a_requirement_needs_a_track_that_can_build_it(self):
        self.refused("ARCHITECTURE doesn't build", "assign", "R1", "--to", "architecture")
        self.refused("INTEGRATOR doesn't build", "assign", "R1", "--to", "integrator")
        self.refused("needs a track", "assign", "R1", "--to", "none", "--reason", "later")
        self.refused("there is no track JOBS", "assign", "R1", "--to", "jobs")
        self.refused("no section 'R9'", "assign", "R9", "--to", "api")
        name = "architecture.md: Overview"
        self.refused("None needs a reason", "assign", name, "--to", "none")
        self.ok("assign", name, "--to", "none", "--reason", "It asks nobody to act")
        self.ok("assign", "architecture.md: Data", "--to", "architecture")

    def test_check_fails_on_mistakes_and_warns_about_work(self):
        self.assertIn("::warning::R1 needs a track", self.ok("check"))
        self.cover_all()
        self.assertNotIn("::", self.ok("check"))
        self.edit(scope.OWNERSHIP, '[tracks.api]\nowns = ["src/api/*"]\n', "")
        self.refused("R1: there is no track API", "check")

    def test_a_removed_section_leaves_the_page(self):
        self.cover_all()
        self.write("docs/requirements.md", SPEC.partition("## R2")[0])
        self.assertIn("removed  R2", self.ok("status"))
        self.ok("assign", "R1", "--to", "api")
        self.assertNotIn("| R2 |", self.read(scope.PAGE))

    def test_a_missing_document_is_reported(self):
        (self.root / "docs/architecture.md").unlink()
        self.refused("it is missing", "status")


class Signs(ScopeTest):
    def waves(self, *states):
        for number, (api, web) in enumerate(states, 1):
            self.write(
                f"docs/progress/2030-01-0{number}-integrator-tik-{number}.md",
                "## Assignments\n\n| Track | State |\n| --- | --- |\n"
                f"| [API](../tracks/API.md) | {api} |\n| WEB | {web} |\n",
            )

    def test_a_busy_track_and_an_idle_one_stand_out_after_three_waves(self):
        self.cover_all()
        self.waves(("Assigned", "Idle"), ("Assigned", "Idle"))
        text = self.ok("status")
        self.assertIn("API  4 sections, 1 open gaps, 2 files, assigned in 2 of the last 2", text)
        self.assertNotIn("open for", text)
        self.assertNotIn("no work", text)
        self.waves(*[("Assigned", "Idle")] * 3)
        # RECORDER has started this TIK's record, which has no assignments yet.
        self.write("docs/progress/2030-01-04-integrator-tik-4.md", "## Record\n")
        text = self.ok("status")
        self.assertIn("look     API  open for 3 waves: R2", text)
        self.assertIn("look     WEB  no work in 3 waves", text)
        self.assertNotIn("look     API  no work", text)

    def test_a_steady_project_needs_nothing(self):
        self.cover_all()
        self.assertIn("look     WEB  it isn't responsible for anything", self.ok("status"))
        self.ok("assign", "R1", "--to", "web", "--from", "api", "--reason", "It is a page")
        self.assertIn("Nothing needs a change", self.ok("status"))


class Adding(ScopeTest):
    def test_a_new_track_is_complete(self):
        self.cover_all()
        text = self.ok(*self.search(**{"from": ["api"]}))
        self.assertIn("only after the owner merges", text)
        before, after = tomllib.loads(OWNERSHIP), tomllib.loads(self.read(scope.OWNERSHIP))
        self.assertEqual(after["tracks"].pop("search"), {"owns": SEARCH["--files"]})
        self.assertEqual(after, before)
        self.assertIn("# Shared by everyone.\n[hotspots]", self.read(scope.OWNERSHIP))
        page = self.read("docs/tracks/SEARCH.md")
        self.assertIn("# Track SEARCH — find any note", page)
        self.assertIn("**Review this role** after three waves", page)
        self.assertNotIn("<", page)
        self.assertIn("| [SEARCH](SEARCH.md) | `search` | TOK | find any note |\n", self.roster())
        self.assertIn("| SEARCH | API had R2", self.read(scope.PAGE))
        self.ok("check")
        self.commit()
        card = mandate.card("search", None, system(self.root))[1]
        self.assertIn("Parts of the spec you answer for\n- R2\n", card)
        self.assertIn("- src/search/*", card)

    def roster(self):
        return self.read(scope.ROSTER)

    def test_a_track_that_could_not_work_is_refused(self):
        for reason, changes in {
            "isn't met yet": {"covers": ["R1"]},
            "no section 'R7'": {"covers": ["R2", "R7"]},
            "in the scope of API": {"files": ["src/api/search/*"]},
            "every track shares": {"files": ["package.json"]},
            "INTEGRATOR, which keeps": {"files": ["docs/tracks/SEARCH.md"]},
            "from the project folder": {"files": ["../other/*"]},
            "give an outcome": {"reason": [" "]},
        }.items():
            with self.subTest(reason):
                self.refused(reason, *self.search(**changes))
        for key in ("api", "integrator", "fidelity", "scope", "coordinator", "none"):
            self.refused("already a track", *self.search(key))
        self.refused("letters A to Z", *self.search("full-text"))

    def test_one_tik_adds_only_as_many_as_the_owner_set(self):
        self.ok(*self.search())
        self.refused("limit is 1", *self.search("sync", files=["src/sync/*"]))
        # The branch can't raise its own limit or permission.
        self.edit(scope.SETTINGS, "max_new_tracks = 1", "max_new_tracks = 9")
        self.refused("limit is 1", *self.search("sync", files=["src/sync/*"]))
        self.commit()
        self.ok(*self.search("sync", files=["src/sync/*"], **{"from": ["search"]}))

    def test_the_owner_decides_whether_tracks_may_be_added(self):
        self.edit(scope.SETTINGS, 'add_track = "allowed"', 'add_track = "ask"')
        self.commit()
        self.refused("closest track for now", *self.search())
        self.edit(scope.SETTINGS, 'add_track = "ask"', 'add_track = "allowed"')
        self.refused("closest track for now", *self.search())
        self.edit(scope.SETTINGS, 'add_track = "allowed"', 'add_track = "owner"')
        self.commit()
        self.refused("only the owner", *self.search(words=["Yes"]))
        self.edit(scope.SETTINGS, 'add_track = "owner"', "")
        self.commit()
        self.refused("closest track for now", *self.search())
        self.assertIn("'Yes, add it'", self.ok(*self.search(words=["Yes, add it"])))


class Moving(ScopeTest):
    """What one track gains, another loses in the same step."""

    PART = ("src/api/search/*", "src/api/find.py")

    def setUp(self):
        super().setUp()
        for name in ("API", "WEB"):
            text = f"# Track {name}\n\n## Scope\n\n- **Owns:** `src/{name.lower()}/`,\n  and more\n"
            self.write(f"docs/tracks/{name}.md", text + "- **Never:** Guess.\n")
        self.commit()
        self.cover_all()

    def split(self):
        return self.ok(*self.search(files=self.PART, **{"from": ["api"]}))

    def tracks(self):
        return tomllib.loads(self.read(scope.OWNERSHIP))["tracks"]

    def judge(self, track, path):
        ownership = check_track_ownership.load_map(self.read(scope.OWNERSHIP))
        note = ("A", f"docs/progress/2030-01-02-{track}-x.md")
        return check_track_ownership.check([note, ("M", path)], ownership).errors

    def test_a_split_shrinks_the_first_track_everywhere(self):
        before = mandate.card("api", None, system(self.root))
        text = self.split()
        self.assertIn("Taken from API.", text)
        self.assertIn("API no longer has this in its scope", text)
        self.assertIn("move its queue items for it to SEARCH", text)
        self.assertEqual(self.tracks()["api"], {"owns": ["src/api/*"], "except": list(self.PART)})
        page = self.read("docs/tracks/API.md")
        self.assertIn(
            "- **Owns:** `src/api/*`, except `src/api/search/*`, which belongs to SEARCH, except "
            "`src/api/find.py`, which belongs to SEARCH\n- **Never:** Guess.",
            page,
        )
        self.ok("check")
        after = mandate.card("api", None, system(self.root))
        self.assertNotEqual(before[0], after[0])
        self.assertIn("- Not src/api/search/*. Another track owns it.", after[1])
        self.assertNotIn("- R2", after[1])

    def test_ci_enforces_the_new_scopes(self):
        self.assertEqual(self.judge("api", "src/api/find.py"), [])
        self.split()
        self.assertTrue(self.judge("api", "src/api/find.py"))
        self.assertTrue(self.judge("api", "src/api/search/new.py"))
        self.assertEqual(self.judge("api", "src/api/notes.py"), [])
        self.assertEqual(self.judge("search", "src/api/search/new.py"), [])
        self.assertTrue(self.judge("search", "src/api/notes.py"))
        found = check_track_ownership.validate(
            ["src/api/find.py", "src/api/notes.py", "src/api/search/a.py"],
            check_track_ownership.load_map(self.read(scope.OWNERSHIP)),
        )
        self.assertEqual(found.errors + found.warnings, [])

    def test_an_overlap_is_never_left_behind(self):
        self.refused("take it out", *self.search(files=self.PART))
        self.refused("R2 is in the scope of API", *self.search())
        self.refused(
            "would have no files left", *self.search(files=["src/api/*"], **{"from": ["api"]})
        )
        self.refused(
            "nothing here comes from WEB", *self.search(files=self.PART, **{"from": ["api", "web"]})
        )
        self.refused("not JOBS", *self.search(**{"from": ["jobs"]}))

    def test_check_finds_an_overlap_made_by_hand(self):
        self.edit(scope.OWNERSHIP, '["src/web/*"]', '["src/web/*", "src/api/pages/*"]')
        self.refused("API and WEB both own", "check")
        self.edit(scope.OWNERSHIP, '"src/api/*"]', '"src/api/*"]\nexcept = ["src/api/pages/*"]')
        self.ok("check")
        self.edit(scope.OWNERSHIP, ', "src/api/pages/*"]\n\n#', "]\n\n#")
        self.refused("none owns it", "check")

    def test_files_can_move_between_existing_tracks_and_back(self):
        start = self.tracks()
        there = ("assign", "R2", "--files", "src/api/find.py", "--reason", "It is a page")
        self.ok(*there, "--to", "web", "--from", "api")
        self.assertEqual(self.tracks()["web"]["owns"], ["src/web/*", "src/api/find.py"])
        self.assertIn("`src/api/find.py`", self.read("docs/tracks/WEB.md"))
        self.assertIn("except `src/api/find.py`", self.read("docs/tracks/API.md"))
        self.ok("check")
        self.ok(*there, "--to", "api", "--from", "web")
        self.assertEqual(self.tracks(), start)
        self.assertNotIn("except", self.read("docs/tracks/API.md"))
        self.ok("check")

    def test_part_of_a_new_scope_can_move_on(self):
        self.edit(scope.SETTINGS, "max_new_tracks = 1", "max_new_tracks = 2")
        self.commit()
        self.split()
        more = {"files": ["src/api/search/index/*"], "from": ["search"]}
        self.ok(*self.search("ranking", **more))
        self.ok("check")
        self.assertEqual(self.judge("ranking", "src/api/search/index/a.py"), [])
        for track in ("api", "search"):
            self.assertTrue(self.judge(track, "src/api/search/index/a.py"), track)

    def test_the_planner_and_the_spec_keep_their_files(self):
        self.refused("can't take over files", "assign", "R1", "--to", "integrator", "--files", "x")
        for path, name in (
            ("scripts/a.py", "integrator"),
            ("docs/requirements.md", "architecture"),
        ):
            taken = self.search(files=[path], **{"from": [name]})
            self.refused("keeps its files", *taken)

    def test_a_brief_that_cannot_be_updated_stops_the_change(self):
        self.edit("docs/tracks/API.md", "- **Owns:**", "- Has:")
        self.refused("needs one line", *self.search(files=self.PART, **{"from": ["api"]}))


class BeforeTok(ScopeTest):
    """TOK waits until every part of the measured spec has a track."""

    def problems(self, reviewed=None):
        with (
            mock.patch.object(wave, "system", lambda: system(self.root)),
            mock.patch.object(wave, "ROOT", self.root),
        ):
            settings = tomllib.loads(self.read(scope.OWNERSHIP))
            return " ".join(wave.agent_problems(settings, reviewed))

    def version(self):
        return system(self.root).latest()[0]

    def test_tok_waits_for_a_track_for_every_section(self):
        self.assertIn("R1 has no settled track", self.problems())
        self.cover_all()
        self.assertIn("R1 has no settled track", self.problems(), "it isn't on main yet")
        self.commit()
        self.assertEqual(self.problems(), "")

    def test_a_spec_change_after_the_review_waits_for_the_next_tik(self):
        self.cover_all()
        self.commit()
        reviewed = self.version()
        self.write("docs/requirements.md", SPEC + "\n## R3 — Share\n\n- **Must:** Share.\n")
        self.commit()
        self.assertEqual(self.problems(reviewed), "")
        self.assertIn("R3 has no settled track", self.problems())

    def test_projects_without_this_stage_are_not_checked(self):
        self.edit(scope.SETTINGS, '"scope", ', "")
        self.commit()
        self.assertEqual(self.problems(), "")

    def test_projects_without_the_page_are_not_checked(self):
        (self.root / scope.PAGE).unlink()
        self.commit()
        self.assertEqual(self.problems(), "")


if __name__ == "__main__":
    unittest.main()

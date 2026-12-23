"""Check that the gap between the spec and the code is measured in full and honestly."""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import wave

import spec_gap
from shared import Refused

SPEC = """# Requirements

## R1 — Save

- **Must:** Save a note.
- **Check:** Reload and see it.
- **Decided in:** D1

## R2 — Delete

- **Must:** Delete a note.
- **Decided in:** D1
"""
DECISIONS = """## Decisions

| ID | Date | Decision | Status |
| --- | --- | --- | --- |
| D1 | 2030-01-01 | Start | Approved |
| D2 | 2030-01-02 | Share notes | Proposed |
"""
BLANK = f"""# Spec gap

## Now

{spec_gap.render(spec_gap.COLUMNS, [])}

## Trend

{spec_gap.render(spec_gap.TOTALS, [])}
"""
OWNERSHIP = {
    "planner": "integrator",
    "tracks": {"integrator": {}, "architecture": {"owns": ["docs/requirements.md"]}, "api": {}},
}


def measure(statuses, spec=SPEC, text=BLANK):
    """Write what FIDELITY found into the page, as RECORDER would."""
    needs = spec_gap.requirements(spec)
    rows = [
        dict(zip(spec_gap.COLUMNS, (name, needs[name].spec, status, "test", "", ""), strict=True))
        for name, status in statuses.items()
    ]
    return spec_gap.replace_table(text, "Now", spec_gap.render(spec_gap.COLUMNS, rows))


class Loop(unittest.TestCase):
    """Follow the gap over several waves."""

    def setUp(self):
        self.page, self.tik = BLANK, 0

    def tik_with(self, statuses, spec=SPEC):
        self.tik += 1
        filled = measure(statuses, spec, self.page)
        needs = spec_gap.requirements(spec)
        self.page = spec_gap.record(filled, self.page, needs, self.tik, "abc1234")
        self.last = spec_gap.history(self.page)[-1]
        return " ".join(spec_gap.verdict(spec_gap.history(self.page)))

    def test_the_code_catches_up_with_the_spec(self):
        self.tik_with({"R1": "Not built", "R2": "Not built"})
        self.assertEqual((self.last["Open"], self.last["Opened by spec"]), ("2", "R1, R2"))
        self.assertEqual(self.last["Oldest"], "R1 (TIK-1)")
        text = self.tik_with({"R1": "Met", "R2": "Partly met"})
        self.assertEqual((self.last["Met"], self.last["Closed by code"]), ("1", "R1"))
        self.assertEqual(self.last["Oldest"], "R2 (TIK-1)")
        self.assertNotIn("CHECK", text)

    def test_something_that_breaks_is_told_apart_from_new_work(self):
        self.tik_with({"R1": "Met", "R2": "Met"})
        more = SPEC + "\n## R3 — Share\n\n- **Must:** Share a note.\n"
        self.tik_with({"R1": "Partly met", "R2": "Met", "R3": "Not built"}, more)
        self.assertEqual((self.last["Opened by code"], self.last["Opened by spec"]), ("R1", "R3"))
        self.assertIn("| R1 | ", self.page)
        self.assertEqual(spec_gap.measured(self.page)["R1"]["Open since"], "TIK-2")

    def test_moving_the_target_does_not_count_as_a_fix(self):
        for spec, statuses in (
            (SPEC.replace("Delete a note", "Hide a note"), {"R1": "Met", "R2": "Met"}),
            (SPEC.partition("## R2")[0], {"R1": "Met"}),
        ):
            with self.subTest(statuses):
                self.setUp()
                self.tik_with({"R1": "Met", "R2": "Not built"})
                text = self.tik_with(statuses, spec)
                self.assertEqual(self.last["Closed by spec"], "R2")
                self.assertEqual(self.last["Closed by code"], "—")
                self.assertIn("CHECK", text)

    def test_a_loop_that_makes_no_progress_is_reported(self):
        stuck = {"R1": "Not built", "R2": "Partly met"}
        self.assertNotIn("NOT CONVERGING", self.tik_with(stuck))
        self.assertNotIn("NOT CONVERGING", self.tik_with(stuck))
        self.assertIn("NOT CONVERGING", self.tik_with(stuck))
        self.assertNotIn("NOT CONVERGING", self.tik_with({"R1": "Met", "R2": "Partly met"}))

    def test_new_spec_or_a_finished_one_is_not_a_failure(self):
        self.tik_with({"R1": "Met", "R2": "Not built"})
        self.tik_with({"R1": "Met", "R2": "Not built"})
        more = SPEC + "\n## R3 — Share\n\n- **Must:** Share a note.\n"
        text = self.tik_with({"R1": "Met", "R2": "Not built", "R3": "Not built"}, more)
        self.assertNotIn("NOT CONVERGING", text)
        self.setUp()
        for _ in range(4):
            text = self.tik_with({"R1": "Met", "R2": "Met"})
        self.assertNotIn("NOT CONVERGING", text)

    def test_recording_twice_adds_one_line(self):
        self.tik_with({"R1": "Met", "R2": "Not built"})
        needs = spec_gap.requirements(SPEC)
        again = spec_gap.record(self.page, self.page, needs, 1, "abc1234")
        self.assertEqual(len(spec_gap.history(again)), 1)


class Measuring(unittest.TestCase):
    def test_nothing_can_be_left_out_or_go_stale(self):
        needs = spec_gap.requirements(SPEC)
        with self.assertRaisesRegex(Refused, "R2: new"):
            spec_gap.record(measure({"R1": "Met"}), BLANK, needs, 1, "abc")
        changed = spec_gap.requirements(SPEC.replace("Reload", "Restart"))
        with self.assertRaisesRegex(Refused, "R1: the requirement changed"):
            spec_gap.record(measure({"R1": "Met", "R2": "Met"}), BLANK, changed, 1, "abc")

    def test_only_what_is_required_counts_as_a_change(self):
        first = spec_gap.requirements(SPEC)["R1"].spec
        same = (
            SPEC.replace("— Save", "— Keep").replace("D1", "D9", 1).replace("\n- **C", "\n\n- **C")
        )
        self.assertEqual(spec_gap.requirements(same)["R1"].spec, first)
        self.assertNotEqual(spec_gap.requirements(SPEC.replace("Reload", "Wait"))["R1"].spec, first)

    def test_mistakes_are_found(self):
        def found(spec=SPEC, gap=BLANK):
            return [" ".join(part) for part in spec_gap.mistakes(spec, gap, DECISIONS)]

        self.assertEqual(found()[0], "")
        self.assertIn("R1 needs measuring: new", found()[1])
        self.assertIn("isn't in", found(SPEC.replace("D1", "D7"))[0])
        self.assertIn("is Proposed, not Approved", found(SPEC.replace("D1", "D2"))[0])
        self.assertIn("isn't in", found(SPEC.replace("D1", "the code"))[0])
        self.assertIn("which decision", found(SPEC.replace("- **Decided in:** D1", ""))[1])
        self.assertIn("status must be", found(gap=measure({"R1": "Done"}))[0])
        unproven = measure({"R1": "Met"}).replace("| test |", "| — |")
        self.assertIn("no evidence", found(gap=unproven)[0])
        for spec, gap in (
            (SPEC.replace("R2", "R1"), BLANK),
            (SPEC, BLANK.replace("## Trend", "| R1 | x |\n\n## Trend")),
        ):
            with self.assertRaises(Refused):
                found(spec, gap)


class Commands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.main = {spec_gap.SPEC: SPEC, spec_gap.GAP: BLANK, spec_gap.DECISIONS: DECISIONS}
        for name, text in self.main.items():
            (self.root / name).parent.mkdir(exist_ok=True)
            (self.root / name).write_text(text, encoding="utf-8")
        self.version = "abc1234"
        source = mock.Mock(
            latest=lambda: (self.version, ""),
            read=lambda name, _: self.main.get(name),
            names=lambda *_: [],
        )
        for module in (spec_gap, wave):
            patch = mock.patch.object(module, "system", lambda *_: source)
            patch.start()
            self.addCleanup(patch.stop)

    def write(self, name, text):
        (self.root / name).write_text(text, encoding="utf-8")

    def run_command(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = spec_gap.main(list(args), self.root)
        return code, output.getvalue()

    def test_unbuilt_requirements_are_listed(self):
        code, output = self.run_command("status")
        self.assertEqual(code, 0)
        self.assertRegex(output, r"measure  R1  \w{8}  new\nmeasure  R2")
        self.write(spec_gap.GAP, measure({"R1": "Met", "R2": "Not built"}))
        output = self.run_command("status")[1]
        self.assertRegex(output, r"met      R1 .*\nmeasure  R2 .*Not built")

    def test_the_owner_sees_every_change_to_the_spec(self):
        self.assertEqual(self.run_command("changes"), (0, ""))
        spec = SPEC.partition("## R2")[0].replace("Reload", "Wait")
        self.write(spec_gap.SPEC, spec + "## R3 — Share\n\n- **Must:** Share.\n")
        self.assertEqual(
            self.run_command("changes")[1].splitlines(),
            [
                "R1: changed. Decided in: D1",
                "R2: removed. Decided in: not given",
                "R3: added. Decided in: not given",
            ],
        )

    def test_without_a_main_line_the_old_copy_is_needed(self):
        self.version = None
        self.write(spec_gap.GAP, measure({"R1": "Met", "R2": "Not built"}))
        arguments = ("record", "--tik", "1", "--main", "abc")
        self.assertIn("--before", self.run_command(*arguments)[1])
        self.write("old.md", BLANK)
        code, output = self.run_command(*arguments, "--before", str(self.root / "old.md"))
        self.assertEqual(code, 0, output)
        self.assertIn("Opened by spec: R2", output)

    def test_tok_waits_until_everything_is_measured(self):
        self.assertIn("R1 isn't measured", str(wave.spec_problems(["api"], OWNERSHIP, "abc")))
        self.main[spec_gap.GAP] = measure({"R1": "Met", "R2": "Not built"})
        self.assertEqual(wave.spec_problems(["api"], OWNERSHIP, "abc"), [])
        del self.main[spec_gap.GAP]
        self.assertEqual(wave.spec_problems(["api"], OWNERSHIP, "abc"), [])

    def test_no_track_builds_what_architecture_is_changing(self):
        self.main[spec_gap.GAP] = measure({"R1": "Met", "R2": "Not built"})
        record = (
            "## Assignments\n\n| Track | State | Requirements |\n| --- | --- | --- |\n"
            "| [ARCHITECTURE](a.md) | Assigned | R2, R3 |\n| API | Assigned | R1, R2 |\n"
        )
        both = ["architecture", "api"]
        with mock.patch.object(wave.mandate, "wave_record", lambda *_: (1, record)):
            self.assertEqual(
                wave.spec_problems(both, OWNERSHIP, "abc"),
                ["api would build R2 while architecture changes it"],
            )
            self.assertEqual(wave.spec_problems(["api"], OWNERSHIP, "abc"), [])

    def test_this_project_has_no_mistakes(self):
        self.assertEqual(spec_gap.main(["check"], ROOT), 0)


if __name__ == "__main__":
    unittest.main()

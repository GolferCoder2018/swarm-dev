"""Tests for the state machine in scripts/wave.py. GitHub's answers are made up here."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import wave

import reviews

SETTINGS = {
    "phases": {"tik": ["fidelity", "recorder", "integrator"], "max_parallel_tok": 2},
    "authority": {
        "start_assigned_work": "allowed",
        "open_draft_pr": "ask",
        "override_step": "ask",
        "merge": "owner",
    },
    "contact": {
        "send": ["phase_update", "decision_request"],
        "start": "00:00",
        "end": "24:00",
        "time_zone": "UTC",
        "days": list(wave.DAYS),
        "urgent": [],
    },
}
OWNERSHIP = {
    "planner": "integrator",
    "tracks": {"integrator": {}, "api": {}, "web": {}, "jobs": {}},
}


class WaveTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.record = Path(folder.name) / "state.json"
        self.settings = json.loads(json.dumps(SETTINGS))
        self.main_version, self.ci = "a" * 40, {}
        self.cards, self.spec, self.uncovered = {}, [], []
        self.pr = {
            "task": "integrator/tik-1",
            "version": "p" * 40,
            "for_main": True,
            "state": "open",
            "merged_at": None,
            "files": 3,
        }
        self.prs = {}
        pages = {wave.SETTINGS: self.settings, wave.OWNERSHIP: OWNERSHIP}
        for patch in (
            mock.patch.dict(
                os.environ, {"WAVE_STATE": str(self.record), "WAVE_COORDINATOR": "DOT"}
            ),
            mock.patch.object(wave, "from_main", pages.get),
            mock.patch.object(wave, "service", lambda: self),
            mock.patch.object(wave, "spec_problems", lambda *_: self.spec),
            mock.patch.object(wave, "agent_problems", lambda *_: self.uncovered),
            mock.patch.object(wave, "settings", lambda: {"reviews": "github"}),
            mock.patch.object(
                wave,
                "current_cards",
                lambda roles: {role: self.cards[role] for role in roles if role in self.cards},
            ),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        self.ok("init")

    # These three stand in for the review service.
    def main(self):
        return self.main_version

    def ci_problem(self, version):
        return self.ci.get(version)

    def review(self, number):
        return self.prs.get(number, self.pr)

    def run_wave(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = wave.main([str(arg) for arg in args])
        return code, output.getvalue()

    def ok(self, *args):
        code, output = self.run_wave(*args)
        self.assertEqual(code, 0, output)
        return output

    def refused(self, reason, *args):
        """The step is refused for this reason, and the record doesn't change."""
        before = self.record.read_text(encoding="utf-8")
        code, output = self.run_wave(*args)
        self.assertEqual(code, 1, output)
        self.assertIn(reason, output)
        self.assertEqual(self.record.read_text(encoding="utf-8"), before)

    def state(self):
        return json.loads(self.record.read_text(encoding="utf-8"))

    def running(self, role):
        self.ok("start", role)
        self.ok("confirm", role, "--run", f"{role}-run")

    def track_pr(self, role, number="20", **facts):
        """Make up a track's own PR. Its version is new unless the test says otherwise."""
        pr = {**self.pr, "task": f"{role}/search", "version": number.rjust(40, "0")}
        self.prs[number] = {**pr, "state": "open", **facts}
        return ("end", role, "--outcome", "pr", "--result", number)

    def do(self, role, outcome="report"):
        self.running(role)
        done = ("end", role, "--outcome", outcome, "--result", "done")
        self.ok(*(self.track_pr(role) if outcome == "pr" else done))

    def to_review(self):
        self.ok("start-tik")
        for role in ("fidelity", "recorder", "integrator"):
            self.do(role, "report")
        self.ok("tik-ready", "--pr", 7)

    def to_tok(self, *tracks):
        self.to_review()
        self.pr["state"], self.main_version = "merged", "b" * 40
        self.ok("start-tok", *tracks)


class Moves(WaveTest):
    def test_a_full_wave_runs_and_is_logged_once(self):
        self.to_tok("api", "web")
        self.do("api", "pr")
        self.do("web", "pr")
        self.ok("close")
        self.ok("start-tik")
        state = self.state()
        self.assertEqual((state["phase"], state["wave"]), ("TIK", 2))
        steps = [entry["step"] for entry in state["log"]]
        self.assertEqual(steps.count("start"), 5)
        self.assertEqual(steps.count("start-tok"), 1)

    def test_every_step_is_refused_outside_its_states(self):
        arguments = {
            "tik-ready": ["--pr", 7],
            "reopen": ["--reason", "x"],
            "start-tok": ["api"],
        }
        for phase in ("IDLE", "TIK", "REVIEW", "TOK"):
            state = {**self.state(), "phase": phase}
            self.record.write_text(json.dumps(state), encoding="utf-8")
            for step, (before, _) in wave.MOVES.items():
                if phase not in before:
                    with self.subTest(phase=phase, step=step):
                        self.refused(f"and this is {phase}", step, *arguments.get(step, []))

    def test_the_moves_form_one_loop(self):
        phases = {"IDLE"}
        while grown := {to for start, to in wave.MOVES.values() if start & phases} - phases:
            phases |= grown
        self.assertEqual(phases, {"IDLE", "TIK", "REVIEW", "TOK"})

    def test_a_repeated_step_is_refused(self):
        self.ok("start-tik")
        self.refused("this is TIK", "start-tik")
        self.ok("start", "fidelity")
        self.refused("fidelity is starting", "start", "fidelity")
        self.ok("confirm", "fidelity", "--run", "1")
        self.refused("fidelity is running", "start", "fidelity")


class Tik(WaveTest):
    def test_stages_run_in_order(self):
        self.ok("start-tik")
        self.refused("these stages come first: fidelity", "start", "recorder")
        self.ok("start", "fidelity")
        self.ok("confirm", "fidelity", "--run", "1")
        self.refused("these stages come first: fidelity", "start", "recorder")

    def test_a_missing_report_is_recorded_and_the_next_stage_continues(self):
        self.ok("start-tik")
        self.ok("end", "fidelity", "--outcome", "missing", "--result", "tool was down")
        self.ok("start", "recorder")
        self.refused("a later stage has begun", "retry", "fidelity", "--reason", "back up")

    def test_work_cannot_be_delivered_without_a_seen_start(self):
        self.ok("start-tik")
        self.ok("start", "fidelity")
        done = ("end", "fidelity", "--outcome", "report", "--result", "x")
        self.refused("confirm that fidelity was running first", *done)

    def test_main_must_pass_ci_and_have_changed(self):
        self.ci[self.main_version] = "CI is still running"
        self.refused("CI is still running", "start-tik")
        self.ci.clear()
        self.ok("start-tik")
        self.ok("close", "--reason", "priorities changed")
        self.refused("main hasn't changed", "start-tik")
        self.ok("start-tik", "--reason", "the owner decided G1")

    def test_the_pr_must_be_this_waves_plan(self):
        self.ok("start-tik")
        self.refused("haven't ended", "tik-ready", "--pr", 7)
        self.do("fidelity", "report")
        self.do("recorder", "report")
        self.ok("end", "integrator", "--outcome", "blocker", "--result", "x")
        self.refused("didn't deliver a plan", "tik-ready", "--pr", 7)
        self.ok("retry", "integrator", "--reason", "unblocked")
        self.do("integrator")
        self.pr["task"] = "api/search"
        self.refused("isn't from integrator/tik-1", "tik-ready", "--pr", 7)

    def test_a_plan_can_be_reopened(self):
        self.to_review()
        self.ok("reopen", "--reason", "the owner asked for changes")
        self.do("integrator")
        self.ok("tik-ready", "--pr", 7)


class Tok(WaveTest):
    def test_the_owner_must_merge_and_main_must_pass(self):
        self.to_review()
        self.refused("hasn't merged PR 7", "start-tok", "api")
        self.pr["state"], self.main_version = "merged", "b" * 40
        self.ci[self.main_version] = "CI didn't pass"
        self.refused("CI didn't pass", "start-tok", "api")

    def test_only_known_assigned_tracks_can_start(self):
        self.to_review()
        self.pr["state"] = "merged"
        self.refused("not a TOK track: integrator", "start-tok", "integrator")
        self.refused("listed twice", "start-tok", "api", "api")
        self.ok("start-tok", "api")
        self.refused("web has no assignment", "start", "web")

    def test_the_parallel_limit_holds_until_an_agent_ends(self):
        self.to_tok("api", "web", "jobs")
        self.ok("start", "api")
        self.ok("start", "web")
        self.refused("all 2 slots are in use", "start", "jobs")
        self.ok("end", "web", "--outcome", "blocker", "--result", "needs a key")
        self.ok("start", "jobs")

    def test_every_assignment_must_end_before_closing(self):
        self.to_tok("api", "web")
        self.ok("start", "api")
        self.refused("haven't ended: api", "close")
        self.refused("with a blocker: web", "close")


class DeliveredWork(WaveTest):
    """Saying that work is done doesn't make it so."""

    def test_the_pr_must_be_the_tracks_own_finished_work(self):
        self.to_tok("api")
        self.running("api")
        for reason, facts in {
            "is from web/x, not a branch that starts with api/": {"task": "web/x"},
            "is from apiary/x": {"task": "apiary/x"},
            "isn't for the main branch": {"for_main": False},
            "PR 20 is closed": {"state": "closed"},
            "changes no files": {"files": 0},
            "was merged before api started": {
                "state": "merged",
                "merged_at": "2020-01-01T00:00:00Z",
            },
        }.items():
            with self.subTest(reason):
                self.refused(reason, *self.track_pr("api", **facts))
        self.ok(*self.track_pr("api", state="merged", merged_at="2999-01-01T00:00:00Z"))
        self.assertEqual(self.state()["log"][-1]["version"], "20".rjust(40, "0"))

    def test_ci_must_pass_unless_the_owner_approves_this_agents_exception(self):
        self.to_tok("api")
        self.running("api")
        done = self.track_pr("api")
        self.ci[self.prs["20"]["version"]] = "CI didn't pass"
        self.refused("CI didn't pass", *done)
        self.refused("'wave 1 end api'", *done)
        approval = ("--words", "Accept it", "--source", "message 9")
        self.ok("approve", "override_step", "--covers", "wave 1 end api", *approval)
        self.ok(*done, "--override", "the test service is down")
        self.assertEqual(self.state()["log"][-1]["skipped"], ["CI didn't pass"])

    def test_an_override_cannot_pass_off_another_tracks_work(self):
        self.to_tok("api")
        self.running("api")
        approval = ("--words", "Accept it", "--source", "message 9")
        self.ok("approve", "override_step", "--covers", "wave 1 end api", *approval)
        self.refused("is from web/x", *self.track_pr("api", task="web/x"), "--override", "hurry")

    def test_the_same_version_is_not_new_work(self):
        self.to_tok("api")
        self.running("api")
        self.ok(*self.track_pr("api"))
        self.ok("close")
        self.ok("start-tik", "--reason", "next")
        for role in ("fidelity", "recorder", "integrator"):
            self.do(role)
        self.pr.update(task="integrator/tik-2", state="open")
        self.ok("tik-ready", "--pr", 8)
        self.pr["state"] = "merged"
        self.ok("start-tok", "api")
        self.running("api")
        self.refused("api already delivered 0000000", *self.track_pr("api"))
        self.ok(*self.track_pr("api", version="9" * 40))

    def test_a_stage_delivers_this_waves_plan(self):
        self.ok("start-tik")
        for role in ("fidelity", "recorder"):
            self.do(role)
        self.running("integrator")
        done = ("end", "integrator", "--outcome", "pr", "--result")
        self.refused("not integrator/tik-1", *self.track_pr("integrator"))
        self.ok(*done, "PR 7")

    def test_a_local_change_is_looked_up(self):
        self.to_tok("api")
        self.running("api")
        done = ("end", "api", "--outcome", "change", "--result", "abc1234")
        source = mock.Mock()
        with mock.patch.object(wave, "system", lambda: source):
            source.change.side_effect = wave.Refused("this clone has no commit abc1234")
            self.refused("this clone has no commit", *done)
            source.change.side_effect = ["c" * 40]
            self.ok(*done)
        self.assertEqual(self.state()["log"][-1]["version"], "c" * 40)

    def test_a_building_track_cannot_end_with_only_a_report(self):
        self.to_tok("api")
        self.running("api")
        done = ("end", "api", "--outcome", "report", "--result", "all done")
        self.refused("delivers a pr or a change", *done)
        self.ok(*done, "--seen", "read the timing report it was assigned")

    def test_unfinished_work_needs_no_proof(self):
        self.to_tok("api")
        self.running("api")
        self.ok("end", "api", "--outcome", "blocker", "--result", "needs a key")

    def test_without_a_review_service_the_coordinator_looks(self):
        self.to_tok("api")
        self.running("api")
        done = ("end", "api", "--outcome", "pr", "--result", "api/search")
        with mock.patch.object(wave, "service", reviews.ByHand):
            self.refused("add --seen", *done)
            self.ok(*done, "--seen", "4 files, tests passed on the pushed commit")


class SeparateReviewer(WaveTest):
    """FIDELITY can't review from a chat that built the work."""

    def setUp(self):
        super().setUp()
        self.to_tok("api")
        self.ok("start", "api")
        self.ok("confirm", "api", "--run", "Chat 12")
        self.ok(*self.track_pr("api"))
        self.ok("close")

    def next_tik(self):
        self.ok("start-tik", "--reason", "next")
        self.ok("start", "fidelity")

    def test_a_builder_cannot_review_in_any_later_wave(self):
        self.next_tik()
        confirm = ("confirm", "fidelity", "--run")
        self.refused("Chat 12 built work as api", *confirm, "Chat 12")
        self.refused("built work as api", *confirm, " chat 12 ")
        self.ok("retry", "fidelity", "--reason", "new chat")
        self.ok("start", "fidelity")
        self.ok(*confirm, "chat 13")
        self.ok("end", "fidelity", "--outcome", "stopped", "--result", "x")
        self.ok("close", "--reason", "priorities changed")
        self.next_tik()
        self.refused("built work as api", *confirm, "Chat 12")

    def test_a_reviewer_may_review_again(self):
        self.next_tik()
        self.ok("confirm", "fidelity", "--run", "fidelity-run")

    def test_the_owner_can_allow_it_once(self):
        self.next_tik()
        step = ("confirm", "fidelity", "--run", "Chat 12", "--override", "one agent available")
        self.refused("needs an open approval", *step)
        approval = ("--words", "Go ahead", "--source", "message 3")
        self.ok("approve", "override_step", "--covers", "wave 2 confirm fidelity", *approval)
        self.ok(*step)

    def test_other_stages_may_use_any_chat(self):
        self.next_tik()
        self.ok("confirm", "fidelity", "--run", "new")
        self.ok("end", "fidelity", "--outcome", "report", "--result", "x")
        self.ok("start", "recorder")
        self.ok("confirm", "recorder", "--run", "Chat 12")


class OwnerControl(WaveTest):
    APPROVE = ("--words", "Yes, go ahead", "--source", "message 12")

    def test_an_approval_works_once_and_only_for_its_exact_scope(self):
        scope = ("open_draft_pr", "--covers", "abc1234 to api/search")
        self.refused("needs an open approval", "use", *scope)
        self.ok("approve", *scope, *self.APPROVE)
        self.refused("needs an open approval", "use", "open_draft_pr", "--covers", "def5678")
        self.ok("use", *scope)
        self.refused("needs an open approval", "use", *scope)

    def test_a_withdrawn_approval_does_not_work(self):
        scope = ("open_draft_pr", "--covers", "x")
        self.ok("approve", *scope, *self.APPROVE)
        self.ok("withdraw", *scope)
        self.refused("needs an open approval", "use", *scope)

    def test_owner_only_and_unlisted_actions(self):
        self.refused("only the owner", "use", "merge", "--covers", "PR 7")
        self.refused("the owner does this", "approve", "merge", "--covers", "PR 7", *self.APPROVE)
        self.refused("needs an open approval", "use", "rename_repo", "--covers", "x")

    def test_an_override_needs_the_owners_approval_and_is_logged(self):
        self.to_review()
        step = ("start-tok", "api", "--override", "urgent fix")
        self.refused("wave 1 start-tok", "start-tok", "api")
        self.refused("needs an open approval", *step)
        self.ok("approve", "override_step", "--covers", "wave 1 start-tok", *self.APPROVE)
        self.ok(*step)
        entry = self.state()["log"][-1]
        self.assertEqual(entry["override"], "urgent fix")
        self.assertIn("the owner hasn't merged PR 7", entry["skipped"])
        self.assertEqual(self.state()["approvals"][0]["state"], "used")

    def test_an_override_cannot_skip_a_state(self):
        self.ok("approve", "override_step", "--covers", "wave 0 start-tok", *self.APPROVE)
        self.refused("this is IDLE", "start-tok", "api", "--override", "hurry")

    def test_starting_work_can_need_approval(self):
        self.settings["authority"]["start_assigned_work"] = "ask"
        self.ok("start-tik")
        self.refused("covers exactly 'TIK-1 fidelity'", "start", "fidelity")


class Record(WaveTest):
    def test_one_coordinator_at_a_time(self):
        self.ok("start-tik")
        self.do("fidelity", "report")
        self.ok("start", "recorder")
        self.refused("DOT is COORDINATOR, not Grok", "start", "integrator", "--as", "Grok")
        self.ok("hand-over", "--to", "Grok", "--words", "Grok takes over")
        self.refused("Grok is COORDINATOR", "confirm", "recorder", "--run", "2")
        self.assertIn("check these agents", self.ok("status"))
        self.ok("confirm", "recorder", "--run", "2", "--as", "Grok")

    def test_nothing_starts_until_agents_are_checked_after_a_hand_over(self):
        self.to_tok("api", "web")
        self.ok("start", "api")
        self.ok("hand-over", "--to", "Grok", "--words", "Grok takes over")
        self.refused("check these agents first: api", "start", "web", "--as", "Grok")

    def test_a_message_is_sent_once(self):
        message = ("notice", "phase_update", "--about", "TOK 1 started")
        self.ok(*message)
        self.refused("already sent", *message)
        self.ok(*message, "--again")
        self.refused("don't list", "notice", "gossip", "--about", "x")

    def test_a_dry_run_records_nothing(self):
        before = self.record.read_text(encoding="utf-8")
        self.assertIn("Allowed", self.ok("start-tik", "--dry-run"))
        self.assertEqual(self.record.read_text(encoding="utf-8"), before)

    def test_a_second_command_waits_its_turn(self):
        with wave.lock():
            self.refused("another command is running", "start-tik")
        self.ok("start-tik")

    def test_a_damaged_or_missing_record_stops_everything(self):
        self.refused("already exists", "init")
        self.record.write_text("{", encoding="utf-8")
        self.refused("is damaged", "start-tik")
        self.record.unlink()
        self.assertIn("Run init first", self.run_wave("start-tik")[1])

    def test_facts_seen_another_way_are_accepted_and_logged(self):
        self.refused("add --main", "start-tik", "--seen", "run 5 passed")
        self.ok("start-tik", "--seen", "run 5 passed", "--main", "c" * 40)
        self.assertEqual(self.state()["log"][-1]["seen"], "run 5 passed")

    def test_without_a_review_service_the_coordinator_says_what_it_saw(self):
        source = mock.Mock(latest=lambda: ("4711", ""))
        with (
            mock.patch.object(wave, "service", reviews.ByHand),
            mock.patch.object(wave, "settings", lambda: {"reviews": "none"}),
            mock.patch.object(wave, "system", lambda: source),
        ):
            self.refused("add --seen", "start-tik")
            self.ok("start-tik", "--seen", "tests passed on 4711")
            self.assertEqual(self.state()["reviewed"], "4711")
            for stage in SETTINGS["phases"]["tik"]:
                self.do(stage, "report")
            self.refused("add --seen", "tik-ready", "--pr", "4720")
            self.ok("tik-ready", "--pr", "4720", "--seen", "tests passed on shelved 4720")
            self.assertEqual(self.state()["tik_pr"], "4720")
            self.refused("add --seen", "start-tok", "api")
            self.ok("start-tok", "api", "--seen", "the owner submitted 4720")

    def test_tok_waits_for_a_current_measurement(self):
        self.to_review()
        self.pr["state"], self.spec = "merged", ["R2 isn't measured: new"]
        self.refused("R2 isn't measured", "start-tok", "api")
        # Saying what was seen covers merges and CI, not what is in the repository.
        self.refused("R2 isn't measured", "start-tok", "api", "--seen", "merged")
        self.spec = []
        self.ok("start-tok", "api")

    def test_tok_waits_until_every_section_has_a_track(self):
        self.to_review()
        self.pr["state"], self.uncovered = "merged", ["R2 has no settled track: new"]
        self.refused("R2 has no settled track", "start-tok", "api")
        self.uncovered = []
        self.ok("start-tok", "api")

    def test_a_folder_alone_cannot_say_which_version_is_newest(self):
        source = mock.Mock(latest=lambda: (None, "read from this folder"))
        with (
            mock.patch.object(wave, "settings", lambda: {"reviews": "none"}),
            mock.patch.object(wave, "system", lambda: source),
        ):
            self.refused("add --main", "start-tik", "--seen", "looks fine")

    def test_status_warns_when_things_take_too_long(self):
        self.ok("start-tik")
        self.ok("start", "fidelity")
        self.assertNotIn("Warning", self.ok("status"))
        state = self.state()
        old = "2020-01-01T00:00:00Z"
        state["agents"]["fidelity"]["since"] = state["log"][-1]["at"] = old
        self.record.write_text(json.dumps(state), encoding="utf-8")
        output = self.ok("status")
        self.assertIn("fidelity has not been seen running", output)
        self.assertIn("nothing has moved", output)


class MandateCards(WaveTest):
    def setUp(self):
        super().setUp()
        self.cards = {"fidelity": "new"}
        self.ok("start-tik")
        self.ok("start", "fidelity")

    def test_a_running_agent_must_report_its_card(self):
        self.assertIn("mandate card", self.ok("confirm", "fidelity", "--run", "r1"))
        self.assertIn("fidelity hasn't reported its mandate card", self.ok("status"))
        self.refused("the current card is new", "refresh", "fidelity", "--card", "old")
        self.ok("refresh", "fidelity", "--card", "new")
        self.assertNotIn("Warning", self.ok("status"))

    def test_an_old_card_is_noticed(self):
        self.ok("confirm", "fidelity", "--run", "r1", "--card", "new")
        self.assertNotIn("Warning", self.ok("status"))
        self.cards["fidelity"] = "newer"
        self.assertIn("fidelity's mandate has changed", self.ok("status"))

    def test_a_refresh_comes_due(self):
        self.ok("confirm", "fidelity", "--run", "r1", "--card", "new")
        state = self.state()
        state["agents"]["fidelity"]["refreshed"] = "2020-01-01T00:00:00Z"
        self.record.write_text(json.dumps(state), encoding="utf-8")
        self.assertIn("fidelity last read its mandate", self.ok("status"))
        self.ok("refresh", "fidelity", "--card", "new")
        self.assertNotIn("Warning", self.ok("status"))

    def test_only_a_running_agent_can_be_refreshed(self):
        self.refused("fidelity is starting", "refresh", "fidelity", "--card", "new")


class ContactHours(WaveTest):
    PACIFIC = "America/Los_Angeles"

    def at(self, moment, **contact):
        """Set the time in UTC and the contact hours. Returns when messages may be sent."""
        self.settings["contact"].update(contact)
        patch = mock.patch.object(
            wave, "clock", lambda: datetime.fromisoformat(moment).replace(tzinfo=UTC)
        )
        patch.start()
        self.addCleanup(patch.stop)
        return wave.closed_until(self.settings["contact"])

    def test_hours_follow_the_owners_time_zone(self):
        hours = {"start": "05:30", "end": "22:00", "time_zone": self.PACIFIC}
        # Winter is UTC-8 and summer is UTC-7. January 2, 2030 is a Wednesday.
        self.assertEqual(self.at("2030-01-02T13:29", **hours), f"Wed 05:30 {self.PACIFIC}")
        self.assertIsNone(self.at("2030-01-02T13:30"))
        self.assertIsNone(self.at("2030-01-03T05:59"))
        self.assertEqual(self.at("2030-01-03T06:00"), f"Thu 05:30 {self.PACIFIC}")
        self.assertIsNone(self.at("2030-07-03T12:30"))
        self.assertIsNotNone(self.at("2030-07-03T12:29"))

    def test_days_off_and_overnight_hours(self):
        # January 4, 2030 is a Friday.
        weekdays = ["mon", "tue", "wed", "thu", "fri"]
        self.assertEqual(
            self.at("2030-01-04T20:00", start="08:00", end="20:00", days=weekdays), "Mon 08:00 UTC"
        )
        overnight = {"start": "22:00", "end": "06:00", "days": ["fri"]}
        self.assertIsNone(self.at("2030-01-05T05:59", **overnight))
        self.assertEqual(self.at("2030-01-05T06:00"), "Fri 22:00 UTC")
        self.assertEqual(self.at("2030-01-04T05:00"), "Fri 22:00 UTC")

    def test_the_default_is_any_time(self):
        for moment in ("2030-01-02T00:00", "2030-01-02T23:59", "2030-01-06T12:00"):
            self.assertIsNone(self.at(moment))

    def test_messages_wait_for_one_summary(self):
        self.at("2030-01-02T03:00", start="08:00", end="20:00")
        first = ("notice", "phase_update", "--about", "TOK 1 started")
        for _ in range(2):
            code, output = self.run_wave(*first)
            self.assertEqual(code, 1)
            self.assertIn("held: don't send it yet. Contact hours start again Wed 08:00", output)
        self.run_wave("notice", "phase_update", "--about", "TOK 1 closed")
        self.assertEqual([m["state"] for m in self.state()["messages"]], ["held", "held"])
        self.refused("contact hours start again", "summary")
        self.at("2030-01-02T08:00")
        output = self.ok("summary")
        self.assertIn("TOK 1 started", output)
        self.assertIn("TOK 1 closed", output)
        self.refused("no messages are waiting", "summary")
        self.refused("already sent", *first)

    def test_a_held_message_can_be_sent_on_its_own_later(self):
        message = ("notice", "phase_update", "--about", "TOK 1 started")
        self.at("2030-01-02T03:00", start="08:00", end="20:00")
        self.run_wave(*message)
        self.at("2030-01-02T09:00")
        self.ok(*message)
        self.refused("already sent", *message)

    def test_urgent_messages_go_out_at_any_hour(self):
        self.at("2030-01-02T03:00", start="08:00", end="20:00", urgent=["decision_request"])
        self.ok("notice", "decision_request", "--about", "D4")

    def test_a_dry_run_holds_nothing(self):
        self.at("2030-01-02T03:00", start="08:00", end="20:00")
        self.refused("don't send it yet", "notice", "phase_update", "--about", "x", "--dry-run")

    def test_unreadable_hours_stop_messages(self):
        for wrong in ({"time_zone": "Mars"}, {"start": "8am"}, {"days": ["someday"]}):
            with self.subTest(wrong), self.assertRaises(wave.Refused):
                wave.closed_until({**SETTINGS["contact"], **wrong})
        with self.assertRaises(wave.Refused):
            wave.closed_until({**SETTINGS["contact"], "end": "08:00", "days": []})

    def test_a_message_does_not_hide_a_stall(self):
        self.ok("start-tik")
        state = self.state()
        for entry in state["log"]:
            entry["at"] = "2020-01-01T00:00:00Z"
        self.record.write_text(json.dumps(state), encoding="utf-8")
        self.ok("notice", "phase_update", "--about", "x")
        self.assertIn("nothing has moved", self.ok("status"))


class ContinuousIntegration(unittest.TestCase):
    def problem(self, *runs, state="pending", statuses=0):
        checks = [
            {"name": name, "status": status, "conclusion": conclusion}
            for name, status, conclusion in runs
        ]
        answers = [
            {"total_count": len(checks), "check_runs": checks},
            {"total_count": statuses, "state": state},
        ]
        with mock.patch.object(reviews, "github", side_effect=answers):
            return reviews.GitHub().ci_problem("abc1234def")

    def test_only_a_finished_and_passing_commit_counts(self):
        passed = ("Tests", "completed", "success")
        skipped = ("Track ownership", "completed", "skipped")
        self.assertIsNone(self.problem(passed, skipped))
        self.assertIsNone(self.problem(state="success", statuses=1))
        self.assertIsNone(self.problem(passed, ("Tests", "completed", "cancelled")))
        self.assertIn("still running", self.problem(passed, ("Lint", "in_progress", None)))
        self.assertIn("didn't pass", self.problem(passed, ("Lint", "completed", "failure")))
        self.assertIn("didn't pass", self.problem(("Tests", "completed", "cancelled")))
        self.assertIn("hasn't passed", self.problem(passed, state="failure", statuses=1))
        self.assertIn("no CI result", self.problem())
        self.assertIn("no CI result", self.problem(skipped))


if __name__ == "__main__":
    unittest.main()

"""Tests for the ownership checker. They use their own map, so yours can change."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "check_track_ownership", ROOT / "scripts" / "check_track_ownership.py"
)
checker = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = checker
spec.loader.exec_module(checker)

SAMPLE = checker.Ownership(
    coordinator="integrator",
    tracks={
        "integrator": ["docs/roadmap.md", "docs/progress/archive/*"],
        "docs": ["docs/requirements.md"],
        "api": ["src/api/*"],
        "web": ["src/web/*"],
    },
    strict={"docs"},
    hotspots=["package.json"],
)
API_NOTE = ("A", "docs/progress/2030-01-02-api-search.md")


def run(*changes):
    return checker.check(list(changes), SAMPLE)


def test_owned_files_pass():
    result = run(API_NOTE, ("M", "src/api/search.py"))
    assert result.track == "api"
    assert not result.errors and not result.warnings


def test_editing_or_deleting_another_tracks_file_fails():
    for status in ("A", "M", "D"):
        assert run(API_NOTE, (status, "src/web/page.js")).errors


def test_exactly_one_known_track_is_required():
    assert run(("M", "src/api/search.py")).errors
    assert run(API_NOTE, ("A", "docs/progress/2030-01-02-web-page.md")).errors
    assert run(("A", "docs/progress/2030-01-02-unknown-x.md")).errors


def test_hotspots_and_unmapped_files_warn_or_fail_when_strict():
    paths = [("M", "package.json"), ("A", "src/other.py")]
    result = run(API_NOTE, *paths)
    assert not result.errors and len(result.warnings) == 2
    assert len(run(("A", "docs/progress/2030-01-02-docs-x.md"), *paths).errors) == 2


def test_only_the_coordinator_archives_other_tracks_progress():
    move = [
        ("D", "docs/progress/2030-01-01-web-page.md"),
        ("A", "docs/progress/archive/2030-01-01-web-page.md"),
    ]
    assert not run(("A", "docs/progress/2030-01-02-integrator-tik-1.md"), *move).errors
    assert run(API_NOTE, move[0]).errors


def test_overlapping_owners_fail():
    overlap = checker.Ownership("api", {"api": ["src/*"], "web": ["src/web/*"]})
    assert checker.check([API_NOTE, ("M", "src/web/page.js")], overlap).errors
    assert checker.validate(["src/web/page.js"], overlap).errors


def test_branch_must_match_the_progress_file():
    note = ("A", "docs/progress/2030-01-02-integrator-tik-1.md")
    assert not checker.check([note], SAMPLE, "integrator/tik-1").errors
    assert checker.check([note], SAMPLE, "api/search").errors


@pytest.fixture
def git(tmp_path, monkeypatch):
    def run_git(*args):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        subprocess.run(["git", *identity, *args], cwd=tmp_path, check=True, capture_output=True)

    monkeypatch.setattr(checker, "ROOT", tmp_path)
    run_git("init", "-b", "main")
    return run_git


def test_a_pr_cannot_grant_itself_files(git, tmp_path):
    lines = 'coordinator = "integrator"\n[tracks.integrator]\nowns = ["docs/*"]\n'
    ownership_map = tmp_path / checker.MAP
    ownership_map.parent.mkdir()
    (tmp_path / "docs/progress").mkdir()
    ownership_map.write_text(lines + '[tracks.api]\nowns = ["src/api/*"]\n')
    git("add", "-A")
    git("commit", "-m", "base")
    git("switch", "-c", "api/grab")
    ownership_map.write_text(lines.replace("docs/*", "x") + '[tracks.api]\nowns = ["*"]\n')
    (tmp_path / "docs/progress/2030-01-02-api-grab.md").write_text("note")
    git("add", "-A")
    git("commit", "-m", "grab")
    assert checker.main(["--base", "main"]) == 1


def test_the_pr_that_adds_the_map_passes(git, tmp_path):
    git("commit", "--allow-empty", "-m", "base")
    git("switch", "-c", "add-workflow")
    (tmp_path / "docs").mkdir()
    (tmp_path / checker.MAP).write_text('coordinator = "integrator"\n[tracks]\n')
    git("add", "-A")
    git("commit", "-m", "adopt")
    assert checker.main(["--base", "main"]) == 0


def test_moving_another_tracks_file_is_seen_as_a_delete(git, tmp_path):
    (tmp_path / "src/web").mkdir(parents=True)
    (tmp_path / "src/api").mkdir()
    (tmp_path / "src/web/page.js").write_text("one\ntwo\nthree\n")
    git("add", "-A")
    git("commit", "-m", "base")
    git("switch", "-c", "api/move")
    git("mv", "src/web/page.js", "src/api/page.js")
    git("commit", "-m", "move")
    changes = checker.changed_files("main")
    assert ("D", "src/web/page.js") in changes
    assert any("owned by web" in error for error in run(API_NOTE, *changes).errors)


def test_this_repository_has_a_valid_map_and_a_brief_for_every_track():
    ownership = checker.load_map()
    files = [
        str(path.relative_to(ROOT))
        for folder in ("docs", "scripts", "tests")
        for path in (ROOT / folder).rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    ]
    assert not checker.validate(files, ownership).errors
    roster = (ROOT / "docs/tracks/README.md").read_text(encoding="utf-8")
    for key in [*ownership.tracks, "fidelity", "recorder"]:
        assert (ROOT / "docs/tracks" / f"{key.upper()}.md").is_file(), key
        assert f"({key.upper()}.md)" in roster, key


def test_planning_stages_without_write_access_have_no_key():
    assert not {"fidelity", "recorder"} & checker.load_map().tracks.keys()

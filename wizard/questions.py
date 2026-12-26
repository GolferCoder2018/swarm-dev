"""The questions the wizard asks, and the rules an answer must meet."""

import re
import sys
import tomllib
from dataclasses import asdict, dataclass
from datetime import date
from fnmatch import fnmatchcase
from pathlib import Path
from zoneinfo import available_timezones

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "template/scripts"))
import features
import publishing
import scope
import targets as machines
import version_control

RESERVED = {"architecture", "fidelity", "integrator", "recorder", *scope.RESERVED, "scope"}
TEMPLATE_MAP = Path(__file__).resolve().parents[1] / "template/docs/track_ownership.toml"


REPORTS = ("phase_update", "decision_request", "merge_notice", "scorecard")
ZONES = {
    "pacific": "America/Los_Angeles",
    "mountain": "America/Denver",
    "central": "America/Chicago",
    "eastern": "America/New_York",
    "utc": "UTC",
}
# Each choice sets the system and the review service, and has a page in version-control/.
SYSTEMS = {
    "github": ("git", "github"),
    "git": ("git", "none"),
    "perforce": ("perforce", "none"),
    "other": ("other", "none"),
}
# Questions that only make sense after another answer.
AFTER_HOURS = ("time_zone", "contact_days", "urgent_messages")


@dataclass(frozen=True)
class Field:
    """One value inside a repeated item."""

    id: str
    ask: str
    required: bool = False
    many: bool = False


@dataclass(frozen=True)
class Question:
    id: str
    group: str
    ask: str
    help: str
    # text: a string. number: a whole number above zero. list: a list of strings.
    # items: a list of objects with these fields.
    kind: str = "text"
    required: bool = False
    fields: tuple[Field, ...] = ()
    choices: tuple[str, ...] = ()
    # The owner has to answer this one. An agent must never fill it in or assume it.
    owner_only: bool = False
    # What waits on this answer. Unanswered questions with a value are recorded as open.
    needed_for: str = ""


QUESTIONS = (
    Question(
        "name",
        "Purpose",
        "What is the project called?",
        "The title people will see, such as Recipe Box.",
        required=True,
    ),
    Question(
        "summary",
        "Purpose",
        "In one sentence, what is it and who is it for?",
        "Example: A shared recipe box for families who cook from the same recipes.",
        required=True,
    ),
    Question(
        "north_star",
        "Purpose",
        "North Star: what should be different for its users because it exists?",
        "Describe the change for them, not the features. This settles unclear choices later.",
        required=True,
    ),
    Question(
        "never",
        "Purpose",
        "What must it never become, even if that looks useful?",
        "Example: A social network, or a place that sells people's data.",
        required=True,
    ),
    Question(
        "version_control",
        "Where it lives",
        "What will keep track of changes to the project?",
        "github, git (this computer or another host), perforce, or other. If skipped, github.",
        choices=tuple(SYSTEMS),
    ),
    Question(
        "depot_path",
        "Where it lives",
        "Where is its main line in Perforce?",
        "Such as //depot/my-project/main.",
    ),
    Question(
        "github_repo",
        "Where it lives",
        "Which GitHub repository will hold this project?",
        "Such as my-name/my-project. Every agent needs access to it. Skip this if it doesn't "
        "exist yet.",
        needed_for="Sharing work between agents, CI and the wave script",
    ),
    Question(
        "main_protection",
        "Where it lives",
        "What should stop an agent from merging without your approval?",
        "host: GitHub or your own server blocks it. A private GitHub repository needs a paid plan "
        "for this. A public one doesn't. rules: nothing blocks it, and agents are only told not to. "
        "If skipped, rules.",
        needed_for="Letting agents near the main branch",
        choices=("host", "rules"),
        owner_only=True,
    ),
    Question(
        "agent_account",
        "Where it lives",
        "Which GitHub account will your agents sign in with?",
        "A user name that isn't yours. If they share your account, GitHub can't tell their merges "
        "from yours.",
        owner_only=True,
    ),
    Question(
        "targets",
        "Where it lives",
        "Which machines will it run on?",
        "This computer, a VM, a server or a hosting service. Start with one for testing. "
        "Never enter passwords, keys or IP addresses.",
        kind="items",
        fields=(
            Field("name", "Short name, such as test or live", required=True),
            Field("kind", "local (this computer), ssh (a VM or server) or other", required=True),
            Field("host", "If ssh, its name in ~/.ssh/config"),
            Field("production", "Do real users or real data depend on it? yes or no", True),
            Field("deploy", "Command that deploys to it, if you know it"),
            Field("check", "Command that shows it is working, if you know it"),
            Field("undo", "Command that brings back the last version, if you know it"),
        ),
        needed_for="Deploying, and checking the running project",
    ),
    Question(
        "architecture_file",
        "Architecture",
        "Do you have a written architecture spec? Give the path to a Markdown file.",
        "The wizard copies it in as docs/architecture.md. Skip this if you don't have one.",
    ),
    Question(
        "architecture",
        "Architecture",
        "How does it fit together?",
        "Name the main parts and how data moves between them. A few sentences is enough.",
        needed_for="Splitting work between tracks",
    ),
    Question(
        "stack",
        "Architecture",
        "Which languages, frameworks and versions will you use?",
        "Example: Python 3.12 with FastAPI, and TypeScript with React.",
        needed_for="Setup, tests and CI",
    ),
    Question(
        "services",
        "Architecture",
        "Which outside services will it depend on?",
        "For each one, say what it is for and what should happen when it is down.",
        kind="list",
    ),
    Question(
        "data",
        "Architecture",
        "What data will it store, and is any of it personal or sensitive?",
        "Say where it lives and how long you keep it, if you know.",
        needed_for="Storing any user data",
    ),
    Question(
        "rules",
        "Architecture",
        "Which rules must every change keep?",
        "Example: A deleted recipe is never shown again. Include privacy, cost or speed limits.",
        kind="list",
    ),
    Question(
        "tracks",
        "Tracks",
        "Which parts can be built separately?",
        "Start with two or three, split by module. Each becomes a track that one agent owns.",
        kind="items",
        required=True,
        fields=(
            Field("name", "Track name, in letters only, such as API", required=True),
            Field("covers", "What it covers, such as server and data", required=True),
            Field("paths", "Files it owns, or blank for src/<name>/ and tests/<name>/", many=True),
        ),
    ),
    Question(
        "requirements",
        "Requirements",
        "What must it do?",
        "Start with the few that matter most. Each needs a check someone can see pass or fail.",
        kind="items",
        required=True,
        fields=(
            Field("name", "Short name, such as Delete a recipe", required=True),
            Field("must", "What it must do", required=True),
            Field("check", "How you would check it: an action and the visible result", True),
            Field("failure", "What should happen when it can't"),
        ),
    ),
    Question(
        "milestones",
        "Rollout",
        "What are the milestones, in order?",
        "Make the first one the smallest version someone could use. They become M1, M2, ...",
        kind="items",
        required=True,
        fields=(
            Field("outcome", "What someone can do when it is reached", required=True),
            Field("check", "The check that proves it", required=True),
            Field("track", "The track that leads it, or blank"),
            Field("depends_on", "Earlier milestones it waits for, such as M1", many=True),
            Field("target", "Target date as YYYY-MM-DD, or blank"),
        ),
    ),
    Question(
        "gates",
        "Rollout",
        "What needs your approval before it can happen?",
        "Think of spending, deploying, real user data, and launches.",
        kind="items",
        fields=(
            Field("blocks", "What must wait, such as Open sign-up to the public", required=True),
            Field("evidence", "What you need to see before you approve it", required=True),
        ),
        needed_for="Deploying, spending or using real data",
    ),
    Question(
        "release",
        "Rollout",
        "How will you release it, check that it worked, and undo it?",
        "Rough steps are fine.",
        needed_for="The first release",
    ),
    Question(
        "coordinator",
        "Coordination",
        "Which assistant will run the workflow and be your main contact?",
        "Such as DOT, Grok Bot or OpenClaw. Skip this to do it yourself for now.",
    ),
    Question(
        "contact_hours",
        "Coordination",
        "During which hours may it send you messages?",
        "Example: 8am to 8pm. Others wait for a summary. Skip this to allow any time.",
    ),
    Question(
        "time_zone",
        "Coordination",
        "In which time zone?",
        "Pacific, Mountain, Central, Eastern, UTC, or a name such as Europe/Paris.",
    ),
    Question(
        "contact_days",
        "Coordination",
        "On which days?",
        "If skipped, every day.",
        kind="list",
        choices=("mon", "tue", "wed", "thu", "fri", "sat", "sun"),
    ),
    Question(
        "draft_prs",
        "Coordination",
        "May agents push their own branches and open draft PRs without asking each time?",
        "Choose allowed or ask. It needs a GitHub repository you administer. Merging, "
        "deploying and spending always need you. If skipped, they ask.",
        choices=("ask", "allowed"),
        owner_only=True,
    ),
    Question(
        "public_pushes",
        "Coordination",
        "If that repository is public, may agents still push without asking?",
        "Everyone can read what they push. If skipped, no.",
        choices=("no", "yes"),
        owner_only=True,
    ),
    Question(
        "test_deploys",
        "Coordination",
        "May agents deploy to your test machines without asking each time?",
        "Choose allowed or ask. Production always needs you. If skipped, they ask.",
        choices=("ask", "allowed"),
        owner_only=True,
    ),
    Question(
        "new_agents",
        "Coordination",
        "May agents add a new agent to a plan when part of the spec needs one?",
        "allowed: it is in the plan, and starts only after you merge that. ask: they suggest it and "
        "wait for your answer. If skipped, allowed.",
        choices=("allowed", "ask"),
        owner_only=True,
    ),
    Question(
        "commit_scope",
        "Coordination",
        "What should happen when an agent commits a file that belongs to another agent?",
        "block: the commit is stopped, so it is fixed early. warn: the agent is only told. off: "
        "nothing until the ownership check on the pull request, which refuses it. If skipped, block.",
        choices=("block", "warn", "off"),
        owner_only=True,
    ),
    Question(
        "agent_tools",
        "Coordination",
        "Will your agents run in Codex or Claude Code?",
        "These can remind an agent of its job when a chat starts or is condensed. The tool "
        "may ask you to trust the hook. Skip this for other tools.",
        kind="list",
        choices=("codex", "claude"),
    ),
    Question(
        "refresh_minutes",
        "Coordination",
        "After how many minutes should a working agent reread its instructions?",
        "If skipped, 120.",
        kind="number",
    ),
    Question(
        "parallel_tracks",
        "Coordination",
        "How many tracks may work at the same time?",
        "Choose what you can review. If skipped, 3.",
        kind="number",
    ),
    Question(
        "check_minutes",
        "Coordination",
        "How often should the coordinator check on agents, PRs and CI, in minutes?",
        "More often is faster, but uses more of the assistant's allowance. If skipped, 5.",
        kind="number",
    ),
    Question(
        "stalled_minutes",
        "Coordination",
        "After how many minutes without progress should it tell you?",
        "If skipped, 30.",
        kind="number",
    ),
    Question(
        "reports",
        "Coordination",
        "Which messages do you want?",
        "If skipped, all of them.",
        kind="list",
        choices=REPORTS,
    ),
    Question(
        "urgent_messages",
        "Coordination",
        "Which of those may arrive outside your hours?",
        "If skipped, none. Everything waits.",
        kind="list",
        choices=REPORTS,
    ),
    Question(
        "run_command",
        "Working on it",
        "Which command will run it locally?",
        "Skip this if you don't know yet.",
    ),
    Question(
        "setup_command",
        "Working on it",
        "Which command will install its dependencies?",
        "It goes into scripts/setup.sh, switched off until there is code.",
    ),
    Question(
        "test_command",
        "Working on it",
        "Which command will run its tests?",
        "It goes into scripts/test.sh, switched off until there is code.",
        needed_for="Checking project code before a push",
    ),
    Question(
        "security_contact",
        "Working on it",
        "How should people report a security problem privately?",
        "This is published in SECURITY.md, so use an address or link you are happy to share.",
        needed_for="Making the repository public",
    ),
    Question(
        "license",
        "Working on it",
        "Which license should it have?",
        "MIT lets anyone reuse it. Choose none to decide later.",
        choices=("none", "MIT"),
    ),
    Question(
        "license_holder",
        "Working on it",
        "Whose name goes on the license?",
        "Only needed for MIT. It is public.",
    ),
)
BY_ID = {question.id: question for question in QUESTIONS}


def track_key(name: str) -> str:
    return name.strip().lower()


def track_paths(track: dict) -> list[str]:
    key = track_key(track["name"])
    return track.get("paths") or [f"src/{key}/*", f"tests/{key}/*"]


def contact_hours(text: str) -> tuple[str, str] | None:
    """Read hours such as "5:30am to 10pm" or "05:30-22:00" as 24-hour times."""
    parts = re.split(r"\s*(?:to|until|-|–)\s*", text.strip().lower())
    times = []
    for part in parts:
        found = re.fullmatch(r"(\d{1,2}):?(\d\d)?\s*(am|pm)?", part)
        if not found or not (found[2] or found[3]):
            return None
        hour, minute, half = int(found[1]), int(found[2] or 0), found[3]
        if half:
            if not 1 <= hour <= 12:
                return None
            hour = hour % 12 + (12 if half == "pm" else 0)
        end_of_day = (hour, minute) == (24, 0) and len(times) == 1
        if minute > 59 or (hour > 23 and not end_of_day):
            return None
        times.append(f"{hour:02}:{minute:02}")
    return (times[0], times[1]) if len(times) == 2 and times[0] != times[1] else None


def time_zone(text: str) -> str | None:
    """Return the full name of a time zone, or None if there is no such zone."""
    name = text.strip().lower()
    return ZONES.get(name) or {zone.lower(): zone for zone in available_timezones()}.get(name)


def applies(question: Question, answers: dict) -> bool:
    """Say whether a question makes sense, given the answers so far."""
    if question.id == "architecture":
        return "architecture_file" not in answers
    if question.id == "license_holder":
        return answers.get("license") == "MIT"
    if question.id == "github_repo":
        return version_control_of(answers) == "github"
    if question.id == "agent_account":
        return answers.get("main_protection") == "host" and version_control_of(answers) == "github"
    if question.id == "depot_path":
        return version_control_of(answers) == "perforce"
    if question.id == "commit_scope":
        return version_control_of(answers) in ("github", "git")
    if question.id == "public_pushes":
        return "github_repo" in answers and answers.get("draft_prs") == "allowed"
    if question.id == "test_deploys":
        return any(not target["production"] for target in deploy_targets(answers).values())
    return question.id not in AFTER_HOURS or "contact_hours" in answers


def version_control_of(answers: dict) -> str:
    return answers.get("version_control", "github")


def deploy_targets(answers: dict) -> dict[str, dict]:
    """Return the machines in the form that targets.toml uses."""
    yes = {"yes": True, "no": False}
    return {
        entry["name"].strip().lower(): {
            **{key: value.strip() for key, value in entry.items() if key != "name"},
            "kind": entry["kind"].strip().lower(),
            "production": yes.get(entry["production"].strip().lower()),
        }
        for entry in answers.get("targets", [])
    }


def as_json() -> dict:
    """Describe the questions for an agent."""
    return {
        "how_to_answer": (
            "Write a JSON object that maps question ids to answers. Leave out anything you "
            "don't know. Only the owner may answer questions marked owner_only. Add an 'assumptions' list for anything you decided without being told."
        ),
        "questions": [
            {
                key: value
                for key, value in {
                    **asdict(question),
                    "untested": features.warning(question.id),
                }.items()
                if value not in ("", (), False)
            }
            for question in QUESTIONS
        ],
    }


def _template_paths() -> list[str]:
    """Return the paths the template already gives to its own tracks or shares."""
    data = tomllib.loads(TEMPLATE_MAP.read_text(encoding="utf-8"))
    owned = [p for key in ("integrator", "architecture") for p in data["tracks"][key]["owns"]]
    return owned + data["hotspots"]["paths"] + ["docs/progress/*"]


def _overlap(one: str, two: str) -> bool:
    return fnmatchcase(one, two) or fnmatchcase(two, one)


def _shape(question: Question, value: object) -> list[str]:
    if question.kind == "text":
        if not isinstance(value, str) or not value.strip():
            return ["must be text"]
        if question.choices and value not in question.choices:
            return [f"must be one of: {', '.join(question.choices)}"]
        return []
    if question.kind == "number":
        good = type(value) is int and value > 0
        return [] if good else ["must be a whole number above zero"]
    if not isinstance(value, list) or not value:
        return ["must be a list with at least one entry"]
    if question.kind == "list":
        if not all(isinstance(entry, str) and entry.strip() for entry in value):
            return ["every entry must be text"]
        unknown = [entry for entry in value if question.choices and entry not in question.choices]
        return [f"{entry} is not one of: {', '.join(question.choices)}" for entry in unknown]
    found = []
    known = {field.id: field for field in question.fields}
    for number, entry in enumerate(value, 1):
        if not isinstance(entry, dict):
            found.append(f"entry {number} must be an object")
            continue
        for extra in sorted(entry.keys() - known.keys()):
            found.append(f"entry {number} has an unknown field: {extra}")
        for field in question.fields:
            answer = entry.get(field.id)
            if answer in (None, "", []):
                if field.required:
                    found.append(f"entry {number} needs {field.id}")
            elif field.many:
                if not isinstance(answer, list) or not all(isinstance(a, str) for a in answer):
                    found.append(f"entry {number}: {field.id} must be a list of text")
            elif not isinstance(answer, str) or not answer.strip():
                found.append(f"entry {number}: {field.id} must be text")
    return found


def _tracks(tracks: list[dict]) -> list[str]:
    found, seen, workflow = [], {}, _template_paths()
    for track in tracks:
        name, key = track["name"], track_key(track["name"])
        if not re.fullmatch(r"[a-z]+", key):
            found.append(f"{name!r} must use letters A to Z only")
            continue
        if key in RESERVED:
            found.append(f"{name!r} is a name the workflow already uses")
        if key in seen:
            found.append(f"{name!r} is listed twice")
        paths = track_paths(track)
        for path in paths:
            if path.startswith(("/", "~")) or ".." in path.split("/"):
                found.append(f"{name}: {path} must be a path inside the project")
            if taken := [owned for owned in workflow if _overlap(owned, path)]:
                found.append(f"{name}: {path} includes {taken[0]}, which the workflow manages")
            for other, others in seen.items():
                if any(_overlap(path, theirs) for theirs in others):
                    found.append(f"{name}: {path} overlaps with files owned by {other}")
        seen[key] = paths
    return found


def _milestones(milestones: list[dict], tracks: set[str] | None) -> list[str]:
    found = []
    for number, milestone in enumerate(milestones, 1):
        lead = milestone.get("track")
        if lead and tracks is not None and track_key(lead) not in tracks:
            found.append(f"M{number}: {lead!r} is not one of your tracks")
        earlier = {f"M{n}" for n in range(1, number)}
        for needed in milestone.get("depends_on") or []:
            if needed not in earlier:
                found.append(f"M{number} can only depend on an earlier milestone, not {needed}")
        if target := milestone.get("target"):
            try:
                valid = date.fromisoformat(target).isoformat() == target
            except ValueError:
                valid = False
            if not valid:
                found.append(f"M{number}: target must be a real date as YYYY-MM-DD")
    return found


def problems(answers: dict, require_all: bool = True) -> list[tuple[str, str]]:
    """Return (question id, problem) pairs. An empty list means the answers are usable."""
    found = []
    for extra in sorted(answers.keys() - BY_ID.keys() - {"assumptions"}):
        found.append((extra, "is not a question the wizard asks"))
    for question in QUESTIONS:
        if question.id in answers:
            found += [(question.id, text) for text in _shape(question, answers[question.id])]
        elif question.required and require_all:
            found.append((question.id, f"is required: {question.ask}"))
    if "assumptions" in answers:
        checked = _shape(Question("assumptions", "", "", "", kind="list"), answers["assumptions"])
        if answers["assumptions"] != []:
            found += [("assumptions", text) for text in checked]
    broken = {question_id for question_id, _ in found}
    tracks = None
    if "tracks" in answers and "tracks" not in broken:
        found += [("tracks", text) for text in _tracks(answers["tracks"])]
        tracks = {track_key(track["name"]) for track in answers["tracks"]} | {"architecture"}
    if "milestones" in answers and "milestones" not in broken:
        texts = _milestones(answers["milestones"], tracks)
        found += [("milestones", text) for text in texts]
    if "architecture_file" in answers and "architecture_file" not in broken:
        spec = Path(answers["architecture_file"]).expanduser()
        if spec.suffix.lower() not in (".md", ".markdown") or not spec.is_file():
            found.append(("architecture_file", f"there is no Markdown file at {spec}"))
    if "architecture_file" in answers and "architecture" in answers:
        found.append(("architecture", "give either a spec file or a description, not both"))
    if "contact_hours" in answers and "contact_hours" not in broken:
        if not contact_hours(answers["contact_hours"]):
            found.append(("contact_hours", "must be a start and an end, such as 8am to 8pm"))
        if require_all and "time_zone" not in answers:
            found.append(("time_zone", "is required with contact_hours"))
    for name in AFTER_HOURS:
        if name in answers and "contact_hours" not in answers:
            found.append((name, "needs contact_hours"))
    if "targets" in answers and "targets" not in broken:
        entries = deploy_targets(answers)
        found += [("targets", text) for text in machines.problems(entries)]
        if len(entries) != len(answers["targets"]):
            found.append(("targets", "two machines have the same name"))
        if "test_deploys" in answers and all(t["production"] for t in entries.values()):
            found.append(("test_deploys", "needs a machine that isn't production"))
    elif "test_deploys" in answers and "targets" not in answers:
        found.append(("test_deploys", "needs a machine in targets"))
    if "version_control" not in broken:
        chosen = version_control_of(answers)
        if "github_repo" in answers and chosen != "github":
            found.append(("github_repo", "is only for version_control github"))
        if "depot_path" in answers and chosen != "perforce":
            found.append(("depot_path", "is only for version_control perforce"))
        if chosen == "perforce" and "depot_path" not in broken:
            if path := answers.get("depot_path"):
                texts = version_control.problems(
                    {"system": "perforce", "main": path, "reviews": "none"}, {"none"}
                )
                found += [("depot_path", text) for text in texts]
            elif require_all:
                found.append(("depot_path", "is required with version_control perforce"))
    if "agent_account" in answers and not broken & {"agent_account", "main_protection"}:
        account = {"blocked_by": "host", "agent_account": answers["agent_account"].strip()}
        found += [("agent_account", text) for text in publishing.protection_problems(account)]
        if not applies(BY_ID["agent_account"], answers):
            found.append(("agent_account", "is only for main_protection host on GitHub"))
    if "commit_scope" in answers and not applies(BY_ID["commit_scope"], answers):
        found.append(("commit_scope", "is only for Git"))
    repo = None if "github_repo" in broken else answers.get("github_repo")
    if repo and not publishing.repository_name(repo):
        found.append(("github_repo", "must look like owner/name, on github.com"))
    if "time_zone" in answers and "time_zone" not in broken and not time_zone(answers["time_zone"]):
        found.append(("time_zone", f"{answers['time_zone']!r} is not a known time zone"))
    if "urgent_messages" in answers and not broken & {"urgent_messages", "reports"}:
        wanted = answers.get("reports", REPORTS)
        for name in answers["urgent_messages"]:
            if name not in wanted:
                found.append(("urgent_messages", f"{name} is not in reports"))
    if require_all and answers.get("license") == "MIT" and "license_holder" not in answers:
        found.append(("license_holder", "is required for the MIT license"))
    return found

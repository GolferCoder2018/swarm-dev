#!/usr/bin/env python3
"""Run the TIK/TOK workflow as a small state machine.

Each step is allowed only from certain states, and only when its conditions hold.

COORDINATOR runs this before each step. See docs/coordination/state.md.

It checks merges and CI with the review service named in the settings, such as GitHub. It
can't see an assistant's chats, so it records what COORDINATOR reports about agents, and looks
up the work they say they delivered. It never starts an agent, sends a message, or merges or
changes anything.

Exit codes: 0 done, 1 refused or held, 2 wrong usage.
"""

import argparse
import contextlib
import json
import os
import re
import sys
from pathlib import Path

try:
    import tomllib
    from datetime import UTC, datetime, timedelta
    from zoneinfo import ZoneInfo
except ImportError:
    sys.exit("wave: needs Python 3.11 or later. Try python3.12 scripts/wave.py")

import mandate
import reviews
import scope
import spec_gap
from shared import OWNERSHIP, ROOT, SETTINGS, Refused
from version_control import settings, system

# The wave's states, and the steps that move between them: step -> (from, to).
#   IDLE -> TIK -> REVIEW -> TOK -> IDLE
# REVIEW means the TIK PR is waiting for the owner to merge it.
MOVES = {
    "start-tik": ({"IDLE"}, "TIK"),
    "tik-ready": ({"TIK", "REVIEW"}, "REVIEW"),
    "reopen": ({"REVIEW"}, "TIK"),
    "start-tok": ({"REVIEW"}, "TOK"),
    "close": ({"TIK", "REVIEW", "TOK"}, "IDLE"),
}
# An agent's states: queued -> starting -> running -> ended. A hand-over makes a started
# agent unverified until someone checks it.
AGENT_MOVES = {
    "start": ({"queued"}, "starting"),
    "confirm": ({"starting", "unverified"}, "running"),
    "refresh": ({"running"}, "running"),
    "end": ({"queued", "starting", "running", "unverified"}, "ended"),
    "retry": ({"starting", "unverified", "ended"}, "queued"),
}
ACTIVE = {"starting", "running", "unverified"}
DELIVERED = {"report", "pr", "change"}
# Steps that keep a record but don't move work forward.
NOT_PROGRESS = {"notice", "summary", "refresh"}
UNFINISHED = {"blocker", "missing", "stopped"}
# Stages that judge the work, so they can't use a chat that built any of it.
REVIEWERS = {"fidelity"}
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


class Held(Refused):
    """The owner's contact hours are over. The message is recorded for later."""


def require(*checks: tuple[object, str]) -> None:
    """Refuse the step, with every reason, unless all the conditions hold."""
    if reasons := [reason for holds, reason in checks if not holds]:
        raise Refused(*reasons)


def allow(state: dict, args: argparse.Namespace, *checks: tuple[object, str]) -> None:
    """Refuse the step unless the conditions hold or the owner approved an override."""
    reasons = [reason for holds, reason in checks if not holds]
    if not reasons:
        return
    covers = f"wave {state['wave']} {args.command} {getattr(args, 'role', '')}".strip()
    if not args.override:
        hint = f"to go on anyway, the owner can approve override_step for {covers!r}"
        raise Refused(*reasons, hint)
    authorize(state, from_main(SETTINGS), "override_step", covers)
    args.skipped = reasons


def clock() -> datetime:
    return datetime.now(UTC)


def now() -> str:
    return clock().strftime("%Y-%m-%dT%H:%M:%SZ")


def time_of_day(text: str) -> timedelta:
    hours, minutes = text.split(":")
    return timedelta(hours=int(hours), minutes=int(minutes))


def closed_until(contact: dict) -> str | None:
    """Return when messages may next be sent, or None if they may be sent now."""
    try:
        zone = ZoneInfo(contact["time_zone"])
        start, end = time_of_day(contact["start"]), time_of_day(contact["end"])
        days = {DAYS.index(day) for day in contact["days"]}
    except (KeyError, ValueError) as error:
        raise Refused(f"the contact hours in the settings can't be read: {error}") from error
    if end <= start:
        end += timedelta(days=1)
    # Compare wall-clock times, so the hours stay the same when daylight saving changes.
    moment = clock().astimezone(zone).replace(tzinfo=None)
    today = moment.replace(hour=0, minute=0, second=0, microsecond=0)
    dates = [today + timedelta(days=offset) for offset in range(-1, 8)]
    opening = [date + start for date in dates if date.weekday() in days]
    if any(begin <= moment < begin + end - start for begin in opening):
        return None
    following = [begin for begin in opening if begin > moment]
    require((following, "the settings list no contact days"))
    return f"{following[0]:%a %H:%M} {contact['time_zone']}"


# What the project and its review service say


def from_main(page: str) -> dict:
    """Read a TOML file from the main line, so a branch can't loosen its own rules."""
    source = system()
    text = source.read(page, source.latest()[0])
    if text is None:
        raise Refused(f"{page} isn't on the main line yet. Merge the setup first.")
    return tomllib.loads(text)


def current_cards(roles: list[str]) -> dict[str, str]:
    """Return the number of each role's mandate card on main, where it can be read."""
    if not roles:
        return {}
    source = system()
    version = source.latest(strict=False)[0]
    found = {role: mandate.card(role, version, source) for role in roles}
    return {role: card[0] for role, card in found.items() if card}


def spec_problems(tracks: list[str], ownership: dict, reviewed: str | None) -> list[str]:
    """Return why the spec isn't measured or steady enough to build from.

    Projects without a spec gap page or a Requirements column aren't checked.
    """
    source = system()
    version = source.latest()[0]
    found = []
    if gap := source.read(spec_gap.GAP, version):
        # Compare with the spec that was measured. A later change waits for the next TIK.
        known = reviewed if re.fullmatch(r"\w[\w./-]*", reviewed or "") else None
        text = (known and source.read(spec_gap.SPEC, known)) or source.read(spec_gap.SPEC, version)
        waiting = spec_gap.to_measure(spec_gap.requirements(text or ""), spec_gap.measured(gap))
        found += [f"{name} isn't measured: {why}" for name, why in waiting.items()]
    rows = mandate.assignments(mandate.wave_record(ownership["planner"], version, source)[1])
    assigned = {
        track: set(re.findall(rf"\b{spec_gap.ID}\b", rows[track].get("Requirements", "")))
        for track in tracks
        if track in rows
    }
    return found + spec_gap.conflicts(assigned, spec_gap.spec_owner(ownership))


def agent_problems(ownership: dict, reviewed: str | None) -> list[str]:
    """Return the parts of the spec that no track is responsible for yet."""
    source = system()
    version = source.latest()[0]
    known = reviewed if re.fullmatch(r"\w[\w./-]*", reviewed or "") else None

    def read(page: str) -> str | None:
        return source.read(page, version)

    def read_spec(page: str) -> str | None:
        # The spec as SCOPE saw it. A later change waits for the next TIK.
        return (known and source.read(page, known)) or read(page)

    return scope.problems(read_spec, read, from_main(SETTINGS), ownership)


def service() -> reviews.GitHub | reviews.ByHand:
    """Return the review service named in the settings."""
    name = settings()["reviews"]
    require((name in reviews.SERVICES, f"unknown review service in the settings: {name}"))
    return reviews.SERVICES[name]()


# The state record


def state_path() -> Path:
    if override := os.environ.get("WAVE_STATE"):
        return Path(override).expanduser()
    local = tomllib.loads((ROOT / SETTINGS).read_text(encoding="utf-8"))
    return ROOT / Path(local["records"]["state"]).expanduser()


def load() -> dict:
    path = state_path()
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise Refused(f"there is no state record at {path}. Run init first.") from None
    except json.JSONDecodeError as error:
        raise Refused(f"{path} is damaged ({error}). Restore it before going on.") from error


def save(state: dict) -> None:
    """Replace the record in one move, so a crash can't leave half a file."""
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(path.name + ".new")
    draft.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    draft.replace(path)


@contextlib.contextmanager
def lock():
    """Let one command change the record at a time."""
    path = state_path().with_name("wave.lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        raise Refused(f"another command is running. If none is, delete {path}") from None
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def in_state(state: dict, *states: str) -> list[str]:
    return [role for role, agent in state["agents"].items() if agent["state"] in states]


def authorize(state: dict, choices: dict, action: str, covers: str) -> None:
    """Refuse an action the owner hasn't allowed. Uses up a matching approval."""
    choice = choices["authority"].get(action, "ask")
    if choice == "allowed":
        return
    require((choice != "owner", f"only the owner may do this: {action}"))
    for approval in state["approvals"]:
        wanted = (action, covers, "open")
        if (approval["action"], approval["covers"], approval["state"]) == wanted:
            approval.update(state="used", used=now())
            return
    raise Refused(f"{action} needs an open approval that covers exactly {covers!r}")


# Steps. Each one checks its conditions, changes the state and returns what to say.


def start_tik(state: dict, args: argparse.Namespace) -> str:
    if args.seen:
        # Without a review service, the main line itself says which version is newest.
        by_hand = settings()["reviews"] == "none"
        commit = args.main or (system().latest()[0] if by_hand else None)
        require((commit, "add --main with the version you checked"))
        problem = None
    else:
        commit = service().main()
        problem = service().ci_problem(commit)
    require(
        (
            commit != state["reviewed"] or args.reason,
            "main hasn't changed since the last TIK. Add --reason if something else has.",
        )
    )
    allow(state, args, (not problem, problem))
    stages = from_main(SETTINGS)["phases"]["tik"]
    state.update(
        wave=state["wave"] + 1,
        reviewed=commit,
        tik_pr=None,
        agents={stage: {"state": "queued"} for stage in stages},
    )
    return f"TIK {state['wave']} is open at {commit[:7]}. Next: start {stages[0]}."


def tik_ready(state: dict, args: argparse.Namespace) -> str:
    agents = state["agents"]
    waiting = [role for role, agent in agents.items() if agent["state"] != "ended"]
    require((not waiting, f"these stages haven't ended: {', '.join(waiting)}"))
    last = list(agents)[-1]
    require((agents[last]["outcome"] in DELIVERED, f"{last} didn't deliver a plan"))
    if not args.seen:
        found = service().review(args.pr)
        branch = f"{from_main(OWNERSHIP)['planner']}/tik-{state['wave']}"
        problem = service().ci_problem(found["version"])
        require(
            (found["task"] == branch, f"PR {args.pr} isn't from {branch}"),
            (found["for_main"], f"PR {args.pr} isn't for the main branch"),
            (found["state"] in ("merged", "open"), f"PR {args.pr} is closed"),
        )
        allow(state, args, (not problem, problem))
    state["tik_pr"] = args.pr
    return f"PR {args.pr} is ready. Ask the owner to merge it."


def reopen(state: dict, args: argparse.Namespace) -> str:
    last = list(state["agents"])[-1]
    state["agents"][last] = {"state": "queued"}
    return f"TIK {state['wave']} is open again. Next: start {last}."


def start_tok(state: dict, args: argparse.Namespace) -> str:
    ownership = from_main(OWNERSHIP)
    known = ownership["tracks"].keys() - {ownership["planner"]}
    unknown = [track for track in args.tracks if track not in known]
    require(
        (not unknown, f"not a TOK track: {', '.join(unknown)}"),
        (len(set(args.tracks)) == len(args.tracks), "a track is listed twice"),
    )
    checks = [(False, why) for why in spec_problems(args.tracks, ownership, state["reviewed"])]
    checks += [(False, why) for why in agent_problems(ownership, state["reviewed"])]
    if not args.seen:
        merged = service().review(str(state["tik_pr"]))["state"] == "merged"
        problem = service().ci_problem(service().main())
        checks += [
            (merged, f"the owner hasn't merged PR {state['tik_pr']}"),
            (not problem, problem),
        ]
    allow(state, args, *checks)
    state.update(agents={track: {"state": "queued"} for track in args.tracks})
    return f"TOK {state['wave']} is open. Assigned: {', '.join(args.tracks)}."


def close(state: dict, args: argparse.Namespace) -> str:
    phase, active = state["phase"], in_state(state, *ACTIVE)
    queued = in_state(state, "queued")
    require(
        (not active, f"these agents haven't ended: {', '.join(active)}"),
        (
            phase != "TOK" or not queued,
            f"start these, or end them with a blocker: {', '.join(queued)}",
        ),
        (phase == "TOK" or args.reason, "closing TIK without a TOK needs --reason"),
    )
    return f"{phase} {state['wave']} is closed."


def start(state: dict, args: argparse.Namespace) -> str:
    role, agents, phase = args.role, state["agents"], state["phase"]
    require((phase in ("TIK", "TOK"), f"no agent can start in {phase}"))
    choices = from_main(SETTINGS)
    unverified = in_state(state, "unverified")
    require((not unverified, f"check these agents first: {', '.join(unverified)}"))
    if phase == "TIK":
        order = list(agents)
        before = [r for r in order[: order.index(role)] if agents[r]["state"] != "ended"]
        require((not before, f"these stages come first: {', '.join(before)}"))
    else:
        limit, busy = choices["phases"]["max_parallel_tok"], in_state(state, *ACTIVE)
        full = f"all {limit} slots are in use: {', '.join(busy)}"
        allow(state, args, (len(busy) < limit, full))
    authorize(state, choices, "start_assigned_work", f"{phase}-{state['wave']} {role}")
    agents[role]["since"] = agents[role]["started"] = now()
    return f"Start {role} now. When you see it running, confirm it with its run ID."


def built(state: dict, run: str) -> str | None:
    """Return the track that used this chat or run to build, in any wave on record."""
    phase, run = None, run.strip().casefold()
    for entry in state["log"]:
        if entry["step"] in MOVES:
            phase = MOVES[entry["step"]][1]
        building = entry["step"] == "confirm" and phase == "TOK"
        if building and entry["run"].strip().casefold() == run:
            return entry["role"]
    return None


def confirm(state: dict, args: argparse.Namespace) -> str:
    if args.role in REVIEWERS:
        builder = built(state, args.run)
        reason = f"{args.run} built work as {builder}, so it can't review. Stop it, then retry"
        allow(state, args, (not builder, f"{reason} {args.role} in a new chat"))
    agent = state["agents"][args.role]
    agent.update(run=args.run, since=now())
    if not args.card:
        return f"{args.role} is running. Ask for its mandate card, then record it with refresh."
    agent.update(card=args.card, refreshed=now())
    return f"{args.role} is running."


def refresh(state: dict, args: argparse.Namespace) -> str:
    current = current_cards([args.role]).get(args.role, args.card)
    require(
        (args.card == current, f"the current card is {current}. Have {args.role} read it again.")
    )
    state["agents"][args.role].update(card=args.card, refreshed=now())
    return f"{args.role} has read its current mandate."


def delivered_pr(state: dict, args: argparse.Namespace) -> str:
    """Look up the PR an agent says it opened. Returns the version that was checked."""
    number = re.sub(r"^(PR\s*)?#?", "", args.result.strip(), flags=re.IGNORECASE)
    found = service().review(number)
    started = state["agents"][args.role].get("started", "")
    if state["phase"] == "TIK":
        branch = f"{from_main(OWNERSHIP)['planner']}/tik-{state['wave']}"
        own = found["task"] == branch
    else:
        branch = f"a branch that starts with {args.role}/"
        own = found["task"].startswith(f"{args.role}/")
    require(
        (own, f"PR {number} is from {found['task']}, not {branch}"),
        (found["for_main"], f"PR {number} isn't for the main branch"),
        (found["state"] in ("merged", "open"), f"PR {number} is closed"),
        (found["files"], f"PR {number} changes no files"),
        (
            not found["merged_at"] or found["merged_at"] >= started,
            f"PR {number} was merged before {args.role} started",
        ),
    )
    problem = service().ci_problem(found["version"])
    allow(state, args, (not problem, problem))
    return found["version"]


def delivered(state: dict, args: argparse.Namespace) -> str | None:
    """Refuse a result that isn't what the agent says. Returns the version, if it has one."""
    if args.outcome == "report":
        if state["phase"] == "TIK":
            return None
        raise Refused(
            f"{args.role} builds, so it delivers a pr or a change",
            "if it was assigned a report, read it and add --seen with what you saw",
        )
    if args.outcome == "pr":
        version = delivered_pr(state, args)
    else:
        version = system().change(args.result.strip())
    this = {"role": args.role, "outcome": args.outcome, "version": version}
    repeated = any(this.items() <= entry.items() for entry in state["log"])
    require((not repeated, f"{args.role} already delivered {version[:7]}"))
    return version


def end(state: dict, args: argparse.Namespace) -> str:
    agent = state["agents"][args.role]
    delivers = args.outcome in DELIVERED
    seen = agent["state"] == "running" or not delivers
    require((seen, f"confirm that {args.role} was running first"))
    if delivers and not args.seen:
        args.version = delivered(state, args)
    agent.update(outcome=args.outcome, result=args.result, since=now())
    return f"{args.role} ended with: {args.outcome}."


def retry(state: dict, args: argparse.Namespace) -> str:
    agents = state["agents"]
    delivered = agents[args.role].get("outcome") in DELIVERED
    order = list(agents)
    later = order[order.index(args.role) + 1 :]
    begun = [role for role in later if agents[role]["state"] != "queued"]
    require(
        (state["phase"] in ("TIK", "TOK"), f"no agent can start in {state['phase']}"),
        (not delivered, f"{args.role} already delivered its work"),
        (state["phase"] != "TIK" or not begun, f"a later stage has begun: {', '.join(begun)}"),
    )
    agents[args.role] = {"state": "queued"}
    return f"{args.role} can be started again."


def approve(state: dict, args: argparse.Namespace) -> str:
    choice = from_main(SETTINGS)["authority"].get(args.action, "ask")
    require(
        (choice != "owner", f"the owner does this themselves: {args.action}"),
        (choice != "allowed", f"{args.action} is already allowed"),
    )
    state["approvals"].append(
        {
            "action": args.action,
            "covers": args.covers,
            "words": args.words,
            "source": args.source,
            "state": "open",
            "given": now(),
        }
    )
    return f"Recorded. It covers one use of {args.action}: {args.covers}"


def use(state: dict, args: argparse.Namespace) -> str:
    authorize(state, from_main(SETTINGS), args.action, args.covers)
    return f"Go ahead once with {args.action}: {args.covers}"


def withdraw(state: dict, args: argparse.Namespace) -> str:
    found = [
        approval
        for approval in state["approvals"]
        if (approval["action"], approval["covers"], approval["state"])
        == (args.action, args.covers, "open")
    ]
    require((found, "there is no open approval like that"))
    for approval in found:
        approval["state"] = "withdrawn"
    return "Withdrawn."


def notice(state: dict, args: argparse.Namespace) -> str:
    contact, messages = from_main(SETTINGS)["contact"], state["messages"]
    same = [m for m in messages if (m["kind"], m["about"]) == (args.kind, args.about)]
    held = [message for message in same if message["state"] == "held"]
    require(
        (args.kind in contact["send"], f"the settings don't list {args.kind}"),
        (
            held or not same or args.again,
            "this was already sent. Add --again if it didn't arrive.",
        ),
    )
    message = held[0] if held else {"kind": args.kind, "about": args.about}
    until = None if args.kind in contact["urgent"] else closed_until(contact)
    message.update(state="held" if until else "sent", at=now())
    if not held:
        messages.append(message)
    if until:
        raise Held(f"don't send it yet. Contact hours start again {until}.")
    return "Send it now."


def summary(state: dict, args: argparse.Namespace) -> str:
    held = [message for message in state["messages"] if message["state"] == "held"]
    until = closed_until(from_main(SETTINGS)["contact"])
    require(
        (held, "no messages are waiting"),
        (not until, f"contact hours start again {until}"),
    )
    for message in held:
        message.update(state="sent", at=now())
    items = [f"  {message['kind']}: {message['about']}" for message in held]
    return "\n".join(["Send one summary now. Leave out what no longer matters.", *items])


def hand_over(state: dict, args: argparse.Namespace) -> str:
    for role in in_state(state, "starting", "running"):
        state["agents"][role]["state"] = "unverified"
    state["coordinator"] = args.to
    return f"{args.to} is now COORDINATOR. Running agents need checking before new work starts."


def next_step(state: dict) -> str:
    """Suggest what to do next, from the record alone."""
    if roles := in_state(state, "unverified"):
        return f"check these agents, then confirm, end or retry them: {', '.join(roles)}"
    if roles := in_state(state, "starting"):
        return f"check that these began, then confirm or retry them: {', '.join(roles)}"
    if state["phase"] == "IDLE":
        return "start-tik, once something has changed"
    queued, running = in_state(state, "queued"), in_state(state, "running")
    if state["phase"] == "TIK":
        if running:
            return f"wait for {running[0]} to end"
        if queued:
            return f"start {queued[0]}"
        return "tik-ready, once the TIK PR is open and its CI passes"
    if state["phase"] == "REVIEW":
        return f"start-tok, once the owner merges PR {state['tik_pr']} and main's CI passes"
    if queued:
        return f"start {queued[0]}, if a slot is free"
    return f"wait for {', '.join(running)} to end" if running else "close"


def warnings(state: dict, checks: dict, cards: dict[str, str]) -> list[str]:
    """Point out what has taken too long, using the limits in the settings."""

    def minutes(moment: str) -> int:
        then = datetime.strptime(moment, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        return int((clock() - then).total_seconds() // 60)

    found = [
        f"{role} has not been seen running after {minutes(state['agents'][role]['since'])} minutes"
        for role in in_state(state, "starting")
        if minutes(state["agents"][role]["since"]) >= checks["confirm_start_within_minutes"]
    ]
    # Settings from before mandate cards don't have this limit.
    limit = checks.get("refresh_mandate_after_minutes")
    for role in in_state(state, "running") if limit else []:
        agent = state["agents"][role]
        if "card" not in agent:
            found.append(f"{role} hasn't reported its mandate card")
        elif agent["card"] != cards.get(role, agent["card"]):
            found.append(f"{role}'s mandate has changed. Send it a refresh")
        elif (age := minutes(agent["refreshed"])) >= limit:
            found.append(f"{role} last read its mandate {age} minutes ago. Send it a refresh")
    moves = [entry for entry in state["log"] if entry["step"] not in NOT_PROGRESS]
    quiet = minutes(moves[-1]["at"])
    stuck = state["phase"] != "IDLE" and not in_state(state, "running")
    if stuck and quiet >= checks["stalled_after_minutes"]:
        found.append(f"nothing is running and nothing has moved for {quiet} minutes")
    return found


def show(state: dict) -> str:
    lines = [
        f"Phase:       {state['phase']} (wave {state['wave']})",
        f"Coordinator: {state['coordinator']}",
        f"Reviewed:    {(state['reviewed'] or 'nothing yet')[: 7 if state['reviewed'] else None]}",
    ]
    for role, agent in state["agents"].items():
        details = [agent["state"], agent.get("run"), agent.get("outcome"), agent.get("result")]
        lines.append(f"  {role}: {' | '.join(detail for detail in details if detail)}")
    lines += [
        f"  approval open: {approval['action']} | {approval['covers']}"
        for approval in state["approvals"]
        if approval["state"] == "open"
    ]
    local = tomllib.loads((ROOT / SETTINGS).read_text(encoding="utf-8"))
    if held := [message for message in state["messages"] if message["state"] == "held"]:
        until = closed_until(local["contact"])
        when = f"until {until}" if until else "ready. Run summary to send them as one."
        lines.append(f"Held:        {len(held)} for the owner, {when}")
        lines += [f"  {message['kind']}: {message['about']}" for message in held]
    cards = current_cards(in_state(state, "running"))
    lines += [f"Warning:     {warning}" for warning in warnings(state, local["checks"], cards)]
    return "\n".join([*lines, f"Next:        {next_step(state)}"])


def parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")

    def add(name: str, step, about: str, *options: tuple[str, dict]) -> None:
        sub = commands.add_parser(name, help=about, description=about)
        for option, details in options:
            sub.add_argument(option, **details)
        if name != "status":
            sub.add_argument(
                "--as",
                dest="who",
                default=os.environ.get("WAVE_COORDINATOR"),
                help="your name as COORDINATOR, or set WAVE_COORDINATOR",
            )
            sub.add_argument("--dry-run", action="store_true", help="check, but record nothing")
        sub.set_defaults(step=step)

    def need(about: str) -> dict:
        return {"required": True, "help": about}

    role = ("role", {"help": "the stage or track key, such as fidelity or api"})
    seen = ("--seen", {"help": "what you saw, if you checked merges and CI yourself"})
    reason = ("--reason", {"help": "why"})
    override = ("--override", {"help": "why, once the owner has approved override_step"})
    action = ("action", {"help": "a name from [authority] in the settings"})
    covers = ("--covers", need("the exact action, commit and destination"))

    as_json = ("--json", {"action": "store_true", "help": "print the whole record"})
    add("status", None, "show the record and the next step", as_json)
    first = ("--wave", {"type": int, "default": 0, "help": "the last wave already finished"})
    add("init", None, "create the record", first)
    add(
        "start-tik",
        start_tik,
        "open TIK. Needs main's CI to have passed",
        reason,
        seen,
        override,
        ("--main", {"help": "the main version you checked, when using --seen"}),
    )
    add("start", start, "check that an agent may start, just before you start it", role, override)
    add(
        "confirm",
        confirm,
        "record that you saw it running",
        role,
        override,
        ("--run", need("run ID")),
        ("--card", {"help": "the mandate card in its start receipt"}),
    )
    add(
        "refresh",
        refresh,
        "record that a running agent has read its mandate again",
        role,
        ("--card", need("the card it reported")),
    )
    add(
        "end",
        end,
        "record how an agent ended, after checking the PR or change it delivered",
        role,
        seen,
        override,
        ("--outcome", {**need("result"), "choices": sorted(DELIVERED | UNFINISHED)}),
        ("--result", need("the PR's number, the commit, the report or the reason")),
    )
    add("retry", retry, "queue an agent again", role, ("--reason", need("why")))
    pr = ("--pr", need("the TIK PR's number, or your system's name for the review"))
    add("tik-ready", tik_ready, "record a TIK PR that is ready for the owner", pr, seen, override)
    add("reopen", reopen, "go back to TIK, so the plan can change", ("--reason", need("why")))
    tracks = ("tracks", {"nargs": "+", "help": "assigned tracks, in priority order"})
    add(
        "start-tok",
        start_tok,
        "open TOK. Needs the TIK PR merged and main's CI",
        tracks,
        seen,
        override,
    )
    add("close", close, "close the open phase", reason)
    add(
        "approve",
        approve,
        "record the owner's approval",
        action,
        covers,
        ("--words", need("the owner's exact words")),
        ("--source", need("where they said it")),
    )
    add("use", use, "check for an approval and use it up, just before the action", action, covers)
    add("withdraw", withdraw, "cancel an unused approval", action, covers)
    add(
        "notice",
        notice,
        "check that a message is new and within contact hours, just before you send it",
        ("kind", {"help": "a name from send in the settings"}),
        ("--about", need("what it is about, such as 'PR 12 ready'")),
        ("--again", {"action": "store_true", "help": "send it again"}),
    )
    add("summary", summary, "list held messages, just before you send them as one")
    add(
        "hand-over",
        hand_over,
        "make someone else COORDINATOR",
        ("--to", need("the new COORDINATOR")),
        ("--words", need("the owner's exact words")),
    )
    args = parser.parse_args(argv)
    if args.command != "status" and not args.who:
        parser.error("add --as with your name, or set WAVE_COORDINATOR")
    return args


def details(args: argparse.Namespace) -> dict:
    """Return what was typed, for the log."""
    skip = {"step", "command", "who", "dry_run"}
    return {key: value for key, value in vars(args).items() if value and key not in skip}


def move(state: dict, args: argparse.Namespace) -> str:
    """Take one step, if the wave or the agent is in a state that allows it."""
    if args.command in MOVES:
        before, after = MOVES[args.command]
        phase = state["phase"]
        needs = " or ".join(sorted(before))
        require((phase in before, f"{args.command} needs {needs}, and this is {phase}"))
        message = args.step(state, args)
        state["phase"] = after
    elif args.command in AGENT_MOVES:
        before, after = AGENT_MOVES[args.command]
        require((args.role in state["agents"], f"{args.role} has no assignment in this phase"))
        current = state["agents"][args.role]["state"]
        require((current in before, f"{args.role} is {current}, so it can't {args.command}"))
        message = args.step(state, args)
        state["agents"][args.role]["state"] = after
    else:
        message = args.step(state, args)
    return message


def record(state: dict, args: argparse.Namespace) -> None:
    entry = {"at": now(), "by": args.who, "step": args.command, **details(args)}
    state["log"].append(entry)
    save(state)


def run(args: argparse.Namespace) -> str:
    if args.command == "init":
        require((not state_path().exists(), f"{state_path()} already exists"))
        state = {
            "version": 1,
            "coordinator": args.who,
            "wave": args.wave,
            "phase": "IDLE",
            "reviewed": None,
            "tik_pr": None,
            "agents": {},
            "approvals": [],
            "messages": [],
            "log": [],
        }
        message = f"Created {state_path()}. Keep it private."
    else:
        state = load()
        require(
            (
                state["coordinator"] == args.who or args.command == "hand-over",
                f"{state['coordinator']} is COORDINATOR, not {args.who}. See hand-over.",
            )
        )
        try:
            message = move(state, args)
        except Held:
            if not args.dry_run:
                record(state, args)
            raise
    if args.dry_run:
        return f"Allowed. Nothing was recorded. ({message})"
    record(state, args)
    return message


def main(argv: list[str] | None = None) -> int:
    args = parse(argv)
    try:
        if args.command == "status":
            state = load()
            print(json.dumps(state, indent=2, ensure_ascii=False) if args.json else show(state))
        else:
            with lock():
                message = run(args)
            print(message)
    except Refused as error:
        for reason in error.reasons:
            word = "held" if isinstance(error, Held) else "refused"
            print(f"{word}: {reason}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

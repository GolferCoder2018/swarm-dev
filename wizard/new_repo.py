#!/usr/bin/env python3
"""Create a new repository from the swarm-dev template by answering questions.

People:   python3 wizard/new_repo.py ../my-project
Agents:   python3 wizard/new_repo.py --questions
          python3 wizard/new_repo.py --check --answers answers.json
          python3 wizard/new_repo.py ../my-project --answers answers.json --no-input

The wizard never commits, pushes or creates a GitHub repository. If you name one, it asks GitHub
about it with the gh command. If you name an SSH machine, it tests that it can sign in.
Exit codes: 0 done, 1 something needs fixing, 2 wrong usage, 130 stopped by the user.
"""

import argparse
import json
import sys
from pathlib import Path

if sys.version_info < (3, 11):  # noqa: UP036 - explains the problem on an older Python
    sys.exit("The wizard needs Python 3.11 or later. Try python3.12 wizard/new_repo.py")

sys.path.insert(0, str(Path(__file__).resolve().parent))

import features
from generate import WizardError, create, ready_to_publish
from questions import QUESTIONS, Question, applies, as_json, problems, version_control_of


def load(path: Path) -> dict:
    try:
        answers = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise WizardError(f"{path} is not valid JSON: {error}") from error
    except OSError as error:
        raise WizardError(f"can't read {path}: {error.strerror}") from error
    if not isinstance(answers, dict):
        raise WizardError(f"{path} must contain a JSON object")
    return answers


def save(path: Path, answers: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(answers, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def ask_text(prompt: str, required: bool) -> str:
    while True:
        answer = input(prompt).strip()
        if answer or not required:
            return answer
        print("  This one is needed.")


def ask_item(question: Question, number: int) -> dict:
    print(f"  Number {number}")
    item = {}
    for field in question.fields:
        hint = " (separate with commas)" if field.many else ""
        if answer := ask_text(f"    {field.ask}{hint}: ", field.required):
            parts = [part.strip() for part in answer.split(",") if part.strip()]
            item[field.id] = parts if field.many else answer
    return item


def ask(question: Question) -> object:
    """Ask one question. Returns None when it is skipped."""
    skip = "" if question.required else " Press Enter to skip."
    print(f"\n{question.ask}\n  {question.help}{skip}")
    if warning := features.warning(question.id):
        print(f"  {warning} See docs/features.md in swarm-dev.")
    if question.kind == "text":
        options = f" [{'/'.join(question.choices)}]" if question.choices else ""
        return ask_text(f"{options.strip()}> ", question.required) or None
    if question.kind == "number":
        typed = ask_text("> ", question.required)
        return int(typed) if typed.isdecimal() else typed or None
    entries = []
    if question.kind == "list":
        if question.choices:
            print(f"  Choose from: {', '.join(question.choices)}. Separate them with commas.")
            typed = input("> ").lower().replace(",", " ").split()
            return typed or None
        while answer := input(f"  {len(entries) + 1}> ").strip():
            entries.append(answer)
        return entries or None
    if not question.required and not input("  Add one? [y/N] ").strip().lower().startswith("y"):
        return None
    while True:
        entries.append(ask_item(question, len(entries) + 1))
        if not input("  Add another? [y/N] ").strip().lower().startswith("y"):
            return entries


def interview(answers: dict, path: Path) -> None:
    """Ask every unanswered question, saving after each one."""
    group = None
    for question in QUESTIONS:
        if question.id in answers or not applies(question, answers):
            continue
        if question.group != group:
            group = question.group
            print(f"\n== {group} ==")
        needed = Question(**{**question.__dict__, "required": True})
        current = (
            needed if question.id in ("license_holder", "time_zone", "depot_path") else question
        )
        while True:
            answer = ask(current)
            if answer is None:
                break
            trial = {**answers, question.id: answer}
            found = [text for name, text in problems(trial, False) if name == question.id]
            if not found:
                answers[question.id] = answer
                save(path, answers)
                break
            for text in found:
                print(f"  Please fix this: {text}")


def summary(answers: dict, target: Path) -> str:
    tracks = ", ".join(track["name"].upper() for track in answers["tracks"])
    lines = [
        f"\nReady to create {answers['name']} in {target}",
        f"  Tracks: {tracks}",
        f"  Requirements: {len(answers['requirements'])}",
        f"  Milestones: {len(answers['milestones'])}",
    ]
    skipped = [
        q.id for q in QUESTIONS if q.needed_for and q.id not in answers and applies(q, answers)
    ]
    if "architecture_file" in answers:
        skipped = [name for name in skipped if name not in ("architecture", "data")]
    if skipped:
        lines.append(f"  Left open: {', '.join(skipped)}")
    if untested := features.untested(answers):
        lines.append(f"  Untested features: {', '.join(untested)}")
    return "\n".join(lines)


def finish(
    answers: dict, target: Path, path: Path, publish: bool, deploy: bool, notes: list[str]
) -> str:
    steps = [
        "Read README.md, docs/roadmap.md and docs/decisions.md, and correct anything wrong.",
        "Settle the open questions in docs/decisions.md that block your first milestone.",
    ]
    if answers.get("assumptions"):
        steps.append("Approve or change the assumptions listed there as Proposed.")
    if name := answers.get("coordinator"):
        steps.append(f"Check docs/coordination/, and run the trial in assistant.md with {name}.")
    for given, title, script in (
        (publish, "Standing permission to publish", "publishing"),
        (deploy, "Standing permission to deploy to test machines", "targets"),
    ):
        if given:
            steps.append(
                f"Read {title!r} in AGENTS.md. It speaks for you, so run scripts/{script}.py ask "
                "if you don't want it."
            )
    if version_control_of(answers) == "github":
        steps += [
            "Commit the files, and push them to a GitHub repository when you are ready.",
            "Protect the main branch as docs/coordination/version-control.md says, then run "
            "scripts/publishing.py protection."
            if answers.get("main_protection") == "host"
            else "Watch what gets merged. Only the rules in AGENTS.md keep agents from merging. To "
            "have GitHub block it, see docs/coordination/version-control.md.",
        ]
    else:
        steps.append("Follow docs/coordination/version-control.md to store and protect the files.")
    if untested := features.untested(answers):
        steps.append(
            f"Try these with something harmless first, because no real project has yet: "
            f"{', '.join(untested)}. They are open questions in docs/decisions.md."
        )
    steps += [
        "Create the state record with scripts/wave.py init, then start tik-1.",
    ]
    wanted = answers.get("draft_prs") == "allowed" and version_control_of(answers) == "github"
    if wanted and not publish:
        steps.append("Once GitHub is ready, run scripts/publishing.py check, then allow.")
    if "targets" not in answers:
        steps.append("Describe the machine it will run on in docs/coordination/targets.toml.")
    elif not deploy:
        then = ", then allow" if answers.get("test_deploys") == "allowed" else ""
        steps.append(f"Once you can deploy, run scripts/targets.py check{then}.")
    told = "".join(f"  {note}\n" for note in notes)
    numbered = "\n".join(f"  {number}. {step}" for number, step in enumerate(steps, 1))
    return (
        f"\nCreated {target}. Its checks pass and nothing has been committed.\n{told}\n"
        f"Next:\n{numbered}\n\nYour answers are in {path}."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("target", nargs="?", type=Path, help="folder to create")
    parser.add_argument("--answers", type=Path, help="JSON file to read and continue from")
    parser.add_argument("--questions", action="store_true", help="print the questions as JSON")
    parser.add_argument("--check", action="store_true", help="check the answers, create nothing")
    parser.add_argument("--no-input", action="store_true", help="never ask, fail instead")
    args = parser.parse_args(argv)

    if args.questions:
        print(json.dumps(as_json(), indent=2, ensure_ascii=False))
        return 0
    if args.check and not args.answers:
        parser.error("--check needs --answers")
    if not args.check and not args.target:
        parser.error("give the folder to create")

    try:
        path = args.answers or args.target.with_name(args.target.name + ".answers.json")
        interactive = not args.no_input and not args.check and sys.stdin.isatty()
        answers = load(path) if args.answers or path.exists() else {}
        if interactive:
            if answers:
                print(f"Continuing from {path}.")
            print("Answers are saved as you go. Press Ctrl-C to stop. Don't enter secrets.")
            interview(answers, path)
        found = problems(answers)
        if found:
            details = "\n".join(f"  {name}: {text}" for name, text in found)
            raise WizardError(f"these answers need fixing:\n{details}")
        if args.check:
            print("\n".join(["The answers are complete and valid.", *ready_to_publish(answers)[2]]))
            return 0
        if interactive:
            print(summary(answers, args.target))
            if input("\nCreate it? [Y/n] ").strip().lower().startswith("n"):
                print(f"Nothing created. Edit {path} and run this again to continue.")
                return 0
        publish, deploy, notes = create(args.target, answers)
    except WizardError as error:
        print(f"wizard: {error}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nStopped. Nothing was created. Run the same command to continue.")
        return 130
    print(finish(answers, args.target, path, publish, deploy, notes))
    return 0


if __name__ == "__main__":
    sys.exit(main())

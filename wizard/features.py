"""Say which features are tested. docs/features.md is the only list."""

import re
from pathlib import Path

from assistants import assistant_page

PAGE = Path(__file__).resolve().parents[1] / "docs/features.md"
ROW = re.compile(r"^\| \[([^\]]+)\]\(([^)]+)\) \| (\w+) \| (.+) \|$", re.MULTILINE)
# What an answer switches on. None stands for any answer.
OFFERED = {
    "version_control": {
        "github": "GitHub",
        "git": "Git without GitHub",
        "perforce": "Perforce",
        "other": "Another version control system",
    },
    "main_protection": {"host": "Blocking unapproved merges"},
    "targets": {None: "Machines and deployment"},
    "coordinator": {"dot": "DOT", "grok-bot": "Grok Bot", "openclaw": "OpenClaw"},
    "contact_hours": {None: "Contact hours"},
    "draft_prs": {"allowed": "Standing permission to publish"},
    "new_agents": {None: "Managing agent scope"},
    "commit_scope": {
        "block": "Catching out-of-scope commits",
        "warn": "Catching out-of-scope commits",
    },
    "agent_tools": {None: "Mandate cards"},
}


def states() -> dict[str, str]:
    """Return each feature's state, Tested or Untested."""
    text = PAGE.read_text(encoding="utf-8")
    return {name: state for name, _, state, _ in ROW.findall(text)}


def is_tested(name: str) -> bool:
    return states().get(name) == "Tested"


def warning(question_id: str) -> str:
    """Return what to say about untested features before someone answers a question."""
    offered = OFFERED.get(question_id, {})
    untested = [choice for choice, name in offered.items() if not is_tested(name)]
    if question_id == "coordinator":
        tested = [name for name in offered.values() if is_tested(name)]
        return f"Untested, except {' and '.join(tested)}." if tested else "Untested."
    if None in untested:
        return "Untested."
    return f"Untested: {', '.join(untested)}." if untested else ""


def untested(answers: dict) -> list[str]:
    """Return the untested features that these answers switch on."""
    found = []
    for question_id, offered in OFFERED.items():
        if question_id not in answers:
            continue
        # Agents always ask on other systems, so this has no effect there.
        if question_id == "draft_prs" and answers.get("version_control", "github") != "github":
            continue
        answer = answers[question_id]
        if None in offered:
            name = offered[None]
        elif question_id == "coordinator":
            page = assistant_page(answer)
            name = offered.get(page.stem if page else "", answer.strip())
        else:
            name = offered.get(answer)
        if name and not is_tested(name):
            found.append(name)
    return found

"""Ask the project's review service about merges and CI.

The settings name one service in [version_control]. To add another, such as GitLab, write a
class with the same three methods as GitHub and add it to SERVICES.
"""

import json

from shared import Refused, command


def github(path: str) -> dict:
    result = command("gh", "api", f"repos/{{owner}}/{{repo}}{path}")
    if result.returncode:
        detail = (result.stderr.strip() or "no answer").splitlines()[0]
        raise Refused(
            f"can't check GitHub: {detail}",
            "sign in to gh, or check it another way and add --seen with what you saw",
        )
    return json.loads(result.stdout)


class GitHub:
    def main(self) -> str:
        """Return the main line's newest version."""
        return github(f"/commits/{github('')['default_branch']}")["sha"]

    def ci_problem(self, version: str) -> str | None:
        """Return why CI hasn't passed for this exact version, or None if it has."""
        checks = github(f"/commits/{version}/check-runs?per_page=100")
        status = github(f"/commits/{version}/status")
        runs, short = checks["check_runs"], version[:7]
        if checks["total_count"] > len(runs):
            return f"{short} has more checks than this script can read"
        passed = {run["name"] for run in runs if run["conclusion"] == "success"}
        for run in runs:
            if run["status"] != "completed":
                return f"CI is still running for {short}: {run['name']}"
            replaced = run["conclusion"] == "cancelled" and run["name"] in passed
            if run["conclusion"] not in ("success", "neutral", "skipped") and not replaced:
                return f"CI didn't pass for {short}: {run['name']} ({run['conclusion']})"
        if status["total_count"] and status["state"] != "success":
            return f"CI hasn't passed for {short}: {status['state']}"
        if not passed and not status["total_count"]:
            return f"no CI result for {short}"
        return None

    def review(self, number: str) -> dict:
        """Describe a review: its task name, newest version, state, changed files and so on."""
        if not number.isdecimal():
            raise Refused(f"{number} isn't a PR number")
        pr = github(f"/pulls/{number}")
        return {
            "task": pr["head"]["ref"],
            "version": pr["head"]["sha"],
            "for_main": pr["base"]["ref"] == github("")["default_branch"],
            "state": "merged" if pr["merged"] else pr["state"],
            "merged_at": pr["merged_at"],
            "files": pr["changed_files"],
        }


class ByHand:
    """No service this script can read. COORDINATOR checks, and says what it saw."""

    def refuse(self, *_: str):
        raise Refused(
            "the settings name no review service this script can read",
            "check it yourself, then add --seen with what you saw",
        )

    main = ci_problem = review = refuse


SERVICES = {"github": GitHub, "none": ByHand}

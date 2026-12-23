# Messages

Fill every field from something you checked. Write "unknown" instead of guessing, and drop
lines that don't apply.

## To agents

### Start a TIK stage

```text
<project> | TIK-<n> | Stage <number> | <ROLE>
Read AGENTS.md and docs/tracks/<ROLE>.md, then follow them.

Commit under review: <commit>, CI <result>
Previous stage: ended <time>. Report: <original report, or why there is none>
Merged since the last TIK: <PRs>
Owner's current priority: <goal>
Work in: <workspace and branch, or read-only>
Allowed: <scope>
Not allowed: <excluded actions>
Stop when: <the stage's output is ready, or you have a specific blocker>
Reply with a start receipt first.
```

### Start a TOK track

```text
<project> | TOK-<n> | <TRACK> | Priority <number>
You are on track <TRACK>. Read AGENTS.md and docs/tracks/<TRACK>.md, then follow them.

Approved by: <merged TIK PR>
Start from: main <commit>, CI passed
Goal: <what the user will be able to do>
Requirements: <IDs>
Build: <one result>
Files: <paths you may change>
Depends on: <interface or PR, or none>
Leave out: <deferred work>
Check: <tests, including the failure case>
Publishing: <open one draft PR, under the standing permission or an approval, or stop with a
  tested local change>
Stop when: <the result is tested, or you have a specific blocker>
Reply with a start receipt first.
```

### Refresh a mandate

```text
<project> | <wave> | <ROLE> | Refresh
Finish the command you are running. Then run python scripts/mandate.py <track>, and compare
the card with your work.
Reply with: the card number, your assignment in one sentence, and anything you did outside it.
If your work no longer matches, stop and say so. Otherwise continue.
```

## From agents

### Start receipt

```text
<ROLE> | <wave> | STARTED, QUEUED or BLOCKED
Chat or run: <ID>
Mandate card: <number from scripts/mandate.py>
Starting commit: <commit>
Workspace and branch: <where>
Scope as I understand it: <one sentence>
If not started: <why, and what would start it>
```

### Final report

```text
<ROLE> | <wave> | <tested PR, tested local change, report or blocker>
Mandate card: <number you read last>
What changed: <summary>
Files: <paths>
Branch, commit and PR: <references, or none>
Tests: <passed, failed and skipped>
CI: <result for this exact commit, or not checked>
Deployed: <target, commit and check result, or no>
Not checked: <limits>
Decision needed: <exact question, or none>
Anything done outside the assignment: <none, or details>
```

## To the owner

### `phase_update`

```text
<project> | <TIK or TOK>-<n> | <stage or status>
Moved forward: <one or two sentences>
Running: <track and outcome>
Waiting: <track, reason and what would start it>
Ready for you: <PRs with green CI>
New agents: <track, what it covers and why. Merging the TIK PR approves it.>
Decision needed: <question, or none>
Next: <step, and what it waits for>
```

### `decision_request`

One decision per message.

```text
Decision needed: <one choice>
Why now: <what is blocked, and since when>
I suggest: <option, and why>
Other options: <choices>
Covers exactly: <action, commit, destination and limit>
Doesn't cover: <merge, deploy, spending and so on>
If you don't answer: <what continues, and what stays blocked>
To approve, reply: "<exact words>"
```

Some tools accept an approval only in the agent's own chat. If so, say which chat and give
the exact words to paste there.

### Summary of held messages

Send one after quiet hours, once `scripts/wave.py summary` allows it. Decisions come first.

```text
<project> | While you were away
Decisions needed: <questions still open, or none>
Finished: <what merged or is ready, with its CI result>
Blocked: <track, reason and what would unblock it>
Next: <step, and what it waits for>
```

### `merge_notice`

```text
Merged: <PR and what it does>
Main CI: <passed, failed or still running>
Not yet: <accepted, deployed>
```

### `scorecard`

One line per track, sent on its own. INTEGRATOR prepares it at each TIK.

```text
<TRACK> <met>/<total> requirements (<percent>) | <change since the last scorecard>
Main reviewed: <commit>. Compared with: <commit>
Gaps: <open>. Opened: <by spec> new, <by code> broken. Closed: <by code> fixed, <by spec> changed
Oldest gap: <requirement, and since when>
```

- Take the gap lines from `scripts/spec_gap.py trend`. Pass on any `CHECK` or `NOT CONVERGING` line.

- Count requirements that have evidence, not PRs or hours.
- Give each requirement one accountable track.
- A score can fall when new evidence shows something doesn't work. Say which requirement.
- If the total changes, explain which decision changed it.

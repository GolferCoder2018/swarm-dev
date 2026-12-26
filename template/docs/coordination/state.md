# State and handover

## Two records

| Record | Holds | Where |
| --- | --- | --- |
| Wave record | Findings, decisions and assignments | [Progress files](../progress/README.md), in version control |
| State record | The phase, running agents, approvals and messages sent | The private place named in [settings.toml](settings.toml) |

The state record is live and private. Never put passwords or keys in it. If the two records
disagree, check version control, CI and the agents, then correct the state record.

The default folder, `.coordination/`, is kept out of version control and exists in one clone on one
computer. If your assistant runs somewhere else, or you may switch assistants, use private
storage that both can reach, and set `WAVE_STATE` to the file's path there.

## The state machine

> **Untested.** No real project has used this yet. Try it with something harmless first.

`scripts/wave.py` keeps the state record and allows only these moves:

```mermaid
stateDiagram-v2
  [*] --> IDLE
  IDLE --> TIK: start-tik
  TIK --> REVIEW: tik-ready
  REVIEW --> TIK: reopen
  REVIEW --> TOK: start-tok
  TOK --> IDLE: close
  TIK --> IDLE: close, with a reason
  REVIEW --> IDLE: close, with a reason
```

REVIEW means the TIK PR is waiting for the owner. Each agent has its own states: queued,
starting, running and ended. A handover makes started agents unverified until someone
checks them.

| Step | Refused unless |
| --- | --- |
| `start-tik` | Main's CI passed, and main has changed or you give a reason |
| `start <role>` | It is assigned and queued. In TIK, earlier stages have ended. In TOK, a slot is free. |
| `confirm <role>` | It was started, and you have its run ID. FIDELITY's chat [has never built anything](#separate-reviewer). |
| `refresh <role>` | It is running, and it reported the current mandate card |
| `end <role>` | If it delivered something, it was seen running and [the work is there](#delivered-work) |
| `tik-ready` | Every stage has ended, and the PR is this wave's plan with passing CI |
| `start-tok <tracks>` | The owner merged the TIK PR, main's CI passed, every requirement is measured, none is built while it changes, and every part of the spec has a track |
| `close` | Every agent has ended |
| `use <action>` | The settings allow it, or an unused approval covers exactly that |
| `notice <kind>` | The settings list that message, it wasn't already sent, and it is within contact hours |
| `summary` | Messages are waiting, and it is within contact hours |

A refused step changes nothing and lists the reasons. An accepted one is added to a log.

## Use it

It needs Python 3.11 or later. With GitHub, it also needs [gh](https://cli.github.com) signed in
with read access.

```bash
export WAVE_COORDINATOR="<your name>"
scripts/wave.py init
scripts/wave.py status
```

1. Run a step **before** you do it, such as `start api` before you message the agent.
2. If it is allowed, do it once.
3. When you have seen the agent running, `confirm` it with the card from its receipt.
4. Run `status` whenever you wake up. It shows the next step and what has taken too long.

Add `--dry-run` to check a step without recording it. Use `--help` for every option.

**No GitHub, or no `gh`?** Check merges and CI yourself, and add `--seen "<what you saw>"`. The log
keeps your words, so the owner can tell a checked fact from a reported one. `start-tik` then takes
the newest version from Git or Perforce, or from `--main`. For `--pr`, give your system's name for
the review, such as a branch or changelist.

## Delivered work

> **Untested.** No real project has used this yet. Try it with something harmless first.

An agent's "done" is a claim. When it says it delivered something, `end` looks before recording it:

```bash
scripts/wave.py end api --outcome pr --result 12
```

| Outcome | Refused unless |
| --- | --- |
| `pr` | The PR is open or merged, is for main, changes files, comes from the track's own branch and wasn't merged before the agent started. CI passed on its latest commit. In TIK, the branch is this wave's plan. |
| `change` | This clone has the commit, it isn't on main yet, and it changes files. Git only. |
| `report` | It comes from a TIK stage. The script can't judge a report, so read it. |

The same version can't be delivered twice. If CI is still running, wait and try again. If the work
isn't there, tell the agent what is missing, or end it with `blocker`, `missing` or `stopped`.

Without GitHub, or for a commit in another clone, look yourself and add `--seen "<what you saw>"`.

These checks show that the work exists and passed its tests. They don't show that it is right.
You review it, and FIDELITY measures it at the next TIK.

## Separate reviewer

> **Untested.** No real project has used this yet. Try it with something harmless first.

FIDELITY measures the code, so it shouldn't judge its own work. `confirm fidelity` is refused if a
track built with the same chat or run ID in any wave on record. Stop that agent, run
`retry fidelity`, and start it in a new chat.

This compares the IDs you recorded, so give each chat's real one. It shows that the review ran
somewhere else. It can't show that a different assistant or model did it.

## Mandate cards

> **Untested.** No real project has used this yet. Try it with something harmless first.

`scripts/mandate.py <role>` prints a numbered card with the role's job, files, limits,
assignment and stopping point. The number changes when any of those, or `AGENTS.md`, change on
the main branch.

`status` warns when a running agent hasn't reported a card, has an old one, or read it longer
ago than `refresh_mandate_after_minutes`. After a refresh, record the number it sends back:

```bash
scripts/wave.py refresh api --card <number>
```

## Contact hours

> **Untested.** No real project has used this yet. Try it with something harmless first.

Set them in `[contact]` in the [settings](settings.toml): start, end, time zone, days and
which messages are urgent. The default is any time.

Outside those hours, `notice` prints `held:` and saves the message instead of allowing it.
When the hours start again, `status` says so, and `summary` lists everything held so
COORDINATOR can send one message. Urgent types always go through.

Approved work continues at any hour. A direct reply to the owner isn't a notice, so answer
whenever they write.

## Overrides

Some conditions can be skipped: CI, the TIK merge, the spec checks, the parallel limit and the
separate reviewer. The owner approves each skip, and the script records the reason.

```bash
scripts/wave.py approve override_step --covers "wave 2 start-tok" --words "<exact words>" --source "<where>"
scripts/wave.py start-tok api --override "<why>"
```

The order of the states, one coordinator at a time and owner-only actions can't be skipped.
To turn overrides off, set `override_step` to `"owner"` in the settings.

## What it can't do

- **See agents.** It records what COORDINATOR reports about them, and checks only the work they
  deliver.
- **Prove an approval.** It keeps the owner's words and where they were said, so anyone can
  check them.
- **Control an assistant that doesn't use it.** Protect the main line itself as well. See
  [version control](version-control.md#keep-agents-off-the-main-line).
- **Wake anyone up.** The assistant's schedule does that, using `[checks]` in the settings.
- **Track the small unblocking PR** that INTEGRATOR may open after TOK closes.

## Approvals

Record each approval before anyone uses it: the owner's exact words, where they said it, and
the exact action, commit and destination. Each one works once. A changed action needs a new
approval.

Keep four things separate: the owner agreed, the tool allowed it, it was attempted, and it
was checked.

## Hand over

The outgoing COORDINATOR, or the owner if it is gone:

1. Finishes or stops what it is doing. It starts nothing new.
2. Tells the owner, who names the replacement.
3. Runs `scripts/wave.py hand-over`, or leaves it to the new one.

The new COORDINATOR, before its first step:

1. Reads the owner's latest directions, open approvals and [settings](settings.toml).
2. Reads the [brief](../tracks/COORDINATOR.md), the state record and the latest wave record.
3. Reads the original reports from the current wave, not only summaries.
4. Checks every agent, open PR, main and CI against the record.
5. Tells the owner what it found, what it can't confirm and its next step.
6. Waits for the owner's go-ahead.

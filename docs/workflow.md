# Workflow map

One wave is a TIK followed by a TOK. TIK decides what to build and TOK builds it.

It is a feedback loop. The spec is the desired state, the codebase is the actual state, and each wave
measures the gap and corrects the code. Read [the feedback loop](feedback-loop.md) first. It explains
why the roles and rules below exist.

## Roles

| Role | Phase | Question it answers | Writes | Never does |
| --- | --- | --- | --- | --- |
| **COORDINATOR** | Both | Is the right work moving, and does the human know? | Messages and a private state record | Set priorities, write code, approve |
| **FIDELITY** | TIK, stage 1 | How far is the code from the spec? | Nothing. Returns a report. | Edit, assign, block |
| **RECORDER** | TIK, stage 2 | What has actually merged? | Status text, Done lists, archive | Set priorities, clear gates |
| **SCOPE** | TIK, stage 3 | Does every part of the spec have one right agent? | Agent coverage, ownership map, scopes in briefs, new briefs | Start agents, set priorities, assign work |
| **INTEGRATOR** | TIK, last stage | What should happen next? | Decisions, queues, assignments | Write features, merge |
| **ARCHITECTURE** | TOK | What should a change do, and how will we know? | Requirements | Write code |
| **Feature tracks** | TOK | Does this slice work? | Their own files and tests | Edit another track's files |
| **Human** | Both | Is this right, and is it allowed? | Merges and gate decisions | |

## One wave

| Step | Who | Starts when | Produces |
| --- | --- | --- | --- |
| 1 | FIDELITY | The last TOK is closed and main's CI passed | A measurement of each requirement, and findings with evidence |
| 2 | RECORDER | FIDELITY reports, or says why it can't | Accurate status on the TIK branch |
| 3 | SCOPE | RECORDER hands over the branch | One track for every requirement and architecture section, and any change of scope or new track |
| 4 | INTEGRATOR | SCOPE hands over the branch | A decision on every finding, and assignments |
| 5 | Human | The TIK PR is ready | A merge, which approves any new agent and starts TOK |
| 6 | Up to three tracks | The TIK PR is merged, main's CI passed, and every requirement is measured and has a track | One tested PR each, or a documented blocker |
| 7 | Human | CI is green | Merges |
| 8 | — | Every assigned track has reported | TOK closes |

A missing FIDELITY, RECORDER or SCOPE report doesn't stop the wave. The next stage records
why it is missing and continues.

If a track needs a shared file that planning missed, it stops. After TOK closes, INTEGRATOR
may open one small PR that removes only that block. New priorities wait for the next TIK.

COORDINATOR starts each step and checks that it began and ended. Without one, the human
does that.

## Between the human and the agents

INTEGRATOR decides what happens next. COORDINATOR decides when it may start, and carries
messages both ways. The role has a small fixed core and parts you can swap:

| Part | Fixed or yours to change |
| --- | --- |
| Six core rules: one phase at a time, verify, never widen an approval, never work around a refusal, keep state outside memory, do each step once | Fixed. Changing one needs the human. |
| Authority, contact hours and time zone, checks, parallel limit, stages, reports | Yours, in `docs/coordination/settings.toml` |
| How one assistant starts agents, wakes up and remembers | Swap `docs/coordination/assistant.md`. See [assistants](../assistants/README.md). |
| What branch, push, PR and merge mean | Swap `docs/coordination/version-control.md`. See [version control](../version-control/README.md). |
| Message templates and the state record | Yours to extend |

A small state machine, `scripts/wave.py`, refuses a step that comes too early: IDLE, TIK,
REVIEW, TOK and back to IDLE. On GitHub, it checks merges and CI itself. Elsewhere the coordinator
checks and records what it saw. It also looks up the work an agent says it delivered, and refuses a
reviewer whose chat built any of it. The human can approve an exception, which is logged. See the
[full list of steps](../template/docs/coordination/state.md#the-state-machine).

`scripts/scope.py` shows which parts of the spec no track answers for, and how busy each track is.
It moves duties between tracks and sets up new ones. Whatever one track gains leaves another's scope
in the same step, so two agents never share a job. The human can let agents add tracks to a plan, ask first,
or keep that decision. Nothing starts until the human merges the plan.

Three scripts deal with the most common stalls:

- `scripts/publishing.py` checks that a project is ready, then writes the human's standing
  permission to push track branches and open draft PRs. It goes in `AGENTS.md`, because agents'
  tools may not accept it from the coordinator or from another file.
- `scripts/targets.py` checks the machines in `docs/coordination/targets.toml`, and can write the
  same kind of permission for test machines. Production always needs the human.
- `scripts/mandate.py` prints a numbered card with an agent's job, files, limits and assignment.
  Agents read it at the start, after their chat is condensed and before they publish. The state
  machine warns when a card is missing, old or overdue.

A test checks the settings. Merging, deploying, spending, using real data, changing access
and deleting data can never be set to run without the human. The one exception is deploying to a
test machine, which the human can allow.

## Handoffs live in the repository

Agents share no memory, so anything the next agent needs is a file.

| File | Carries | Edited by |
| --- | --- | --- |
| `AGENTS.md` | Rules every agent follows | INTEGRATOR |
| `docs/tracks/<TRACK>.md` | One agent's scope, queue, gates and done criteria | INTEGRATOR, RECORDER for Done lists |
| `docs/track_ownership.toml` | Which track may edit which files | SCOPE, INTEGRATOR |
| `docs/agent_coverage.md` | Which track answers for each part of the spec | SCOPE |
| `docs/coordination/` | Who talks to the human, what needs approval, message templates | INTEGRATOR, with the human's approval |
| `docs/progress/*.md` | What one PR changed and how it was tested | The track that opened the PR |
| `docs/progress/*-integrator-tik-<n>.md` | One wave's findings, changes to agents, decisions and assignments | RECORDER, SCOPE, then INTEGRATOR |
| `docs/requirements.md` | What the product must do, and how to check it | ARCHITECTURE |
| `docs/spec_gap.md` | How far the code is from each requirement, and the trend | RECORDER from FIDELITY's report, then INTEGRATOR |
| `docs/architecture.md` | How the system fits together | ARCHITECTURE |
| `docs/repository-guide.md` | Setup, layout and project rules | INTEGRATOR |
| `docs/roadmap.md` | Priorities and current status | INTEGRATOR, RECORDER for status |
| `docs/decisions.md` | What the human has approved or deferred | Human, or a track recording a decision |
| `docs/known_gaps.md` | Confirmed problems that are still open | Any track, through INTEGRATOR |

## Gates

A gate is something only the human can clear: spending money, deploying, using
credentials or real user data, changing access, or approving a design decision.

- A gated item stays in its queue with the evidence needed to clear it.
- An assignment, a passing test or a merged PR never clears a gate.
- Agents may work on an independent part of a gated item if that part is assigned.

## Keep these facts separate

"Done" hides problems. Every report states each of these on its own:

**implemented · tested locally · CI passed · merged · accepted · deployed**

## Ownership check

CI finds a PR's track from the name of the progress file it adds:
`docs/progress/YYYY-MM-DD-<track>-<slug>.md`. It then compares every changed file with
the ownership map on the main branch, so a PR can't grant itself files. In Git, each commit gets a
quicker version of the check, which the human can turn down to a warning or off.

| Changed file | Result |
| --- | --- |
| Owned by this track | Pass |
| Owned by another track, including deletes, moves and files this track left to it | Fail |
| Claimed by two tracks | Fail |
| Shared hotspot, or not in the map | Warn. Fail for tracks marked `strict`. |
| No progress file, or files from two tracks | Fail |
| Branch name doesn't start with the track's key | Fail |

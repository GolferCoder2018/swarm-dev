# Workflow map

One wave is a TIK followed by a TOK. TIK decides what to build and TOK builds it.

## Roles

| Role | Phase | Question it answers | Writes | Never does |
| --- | --- | --- | --- | --- |
| **FIDELITY** | TIK, stage 1 | Does merged work match its specs? | Nothing. Returns a report. | Edit, assign, block |
| **RECORDER** | TIK, stage 2 | What has actually merged? | Status text, Done lists, archive | Set priorities, clear gates |
| **INTEGRATOR** | TIK, stage 3 | What should happen next? | Decisions, queues, ownership map | Write features, merge |
| **ARCHITECTURE** | TOK | What should a change do, and how will we know? | Requirements | Write code |
| **Feature tracks** | TOK | Does this slice work? | Their own files and tests | Edit another track's files |
| **Human** | Both | Is this right, and is it allowed? | Merges and gate decisions | |

## One wave

| Step | Who | Starts when | Produces |
| --- | --- | --- | --- |
| 1 | FIDELITY | The last TOK is closed | Findings, each with evidence and a type |
| 2 | RECORDER | FIDELITY reports, or says why it can't | Accurate status on the TIK branch |
| 3 | INTEGRATOR | RECORDER hands over the branch | A decision on every finding, and assignments |
| 4 | Human | The TIK PR is ready | A merge, which starts TOK |
| 5 | Up to three tracks | The TIK PR is merged | One tested PR each, or a documented blocker |
| 6 | Human | CI is green | Merges |
| 7 | — | Every assigned track has reported | TOK closes |

A missing FIDELITY or RECORDER report doesn't stop the wave. The next stage records
why it is missing and continues.

If a track needs a shared file that planning missed, INTEGRATOR may open one small PR
that removes only that block. New priorities wait for the next TIK.

## Handoffs live in the repository

Agents share no memory, so anything the next agent needs is a file.

| File | Carries | Edited by |
| --- | --- | --- |
| `AGENTS.md` | Rules every agent follows | INTEGRATOR |
| `docs/tracks/<TRACK>.md` | One agent's scope, queue, gates and done criteria | INTEGRATOR, RECORDER for Done lists |
| `docs/track_ownership.toml` | Which track may edit which files | INTEGRATOR |
| `docs/progress/*.md` | What one PR changed and how it was tested | The track that opened the PR |
| `docs/progress/*-integrator-tik-<n>.md` | One wave's findings, decisions and assignments | RECORDER, then INTEGRATOR |
| `docs/requirements.md` | What the product must do, and how to check it | ARCHITECTURE |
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
the ownership map on the main branch, so a PR can't grant itself files.

| Changed file | Result |
| --- | --- |
| Owned by this track | Pass |
| Owned by another track, including deletes and moves | Fail |
| Claimed by two tracks | Fail |
| Shared hotspot, or not in the map | Warn. Fail for tracks marked `strict`. |
| No progress file, or files from two tracks | Fail |
| Branch name doesn't start with the track's key | Fail |

# Why the rules exist

Each rule answers a problem that came up, or nearly did, while running several agents
on one codebase.

| Problem | Rule |
| --- | --- |
| Parallel PRs kept conflicting in the same status document. | Each PR adds its own progress file. One role updates shared status. |
| Two agents changed the same module in different ways. | Every file has at most one owner, and CI checks it. |
| The check could be passed by moving a file, editing the map or naming another track. | Moves count as deletes. CI uses the main branch's map and checker, and the branch must match the track. |
| Some files, such as the dependency list, are needed by everyone. | List them as hotspots, each with its own rule. |
| Planning, specs and unblocking crowded out record-keeping, so status fell far behind. | RECORDER has that one job and runs before planning. |
| A finished item still looked unfinished because its progress file had a different name. | Use one slug in the queue, branch and progress file. A merged branch also counts as done. |
| Documents and code drifted apart in ways their authors didn't notice. | FIDELITY uses an agent that didn't build the work. |
| A reviewer with blocking power would become a second decision-maker. | Findings are advisory, but each one needs a recorded decision. |
| Splitting planning into stages could mean more PRs for the human. | RECORDER and INTEGRATOR share one branch and one PR. |
| Planning and building overlapped, so assignments changed mid-flight. | TOK starts only when the TIK PR is merged. |
| Agents stalled on files nobody had assigned. | Each assignment lists the shared and new files it needs. |
| Passing offline tests was read as proof that the live system worked. | Report implemented, tested, merged, accepted and deployed separately. |
| Agents with nothing to do invented work. | No assignment means report idle and stop. |

## Repository structure

| Problem | Rule |
| --- | --- |
| Agent rules filled up with project facts and went stale. | `AGENTS.md` holds rules for any project. The repository guide holds facts about this one. |
| Two agent files with the same text have to be kept in step. | `CLAUDE.md` only points to `AGENTS.md`. |
| Several documents claimed to hold the current status. | Each topic has one owning document. Status lives in the roadmap. |
| The plan grew into a long history that was slow to read. | Keep the roadmap short. Evidence stays in progress files and the archive. |
| Old audits read like a second roadmap. | Reviews are dated snapshots. Accepted findings move to the roadmap. |
| Documents were written and never found again. | CI fails if nothing links to a document. |
| Checks differed between a laptop, the hook and CI. | All three run `scripts/test.sh`. |
| A safeguard can be removed without anyone noticing. | Tests check that the CI steps and hook are still there. |
| Known vulnerabilities built up between releases. | Dependabot proposes updates. A scheduled audit catches new problems. |

## Starting a project

| Problem | Rule |
| --- | --- |
| Templates stay half filled in. | The wizard fills them from one set of answers, and tests fail if a placeholder is missed. |
| An unanswered question gets a made-up answer. | It is recorded as an open question, with the work that waits on it. |
| An agent's guess looks like the owner's decision. | Guesses are recorded as Proposed until the owner approves them. |
| A rollout date starts to override quality. | A target never overrides an acceptance check or a gate. |

## Still open

- Each PR now names the requirement it meets, so the human can catch drift before merging.
  Does that work, or does it become a box to tick?
- Every FIDELITY finding is advisory. Should serious ones, such as a privacy or safety
  problem, go straight to the human?
- Unmapped files only cause warnings. Should they fail once the map is complete?
- Is a separate RECORDER worth a longer TIK? Review it after two waves.
- Does FIDELITY change any decisions? Review it after three waves.
- Is three parallel assignments the right limit? It reflects what one person can
  review, not what agents can produce.

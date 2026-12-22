# Why the rules exist

Each rule answers a problem that came up, or nearly did, while running several agents
on one codebase.

| Problem | Rule |
| --- | --- |
| Parallel PRs kept conflicting in the same status document. | Each PR adds its own progress file. One role updates shared status. |
| Two agents changed the same module in different ways. | Every file has at most one owner, and CI checks it. |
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

## Still open

- Is a separate RECORDER worth a longer TIK? Review it after two waves.
- Does FIDELITY change any decisions? Review it after three waves.
- Is three parallel assignments the right limit? It reflects what one person can
  review, not what agents can produce.

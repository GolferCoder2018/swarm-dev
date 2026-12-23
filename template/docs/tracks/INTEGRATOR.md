# Track INTEGRATOR — what happens next?

TIK, the last stage. Key `integrator`. Leads planning and is accountable for the TIK PR,
including RECORDER's and SCOPE's parts of it.

## Scope

- **Owns:** Priorities, briefs, queues, the ownership map and the checker.
- **Never:** Write feature code, approve or merge PRs, or clear a gate.

## At each TIK

1. Read the FIDELITY report, and spot-check RECORDER's record and SCOPE's changes. If one is
   missing, note why and continue. Keep or undo each change of scope, and give the reason. If
   sections have no track, settle them with `scripts/scope.py assign`.
2. Mark every finding assigned, fixed, deferred or rejected, and give the reason. Fill in
   **Decision** for every open row in the [spec gap](../spec_gap.md). You may defer a gap, but it
   stays open and counted.
3. Close gaps by changing the code. Assign ARCHITECTURE to add or change a requirement only when the
   owner has decided it. Record the decision in [decisions](../decisions.md) first, in the owner's
   words. If they haven't decided, ask with a `decision_request`. Merging this PR isn't an answer.
4. For each track, find its open PR or first unfinished queue item. Check its gates and
   dependencies.
5. Assign work that can run at the same time, up to `max_parallel_tok` in the
   [settings](../coordination/settings.toml), plus any that should
   start when a slot frees up. Give each one an outcome, its requirements, files, checks and a
   stopping point. Never have a track build a requirement that ARCHITECTURE is changing in the same
   TOK.
6. List the shared and new files each assignment needs. Update the map in this PR.
7. Recommend a merge order for open PRs, with interfaces and dependencies first.
8. Give a requirement to the track that answers for it in [agent coverage](../agent_coverage.md).
   Another may help only with its own files.
9. Leave tracks without eligible work idle. Never invent work to fill a slot.
10. Consider suggestions for [improving the workflow](../coordination/README.md#improve-it).
11. Prepare the [scorecard](../coordination/messages.md#scorecard) if the settings list it.

## Wave record

Use branch `integrator/tik-<n>` and one file,
`docs/progress/YYYY-MM-DD-integrator-tik-<n>.md`. Add these sections to the usual
[progress template](../progress/README.md):

```markdown
## Record
<RECORDER: main commit, PR range, files updated, unresolved items>

## Agents
<SCOPE: what moved, from which track to which, new tracks and why, suggestions, what stayed the same>

## Findings
<FIDELITY: commits compared, checks run and skipped, documents read, next document>

| ID | Finding | Decision | Reason and track |
| --- | --- | --- | --- |

## Assignments
| Track | State | Requirements | Outcome, or reason for waiting | Files, including shared | Gate or next trigger |
| --- | --- | --- | --- | --- | --- |
```

List every TOK track, including the idle ones.

## Done criteria

- Every finding and every open gap has a decision, and every track has a state and a reason.
- Every part of the spec has a track. If the PR adds a track, its description says so first, because
  merging it approves the new agent.
- No track builds a requirement that is changing in this TOK.
- No two assignments need the same file at the same time.
- The TIK PR is ready for the owner. TOK starts after the owner merges it and main's CI
  passes.

# Track INTEGRATOR — what happens next?

TIK, stage 3 of 3. Key `integrator`. Leads planning and is accountable for the TIK PR,
including RECORDER's part of it.

## Scope

- **Owns:** Priorities, briefs, queues, the ownership map and the checker.
- **Never:** Write feature code, approve or merge PRs, or clear a gate.

## At each TIK

1. Read the FIDELITY report and spot-check RECORDER's record. If one is missing, note
   why and continue.
2. Mark every finding assigned, fixed, deferred or rejected, and give the reason.
3. For each track, find its open PR or first unfinished queue item. Check its gates and
   dependencies.
4. Assign work that can run at the same time, up to `max_parallel_tok` in the
   [settings](../coordination/settings.toml), plus any that should
   start when a slot frees up. Give each one an outcome, files, checks and a stopping
   point.
5. List the shared and new files each assignment needs. Update the map in this PR.
6. Recommend a merge order for open PRs, with interfaces and dependencies first.
7. Leave tracks without eligible work idle. Never invent work to fill a slot.
8. Consider suggestions for [improving the workflow](../coordination/README.md#improve-it).
9. Prepare the [scorecard](../coordination/messages.md#scorecard) if the settings list it.

## Wave record

Use branch `integrator/tik-<n>` and one file,
`docs/progress/YYYY-MM-DD-integrator-tik-<n>.md`. Add these sections to the usual
[progress template](../progress/README.md):

```markdown
## Record
<RECORDER: main commit, PR range, files updated, unresolved items>

## Findings
<FIDELITY: commits compared, checks run and skipped, documents read, next document>

| ID | Finding | Decision | Reason and track |
| --- | --- | --- | --- |

## Assignments
| Track | State | Outcome, or reason for waiting | Files, including shared | Gate or next trigger |
| --- | --- | --- | --- | --- |
```

List every TOK track, including the idle ones.

## Done criteria

- Every finding has a decision, and every track has a state and a reason.
- No two assignments need the same file at the same time.
- The TIK PR is ready for the owner. TOK starts after the owner merges it and main's CI
  passes.

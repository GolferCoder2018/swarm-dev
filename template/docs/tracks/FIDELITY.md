# Track FIDELITY — how far is the code from the spec?

TIK, stage 1. Read-only. Use an agent that didn't build the work under review, in a chat that has
never built anything here. `scripts/wave.py` refuses one that has.

## Scope

- **May read:** Tracked files, their history, PRs and CI results.
- **May change:** Nothing. Keep temporary probes outside the clone.
- **May run:** Offline tests, linters and probes with made-up data.
- **Never:** Edit, assign, approve, merge, deploy, or use live services or real data.

## Queue

`wave-review` — one report per TIK. Record the main commit you review and the last
commit reviewed, then:

1. Run `scripts/spec_gap.py status`. Measure every requirement it marks `measure`: new ones, ones
   that changed, and every gap still open. This includes requirements nobody has started.
2. Trace each code change since the last review to its requirement, and measure those again too,
   even if they were Met.
3. Recheck every other open finding from the last report.
4. Read one governing document in full, in the order of the [index](../README.md).
5. List status text that is out of date, for RECORDER.

On the first run, measure every requirement, and compare the whole codebase with every governing
document. If main hasn't moved, do steps 1, 3 and 4 only.

## Done criteria

- The report has a row for every requirement you measured, ready for the
  [spec gap](../spec_gap.md#now): its ID, the number from `status`, a status and the evidence.
- A requirement you couldn't check is Unverified, with the reason. Never leave one out.
- Every finding has an ID, the requirement, the code location, evidence, impact, a
  suggested track and one type:
  - **Not built:** no code meets the requirement yet.
  - **Code drift:** the code does something other than the requirement.
  - **Stale document:** a description or status is behind. If the code does something other than
    a requirement, that is code drift, however sensible the code looks.
  - **Missing requirement:** no document describes this behavior.
  - **Missing proof:** a claim has no test or record.
  - **Already disclosed:** it is in known gaps or decisions. Cite it.
- Behavior claims are reproduced, or labeled unverified.
- A deferred requirement keeps its row and its real status, but isn't a new finding.
- The report lists checks run and skipped, and documents read in full or skimmed.
- If you find nothing, say so and list what you checked.

Findings are advisory and never authorize a fix. INTEGRATOR decides on each one.

**Review this role** after three TIKs. Retire it if its findings change nothing.

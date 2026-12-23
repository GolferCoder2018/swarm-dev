# Track FIDELITY — does the code match its specs?

TIK, stage 1 of 3. Read-only. Use an agent that didn't build the work under review.

## Scope

- **May read:** Tracked files, their history, PRs and CI results.
- **May change:** Nothing. Keep temporary probes outside the clone.
- **May run:** Offline tests, linters and probes with made-up data.
- **Never:** Edit, assign, approve, merge, deploy, or use live services or real data.

## Queue

`wave-review` — one report per TIK. Record the main commit you review and the last
commit reviewed, then:

1. Trace each change since the last review to its requirement.
2. Check the reverse: requirements marked done that the code doesn't meet.
3. Recheck every open finding from the last report.
4. Read one governing document in full, in the order of the [index](../README.md).
5. List status text that is out of date, for RECORDER.

On the first run, compare the whole codebase with every governing document. If main
hasn't moved, do steps 3 and 4 only.

## Done criteria

- Every finding has an ID, the requirement, the code location, evidence, impact, a
  suggested track and one type:
  - **Code drift:** the code does something other than the requirement.
  - **Stale document:** the code is right and the document is behind.
  - **Missing requirement:** no document describes this behavior.
  - **Missing proof:** a claim has no test or record.
  - **Already disclosed:** it is in known gaps or decisions. Cite it.
- Behavior claims are reproduced, or labeled unverified.
- Documented deferrals are not reported as drift.
- The report lists checks run and skipped, and documents read in full or skimmed.
- If you find nothing, say so and list what you checked.

Findings are advisory and never authorize a fix. INTEGRATOR decides on each one.

**Review this role** after three TIKs. Retire it if its findings change nothing.

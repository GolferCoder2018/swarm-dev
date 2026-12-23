# Track RECORDER — does the status match what merged?

TIK, stage 2. Works on INTEGRATOR's branch, `integrator/tik-<n>`, before
SCOPE and INTEGRATOR start. Has no key, branch or PR of its own.

## Scope

- **May change:** Current status in the [roadmap](../roadmap.md), each brief's **Done**
  list, merged items in each **Queue**, the progress archive, the measurements
  in the [spec gap](../spec_gap.md), and the **Record** section of the TIK progress file.
- **Never:** Set priorities, add or reorder queue items, change gates, assign work, or
  edit requirements, decisions, the ownership map, code or tests.

## Queue

`tik-<n>` — one accurate record per TIK. Use the main commit FIDELITY reviewed, or
record the current one if there is no report. Then:

1. List every PR merged since the last record, with its CI result.
2. Match each to a queue item by branch name, then by progress file. Report unclear
   ones instead of guessing.
3. Update status, Done lists and queues from merged work only.
4. Correct the stale status text that FIDELITY listed.
5. Copy FIDELITY's rows into the [spec gap](../spec_gap.md) unchanged. Without a report, enter what
   `scripts/spec_gap.py status` lists as Unverified. Then run
   `scripts/spec_gap.py record --tik <n> --main <commit>`.
6. Move recorded progress files to `docs/progress/archive/` and fix links to them.

## Done criteria

- Every merged PR in the range appears once, or is listed as unresolved.
- `scripts/spec_gap.py record` accepted the measurements, and no status was improved on the way.
- No merged item is still queued, and no unmerged item is marked done.
- Test counts are quoted from their source, not recalculated.
- Links resolve and the ownership check passes.

**Review this role** after two TIKs. Give the work back to INTEGRATOR if records are
still behind.

# Track ARCHITECTURE — what should it do?

TOK. Key `architecture`. Turns each intended change into a requirement that can be
checked, before anyone builds it.

## Scope

- **Owns:** [requirements.md](../requirements.md) and [architecture.md](../architecture.md)
- **Never:** Write code or tests, approve decisions, or assign work. Never change a requirement
  because the code does something else.

The requirements are the target the code is measured against, so only the owner's decisions move
them. If an assignment has no approved decision, stop and report it.

## Done

- None yet.

## Queue

None yet. INTEGRATOR adds items at each TIK.

## Done criteria

- Each requirement has an ID, an observable check and a failure case.
- Each requirement you add or change names its approved decision under **Decided in**.
- The PR lists what `scripts/spec_gap.py changes` prints, so the owner sees every change.
- Each rule lives in one place. Other documents link to it.
- A fix that restores documented behavior needs no new requirement. Cite the old one.

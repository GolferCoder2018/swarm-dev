# Workstreams

How several agents work on this project at once. Work moves in waves. TIK plans in
series, then TOK builds in parallel. [COORDINATOR](tracks/COORDINATOR.md) moves it from one
step to the next and keeps the owner informed.

## The feedback loop

> **Untested.** No real project has used this yet. Try it with something harmless first.

The spec is the target, and the code is what gets corrected. Each wave measures the gap between them
and works to close it.

| Loop | Target | Measured by | Corrected by | How often |
| --- | --- | --- | --- | --- |
| Inner | [Requirements](requirements.md) | FIDELITY, in the [spec gap](spec_gap.md) | INTEGRATOR assigns, and tracks change the code | Every wave |
| Outer | [North Star](../README.md#north-star) | The owner, from the product and the scorecard | The owner decides, and ARCHITECTURE changes the requirements | When the owner decides |

- **Fix the code, not the target.** Changing a requirement to match the code hides a gap. It needs
  the owner's decision.
- **Hold the target still.** No track builds a requirement that ARCHITECTURE is changing in the same
  TOK. A new or changed requirement is measured at the next TIK, so a one-wave delay is normal.
- **Check that gaps shrink.** `scripts/spec_gap.py trend` warns if they don't.

## TIK and TOK waves

**1. TIK runs three stages in series.** A stage starts when the one before it delivers
its output or reports why it can't. In that case the next stage notes the reason and
continues.

| Stage | Role | Output |
| --- | --- | --- |
| 1 | [FIDELITY](tracks/FIDELITY.md) | Read-only report: a measurement of each requirement, and findings |
| 2 | [RECORDER](tracks/RECORDER.md) | Accurate status on the TIK branch |
| 3 | [INTEGRATOR](tracks/INTEGRATOR.md) | Decisions and assignments on the same branch |

All three use the same main commit. Later merges wait for the next TIK. The result is
one PR.

**2. TOK runs assigned tracks in parallel.** It starts when the owner has merged the TIK PR,
main's CI has passed, every TIK agent has ended and every requirement has a current measurement. The
[settings](coordination/settings.toml) limit how many run at once. A slot is free when its
agent ends, even if CI is still running. Fill it from the assignments already in the wave
record.

If a track needs a shared file that TIK missed, it stops and reports it. The others finish.
After TOK closes, INTEGRATOR may open one small PR that only removes that block. It can't
change priorities or add assignments.

**3. TOK closes** when every assigned track's agent has ended with a tested PR, a tested
local branch if it wasn't asked to publish, or a blocker with evidence.

Start another TIK only when something has changed: a merge, a review, a CI result or an
owner decision. Neither phase gives permission to merge, deploy or spend.

## Working rules

- One track per agent, one open PR per track, one slice per PR.
- Branch from the latest main as `<track>/<slug>`. Title the PR `[TRACK] <outcome>`.
- Before opening the PR, rebase on main and rerun the checks. Afterwards, merge main
  into the branch instead of rebasing.
- When another track needs your interface, land the interface and a fake first.

## Shared hotspots

| File | Rule |
| --- | --- |
| `docs/decisions.md`, `docs/known_gaps.md` | Edit only the entries your track is responsible for. |
| `scripts/test.sh`, `.env.example` | Add lines for your own track. Never remove another track's checks. |
| Dependency files | One dependency change per PR, opened by the track that needs it. |

INTEGRATOR handles hotspots for tracks marked `strict` in the
[ownership map](track_ownership.toml).

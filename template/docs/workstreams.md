# Workstreams

How several agents work on this project at once. Work moves in waves. TIK plans in
series, then TOK builds in parallel. [COORDINATOR](tracks/COORDINATOR.md) moves it from one
step to the next and keeps the owner informed.

## TIK and TOK waves

**1. TIK runs three stages in series.** A stage starts when the one before it delivers
its output or reports why it can't. In that case the next stage notes the reason and
continues.

| Stage | Role | Output |
| --- | --- | --- |
| 1 | [FIDELITY](tracks/FIDELITY.md) | Read-only findings report |
| 2 | [RECORDER](tracks/RECORDER.md) | Accurate status on the TIK branch |
| 3 | [INTEGRATOR](tracks/INTEGRATOR.md) | Decisions and assignments on the same branch |

All three use the same main commit. Later merges wait for the next TIK. The result is
one PR.

**2. TOK runs assigned tracks in parallel.** It starts when the owner has merged the TIK PR,
main's CI has passed and every TIK agent has ended. The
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

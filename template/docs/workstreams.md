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

## Managing agent scope

> **Untested.** No real project has used this yet. Try it with something harmless first.

A gap closes only if some track can close it, and two agents with one job get in each other's way. At
each TIK, [SCOPE](tracks/SCOPE.md) checks that exactly one track answers for every requirement and
every section of the architecture. It moves duties between tracks, or adds a track when none fits.

- **Coverage is recorded** in [agent coverage](agent_coverage.md). A new or changed section is looked
  at again. TOK is refused until every section has a track.
- **A split shrinks the first agent.** What the new agent takes leaves the old one's files, sections
  and brief in the same change. `scripts/scope.py` refuses a change that would leave an overlap, and
  CI stops the old agent from editing those files.
- **A new agent is part of the plan.** It exists once the owner merges the TIK PR, and COORDINATOR
  starts it when INTEGRATOR gives it work.
- **Agents are added slowly.** At most `max_new_tracks` in one TIK, each with evidence and a review
  after three waves. More agents don't help when the owner's reviews are the limit.

To leave this out, remove `"scope"` from `tik` in the [settings](coordination/settings.toml).

## TIK and TOK waves

**1. TIK runs four stages in series.** A stage starts when the one before it delivers
its output or reports why it can't. In that case the next stage notes the reason and
continues.

| Stage | Role | Output |
| --- | --- | --- |
| 1 | [FIDELITY](tracks/FIDELITY.md) | Read-only report: a measurement of each requirement, and findings |
| 2 | [RECORDER](tracks/RECORDER.md) | Accurate status on the TIK branch |
| 3 | [SCOPE](tracks/SCOPE.md) | One track for every part of the spec, and any change of scope or new track, on the same branch |
| 4 | [INTEGRATOR](tracks/INTEGRATOR.md) | Decisions and assignments on the same branch |

All four use the same main commit. Later merges wait for the next TIK. The result is
one PR.

**2. TOK runs assigned tracks in parallel.** It starts when the owner has merged the TIK PR,
main's CI has passed, every TIK agent has ended, every requirement has a current measurement and
every part of the spec has a track. The [settings](coordination/settings.toml) limit how many run at once. A slot is free when its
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

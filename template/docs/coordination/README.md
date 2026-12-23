# Coordination

How the owner, COORDINATOR and the other agents work together. It is made of parts, so you
can change one without rewriting the rest.

```text
Owner  <->  COORDINATOR  <->  agents
             checks GitHub and CI, keeps the state record
```

## Parts

| Part | File | Change it when |
| --- | --- | --- |
| Core rules and steps | [COORDINATOR brief](../tracks/COORDINATOR.md) | Rarely. These keep the owner in charge. |
| The owner's choices | [settings.toml](settings.toml) | You want more or less autonomy, contact or parallel work |
| Assistant | [assistant.md](assistant.md) | You switch to another assistant |
| Messages | [messages.md](messages.md) | A report is missing something, or says too much |
| Steps, state and handover | [state.md](state.md), `scripts/wave.py` | You add a step or a condition, or move the record |
| Phases | [workstreams.md](../workstreams.md) | You add, remove or reorder a stage |

## Extend it

- **Switch assistants:** follow the [handover](state.md#hand-over), then replace
  `assistant.md`. No other file should need to change.
- **Add a TIK stage:** write its brief, add it to the [roster](../tracks/README.md) and
  `workstreams.md`, and put it in `tik` in the settings.
- **Add a track:** use the [track template](../tracks/TRACK_TEMPLATE.md).
- **Add a report:** add a template to `messages.md`, and its name to `send` in the settings.
- **Add an approval type:** add a line to `[authority]` in the settings.
- **Add a step or condition:** edit `MOVES` or the step's function in `scripts/wave.py`, add a
  test for the refusal, and update the table in `state.md`.
- **Work without an assistant:** set `assistant` to `"none"`. The owner follows the brief.

## Improve it

Anyone can suggest a change, including an agent. COORDINATOR collects suggestions, and
INTEGRATOR considers them at the next TIK.

1. State the problem, with an example from a real wave.
2. Change one part at a time.
3. Record it in [decisions](../decisions.md) with what you expect and when to review it.
4. At the review, keep it, change it or undo it.

The owner approves changes to the core rules, `[authority]` and `scripts/wave.py`.

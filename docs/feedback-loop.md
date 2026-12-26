# The feedback loop

This is the idea the whole workflow rests on. The other documents say who does what. This one says
why the parts fit together, and what to protect when you change them.

**The spec is the desired state, and the codebase is the actual state.** Each wave measures the
difference and changes the code to make it smaller. That is a negative feedback control system.

```mermaid
flowchart TD
  H["You<br/>North Star and decisions"] -- "a decision" --> A["ARCHITECTURE<br/>writes the requirement"]
  A --> S(["Spec: desired state"])
  S -- "+ desired" --> F{{"FIDELITY<br/>measures the gap"}}
  F -- "gap" --> I["INTEGRATOR<br/>assigns the fixes"]
  I --> T["Tracks<br/>change the code"]
  T --> C(["Codebase: actual state"])
  C -- "− actual" --> F
  C -. "Is this what I wanted?" .-> H
```

## What each part is

| Control system | Here | Kept in |
| --- | --- | --- |
| Setpoint | The requirements | `docs/requirements.md` |
| Output | The code on the main line | The repository |
| Sensor | FIDELITY's checks and evidence | Its report |
| Error | The gap for each requirement | `docs/spec_gap.md` |
| Controller | INTEGRATOR, which decides what to correct first | The wave record |
| Actuator | The tracks, once you merge their work | Pull requests |
| Choosing the actuators | SCOPE, which keeps one track responsible for each part of the spec, without overlap | `docs/agent_coverage.md` |
| Sampling period | One wave | `scripts/wave.py` |
| Disturbances | Dependency updates, outside services, urgent fixes | They show up as gaps opened by code |

COORDINATOR isn't in the signal path. It keeps the loop running on time.

## Two loops

| Loop | Moves | Toward | Runs |
| --- | --- | --- | --- |
| Inner | The code | The spec | Every wave, by agents |
| Outer | The spec | What you want | When you decide |

The inner loop can't tell you that the spec is wrong. It will build the wrong thing accurately. Only
you can close the outer loop, by using the product and comparing it with your North Star.

ARCHITECTURE runs during TOK, but it belongs to the outer loop. It changes the target, not the
code. Its change is measured at the next TIK and built in the TOK after that. The delay is normal.

## Four rules that keep it working

1. **Measure everything.** Every requirement has a current status, including those nobody has
   started. TOK is refused until it does.
2. **Correct the code, not the target.** A requirement changes only by your decision. Changing it to
   match the code makes the gap look closed while nothing improves.
3. **Hold the target still during TOK.** No track builds a requirement that ARCHITECTURE is changing.
   The start of TOK is refused if one would.
4. **Check that the gap shrinks.** Merged work isn't progress by itself. The trend shows what opened
   and closed each gap, and warns when gaps stop shrinking.

`scripts/wave.py` does the refusing. You can approve an exception, and it is logged.

## How a loop fails

| Failure | What it looks like here | What guards against it |
| --- | --- | --- |
| Blind sensor | A requirement nobody checks | A row for every requirement. Unverified counts as open. |
| Biased sensor | The builder judges its own work | FIDELITY uses an agent that didn't build it, in a separate chat, and gives evidence |
| Broken feedback | A wave starts without a measurement | `start-tok` is refused |
| Reversed sign | The spec is edited to fit the code | Decisions, and gaps closed by spec are listed apart |
| Moving setpoint | A track builds what is being rewritten | `start-tok` is refused |
| False feedback | An agent says its work is done, and it isn't | The PR or commit is looked up before it is recorded |
| Missing actuator | A requirement no track is responsible for, so its gap never closes | A track for every section. `start-tok` is refused. |
| Two actuators on one gap | Two agents change the same thing in different ways | One track per section and file. A split shrinks the first scope. |
| Restless structure | Agents are added and moved every wave, so none settles | One new track per TIK, evidence from two waves, and a review after three |
| Delay | A fix is assigned again because its PR isn't merged yet | INTEGRATOR looks for the track's open PR first |
| Too much gain | More parallel work than you can review, and conflicts | `max_parallel_tok`, and one owner per file |
| Lasting error | A deferred gap that everyone forgets | It stays counted, and the oldest is always shown |

## Where the comparison stops

- **The gap isn't one number.** Requirements differ in size and importance. Read which ones are open,
  not only how many.
- **The sensor uses judgment.** An agent can be wrong about whether code meets a requirement. The
  scripts check that the measurement is complete and current, not that it is right.
- **Unwritten needs are invisible.** FIDELITY can report behavior that no document describes, but not
  something you wanted and never wrote down.

## Before you change the workflow

Any part can be swapped. Check that the answers to these stay yes:

1. Is every requirement still measured against the code at every wave?
2. Does the measurement still reach whoever decides the next work?
3. Can the target still move only by the owner's decision?
4. Would you notice if gaps stopped shrinking?

The same goes for who does the work: can some track close every gap?

For example, a shorter TIK for urgent fixes may skip record-keeping. It shouldn't skip the next
measurement.

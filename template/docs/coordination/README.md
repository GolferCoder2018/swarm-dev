# Coordination

How the owner, COORDINATOR and the other agents work together. It is made of parts, so you
can change one without rewriting the rest.

```text
Owner  <->  COORDINATOR  <->  agents
             checks version control and CI, keeps the state record
```

## Parts

| Part | File | Change it when |
| --- | --- | --- |
| Core rules and steps | [COORDINATOR brief](../tracks/COORDINATOR.md) | Rarely. These keep the owner in charge. |
| The owner's choices | [settings.toml](settings.toml) | You want more or less autonomy, contact or parallel work |
| Assistant | [assistant.md](assistant.md) | You switch to another assistant |
| Messages | [messages.md](messages.md) | A report is missing something, or says too much |
| Steps, state and handover | [state.md](state.md), `scripts/wave.py` | You add a step or a condition, or move the record |
| Standing permission to publish | [AGENTS.md](../../AGENTS.md#standing-permission-to-publish), `scripts/publishing.py` | Agents keep waiting to push, or shouldn't any more |
| What stops an unapproved merge | `[main_protection]` in the settings, `scripts/publishing.py protection` | You upgrade GitHub, or give agents their own account |
| Version control | [version-control.md](version-control.md), `[version_control]` in the settings | You move to another system or host |
| Machines it runs on | [targets.toml](targets.toml), `scripts/targets.py` | You add a machine, or change how to deploy to one |
| Mandate cards | `scripts/mandate.py`, [state.md](state.md#mandate-cards) | Agents forget something the card should say |
| Each track's scope, and adding tracks | [agent_coverage.md](../agent_coverage.md), `scripts/scope.py`, `[agents]` in the settings | A document should be covered too, or tracks are added too easily or too slowly |
| Out-of-scope commits | `[commits]` in the settings, `.githooks/pre-commit` | The check stops work it shouldn't, or agents ignore the warning |
| Phases | [workstreams.md](../workstreams.md) | You add, remove or reorder a stage |

## Extend it

- **Switch assistants:** follow the [handover](state.md#hand-over), then replace
  `assistant.md`. No other file should need to change.
- **Add a TIK stage:** write its brief, add it to the [roster](../tracks/README.md) and
  `workstreams.md`, and put it in `tik` in the settings.
- **Add a track:** [SCOPE](../tracks/SCOPE.md#add-a-track) does it at a TIK. To do it yourself, use
  the [track template](../tracks/TRACK_TEMPLATE.md).
- **Add a report:** add a template to `messages.md`, and its name to `send` in the settings.
- **Add an approval type:** add a line to `[authority]` in the settings.
- **Add a step or condition:** edit `MOVES` or the step's function in `scripts/wave.py`, add a
  test for the refusal, and update the table in `state.md`.
- **Work without an assistant:** set `assistant` to `"none"`. The owner follows the brief.

## Standing permission to publish

> **Untested.** No real project has used this yet. Try it with something harmless first.

Without it, agents wait for the owner before each push and each PR. With it, they may push
branches named after their own track and open draft PRs. Everything else still needs approval.

```bash
scripts/publishing.py check
scripts/publishing.py allow
```

- It works only with GitHub. With another system, the owner approves each push.
- `check` needs a GitHub repository the owner administers, a signed-in `gh`, and real tracks. It
  warns if the repository is public.
- If `blocked_by` is `"host"`, it also needs
  [main to be protected](version-control.md#keep-agents-off-the-main-line). Otherwise that is a
  warning.
- `allow` writes the permission to `AGENTS.md` and the settings. Some tools accept it only from
  there or from the owner's own message, not from COORDINATOR or a track brief.
- `ask` takes it away again.
- Only the owner decides to run `allow`, then reads the change and merges it.

It can't make a tool accept the permission. If one still refuses, the owner approves in that
agent's chat.

## Where it runs

> **Untested.** No real project has used this yet. Try it with something harmless first.

The basic setup is a shared repository every agent can reach, and at least one machine to
deploy to: this computer, a VM, a server or a hosting service. Describe each machine in
[targets.toml](targets.toml), then run:

```bash
scripts/targets.py check
```

- Give each agent's computer its own SSH access to a VM, under the same host name in
  `~/.ssh/config`. Use a key that works only for that machine, and keep it out of version control.
- Running the project in your own clone to test it isn't a deployment.
- One agent deploys to a machine at a time. COORDINATOR names it in the assignment.
- `scripts/targets.py allow` lets agents deploy to test machines without asking each time. Like
  the permission to publish, only the owner decides that, and `ask` takes it away. After any
  change to `targets.toml`, the owner runs it again.
- **Production always needs the owner.** No setting changes that.

## Improve it

Anyone can suggest a change, including an agent. COORDINATOR collects suggestions, and
INTEGRATOR considers them at the next TIK.

1. State the problem, with an example from a real wave.
2. Change one part at a time, and keep the
   [feedback loop](../workstreams.md#the-feedback-loop) whole. Every requirement is still measured
   each wave, the result still reaches INTEGRATOR, only the owner moves the target, and someone
   would notice if gaps stopped shrinking.
3. Record it in [decisions](../decisions.md) with what you expect and when to review it.
4. At the review, keep it, change it or undo it.

The owner approves changes to the core rules, `[authority]`, `scripts/wave.py`,
`scripts/spec_gap.py`, `scripts/scope.py` and the standing permission.

# State and handover

## Two records

| Record | Holds | Where |
| --- | --- | --- |
| Wave record | Findings, decisions and assignments | [Progress files](../progress/README.md), in Git |
| State record | The phase, running agents, approvals and messages sent | The private place named in [settings.toml](settings.toml) |

The state record is live and private. Copy [state.example.toml](state.example.toml) to
start it. Never put passwords or keys in it. If the two records disagree, check Git, CI and
the agents, then fix the state record.

The default folder, `.coordination/`, is ignored by Git and exists only on one computer. If
your assistant runs somewhere else, or you may switch assistants, use private storage that
both can reach.

## Approvals

Record each approval before anyone uses it: the owner's exact words, where and when they
were given, the action, commit and destination, and any limits. Mark it `used` afterwards.
A used or changed approval needs a new one.

Keep four things separate: the owner agreed, the tool allowed it, it was attempted, and it
was checked.

## Hand over

The outgoing COORDINATOR, or the owner if it is gone:

1. Finishes or stops what it is doing. It starts nothing new.
2. Updates the state record and marks anything it can't confirm as unverified.
3. Tells the owner, who names the replacement.

The new COORDINATOR, before its first action:

1. Reads the owner's latest directions, open approvals and [settings](settings.toml).
2. Reads the [brief](../tracks/COORDINATOR.md), the state record and the latest wave record.
3. Reads the original reports from the current wave, not only summaries.
4. Checks every agent, open PR, main and CI against the record.
5. Tells the owner what it found, what it can't confirm and its next step.
6. Waits for the owner's go-ahead.

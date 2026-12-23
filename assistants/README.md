# Assistants

COORDINATOR is the agent between the owner and everyone else. Its
[brief](../template/docs/tracks/COORDINATOR.md) is the same for every assistant. Each page
here covers only what differs: how one assistant starts agents, wakes up, remembers and asks
for approval.

| Assistant | State |
| --- | --- |
| [DOT](dot.md) | Tested |
| [Grok Bot](grok-bot.md) | Untested |
| [OpenClaw](openclaw.md), formerly Clawdbot | Untested |

[Tested](../docs/features.md) means it did its job on a real project.

## Use one

Name it in the [wizard](../wizard/README.md), which copies its page into your project as
`docs/coordination/assistant.md`. In an existing project, copy the page there yourself. Then
run the page's trial before you give it real work, and send it this:

```text
You are COORDINATOR for <repository>. Read AGENTS.md, docs/tracks/COORDINATOR.md and
everything in docs/coordination/. Check the current state of the repository and its
agents, and run scripts/wave.py status if a state record exists. Don't start, stop or
message any agent yet. Tell me the current phase, what is
running or waiting, what you can't confirm, any decision you need from me, and the first
step you suggest. Then wait for my go-ahead.
```

## Add one

1. Copy the [blank page](../template/docs/coordination/assistant.md) to
   `assistants/<name>.md`, in lowercase with hyphens. The wizard finds it by that name.
2. Fill it in from the assistant's own documentation, with links and the date you checked.
   Write "Not confirmed" instead of guessing.
3. Add it to the table above.
4. Add it to the [feature list](../docs/features.md) as Untested, with the same label on its page.
   After real use, change its state and say what you saw.

If an assistant needs a change to the core rules to fit, treat that as a problem to discuss,
not a setting.

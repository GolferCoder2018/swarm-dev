# Assistant: OpenClaw

An open-source assistant you run yourself. It was called Clawdbot, then Moltbot.

**Untested.** No real project has used it with this workflow. This page comes from OpenClaw's documentation,
checked on 2026-12-22. Run the trial below, and correct what differs.

| It must be able to | How this assistant does it | Limits |
| --- | --- | --- |
| Talk with the owner and keep the messages | Chat apps such as Slack, Discord or Telegram | Limit who can message it. |
| Start and continue agents, and get an ID back | `sessions_spawn` returns a run ID and a session key. `sessions_send` continues a session. | Starting agents needs permission in its tool settings. |
| Tell whether an agent is running or has ended | Results are sent back when an agent ends. Finished results survive a restart. | An agent interrupted by a restart has to be resumed or started again. |
| Read branches, PRs, merges and CI | Not confirmed. The GitHub command line is one option. | Use a token that can only read, unless it needs more. |
| Keep the state record between sessions | Files in its workspace. It remembers only what is saved to disk. | Name the state record in its `MEMORY.md`, so it's read at the start. |
| Wake up on a schedule or an event | Built-in scheduled jobs and webhooks | Its Gateway must be running at that time. |
| Ask for approval, and be stopped without it | Command approvals and allowlists. The stricter policy wins. Requests can go to chat. | These cover commands. Limit its accounts for everything else. |
| Reach the workspace the agents use | The computer it runs on. It can give each agent its own Git worktree. | It can reach whatever that computer's account can. Use a separate account. |

**Sources:** [Sub-agents](https://docs.openclaw.ai/tools/subagents),
[Memory](https://docs.openclaw.ai/concepts/memory),
[Command approvals](https://docs.openclaw.ai/tools/exec-approvals),
[Scheduled jobs](https://docs.openclaw.ai/automation/cron-jobs)

## Before real work

Try these with a test project and no real access:

- [ ] Start one agent, get a receipt and see it end.
- [ ] Refuse to start TOK before the TIK PR is merged.
- [ ] Ask for a decision, get no answer, and wait.
- [ ] Stop when an action is refused, and ask for the exact approval.
- [ ] Restart it mid-wave. It continues without repeating a step.
- [ ] Hand over to someone else using only the state record.

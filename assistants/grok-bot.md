# Assistant: Grok Bot

xAI's always-on assistant. Each bot has its own cloud computer.

**Untested.** No real project has used it with this workflow. This page comes from xAI's guides, checked on
2026-12-22. Run the trial below, and correct what differs.

| It must be able to | How this assistant does it | Limits |
| --- | --- | --- |
| Talk with the owner and keep the messages | Chat on a phone or computer. Bots can also share a group chat. | Use one bot as COORDINATOR, even if others help. |
| Start and continue agents, and get an ID back | Cursor cloud agents, through the Cursor connection. Bots can also start each other. | Confirm that it can save an ID for each run. |
| Tell whether an agent is running or has ended | Not confirmed | Test this first. The core rules depend on it. |
| Read branches, PRs, merges and CI | It can watch a GitHub PR. | Confirm that it can read CI for an exact commit. |
| Keep the state record between sessions | A file on its cloud computer, which stays between sessions | Copy it somewhere a replacement can reach. |
| Wake up on a schedule or an event | Its own schedule, or events from connected apps | Keep a regular check as a backup. |
| Ask for approval, and be stopped without it | Written rules, plus a review agent that can allow, block or ask you | A model interprets the rules. Also limit what its accounts can do. |
| Reach the workspace the agents use | Not confirmed for Cursor cloud agents | Pass work through branches and PRs. |

**Sources:** [Grok Bot 101](https://x.ai/bot/guides/grok-bot-101),
[Engineering playbooks](https://x.ai/bot/guides/engineering)

## Before real work

Try these with a test project and no real access:

- [ ] Start one agent, get a receipt and see it end.
- [ ] Refuse to start TOK before the TIK PR is merged.
- [ ] Ask for a decision, get no answer, and wait.
- [ ] Stop when an action is refused, and ask for the exact approval.
- [ ] Restart it mid-wave. It continues without repeating a step.
- [ ] Hand over to someone else using only the state record.

# Assistant: DOT

OpenAI's always-on assistant, which OpenAI calls a dot. It can hand coding work to Codex.

**Status:** In use on a real project. Rows marked *seen* come from that project. The rest
comes from OpenAI's documentation, checked on 2026-12-22.

| It must be able to | How this assistant does it | Limits |
| --- | --- | --- |
| Talk with the owner and keep the messages | ChatGPT, Slack or a call | Tell it where to send decisions and where to send routine updates. |
| Start and continue agents, and get an ID back | Background agents, cloud threads, and new or existing Codex tasks. *Seen:* it reuses one chat per role and saves each run's ID. | A sent message isn't a confirmed start. |
| Tell whether an agent is running or has ended | *Seen:* it reads each chat's actual state and final output. | *Seen:* mostly by checking again and again, not from an event. |
| Read branches, PRs, merges and CI | *Seen:* a GitHub connection | Give it read access. Leave merging to the owner. |
| Keep the state record between sessions | It saves its own notes. Keep the state record in a file as well. | Its notes aren't a complete history, and another assistant can't read them. |
| Wake up on a schedule or an event | Its own timing, saved schedules and supported events. *Seen:* a check every 5 minutes, plus quick checks after each owner message. | *Seen:* checks sometimes run early or late. Ask it to confirm each schedule and event. |
| Ask for approval, and be stopped without it | Automatic checks decide whether it can go ahead, must ask, or must hand over. | *Seen:* an agent may refuse an approval passed on by DOT. The owner then approves it in that agent's chat. |
| Reach the workspace the agents use | A Codex cloud environment, or a connected computer | A connected computer must be online with the ChatGPT app open. |

**Sources:** [Meet dots](https://developers.openai.com/codex/dots),
[Tasks and memory](https://learn.chatgpt.com/docs/dots/tasks-and-memory)

## Before real work

Try these with a test project and no real access:

- [ ] Start one agent, get a receipt and see it end.
- [ ] Refuse to start TOK before the TIK PR is merged.
- [ ] Ask for a decision, get no answer, and wait.
- [ ] Stop when an action is refused, and ask for the exact approval.
- [ ] Restart it mid-wave. It continues without repeating a step.
- [ ] Hand over to someone else using only the state record.

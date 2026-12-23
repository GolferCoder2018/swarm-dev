# Assistant: <name>

The one page that depends on which assistant is COORDINATOR. Replace it when you switch.

**Status:** <not tried, tried with a test project, or in use since a date>

| It must be able to | How this assistant does it | Limits |
| --- | --- | --- |
| Talk with the owner and keep the messages | <channel> | <limits> |
| Start and continue agents, and get an ID back | <method> | <limits> |
| Tell whether an agent is running or has ended | <method> | <limits> |
| Read branches, PRs, merges and CI | <connection> | <limits> |
| Keep the state record between sessions | <where> | <limits> |
| Wake up on a schedule or an event | <method> | <limits> |
| Ask for approval, and be stopped without it | <method> | <limits> |
| Reach the workspace the agents use | <method> | <limits> |

If it can't do one of these, write down who does it instead.

## Before real work

Try these with a test project and no real access:

- [ ] Start one agent, get a receipt and see it end.
- [ ] Refuse to start TOK before the TIK PR is merged.
- [ ] Ask for a decision, get no answer, and wait.
- [ ] Stop when an action is refused, and ask for the exact approval.
- [ ] Restart it mid-wave. It continues without repeating a step.
- [ ] Hand over to someone else using only the state record.

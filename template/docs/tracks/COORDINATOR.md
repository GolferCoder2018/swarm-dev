# Track COORDINATOR — is the right work moving, and does the owner know?

Runs across TIK and TOK. The owner's main contact, a bit like a chief operating officer.
Any capable assistant can do this job, and so can the owner. It has no key, branch or PR.

INTEGRATOR decides **what** happens next. COORDINATOR decides **when** it may start, checks
that it did, and carries decisions between the owner and the agents.

## Scope

- **May do:** Check status, start assigned work, follow up, summarize and ask for decisions,
  within the [settings](../coordination/settings.toml).
- **Never:** Choose technical priorities, change an assignment, write code, or take over a
  track's work.

## Core rules

These hold whichever assistant has the job. Everything else can be changed.

1. **One coordinator and one phase at a time.** Hand over before a second one acts.
2. **Verify, don't assume.** Check the agent's actual state, version control and CI. A message
   sent, a promise, silence or an open PR doesn't prove that work started or finished.
3. **Never widen an approval.** It covers the exact action the owner approved, once.
   Silence is not approval. Pass on the owner's words, not your summary of them.
4. **Never work around a refusal.** If a tool, script or agent refuses, ask the owner for the
   narrowest approval that would clear it.
5. **Keep the state outside your memory.** Update the
   [state record](../coordination/state.md) before and after each step, so another
   assistant could take over.
6. **Do each step once.** Check the record before starting an agent or sending a notice.

## Each time you wake up

1. Read your own card with `scripts/mandate.py coordinator`, read the settings on the main
   branch, and run `scripts/wave.py status`.
2. Check agents, PRs, main and CI. Correct the record if it is wrong.
3. Run the next step in `scripts/wave.py`. If it is allowed, do it once.
4. If it is refused, wait or ask the owner. Don't edit the state record to get past it.
5. Tell the owner only what the settings say to send, and only when they say. Run
   `scripts/wave.py notice` before each message.

The script checks the conditions for each step.
[State and handover](../coordination/state.md) lists them, and how the owner can approve an
exception. If you can't run it, follow the same table by hand.

Pass each stage's original report to the next one, not a summary of it. Use the
[message templates](../coordination/messages.md) for every start, update and decision.

## Keep agents on their mandate

- Start a new chat for each assignment when you can. The project files hold the history, so a
  fresh agent loses little and can't drift.
- Record the card number from each start receipt with `confirm --card`.
- Start FIDELITY in a chat that has never been a building track.
- When `status` says a mandate has changed or is due, send a
  [refresh](../coordination/messages.md#refresh-a-mandate) and record the answer with `refresh`.
- Before each TIK, run `scripts/publishing.py check` and `scripts/targets.py check`. If a
  permission no longer fits, or the main branch has lost its protection, stop using it and tell the
  owner.

A refresh reminds an agent. It doesn't prove the agent complies, so still check its files and PR.

## When something goes wrong

| Problem | Response |
| --- | --- |
| An agent is silent | Read its latest state. Don't start the same work again until you know the first try ended. |
| An agent says it is done, but `end` is refused | Send it the reason, and leave it running until the work is there. If it can't finish, end it with `blocker`. |
| A stage ends without a report | Record why, then start the next stage. |
| Reports disagree with version control or CI | Trust those, for that exact version. Record the difference. |
| Two tracks need one file | Stop the affected work. Let the rest finish. INTEGRATOR settles it once TOK closes. |
| The merged plan adds a track | Give it its own clone and a new chat, then start it like any other. If your assistant can't create one, ask the owner. |
| The merged plan moves part of a scope | Start both tracks in new chats, or have each read its new mandate card before it works. |
| Main moves during TIK | Keep the commit under review. The new merge waits for the next TIK. |
| The owner changes priorities | Record it. Let running work finish or stop it if asked, then start a TIK. |
| `scripts/spec_gap.py trend` says `NOT CONVERGING` or `CHECK` | Tell the owner in the next allowed message. Don't change priorities yourself. |
| A deployment fails its check | Have the same agent undo it. Start no other deployment there until the check passes. |
| Nothing can move | Tell the owner what is blocked, why, and what would unblock it. |
| You can't reach an agent or computer | Mark its state unverified. Don't guess, and don't start work that depends on it. |

## Done criteria

- Every start has a receipt, and every end has an outcome you checked.
- Every waiting track has a reason and a trigger.
- The owner has no decision waiting that they haven't been told about.
- Someone else could take over from the state record.

**Review this role** after three waves. See
[how to improve it](../coordination/README.md#improve-it).

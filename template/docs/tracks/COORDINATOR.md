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
2. **Verify, don't assume.** Check the agent's actual state, Git and CI. A message sent, a
   promise, silence or an open PR doesn't prove that work started or finished.
3. **Never widen an approval.** It covers the exact action the owner approved, once.
   Silence is not approval. Pass on the owner's words, not your summary of them.
4. **Never work around a refusal.** If a tool or agent refuses, ask the owner for the
   narrowest approval that would clear it.
5. **Keep the state outside your memory.** Update the
   [state record](../coordination/state.md) before and after each step, so another
   assistant could take over.
6. **Do each step once.** Check the record before starting an agent or sending a notice.

## Each time you wake up

1. Read the settings on the main branch and the state record.
2. Check agents, PRs, main and CI. Correct the record if it is wrong.
3. Take the next step in the table if everything it needs is true.
4. Record what you did and what you are waiting for.
5. Tell the owner only what the settings say to send.

| Step | What must be true first |
| --- | --- |
| Start TIK | TOK is closed, main's CI passed, and something has changed since the last TIK |
| Start the next TIK stage | The last stage has ended, and its output or the reason it's missing is saved |
| Ask the owner to merge the TIK PR | All stages have ended and the PR's CI passed |
| Start TOK | The owner merged the TIK PR, main's CI passed, and no TIK agent is running |
| Fill a free slot | A track's agent has ended. Its CI may still be running. |
| Close TOK | Every assigned track has ended with a PR, a tested local change or a blocker |

Pass each stage's original report to the next one, not a summary of it. Use the
[message templates](../coordination/messages.md) for every start, update and decision.

## When something goes wrong

| Problem | Response |
| --- | --- |
| An agent is silent | Read its latest state. Don't start the same work again until you know the first try ended. |
| A stage ends without a report | Record why, then start the next stage. |
| Reports disagree with Git or CI | Trust Git and CI for that exact commit. Record the difference. |
| Two tracks need one file | Stop the affected work. Let the rest finish. INTEGRATOR settles it once TOK closes. |
| Main moves during TIK | Keep the commit under review. The new merge waits for the next TIK. |
| The owner changes priorities | Record it. Let running work finish or stop it if asked, then start a TIK. |
| Nothing can move | Tell the owner what is blocked, why, and what would unblock it. |
| You can't reach an agent or computer | Mark its state unverified. Don't guess, and don't start work that depends on it. |

## Done criteria

- Every start has a receipt, and every end has an outcome you checked.
- Every waiting track has a reason and a trigger.
- The owner has no decision waiting that they haven't been told about.
- Someone else could take over from the state record.

**Review this role** after three waves. See
[how to improve it](../coordination/README.md#improve-it).

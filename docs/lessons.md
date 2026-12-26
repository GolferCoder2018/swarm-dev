# Why the rules exist

Each rule answers a problem that came up, or nearly did, while running several agents
on one codebase. [The feedback loop](feedback-loop.md) explains how the rules fit together.

| Problem | Rule |
| --- | --- |
| Parallel PRs kept conflicting in the same status document. | Each PR adds its own progress file. One role updates shared status. |
| Two agents changed the same module in different ways. | Every file has at most one owner, and CI checks it. |
| CI says that a file belongs to someone else only once the work is finished. | Git checks each commit as it is made. CI still decides. |
| The check could be passed by moving a file, editing the map or naming another track. | Moves count as deletes. CI uses the main branch's map and checker, and the branch must match the track. |
| Some files, such as the dependency list, are needed by everyone. | List them as hotspots, each with its own rule. |
| Planning, specs and unblocking crowded out record-keeping, so status fell far behind. | RECORDER has that one job and runs before planning. |
| A finished item still looked unfinished because its progress file had a different name. | Use one slug in the queue, branch and progress file. A merged branch also counts as done. |
| Documents and code drifted apart in ways their authors didn't notice. | FIDELITY uses an agent that didn't build the work. |
| An instruction to use a separate reviewer can be forgotten. | The state machine refuses FIDELITY in a chat that built any of the work. |
| "Done" was recorded because an agent said so. | The PR or commit is looked up first. |
| Requirements nobody had started weren't measured, so they depended on someone remembering them. | Every requirement has a measured status, and TOK waits until it is current. |
| Rewriting the spec to match the code closes a gap without fixing anything. | A changed requirement names the owner's decision, and the trend counts gaps that closed that way. |
| A track could build a requirement while it was being rewritten. | TOK refuses that pairing. The build waits a wave. |
| Lots of merged work didn't show whether the product was getting closer to its spec. | Count open gaps each wave, and warn when they stop shrinking. |
| A new requirement could belong to no agent, so nobody noticed that its gap would never close. | One track answers for every part of the spec. SCOPE checks at each TIK, and TOK waits. |
| Work outgrew the agents chosen at the start. | SCOPE can move duties or add an agent, with evidence. The human approves it by merging the plan. |
| A new agent took over part of a job that the first agent still thought was its own. | One command shrinks the first agent's files, sections and brief as it creates the second. It refuses an overlap. |
| Adding agents is easy, and reviewing their work isn't. | At most one new agent per TIK, and none when every slot is already full. |
| A reviewer with blocking power would become a second decision-maker. | Findings are advisory, but each one needs a recorded decision. |
| Splitting planning into stages could mean more PRs for the human. | RECORDER, SCOPE and INTEGRATOR share one branch and one PR. |
| Planning and building overlapped, so assignments changed mid-flight. | TOK starts only after the TIK PR is merged, main's CI passes and every TIK agent has ended. |
| Agents stalled on files nobody had assigned. | Each assignment lists the shared and new files it needs. |
| Passing offline tests was read as proof that the live system worked. | Report implemented, tested, merged, accepted and deployed separately. |
| A finished feature with passing tests looked as proven as one in daily use. | Each feature is [Tested or Untested](features.md). Only real use makes it Tested. |
| Agents with nothing to do invented work. | No assignment means report idle and stop. |

## Repository structure

| Problem | Rule |
| --- | --- |
| Agent rules filled up with project facts and went stale. | `AGENTS.md` holds rules for any project. The repository guide holds facts about this one. |
| Two agent files with the same text have to be kept in step. | `CLAUDE.md` only points to `AGENTS.md`. |
| Several documents claimed to hold the current status. | Each topic has one owning document. Status lives in the roadmap. |
| The plan grew into a long history that was slow to read. | Keep the roadmap short. Evidence stays in progress files and the archive. |
| Old audits read like a second roadmap. | Reviews are dated snapshots. Accepted findings move to the roadmap. |
| Documents were written and never found again. | CI fails if nothing links to a document. |
| Checks differed between a laptop, the hook and CI. | All three run `scripts/test.sh`. |
| A safeguard can be removed without anyone noticing. | Tests check that the CI steps and hook are still there. |
| Known vulnerabilities built up between releases. | Dependabot proposes updates. A scheduled audit catches new problems. |

## Starting a project

| Problem | Rule |
| --- | --- |
| Templates stay half filled in. | The wizard fills them from one set of answers, and tests fail if a placeholder is missed. |
| An unanswered question gets a made-up answer. | It is recorded as an open question, with the work that waits on it. |
| An agent's guess looks like the owner's decision. | Guesses are recorded as Proposed until the owner approves them. |
| A rollout date starts to override quality. | A target never overrides an acceptance check or a gate. |

## Coordinating agents

| Problem | Rule |
| --- | --- |
| TIK finished but TOK never started, and nobody noticed. | Every start needs a receipt. Every waiting track has a reason and a trigger. |
| A sent message was taken as proof that work had started. | Check the agent's actual state. |
| An approval passed on by the coordinator was refused by the agent's own tools. | Never work around it. Ask the owner to approve that exact action in the agent's chat. |
| Agents waited for approval before every push. | The owner can give one standing permission for track branches and draft PRs, after the project passes a check. |
| Agents used the owner's GitHub account, so GitHub couldn't tell who merged. | Give agents their own account, and let the host block merges. A script checks both. |
| A private repository on a free plan can't be protected. | It is a setting. The check names the plan as the reason, and the owner knows they rely on rules. |
| A safety reviewer ignored permission passed on by the coordinator. | Put standing permission in `AGENTS.md`. Codex's [published rules](https://github.com/openai/codex/blob/main/codex-rs/prompts/templates/guardian/policy_template.md) trust that file and the owner's messages, but not other files. |
| Agents drifted from their job in long chats. | They reread a numbered mandate card, and the coordinator is warned when it is old. Prefer a fresh chat per assignment. |
| The state lived in one assistant's memory and chats. | Keep a state record outside it, with handover steps. |
| Progress updates repeated an old score. | Count requirements with evidence, and compare with the last scorecard. A score may fall. |
| Overlapping checks could send a notice twice or start work twice. | A script records each step, and refuses to repeat it. |
| Written rules didn't stop a step from being taken too early. | The workflow is a state machine. A step is refused until its conditions hold. |
| Updates could arrive at night, or pile up by morning. | Messages outside the owner's hours are held, then sent as one summary. |
| A strict rule can block an urgent fix. | The owner can approve one exception. The reason is logged. |
| Rules written around one assistant don't move to another. | Keep what differs on one page per assistant. |

## Still open

**Ideas to try next**

- **React to events.** Checking every few minutes works, but it's slow and can be late. PR,
  CI and agent-finished events could run `scripts/wave.py`, with checks as a backup.
- **Make approvals travel.** An approval tied to one commit and action, with an expiry, could
  be checked by the agent that uses it. The agent's tools would have to accept it. The standing
  permission removes most of the need, but not for merges or deployment.
- **Take publishing away from agents.** If tools still refuse, a small program the human installs
  could push track branches instead.
- **Add a shorter TIK for urgent releases.** What can be skipped safely, and who decides?
- **Test the whole release sooner.** Several finished pieces don't prove that they work
  together. A release may need its own end-to-end check.

**Questions**

- Does every tool accept the standing permission from `AGENTS.md`? It is new, and only Codex's
  rules have been checked.
- Each PR now names the requirement it meets, so the human can catch drift before merging.
  Does that work, or does it become a box to tick?
- Every FIDELITY finding is advisory. Should serious ones, such as a privacy or safety
  problem, go straight to the human?
- Unmapped files only cause warnings. Should they fail once the map is complete?
- Is a separate RECORDER worth a longer TIK? Review it after two waves.
- Does SCOPE add agents that close gaps sooner, or only more to review? Look after three waves.
- Agents still judge whether a requirement is met. Does a second reader agree with FIDELITY?
- Is two waves without progress the right time to warn?
- Does FIDELITY change any decisions? Review it after three waves.
- Is three parallel assignments the right limit? It reflects what one person can
  review, not what agents can produce.

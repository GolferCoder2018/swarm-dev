# Tested and untested features

**Tested** means a real project used the feature and it did its job. **Untested** means everything
else, even if it is finished and its automated tests pass. Those show that the code does what its
author expected. They don't show that it helps, or that real agents, accounts and services behave
the same way.

Try an untested feature with something harmless first, and keep checking its results yourself.

## Tested

| Feature | State | Evidence |
| --- | --- | --- |
| [Document set and progress files](../template/docs/README.md) | Tested | Agents have used them for months of work on private projects. |
| [One owner per file](../template/docs/tracks/README.md) | Tested | A private project checks it in CI on every pull request. It uses an earlier version of the script. |
| [TIK and TOK waves](../template/docs/workstreams.md#tik-and-tok-waves) | Tested | A private project finished four TIKs in a row with FIDELITY, RECORDER and INTEGRATOR. SCOPE came later and is listed below. It kept FIDELITY after a review at the third. |
| [GitHub](../version-control/github.md) | Tested | Private projects propose, check and merge all their work there. |
| [DOT](../assistants/dot.md) | Tested | It coordinates a private project. Its page says what was seen. |

## Untested

| Feature | State | What is still missing |
| --- | --- | --- |
| [Measuring every requirement](../template/docs/workstreams.md#the-feedback-loop) | Untested | A few real waves where the trend changes a decision. |
| [Managing agent scope](../template/docs/workstreams.md#managing-agent-scope) | Untested | A real TIK where SCOPE covers the spec, splits a scope, and the new agent does useful work without conflicts. |
| [State machine](../template/docs/coordination/state.md#the-state-machine) | Untested | A real wave run by a coordinator from start to finish. |
| [Checking delivered work](../template/docs/coordination/state.md#delivered-work) | Untested | A real wave where a coordinator uses it, and it stops a false "done" without blocking finished work. |
| [Separate reviewer](../template/docs/coordination/state.md#separate-reviewer) | Untested | A few real waves where FIDELITY always runs in its own chat, and the IDs are recorded correctly. |
| [Catching out-of-scope commits](../template/docs/tracks/README.md#if-a-commit-is-refused) | Untested | A real wave where it stops an agent's mistake before CI does, and never blocks work the agent was assigned. |
| [Ownership and version control scripts](../version-control/github.md#what-the-scripts-check-for-you) | Untested | A real project using these versions. They changed after they were copied from one. |
| [Mandate cards](../template/docs/coordination/state.md#mandate-cards) | Untested | Agents that stay on task because of them, including with the automatic reminder. |
| [Contact hours](../template/docs/coordination/state.md#contact-hours) | Untested | A coordinator that holds messages overnight and still sends urgent ones. |
| [Standing permission to publish](../template/docs/coordination/README.md#standing-permission-to-publish) | Untested | Agents that push and open a draft PR without stopping to ask. |
| [Blocking unapproved merges](../version-control/github.md#keep-agents-off-the-main-line) | Untested | An agent's own account being refused when it tries to merge. |
| [Machines and deployment](../template/docs/coordination/README.md#where-it-runs) | Untested | A deployment to a real VM, and an undo. |
| [Git without GitHub](../version-control/git.md) | Untested | A real project. Only practice waves have run. |
| [Perforce](../version-control/perforce.md) | Untested | A real server. The tests use a stand-in. |
| [Another version control system](../version-control/other.md) | Untested | A real project. |
| [Grok Bot](../assistants/grok-bot.md) | Untested | The trial on its page. |
| [OpenClaw](../assistants/openclaw.md) | Untested | The trial on its page. |
| [New repository wizard](../wizard/README.md) | Untested | A real project started with it. Only samples have been created. |
| [Adopting the template](adopting.md) | Untested | An existing project that followed the steps. |

## Change a feature's state

- **A new feature starts as Untested.** Add it here in the same change. Its page or section carries
  the label too, and a test checks that both agree.
- **To mark it Tested,** say what it did in real use, in the Evidence column. Passing tests, a demo
  or a practice run isn't enough. Don't name private projects or people.
- **A Tested feature goes back to Untested** when a change could alter how it behaves in real use.
- **If a trial fails,** leave it Untested and say what went wrong.

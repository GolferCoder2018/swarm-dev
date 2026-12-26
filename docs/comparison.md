# How swarm-dev compares

Several popular projects help coding agents build software from a spec. This page says how
swarm-dev differs, and when another one is the better choice.

**Last checked: 2026-12-26,** from each project's public documentation and some source code. None of
them was run. They change quickly, so open the linked source before you rely on a detail here.

## In short

swarm-dev is a set of documents, roles and checks for **one project that several long-lived agents
build over many waves, with one person approving every merge.** Its parts aren't unique. Others
also compare code with a spec, give files an owner or have a coordinating agent. The difference is
how it combines them:

- **It measures the whole project.** Every wave checks every requirement, not only the feature that
  was just built. See [the feedback loop](feedback-loop.md).
- **Its agents keep a scope between waves.** SCOPE checks that each part of the spec has one agent,
  and shrinks one agent's scope when another takes over part of it.
- **It covers working with a person.** That includes contact hours, what agents may do without
  asking, and reminders of their job. Any assistant, or you, can coordinate.

Much of this is new. [The feature list](features.md) says what a real project has used and what it
hasn't, including SCOPE and measuring every requirement.

## Side by side

| Project | What it is | Compares code with the spec | Keeps parallel work apart | Who merges |
| --- | --- | --- | --- | --- |
| **swarm-dev** | Template, roles and checks | Every requirement, every wave | One track per file, checked in CI | Only the human, by rule. [Enforcing it](../version-control/github.md#keep-agents-off-the-main-line) needs setup. |
| [Spec Kitty](https://github.com/open-kitty/spec-kitty) | Command-line workflow: spec, plan, tasks, review, merge | One mission at a time, in a review after merging | Separate worktrees, and files listed per task. By default its commit check warns. It can be set to block. | You or an agent, by command after acceptance |
| [Spec Kit](https://github.com/github/spec-kit) | GitHub's toolkit for building from a spec | One feature at a time, with [`converge`](https://github.com/github/spec-kit/blob/main/templates/commands/converge.md) | Marks the tasks that can run together | Left to your process |
| [OpenSpec](https://github.com/Fission-AI/OpenSpec) | A light layer for agreeing on changes before building | One change at a time, with an optional `verify` | One folder per change | Left to your process |
| [BMAD-METHOD](https://github.com/bmad-code-org/BMAD-METHOD) | Specialist agents for planning and building, led by a "Chief of Staff" agent | One story at a time, through its build and review steps | Optional worktrees in the [BMad Loop](https://github.com/bmad-code-org/bmad-loop) add-on | With BMad Loop and worktrees, the tool merges locally |
| [Gas Town](https://github.com/gastownhall/gastown) | Runs many agents under a "Mayor" agent | Not described in its README | Worktrees and a merge queue | Its merge queue, after checks pass |
| [Symphony](https://github.com/openai/symphony) | OpenAI's preview of a service that runs an agent for each issue | Not part of its [specification](https://github.com/openai/symphony/blob/main/SPEC.md) | One workspace per issue | Set by your workflow |

## What swarm-dev borrowed

These ideas came from the projects above. The code here was written separately.

- **Checking an agent's work instead of its word:** BMad Loop looks at what a session left behind
  before it counts a story as done. Here, [`end`](../template/docs/coordination/state.md#delivered-work)
  looks up the PR or commit.
- **Checking files as they are committed:** Spec Kitty can stop a commit that leaves its task's files.
  Here, a commit on a track's branch [is checked](../template/docs/tracks/README.md#if-a-commit-is-refused)
  against the same map that CI uses.
- **A reviewer who isn't the builder:** Spec Kitty refuses work that wasn't reviewed independently.
  Here, FIDELITY [can't use a chat that built anything](../template/docs/coordination/state.md#separate-reviewer).

## Choose another project when

| You want | Look at |
| --- | --- |
| To build one feature well with one agent | Spec Kit or OpenSpec |
| Help deciding what to build, with product and design planning | BMAD-METHOD |
| Parallel tasks for one feature, with a tool that tracks each step | Spec Kitty |
| Software that starts, watches and restarts many agents | Gas Town |
| Agents that pick up issues from a tracker | Symphony |

Choose swarm-dev when you have a written spec, clear module boundaries and enough independent work
for several agents, and you want to approve every merge. It has far fewer users and less tooling
than the others, and it doesn't include software that runs agents.

## Using them together

These combinations look possible, but they are untested:

- **A track plans its assignment with Spec Kit or OpenSpec.** Keep `docs/requirements.md` as the
  only target. In OpenSpec, specs describe how the system behaves now. In swarm-dev, they describe
  what you want, and the gap between the two is the point.
- **A tool that runs agents starts the tracks.** Turn off its automatic merging, so that only you
  merge.

## What about Antigravity, Cursor, Codex or Claude Code?

Those are the tools that run agents. swarm-dev is the set of roles and rules the agents follow.
For example, [Google Antigravity](https://developers.googleblog.com/build-with-google-antigravity-our-new-agentic-development-platform/)
is an app for starting and watching several agents at once. An agent in any of these tools can take
a track if it can read Markdown and use your version control tool.

## Keep this page honest

- Check a claim in the project's own documentation or code, and link to it. A search summary isn't
  enough.
- Update the date at the top only after checking every row again.
- Say what the others do better. If one adds something listed here as a difference, change the page.
- Write "not described" when you couldn't find something. That doesn't prove it is missing.
- Leave out star counts and version numbers, which go out of date within weeks.

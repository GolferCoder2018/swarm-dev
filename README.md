# swarm-dev

A repository and workflow template for building one project with several coding agents
at the same time, while one person stays in charge.

It gives you a repository that explains and checks itself, and a way for agents to share
it without collisions. One assistant can be your main contact and run the others. Agents
plan in series and build in parallel. Every file has at most one owner, CI enforces that,
and the human stays in control of every merge.

> **Some of this is tested and some isn't.** The documents, one owner per file, TIK and TOK waves,
> GitHub and DOT have done their job on real projects. Most of the scripts, settings and other
> options are newer and haven't. See [which is which](docs/features.md) before you rely on one.

## The idea

Several agents building at once drift from what you asked for. This workflow treats that as a
control problem. **The spec is the desired state, and the codebase is the actual state.** Each wave
measures the gap, corrects the code and checks that the gap is shrinking. Only you can move the
target. See [the feedback loop](docs/feedback-loop.md).

## How the workflow runs

```mermaid
flowchart LR
  subgraph TIK["TIK: plan in series"]
    F["FIDELITY<br/>How far is the code from the spec?"] --> R["RECORDER<br/>What has merged?"]
    R --> S["SCOPE<br/>Does every part of the spec<br/>have one right agent?"]
    S --> I["INTEGRATOR<br/>What happens next?"]
  end
  I --> G1{{"Human merges<br/>the TIK PR"}}
  subgraph TOK["TOK: build in parallel"]
    A["Track A"]
    B["Track B"]
    C["Track C"]
  end
  G1 --> A & B & C
  A & B & C --> G2{{"Human reviews<br/>and merges"}}
  G2 -- next wave --> F
```

1. **TIK** produces one pull request holding the review findings, up-to-date status, any new
   agent the spec needs and the next assignments.
2. **The human** merges it. That merge approves any new agent and starts the build phase.
3. **TOK** runs up to three assignments at once. Each track edits only its own files
   and opens its own pull request.
4. **The human** reviews and merges those. The next TIK checks the result.

**COORDINATOR** runs this loop for you. It starts agents, checks what they did, and brings
you updates and decisions:

```mermaid
flowchart LR
  H["You"] <-- "goals and decisions<br/>updates and questions" --> C["COORDINATOR<br/>DOT, Grok Bot, OpenClaw or you"]
  C <-- "assignments<br/>receipts and reports" --> A["FIDELITY, RECORDER, SCOPE,<br/>INTEGRATOR and tracks"]
  C -. "checks" .-> G["Version control and CI"]
```

Its rules are the same for every [assistant](assistants/README.md), and it can't approve
anything on your behalf. A small state machine refuses steps taken too early, such as
building before you merge the plan. You can give agents one standing permission to push their own
branches, and they reread their job as they go. No assistant? You can do the job yourself.

See the [full workflow map](docs/workflow.md).

## What the template gives you

```text
README.md                North Star, quick start and where to look
AGENTS.md, CLAUDE.md     Rules for agents, and a pointer to them
CONTRIBUTING.md          How people and agents make a change
SECURITY.md              How to report a problem and handle secrets
docs/
  README.md              Index: which document owns each topic
  repository-guide.md    Setup, layout and project rules
  requirements.md        What the product must do
  architecture.md        How the system fits together
  roadmap.md             Priorities and current status
  decisions.md           Approvals and gates
  spec_gap.md            How far the code is from the requirements, and the trend
  agent_coverage.md      Which agent answers for each part of the spec
  known_gaps.md          Confirmed open problems
  workstreams.md         How planning and building alternate
  coordination/          Your contact, settings, version control, machines, messages and handover
  track_ownership.toml   Which track may edit which files
  tracks/                One brief per agent
  progress/              One note per PR
  reviews/               Dated audits
scripts/                 Setup, tests, link and ownership checks, spec gap, agent coverage, wave steps,
                         mandate cards, and checks for publishing and deploying
tests/workflow/          Tests that keep these safeguards in place
.githooks/, .github/     Commit and push checks, CI, Dependabot and PR template
```

The checks need only Python 3.11 or later, plus your version control tool. With GitHub, the wave
script also uses its `gh` command. They work with a project in any language.

## What's in this repository

| Path | Contents |
| --- | --- |
| [`wizard/`](wizard/README.md) | Creates a new repository from your answers |
| [`assistants/`](assistants/README.md) | What each assistant needs to be your coordinator |
| [`version-control/`](version-control/README.md) | What the workflow means in GitHub, local Git, Perforce and others |
| [`hooks/`](hooks/refresh.json) | An optional reminder for Codex and Claude Code |
| [`docs/feedback-loop.md`](docs/feedback-loop.md) | The idea everything else rests on |
| [`docs/workflow.md`](docs/workflow.md) | Roles, handoffs, gates and the files that carry them |
| [`docs/lessons.md`](docs/lessons.md) | The problem behind each rule |
| [`docs/comparison.md`](docs/comparison.md) | How this differs from Spec Kit, BMAD-METHOD, Gas Town and others, and when to use them instead |
| [`docs/adopting.md`](docs/adopting.md) | How to start a project or add this to one you have |
| [`examples/tik-1.md`](examples/tik-1.md) | A completed planning record for a fictional app |
| [`template/`](template/) | Files to copy into your repository |

## What you need

1. **A shared repository every agent can reach.** It carries their work and your reviews. GitHub
   gets the most automatic checks. Git without GitHub and Perforce work too, with more checked by
   hand. See [version control](version-control/README.md).
2. **A machine to deploy to,** such as this computer, a VM or a server. Agents can reach a VM over
   SSH, with a key of their own.

The wizard asks about both and checks them. You can start planning before either exists.

## Quick start

Start a new project with the [wizard](wizard/README.md):

```bash
git clone https://github.com/GolferCoder2018/swarm-dev.git
cd swarm-dev
python3 wizard/new_repo.py ../my-project
```

It asks about your North Star, version control, machines, architecture, tracks, requirements and
rollout plan. Then it creates a project with your answers in the right documents and its checks
passing. You can skip most questions and stop at any time.

**Using an agent?** Open swarm-dev with it and say: *Help me start a new project with the
wizard.* It will ask you the questions and show you a summary before it creates anything.

If your `python3` is older than 3.11, use a newer one, such as `python3.12`. To add this to
a project you already have, follow the [adoption guide](docs/adopting.md).

Start each agent with one line:

```text
You are on track <NAME>. Pull latest main, read docs/tracks/README.md, and follow it.
```

## When to use it

It suits a project with clear module boundaries, written requirements, and more
independent work than one agent can do in sequence. For a small project or a single
stream of work, one agent and a to-do list is simpler. The [comparison](docs/comparison.md) says
when another popular project fits better.

It is a set of documents and checks, not an orchestration tool. It works with
any agent that can read Markdown and use your version control tool. You start the agents yourself.

## License

[MIT](LICENSE)

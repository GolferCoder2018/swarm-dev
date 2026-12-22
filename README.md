# swarm-dev

A workflow for building one project with several coding agents at the same time,
while one person stays in charge.

Agents plan in series and build in parallel. Every file has at most one owner, CI
enforces that, and only the human merges.

> **Status: first pass.** The ownership rules, briefs and progress files come from
> building a private project. The three-stage planning phase is newer and still
> on trial. Expect the templates to change.

## How it works

```mermaid
flowchart LR
  subgraph TIK["TIK: plan in series"]
    F["FIDELITY<br/>Does the code match the specs?"] --> R["RECORDER<br/>What has merged?"]
    R --> I["INTEGRATOR<br/>What happens next?"]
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

1. **TIK** produces one pull request holding the review findings, up-to-date status
   and the next assignments.
2. **The human** merges it. That merge starts the build phase.
3. **TOK** runs up to three assignments at once. Each track edits only its own files
   and opens its own pull request.
4. **The human** reviews and merges those. The next TIK checks the result.

See the [full workflow map](docs/workflow.md).

## What's here

| Path | Contents |
| --- | --- |
| [`docs/workflow.md`](docs/workflow.md) | Roles, handoffs, gates and the files that carry them |
| [`docs/lessons.md`](docs/lessons.md) | The problem behind each rule |
| [`docs/adopting.md`](docs/adopting.md) | How to add this to a project |
| [`examples/tik-1.md`](examples/tik-1.md) | A completed planning record for a fictional app |
| [`template/`](template/) | Files to copy into your repository |

## Quick start

From your project's root, on a new branch, with this repository cloned next to it:

```bash
cp -Rn ../swarm-dev/template/. .
```

`-n` keeps any file you already have, so merge those by hand. Then follow the
[adoption guide](docs/adopting.md) to name your tracks and map your files.

Start each agent with one line:

```text
You are on track <NAME>. Pull latest main, read docs/tracks/README.md, and follow it.
```

## When to use it

It suits a project with clear module boundaries, written requirements, and more
independent work than one agent can do in sequence. For a small project or a single
stream of work, one agent and a to-do list is simpler.

It is a set of documents and one CI check, not an orchestration tool. It works with
any agent that can read Markdown and use Git. You start the agents yourself.

## License

No license has been chosen yet.

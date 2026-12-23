# Document index

One place to find every document, and which one to trust. Keep entries to one line.
Details belong in the documents themselves.

## Sources of truth

Each topic has one owning document. FIDELITY checks merged work against those marked
"Yes".

| Topic | Document | Governs the code? |
| --- | --- | --- |
| Purpose and limits | [North Star](../README.md#north-star) | Yes |
| What the product must do | [requirements.md](requirements.md) | Yes |
| How the system fits together | [architecture.md](architecture.md) | Yes |
| What the owner approved or deferred | [decisions.md](decisions.md) | Yes |
| Setup, layout and project rules | [repository-guide.md](repository-guide.md) | Yes |
| How far the code is from the requirements | [spec_gap.md](spec_gap.md) | No |
| Which track answers for each part of the spec | [agent_coverage.md](agent_coverage.md) | No |
| Priorities and status | [roadmap.md](roadmap.md) | No |
| Confirmed open problems | [known_gaps.md](known_gaps.md) | No, but cite it |
| How agents plan and build together | [workstreams.md](workstreams.md) | No |
| Who talks to the owner, and what needs approval | [coordination/](coordination/README.md) | No |
| Agent briefs | [tracks/](tracks/README.md) | No |
| What each PR changed | [progress/](progress/README.md) | No |
| Dated audits and reviews | [reviews/](reviews/README.md) | No |

**When two documents disagree,** the one higher in this table wins. Fix the other one, or
report it to INTEGRATOR.

## Status words

Start any document that isn't simply current with one of these:

- **Planned:** approved, but not built.
- **Historical:** a record of what was true on a date. Never use it for current status.

Describe work with the six states in [AGENTS.md](../AGENTS.md#reporting). Give a date for
anything measured or observed.

## Adding a document

1. Look for a document that already owns the topic, and extend it if you can.
2. State the new document's purpose at the top.
3. Link it from this page or from the document it supports. CI fails if nothing links to
   it.

# Repository guide

Facts about this project. General rules for agents are in [AGENTS.md](../AGENTS.md).

## Setup

```bash
scripts/setup.sh
```

<Languages, versions and services you need.>

## Run it

<Commands and the address to open.>

## Test it

```bash
scripts/test.sh
```

See [tests](../tests/README.md) for what the suite covers.

## Layout

| Path | Contents |
| --- | --- |
| `src/` | <product code> |
| `tests/` | Tests, and the repository's own rules in `tests/workflow/` |
| `scripts/` | Setup, tests and repository checks |
| `docs/` | Everything in the [index](README.md) |

## Project rules

- <a domain rule every change must keep, and why>
- <a security or privacy rule>
- <a dependency or performance limit>

## Release

Machines and their commands are in [targets.toml](coordination/targets.toml).

<Steps, who approves, how to check it worked and how to undo it.>

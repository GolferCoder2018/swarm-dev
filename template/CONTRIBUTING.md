# Contributing

1. Run `scripts/setup.sh` once in each clone. It turns on the commit and push
   checks.
2. Agents follow [AGENTS.md](AGENTS.md) and their [track brief](docs/tracks/README.md).
   People follow the same file ownership and progress file rules.
3. Name branches `<track>/<slug>` and make one change per PR.
4. Run `scripts/test.sh` before you push.
5. Name the requirement your change meets in the PR. If there isn't one, ask for it
   before you build.

The owner reviews and merges every PR. Passing CI is required but is not approval.

# Track briefs

## Find your track

Your prompt names your track. If it doesn't, use the name of your clone folder,
`<repo>-<track>`. If that doesn't settle it, ask the owner. Never pick one yourself.

| Track | Key | Phase | Responsibility |
| --- | --- | --- | --- |
| [COORDINATOR](COORDINATOR.md) | none | Both | Start work, check it and keep the owner informed. |
| [FIDELITY](FIDELITY.md) | none | TIK, stage 1 | Measure the gap between the code and the spec. Read-only. |
| [RECORDER](RECORDER.md) | none | TIK, stage 2 | Bring status and queues up to date. |
| [SCOPE](SCOPE.md) | none | TIK, stage 3 | Manage each track's scope, and add a track when none fits. |
| [INTEGRATOR](INTEGRATOR.md) | `integrator` | TIK, last stage | Decide, assign and own the map. |
| [ARCHITECTURE](ARCHITECTURE.md) | `architecture` | TOK | Turn the owner's decisions into requirements. |
| [API](API.md) | `api` | TOK | Sample track. Replace it. |
| [WEB](WEB.md) | `web` | TOK | Sample track. Replace it. |

Your start message comes from COORDINATOR, or from the owner if there isn't one. Read your
[mandate card](../../AGENTS.md#refresh-your-mandate), then reply with
a [start receipt](../coordination/messages.md#start-receipt) before you begin.

[Agent coverage](../agent_coverage.md) says which track answers for each part of the spec. Use the
[template](TRACK_TEMPLATE.md) to add a track.

## Do your work

COORDINATOR, FIDELITY, RECORDER, SCOPE and INTEGRATOR follow their own briefs. For TOK tracks:

1. Finish your open PR before starting anything new.
2. Take only your assignment from the latest wave record. If you have none, report that
   you are idle and stop.
3. Check the gates in your brief. An assignment can't clear one.
4. Work in your own clone, and never share a folder with another track. RECORDER,
   SCOPE and INTEGRATOR are the exception. They use one folder, one after the other.
5. Run all the checks, then the ownership check:

   ```bash
   scripts/test.sh
   python scripts/check_track_ownership.py --base origin/main
   ```

6. Add your [progress file](../progress/README.md).
7. Send your [final report](../coordination/messages.md#final-report) and stop. Publish only as
   [AGENTS.md](../../AGENTS.md#standing-permission-to-publish) allows.

A queue item is done when the brief lists it under **Done**, a PR from its branch has
merged, or its progress file is on main.

## If a commit is refused

> **Untested.** No real project has used this yet. Try it with something harmless first.

In Git, a commit on a track's branch is checked before it is made. It names any file that another
track owns, using the rules from where the branch left main.

- **You didn't mean to change it:** take it out with `git restore --staged <file>`.
- **Your assignment needs it:** stop and report that. INTEGRATOR decides who changes it.
- **Don't skip the check** with `--no-verify`. CI refuses the same files.

The owner chooses `block`, `warn` or `off` in `[commits]` in the
[settings](../coordination/settings.toml). `scripts/setup.sh` turns the check on in each clone.
Branches that don't start with a track's name aren't checked, and neither is a merge commit.

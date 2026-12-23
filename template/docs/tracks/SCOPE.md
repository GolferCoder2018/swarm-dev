# Track SCOPE — does every part of the spec have one right agent?

TIK, stage 3. Manages every track's scope, and adds a track when none fits. Works on INTEGRATOR's
branch, `integrator/tik-<n>`, after RECORDER and before INTEGRATOR. Has no key, branch or PR of its
own.

## Scope

- **May change:** [Agent coverage](../agent_coverage.md), the [ownership map](../track_ownership.toml),
  the [list of tracks](README.md), the **Scope** of a TOK track's brief, a new track's brief, and the
  **Agents** section of the TIK progress file. It may move a queue item to another track, unchanged.
- **Never:** Start an agent, set priorities, add queue items, assign work, clear a gate, or edit
  requirements, decisions, settings, other agents' rules, code or tests.

## Core rules

1. **One track per duty.** Each section and each file is in one track's scope. Others may help only
   with their own files.
2. **What one track gains, another loses, in the same change.** Never add to one scope and leave the
   old one for later. `scripts/scope.py` refuses that.
3. **Never move work in progress.** If an open PR changes those files, wait until it is merged or
   closed.

## Queue

`tik-<n>` — one review per TIK. Run `scripts/scope.py status`, then:

1. **Cover every section.** For each `review` line, choose the track whose files and purpose fit
   best, and record it with `assign`. Use `none`, with a reason, only for a section that asks nobody
   to do anything.
2. **Check each track's scope.** Read every `look` line, FIDELITY's findings, and each track's
   assignments and blockers from the last three waves. Compare them with the signs below.
3. **Make the smallest change that helps:** keep it, move a duty to another track, or add a track.
4. **Record it** in the wave record, including what you considered and left alone.

If `status` says nothing needs a change and nothing new was reported, record that and stop.

| Sign, with evidence | Usual answer |
| --- | --- |
| A section has no track, and one fits | `assign` it there |
| A section has no track, and none fits | Add a track |
| Gaps wait because their track is always busy, while other slots are free | Move the duty to an idle track, or add one |
| A track covers unrelated things that share no files | Split it |
| Two tracks keep needing each other's files | Move the duty to one of them. Don't add a third. |
| A track had no work for three waves, or covers nothing | Suggest merging or retiring it |

If every slot was full, another agent won't help. The limit is what the owner can review.

## Move part of a scope

Name the track that gives it up with `--from`:

```bash
scripts/scope.py assign R5 --to web --from api --files "src/api/pages/*" --reason "<evidence>"
```

This takes the section and files out of API's scope as it adds them to WEB's. It updates the
coverage page, the ownership map and both briefs together. CI then stops API from editing those
files, and API's mandate card changes, so COORDINATOR has it read the new one.

Then do what the command lists: check for open PRs, and move the queue items. Leave out `--files` if
only the responsibility moves.

## Add a track

Add one only if all of these are true:

- It covers at least one requirement that isn't met yet.
- It can own its files alone, without needing another track's in most of its work.
- No existing track fits. For a split, the evidence comes from at least two waves.
- The [settings](../coordination/settings.toml) allow it, and this TIK is within `max_new_tracks`.

```bash
scripts/scope.py add <key> --outcome "<what it delivers>" --files "<files>" \
  --covers <sections> --from <track that gives them up> --reason "<evidence>"
```

- Leave out `--from` if nobody had those files or sections.
- If `add_track` is `"ask"`, don't wait for an answer. Suggest the track in the wave record, and give
  its sections to the closest track. Add it at the next TIK if the owner agrees.
- The track exists once the owner merges the TIK PR. INTEGRATOR gives it work, and COORDINATOR
  starts it.

To merge or retire a track, suggest it. INTEGRATOR asks the owner.

## Done criteria

- `scripts/scope.py check` has no errors and no section without a track.
- No two tracks share a section or a file, and no file lost its owner.
- Every change names its evidence, what moved, and which track gave it up.
- Tracks due for a review were reviewed.

**Review this role** after three waves. Retire it if scopes rarely change.

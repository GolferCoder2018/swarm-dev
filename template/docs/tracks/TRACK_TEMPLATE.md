# Adding a track

Add a track only for ongoing work that no existing track covers. For a single task,
assign it to the closest track.

1. Copy the block below to `docs/tracks/<TRACK>.md` and replace every placeholder.
2. Add the track to the [list](README.md) and the
   [ownership map](../track_ownership.toml). Use lowercase letters only for the key.
3. Run `python scripts/check_track_ownership.py --validate`.
4. Have the owner merge the change before the track edits anything.

```markdown
# Track <NAME> — <the outcome it delivers>

TOK. Key `<key>`. Follow the [common rules](README.md).

## Scope

- **Owns:** <files and tests>
- **Never:** <nearby work that belongs to another track>

## Done

- None yet.

## Queue

1. `<slug>` — <one outcome, and what it depends on>

## Gates

- <gate ID, what it blocks and who clears it, or none>

## Done criteria

- <input, action and expected result>
- <a failure case>

**Review this role** when <date or condition>.
```

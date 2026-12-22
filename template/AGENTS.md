# Working rules for agents

These rules apply to every agent. Your track brief adds the specifics.

## Scope

- Work on exactly one track. Follow its brief in `docs/tracks/<TRACK>.md`.
- Edit only files your track owns in `docs/track_ownership.toml`. If you need another
  file, stop and report it to INTEGRATOR.
- Build only what you were assigned. With no assignment, report that you are idle.
- Check the requirements in `docs/README.md` before designing a change.

## Publishing

- Never push to the main branch, merge or approve. The owner does that.
- Commit, push or open a PR only when asked.
- Every PR adds one progress file. See `docs/progress/README.md`.
- Leave shared status in `docs/roadmap.md` to RECORDER and INTEGRATOR.

## Never without the owner's explicit approval

Deploy, spend money, use credentials or real user data, change access, or delete data.
Never put secrets or personal data in Git.

## Reporting

- State each of these separately: implemented, tested locally, CI passed, merged,
  accepted, deployed.
- Say which checks you ran, which you skipped and what failed.
- A test against fake data is not proof that the live system works.

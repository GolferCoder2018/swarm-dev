# Agent coverage

Which track is responsible for each part of the spec. [SCOPE](tracks/SCOPE.md) keeps it up to
date at each TIK. Which files a track may edit is in the [ownership map](track_ownership.toml).

It lists every requirement, and every `##` section of the documents under `[agents]` in the
[settings](coordination/settings.toml).

## Now

Change this with `scripts/scope.py assign`. `Spec` is a number that changes when the section does,
so SCOPE knows to check that the track still fits.

| Section | Spec | Track | Reason |
| --- | --- | --- | --- |

- **Track:** the one that answers for it. Others may help. ARCHITECTURE and INTEGRATOR can cover a
  document section, but not a requirement.
- **None:** no agent needs to act on it. The reason says why.

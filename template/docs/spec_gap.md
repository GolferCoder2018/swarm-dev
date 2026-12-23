# Spec gap

How far the code is from the [requirements](requirements.md). FIDELITY measures it at each TIK,
RECORDER copies the result here, and INTEGRATOR decides what to do about each gap.

The spec is the target. When the code and the spec disagree, fix the code, unless the owner
decides that the target was wrong.

## Now

One row for each requirement. `Spec` is a number from `scripts/spec_gap.py status`. It changes when
the requirement does, so an old measurement can't pass for a new one.

| Requirement | Spec | Status | Evidence | Open since | Decision |
| --- | --- | --- | --- | --- | --- |

- **Met:** its check and its failure case pass. Give the test or record.
- **Partly met:** some of it works, or it used to work. Say what doesn't.
- **Not built:** no code does this yet.
- **Unverified:** nobody could check it. Say why.

Everything except Met is an open gap. A deferred gap stays open and counted until the code meets
the requirement or the owner changes it.

## Trend

`scripts/spec_gap.py record` adds one row for each TIK. Don't edit it by hand.

| TIK | Main | Total | Met | Open | Opened by spec | Opened by code | Closed by code | Closed by spec | Oldest |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

- **Opened by spec:** the target moved. This is normal after a new decision.
- **Opened by code:** something that worked stopped working, or can't be confirmed any more.
- **Closed by code:** the loop is working.
- **Closed by spec:** the requirement changed or was removed. The owner should recognize the
  decision.

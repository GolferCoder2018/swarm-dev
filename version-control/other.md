# Version control: another system

> **Untested.** No real project has used this yet. Try it with something harmless first.

Any other way of tracking changes. Fill in this page before agents start.

## What the words mean here

The rest of the documents use Git words. In this project they mean:

| Word | Here |
| --- | --- |
| Main line | <where approved work lives> |
| Clone | <one separate working folder per track> |
| Branch | <how one task's changes are kept apart> |
| Start from the latest main | <command> |
| Commit | <command> |
| Push | <how others can see the work before it is approved> |
| Draft PR | <how the owner reviews it> |
| Rebase on main, or merge main in | <command> |
| CI passed | <where the result is, or `scripts/test.sh` passed on this exact version> |
| Merge | <how the owner approves it into the main line> |
| Ownership check | `python scripts/check_track_ownership.py --changes changes.txt` |

## What the scripts check for you

File ownership, from a list of changes. The scripts read this folder and can't tell whether it
matches the main line, so keep it up to date. COORDINATOR checks everything else, and adds
`--seen "<what it saw>"` to those steps in `scripts/wave.py`.

## Set it up

1. Fill in the table above.
2. Have your system list a task's changes, one per line, as `A`, `M` or `D`, a space and the path.
3. Keep `.coordination/`, secrets and build output out of it.
4. To let the scripts read your main line, add a class to `scripts/version_control.py`.

## Keep agents off the main line

<How your system stops an agent from changing the main line, or how you would notice.>

Set `blocked_by` in the [settings](../template/docs/coordination/settings.toml) to `"host"` once this is in place. The
scripts can't check it, so test it yourself.

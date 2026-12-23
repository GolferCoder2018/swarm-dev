# Version control: Perforce

> **Untested.** No real project has used this yet. Try it with something harmless first.

Perforce P4, with the main line in a depot. *Written from Perforce's
[command reference](https://help.perforce.com/helix-core/server-apps/cmdref/current/Content/CmdRef/Home-cmdref.html)
on December 22, 2026.*

## What the words mean here

The rest of the documents use Git words. In this project they mean:

| Word | Here |
| --- | --- |
| Main line | The depot path in `main` in the [settings](../template/docs/coordination/settings.toml) |
| Clone | A workspace for each track, in a folder named `<project>-<track>` |
| Branch | A numbered pending changelist. Start its description with `[TRACK] <slug>`. |
| Start from the latest main | `p4 sync` |
| Commit | Nothing to do. Open files belong to the changelist. |
| Push | `p4 shelve -c <changelist>`, which stores the files on the server |
| Draft PR | The shelved changelist, with a review in P4 Code Review if you use it |
| Rebase on main, or merge main in | `p4 sync`, then `p4 resolve`, then shelve again |
| CI passed | Your CI is green for that shelved changelist. Without one, `scripts/test.sh` passed on it. |
| Merge | The owner submits it, such as with `p4 submit -e <changelist>` |
| Ownership check | `python scripts/check_track_ownership.py --changelist <changelist>` |

## What the scripts check for you

The latest submitted changelist, pages on the main line and file ownership. COORDINATOR checks
reviews, submits and CI, and adds `--seen "<what it saw>"` to those steps in `scripts/wave.py`.

## Set it up

1. Create a workspace that maps `main` to this folder, and sign in with `p4 login`.
2. Turn on the ignore file, so private records and build output stay out of the depot:

   ```bash
   p4 set P4IGNORE=.p4ignore
   ```

3. Preview with `p4 reconcile -n`, then add and submit the files. Submit is the owner's step.
4. Have your CI run `scripts/test.sh` on shelved changelists.

## Keep agents off the main line

Give agents their own P4 accounts with `open` access to the main line. They can edit and shelve,
but can't submit. Only the owner needs `write`.

Set `blocked_by` in the [settings](../template/docs/coordination/settings.toml) to `"host"` once this is in place. The
scripts can't check it, so test it yourself.

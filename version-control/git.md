# Version control: Git without GitHub

> **Untested.** No real project has used this yet. Try it with something harmless first.

Git on this computer, or on a host the scripts can't read, such as GitLab or Bitbucket.

## What the words mean here

The rest of the documents use Git words. In this project they mean:

| Word | Here |
| --- | --- |
| Main line | The `main` branch |
| Clone | A Git clone for each track, named `<repo>-<track>` |
| Branch | A Git branch, `<track>/<slug>` |
| Start from the latest main | `git fetch origin`, then `git switch -c <track>/<slug> origin/main` |
| Commit | `git commit`, as often as you like |
| Push | `git push` to the shared repository |
| Draft PR | Your host's draft review. Without a host, a pushed branch and a final report. |
| Rebase on main, or merge main in | `git rebase origin/main` before review, `git merge origin/main` after |
| CI passed | Your own CI is green. Without one, `scripts/test.sh` passed on that exact commit. |
| Merge | The owner merges the branch into `main` |
| Ownership check | `python scripts/check_track_ownership.py --base origin/main`, or `--base main` without a shared repository |

## What the scripts check for you

The latest main and file ownership. COORDINATOR checks reviews, merges and CI, and adds
`--seen "<what it saw>"` to those steps in `scripts/wave.py`.

## Set it up

1. Give the clones one shared repository. On a single computer, a bare one is enough:

   ```bash
   git init --bare -b main ../<repo>.git
   git remote add origin ../<repo>.git
   git push origin main
   ```

2. Agents on other computers need a repository they can reach over the network.
3. If your host has CI, have it run `scripts/test.sh` and the ownership check.

## Keep agents off the main line

Use your host's branch protection. A bare repository on your own computer has none, so check that
`main` changed only when you merged.

Set `blocked_by` in the [settings](../template/docs/coordination/settings.toml) to `"host"` once this is in place. The
scripts can't check it, so test it yourself.

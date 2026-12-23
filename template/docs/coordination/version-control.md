# Version control: GitHub

Git, with reviews and CI on GitHub.

## What the words mean here

The rest of the documents use Git words. In this project they mean:

| Word | Here |
| --- | --- |
| Main line | The `main` branch on GitHub |
| Clone | A Git clone for each track, named `<repo>-<track>` |
| Branch | A Git branch, `<track>/<slug>` |
| Start from the latest main | `git fetch origin`, then `git switch -c <track>/<slug> origin/main` |
| Commit | `git commit`, as often as you like |
| Push | `git push`, which shares the branch |
| Draft PR | A draft pull request to `main` |
| Rebase on main, or merge main in | `git rebase origin/main` before the PR is open, `git merge origin/main` after |
| CI passed | The PR's checks are green for its latest commit |
| Merge | The owner merges the pull request |
| Ownership check | `python scripts/check_track_ownership.py --base origin/main`. CI runs it too. |

## What the scripts check for you

Everything: the latest main, CI results, merges and file ownership.

## Set it up

1. Create the repository, and give every agent's computer access to it.
2. Sign in with `gh auth login` wherever COORDINATOR runs.
3. Run `scripts/publishing.py check`.

## Keep agents off the main line

Protect the `main` branch, and require the `Tests` and `Track ownership` checks. GitHub may need a
paid plan for this in a private repository.

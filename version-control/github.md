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

> **Untested.** No real project has used this yet. Try it with something harmless first.

Everything: the latest main, CI results, merges and file ownership.

## Set it up

1. Create the repository, and give every agent's computer access to it.
2. Sign in with `gh auth login` wherever COORDINATOR runs.
3. Run `scripts/publishing.py check`.

## Keep agents off the main line

> **Untested.** No real project has used this yet. Try it with something harmless first.

GitHub can block a merge you didn't approve, or agents can just be told not to merge. Say which in
`[main_protection]` in the [settings](../template/docs/coordination/settings.toml).

| Repository | Can GitHub block it? |
| --- | --- |
| Public | Yes, on any plan |
| Private | Only on a [paid plan](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches). GitHub refuses the setting on a free one. |

To have GitHub block it, set `blocked_by = "host"`, then:

1. **Give agents their own account** with write access, and put its name in `agent_account`. It must
   not be an administrator, because administrators can get past the protection. Sign agents in with
   only that account. If they can also use yours, nothing here stops them.
2. **Protect `main`** in the repository's settings. Require a pull request with one approval, and
   dismiss approvals when new commits are pushed. Otherwise an agent could add commits after you
   approve.
3. **Require code owner review** if anyone else can push, and make yourself the owner of `*` in
   `.github/CODEOWNERS`. Without it, any of them can approve.
4. **Require the checks** `Tests` and `Track ownership`.
5. **Test it:**

   ```bash
   scripts/publishing.py protection
   ```

With `blocked_by = "rules"`, only `AGENTS.md` keeps agents from merging. Look at what was merged after
each wave.

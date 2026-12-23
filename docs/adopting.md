# Adopting the template

> **Untested.** No real project has used this yet. Try it with something harmless first.

You need a shared repository every agent can reach, and Python 3.11 or later for the checks. The
steps below use Git and GitHub. For anything else, start with
[version control](../version-control/README.md).

You also need a machine to deploy to, such as this computer or a VM, once there is something to run.

## Copy it

**New project:** use the [wizard](../wizard/README.md). It does the copying and most of the
filling in, so check its work and then go to [Turn it on](#turn-it-on).

**Existing project:** on a new branch, run this from its root with swarm-dev cloned next
to it.

```bash
cp -Rn ../swarm-dev/template/. .
```

`-n` keeps every file you already have. Merge those by hand, starting with `README.md`,
`.gitignore` and your CI. If you already have a test command, call it from
`scripts/test.sh`.

## Fill it in

Replace everything in `<angle brackets>`, in this order. Later steps depend on earlier
ones.

1. **North Star,** in `README.md`. Say what the project must never become.
2. **Repository guide.** Setup, layout and the rules every change must keep.
3. **Requirements.** Start with the few that matter most. FIDELITY can only measure code
   against something written down. Give each one a decision under **Decided in**. FIDELITY fills
   in `docs/spec_gap.md` at the first TIK.
4. **Roadmap and gates.** Give each item an acceptance check someone can observe.
5. **Tracks.** Start with two or three, split by module rather than by feature. Two tracks
   that often need the same file should be one track.
6. **Ownership map.** Replace the sample `api` and `web` tracks in
   `docs/track_ownership.toml`, their briefs and their rows in `docs/tracks/README.md`.
   Track keys use lowercase letters only. If your spec has more documents, list them under
   `[agents]` in the settings, so each section gets a responsible track.
7. **Version control.** On GitHub, there is nothing to do. Otherwise copy your system's page from
   [`version-control/`](../version-control/README.md#use-one) over
   `docs/coordination/version-control.md`, correct its link to `settings.toml`, and set
   `[version_control]` in the settings. Remove `.github/` if you don't use GitHub, and `.githooks/`
   if you don't use Git. For Perforce, rename `.gitignore` to `.p4ignore`.
8. **Coordination.** Set who may do what in `docs/coordination/settings.toml`. To use an
   assistant as your main contact, follow [its page](../assistants/README.md#use-one).
   To let agents publish without asking each time, run `scripts/publishing.py check` once the
   project is on GitHub, then `allow`.
   To remind agents of their job automatically, copy [the hook](../hooks/refresh.json) to
   `.codex/hooks.json` or `.claude/settings.json`.
9. **Machines.** Describe where it runs in `docs/coordination/targets.toml`, then run
   `scripts/targets.py check`.
10. **Tests.** Add your linters and tests to `scripts/test.sh`, with network access blocked.
11. **Security contact,** in `SECURITY.md`, and your own `LICENSE`.

## Turn it on

1. Stage your files and run the checks. With Git, they only see files it knows about.

   ```bash
   git add -A && scripts/setup.sh && scripts/test.sh
   ```

2. Merge the setup, or make the setup the first commit of a new project. The ownership
   check has nothing to enforce until the map is on your main branch.
3. Decide what stops a merge you didn't approve, and set `[main_protection]`. GitHub can block it in a
   public repository, or in a private one on a paid plan. Follow
   `docs/coordination/version-control.md`, then run `scripts/publishing.py protection`. If yours
   can't, wait for green CI before every merge, and look at what was merged after each wave.
4. Add a dependency audit to CI and your package manager to `.github/dependabot.yml`.
5. Create the state record with `scripts/wave.py init`, as described in
   `docs/coordination/state.md`.
6. Run `tik-1`. COORDINATOR starts FIDELITY, RECORDER, SCOPE and INTEGRATOR, one after the other. Merge the PR,
   and it starts the assigned tracks. Without an assistant, start each one yourself.

## Start smaller

You can add the parts one at a time. In order of value for effort:

1. North Star, document index, repository guide and one test command
2. Track briefs, the ownership map and its CI check
3. Progress files
4. INTEGRATOR and the TIK/TOK rhythm
5. FIDELITY, once you have enough requirements to drift from
6. RECORDER, once status updates start to fall behind
7. SCOPE, once some work has no clear owner. Until then, remove it from `tik` in the settings.
8. An assistant as COORDINATOR, once starting and checking agents takes too much of your time

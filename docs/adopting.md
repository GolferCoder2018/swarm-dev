# Adopting the workflow

You need a Git repository, CI and at least one written requirement. The checker needs
Python 3.11 or later and has no other dependencies.

1. **Copy the template.** On a new branch, copy [`template/`](../template/) into your
   repository root. Merge any file you already have by hand.
2. **Choose tracks.** Start with two or three, split by module rather than by feature.
   Two tracks that often need the same file should be one track. Keys use lowercase
   letters only.
3. **Map files.** Edit `docs/track_ownership.toml`. Replace the sample `api` and `web`
   tracks and list the files that several tracks must touch as hotspots.
4. **Write briefs.** Copy `docs/tracks/TRACK_TEMPLATE.md` for each track, delete the
   sample briefs and update the table in `docs/tracks/README.md`.
5. **Point at your requirements.** List them in `docs/README.md`. FIDELITY can only
   check code against something written down.
6. **Set priorities and gates.** Fill in `docs/roadmap.md` and `docs/decisions.md`.
7. **Check the setup.** Stage your files with `git add` first, because the check only
   sees files Git knows about.

   ```bash
   python scripts/check_track_ownership.py --validate
   ```

8. **Require the check.** Protect your main branch and require the `Track ownership`
   job. Without this, the check only advises. GitHub may need a paid plan for this on
   private repositories. If yours can't, wait for green CI before every merge.
9. **Run `tik-1`.** Start FIDELITY, then RECORDER, then INTEGRATOR. Merge the PR and
   start the assigned tracks.

## Start smaller

You can add the parts one at a time. In order of value for effort:

1. Track briefs, the ownership map and the CI check
2. Progress files
3. INTEGRATOR and the TIK/TOK rhythm
4. FIDELITY, once you have enough requirements to drift from
5. RECORDER, once status updates start to fall behind

# Track briefs

## Find your track

Your prompt names your track. If it doesn't, use the name of your clone folder,
`<repo>-<track>`. If that doesn't settle it, ask the owner. Never pick one yourself.

| Track | Key | Phase | Responsibility |
| --- | --- | --- | --- |
| [FIDELITY](FIDELITY.md) | none | TIK, stage 1 | Compare merged work with its specs. Read-only. |
| [RECORDER](RECORDER.md) | none | TIK, stage 2 | Bring status and queues up to date. |
| [INTEGRATOR](INTEGRATOR.md) | `integrator` | TIK, stage 3 | Decide, assign and own the map. |
| [ARCHITECTURE](ARCHITECTURE.md) | `architecture` | TOK | Write requirements. |
| [API](API.md) | `api` | TOK | Sample track. Replace it. |
| [WEB](WEB.md) | `web` | TOK | Sample track. Replace it. |

Use the [template](TRACK_TEMPLATE.md) to add a track.

## Do your work

FIDELITY, RECORDER and INTEGRATOR follow their own briefs. For TOK tracks:

1. Finish your open PR before starting anything new.
2. Take only your assignment from the latest wave record. If you have none, report that
   you are idle and stop.
3. Check the gates in your brief. An assignment can't clear one.
4. Work in your own clone, and never share a folder with another track. RECORDER and
   INTEGRATOR are the exception. They use one folder, one after the other.
5. Run all the checks, then the ownership check:

   ```bash
   scripts/test.sh
   python scripts/check_track_ownership.py --base origin/main
   ```

6. Add your [progress file](../progress/README.md).
7. Report the result and stop. Publish only if you were asked to.

A queue item is done when the brief lists it under **Done**, a PR from its branch has
merged, or its progress file is on main.

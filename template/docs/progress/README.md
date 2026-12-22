# Progress files

Every PR adds one file here instead of editing a shared status document. RECORDER
rolls merged files into the roadmap at the next TIK and moves them to `archive/`.

Name it `YYYY-MM-DD-<track>-<slug>.md`. Use the lowercase track key, and the same slug
as the queue item and branch. CI reads the track from this name.

```markdown
# <Title> — <track>

- **What changed:** <visible change and the modules touched>
- **Requirement:** <ID, or the documented behavior this restores>
- **Evidence actually run:** <checks and results, and what was skipped>
- **Remaining work:** <what this leaves open>
- **Gates:** <decisions or tracks this waits on, or none>
- **Deployment:** <none, or a link to the record>
- **Next action:** <the next step and who takes it>
```

INTEGRATOR's file for each TIK adds the
[wave record](../tracks/INTEGRATOR.md#wave-record).

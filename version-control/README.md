# Version control

The workflow needs separate workspaces, a way to propose a change, and an approved main line. Most
version control systems have all three under different names. Each page here says what the
workflow's words mean in one of them.

| System | Reads the main line | Checks file ownership | Checks reviews and CI | State |
| --- | --- | --- | --- | --- |
| [GitHub](github.md) | Yes | Yes, in CI too | Yes | Tested |
| [Git without GitHub](git.md) | Yes | Yes | By hand | Untested |
| [Perforce](perforce.md) | Yes | Yes | By hand | Untested |
| [Something else](other.md) | No | Yes, from a list of changes | By hand | Untested |

[Tested](../docs/features.md) means it did its job on a real project. The checking scripts themselves
are untested on every system.

"By hand" means COORDINATOR checks, then tells `scripts/wave.py` what it saw. The log keeps those
words.

## Use one

Choose it in the [wizard](../wizard/README.md), which copies its page into your project as
`docs/coordination/version-control.md` and sets `[version_control]` in the settings. In an existing
project, do both yourself.

## Add one

1. Copy the [blank page](other.md) to `version-control/<name>.md`, and fill it in from the system's
   own documentation.
2. To let the scripts read its main line, write a class like `Git` in
   [`version_control.py`](../template/scripts/version_control.py) and add it to `SYSTEMS`.
3. To check reviews and CI, write a class like `GitHub` in
   [`reviews.py`](../template/scripts/reviews.py) and add it to `SERVICES`.
4. Add it to the wizard's `SYSTEMS` in `questions.py`, and to the table above.

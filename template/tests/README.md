# Tests

Run everything with one command. The pre-push hook and CI use the same one.

```bash
scripts/test.sh
```

| Folder | Covers |
| --- | --- |
| `tests/workflow/` | This repository's own rules. Needs only Python 3.11 or later. |
| `tests/<track>/` | One track's code |

## Rules

- **Offline.** Never call a live service. Make the test runner block network access, so
  an accidental call fails. For pytest, use `pytest-socket` with `--disable-socket`.
- **Repeatable.** Use fixed dates, seeds and made-up data. Never use real user data.
- **Fast.** If the suite is too slow to run before every push, people will skip it.
- **Test the failure too.** Cover what happens when input is missing, wrong or late.
- **Mark planned changes.** If a test pins behavior that will change on purpose, add
  `TODO(<roadmap ID>)`.

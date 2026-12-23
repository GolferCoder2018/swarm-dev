# TIK 1 — integrator

A fictional record for a recipe-sharing app with `api` and `web` tracks. It shows what
RECORDER, SCOPE and INTEGRATOR leave behind for the next wave.

- **What changed:** Rolled up two merged PRs and planned the next TOK.
- **Evidence actually run:** Ownership and link checks. No application tests.
- **Deployment:** None.
- **Next action:** The owner reviews this PR. Merging it starts TOK.

## Record

- **Main commit covered:** `abc1234`
- **PR range:** #1 to #2
- **Updated:** roadmap status, API and WEB Done lists. Two progress files archived.
- **Unresolved:** None.

## Agents

SCOPE covered all four requirements and five architecture sections. No track was added.

- **Assigned:** R1, R2 and R4 to API. R3 to WEB.
- **None:** `architecture.md: Technology`. It records choices and asks nobody to act.
- **Considered:** a SEARCH track, because of F1. API has room for it, so it stays there.

## Findings

FIDELITY measured all four requirements. RECORDER copied them into `docs/spec_gap.md`, and
`scripts/spec_gap.py trend` says:

```text
TIK-1: 1/4 requirements met, at abc1234
Opened by spec: R2, R3, R4
Opened by code: —
Closed by code: —
Closed by spec: —
Still open: 3. Oldest: R2 (TIK-1)
```

FIDELITY compared the whole codebase with `docs/requirements.md` at `abc1234`. It ran the
offline tests and read the requirements in full. It skipped the live email service.
Next document: `docs/privacy.md`.

| ID | Finding | Decision | Reason and track |
| --- | --- | --- | --- |
| F1 | **Code drift, R2.** Deleted recipes still appear in search. The spec says they disappear at once. Reproduced with a test. | Assigned | Users can see deleted content. API. |
| F2 | **Stale document.** The roadmap lists photo upload as planned. It merged in #2. | Fixed | Corrected in this record. |
| F3 | **Missing requirement.** Search ignores accents. No document says it should. | Deferred | Harmless. Revisit when search is next changed. |

## Assignments

| Track | State | Requirements | Outcome, or reason for waiting | Files, including shared | Gate or next trigger |
| --- | --- | --- | --- | --- | --- |
| ARCHITECTURE | Idle | — | No requirement change is needed | — | A new feature request |
| API | Assigned | R2 | `api/deleted-search`: deleted recipes leave search in the same request | `src/api/`, `tests/api/` | None |
| WEB | Blocked | R3 | `web/email-login` needs a live email account | `src/web/`, `package.json` | G1: the owner approves the email provider |

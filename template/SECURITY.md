# Security

## Report a problem

Don't open a public issue. Contact <private channel> with the steps to reproduce it and
its likely impact. Expect a reply within <time>.

## Supported versions

<Which versions get fixes.>

## Rules for this repository

- Secrets live outside Git. `.env.example` lists the names, never the values.
- If a secret is committed, replace it. Deleting the file leaves it in the history.
- Update dependencies when Dependabot or the audit reports a problem.

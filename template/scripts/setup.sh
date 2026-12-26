#!/usr/bin/env bash
# Prepare a clone. Run once. Safe to run again.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

PYTHON="${PYTHON:-python3}"
if ! "$PYTHON" -c 'import tomllib' 2>/dev/null; then
  echo "setup: the repository checks need Python 3.11 or later." >&2
  echo "setup: install it, or set PYTHON, for example PYTHON=python3.12." >&2
  exit 1
fi

if [ -d .githooks ]; then
  git config core.hooksPath .githooks
  echo "setup: commit and push checks are on. Commits are checked for file ownership."
  echo "setup: pushes run scripts/test.sh."
else
  echo "setup: run scripts/test.sh yourself before you share work."
fi

# Add your project's setup here, such as installing locked dependencies.

echo "setup: done"

#!/usr/bin/env bash
# Run every check. The pre-push hook and CI both use this script.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

PYTHON="${PYTHON:-python3}"
if ! "$PYTHON" -c 'import tomllib' 2>/dev/null; then
  echo "test: needs Python 3.11 or later. Set PYTHON, for example PYTHON=python3.12." >&2
  exit 1
fi

echo "== Repository rules"
"$PYTHON" -B -m unittest discover -s tests/workflow
"$PYTHON" scripts/check_track_ownership.py --validate
"$PYTHON" scripts/check_links.py
"$PYTHON" scripts/spec_gap.py check
"$PYTHON" scripts/scope.py check

# Add your project's linters and tests here. Block network access in them.
echo "== Project tests"
echo "None yet. Add them to scripts/test.sh."

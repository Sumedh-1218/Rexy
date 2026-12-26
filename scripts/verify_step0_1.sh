#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python=server/.venv/Scripts/python.exe
if [[ ! -x "$python" ]]; then python=server/.venv/bin/python; fi
if [[ ! -x "$python" ]]; then
  echo "Missing server environment. Follow the setup steps in README.md." >&2
  exit 1
fi
exec "$python" scripts/verify.py "$@"

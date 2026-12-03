#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"

if [[ ! -f pyproject.toml ]]; then
  printf '%s\n' "Error: run this script from a project containing pyproject.toml." >&2
  exit 1
fi

if [[ ! -x .venv/bin/python ]]; then
  if [[ -e .venv ]]; then
    printf '%s\n' "Error: .venv exists but is not a usable virtual environment; inspect it before changing it." >&2
    exit 1
  fi
  python3 -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e '.[dev]'

printf '\n%s\n' "Setup complete. Recommended next commands:"
printf '%s\n' "  source .venv/bin/activate"
printf '%s\n' "  make test"
printf '%s\n' "  make lint"

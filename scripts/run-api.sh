#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd -- "$script_dir/.."

if [[ -x .venv/bin/python ]]; then
    python_path='.venv/bin/python'
elif [[ "${OSTYPE:-}" == msys* || "${OSTYPE:-}" == cygwin* ]] && [[ -f .venv/Scripts/python.exe ]]; then
    python_path='.venv/Scripts/python.exe'
else
    printf '%s\n' 'Missing a compatible .venv. Follow the installation steps in README.md first.' >&2
    exit 1
fi

export NAME_MATCHING_UI=0
printf '%s\n' 'Starting API only. Default Swagger URL: http://127.0.0.1:8000/docs'
printf '%s\n' 'Press Ctrl+C to stop. Extra Uvicorn arguments may be supplied after this script.'
exec "$python_path" -B -m uvicorn app.main:app --host 127.0.0.1 --port 8000 "$@"

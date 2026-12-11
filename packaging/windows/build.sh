#!/usr/bin/env bash
set -euo pipefail

if ! command -v cygpath >/dev/null || ! command -v pwsh.exe >/dev/null; then
    printf '%s\n' 'Run this script in Git Bash on Windows with PowerShell 7 on PATH.' >&2
    exit 1
fi

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec pwsh.exe -NoProfile -File "$(cygpath -w "$script_dir/build.ps1")" "$@"

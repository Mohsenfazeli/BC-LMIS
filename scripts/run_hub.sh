#!/usr/bin/env bash
# Run a BC-LMIS data-hub command from the repository root.
set -euo pipefail
cd "$(dirname "$0")/.."
python -m bc_lmis "$@"

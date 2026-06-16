#!/bin/bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"

JOBS="${JOBS:-8}"

python run_checks.py --type MMCIF --checks dict --jobs "$JOBS"

#!/bin/bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"

JOBS="${JOBS:-8}"
CHECK_DIR="${CHECK_DIR:-data/check_output_files}"

if ! python run_checks.py --type MMCIF --checks dict --jobs "$JOBS"; then
  echo "CifCheck reported failures; continuing to validate diag logs..." >&2
fi

python validate_dict_check_output.py --check-dir "$CHECK_DIR"

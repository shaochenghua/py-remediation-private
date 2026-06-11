#!/bin/bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"

python update_atom_names_in_entries.py
python run_checks.py --type MMCIF

#!/bin/bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"

python commit_ccds_to_cvs.py --list_file data/cvs_to_commit_file_lists/ccd_files.txt
python commit_prds_to_cvs.py

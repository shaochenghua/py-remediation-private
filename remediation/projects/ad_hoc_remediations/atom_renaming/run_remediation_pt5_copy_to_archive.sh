#!/bin/bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"

mkdir -p data/check_output_files

python add_updated_entry_files_to_archive.py --copy_to_archive | tee data/check_output_files/archive_copy.log

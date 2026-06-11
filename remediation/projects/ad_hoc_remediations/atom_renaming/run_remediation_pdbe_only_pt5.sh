#!/bin/bash
set -e

# Dry run first (default — no --copy_to_archive):
python add_updated_entry_files_to_archive.py | tee data/check_output_files/archive_copy_dryrun.log

# Uncomment to kill workflows and copy to archive after reviewing dry run:
# python add_updated_entry_files_to_archive.py --copy_to_archive | tee data/check_output_files/archive_copy.log

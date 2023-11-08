#!/bin/bash
set -e

python add_updated_entry_files_to_OneDep.py --copy_to_archive > data/check_output_files/archive_copy.log

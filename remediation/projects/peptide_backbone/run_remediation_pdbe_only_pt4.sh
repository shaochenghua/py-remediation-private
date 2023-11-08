#!/bin/bash
set -e

python commit_ccds_to_cvs.py --list_file data/cvs_to_commit_file_lists/peptide_ccd_files.txt
python commit_prds_to_cvs.py

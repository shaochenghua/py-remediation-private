#!/bin/bash
set -e

python commit_ccds_to_cvs.py --list_file data/cvs_to_commit_file_lists/ccd_list_to_commit.txt --commit_message "PTM remediation - Update names and parents"

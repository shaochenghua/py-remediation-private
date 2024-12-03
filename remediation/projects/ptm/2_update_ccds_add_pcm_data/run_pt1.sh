#!/bin/bash
set -e

python add_ptm_data_to_ccds.py
python create_lists_to_cvs_commit.py
python run_checks.py

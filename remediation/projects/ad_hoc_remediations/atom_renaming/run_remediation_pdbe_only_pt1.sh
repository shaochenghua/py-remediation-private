#!/bin/bash
set -e

python update_atom_naming_in_ccds.py
python update_atom_names_in_prds.py
python run_checks.py --type CCD
python run_checks.py --type PRD
python create_lists_to_cvs_commit.py

#!/bin/bash
set -e

python copy_ccds_affected_to_local.py
python create_lists_to_cvs_commit.py
python create_template_output_summary.py
python update_ccd_names_and_synonyms.py
python update_parent_one_letter_code.py
python update_parent_three_letter_code.py
python update_ccds_to_obsolete.py
python run_checks.py

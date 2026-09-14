#!/bin/bash
set -e

AUDIT_ARGS=(
  --annotator "${ANNOTATOR:-MGB}"
  --processing-site "${PROCESSING_SITE:-PDBE}"
  --details "${AUDIT_DETAILS:-PTM remediation}"
)

python copy_ccds_affected_to_local.py
python create_lists_to_cvs_commit.py
python create_template_output_summary.py
python update_ccd_names_and_synonyms.py "${AUDIT_ARGS[@]}"
python update_parent_one_letter_code.py "${AUDIT_ARGS[@]}"
python update_parent_three_letter_code.py "${AUDIT_ARGS[@]}"
python run_checks.py

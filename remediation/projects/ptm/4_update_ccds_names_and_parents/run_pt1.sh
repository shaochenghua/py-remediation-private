#!/bin/bash
set -e

AUDIT_ARGS=(
  --annotator "${ANNOTATOR:-MGB}"
  --processing-site "${PROCESSING_SITE:-PDBE}"
  --details "${AUDIT_DETAILS:-PTM remediation}"
)

CCD_ARGS=()
if [[ -n "${CCD:-}" ]]; then
  CCD_ARGS=(--ccd "${CCD}")
fi

python copy_ccds_affected_to_local.py "${CCD_ARGS[@]}"
python create_lists_to_cvs_commit.py
python create_template_output_summary.py
python update_ccd_names_and_synonyms.py "${AUDIT_ARGS[@]}" "${CCD_ARGS[@]}"
python update_parent_one_letter_code.py "${AUDIT_ARGS[@]}" "${CCD_ARGS[@]}"
python update_parent_three_letter_code.py "${AUDIT_ARGS[@]}" "${CCD_ARGS[@]}"
python run_checks.py

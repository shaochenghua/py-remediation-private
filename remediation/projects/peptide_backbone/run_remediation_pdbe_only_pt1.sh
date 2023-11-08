#!/bin/bash
set -e

python add_backbone_annotation_to_ccd.py --exclude_non_peptide
python add_backbone_annotation_to_all_non_ccd_files.py --update_prds
python run_checks.py --type CCD
python run_checks.py --type PRD
python create_lists_to_cvs_commit.py

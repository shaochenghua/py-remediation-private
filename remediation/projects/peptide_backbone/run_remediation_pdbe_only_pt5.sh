#!/bin/bash
set -e

python add_backbone_annotation_to_ccd.py --exclude_peptide
python run_checks.py --type CCD

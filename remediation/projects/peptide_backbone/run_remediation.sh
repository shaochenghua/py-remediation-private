#!/bin/bash
set -e

python add_backbone_annotation_to_all_non_ccd_files.py
python run_checks.py --type MMCIF

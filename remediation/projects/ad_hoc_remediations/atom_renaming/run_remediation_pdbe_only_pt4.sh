#!/bin/bash
set -e

python update_atom_names_in_entries.py
python run_checks.py --type MMCIF

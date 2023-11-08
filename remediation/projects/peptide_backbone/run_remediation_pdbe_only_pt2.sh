#!/bin/bash
set -e

python add_updated_ccds_to_cvs.py --copy_to_archive
python add_updated_prds_to_cvs.py --copy_to_archive

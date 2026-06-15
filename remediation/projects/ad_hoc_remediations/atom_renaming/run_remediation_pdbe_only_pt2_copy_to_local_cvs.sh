#!/bin/bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"

python add_updated_ccds_to_cvs.py
python add_updated_prds_to_cvs.py

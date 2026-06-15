#!/bin/bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"

bash "$(dirname "${BASH_SOURCE[0]}")/run_remediation_pt4a_update_entries_locally.sh"

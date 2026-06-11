# Shared environment for atom_renaming bash scripts (source only).
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
export PY_REMEDIATION_ROOT="$(cd "$SCRIPT_DIR/../../../.." && pwd)"
export PYTHONPATH="${PY_REMEDIATION_ROOT}${PYTHONPATH:+:${PYTHONPATH}}"

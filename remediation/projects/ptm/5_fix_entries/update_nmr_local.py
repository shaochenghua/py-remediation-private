"""Local NMR remap without OneDep. Uses inventory + recipe CSVs.

Output names match OneDep staging: {dep_id}_STR.cif.NEW / _CS.cif.NEW / _MR.mr.NEW.
If --str is given, CS and MR are not remapped (same rule as OneDep: STR wins).

Example:
  python update_nmr_local.py --pdb-id 8QRX --str path/to/D_1292133649_nmr-data-str_P1.cif.V7
  python update_nmr_local.py --pdb-id 5MGQ --cs path/to/cs.cif --mr path/to/file.mr
"""

from __future__ import annotations

import argparse
import os
import sys

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "../../../.."))
if SCRIPT_DIR not in sys.path:
    sys.path.append(SCRIPT_DIR)
if REPO_ROOT not in sys.path:
    sys.path.append(REPO_ROOT)

from remediation.utils.fixes.update_nmr_files import run_on_local_file as run_nmr_local
from run_remediation_2026 import load_rel_entries, read_handling_data


def _row_for_pdb(pdb_id: str, inventory: pd.DataFrame) -> pd.Series:
    hits = inventory[inventory["entry_id"].str.upper() == pdb_id.upper()]
    if hits.empty:
        raise SystemExit(f"{pdb_id} not in inventory")
    return hits.iloc[0]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Local PTM NMR remap (no OneDep). Writes {dep_id}_STR/CS/MR files."
    )
    parser.add_argument("--pdb-id", required=True)
    parser.add_argument("--str")
    parser.add_argument("--cs")
    parser.add_argument("--mr")
    parser.add_argument(
        "--out-dir",
        default=os.path.join(SCRIPT_DIR, "data", "updated_nmr_files"),
    )
    args = parser.parse_args()

    if args.str and (args.cs or args.mr):
        print("STR given; skipping CS and MR")
        args.cs = None
        args.mr = None

    input_dir = os.path.join(SCRIPT_DIR, "data", "input_datasets")
    handling = read_handling_data(input_dir)
    inventory = load_rel_entries(input_dir)
    row = _row_for_pdb(args.pdb_id, inventory)
    dep_id = str(row.get("dep_id", "")).strip()
    if not dep_id:
        raise SystemExit(f"{args.pdb_id} has no dep_id in inventory")
    os.makedirs(args.out_dir, exist_ok=True)
    print(f"{args.pdb_id} -> {dep_id}")

    jobs = []
    if args.str:
        jobs.append(("STR", args.str, os.path.join(args.out_dir, f"{dep_id}_STR.cif.NEW")))
    if args.cs:
        jobs.append(("CS", args.cs, os.path.join(args.out_dir, f"{dep_id}_CS.cif.NEW")))
    if args.mr:
        jobs.append(("MR", args.mr, os.path.join(args.out_dir, f"{dep_id}_MR.mr.NEW")))

    if not jobs:
        parser.error("Provide --str, or --cs and/or --mr")

    for file_type, src, dest in jobs:
        updated = run_nmr_local(
            src, dest, args.pdb_id, row, handling, file_type=file_type
        )
        print(f"{file_type}: {'updated' if updated else 'unchanged'} -> {dest if updated else src}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

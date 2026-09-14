"""Copy updated PRD and PRDCC files into local ligand CVS.

Reads data/output_summaries/prd_summary_log.csv from update_prds.py and copies
from data/updated_prd_files/. Default is dry-run; --copy_to_cvs writes.
"""

import argparse
import os
import shutil
import sys

import pandas as pd
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

sys.path.append("../../../../")
from remediation.utils.ligand import get_prd_path, get_prdcc_path
from remediation.utils.fixes.update_prd_files import prdcc_filename

SUMMARY_LOG = os.path.join("data", "output_summaries", "prd_summary_log.csv")
PRD_DIR = os.path.join("data", "updated_prd_files")


def _copy_one(label, src, dest, copy_to_cvs):
    print(f"{label}: {src} -> {dest}")
    if not copy_to_cvs:
        return
    if not os.path.isfile(src):
        print(f"  skip, missing {src}")
        return
    shutil.copy2(src, dest)


def run(copy_to_cvs=False):
    if not os.path.isfile(SUMMARY_LOG):
        raise SystemExit(f"Missing {SUMMARY_LOG} (run update_prds.py --write first)")
    summary = pd.read_csv(SUMMARY_LOG, dtype=str, keep_default_na=False)
    if "prd_id" not in summary.columns:
        raise SystemExit(f"{SUMMARY_LOG} has no prd_id column")
    summary = summary.drop_duplicates(subset=["prd_id"], keep="last")

    prd_ids = summary.loc[summary["prd_updated"] == "Y", "prd_id"].tolist()
    prdcc_ids = summary.loc[summary["prdcc_updated"] == "Y", "prd_id"].tolist()
    if not prd_ids and not prdcc_ids:
        print("No PRD/PRDCC rows marked updated in prd_summary_log.csv")
        return

    cICommon = ConfigInfoAppCommon()
    for prd_id in sorted(prd_ids):
        _copy_one(
            prd_id,
            os.path.join(PRD_DIR, f"{prd_id}.cif"),
            get_prd_path(prd_id, cICommon),
            copy_to_cvs,
        )
    for prd_id in sorted(prdcc_ids):
        _copy_one(
            f"PRDCC_{prd_id[4:]}",
            os.path.join(PRD_DIR, prdcc_filename(prd_id)),
            get_prdcc_path(prd_id, cICommon),
            copy_to_cvs,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--copy_to_cvs",
        action="store_true",
        help="Copy updated PRDs and PRDCCs into local ligand CVS (default: dry-run)",
    )
    args = parser.parse_args()
    run(copy_to_cvs=args.copy_to_cvs)

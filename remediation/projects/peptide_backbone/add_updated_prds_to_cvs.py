"""Copy all updated PRD and PRDCC files to local CVS

Args:
    --copy_to_archive: Copy the updated file to CVS (if not set, performs dry run)
"""

import argparse
import shutil
import sys

import pandas as pd
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../")
from remediation.utils.ligand import get_prd_path, get_prdcc_path


def run(to_archive=False):

    # Get site OneDep config info
    cICommon = ConfigInfoAppCommon()

    prd_summary_df = pd.read_csv(
        "data/output_summaries/backbone_atom_rename_prd_summary.csv",
    )

    prd_ids_to_update = prd_summary_df["prd_id"].unique().tolist()

    for prd_id in prd_ids_to_update:

        row = prd_summary_df[prd_summary_df["prd_id"] == prd_id]
        update_prd = row["prd_updated"].values[0]
        update_prdcc = row["prdcc_updated"].values[0]

        if update_prd == "Y":
            updated_prd_path = f"data/updated_non_ccd_files/{prd_id}.cif"
            prd_cvs_path = get_prd_path(prd_id, cICommon)

            if to_archive:
                shutil.copy2(updated_prd_path, prd_cvs_path)

        if update_prdcc == "Y":
            updated_prdcc_path = f"data/updated_non_ccd_files/PRDCC_{prd_id[4:]}.cif"
            prdcc_cvs_path = get_prdcc_path(prd_id, cICommon)

            if to_archive:
                shutil.copy2(updated_prdcc_path, prdcc_cvs_path)


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()

    cmd_parser.add_argument(
        "--copy_to_archive",
        help="Copy files to archive, if not used it performs a dry run",
        action="store_true",
    )

    cmd_args = cmd_parser.parse_args()

    run(to_archive=cmd_args.copy_to_archive)

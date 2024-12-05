"""Copy all CCDs that have name or parent changes to local directory"""

import shutil
import sys

import pandas as pd

from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../../")
from remediation.utils.ligand import get_ccd_path


def run():
    """Runs main function of standalone script"""

    # Get site OneDep config info
    cICommon = ConfigInfoAppCommon()

    # Read all CSV input files
    df_names = pd.read_csv(
        "data/input_datasets/ccds_with_names_to_update.csv",
        dtype=str,
        keep_default_na=False,
        na_values=["_"],
    )
    df_parent_one_letter = pd.read_csv(
        "data/input_datasets/ccds_with_one_letter_codes_to_update.csv",
        dtype=str,
        keep_default_na=False,
        na_values=["_"],
    )
    df_parent_three_letters = pd.read_csv(
        "data/input_datasets/ccds_with_parents_to_update.csv",
        dtype=str,
        keep_default_na=False,
        na_values=["_"],
    )
    df_obsolete = pd.read_csv(
        "data/input_datasets/ccds_to_obsolete.csv",
        dtype=str,
        keep_default_na=False,
        na_values=["_"],
    )

    ccd_ids_list = (
        df_names["ccd_id"].unique().tolist()
        + df_parent_one_letter["ccd_id"].unique().tolist()
        + df_parent_three_letters["ccd_id"].unique().tolist()
        + df_obsolete["ccds_to_obsolete"].unique().tolist()
    )
    ccd_ids_list = sorted(set(ccd_ids_list))

    for ccd_id in ccd_ids_list:
        ccd_path = get_ccd_path(ccd_id, cICommon)
        shutil.copy2(ccd_path, f"data/updated_ccd_files/{ccd_id}.cif")


if __name__ == "__main__":
    run()

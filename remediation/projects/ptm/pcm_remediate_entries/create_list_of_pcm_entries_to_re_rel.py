"""Re-release entries that contain PCMs and no fixes need to be performed

This reads the full dataset of entries containing PCM data and returns a list of Dep_IDs
that need to be set for re-release this week by the site

Args:
    --week (int): Which week of the release rollout is it?

"""

import argparse
import sys

from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

import pandas as pd

# Local import
sys.path.append("../../../../")


def run(release_week):
    """Run main functionality of standalone script"""

    output_path = f"dep_ids_to_re-rel_week_{release_week}.txt"

    # Get full list of site dep_ids
    query_get_all_site_dep_ids = """
    SELECT Structure_ID
    FROM da_internal.database_2 d
    Where database_id = 'WWPDB'
    """

    site_dep_ids = WfDbApi().runSelectSQL(query_get_all_site_dep_ids)
    site_dep_ids = [item for sublist in site_dep_ids for item in sublist]

    df_entries = pd.read_csv(
        "data/ptm_remediation_list_of_affected_entries.csv",
        dtype=str,
        keep_default_na=False,
    )

    # Remove all rows which require more than re-release
    df_entries = df_entries[
        (df_entries["has_ccds_to_split"] == "N")
        & (df_entries["has_ccds_to_merge"] == "N")
        & (df_entries["has_ccds_to_replace"] == "N")
        & (df_entries["has_ccds_to_add_to_polypeptide"] == "N")
        & (df_entries["has_ccds_to_remove_from_polypeptide"] == "N")
        & (df_entries["has_ccds_to_rename"] == "N")
        & (df_entries["has_ccds_to_reparent"] == "N")
        & (df_entries["has_ccds_with_one_letter_code_change"] == "N")
        & (df_entries["has_prd_likely_affected"] == "N")
        & (df_entries["has_struct_conns_likely_to_remove"] == "N")
    ]

    # Filter by week number
    df_entries = df_entries[df_entries["week_number"] == release_week]

    # Filter by site dep_ids
    df_entries = df_entries[df_entries["dep_id"].isin(set(site_dep_ids))]

    dep_ids_to_re_rel = df_entries["dep_id"].unique().tolist()

    print(
        f"Creating re-release list, contains {len(dep_ids_to_re_rel)} PDB entries."
    )

    with open(output_path, "w") as file:
        for dep_id in dep_ids_to_re_rel:
            file.write(f"{dep_id}\n")


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()

    cmd_parser.add_argument(
        "--week",
        required=True,
        help="Which week of the PTM rollout is it?",
    )

    cmd_args = cmd_parser.parse_args()

    run(release_week=cmd_args.week)

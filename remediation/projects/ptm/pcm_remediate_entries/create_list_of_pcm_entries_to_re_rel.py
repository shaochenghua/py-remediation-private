"""Re-release entries that contain PCMs and no fixes need to be performed

This reads the full dataset of entries containing PCM data and returns a list of Dep_IDs
that need to be set for re-release this week by the site

Args:
    --site (str): wwPDB site that needs the list of entries to re-release
    --week (int): Which week of the release rollout is it?

"""

import argparse
import sys


import pandas as pd

# Local import
sys.path.append("../../../../")
from remediation.utils.site import select_sites


def run(release_week, run_site):
    """Run main functionality of standalone script"""

    site_ids = select_sites(run_site)

    output_path = f"dep_ids_to_re-rel_{run_site}_week_{release_week}.txt"

    df_entries = pd.read_csv(
        "data/ptm_remediation_list_of_affected_entries.csv",
        dtype=str,
        keep_default_na=False
    )

    # Remove all rows which require more than re-release
    df_entries = df_entries[(df_entries["has_ccds_to_split"] == "N")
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

    # Filter by Site ID and week number
    df_entries = df_entries[df_entries["process_site"].isin(site_ids)]
    df_entries = df_entries[df_entries["week_number"] == release_week]
    dep_ids_to_re_rel = df_entries["dep_id"].unique().tolist()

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

    cmd_parser.add_argument(
        "--site",
        required=True,
        help="Site at which the remediation script is being run",
    )

    cmd_args = cmd_parser.parse_args()

    run(release_week=cmd_args.week, run_site=cmd_args.site)

"""Initiates the PCM annotation of all entries

Args:
    --batch (int): Which batch of the PTM rollout is it?
    --week (int): Which week of the release rollout is it?
    --unrel_only: If set, run only on all unreleased site entries (excl. OBS and WDRN)

Logic
#####

1. Get all dep_ids
3. Read dataset containing list of all REL entries that need PCM annotation
4. Filter dataset by week/batch and site dep_ids
5. Make unique list of REL entries to run process on
6. Create empty list for missing_data_output
7. For DepID in DepID_LIST:
    - Run the functionality in add_pcm_data_to_mmcif.py
    - Assign result to variable missing_pcm_data_in_entry
    - Add DepID to missing_pcm_data_in_entry
    - If len(missing_pcm_data_in_entry) =! 0:
        - Join missing_data_in_entry to end of missing_data_output
8. If len(missing_data_in_output):
    - Write missing_data_output to csv


To do
#####

At the moment the pcm.py code points to the local folder storing the updated CCDs and
not the CVS ligand-dict-v3
    - Once CCDs are updated and released then this should be changed

"""

import argparse
import csv
import os
import pandas as pd
import sys

from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

# Local import
sys.path.append("../../../../")
from add_pcm_data_to_mmcif import ProteinModificationUtility


def run(release_batch, release_week, unrel_only):
    """Run main functionality of standalone script"""

    # Set output paths
    output_mmcif_dir = "data/output_mmcifs"
    output_missing_data_path = "data/output_missing_data/output_missing_data.csv"
    output_failed_entries_path = "data/output_missing_data/failed_entries_data.csv"

    unrel_status_to_keep = [
        "AUCO",
        "AUTH",
        "HOLD",
        "HPUB",
        "POLC",
        "PROC",
        "REFI",
        "REPL",
        "WAIT",
    ]

    # Get list of all dep_ids in site
    query_get_all_site_depositions = """
    SELECT Structure_ID, pdb_id, status_code
    FROM da_internal.rcsb_status
    """

    site_dep_ids_and_status = WfDbApi().runSelectSQL(query_get_all_site_depositions)

    if unrel_only:
        entries_to_ann = [
            sublist[0]
            for sublist in site_dep_ids_and_status
            if (sublist[1] and sublist[2] in unrel_status_to_keep)
        ]

    else:
        site_dep_ids = [sublist[0] for sublist in site_dep_ids_and_status]

        # Obtain entry IDs to run PCM generation on
        df_entries = pd.read_csv(
            "data/ptm_remediation_list_of_affected_entries.csv",
            dtype=str,
            keep_default_na=False,
        )

        # Filter by batch/week
        if release_batch:
            df_entries = df_entries[df_entries["batch_number"] == release_batch]

        if release_week:
            df_entries = df_entries[df_entries["week_number"] == release_week]

        # Filter by site dep_ids
        df_entries = df_entries[df_entries["dep_id"].isin(set(site_dep_ids))]

        entries_to_ann = df_entries["dep_id"].unique().tolist()

    # Create missing data output file if it does not exist
    if not os.path.isfile(output_missing_data_path):
        with open(output_missing_data_path, "w", newline="") as file:
            col_names = [
                "Dep_ID",
                "Comp_id",
                "Modified_residue_id",
                "Type",
                "Category",
                "Position",
                "Polypeptide_position",
                "Comp_id_linking_atom",
                "Modified_residue_id_linking_atom",
                "First_instance_model_db_code",
            ]
            writer = csv.DictWriter(file, fieldnames=col_names)
            writer.writeheader()

    print(f"Starting remediation on {len(entries_to_ann)} PDB entries.")

    # Run PCM annotation for each entry
    for dep_id in entries_to_ann:
        print(f"Updating: {dep_id}")

        pcm = ProteinModificationUtility(dep_id)

        if not pcm.check_latest_model_exists():
            print(f"Failed to update: {dep_id}")

            with open(output_failed_entries_path, "a") as file:
                file.write(f"{dep_id}\n")

            continue

        pcm.set_mmcif_path_to_latest_model()
        pcm.set_output_path(f"{output_mmcif_dir}/{dep_id}_with_PCM.cif")
        missing_pcm_data = pcm.run()

        if missing_pcm_data is not None:
            missing_pcm_data = [{"Dep_ID": dep_id, **row} for row in missing_pcm_data]

            with open(output_missing_data_path, "a", newline="") as file:
                col_names = missing_pcm_data[0].keys()
                writer = csv.DictWriter(file, fieldnames=col_names)
                writer.writerows(missing_pcm_data)


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()

    cmd_parser.add_argument(
        "--batch",
        type=str,
        default=False,
        help="Which batch of the PTM rollout is it?",
    )

    cmd_parser.add_argument(
        "--week",
        type=str,
        default=False,
        help="Which week of the PTM rollout is it?",
    )

    cmd_parser.add_argument(
        "--unrel_only",
        default=False,
        help="Run only on all unreleased entries at site (excl. OBS and WDRN)",
        action="store_true",
    )

    cmd_args = cmd_parser.parse_args()

    # Either week, batch or unrel_only must be set
    if (
        cmd_args.week is False
        and cmd_args.batch is False
        and cmd_args.unrel_only is False
    ):
        cmd_parser.error(
            "At least one of --week, --batch or --unrel_only must be specified"
        )

    run(
        release_batch=cmd_args.batch,
        release_week=cmd_args.week,
        unrel_only=cmd_args.unrel_only,
    )

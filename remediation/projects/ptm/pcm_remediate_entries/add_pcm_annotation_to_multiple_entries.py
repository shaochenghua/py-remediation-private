"""Initiates the PCM annotation of all entries

Args:
    --week (int): Which week of the release rollout is it?
    --site_id (str): Which site is this being run at (PDBE, RCSB or PDBJ)

Logic
#####

1. Get site ID the script is run from
2. Get list of all possible process_site values for this site
3. Read dataset containing list of all REL entries that need PCM annotation
4. Filter dataset by release_week process_site to include only values for that site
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

# Local import
sys.path.append("../../../../")
from remediation.utils.site import select_sites
from add_pcm_data_to_mmcif import ProteinModificationUtility


def run(release_batch, release_week, run_site):
    """Run main functionality of standalone script"""

    # Set output paths
    output_mmcif_dir = "data/output_mmcifs"
    output_missing_data_path = "data/output_missing_data/output_missing_data.csv"
    output_failed_entries_path = "data/output_missing_data/failed_entries_data.csv"

    site_ids = select_sites(run_site)

    # Obtain entry IDs to run PCM generation on
    df_entries = pd.read_csv(
        "data/ptm_remediation_list_of_affected_entries.csv",
        dtype=str,
        keep_default_na=False,
    )

    # Filter by wwPDB site, release batch and week
    df_entries = df_entries[df_entries["process_site"].isin(site_ids)]

    if release_batch:
        df_entries = df_entries[df_entries["batch_number"] == release_batch]

    if release_week:
        df_entries = df_entries[df_entries["week_number"] == release_week]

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

    # Run PCM annotation for each entry
    for dep_id in entries_to_ann:
        print(f"Updating: {dep_id}")

        try:
            pcm = ProteinModificationUtility(dep_id)
            pcm.set_mmcif_path_to_latest_model()
            pcm.set_output_path(f"{output_mmcif_dir}/{dep_id}_with_PCM.cif")
            missing_pcm_data = pcm.run()

            if missing_pcm_data is not None:
                missing_pcm_data = [
                    {"Dep_ID": dep_id, **row} for row in missing_pcm_data
                ]

                with open(output_missing_data_path, "a", newline="") as file:
                    col_names = missing_pcm_data[0].keys()
                    writer = csv.DictWriter(file, fieldnames=col_names)
                    writer.writerows(missing_pcm_data)

        except AttributeError:
            print(f"Failed to update: {dep_id}")

            with open(output_failed_entries_path, "a") as file:
                file.write(f"{dep_id}\n")


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()

    cmd_parser.add_argument(
        "--site",
        required=True,
        help="Site at which the remediation script is being run",
        choices=["PDBE", "RCSB", "PDBJ"],
    )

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

    cmd_args = cmd_parser.parse_args()

    # Either week or batch must be set
    if cmd_args.week is False and cmd_args.batch is False:
        cmd_parser.error("At least one of --week or --batch must be specified")

    run(
        release_batch=cmd_args.batch, release_week=cmd_args.week, run_site=cmd_args.site
    )

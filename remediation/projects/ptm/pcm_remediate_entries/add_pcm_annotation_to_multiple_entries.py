"""Initiates the PCM annotation of all entries

This includes the annotation of REL and non-REL entries.

Args:
    --update_non_rel: Run annotation process on all non-REL entries
    --release_week (int): Which week of the release rollout is it?

Logic
#####

1. Get site ID the script is run from

2. Get list of all possible process_site values for this site

3. If --update_non_rel:
    - Run SQL query using OneDep DB tools to find all non-REL entries at site

4. Read dataset containing list of all REL entries that need PCM annotation
5. Filter dataset by release_week process_site to include only values for that site
6. Make unique list of REL entries to run process on

7. Create DepID_LIST by joining REL and non-REL entries

8. Create empty list for missing_data_output
9. For DepID in DepID_LIST:
    - Run the functionality in add_pcm_data_to_mmcif.py
    - Assign result to variable missing_pcm_data_in_entry
    - Add DepID to missing_pcm_data_in_entry

    - If len(missing_pcm_data_in_entry) =! 0:
        - Join missing_data_in_entry to end of missing_data_output

10. If len(missing_data_in_output):
    - Write missing_data_output to csv


To do
#####

At the moment the pcm.py code points to the local folder storing the updated CCDs
    - During release, it needs to point to the local CVS path

For testing, the standard peptide CCDs (incl. D-amino acids) need to be in the CCD
folder

Make sure that the script works for entries where site is blank

Make sure all the struct_conn symmetry items are in results

Add the following information to a more general README.md:

    - In the first week of rollout, the script should be run on non-REL entries, then it
    does not need to be run on non-REL entries again.

We will need to have a script that is run at the end of the remediation to check that
all the entries that should have PCM annotation do have it.

Double check that the type for release_week is the same in DF and arg

Add header row to missing_data 2d list
"""

import argparse
import csv
import pandas as pd
import sys

# Local import
sys.path.append("../../../../")
from remediation.utils.site import select_sites
from add_pcm_data_to_mmcif import ProteinModificationUtility


def run(release_week, run_site):
    """Run main functionality of standalone script"""

    output_mmcif_dir = "data/output_mmcifs"
    output_missing_data_path = "data/output_missing_data/output_missing_data.csv"

    site_ids = select_sites(run_site)

    # Obtain entry IDs to re-release this week
    df_entries = pd.read_csv(
        "data/ptm_remedation_list_of_affected_entries.csv", dtype=str
    )
    df_entries = df_entries[df_entries["process_site"].isin(site_ids)]
    df_entries = df_entries[df_entries["week_number"] == release_week]

    entries_to_ann = df_entries["dep_id"].unique().tolist()

    # Run PCM annotation for each entry
    missing_pcm_data = []
    for dep_id in entries_to_ann:
        print(f"Updating: {dep_id}")
        pcm = ProteinModificationUtility(dep_id)
        pcm.set_mmcif_path_to_latest_model()
        pcm.set_output_path(f"{output_mmcif_dir}/{dep_id}_with_PCM.cif")
        entry_missing_pcm_data = pcm.run()

        if entry_missing_pcm_data is not None:
            entry_missing_pcm_data = [
                {"Dep_ID": dep_id, **row} for row in entry_missing_pcm_data
            ]
            missing_pcm_data += entry_missing_pcm_data

    # Write missing data to csv
    if len(missing_pcm_data) != 0:
        with open(output_missing_data_path, "w", newline="") as file:
            col_names = missing_pcm_data[0].keys()
            writer = csv.DictWriter(file, fieldnames=col_names)
            writer.writeheader()
            writer.writerows(missing_pcm_data)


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

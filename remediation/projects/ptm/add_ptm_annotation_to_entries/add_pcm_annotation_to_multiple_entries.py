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

from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

# Local import
sys.path.append("../../../../")
from add_pcm_data_to_mmcif import ProteinModificationUtility

query_get_non_rel_entries = """
SELECT
    a.structure_id as dep_id,
    UPPER(a.status_code) as status_code,
    a.process_site
FROM
    da_internal.rcsb_status a
"""


def run(release_week, update_non_rel=False):
    """Run main functionality of standalone script"""

    output_mmcif_dir = "data/output_mmcifs"
    output_missing_data_path = "data/output_missing_data/output_missing_data.csv"

    # Not sure how to handle site information, so left for now
    site_ids = []

    status_to_include = [
        "REL",
        "AUTH",
        "HOLD",
        "HPUB",
        "REFI",
        "WAIT",
        "POLC",
        "PROC",
        "REPL",
    ]

    # Obtain non-REL entry IDs
    sql_entry_results = []
    if update_non_rel:
        sql_entry_results = WfDbApi().runSelectSQL(query_get_non_rel_entries)

    df_non_rel_entries = pd.DataFrame(
        sql_entry_results,
        columns=["structure_id", "status_code", "process_site"],
    )

    # Filter based on status
    df_non_rel_entries = df_non_rel_entries[
        df_non_rel_entries["status_code"].isin(status_to_include)
    ]

    # Obtain REL entry IDs to re-release this week
    df_rel_entries = pd.read_csv("data/all_REL_entries_containing_PCMs.csv")
    df_rel_entries = df_rel_entries[df_rel_entries["process_site"].isin(site_ids)]
    df_rel_entries = df_rel_entries[df_rel_entries["release_week"] == release_week]

    entries_to_ann = (
        df_non_rel_entries["dep_id"].unique().tolist()
        + df_rel_entries["dep_id"].unique().tolist()
    )

    # Run PCM annotation for each entry
    missing_pcm_data = []
    for dep_id in entries_to_ann:
        pcm = ProteinModificationUtility(dep_id)
        pcm.set_mmcif_path_to_latest_model()
        pcm.set_output_path(f"{output_mmcif_dir}/{dep_id}_with_PCM.cif")
        entry_missing_pcm_data = pcm.run()

        if entry_missing_pcm_data is not None:
            entry_missing_pcm_data = [
                {"Dep_ID": dep_id,  **row} for row in entry_missing_pcm_data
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
        "--release_week",
        help="Which week of the release rollout is it?",
    )

    cmd_parser.add_argument(
        "--update_non_rel",
        action="store_true",
        help="Update unreleased entries",
    )

    cmd_args = cmd_parser.parse_args()

    run(release_week=cmd_args.release_week, update_non_rel=cmd_args.update_non_rel)

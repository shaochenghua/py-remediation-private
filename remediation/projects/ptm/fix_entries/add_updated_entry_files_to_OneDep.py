"""Copy all updated entry files to local archive

Args:
    --copy_to_archive: Copy the updated entry files to local archive
        (if not set, performs dry run)
"""
import argparse
import sys

import pandas as pd
from wwpdb.apps.wf_engine.engine.WFEapplications import killAllWF

# Local import
sys.path.append("../../../../")
from remediation.utils.mmcif import mmcifHandling


def run(to_archive=False):
    entry_summary_df = pd.read_csv(
        "data/logs/summary_log.csv",
    )

    # Remove any rows where no files need updating
    cols_to_filter_by = ["mmcif_updated", "str_updated", "cs_updated", "mr_updated"]
    entry_summary_df = entry_summary_df[
        entry_summary_df[cols_to_filter_by].eq("Y").any(axis=1)
    ]
    entries_to_update = entry_summary_df["dep_id"].unique().tolist()

    # Kill WF for all entries affected
    for dep_id in entries_to_update:
        kill_status = killAllWF(dep_id, "PTMAnnWFEKiller")
        if kill_status != "OK":
            print(f"{dep_id} being processed but could not be killed due to the error:")
            print(kill_status)
            print("Kill process manually and then rerun script")
            return None

    # For each entry, copy new files to archive
    for dep_id in entries_to_update:
        print(f"Starting to copy {dep_id}")
        row = entry_summary_df[entry_summary_df["dep_id"] == dep_id]

        ch = mmcifHandling(depID=dep_id)

        update_mmcif = row["mmcif_updated"].values[0]
        update_str = row["str_updated"].values[0]
        update_cs = row["cs_updated"].values[0]
        update_mr = row["mr_updated"].values[0]

        if update_mmcif == "Y":
            input_file_path = f"data/updated_non_ccd_files/{dep_id}_MMCIF.cif.NEW"
            ch.set_output_mmcif(output_path=input_file_path)

            if to_archive:
                ch.copy_output_to_next_model()

        if update_str == "Y":
            input_file_path = f"data/updated_non_ccd_files/{dep_id}_STR.cif.NEW"
            ch.set_output_mmcif(output_path=input_file_path)

            if to_archive:
                ch.copy_output_to_next_str()

        if update_cs == "Y":
            input_file_path = f"data/updated_non_ccd_files/{dep_id}_CS.cif.NEW"
            ch.set_output_mmcif(output_path=input_file_path)

            if to_archive:
                ch.copy_output_to_next_cs()

        if update_mr == "Y":
            input_file_path = f"data/updated_non_ccd_files/{dep_id}_MR.mr.NEW"
            ch.set_output_mmcif(output_path=input_file_path)

            if to_archive:
                ch.copy_output_to_next_mr()

        ch.remove_working_path()


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()

    cmd_parser.add_argument(
        "--copy_to_archive",
        help="Copy files to archive, if not used it performs a dry run",
        action="store_true",
    )

    cmd_args = cmd_parser.parse_args()

    run(to_archive=cmd_args.copy_to_archive)

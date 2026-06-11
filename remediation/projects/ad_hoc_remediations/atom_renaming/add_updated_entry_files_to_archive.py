"""Copy updated entry files to local archive.

Args:
    --copy_to_archive: Copy the updated entry files to local archive.
        If not set, performs a dry run (no workflow kill, no archive copy).
"""

import argparse
import sys

import pandas as pd
from wwpdb.apps.wf_engine.engine.WFEapplications import killAllWF

import path_setup  # noqa: F401
from remediation.utils.mmcif import mmcifHandling

from entry_rename_eval import ENTRY_UPDATED

SUMMARY_CSV = "data/output_summaries/atom_rename_entry_summary.csv"


def _files_to_copy(entry_id, row):
    files = []
    if row["mmcif_status"].values[0] == ENTRY_UPDATED:
        files.append(
            ("model", f"data/updated_entries/{entry_id}_MMCIF.cif.NEW", "copy_output_to_next_model")
        )
    if row["str_status"].values[0] == ENTRY_UPDATED:
        files.append(
            ("str", f"data/updated_entries/{entry_id}_STR.cif.NEW", "copy_output_to_next_str")
        )
    if row["cs_status"].values[0] == ENTRY_UPDATED:
        files.append(
            ("cs", f"data/updated_entries/{entry_id}_CS.cif.NEW", "copy_output_to_next_cs")
        )
    if row["mr_status"].values[0] == ENTRY_UPDATED:
        files.append(
            ("mr", f"data/updated_entries/{entry_id}_MR.mr.NEW", "copy_output_to_next_mr")
        )
    return files


def run(copy_to_archive=False):
    entry_summary_df = pd.read_csv(SUMMARY_CSV)

    entries_with_updates = entry_summary_df[
        (entry_summary_df["mmcif_status"] == ENTRY_UPDATED)
        | (entry_summary_df["str_status"] == ENTRY_UPDATED)
        | (entry_summary_df["cs_status"] == ENTRY_UPDATED)
        | (entry_summary_df["mr_status"] == ENTRY_UPDATED)
    ]["entry_id"].unique().tolist()

    if len(entries_with_updates) == 0:
        print("No entries with updated files to copy.")
        return

    if not copy_to_archive:
        print("DRY RUN — pass --copy_to_archive to kill workflows and copy files.")
        for entry_id in entries_with_updates:
            row = entry_summary_df[entry_summary_df["entry_id"] == entry_id]
            files = _files_to_copy(entry_id, row)
            if files:
                print(f"{entry_id}: would copy {len(files)} file(s)")
                for file_type, path, _method in files:
                    print(f"  - {file_type}: {path}")
        return

    for entry_id in entries_with_updates:
        kill_status = killAllWF(entry_id, "AtomRenameAnnWFEKiller")
        if kill_status != "OK":
            print(
                f"{entry_id} being processed but could not be killed due to the error:"
            )
            print(kill_status)
            print("Kill process manually and then rerun script")
            return None

    for entry_id in entries_with_updates:
        print(f"Starting to copy {entry_id}")
        row = entry_summary_df[entry_summary_df["entry_id"] == entry_id]
        ch = mmcifHandling(depID=entry_id)

        for _file_type, input_file_path, copy_method in _files_to_copy(entry_id, row):
            ch.set_output_mmcif(output_path=input_file_path)
            getattr(ch, copy_method)()

        ch.remove_working_path()


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()
    cmd_parser.add_argument(
        "--copy_to_archive",
        action="store_true",
        help="Kill workflows and copy updated files to archive",
    )
    cmd_args = cmd_parser.parse_args()
    run(copy_to_archive=cmd_args.copy_to_archive)

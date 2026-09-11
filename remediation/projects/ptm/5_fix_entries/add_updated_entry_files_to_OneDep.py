"""Copy updated entry files to the OneDep archive.

Without --copy_to_archive this is a dry-run: no workflow kill, no copy, no
deletion. With --copy_to_archive it kills workflows, copies staging files to
the next archive version, then deletes those local files so a later batch
cannot copy them again.

Reads data/output_summaries/summary_log.csv (written by run_remediation.py
and run_remediation_2026.py). Only entries that still have a local staging
file are copied.
"""
import argparse
import os
import sys
from datetime import datetime

import pandas as pd
from wwpdb.apps.wf_engine.engine.WFEapplications import killAllWF

sys.path.append("../../../../")
from remediation.utils.mmcif import mmcifHandling

SUMMARY_LOG = os.path.join("data", "output_summaries", "summary_log.csv")
ARCHIVE_COPY_LOG = os.path.join("data", "output_summaries", "archive_copy_log.csv")

FILE_SPECS = (
    (
        "mmcif_updated",
        os.path.join("data", "updated_mmcif_files", "{dep_id}_MMCIF.cif.NEW"),
        "copy_output_to_next_model",
        "get_next_model",
    ),
    (
        "str_updated",
        os.path.join("data", "updated_nmr_files", "{dep_id}_STR.cif.NEW"),
        "copy_output_to_next_str",
        "get_next_str",
    ),
    (
        "cs_updated",
        os.path.join("data", "updated_nmr_files", "{dep_id}_CS.cif.NEW"),
        "copy_output_to_next_cs",
        "get_next_cs",
    ),
    (
        "mr_updated",
        os.path.join("data", "updated_nmr_files", "{dep_id}_MR.mr.NEW"),
        "copy_output_to_next_mr",
        "get_next_mr",
    ),
)


def _staging_files(dep_id, row):
    files = []
    for col, path_tmpl, copy_method, dest_getter in FILE_SPECS:
        if str(row[col].values[0]) != "Y":
            continue
        files.append(
            {
                "col": col,
                "path": path_tmpl.format(dep_id=dep_id),
                "copy_method": copy_method,
                "dest_getter": dest_getter,
            }
        )
    return files


def _existing_staging(files):
    return [item for item in files if os.path.isfile(item["path"])]


def _append_copy_log(rows):
    if not rows:
        return
    os.makedirs(os.path.dirname(ARCHIVE_COPY_LOG), exist_ok=True)
    frame = pd.DataFrame(rows)
    header = not os.path.isfile(ARCHIVE_COPY_LOG) or os.path.getsize(ARCHIVE_COPY_LOG) == 0
    frame.to_csv(ARCHIVE_COPY_LOG, mode="a", index=False, header=header)
    print(f"Appended {len(rows)} row(s) to {ARCHIVE_COPY_LOG}")


def _log_row(dep_id, item, dest_path, status, message=""):
    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "dep_id": dep_id,
        "file_type": item["col"],
        "source_path": item["path"],
        "dest_path": dest_path or "",
        "status": status,
        "message": message,
    }


def run(to_archive=False):
    if not os.path.isfile(SUMMARY_LOG):
        raise FileNotFoundError(
            f"Summary log not found: {SUMMARY_LOG}. "
            "Run run_remediation_2026.py --write first."
        )
    entry_summary_df = pd.read_csv(SUMMARY_LOG)

    cols_to_filter_by = ["mmcif_updated", "str_updated", "cs_updated", "mr_updated"]
    entry_summary_df = entry_summary_df[
        entry_summary_df[cols_to_filter_by].eq("Y").any(axis=1)
    ]
    entries_to_update = entry_summary_df["dep_id"].unique().tolist()

    pending = []
    skipped_no_file = []
    for dep_id in entries_to_update:
        row = entry_summary_df[entry_summary_df["dep_id"] == dep_id]
        files = _existing_staging(_staging_files(dep_id, row))
        if files:
            pending.append((dep_id, files))
        else:
            skipped_no_file.append(dep_id)

    if skipped_no_file:
        print(
            f"Skipping {len(skipped_no_file)} dep_id(s) with no local staging file "
            f"(already copied, or log row without a .NEW file): "
            f"{', '.join(skipped_no_file)}"
        )

    if not pending:
        print("No local staging files to copy.")
        return

    if not to_archive:
        print("DRY RUN — pass --copy_to_archive to kill workflows, copy, then delete local files.")
        for dep_id, files in pending:
            print(f"{dep_id}: would copy {len(files)} file(s), then delete them")
            ch = mmcifHandling(depID=dep_id)
            try:
                for item in files:
                    dest_path = getattr(ch, item["dest_getter"])()
                    print(f"  {item['col']}: {item['path']} -> {dest_path}")
            finally:
                ch.remove_working_path()
        return

    ok_to_copy = []
    log_rows = []
    for dep_id, files in pending:
        kill_status = killAllWF(dep_id, "PTMAnnWFEKiller")
        if kill_status != "OK":
            print(f"{dep_id} workflow kill FAILED")
            print(kill_status)
            print("Kill process manually and then rerun script for this entry")
            for item in files:
                log_rows.append(
                    _log_row(dep_id, item, "", "workflow_kill_failed", str(kill_status))
                )
        else:
            print(f"{dep_id}: workflow kill OK")
            ok_to_copy.append((dep_id, files))

    for dep_id, files in ok_to_copy:
        print(f"Starting to copy {dep_id}")
        ch = mmcifHandling(depID=dep_id)
        try:
            for item in files:
                dest_path = getattr(ch, item["dest_getter"])()
                print(f"  {item['col']}: {item['path']} -> {dest_path}")
                if not os.path.isfile(item["path"]):
                    log_rows.append(
                        _log_row(
                            dep_id, item, dest_path, "missing_source", "staging file not found"
                        )
                    )
                    continue
                ch.set_output_mmcif(output_path=item["path"])
                copied = getattr(ch, item["copy_method"])()
                if copied:
                    os.remove(item["path"])
                    print(f"  deleted local {item['path']}")
                    log_rows.append(_log_row(dep_id, item, dest_path, "ok"))
                else:
                    log_rows.append(
                        _log_row(
                            dep_id,
                            item,
                            dest_path,
                            "copy_failed",
                            f"{item['copy_method']} returned False",
                        )
                    )
        finally:
            ch.remove_working_path()

    _append_copy_log(log_rows)


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()
    cmd_parser.add_argument(
        "--copy_to_archive",
        help="Kill workflows, copy staging files to archive, then delete them",
        action="store_true",
    )
    cmd_args = cmd_parser.parse_args()
    run(to_archive=cmd_args.copy_to_archive)

"""Copy updated entry files to local archive.

Args:
    --copy_to_archive: Copy the updated entry files to local archive.
        If not set, performs a dry run (no workflow kill, no archive copy).
"""

import argparse
import os

import pandas as pd
from wwpdb.apps.wf_engine.engine.WFEapplications import killAllWF

import path_setup  # noqa: F401
from remediation.utils.mmcif import mmcifHandling

from entry_rename_eval import ENTRY_UPDATED

SUMMARY_CSV = "data/output_summaries/atom_rename_entry_summary.csv"
ARCHIVE_COPY_SUMMARY_CSV = (
    "data/output_summaries/atom_rename_archive_copy_summary.csv"
)

_COPY_METHOD_TO_NEXT_PATH = {
    "copy_output_to_next_model": "get_next_model",
    "copy_output_to_next_str": "get_next_str",
    "copy_output_to_next_cs": "get_next_cs",
    "copy_output_to_next_mr": "get_next_mr",
}


def _archive_destination(ch, copy_method):
    """Resolve the next archive path for a copy_output_to_next_* method."""

    getter = _COPY_METHOD_TO_NEXT_PATH[copy_method]
    return getattr(ch, getter)()


def _files_to_copy(entry_id, row):
    files = []
    if row["mmcif_status"].values[0] == ENTRY_UPDATED:
        files.append(
            (
                "model",
                f"data/updated_entries/{entry_id}_MMCIF.cif.NEW",
                "copy_output_to_next_model",
            )
        )
    if row["str_status"].values[0] == ENTRY_UPDATED:
        files.append(
            (
                "str",
                f"data/updated_entries/{entry_id}_STR.cif.NEW",
                "copy_output_to_next_str",
            )
        )
    if row["cs_status"].values[0] == ENTRY_UPDATED:
        files.append(
            (
                "cs",
                f"data/updated_entries/{entry_id}_CS.cif.NEW",
                "copy_output_to_next_cs",
            )
        )
    if row["mr_status"].values[0] == ENTRY_UPDATED:
        files.append(
            (
                "mr",
                f"data/updated_entries/{entry_id}_MR.mr.NEW",
                "copy_output_to_next_mr",
            )
        )
    return files


def _result_row(entry_id, file_type, source_path, dest_path, status, message=""):
    return {
        "entry_id": entry_id,
        "file_type": file_type,
        "source_path": source_path,
        "dest_path": dest_path or "",
        "status": status,
        "message": message,
    }


def _write_copy_summary(result_rows, dry_run=False):
    os.makedirs(os.path.dirname(ARCHIVE_COPY_SUMMARY_CSV), exist_ok=True)
    pd.DataFrame(result_rows).to_csv(ARCHIVE_COPY_SUMMARY_CSV, index=False)
    mode = "dry run" if dry_run else "archive copy"
    print(f"\nWrote {mode} summary to {ARCHIVE_COPY_SUMMARY_CSV}")


def _print_copy_summary(result_rows, dry_run=False):
    by_entry = {}
    for row in result_rows:
        by_entry.setdefault(row["entry_id"], []).append(row)

    label = "Archive copy dry-run summary" if dry_run else "Archive copy summary"
    print(f"\n=== {label} ===")

    ok_entries = []
    failed_entries = []

    for entry_id in sorted(by_entry):
        rows = by_entry[entry_id]
        if all(r["status"] in ("ok", "planned") for r in rows):
            ok_entries.append(entry_id)
        else:
            failed_entries.append((entry_id, rows))

    ok_label = "would copy" if dry_run else "OK"
    print(f"{ok_label} ({len(ok_entries)}): {', '.join(ok_entries) or 'none'}")

    if failed_entries:
        print(f"FAILED ({len(failed_entries)}):")
        for entry_id, rows in failed_entries:
            print(f"  {entry_id}:")
            for row in rows:
                if row["status"] not in ("ok", "planned"):
                    detail = row["message"] or row["status"]
                    print(f"    - {row['file_type']}: {detail}")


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

    result_rows = []

    if not copy_to_archive:
        print("DRY RUN — pass --copy_to_archive to kill workflows and copy files.")
        print(
            "(Source files are mmCIFUtil-formatted in pt4; pt5 copies them to the "
            "next .V* archive path via mmcifHandling.)"
        )
        for entry_id in entries_with_updates:
            row = entry_summary_df[entry_summary_df["entry_id"] == entry_id]
            files = _files_to_copy(entry_id, row)
            if not files:
                continue
            print(f"{entry_id}: would copy {len(files)} file(s)")
            ch = mmcifHandling(depID=entry_id)
            try:
                for file_type, source_path, copy_method in files:
                    dest_path = _archive_destination(ch, copy_method)
                    print(f"  - {file_type}:")
                    print(f"      from: {source_path}")
                    print(f"      to:   {dest_path}")
                    if not os.path.isfile(source_path):
                        result_rows.append(
                            _result_row(
                                entry_id,
                                file_type,
                                source_path,
                                dest_path,
                                "missing_source",
                                "staging file not found",
                            )
                        )
                    else:
                        result_rows.append(
                            _result_row(
                                entry_id,
                                file_type,
                                source_path,
                                dest_path,
                                "planned",
                            )
                        )
            finally:
                ch.remove_working_path()
        if result_rows:
            _print_copy_summary(result_rows, dry_run=True)
            _write_copy_summary(result_rows, dry_run=True)
        return

    entries_ok_to_copy = []
    for entry_id in entries_with_updates:
        kill_status = killAllWF(entry_id, "AtomRenameAnnWFEKiller")
        if kill_status != "OK":
            print(f"{entry_id}: workflow kill FAILED")
            print(kill_status)
            row = entry_summary_df[entry_summary_df["entry_id"] == entry_id]
            for file_type, source_path, _copy_method in _files_to_copy(entry_id, row):
                result_rows.append(
                    _result_row(
                        entry_id,
                        file_type,
                        source_path,
                        "",
                        "workflow_kill_failed",
                        str(kill_status),
                    )
                )
        else:
            print(f"{entry_id}: workflow kill OK")
            entries_ok_to_copy.append(entry_id)

    for entry_id in entries_ok_to_copy:
        print(f"Starting to copy {entry_id}")
        row = entry_summary_df[entry_summary_df["entry_id"] == entry_id]
        ch = mmcifHandling(depID=entry_id)

        try:
            for file_type, input_file_path, copy_method in _files_to_copy(
                entry_id, row
            ):
                dest_path = _archive_destination(ch, copy_method)
                print(f"  {file_type}: {input_file_path} -> {dest_path}")

                if not os.path.isfile(input_file_path):
                    result_rows.append(
                        _result_row(
                            entry_id,
                            file_type,
                            input_file_path,
                            dest_path,
                            "missing_source",
                            "staging file not found",
                        )
                    )
                    continue

                ch.set_output_mmcif(output_path=input_file_path)
                copied = getattr(ch, copy_method)()
                if copied:
                    result_rows.append(
                        _result_row(
                            entry_id,
                            file_type,
                            input_file_path,
                            dest_path,
                            "ok",
                        )
                    )
                else:
                    result_rows.append(
                        _result_row(
                            entry_id,
                            file_type,
                            input_file_path,
                            dest_path,
                            "copy_failed",
                            f"{copy_method} returned False",
                        )
                    )
        finally:
            ch.remove_working_path()

    if result_rows:
        _print_copy_summary(result_rows, dry_run=False)
        _write_copy_summary(result_rows, dry_run=False)


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()
    cmd_parser.add_argument(
        "--copy_to_archive",
        action="store_true",
        help="Kill workflows and copy updated files to archive",
    )
    cmd_args = cmd_parser.parse_args()
    run(copy_to_archive=cmd_args.copy_to_archive)

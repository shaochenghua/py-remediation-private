"""Restore archive model mmCIF by copying a prior .V* file to the next version.

After a bad pt5 archive copy (e.g. V18), this rolls forward from the last good
version (e.g. V17) by writing it as the next version (e.g. V19). wwPDB archive
convention is to append versions, not delete the bad file.

Uses remediation.utils.mmcif.mmcifHandling (same PathInfo / copy pattern as pt5
and py-wwpdb_scripts mmCIF_handling).

Examples (run on OneDep from atom_renaming directory):

  # Dry run for one entry
  python data/cleanup_20260615/restore_archive_model_from_previous.py \\
      -e D_1000223683

  # Dry run for pt5 OK batch (448 entries)
  python data/cleanup_20260615/restore_archive_model_from_previous.py \\
      --entry-list data/cleanup_20260615/archive_restore_all_pt4_updated.txt

  # Apply restore (kills workflows, copies previous -> next model)
  python data/cleanup_20260615/restore_archive_model_from_previous.py \\
      --entry-list data/cleanup_20260615/archive_restore_all_pt4_updated.txt \\
      --restore_to_archive
"""

import argparse
import os
import re
import sys
from pathlib import Path

import pandas as pd
from wwpdb.apps.wf_engine.engine.WFEapplications import killAllWF

SCRIPT_DIR = Path(__file__).resolve().parent
ATOM_RENAMING_DIR = SCRIPT_DIR.parent.parent
sys.path.insert(0, str(ATOM_RENAMING_DIR))

import path_setup  # noqa: F401,E402

from remediation.utils.mmcif import mmcifHandling  # noqa: E402

DEFAULT_ENTRY_LIST = SCRIPT_DIR / "archive_restore_all_pt4_updated.txt"
RESTORE_SUMMARY_CSV = SCRIPT_DIR / "archive_model_restore_summary.csv"

_ARCHIVE_COPY_OK_RE = re.compile(r"^OK\s*\(\d+\):\s*(.+)$", re.M)
_ENTRY_ID_RE = re.compile(r"D_\d+")


def parse_archive_copy_log(text):
    """Extract deposition IDs from an 'Archive copy summary' OK (...) line."""

    match = _ARCHIVE_COPY_OK_RE.search(text)
    if not match:
        return []
    return sorted(set(_ENTRY_ID_RE.findall(match.group(1))))


def load_entry_ids(entry_list_path=None, archive_copy_log_path=None, single_entry=None):
    if single_entry:
        return [single_entry.strip()]

    if archive_copy_log_path:
        text = Path(archive_copy_log_path).read_text(encoding="utf-8", errors="replace")
        ids_from_log = parse_archive_copy_log(text)
        if not ids_from_log:
            raise SystemExit(
                f"No OK (...) entry list found in {archive_copy_log_path}"
            )
        return ids_from_log

    path = Path(entry_list_path or DEFAULT_ENTRY_LIST)
    if not path.is_file():
        raise SystemExit(f"Entry list not found: {path}")
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def model_version_from_path(path_info, file_path):
    """Return integer version number from an archive model path, or None."""

    if not file_path:
        return None
    _dep_id, _content, _fmt, _part, version = path_info.splitFileName(
        os.path.basename(file_path)
    )
    return version


def get_model_at_version(ch, version_id):
    """Resolve archive model path for a numeric or symbolic version id."""

    return ch.pathInfo.getModelPdbxFilePath(
        dataSetId=ch.depid,
        fileSource=ch.fileSource,
        versionId=str(version_id),
        mileStone=ch.mileStone,
    )


def restore_model_for_entry(entry_id, versions_back=1, restore_to_archive=False):
    """Copy model version (latest - versions_back) to the next archive version."""

    ch = mmcifHandling(depID=entry_id)
    try:
        latest_path = ch.get_latest_model()
        if not latest_path or not os.path.isfile(latest_path):
            return {
                "entry_id": entry_id,
                "status": "missing_latest",
                "latest_path": latest_path or "",
                "source_path": "",
                "dest_path": "",
                "message": "latest model not found",
            }

        latest_version = model_version_from_path(ch.pathInfo, latest_path)
        if latest_version is None:
            return {
                "entry_id": entry_id,
                "status": "bad_latest_name",
                "latest_path": latest_path,
                "source_path": "",
                "dest_path": "",
                "message": "could not parse latest version",
            }

        source_version = latest_version - versions_back
        if source_version < 1:
            return {
                "entry_id": entry_id,
                "status": "no_source_version",
                "latest_path": latest_path,
                "source_path": "",
                "dest_path": "",
                "message": (
                    f"latest is V{latest_version}; "
                    f"cannot go back {versions_back} version(s)"
                ),
            }

        source_path = get_model_at_version(ch, source_version)
        if not source_path or not os.path.isfile(source_path):
            return {
                "entry_id": entry_id,
                "status": "missing_source",
                "latest_path": latest_path,
                "source_path": source_path or "",
                "dest_path": "",
                "message": f"source V{source_version} not found",
            }

        dest_path = ch.get_next_model()
        dest_version = model_version_from_path(ch.pathInfo, dest_path)

        if not restore_to_archive:
            return {
                "entry_id": entry_id,
                "status": "planned",
                "latest_path": latest_path,
                "source_path": source_path,
                "dest_path": dest_path,
                "message": (
                    f"would copy V{source_version} -> V{dest_version} "
                    f"(latest V{latest_version} unchanged)"
                ),
            }

        kill_status = killAllWF(entry_id, "AtomRenameArchiveRestoreKiller")
        if kill_status != "OK":
            return {
                "entry_id": entry_id,
                "status": "workflow_kill_failed",
                "latest_path": latest_path,
                "source_path": source_path,
                "dest_path": dest_path,
                "message": str(kill_status),
            }

        ch.set_output_mmcif(output_path=source_path)
        copied = ch.copy_output_to_next_model()
        if copied:
            return {
                "entry_id": entry_id,
                "status": "ok",
                "latest_path": latest_path,
                "source_path": source_path,
                "dest_path": dest_path,
                "message": f"copied V{source_version} -> V{dest_version}",
            }

        return {
            "entry_id": entry_id,
            "status": "copy_failed",
            "latest_path": latest_path,
            "source_path": source_path,
            "dest_path": dest_path,
            "message": "copy_output_to_next_model returned False",
        }
    finally:
        ch.remove_working_path()


def print_summary(result_rows, restore_to_archive=False):
    ok = [r for r in result_rows if r["status"] in ("ok", "planned")]
    failed = [r for r in result_rows if r["status"] not in ("ok", "planned")]

    label = "Archive restore dry-run summary" if not restore_to_archive else "Archive restore summary"
    print(f"\n=== {label} ===")
    ok_label = "would restore" if not restore_to_archive else "OK"
    print(f"{ok_label} ({len(ok)}): {', '.join(r['entry_id'] for r in ok) or 'none'}")

    if failed:
        print(f"FAILED ({len(failed)}):")
        for row in failed:
            print(f"  {row['entry_id']}: {row['message']}")


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Restore archive model by copying a previous .V* file to the next "
            "version (standard wwPDB append, does not delete the bad version)."
        )
    )
    parser.add_argument(
        "-e",
        "--entry",
        help="Single deposition ID (e.g. D_1000223683)",
    )
    parser.add_argument(
        "--entry-list",
        help="Text file with one deposition ID per line",
    )
    parser.add_argument(
        "--from-archive-copy-log",
        help=(
            "Text file containing an 'OK (N): D_..., ...' archive copy summary "
            "line (e.g. ssh pdb-003.txt excerpt)"
        ),
    )
    parser.add_argument(
        "--versions-back",
        type=int,
        default=1,
        help="Copy latest minus N to next version (default: 1, e.g. V17 when latest is V18)",
    )
    parser.add_argument(
        "--restore_to_archive",
        action="store_true",
        help="Kill workflows and copy previous model to next archive version",
    )
    args = parser.parse_args()

    if args.versions_back < 1:
        raise SystemExit("--versions-back must be >= 1")

    entry_ids = load_entry_ids(
        entry_list_path=args.entry_list,
        archive_copy_log_path=args.from_archive_copy_log,
        single_entry=args.entry,
    )

    mode = "RESTORE" if args.restore_to_archive else "DRY RUN"
    print(f"{mode} — {len(entry_ids)} entries, versions_back={args.versions_back}")
    if not args.restore_to_archive:
        print("Pass --restore_to_archive to apply changes on OneDep.")

    result_rows = []
    for entry_id in entry_ids:
        row = restore_model_for_entry(
            entry_id,
            versions_back=args.versions_back,
            restore_to_archive=args.restore_to_archive,
        )
        result_rows.append(row)
        if len(entry_ids) <= 20 or row["status"] not in ("ok", "planned"):
            print(
                f"{row['entry_id']}: {row['status']} — "
                f"{row.get('source_path', '')} -> {row.get('dest_path', '')}"
            )
            if row["message"]:
                print(f"  {row['message']}")

    print_summary(result_rows, restore_to_archive=args.restore_to_archive)

    pd.DataFrame(result_rows).to_csv(RESTORE_SUMMARY_CSV, index=False)
    print(f"\nWrote summary to {RESTORE_SUMMARY_CSV}")


if __name__ == "__main__":
    main()

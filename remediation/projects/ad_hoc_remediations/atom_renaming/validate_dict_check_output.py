"""Validate pt4b CifCheck diag logs contain only acceptable transient errors."""

from __future__ import annotations

import argparse
import glob
import os
import sys

import pandas as pd

from dict_check_allowlist import (
    ACCEPTABLE_PARCHILD_CATEGORIES,
    ACCEPTABLE_PARCHILD_CHILD_ITEMS,
    ACCEPTABLE_PARCHILD_LINKS,
    ACCEPTABLE_KEY_ITEMS,
    NON_REL_ONLY_KEY_ITEMS,
    validate_diag_log_content,
)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CHECK_DIR = os.path.join(SCRIPT_DIR, "data", "check_output_files")
ENTRY_SUMMARY_CSV = os.path.join(
    SCRIPT_DIR, "data", "output_summaries", "atom_rename_entry_summary.csv"
)
SUMMARY_CSV = os.path.join(
    SCRIPT_DIR, "data", "output_summaries", "dict_check_validation_summary.csv"
)
UNEXPECTED_CSV = os.path.join(
    SCRIPT_DIR, "data", "output_summaries", "dict_check_unexpected_errors.csv"
)


def _entry_id_from_log_path(log_path: str) -> str:
    base = os.path.basename(log_path)
    return base.split("_MMCIF.cif.NEW-diag.log")[0]


def _load_entry_statuses(summary_csv: str) -> dict[str, str]:
    if not os.path.isfile(summary_csv):
        return {}
    summary_df = pd.read_csv(summary_csv)
    return dict(zip(summary_df["entry_id"], summary_df["status"]))


def validate_diag_logs(check_dir: str, summary_csv: str = ENTRY_SUMMARY_CSV) -> int:
    pattern = os.path.join(check_dir, "*_MMCIF.cif.NEW-diag.log")
    log_paths = sorted(glob.glob(pattern))

    if not log_paths:
        print(f"No diag logs found matching {pattern}", flush=True)
        return 1

    entry_statuses = _load_entry_statuses(summary_csv)
    if NON_REL_ONLY_KEY_ITEMS and not entry_statuses:
        print(
            f"Warning: entry summary not found at {summary_csv}; "
            f"{', '.join(sorted(NON_REL_ONLY_KEY_ITEMS))} errors will not be treated as acceptable.",
            flush=True,
        )

    summary_rows = []
    unexpected_rows = []
    ok_count = 0
    fail_count = 0
    clean_count = 0

    for log_path in log_paths:
        entry_id = _entry_id_from_log_path(log_path)
        entry_status = entry_statuses.get(entry_id)
        with open(log_path, encoding="utf-8", errors="replace") as handle:
            content = handle.read()

        if not content.strip():
            clean_count += 1
            summary_rows.append(
                {
                    "entry_id": entry_id,
                    "entry_status": entry_status,
                    "status": "clean",
                    "acceptable_error_count": 0,
                    "unexpected_error_count": 0,
                    "log_path": log_path,
                }
            )
            continue

        result = validate_diag_log_content(
            content, entry_id, log_path, entry_status=entry_status
        )
        if result.ok:
            ok_count += 1
            status = "acceptable_only"
        else:
            fail_count += 1
            status = "unexpected_errors"

        summary_rows.append(
            {
                "entry_id": entry_id,
                "entry_status": entry_status,
                "status": status,
                "acceptable_error_count": len(result.acceptable_errors),
                "unexpected_error_count": len(result.unexpected_errors),
                "log_path": log_path,
            }
        )

        for error in result.unexpected_errors:
            unexpected_rows.append(
                {
                    "entry_id": entry_id,
                    "entry_status": entry_status,
                    "headline": error.headline,
                    "error_text": error.normalized,
                    "log_path": log_path,
                }
            )

    os.makedirs(os.path.dirname(SUMMARY_CSV), exist_ok=True)
    pd.DataFrame(summary_rows).to_csv(SUMMARY_CSV, index=False)
    pd.DataFrame(unexpected_rows).to_csv(UNEXPECTED_CSV, index=False)

    total = len(log_paths)
    print(f"Validated {total} diag log(s) in {check_dir}", flush=True)
    print(f"  clean (no errors): {clean_count}", flush=True)
    print(f"  acceptable errors only: {ok_count}", flush=True)
    print(f"  unexpected errors: {fail_count}", flush=True)
    print(f"Summary: {SUMMARY_CSV}", flush=True)
    if unexpected_rows:
        print(f"Unexpected detail: {UNEXPECTED_CSV}", flush=True)

    return 1 if fail_count else 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Check pt4b CifCheck diag logs for only acceptable transient errors "
            "(see DICT_CHECK_ACCEPTABLE_ERRORS.md)."
        )
    )
    parser.add_argument(
        "--check-dir",
        default=DEFAULT_CHECK_DIR,
        help=f"Directory containing *_MMCIF.cif.NEW-diag.log files (default: {DEFAULT_CHECK_DIR})",
    )
    parser.add_argument(
        "--summary-csv",
        default=ENTRY_SUMMARY_CSV,
        help=(
            "pt4a entry summary CSV with entry_id and status columns "
            f"(default: {ENTRY_SUMMARY_CSV})"
        ),
    )
    parser.add_argument(
        "--list-allowlist",
        action="store_true",
        help="Print the acceptable parent links / categories / key items and exit.",
    )
    args = parser.parse_args()

    if args.list_allowlist:
        print("Acceptable PARCHILD parent links:")
        for link in sorted(ACCEPTABLE_PARCHILD_LINKS):
            print(f"  {link}")
        print("\nAcceptable PARCHILD child categories:")
        for category in sorted(ACCEPTABLE_PARCHILD_CATEGORIES):
            print(f"  {category}")
        print("\nAcceptable key items:")
        for item in sorted(ACCEPTABLE_KEY_ITEMS):
            print(f"  {item}")
        print("\nKey items acceptable only when entry status is not REL:")
        for item in sorted(NON_REL_ONLY_KEY_ITEMS):
            print(f"  {item}")
        print(f"\nAcceptable PARCHILD child items ({len(ACCEPTABLE_PARCHILD_CHILD_ITEMS)}):")
        for item in sorted(ACCEPTABLE_PARCHILD_CHILD_ITEMS):
            print(f"  {item}")
        return 0

    return validate_diag_logs(args.check_dir, summary_csv=args.summary_csv)


if __name__ == "__main__":
    sys.exit(main())

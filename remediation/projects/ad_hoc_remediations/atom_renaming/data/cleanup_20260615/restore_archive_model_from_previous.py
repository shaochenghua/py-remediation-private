"""Atom renaming cleanup wrapper for remediation.utils.restore_archive_from_previous.

Provides project-default paths for the 2026-06-15 archive rollback. For general use,
run remediation/utils/restore_archive_from_previous.py directly.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR.parent
ATOM_RENAMING_DIR = SCRIPT_DIR.parent.parent
sys.path.insert(0, str(ATOM_RENAMING_DIR))

import path_setup  # noqa: F401,E402

from remediation.utils.restore_archive_from_previous import main  # noqa: E402

DEFAULT_ENTRY_LIST = SCRIPT_DIR / "archive_restore_all_pt4_updated.txt"
DEFAULT_SUMMARY_CSV = DATA_DIR / "output_summaries" / "atom_rename_entry_summary.csv"
DEFAULT_OUTPUT_SUMMARY = SCRIPT_DIR / "archive_restore_summary.csv"


def _with_project_defaults(argv: list[str]) -> list[str]:
    args = list(argv)

    if not any(
        flag in args
        for flag in ("-e", "--entry", "--entry-list", "--from-archive-copy-log")
    ):
        args.extend(["--entry-list", str(DEFAULT_ENTRY_LIST)])

    if "--summary-csv" not in args and (
        "--include-from-summary" in args or "--include-pt5-file-types" in args
    ):
        args.extend(["--summary-csv", str(DEFAULT_SUMMARY_CSV)])

    if "--include-pt5-file-types" in args:
        args = [
            "--include-from-summary" if arg == "--include-pt5-file-types" else arg
            for arg in args
        ]

    if "--output-summary" not in args:
        args.extend(["--output-summary", str(DEFAULT_OUTPUT_SUMMARY)])

    return args


if __name__ == "__main__":
    main(_with_project_defaults(sys.argv[1:]))

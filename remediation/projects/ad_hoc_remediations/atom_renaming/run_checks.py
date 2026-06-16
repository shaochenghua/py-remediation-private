"""Run dict and misc checks

This can be performed on MMCIF, CCD or PRD files.

On PRD and CCD files, dict checks are performed
On MMCIF files, dict and/or misc checks are performed (see `--checks`). Only new misc check warnings/errors
are written to disc.

This is based on the script py-wwpdb_scripts/wwpdb/scripts/run_v5_checks.py
"""

import argparse
import os
import sys

import path_setup  # noqa: F401
from remediation.utils.checks import dict_cif_checker, misc_checker

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
UPDATED_ENTRIES_DIR = os.path.join(SCRIPT_DIR, "data", "updated_entries")
UPDATED_CCDS_DIR = os.path.join(SCRIPT_DIR, "data", "updated_ccds")
UPDATED_PRDS_DIR = os.path.join(SCRIPT_DIR, "data", "updated_prds")
CHECK_OUTPUT_DIR = os.path.join(SCRIPT_DIR, "data", "check_output_files")


def check_mmcifs(checks="all"):
    """Find output mmCIF files and run dict and/or misc checks on each."""

    if checks not in ("dict", "misc", "all"):
        raise ValueError("checks must be 'dict', 'misc', or 'all'")

    if not os.path.isdir(UPDATED_ENTRIES_DIR):
        return

    files_path_list = sorted(
        os.path.join(UPDATED_ENTRIES_DIR, item)
        for item in os.listdir(UPDATED_ENTRIES_DIR)
        if item.endswith("_MMCIF.cif.NEW")
    )

    run_dict = checks in ("dict", "all")
    run_misc = checks in ("misc", "all")
    total = len(files_path_list)

    if total == 0:
        print("No MMCIF files to check.", flush=True)
        return

    check_types = []
    if run_dict:
        check_types.append("dict")
    if run_misc:
        check_types.append("misc")
    print(
        f"Running {' and '.join(check_types)} checks on {total} MMCIF file(s)...",
        flush=True,
    )

    for index, file_path in enumerate(files_path_list, start=1):
        print(f"Checking ({index}/{total}): {file_path}", flush=True)
        if run_dict:
            d_checker = dict_cif_checker(file_path, first_block_only=True)
            d_checker.run()
        if run_misc:
            m_checker = misc_checker(file_path)
            m_checker.run()


def dict_check_cifs(file_type):
    """Find output CIF files and run dict checks on each."""

    if file_type == "CCD":
        new_files_dir = UPDATED_CCDS_DIR
        if not os.path.isdir(new_files_dir):
            return
        files_list = [
            item for item in os.listdir(new_files_dir) if item.endswith(".cif")
        ]
    elif file_type == "PRD":
        new_files_dir = UPDATED_PRDS_DIR
        if not os.path.isdir(new_files_dir):
            return
        files_list = [
            item for item in os.listdir(new_files_dir) if item.endswith(".cif")
        ]
    else:
        raise ValueError("File type does not match an accepted type")

    files_path_list = sorted(os.path.join(new_files_dir, file) for file in files_list)
    total = len(files_path_list)

    for index, file_path in enumerate(files_path_list, start=1):
        print(f"Checking ({index}/{total}): {file_path}", flush=True)
        checker = dict_cif_checker(file_path)
        checker.run()


def run(file_type, checks="all"):
    """Runs main function of standalone script."""

    os.makedirs(CHECK_OUTPUT_DIR, exist_ok=True)
    os.chdir(CHECK_OUTPUT_DIR)

    if file_type not in ["MMCIF", "CCD", "PRD", "ALL"]:
        raise ValueError("File type does not match an accepted type")

    if file_type in ["MMCIF", "ALL"]:
        check_mmcifs(checks=checks)
    if file_type in ["CCD", "ALL"]:
        dict_check_cifs("CCD")
    if file_type in ["PRD", "ALL"]:
        dict_check_cifs("PRD")

    cwd_files = os.listdir(".")
    for item in cwd_files:
        if item.endswith((".cif", ".cif.NEW")):
            os.remove(item)


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()
    cmd_parser.add_argument(
        "--type",
        choices=["MMCIF", "CCD", "PRD", "ALL"],
        help="Type of CIF file to perform checks on",
    )
    cmd_parser.add_argument(
        "--checks",
        choices=["dict", "misc", "all"],
        default="all",
        help=(
            "For MMCIF/ALL: run dictionary checks, misc checks, or both "
            "(default: all). Ignored for CCD/PRD."
        ),
    )
    cmd_args = cmd_parser.parse_args()
    run(file_type=cmd_args.type, checks=cmd_args.checks)

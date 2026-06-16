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
from concurrent.futures import ProcessPoolExecutor, as_completed

import path_setup  # noqa: F401
from remediation.utils.checks import dict_cif_checker, misc_checker

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
UPDATED_ENTRIES_DIR = os.path.join(SCRIPT_DIR, "data", "updated_entries")
UPDATED_CCDS_DIR = os.path.join(SCRIPT_DIR, "data", "updated_ccds")
UPDATED_PRDS_DIR = os.path.join(SCRIPT_DIR, "data", "updated_prds")
CHECK_OUTPUT_DIR = os.path.join(SCRIPT_DIR, "data", "check_output_files")


def _dict_check_worker(args):
    file_path, first_block_only, quiet = args
    rc = dict_cif_checker(file_path, first_block_only=first_block_only).run(quiet=quiet)
    return file_path, rc


def _mmcif_check_worker(args):
    file_path, run_dict, run_misc, check_output_dir, quiet = args
    os.chdir(check_output_dir)
    dict_rc = 0
    if run_dict:
        dict_rc = dict_cif_checker(file_path, first_block_only=True).run(quiet=quiet)
    if run_misc:
        misc_checker(file_path).run()
    return file_path, dict_rc


def _run_parallel_dict_checks(files_path_list, first_block_only, jobs):
    total = len(files_path_list)
    quiet = jobs > 1
    failed = []

    if jobs <= 1:
        for index, file_path in enumerate(files_path_list, start=1):
            print(f"Checking ({index}/{total}): {file_path}", flush=True)
            _, rc = _dict_check_worker((file_path, first_block_only, False))
            if rc != 0:
                failed.append((file_path, rc))
        return failed

    print(f"Using {jobs} parallel workers.", flush=True)
    task_args = [(file_path, first_block_only, quiet) for file_path in files_path_list]

    with ProcessPoolExecutor(max_workers=jobs) as executor:
        futures = [executor.submit(_dict_check_worker, args) for args in task_args]
        completed = 0
        for future in as_completed(futures):
            file_path, rc = future.result()
            completed += 1
            status = "OK" if rc == 0 else f"FAILED (exit {rc})"
            print(
                f"Completed ({completed}/{total}): {file_path} [{status}]",
                flush=True,
            )
            if rc != 0:
                failed.append((file_path, rc))

    return failed


def _run_parallel_mmcif_checks(files_path_list, run_dict, run_misc, jobs):
    total = len(files_path_list)
    quiet = jobs > 1
    failed = []

    if jobs <= 1:
        for index, file_path in enumerate(files_path_list, start=1):
            print(f"Checking ({index}/{total}): {file_path}", flush=True)
            _, dict_rc = _mmcif_check_worker(
                (file_path, run_dict, run_misc, CHECK_OUTPUT_DIR, False)
            )
            if run_dict and dict_rc != 0:
                failed.append((file_path, dict_rc))
        return failed

    print(f"Using {jobs} parallel workers.", flush=True)
    task_args = [
        (file_path, run_dict, run_misc, CHECK_OUTPUT_DIR, quiet)
        for file_path in files_path_list
    ]

    with ProcessPoolExecutor(max_workers=jobs) as executor:
        futures = [executor.submit(_mmcif_check_worker, args) for args in task_args]
        completed = 0
        for future in as_completed(futures):
            file_path, dict_rc = future.result()
            completed += 1
            if run_dict:
                status = "OK" if dict_rc == 0 else f"FAILED (exit {dict_rc})"
            else:
                status = "OK"
            print(
                f"Completed ({completed}/{total}): {file_path} [{status}]",
                flush=True,
            )
            if run_dict and dict_rc != 0:
                failed.append((file_path, dict_rc))

    return failed


def _report_failures(failed):
    if not failed:
        return 0

    print(f"\n{len(failed)} dict check(s) failed:", flush=True)
    for file_path, rc in sorted(failed):
        print(f"  {file_path} (exit {rc})", flush=True)
    return 1


def check_mmcifs(checks="all", jobs=1):
    """Find output mmCIF files and run dict and/or misc checks on each."""

    if checks not in ("dict", "misc", "all"):
        raise ValueError("checks must be 'dict', 'misc', or 'all'")

    if not os.path.isdir(UPDATED_ENTRIES_DIR):
        return 0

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
        return 0

    check_types = []
    if run_dict:
        check_types.append("dict")
    if run_misc:
        check_types.append("misc")
    print(
        f"Running {' and '.join(check_types)} checks on {total} MMCIF file(s)...",
        flush=True,
    )

    if run_dict and not run_misc:
        failed = _run_parallel_dict_checks(
            files_path_list, first_block_only=True, jobs=jobs
        )
    else:
        failed = _run_parallel_mmcif_checks(
            files_path_list, run_dict=run_dict, run_misc=run_misc, jobs=jobs
        )

    return _report_failures(failed)


def dict_check_cifs(file_type, jobs=1):
    """Find output CIF files and run dict checks on each."""

    if file_type == "CCD":
        new_files_dir = UPDATED_CCDS_DIR
        if not os.path.isdir(new_files_dir):
            return 0
        files_list = [
            item for item in os.listdir(new_files_dir) if item.endswith(".cif")
        ]
    elif file_type == "PRD":
        new_files_dir = UPDATED_PRDS_DIR
        if not os.path.isdir(new_files_dir):
            return 0
        files_list = [
            item for item in os.listdir(new_files_dir) if item.endswith(".cif")
        ]
    else:
        raise ValueError("File type does not match an accepted type")

    files_path_list = sorted(os.path.join(new_files_dir, file) for file in files_list)
    total = len(files_path_list)

    if total == 0:
        print(f"No {file_type} files to check.", flush=True)
        return 0

    print(f"Running dict checks on {total} {file_type} file(s)...", flush=True)
    failed = _run_parallel_dict_checks(
        files_path_list, first_block_only=False, jobs=jobs
    )
    return _report_failures(failed)


def run(file_type, checks="all", jobs=1):
    """Runs main function of standalone script."""

    os.makedirs(CHECK_OUTPUT_DIR, exist_ok=True)
    os.chdir(CHECK_OUTPUT_DIR)

    if file_type not in ["MMCIF", "CCD", "PRD", "ALL"]:
        raise ValueError("File type does not match an accepted type")

    exit_code = 0

    if file_type in ["MMCIF", "ALL"]:
        exit_code = max(exit_code, check_mmcifs(checks=checks, jobs=jobs))
    if file_type in ["CCD", "ALL"]:
        exit_code = max(exit_code, dict_check_cifs("CCD", jobs=jobs))
    if file_type in ["PRD", "ALL"]:
        exit_code = max(exit_code, dict_check_cifs("PRD", jobs=jobs))

    cwd_files = os.listdir(".")
    for item in cwd_files:
        if item.endswith((".cif", ".cif.NEW")):
            os.remove(item)

    return exit_code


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
    cmd_parser.add_argument(
        "--jobs",
        type=int,
        default=1,
        help=(
            "Number of parallel workers for dict checks (default: 1). "
            "CifCheck output is suppressed when jobs > 1."
        ),
    )
    cmd_args = cmd_parser.parse_args()

    if cmd_args.jobs < 1:
        cmd_parser.error("--jobs must be at least 1")

    sys.exit(run(file_type=cmd_args.type, checks=cmd_args.checks, jobs=cmd_args.jobs))

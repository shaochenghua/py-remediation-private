"""Run dict and misc checks on backbone annotation files

This can be performed on MMCIF, CCD or PRD files.

On PRD and CCD files, dict checks are performed
On MMCIF files, dict and misc checks are performed. Only new misc check warnings/errors
are written to disc.

This is based on the script py-wwpdb_scripts/wwpdb/scripts/run_v5_checks.py
"""

import argparse
import os
import sys

# Local import
sys.path.append("../../../")
from remediation.utils.checks import dict_cif_checker, misc_checker


def check_mmcifs():
    """Find backbone remediation output mmCIF files and run dict/misc checks on each

    Returns:
        Output log files written to disk
    """

    new_mmcifs_dir = "../updated_non_ccd_files/"
    entries = os.listdir(new_mmcifs_dir)
    files_path_list = [
        new_mmcifs_dir + item for item in entries if item.endswith("_MMCIF.cif.NEW")
    ]

    for f in files_path_list:
        print("Checking: ", f)

        d_checker = dict_cif_checker(f, first_block_only=True)
        d_checker.run()

        m_checker = misc_checker(f)
        m_checker.run()


def dict_check_cifs(file_type):
    """Find backbone remediation output CIF files and run dict/misc checks on each

    Args:
        file_type (str): File type of CIF (CCD or PRD)

    Returns:
        Output log files written to disk
    """

    if file_type == "CCD":
        new_files_dir = "../updated_ccd_files/"
        files_list = os.listdir(new_files_dir)
    elif file_type == "PRD":
        new_files_dir = "../updated_non_ccd_files/"
        files_list = os.listdir(new_files_dir)
        files_list = [item for item in files_list if item.startswith("PRD")]
    else:
        raise ValueError("File type does not match an accepted type")

    files_path_list = [new_files_dir + file for file in files_list]

    for f in files_path_list:
        print("Checking: ", f)
        checker = dict_cif_checker(f)
        checker.run()


def run(file_type):
    """Runs main function of standalone script

    Args:
        file_type (str): The type of file to perform checks on (MMCIF, CCD or PRD)

    Returns:
        Output log files written to disk
    """

    os.chdir("data/check_output_files")

    if file_type not in ["MMCIF", "CCD", "PRD", "ALL"]:
        raise ValueError("File type does not match an accepted type")

    if file_type in ["MMCIF", "ALL"]:
        check_mmcifs()
    if file_type in ["CCD", "ALL"]:
        dict_check_cifs("CCD")
    if file_type in ["PRD", "ALL"]:
        dict_check_cifs("PRD")

    # Remove cif files in output dir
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

    cmd_args = cmd_parser.parse_args()

    run(file_type=cmd_args.type)

"""Run dict and misc checks on backbone annotation files

Dict and misc checks are performed. Only new misc check warnings/errors
are written to disc.

This is based on the script py-wwpdb_scripts/wwpdb/scripts/run_v5_checks.py

TODO:

NEED TO RUN A CHECK THAT THE PCM DATA IS CORRECT AND UPDATED
"""

import argparse
import os
import sys

# Local import
sys.path.append("../../../../")
from remediation.utils.checks import dict_cif_checker, misc_checker


def check_mmcifs():
    """Find backbone remediation output mmCIF files and run dict/misc checks on each

    Returns:
        Output log files written to disk
    """

    new_mmcifs_dir = "../updated_mmcif_files/"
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


def run():
    """Runs main function of standalone script

    Returns:
        Output log files written to disk
    """

    os.chdir("data/check_output_files")

    check_mmcifs()

    # Remove cif files in output dir
    cwd_files = os.listdir(".")
    for item in cwd_files:
        if item.endswith((".cif", ".cif.NEW")):
            os.remove(item)


if __name__ == "__main__":
    run()

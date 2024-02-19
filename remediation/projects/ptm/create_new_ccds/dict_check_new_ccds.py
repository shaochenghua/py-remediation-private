"""Run dict checks on new PCM CCD files"""

import os
import sys

# Local import
sys.path.append("../../../../")
from remediation.utils.checks import dict_cif_checker


def dict_check_ccds():
    """Find new CCD files and run dict checks on each

    Returns:
        Output log files written to disk
    """

    new_files_dir = "../fully_annotated_ccds/"
    files_list = os.listdir(new_files_dir)

    files_path_list = [new_files_dir + file for file in files_list]

    for f in files_path_list:
        print("Checking: ", f)
        checker = dict_cif_checker(f)
        checker.run()


def run():
    """Runs main function of standalone script

    Returns:
        Output log files written to disk
    """

    os.chdir("data/logs")

    dict_check_ccds()

    # Remove cif files in output dir
    cwd_files = os.listdir(".")
    for item in cwd_files:
        if item.endswith(".cif"):
            os.remove(item)


if __name__ == "__main__":
    run()

"""Run dict checks on CCD files"""

import os
import sys

# Local import
sys.path.append("../../../../")
from remediation.utils.checks import check_ccd_pcm_category, dict_cif_checker


def run():
    """Runs main function of standalone script

    Returns:
        Output log files written to disk
    """

    # Read list of CCDs to commit
    ccd_list_file = "data/cvs_to_commit_file_lists/ccd_list_to_commit.txt"
    ccd_list = []
    with open(ccd_list_file, "r") as file:
        for line in file:
            ccd_list.append(line.strip())

    os.chdir("data/check_output_files")
    new_files_dir = "../updated_ccd_files/"

    # Run dict and chemrefui checks for all CCD files
    for f in ccd_list:

        print("\n\nChecking: ", f)
        ccd_path = f"{new_files_dir}{f}.cif"

        # Dict checks
        checker = dict_cif_checker(ccd_path)
        checker.run()

    # Remove cif files in output dir
    cwd_files = os.listdir(".")
    for item in cwd_files:
        if item.endswith(".cif"):
            os.remove(item)


if __name__ == "__main__":
    run()

"""Run dict and PTM chemrefui checks on PTM annotation CCD files

The logic for the ChemRefUI checks has been copied from the ptm_analysis repo

"""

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

        # ChemRefUI checks
        chemrefui_errors = check_ccd_pcm_category(ccd_path)

        if len(chemrefui_errors) != 0:
            with open(f"{f}_chemrefui_checks.log", "w") as file:
                file.write(chemrefui_errors)

    # Remove cif files in output dir
    cwd_files = os.listdir(".")
    for item in cwd_files:
        if item.endswith((".cif")):
            os.remove(item)


if __name__ == "__main__":
    run()

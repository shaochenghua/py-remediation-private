"""Commit CCDs to CVS and log all output to data/check_output_files

TO DO:

THE ABSOLUTE PATHS NEED TO BE CHANGED TO RELATIVE PATHS

"""

import os
import sys

from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../")
from remediation.utils.cvs import run_cvs_commit
from remediation.utils.ligand import get_prd_path, get_prdcc_path


def run():

    cICommon = ConfigInfoAppCommon()

    base_path = "/nfs/public/services/onedep_gpfs/"

    prd_input_file = "data/cvs_to_commit_file_lists/prd_files.txt"
    prdcc_input_file = "data/cvs_to_commit_file_lists/prdcc_files.txt"

    prd_output_log = (
        base_path + "homes/mbage/ptm/ptm_remediation/pdbe/ptm/"
        "backbone_remediation/data/cvs_commit_logs/"
        "prd_cvs_commit_output.log"
    )

    prdcc_output_log = (
        base_path + "homes/mbage/ptm/ptm_remediation/pdbe/ptm/"
        "backbone_remediation/data/cvs_commit_logs/"
        "prdcc_cvs_commit_output.log"
    )

    # Read list of PRDs to commit
    prd_list = []
    with open(prd_input_file, "r") as file:
        for line in file:
            prd_list.append(line.strip())

    # Read list of PRDCCs to commit
    prdcc_list = []
    with open(prdcc_input_file, "r") as file:
        for line in file:
            prdcc_list.append(line.strip())

    # Run commits separately for each PRD file
    os.chdir(cICommon.get_site_prd_cvs_path())
    for prd_id in prd_list:

        prd_file_path = get_prd_path(prd_id, cICommon)
        prd_relative_file_path = prd_file_path[77:]

        result = run_cvs_commit(
            file_id=prd_id,
            file_path=prd_relative_file_path,
            message="Atom Renaming Remediation",
            output_log_path=prd_output_log,
        )

        if result:
            print(f"Successfully committed PRD: {prd_id}")
        else:
            print(f"Error committing PRD: {prd_id}")

    # Run commits separately for each PRDCC file
    os.chdir(cICommon.get_site_prdcc_cvs_path())
    for prd_id in prdcc_list:

        prdcc_file_path = get_prdcc_path(prd_id, cICommon)
        prdcc_relative_file_path = prdcc_file_path[79:]

        result = run_cvs_commit(
            file_id=prd_id,
            file_path=prdcc_relative_file_path,
            message="Atom Renaming Remediation",
            output_log_path=prdcc_output_log,
            suppress_errors=False,
        )

        if result:
            print(f"Successfully committed PRDCC: {prd_id}")
        else:
            print(f"Error committing PRDCC: {prd_id}")


if __name__ == "__main__":
    run()

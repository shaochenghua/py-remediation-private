"""

The list of CCDs is stored in data/cvs_to_commit_file_lists/all_new_ccd_files.txt

"""

import argparse
import os
import sys

from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../../")
from remediation.utils.cvs import run_cvs_commit, run_cvs_add
from remediation.utils.ligand import get_ccd_path


def run(list_file):

    cICommon = ConfigInfoAppCommon()

    base_path = "/nfs/public/services/onedep_gpfs/"

    output_log = (
        base_path + "homes/mbage/py-remediation/remediation/projects/ptm/"
        "create_new_ccds/data/logs/"
        "ccd_cvs_commit_output.log"
    )

    # Read list of CCDs to commit
    ccd_list = []
    with open(list_file, "r") as file:
        for line in file:
            ccd_list.append(line.strip())

    os.chdir(cICommon.get_site_cc_cvs_path())

    # Run commit separately for each ccd
    for ccd_id in ccd_list:

        ccd_file_path = get_ccd_path(ccd_id, cICommon)
        ccd_file_dir_path = os.path.dirname(ccd_file_path)
        ccd_relative_dir_path = ccd_file_dir_path[85:]
        ccd_relative_file_path = ccd_file_path[85:]

        # Add folder
        run_cvs_add(
            file_id=ccd_id,
            file_path=ccd_relative_dir_path,
            message="PTM remediation new CCDs",
            output_log_path=output_log,
            suppress_errors=False,
        )

        run_cvs_commit(
            file_id=ccd_id,
            file_path=ccd_relative_dir_path,
            message="PTM remediation new CCDs",
            output_log_path=output_log,
            suppress_errors=False,
        )

        # Add file
        run_cvs_add(
            file_id=ccd_id,
            file_path=ccd_relative_file_path,
            message="PTM remediation new CCDs",
            output_log_path=output_log,
            suppress_errors=False,
        )

        result = run_cvs_commit(
            file_id=ccd_id,
            file_path=ccd_relative_file_path,
            message="PTM remediation new CCDs",
            output_log_path=output_log,
            suppress_errors=False,
        )

        if result:
            print(f"Successfully committed CCD: {ccd_id}")
        else:
            print(f"Error committing CCD: {ccd_id}")


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()

    cmd_parser.add_argument(
        "--list_file",
        help="The relative path to the file containing a list of CCDs to run commit on",
    )

    cmd_args = cmd_parser.parse_args()

    run(list_file=cmd_args.list_file)

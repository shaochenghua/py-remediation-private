"""Commit CCDs to CVS and log all output to data/check_output_files"""

import argparse
import os
import sys

from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../../")
from remediation.utils.cvs import run_cvs_commit
from remediation.utils.ligand import get_ccd_path


def run(list_file, commit_message):

    cICommon = ConfigInfoAppCommon()
    output_log = os.getcwd() + "/data/cvs_commit_logs/ccd_cvs_commit_output.log"

    # Read list of CCDs to commit
    ccd_list = []
    with open(list_file, "r") as file:
        for line in file:
            ccd_list.append(line.strip())

    os.chdir(cICommon.get_site_cc_cvs_path())

    # Run commit separately for each ccd
    for ccd_id in ccd_list:
        ccd_relative_file_path = get_ccd_path(ccd_id, cICommon, relative_path=True)

        print(os.getcwd())
        print(ccd_id)
        print(ccd_relative_file_path)
        print(commit_message)
        print(output_log)
        # result = run_cvs_commit(
        #     file_id=ccd_id,
        #     file_path=ccd_relative_file_path,
        #     message=commit_message,
        #     output_log_path=output_log,
        #     suppress_errors=False,
        # )
        #
        # if result:
        #     print(f"Successfully committed CCD: {ccd_id}")
        # else:
        #     print(f"Error committing CCD: {ccd_id}")


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()

    cmd_parser.add_argument(
        "--list_file",
        required=True,
        help="The relative path to the file containing a list of CCDs to run commit on",
    )

    cmd_parser.add_argument(
        "--commit_message",
        required=True,
        help="The commit message for each CCD committed",
    )

    cmd_args = cmd_parser.parse_args()

    run(list_file=cmd_args.list_file, commit_message=cmd_args.commit_message)

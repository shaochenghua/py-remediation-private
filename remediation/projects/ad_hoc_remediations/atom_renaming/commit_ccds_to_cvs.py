"""Commit CCDs to CVS and log output under data/cvs_commit_logs/."""

import argparse
import os
import sys

from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

import path_setup  # noqa: F401
from remediation.utils.cvs import run_cvs_commit
from remediation.utils.ligand import get_ccd_path

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(SCRIPT_DIR, "data", "cvs_commit_logs")


def run(list_file):
    cICommon = ConfigInfoAppCommon()
    os.makedirs(LOG_DIR, exist_ok=True)
    output_log = os.path.join(LOG_DIR, "ccd_cvs_commit_output.log")

    comp_id_list = []
    with open(list_file, "r") as file:
        for line in file:
            comp_id_list.append(line.strip())

    cvs_root = cICommon.get_site_cc_cvs_path()
    os.chdir(cvs_root)

    for comp_id in comp_id_list:
        ccd_file_path = get_ccd_path(comp_id, cICommon)
        ccd_relative_file_path = os.path.relpath(ccd_file_path, cvs_root)
        ccd_relative_file_path = ccd_relative_file_path.replace("\\", "/")

        result = run_cvs_commit(
            file_id=comp_id,
            file_path=ccd_relative_file_path,
            message="Atom Renaming Remediation",
            output_log_path=output_log,
            suppress_errors=False,
        )

        if result:
            print(f"Successfully committed CCD: {comp_id}")
        else:
            print(f"Error committing CCD: {comp_id}")


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()
    cmd_parser.add_argument(
        "--list_file",
        help="Relative path to the file containing a list of CCDs to commit",
    )
    cmd_args = cmd_parser.parse_args()
    run(list_file=cmd_args.list_file)

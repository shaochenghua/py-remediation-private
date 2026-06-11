"""Commit PRD and PRDCC files to CVS and log output under data/cvs_commit_logs/."""

import os
import sys

from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

import path_setup  # noqa: F401
from remediation.utils.cvs import run_cvs_commit
from remediation.utils.ligand import get_prd_path, get_prdcc_path

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(SCRIPT_DIR, "data", "cvs_commit_logs")
PRD_INPUT_FILE = os.path.join(SCRIPT_DIR, "data", "cvs_to_commit_file_lists", "prd_files.txt")
PRDCC_INPUT_FILE = os.path.join(
    SCRIPT_DIR, "data", "cvs_to_commit_file_lists", "prdcc_files.txt"
)


def _read_id_list(list_file):
    id_list = []
    with open(list_file, "r") as file:
        for line in file:
            id_list.append(line.strip())
    return id_list


def run():
    cICommon = ConfigInfoAppCommon()
    os.makedirs(LOG_DIR, exist_ok=True)

    prd_output_log = os.path.join(LOG_DIR, "prd_cvs_commit_output.log")
    prdcc_output_log = os.path.join(LOG_DIR, "prdcc_cvs_commit_output.log")

    prd_list = _read_id_list(PRD_INPUT_FILE)
    prdcc_list = _read_id_list(PRDCC_INPUT_FILE)

    prd_cvs_root = cICommon.get_site_prd_cvs_path()
    os.chdir(prd_cvs_root)
    for prd_id in prd_list:
        prd_file_path = get_prd_path(prd_id, cICommon)
        prd_relative_file_path = os.path.relpath(prd_file_path, prd_cvs_root)
        prd_relative_file_path = prd_relative_file_path.replace("\\", "/")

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

    prdcc_cvs_root = cICommon.get_site_prdcc_cvs_path()
    os.chdir(prdcc_cvs_root)
    for prd_id in prdcc_list:
        prdcc_file_path = get_prdcc_path(prd_id, cICommon)
        prdcc_relative_file_path = os.path.relpath(prdcc_file_path, prdcc_cvs_root)
        prdcc_relative_file_path = prdcc_relative_file_path.replace("\\", "/")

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

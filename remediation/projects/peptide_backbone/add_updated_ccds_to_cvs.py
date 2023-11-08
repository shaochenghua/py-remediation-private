"""Copy all updated CCD files to local CVS

Args:
    --copy_to_archive: Copy the updated file to CVS (if not set, performs dry run)
"""

import argparse
import os
import shutil
import sys

from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../")
from remediation.utils.ligand import get_ccd_path


def run(to_archive=False):

    # Get site OneDep config info
    cICommon = ConfigInfoAppCommon()

    ccd_ids_to_update = [
        file.split(".")[0]
        for file in os.listdir("data/updated_ccd_files")
        if file.endswith(".cif")
    ]
    ccd_ids_to_update = sorted(list(set(ccd_ids_to_update)))

    for ccd_id in ccd_ids_to_update:
        updated_file_path = f"data/updated_ccd_files/{ccd_id}.cif"
        ccd_cvs_path = get_ccd_path(ccd_id, cICommon)

        if to_archive:
            shutil.copy2(updated_file_path, ccd_cvs_path)


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()

    cmd_parser.add_argument(
        "--copy_to_archive",
        help="Copy files to archive, if not used it performs a dry run",
        action="store_true",
    )

    cmd_args = cmd_parser.parse_args()

    run(to_archive=cmd_args.copy_to_archive)

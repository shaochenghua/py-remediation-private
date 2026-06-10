"""Copy all updated CCD files to local CVS

Args:
    --copy_to_archive: Copy the updated file to CVS (if not set, performs dry run)
"""

import os
import shutil
import sys

from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../")
from remediation.utils.ligand import get_ccd_path


def run():

    # Get site OneDep config info
    cICommon = ConfigInfoAppCommon()

    comp_ids_to_update = [
        file.split(".")[0]
        for file in os.listdir("data/updated_ccds")
        if file.endswith(".cif")
    ]
    comp_ids_to_update = sorted(list(set(comp_ids_to_update)))

    for comp_id in comp_ids_to_update:
        updated_file_path = f"data/updated_ccds/{comp_id}.cif"
        ccd_cvs_path = get_ccd_path(comp_id, cICommon)
        shutil.copy2(updated_file_path, ccd_cvs_path)


if __name__ == "__main__":
    run()

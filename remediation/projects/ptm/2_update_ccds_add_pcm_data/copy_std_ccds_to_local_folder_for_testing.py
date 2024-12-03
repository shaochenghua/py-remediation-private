"""Copies all standard CCDs to the local CCD directory

This enables the testing of the pdbx_modification_feature generation in entry files
before the PCM data is added to the CVS CCDs.

Once the PTM data is in the CVS archive, this script is no longer required.

It must be run before the script to add all the PCM data to the CCDs.
"""

import shutil
import sys

from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../../")
from remediation.utils.ligand import get_ccd_path, std_amino_acids


def run():
    """Runs main function of standalone script"""

    # Get site OneDep config info
    cICommon = ConfigInfoAppCommon()

    amino_acids_to_copy = std_amino_acids + ["UNL", "UNX", "UNK", "ASX", "GLX"]

    for ccd_id in amino_acids_to_copy:
        ccd_path = get_ccd_path(ccd_id, cICommon)
        shutil.copy2(ccd_path, f"data/updated_ccd_files/{ccd_id}.cif")


if __name__ == "__main__":
    run()



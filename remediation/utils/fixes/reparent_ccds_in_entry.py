"""Updates the model file to reflect changes to CCD parents"""

import argparse
import os
import sys

# Local import
sys.path.append("../../../")
from remediation.utils.ann_pack import run_maxit_cif2cif, run_struct_conn_and_pcm_gen


def run(input_path, output_path):
    """Process PDB entry to update CCD parents

    This runs Maxit, which updates the entry sequence data. Then updates the PCM
    data.

    Args:
        input_path (str): Path to input CIF file.
        output_path (str): Path to output CIF file.

    Returns:
        bool: True if the entry modified, False if entry not modified
    """

    run_maxit_cif2cif(input_path, output_path)
    run_struct_conn_and_pcm_gen(input_path, output_path)

    # The struct_ref categories need to be updated here

    return True


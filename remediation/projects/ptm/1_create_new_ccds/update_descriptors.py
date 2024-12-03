"""Takes the template CCD generated with ACEDRG and adds automated CCD descriptors"""

import os
import sys

from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId
from wwpdb.utils.dp.RcsbDpUtility import RcsbDpUtility


def run_chem_annotate(dp, input_ccd_path, output_ccd_path, log_path):
    """Run LigMod CCD annotation on a CCD

    Args:
        dp (obj): RcsbDpUtility object
        input_ccd_path (str): path for input CCD file
        output_ccd_path (str): path to write output CCD file
        log_path (str): path for log file

    """
    dp.imp(input_ccd_path)
    dp.op("chem-comp-annotate-comp")
    dp.exp(output_ccd_path)
    dp.expLog(log_path)
    dp.cleanup()

    if os.access(output_ccd_path, os.R_OK) and os.stat(output_ccd_path).st_size > 0:
        return True
    else:
        return False


def run():
    dp = RcsbDpUtility(tmpPath=".", siteId=getSiteId(), verbose=True, log=sys.stderr)

    template_dir = "data/template_ccds"
    output_dir = "data/fully_annotated_ccds"
    log_dir = "data/logs"

    ccd_id_list = sorted([
        f.split("_")[0] for f in os.listdir(template_dir) if f.endswith(".cif")
    ])

    for ccd_id in ccd_id_list:
        print(f"Running annotation for: {ccd_id}")
        input_ccd_path = f"{template_dir}/{ccd_id}_template.cif"
        output_ccd_path = f"{output_dir}/{ccd_id}.cif"
        log_path = f"{log_dir}/{ccd_id}.log"

        result = run_chem_annotate(dp, input_ccd_path, output_ccd_path, log_path)

        if not result:
            raise RuntimeError("Error occurred during CCD annotation")


if __name__ == "__main__":
    run()

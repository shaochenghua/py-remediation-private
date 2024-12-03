"""Copy new CCDs to CVS, creating new directories to store these files"""

import os
import shutil

from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon


def run():
    """Run main functionality of standalone script"""

    cICommon = ConfigInfoAppCommon()

    ccd_ids_to_copy = [
        file.split(".")[0]
        for file in os.listdir("data/fully_annotated_ccds")
        if file.endswith(".cif")
    ]

    ccd_ids_to_copy = sorted(list(set(ccd_ids_to_copy)))

    cvs_dict_path = cICommon.get_site_cc_cvs_path()

    for ccd_id in ccd_ids_to_copy:

        if len(ccd_id) == 3:
            ccd_folder = f"{cvs_dict_path}/{ccd_id[0]}/{ccd_id}"

        elif len(ccd_id) == 5:
            ccd_folder = f"{cvs_dict_path}/{ccd_id[3:]}/{ccd_id}"

        print(f"Running: {ccd_id}")
        os.makedirs(ccd_folder)
        ccd_input_path = f"data/fully_annotated_ccds/{ccd_id}.cif"
        shutil.copy2(ccd_input_path, f"{ccd_folder}/{ccd_id}.cif")


if __name__ == "__main__":
    run()

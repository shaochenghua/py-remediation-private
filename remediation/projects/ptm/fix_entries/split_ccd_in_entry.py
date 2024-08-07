"""Runs all the CCD splitting processes for one entry

TODO:
Instead of running the replace for all rows of the summary file, it needs to be changed
to go through only the rows where the entry ID is mentioned.

At the moment everything is hardcoded

BE CAREFUL FOR ALL MERGE/SPLIT/REPLACE CODE THAT IF IT IS DONE FOR MULTIPLE CASES THE
ENTITIES ARE HANDLED CORRECTLY, E.G. in 1XDA if you try to merge all LYS + MYR to MYK
THEN IT WILL SPLIT THE ENTITY INTO TWO INCORRECTLY

- At the end of the splitting, run other annotation pack tools including:
    - struct_conn generation
    - solvent update
    - distant solvent update
    - na features calculation (likely not needed as it's not affecting nucleic acids)
    - secondary structure calculation
- Information for how to run all of these can be found here:
    -https://rcsbpdb.atlassian.net/wiki/spaces/wwpdbproject/pages/2322628643/Running+Annotation+Processes+From+Command+Line

"""

import os
import pandas as pd
import shutil
import sys

from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../../")
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.parse import mmcif_category_to_df, get_polypeptide_asym_ids
from remediation.utils.pcm_remediation import run_split


def run():
    """Run splitting function on D_1292127598 with inputs hardcoded for now"""

    cI = ConfigInfo(getSiteId())
    cICommon = ConfigInfoAppCommon(getSiteId())

    input_dir_path = "data/test_datasets"
    os.chdir(input_dir_path)

    # Load annotation pack and other env variables
    annot_pack_path = cI.get("SITE_ANNOT_TOOLS_PATH")
    site_pack_path = cI.get("SITE_PACKAGES_PATH")
    pdb2glycan_path = f"{site_pack_path}/pdb2glycan/bin/PDB2Glycan"
    cc_path = cICommon.get_site_cc_cvs_path()
    prd_path = cICommon.get_site_prd_cvs_path()

    # Set env variables
    os.environ["RCSBROOT"] = annot_pack_path
    os.environ["COMP_PATH"] = cc_path
    os.environ["PRD_PATH"] = prd_path
    os.environ["PDB2GLYCAN"] = pdb2glycan_path

    # Copy entry to output path
    mmcif_path = "D_1292127598_model_P1.cif.V19m"
    output_path = f"{mmcif_path}.new"
    shutil.copy2(mmcif_path, output_path)

    # Read mmCIF
    mmcif_obj = mmcifHandling("")
    mmcif_obj.set_input_mmcif(output_path)
    mmcif_obj.parse_mmcif()

    # Get polypeptide asym IDs, dep_id and atom_site
    polypep_asym_ids = get_polypeptide_asym_ids(mmcif_obj)
    dep_id = mmcif_obj.get_cat_item_value("struct", "entry_id")
    df_atom_site = mmcif_category_to_df(mmcif_obj, "atom_site")

    # Read split dataset file into DF
    df_to_split = pd.read_csv(f"ccds_to_split.csv", dtype=str)

    for index, row in df_to_split.iterrows():

        # Assign mapping template
        map_cif_file = (
            f"{row['ccd_id_to_split']}"
            f"_to_{row['ccd_id_split_1']}_"
            f"{row['ccd_id_split_2']}"
            f"_mapping.cif"
        )

        # Obtain resid_details
        atom_site_rows = df_atom_site[
            df_atom_site["label_comp_id"] == row["ccd_id_to_split"]
        ]

        atom_site_rows = atom_site_rows[
            atom_site_rows["label_asym_id"].isin(polypep_asym_ids)
        ]

        resid_details_rows = atom_site_rows.apply(
            lambda r: "_".join(
                r[
                    [
                        "auth_asym_id",
                        "label_comp_id",
                        "auth_seq_id",
                        "pdbx_PDB_ins_code",
                    ]
                ]
            ),
            axis=1,
        )

        # If no instances to split skip
        if len(resid_details_rows) == 0:
            continue

        resid_details_list = sorted(list(set(resid_details_rows.to_list())))
        resid_details_list = [s.replace("?", "") for s in resid_details_list]

        # Run split for each instance of residue to split
        for resid_details in resid_details_list:
            run_split(
                annot_pack_path,
                dep_id,
                output_path,
                output_path,
                resid_details,
                map_cif_file,
            )


if __name__ == "__main__":
    run()

"""Runs all the CCD splitting processes for one entry

TODO:

BE CAREFUL FOR ALL MERGE/SPLIT/REPLACE CODE THAT IF IT IS DONE FOR MULTIPLE CASES THE
ENTITIES ARE HANDLED CORRECTLY, E.G. in 1XDA if you try to merge all LYS + MYR to MYK
THEN IT WILL SPLIT THE ENTITY INTO TWO INCORRECTLY

"""

import os
import pandas as pd
import sys
from ast import literal_eval

from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../")
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.parse import (
    mmcif_category_to_df,
    get_polypeptide_asym_ids,
    get_pdb_id,
)
from remediation.utils.ann_pack import run_split


def filter_split_data_by_entries(split_df, pdb_id, ccds_to_split):
    """Filter split dataset by if

    Rows are kept if the row runs on all entries containing the CCD or if the row
    specifically names an entry to run the split on

    Args:
        split_df (pd.DataFrame): DF containing CCDs to split
        pdb_id (str): PDB ID
        ccds_to_split (list): List of CCDs to split in entry

    Returns:
        pd.DataFrame: filtered split_df

    """

    split_df = split_df[split_df["ccd_id_to_split"].isin(ccds_to_split)]

    # Handle entry specific rows
    entry_specific_split_df = split_df[split_df["entries_affected"] != "all"].copy()
    entry_specific_split_df["entries_affected"] = (
        entry_specific_split_df["entries_affected"].str.strip("[]").str.split(",")
    )
    entry_specific_split_df = entry_specific_split_df[
        entry_specific_split_df["entries_affected"].apply(lambda lst: pdb_id in lst)
    ]

    # Handle generic rows
    split_df = split_df[split_df["entries_affected"] == "all"]

    # Join entry-specific and generic rows
    split_df = pd.concat([split_df, entry_specific_split_df], ignore_index=True)

    return split_df


def run(
    split_df, dep_id, ccds_to_split, mapping_path, input_path, output_path, log_path
):
    """Process PDB entry to split CCDs

    Args:
        split_df (pd.DataFrame): DF containing CCDs to split
        dep_id (str): Dep_ID of entry to split entries in
        ccds_to_split (list): List of CCDs to split in entry
        mapping_path (str): Path to directory containing mapping CIF files
        input_path (str): Path to input CIF file.
        output_path (str): Path to output CIF file.
        log_path (str): Path where log output will be written (as CSV rows)

    Returns:
        bool: True if the entry modified, False if entry not modified
    """

    cI = ConfigInfo(getSiteId())
    cICommon = ConfigInfoAppCommon(getSiteId())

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

    # Read mmCIF
    mmcif_obj = mmcifHandling("")
    mmcif_obj.set_input_mmcif(output_path)
    mmcif_obj.parse_mmcif()

    # Get mmCIF values
    pdb_id = get_pdb_id(mmcif_obj).upper()
    polypep_asym_ids = get_polypeptide_asym_ids(mmcif_obj)
    df_atom_site = mmcif_category_to_df(mmcif_obj, "atom_site")

    # Filter split DF by the entries affected column
    split_df = filter_split_data_by_entries(split_df, pdb_id, ccds_to_split)

    for index, row in split_df.iterrows():
        # Assign mapping template
        map_cif_file = (
            f"{mapping_path}/"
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
                input_path,
                output_path,
                resid_details,
                map_cif_file,
            )

        return True

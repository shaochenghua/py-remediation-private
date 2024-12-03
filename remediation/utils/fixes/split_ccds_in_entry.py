"""Runs all the CCD splitting processes for one entry

TODO:

BE CAREFUL FOR ALL MERGE/SPLIT/REPLACE CODE THAT IF IT IS DONE FOR MULTIPLE CASES THE
ENTITIES ARE HANDLED CORRECTLY, E.G. in 1XDA if you try to merge all LYS + MYR to MYK
THEN IT WILL SPLIT THE ENTITY INTO TWO INCORRECTLY


Not sure if the log path argument is needed, this depends on if logging for the
manually handled categories is needed. If it is not then remove this as a function a
argument
"""

import os
import pandas as pd
import sys

from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../")
from remediation.utils.ligand import get_ccd_path
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.parse import (
    mmcif_category_to_df,
    get_polypeptide_asym_ids,
    get_pdb_id, replace_mmcif_category_with_df,
)
from remediation.utils.ann_pack import run_split
from remediation.utils.fixes.data_handling import filter_df_by_ccds_and_entries


def write_split_mapping_cifs(df_summary, df_map, output_path):
    """Generate split mapping CIF files for all CCDs to split

    Output mapping CIF files are written to output_path

    Args:
        df_summary (pd.DataFrame): DF summarising mappings required
        df_map (pd.DataFrame): DF containing atom mapping
        output_path (str): Path to output directory

    Returns:
        None

    """

    cICommon = ConfigInfoAppCommon()

    # For each row in split summary generate mapping
    for index, row in df_summary.iterrows():
        merged_ccd_id = row["ccd_id_to_split"]
        split_ccd_id_1 = row["ccd_id_split_1"]
        split_ccd_id_2 = row["ccd_id_split_2"]
        in_seq_1 = row["in_seq_1"]
        in_seq_2 = row["in_seq_2"]

        map_id_no_index = f"{merged_ccd_id}_to_{split_ccd_id_1}_{split_ccd_id_2}"

        # Identify row to map to (excluding map number)
        df_atom_map = df_map[
            df_map["mapping_id"].str.split("_", n=1).str[1]
            == map_id_no_index
        ]

        if len(df_atom_map) == 0:
            print(f"Error: Atom mapping data missing for the split - {map_id_no_index}")
            sys.exit(1)

        # Read CCD to split
        ccd_path = get_ccd_path(row["ccd_id_to_split"], cICommon)
        ccd_obj = mmcifHandling("")
        ccd_obj.set_input_mmcif(ccd_path)
        ccd_obj.parse_mmcif()

        # Set _chem_comp items
        ccd_obj.set_item("chem_comp", "pdbx_release_status", "REF_ONLY")
        subcomp_str = f"{split_ccd_id_1} {split_ccd_id_2}"
        ccd_obj.set_item("chem_comp", "pdbx_subcomponent_list", subcomp_str)
        ccd_obj.set_item("chem_comp", "three_letter_code", "?")

        # Update chem_comp_atom
        df_chem_comp_atom = mmcif_category_to_df(ccd_obj, "chem_comp_atom")

        # Update subcomponent IDs
        df_merged = pd.merge(
            df_chem_comp_atom,
            df_atom_map,
            left_on=["comp_id", "atom_id"],
            right_on=["merged_ccd_id", "merged_atom_id"],
            how="left",
        )

        df_chem_comp_atom["pdbx_component_comp_id"] = df_merged["split_ccd_id"]
        df_chem_comp_atom["pdbx_component_atom_id"] = df_merged["split_atom_id"]

        # Populate pdbx_component_comp_id
        df_chem_comp_atom.loc[
            df_chem_comp_atom["pdbx_component_comp_id"] == split_ccd_id_1,
            "pdbx_polymer_type",
        ] = (
            "polymer" if in_seq_1 == "Y" else "non-polymer"
        )
        df_chem_comp_atom.loc[
            df_chem_comp_atom["pdbx_component_comp_id"] == split_ccd_id_2,
            "pdbx_polymer_type",
        ] = (
            "polymer" if in_seq_2 == "Y" else "non-polymer"
        )

        # Populate pdbx_component_id
        df_chem_comp_atom.loc[
            df_chem_comp_atom["pdbx_polymer_type"] == "polymer", "pdbx_component_id"
        ] = 1
        df_chem_comp_atom.loc[
            df_chem_comp_atom["pdbx_polymer_type"] == "non-polymer", "pdbx_component_id"
        ] = 2
        df_chem_comp_atom["pdbx_component_id"] = df_chem_comp_atom[
            "pdbx_component_id"
        ].astype(int)

        # Populate pdbx_residue_numbering
        df_chem_comp_atom.loc[
            df_chem_comp_atom["pdbx_component_comp_id"] == split_ccd_id_1,
            "pdbx_residue_numbering",
        ] = 1
        df_chem_comp_atom.loc[
            df_chem_comp_atom["pdbx_component_comp_id"] == split_ccd_id_2,
            "pdbx_residue_numbering",
        ] = 2
        df_chem_comp_atom["pdbx_residue_numbering"] = df_chem_comp_atom[
            "pdbx_residue_numbering"
        ].astype(int)

        # Reorder items
        df_chem_comp_atom = df_chem_comp_atom[
            [
                "comp_id",
                "atom_id",
                "alt_atom_id",
                "type_symbol",
                "charge",
                "pdbx_align",
                "pdbx_aromatic_flag",
                "pdbx_leaving_atom_flag",
                "pdbx_stereo_config",
                "pdbx_backbone_atom_flag",
                "pdbx_n_terminal_atom_flag",
                "pdbx_c_terminal_atom_flag",
                "model_Cartn_x",
                "model_Cartn_y",
                "model_Cartn_z",
                "pdbx_model_Cartn_x_ideal",
                "pdbx_model_Cartn_y_ideal",
                "pdbx_model_Cartn_z_ideal",
                "pdbx_component_atom_id",
                "pdbx_component_comp_id",
                "pdbx_ordinal",
                "pdbx_residue_numbering",
                "pdbx_polymer_type",
                "pdbx_component_id",
            ]
        ]

        replace_mmcif_category_with_df(ccd_obj, "chem_comp_atom", df_chem_comp_atom)

        # Write output
        ccd_obj.set_output_mmcif(
            f"{output_path}/{merged_ccd_id}_to_"
            f"{split_ccd_id_1}_{split_ccd_id_2}_mapping.cif"
        )
        ccd_obj.write_mmcif()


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
    mmcif_obj.set_input_mmcif(input_path)
    mmcif_obj.parse_mmcif()

    # Get mmCIF values
    pdb_id = get_pdb_id(mmcif_obj).upper()
    polypep_asym_ids = get_polypeptide_asym_ids(mmcif_obj)
    df_atom_site = mmcif_category_to_df(mmcif_obj, "atom_site")

    # Filter split DF by the entries affected column
    split_df = filter_df_by_ccds_and_entries(
        split_df, pdb_id, ccds_to_split, "ccd_id_to_split"
    )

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
                input_path,
                output_path,
                resid_details,
                map_cif_file,
            )

        return True

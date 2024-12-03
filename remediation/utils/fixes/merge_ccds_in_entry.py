"""Runs CCD merging for one entry"""

import numpy as np
import pandas as pd
from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
import os
import sys

# Local import
sys.path.append("../../../../")
from remediation.utils.ann_pack import run_merge
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.ligand import get_ccd_path


def find_links(ccd_to_merge_df, pdb_cif):
    """Finds links with CCDs that need merging.

    Function that looks in strct_conn category for links where CCDs need merging based
    on ccds_to_merge.csv file. To find links, struct_conn data as data frame is merged with
    ccd_to_merge_df, then, rows without information from ccd_to_merge_df are deleted.


    Args:
        ccd_to_merge_df (pd.DataFrame): Dataframe from ccds_to_merge.csv file.
        pdb_cif (mmCIF_handling instance): mmCIF_handling instance for model file.

    Returns:
        merged_df (pd.DataFrame): Dataframe with links found in the struct_conn that need merging,
                                  data from struct-conn was merged with information from
                                  ccd_to_merge_df.

    """

    # Get struct_conn info for covalent links
    struct_conn = pdb_cif.get_category_list_of_dictionaries("struct_conn")

    struct_conn_df = pd.DataFrame(struct_conn)

    covale_df = struct_conn_df[struct_conn_df["conn_type_id"] == "covale"]

    # Clean up the ccd_to_merge_df
    ccd_to_merge_df = ccd_to_merge_df.drop(["entries_affected", "comments"], axis=1)

    # Try merging using ccd-res and res-ccd options
    merged_df = pd.merge(
        covale_df,
        ccd_to_merge_df,
        how="left",
        left_on=[
            "ptnr1_label_comp_id",
            "ptnr1_label_atom_id",
            "ptnr2_label_comp_id",
            "ptnr2_label_atom_id",
        ],
        right_on=[
            "ccd_id_to_merge",
            "link_atom_1",
            "ccd_id_to_merge_with",
            "link_atom_2",
        ],
    )

    merged_df = pd.merge(
        merged_df,
        ccd_to_merge_df,
        how="left",
        left_on=[
            "ptnr1_label_comp_id",
            "ptnr1_label_atom_id",
            "ptnr2_label_comp_id",
            "ptnr2_label_atom_id",
        ],
        right_on=[
            "ccd_id_to_merge_with",
            "link_atom_2",
            "ccd_id_to_merge",
            "link_atom_1",
        ],
    )

    # Clean up the data frame
    merged_df = merged_df.fillna("")

    ccd_to_merge_columns_columns = ccd_to_merge_df.columns
    merged_columns = merged_df.columns

    # Move all data to a single column
    for target_column in ccd_to_merge_columns_columns:
        if target_column not in merged_columns:
            to_column = target_column + "_x"
            from_column = target_column + "_y"

            merged_df[to_column] = np.where(
                merged_df[to_column] == "", merged_df[from_column], merged_df[to_column]
            )

            # Rename column to original value in ccd_to_merge_df
            merged_df.rename(columns={to_column: target_column}, inplace=True)

        else:
            to_column = target_column
            from_column = target_column + "_y"

            merged_df[to_column] = np.where(
                merged_df[to_column] == "", merged_df[from_column], merged_df[to_column]
            )

        merged_df = merged_df.drop(from_column, axis="columns")

    # Remove unwanted links
    merged_df = merged_df[merged_df["ccd_id_to_merge"] != ""]

    return merged_df


def get_pdbx_match_header_dict(ccd_id, cICommon):
    """Get pdbx_match_header category dictionary for a specific CCD id.

    Args:
        ccd_id (str): Merged CCD ID
        cICommon : ConfigInfoAppCommon instance

    Returns:
        pdbx_match_header_dict (dict): pdbx_match_header category dictionary

    """

    CCD_path = get_ccd_path(ccd_id, cICommon)

    # basic pdbx_match_header category dictionary
    pdbx_match_header_dict = {
        "items": ["het_id", "prd_id", "comp_file"],
        "values": [[ccd_id, "?", CCD_path]],
    }

    return pdbx_match_header_dict


def get_atoms_info(link_series, pdb_cif):
    """Get atoms information that match residues in link.

    Function converts atom_site category to a dataframe and filtrates it to find atoms
    that belong to residues in the link_series. The function returns a dataframe,
    which may contain all models that matched the link_series (for NMR entries).

    Args:
        link_series (series): Struct_conn link series.
        pdb_cif (mmCIF_handling instance): mmCIF_handling instance for model file.

    Returns:
        atoms_df (DataFrame): DataFrame correspond to the atoms
                              in a link in the respective model.

    """

    # Get atom_site info as dataframe
    atom_site_list = pdb_cif.get_category_list_of_dictionaries("atom_site")
    atom_site_df = pd.DataFrame(atom_site_list)

    # Mask to find atoms in a link
    mask_res = (
        (atom_site_df["label_comp_id"] == link_series["ptnr1_label_comp_id"])
        & (atom_site_df["label_seq_id"] == link_series["ptnr1_label_seq_id"])
        & (atom_site_df["label_asym_id"] == link_series["ptnr1_label_asym_id"])
        & (
            (atom_site_df["label_alt_id"] == link_series["pdbx_ptnr1_label_alt_id"])
            | (atom_site_df["label_alt_id"] == "")
        )
    ) | (
        (atom_site_df["label_comp_id"] == link_series["ptnr2_label_comp_id"])
        & (atom_site_df["label_seq_id"] == link_series["ptnr2_label_seq_id"])
        & (atom_site_df["label_asym_id"] == link_series["ptnr2_label_asym_id"])
        & (
            (atom_site_df["label_alt_id"] == link_series["pdbx_ptnr2_label_alt_id"])
            | (atom_site_df["label_alt_id"] == "")
        )
    )

    # dataframe with all atoms that belong to residues in the link.
    atoms_df = atom_site_df[mask_res].drop(
        [
            "Cartn_x",
            "Cartn_y",
            "Cartn_z",
            "occupancy",
            "B_iso_or_equiv",
            "pdbx_formal_charge",
        ],
        axis=1,
    )

    return atoms_df


def get_pdbx_match_mapping_dict(model_df, mapping_df):
    """Get pdbx_match_mapping category dictionary.

    Function uses atoms in model dataframe and mapping to new merged CCD to create the
    required dictionary for the category pdbx_match_mapping in the new merge CIF file.

    Args:
        model_df (pd.DataFrame): Data frame with atoms in a residue matching a link.
        mapping_df (pd.DataFrame): Dataframe with mapping to merged CCD.

    Returns:
        pdbx_match_mapping_dict (dict): Dictionary used to create pdbx_match_mapping
                                        category.

    """

    # Base dictionary for pdbx_match_mapping category
    pdbx_match_mapping_dict = {
        "items": [
            "pdbx_model_ID",
            "pdbx_auth_asym_id",
            "pdbx_auth_comp_id",
            "pdbx_auth_seq_id",
            "pdbx_auth_ins_code",
            "pdbx_auth_atom_id",
            "pdbx_new_comp_id",
            "pdbx_new_seq_id",
            "pdbx_new_atom_id",
            "pdbx_polymer_type",
            "pdbx_component_id",
        ],
        "values": [],
    }

    # Merge model atoms in a link to the mapping datadrame
    atom_mapping_df = pd.merge(
        model_df,
        mapping_df,
        how="left",
        left_on=["label_comp_id", "label_atom_id"],
        right_on=["split_ccd_id", "split_atom_id"],
    )

    atom_mapping_df = atom_mapping_df.replace({float("nan"): None})

    # Populate values in pdbx_match_mapping_dict with info for each atom
    for index in atom_mapping_df.index:
        series = atom_mapping_df.iloc[index]

        series_dict = {
            "pdbx_model_ID": series["pdbx_PDB_model_num"],
            "pdbx_auth_asym_id": series["auth_asym_id"],
            "pdbx_auth_comp_id": series["auth_comp_id"],
            "pdbx_auth_seq_id": series["auth_seq_id"],
            "pdbx_auth_ins_code": series["pdbx_PDB_ins_code"],
            "pdbx_auth_atom_id": series["auth_atom_id"],
            "pdbx_new_comp_id": series["merged_ccd_id"],
            "pdbx_new_seq_id": series["auth_seq_id"],
            "pdbx_new_atom_id": series["merged_atom_id"],
            "pdbx_polymer_type": "non-polymer",
            "pdbx_component_id": "?",
        }

        values = list(series_dict.values())

        pdbx_match_mapping_dict["values"].append(values)

    return pdbx_match_mapping_dict


def get_mapping_dict_list(models_info_df, mapping_df):
    """Get list of pdbx_match_mapping category dictionaries found in the CIF model file.

    Args:
        models_info_df (DataFrame): Data frame with atoms in a residue matching a link.

        mapping_df (pd.DataFrame): Dataframe with mapping to merged CCD.

    Returns:
        pdbx_match_mapping_dict_list (list): list of pdbx_match_mapping dictionaries
        found in the CIF model.

    """
    # get pdbx_match_mapping dictionary
    pdbx_match_mapping_dict_list = []

    # get number of models in models_info_df
    model_num_list = models_info_df["pdbx_PDB_model_num"].unique()

    for model_num in model_num_list:
        model_df = models_info_df[models_info_df["pdbx_PDB_model_num"] == model_num]
        pdbx_match_mapping_dict = get_pdbx_match_mapping_dict(model_df, mapping_df)

        if is_mapping_complete(pdbx_match_mapping_dict):
            pdbx_match_mapping_dict_list.append(pdbx_match_mapping_dict)
        else:
            return []

        return pdbx_match_mapping_dict_list


def is_mapping_complete(pdbx_match_mapping_dict):
    """Check if mapping is complete.

    Check if any value in the mapping is None, in that case it returns False.

    Args:
        pdbx_match_mapping_dict (dict): pdbx_match_mapping category dictionary.

    Returns:
        bool: True if mapping is complete, otherwise False.

    """

    values = pdbx_match_mapping_dict["values"]

    for value_list in values:
        if None in value_list:
            new_comp_ids = [
                values[index][6]
                for index in range(len(values))
                if values[index][6] != None
            ]

            comp_ids = tuple(set([values[index][2] for index in range(len(values))]))

            comp_id = value_list[2]
            atom = value_list[5]
            new_comp_id = new_comp_ids[0]

            print(
                f"\n-ERROR- Incomplete mapping for {comp_id} {atom} to {new_comp_id} "
                f"({comp_ids[0]} and {comp_ids[1]} merging to {new_comp_id}).\n"
            )

            return False

    return True


def write_merge_cif(pdbx_match_mapping_dict, pdbx_match_header_dict, file_num):
    """Write temporary merge mapping cif file.

    Args:
        pdbx_match_mapping_dict (dict): pdbx_match_mapping category dictionary.
        pdbx_match_header_dict (dict): pdbx_match_header category dictionary.
        file_num (int): temporary file number.

    Returns:
        filename (str): Temporary file name.

    """
    merged_ccd = pdbx_match_header_dict["values"][0][0]

    # Create CIF file
    filename = f"TEMP_{merged_ccd}_{file_num}.cif"

    with open(filename, "w") as file:
        file.write(f"data_merge_{merged_ccd}_{file_num}")

    # Create mmCIF_handling object
    cif = mmcifHandling("")
    cif.set_input_mmcif(filename)
    cif.parse_mmcif()
    cif.set_output_mmcif(filename)

    # Add new categories
    cif.add_new_category("pdbx_match_header", pdbx_match_header_dict)
    cif.add_new_category("pdbx_match_mapping", pdbx_match_mapping_dict)

    cif.write_mmcif()

    return filename


def get_merge_cif_files(pdb_cif, links_to_merge, mapping_file_df, cICommon):
    """Produce temporary merge cif files.

    Args:

        pdb_cif (mmCIF_handling instance): mmCIF_handling instance for model file.
        links_to_merge (DataFrame): Dataframe with links found in the struct_conn that need merging,
                                    data from struct-conn was merged with information from
                                    ccd_to_merge_df.
        mapping_file_df (DataFrame): Mapping file as pandas dataframe
        cICommon: ConfigInfoAppCommon instance

    Returns:
        mapping_cif_list (list): List of temporary mapping CIF files.
    """

    pdbx_match_mapping_dict_list = []
    mapping_cif_list = []

    for index, link_row in links_to_merge.iterrows():
        models_info_df = get_atoms_info(link_row, pdb_cif)

        # Get mapping for the link row
        mapping_df = mapping_file_df[
            mapping_file_df["merged_ccd_id"] == link_row["ccd_id_merged"]
        ]

        # Get get_pdbx_match_mapping_dict_list
        pdbx_match_mapping_dict_list += get_mapping_dict_list(
            models_info_df, mapping_df
        )

    if len(links_to_merge) == 0:
        return mapping_cif_list

    ccd_merged = links_to_merge.iloc[0]["ccd_id_merged"]

    # Get pdbx_match_header category dictionary
    pdbx_match_header_dict = get_pdbx_match_header_dict(ccd_merged, cICommon)

    # Write mapping cif files
    count = 1
    for pdbx_match_mapping_dict in pdbx_match_mapping_dict_list:
        mapping_cif_file_name = write_merge_cif(
            pdbx_match_mapping_dict, pdbx_match_header_dict, count
        )

        mapping_cif_list.append(mapping_cif_file_name)
        count += 1

    return mapping_cif_list


def run(
    merge_df, depID, ccds_to_merge, merge_map_df, input_path, output_path, log_path
):
    """Process PDB entry to merge CCDs

    Args:
        merge_df (pd.DataFrame): DF containing CCDs to merge
        dep_id (str): Dep_ID of entry to split entries in
        ccds_to_merge (list): List of CCDs to merge in entry
        merge_map_df (str): DF containing atom mappings for CCDs to merge
        input_path (str): Path to input CIF file.
        output_path (str): Path to output CIF file.
        log_path (str): Path where log output will be written (as CSV rows)

    Returns:
        bool: True if the entry modified, False if entry not modified
    """
    """
    Args:
        ccds_to_merge_file_path (str): Path to csv file with information of CCDs and
                                    residues that need merging.
        depID (str): PDB entry depID.
        output_file_path (str): Path to where output files will be saved.
        CCD_to_merge (str): CCD ID that will be merged to a residue in an entry.
        mapping_file_path (str): Path to the mapping csv file.

    Returns:
        bool: True if script runs completely, otherwise False.

    """

    cI = ConfigInfo(getSiteId())
    cICommon = ConfigInfoAppCommon(getSiteId())

    # Get path values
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

    # Run merge for each instance of residue to split
    merge_run = False
    for ccd_to_merge in ccds_to_merge:
        # Filter ccd_to_merge df to find only the one that contain ccd_to_merge
        merge_df_filtered = merge_df[merge_df["ccd_id_to_merge"] == ccd_to_merge]

        # Find links that need merging based on merge_df
        links_to_merge = find_links(merge_df_filtered, mmcif_obj)

        # Produce mapping CIF files for merge process
        map_file_list = get_merge_cif_files(
            mmcif_obj, links_to_merge, merge_map_df, cICommon
        )

        # Skip merging if no map files
        if not map_file_list:
            continue

        run_merge(
            annot_pack_path,
            input_path,
            output_path,
            map_file_list,
        )

        merge_run = True

    return merge_run

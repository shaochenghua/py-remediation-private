"""Functions required for the data processing of the entry fix processes"""

import sys

import pandas as pd


def filter_df_by_ccds_and_entries(df, pdb_id, ccds_affected, ccd_col):
    """Filter split dataset by if

    Rows are kept if the row runs on all entries containing the CCD or if the row
    specifically names an entry to run the process on

    Args:
        df (pd.DataFrame): DF containing CCDs to split
        pdb_id (str): PDB ID
        ccds_affected (list): List of CCDs to perform process on in entry
        ccd_col (str): Column in DF to filter based on CCDs affected in entry

    Returns:
        pd.DataFrame: filtered split_df

    """

    df = df[df[ccd_col].isin(ccds_affected)]

    # Handle entry specific rows
    entry_specific_split_df = df[df["entries_affected"] != "all"].copy()
    entry_specific_split_df["entries_affected"] = (
        entry_specific_split_df["entries_affected"].str.strip("[]").str.split(",")
    )
    entry_specific_split_df = entry_specific_split_df[
        entry_specific_split_df["entries_affected"].apply(lambda lst: pdb_id in lst)
    ]

    # Handle generic rows
    df = df[df["entries_affected"] == "all"]

    # Join entry-specific and generic rows
    df = pd.concat([df, entry_specific_split_df], ignore_index=True)

    return df


def check_all_atom_mappings_exist(map_type, df_summary, df_map):
    """Check that the required atom mappings exist for a given process

    Args:
        map_type (str): Type of mapping (split, merge or replace)
        df_summary (pd.DataFrame): DF summarising mappings required
        df_map (pd.DataFrame): DF containing atom mapping

    Returns:
        None

    """

    error_message = f"Error: Missing atom mappings required for processes:\n"

    missing_map_ids = []

    if map_type == "split":
        expected_ids = set(
            (
                (df_summary.index + 1).astype(str)
                + "_"
                + df_summary["ccd_id_to_split"]
                + "_to_"
                + df_summary["ccd_id_split_1"]
                + "_"
                + df_summary["ccd_id_split_2"]
            ).tolist()
        )

        existing_ids = set(
            df_map["mapping_id"].tolist()
        )

        missing_map_ids = list(expected_ids - existing_ids)
        missing_map_ids = sorted(
            missing_map_ids, key=lambda f: int(f.split("_")[0])
        )

    if map_type == "merge":
        expected_ids = set(
            (
                (df_summary.index + 1).astype(str)
                + "_"
                + df_summary["ccd_id_merged"]
                + "_to_"
                + df_summary["ccd_id_to_merge_with"]
                + "_"
                + df_summary["ccd_id_to_merge"]
                + "_atoms_"
                + df_summary["link_atom_1"]
                + "_and_"
                + df_summary["link_atom_2"]
            ).tolist()
        )

        # Find existing mapping IDs and remove atom link info
        existing_ids = df_map["mapping_id"].tolist()
        existing_ids = set(existing_ids)

        missing_map_ids = list(expected_ids - existing_ids)
        missing_map_ids = sorted(
            missing_map_ids, key=lambda f: int(f.split("_")[0])
        )

    if map_type == "replace":
        expected_ids = set(
            (
                (df_summary.index + 1).astype(str)
                + "_"
                + df_summary["ccd_id_to_replace"]
                + "_to_"
                + df_summary["ccd_id_new"]
            ).tolist()
        )

        existing_ids = set(df_map["mapping_id"].tolist())

        missing_map_ids = list(expected_ids - existing_ids)
        missing_map_ids = sorted(
            missing_map_ids, key=lambda f: int(f.split("_")[0])
        )

    if missing_map_ids:
        error_message += f"Missing {map_type} atom mappings: {missing_map_ids}\n"
        print(error_message)
        sys.exit(1)


def find_struct_conns_by_ccd(mmcif_obj, ccd_id):
    """Finds struct_conn record that contain a specified CCD ID

   Args:
       mmcif_obj (mmCIF_handling.mmcifHandling): CIF object to be updated.
       ccd_id (str): CCD ID used to find link records.

   Returns:
       links_df (pd.DataFrame): Dataframe containing struct_conn records where
       ccd_id is found.
   """

    # struct_conn category
    cat = mmcif_obj.get_category_list_of_dictionaries('struct_conn')

    # List of dictionaries for each link information
    link_dict_list = []

    for link in cat:

        # Find rows where CCD is ptnr1 or ptnr2
        if ccd_id == link['ptnr1_label_comp_id']:

            link_dict = {'lig_label_comp_id': link['ptnr1_label_comp_id'],
                         'lig_label_asym_id': link['ptnr1_label_asym_id'],
                         'lig_label_seq_id': link['ptnr1_label_seq_id'],
                         'lig_PDB_ins_code': link['pdbx_ptnr1_PDB_ins_code'],
                         'lig_auth_seq_id': link['ptnr1_auth_seq_id'],
                         'lig_auth_asym_id': link['ptnr1_auth_asym_id'],
                         'poly_label_comp_id': link['ptnr2_label_comp_id'],
                         'poly_label_asym_id': link['ptnr2_label_asym_id'],
                         'poly_label_seq_id': link['ptnr2_label_seq_id'],
                         'poly_auth_seq_id': link['ptnr2_auth_seq_id'],
                         'poly_auth_asym_id': link['ptnr2_auth_asym_id'],
                         'id': link['id']}

            link_dict_list.append(link_dict)

        elif ccd_id == link['ptnr2_label_comp_id']:
            link_dict = {'poly_label_comp_id': link['ptnr1_label_comp_id'],
                         'poly_label_asym_id': link['ptnr1_label_asym_id'],
                         'poly_label_seq_id': link['ptnr1_label_seq_id'],
                         'poly_auth_seq_id': link['ptnr1_auth_seq_id'],
                         'poly_auth_asym_id': link['ptnr1_auth_asym_id'],
                         'lig_label_comp_id': link['ptnr2_label_comp_id'],
                         'lig_label_asym_id': link['ptnr2_label_asym_id'],
                         'lig_label_seq_id': link['ptnr2_label_seq_id'],
                         'lig_PDB_ins_code': link['pdbx_ptnr2_PDB_ins_code'],
                         'lig_auth_seq_id': link['ptnr2_auth_seq_id'],
                         'lig_auth_asym_id': link['ptnr2_auth_asym_id'],
                         'id': link['id']}

            link_dict_list.append(link_dict)

    # Convert to dataframe
    links_df = pd.DataFrame(link_dict_list)

    return links_df

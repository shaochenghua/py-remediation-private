"""Contains functions used to identify processes that must be run for unrel entries"""

import sys

import pandas as pd
from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

# Local import
sys.path.append("../../../../")
from remediation.utils.ligand import std_amino_acids


query_unrel_chem_comp_excl_std_aa = """
SELECT
    cc.Structure_ID,
    cc.id
FROM
    da_internal.chem_comp cc
LEFT JOIN da_internal.rcsb_status rs ON
    rs.Structure_ID = cc.Structure_ID
WHERE 
    rs.status_code IN {}
    AND cc.id NOT IN {}
"""

query_unrel_entity_non_poly = """
SELECT
    pen.Structure_ID,
    pen.comp_id
FROM
    da_internal.pdbx_entity_nonpoly pen 
LEFT JOIN da_internal.rcsb_status rs ON
    rs.Structure_ID = pen.Structure_ID
WHERE 
    rs.status_code IN {}
"""

query_unrel_site_entries_with_prd = """
SELECT DISTINCT pmf.Structure_ID, pmf.PRD_ID
FROM da_internal.pdbx_molecule_features pmf
LEFT JOIN da_internal.rcsb_status rs ON
    rs.Structure_ID = pmf.Structure_ID
WHERE 
    rs.status_code IN {}
"""

query_unrel_nmr_site_entries = """
SELECT rs.Structure_ID
FROM da_internal.rcsb_status rs
WHERE 
    rs.status_code IN {}
    AND rs.exp_method LIKE '%NMR%'
"""


def get_entry_and_ccds_affected_by_process(df_unrel_chem_comp, df_process, ccd_column):
    """Get dict of all entries and CCDs affected by fix process

    Finds affected entries/ccds by using da_internal chem_comp model data and filters
    by the CCD ID

    Args:
       df_unrel_chem_comp (pd.DataFrame): DF containing chem_comp data for all
                                          unrel entries
       df_process (pd.DataFrame): DF containing data describing CCDs to process
       ccd_column (str): Name of column to read CCDs affected from df_process

    Returns:
        tuple: Contains 2 elements to summarise entry and ccd data affected:
            - element 1: List containing entries to perform process on
            - element 2: Dict containing CCDs to perform process on in format
                {'dep_id_1': ['ccd_affected_1', 'ccd_affected_2'], ...}

    """

    # Get list of CCD IDs affected by process
    ccds_affected_by_process = df_process[ccd_column].unique().tolist()

    # Get dict of entries and CCDs to add to polypeptide
    df_unrel_chem_comp_affected = df_unrel_chem_comp[
        df_unrel_chem_comp["ccd_id"].isin(ccds_affected_by_process)
    ]
    dict_affected_entries_and_ccds = (
        df_unrel_chem_comp_affected.groupby("dep_id")["ccd_id"].apply(list).to_dict()
    )
    entries_affected = list(dict_affected_entries_and_ccds.keys())

    return entries_affected, dict_affected_entries_and_ccds


def populate_process_cols(df_unrel_entries, process_data, flag_col, ccd_col=None):
    """For a single process, populate columns in the summary dataset of unrel entries

    Args:
        df_unrel_entries (pd.DataFrame):
        process_data (tuple): Tuple containing data about process in format:
            - element 1: List containing entries to perform process on
            - element 2: Dict containing CCDs to perform process on in format
                {'dep_id_1': ['ccd_affected_1', 'ccd_affected_2'], ...}
        flag_col (str): Name of column that flags if process needs running for entry
        ccd_col (str): Name of column that lists the CCDs affected by the process
                       If kept None, then this column is left unpopulated
                       (likely because it does not exist for this process)

    Returns:
        pd.DataFrame: df_unrel_entries updated with columns populated

    """

    df_unrel_entries.loc[
        df_unrel_entries["dep_id"].isin(process_data[0]),
        flag_col,
    ] = "Y"

    df_unrel_entries.loc[
        df_unrel_entries[flag_col] != "Y",
        flag_col,
    ] = "N"

    if ccd_col:
        df_unrel_entries[ccd_col] = df_unrel_entries["dep_id"].map(process_data[1])

        # Convert the lists into strings so they match the REL data format
        df_unrel_entries[ccd_col] = df_unrel_entries[ccd_col].apply(
            lambda x: str(x) if isinstance(x, list) else x
        )

    return df_unrel_entries


def populate_unrel_rows(df_unrel_entries, handling_data_dict, unrel_status_to_handle):
    """Populate all unrel entry rows in summary DF

    Args:
        df_unrel_entries (pd.DataFrame): summary DF of unrel entries only
        handling_data_dict (dict): Dict of DFs for all input handling data
        unrel_status_to_handle (list): List of entry statuses to handle

    Returns:
        pd.DataFrame: summary DF of unrel entries with missing data filled

    """

    print("\nFinding unreleased entries to fix\n#################################")

    # Reformat lists to handle for SQL input
    str_status_to_handle = "(" + str(unrel_status_to_handle)[1:-1] + ")"
    str_std_amino_acids = "(" + str(std_amino_acids)[1:-1] + ")"

    # Get list of non-poly entities for unrel entries (just dep_id and comp_id cols)
    unrel_entity_non_poly = WfDbApi().runSelectSQL(
        query_unrel_entity_non_poly.format(str_status_to_handle)
    )
    df_unrel_entity_non_poly = pd.DataFrame(
        unrel_entity_non_poly,
        columns=["dep_id", "ccd_id"],
    )

    # Get list of model chem_comp excl. standard amino acids (just dep_id and id cols)
    unrel_chem_comp = WfDbApi().runSelectSQL(
        query_unrel_chem_comp_excl_std_aa.format(
            str_status_to_handle, str_std_amino_acids
        )
    )
    df_unrel_chem_comp = pd.DataFrame(
        unrel_chem_comp,
        columns=["dep_id", "ccd_id"],
    )

    # Get list of mod CCDs to remove links from
    mod_ccds_to_rm_links_from = (
        handling_data_dict["links_to_remove_data"]["ccd_id_1"].unique().tolist()
    )

    # Get entries to remove struct_conn from
    df_entries_to_rm_struct_conns = pd.concat(
        [
            df_unrel_entity_non_poly[
                df_unrel_entity_non_poly["ccd_id"].isin(mod_ccds_to_rm_links_from)
            ],
            df_unrel_chem_comp[
                df_unrel_chem_comp["ccd_id"].isin(mod_ccds_to_rm_links_from)
            ],
        ],
        ignore_index=False,
    )
    list_entries_to_rm_struct_conns = (
        df_entries_to_rm_struct_conns["dep_id"].unique().tolist()
    )

    # Get PRD data
    unrel_prd_entries = WfDbApi().runSelectSQL(
        query_unrel_site_entries_with_prd.format(str_status_to_handle)
    )
    df_prd_entries = pd.DataFrame(
        unrel_prd_entries,
        columns=["dep_id", "prd_id"],
    )
    dict_unrel_entries_and_prds = (
        df_prd_entries.groupby("dep_id")["prd_id"].apply(list).to_dict()
    )
    prd_col_data = (
        list(dict_unrel_entries_and_prds.keys()),
        dict_unrel_entries_and_prds,
    )

    # Get list of NMR entries
    unrel_nmr_entries = WfDbApi().runSelectSQL(
        query_unrel_nmr_site_entries.format(str_status_to_handle)
    )
    unrel_nmr_entries = [i for sublist in unrel_nmr_entries for i in sublist]

    # Get entries and CCD data for all other processes
    split_col_data = get_entry_and_ccds_affected_by_process(
        df_unrel_chem_comp, handling_data_dict["split_data"], "ccd_id_to_split"
    )
    merge_col_data = get_entry_and_ccds_affected_by_process(
        df_unrel_chem_comp, handling_data_dict["merge_data"], "ccd_id_to_merge"
    )
    replace_col_data = get_entry_and_ccds_affected_by_process(
        df_unrel_chem_comp, handling_data_dict["replace_data"], "ccd_id_to_replace"
    )
    add_to_polymer_col_data = get_entry_and_ccds_affected_by_process(
        df_unrel_chem_comp, handling_data_dict["polypeptide_add_data"], "ccd_id"
    )
    rm_from_polymer_col_data = get_entry_and_ccds_affected_by_process(
        df_unrel_chem_comp, handling_data_dict["polypeptide_rm_data"], "ccd_id"
    )
    reparent_col_data = get_entry_and_ccds_affected_by_process(
        df_unrel_chem_comp, handling_data_dict["reparent_data"], "ccd_id"
    )
    one_letter_code_col_data = get_entry_and_ccds_affected_by_process(
        df_unrel_chem_comp, handling_data_dict["one_letter_code_data"], "ccd_id"
    )

    # Populate rm struct_conn column
    df_unrel_entries = populate_process_cols(
        df_unrel_entries,
        (list_entries_to_rm_struct_conns, None),
        "has_struct_conns_likely_to_remove",
    )

    # Populate split columns
    df_unrel_entries = populate_process_cols(
        df_unrel_entries,
        split_col_data,
        "has_ccds_to_split",
        "ccds_to_split",
    )

    # Populate merge columns
    df_unrel_entries = populate_process_cols(
        df_unrel_entries,
        merge_col_data,
        "has_ccds_to_merge",
        "ccds_to_merge",
    )

    # Populate replace columns
    df_unrel_entries = populate_process_cols(
        df_unrel_entries,
        replace_col_data,
        "has_ccds_to_replace",
        "ccds_to_replace",
    )

    # Populate add to polypeptide columns
    df_unrel_entries = populate_process_cols(
        df_unrel_entries,
        add_to_polymer_col_data,
        "has_ccds_to_add_to_polypeptide",
        "ccds_to_add_to_polypeptide",
    )

    # Populate remove_from_polypeptide columns
    df_unrel_entries = populate_process_cols(
        df_unrel_entries,
        rm_from_polymer_col_data,
        "has_ccds_to_remove_from_polypeptide",
        "ccds_to_remove_from_polypeptide",
    )

    # Populate rename columns
    df_unrel_entries["has_ccds_to_rename"] = "N"

    # Populate reparent columns
    df_unrel_entries = populate_process_cols(
        df_unrel_entries,
        reparent_col_data,
        "has_ccds_to_reparent",
        "ccds_to_reparent",
    )

    # Populate update one letter code columns
    df_unrel_entries = populate_process_cols(
        df_unrel_entries,
        one_letter_code_col_data,
        "has_ccds_with_one_letter_code_change",
        "ccds_with_one_letter_codes_to_change",
    )

    # Populate PRD columns
    df_unrel_entries = populate_process_cols(
        df_unrel_entries,
        prd_col_data,
        "has_prd_likely_affected",
        "prds_likely_affected",
    )

    # Populate NMR column
    df_unrel_entries = populate_process_cols(
        df_unrel_entries,
        (unrel_nmr_entries, None),
        "nmr_files_to_update",
    )

    # Fill NaN values
    df_unrel_entries = df_unrel_entries.fillna("")

    # Remove rows with no processes to run
    process_cols = [
        "has_struct_conns_likely_to_remove",
        "has_ccds_to_split",
        "has_ccds_to_merge",
        "has_ccds_to_replace",
        "has_ccds_to_add_to_polypeptide",
        "has_ccds_to_remove_from_polypeptide",
        "has_ccds_to_rename",
        "has_ccds_to_reparent",
        "has_ccds_with_one_letter_code_change",
    ]
    df_unrel_entries = df_unrel_entries[
        df_unrel_entries[process_cols].eq("Y").any(axis=1)
    ]

    # PRINT STATEMENTS USED FOR TESTING
    # df_unrel_entries = df_unrel_entries.iloc[:, :-14]
    # print(df_unrel_entries)
    # print(df_unrel_entries[df_unrel_entries["has_ccds_to_replace"] == "N"])
    # print(df_unrel_entries[df_unrel_entries["has_ccds_to_replace"] == "Y"])
    # print(df_unrel_entries[df_unrel_entries["has_ccds_to_replace"] == "?"])

    return df_unrel_entries

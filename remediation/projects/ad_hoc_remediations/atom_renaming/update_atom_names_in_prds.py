"""From annotation spreadsheet, performs atom renaming on prd files

Processing steps:
- Reads the annotation CSV file
- Obtains list of all PRDs containing CCDs with atom name changes
- Updates PRD and PRDCC files
- Writes PRD summary file

"""

import glob
import os
import re
import sys
from datetime import datetime

import gemmi
import pandas as pd
from wwpdb.io.file.mmCIFUtil import mmCIFUtil
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

# Local import
sys.path.append("../../../")
from remediation.utils.checks import check_entries_uncompressed
from remediation.utils.ligand import get_prd_path, get_prdcc_path
from remediation.utils.parse import gemmi_mmcif_category_to_df
from remediation.utils.mmcif import mmcifHandling


def update_cif_block(gemmi_block, df_categories_to_update, df_atom_names_to_fix):
    """For a gemmi block, go through all categories to update and replace atom names

    The gemmi object is modified in place so is not returned as a variable.

    Args:
        gemmi_block (gemmi.cif.Block): Gemmi block object
        df_categories_to_update (pd.DataFrame): DF with categories and items to update
        df_atom_names_to_fix (pd.DataFrame): DF with old/new atom mappings

    Returns:
        
        bool: If any changes have been made to block, return True

    """

    # Copy each category that needs updating to a DF,
    # then replace the values and rewrite category
    cif_updated = "N"
    for _, categories_row in df_categories_to_update.iterrows():

        category_name = categories_row["category"]
        ccd_id_map_item = categories_row["ccd_id_map_item"]
        df_category = gemmi_mmcif_category_to_df(gemmi_block, category_name)

        # Add row to record the rows that are updated
        df_category["row_updated"] = "N"

        # Check category has any items to update
        update_item_list = categories_row["update_items_list"].strip("[]").split(",")
        update_item_list = list(set(df_category.columns).intersection(update_item_list))

        # Skip category if empty, or it has no items to update
        if len(df_category) == 0 | len(update_item_list) == 0:
            continue

        # For each atom name change, find and replace any occurrences in the category DF
        for _, fix_row in df_atom_names_to_fix.iterrows():

            ccd_id_to_fix = fix_row["chem_comp_id"]
            old_atom_name = fix_row["id"]
            new_atom_name = fix_row["new_atom_id"]

            # Skip if item not in category
            if ccd_id_map_item not in df_category.columns:
                continue

            df_rows_to_replace = df_category[
                (df_category[ccd_id_map_item] == ccd_id_to_fix)
            ]

            df_rows_to_replace = df_rows_to_replace[
                df_rows_to_replace[update_item_list].eq(old_atom_name).any(axis=1)
            ]

            # Ignore all rows already updated
            df_rows_to_replace = df_rows_to_replace[
                (df_rows_to_replace["row_updated"] != "Y")
            ]

            # Skip atom name change if there are no rows that contain it
            if len(df_rows_to_replace) == 0:
                continue

            df_category.loc[df_rows_to_replace.index, update_item_list] = new_atom_name
            df_category.loc[df_rows_to_replace.index, "row_updated"] = "Y"

            cif_updated = "Y"

        # Drop row recording any updated category rows
        df_category.drop("row_updated", axis=1, inplace=True)

        # Update the Gemmi obj using the category DF
        gemmi_block.set_mmcif_category(
            category_name, df_category.to_dict(orient="list"), raw=True
        )

    return cif_updated


def update_prd_file(file_type, prd_id, df_atom_names_to_fix, cICommon):
    """Find CIF file with entry/PRD ID, read and update categories with new atom names

    This can be used to update the following files:
        - PRD
        - PRDCC

    The categories that need updating are stored in {file_type}_items_to_update.csv
    The gemmi object is modified in place so is not returned as a variable.
    The output files are called the same as the original file but with the suffix .NEW

    Args:
        file_type (str): Can be 'PRD', 'PRDCC'
        prd_id (str): PRD ID
        df_atom_names_to_fix (pd.DataFrame): DF with old/new atom mappings
        cICommon (obj): Object containing the sites common OneDep config info

    Returns:
        bool: If any changes have been made to block, return True
    """

    file_updated = "N"

    # Filter input
    if file_type not in ["PRD", "PRDCC"]:
        raise ValueError("File name does not match accepted type")

    # Get latest file version from OneDep
    if file_type == "PRD":
        file_path = get_prd_path(prd_id, cICommon)
    elif file_type == "PRDCC":
        file_path = get_prdcc_path(prd_id, cICommon)

    # Only continue if file exists
    if os.path.exists(file_path):
        gemmi_obj = gemmi.cif.read(file_path)
    else:
        return file_updated

    # Import list of categories and items to replace
    df_categories_to_update = pd.read_csv(
        os.path.join(
            "data/cif_items_to_update",
            f"{file_type}_items_to_update.csv",
        )
    )

    # Update CIF object
    for block in gemmi_obj:
        block_updated = update_cif_block(
            block, df_categories_to_update, df_atom_names_to_fix
        )

        if block_updated == "Y":
            file_updated = "Y"

    # Write the CIF to local file
    if file_updated == "Y":

        if file_type == "PRD":
            update_prd_audit(gemmi_obj[0])

        gemmi_obj.write_file(
            f"data/updated_prds/{file_type}_{prd_id[4:]}.cif",
            gemmi.cif.Style.Aligned,
        )

        # Reformat with OneDep CIF parser
        cif_obj = mmCIFUtil(
            filePath=f"data/updated_prds/{file_type}_{prd_id[4:]}.cif"
        )
        cif_obj.WriteCif(
            outputFilePath=f"data/updated_prds/{file_type}_{prd_id[4:]}.cif"
        )

    return file_updated


def update_prd_audit(gemmi_obj, site, action_type, annotator, details):
    """Updates pdbx_prd_audit data with new row

    This is performed in-place so nothing is returned.

    Args:
        gemmi_obj (gemmi.cif.Block): CIF block object containing PRD data

    Returns:
        None

    """

    prd_audit_df = gemmi_mmcif_category_to_df(gemmi_obj, "_pdbx_prd_audit.")
    prd_audit_cols = list(prd_audit_df.columns)

    prd_id = gemmi_obj.find_value("_pdbx_reference_molecule.prd_id")
    date = str(datetime.today().strftime("%Y-%m-%d"))

    new_row = pd.DataFrame(
        [
            {
                "prd_id": prd_id,
                "date": date,
                "processing_site": site,
                "action_type": action_type,
                "annotator": annotator,
                "details": details,
            }
        ],
        columns=prd_audit_cols,
    )

    prd_audit_df = pd.concat([prd_audit_df, new_row])

    # Remove old table
    table = gemmi_obj.find_mmcif_category("_pdbx_prd_audit.")
    table_loc = gemmi_obj.get_index("_pdbx_prd_audit.prd_id")
    table.erase()

    # Write new table
    gemmi_obj.init_mmcif_loop("_pdbx_prd_audit", prd_audit_cols)
    loop = gemmi_obj.find_loop("_pdbx_prd_audit.prd_id").get_loop()
    loop.set_all_values(prd_audit_df.to_numpy().transpose())

    # Move loop to original position
    table_loc_new = gemmi_obj.get_index("_pdbx_prd_audit.prd_id")
    gemmi_obj.move_item(table_loc_new, table_loc)


def run():
    """Runs main function of standalone script

    Returns:
        Updated PRD files
        csv file: Summary of updated PRD files (PRD and PRDCC)

    """

    # Get site OneDep config info
    cICommon = ConfigInfoAppCommon()

    na_values = [""]

    # Set annotation file
    annotation_csv_path = "data/atom_mapping.csv"

    # Read unified dataset
    df_ann = pd.read_csv(
        annotation_csv_path,
        na_values=na_values,
        keep_default_na=False,
    )

    df_ann.dropna(axis=0, how="all", inplace=True)

    df_name_changes = df_ann[
        df_ann["id"] != df_ann["new_atom_id"]
    ]

    df_name_changes = df_name_changes[
        ["chem_comp_id", "id", "new_atom_id"]
    ].drop_duplicates()

    set_ccds_with_name_changes = set(
        df_ann["chem_comp_id"].unique().tolist()
    )

    # Get all affected ccds
    ccd_list_str = "(" + str(set_ccds_with_name_changes)[1:-1] + ")"

    # Get all affected PRDs
    query_get_prds = """
SELECT DISTINCT t3.*
FROM (
SELECT DISTINCT
    cca.pdbx_component_comp_id AS ccd_id,
    cca.comp_id AS prd_id
FROM
    prdv4.chem_comp_atom cca
WHERE
    cca.pdbx_component_comp_id IN {}
UNION
SELECT DISTINCT
    preps.mon_id AS ccd_id,
    preps.prd_id AS prd_id
FROM
    prdv4.pdbx_reference_entity_poly_seq preps
WHERE
    preps.mon_id IN {}
) t3
    """.format(
        ccd_list_str, ccd_list_str
    )

    # Get SQL results and convert into DF
    sql_prd_results = WfDbApi().runSelectSQL(query_get_prds)
    df_sql_get_prds = pd.DataFrame(
        sql_prd_results,
        columns=["ccd_id", "prd_id"],
    )

    list_prds_to_fix = df_sql_get_prds["prd_id"].unique().tolist()

    # Create prd summary info DF
    df_prd_summary = pd.DataFrame(columns=["prd_id", "prd_updated", "prdcc_updated"])

    i = 1
    for prd_id in list_prds_to_fix:
        # Print progress
        print("PRD ID: ", prd_id, i)
        i += 1

        ccds_to_fix_in_prd = df_sql_get_prds.loc[
            df_sql_get_prds["prd_id"] == prd_id, "ccd_id"
        ].tolist()

        atom_names_to_fix_in_prd = df_name_changes[
            df_name_changes["chem_comp_id"].isin(ccds_to_fix_in_prd)
        ]

        prd_updated = update_prd_file("PRD", prd_id, atom_names_to_fix_in_prd, cICommon)
        prdcc_updated = update_prd_file(
            "PRDCC", prd_id, atom_names_to_fix_in_prd, cICommon
        )

        # Add summary info for the files that need updating
        new_row = pd.DataFrame(
            {
                "prd_id": [prd_id],
                "prd_updated": [prd_updated],
                "prdcc_updated": [prdcc_updated],
            }
        )

        # Append the new row to the DataFrame
        df_prd_summary = pd.concat([df_prd_summary, new_row], ignore_index=True)

    df_prd_summary.to_csv(
        "data/output_summaries/atom_rename_prd_summary.csv", index=False
    )


if __name__ == "__main__":
    run()

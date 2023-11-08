"""From annotation spreadsheet, adds backbone and terminal annotation to non-CCD files

Processing steps:
- Reads the backbone annotation CSV file
- Sets the entry statuses to include
- Obtains list of all entries containing CCDs with atom name changes
- Check all entries are uncompressed
- For each entry, updates atom names in mmCIF file
- If entry is NMR, updates CS/STR/MR files
- Writes summary file
- If PRD arg is set:
    - Obtains list of all PRDs containing CCDs with atom name changes
    - Updates PRD and PRDCC files
    - Writes PRD summary file

"""

import argparse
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


def update_cif_file(file_type, entry_id, df_atom_names_to_fix):
    """Find CIF file with entry ID, read and update categories with new atom names

    This can be used to update the following files:
        - mmCIF entry
        - CS
        - STR

    The categories that need updating are stored in {file_type}_items_to_update.csv
    The gemmi object is modified in place so is not returned as a variable.
    The output files are called the same as the original file but with the suffix .NEW

    Args:
        file_type (str): Can be 'MMCIF', 'CS', 'STR'
        entry_id (str): entry ID
        df_atom_names_to_fix (pd.DataFrame): DF with old/new atom mappings

    Returns:
        bool: If any changes have been made to block, return True
    """

    file_updated = "N/A"

    file_formats_dict = {
        "MMCIF": f"{entry_id}_model_P*.cif.V*",
        "STR": f"{entry_id}_nmr-data-str_P*.cif.V*",
        "CS": f"{entry_id}_cs_P*.cif.V*",
    }

    # Initiate file handler
    if file_type in ["MMCIF", "STR", "CS"]:
        ch = mmcifHandling(depID=entry_id)
        archive_path = ch.get_archive_path()

    else:
        raise ValueError("File name does not match accepted type")

    # Do nothing if there is no file to update
    files = glob.glob(os.path.join(archive_path, file_formats_dict[file_type]))
    if len(files) == 0:
        ch.remove_working_path()

        if file_type == "MMCIF":
            raise FileNotFoundError(
                f"mmCIF file for {entry_id} not found, check it's uncompressed"
            )

        return file_updated

    # Get latest file version from OneDep
    if file_type == "MMCIF":
        file_path = ch.copy_latest_model_to_working()
    elif file_type == "STR":
        file_path = ch.copy_latest_str_to_working()
    elif file_type == "CS":
        file_path = ch.copy_latest_cs_to_working()

    gemmi_obj = gemmi.cif.read(file_path)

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
        gemmi_obj.write_file(
            f"data/updated_non_ccd_files/{entry_id}_{file_type}.cif.NEW",
            gemmi.cif.Style.Aligned,
        )

        # Reformat with OneDep CIF parser
        cif_obj = mmCIFUtil(
            filePath=f"data/updated_non_ccd_files/{entry_id}_{file_type}.cif.NEW"
        )
        cif_obj.WriteCif(
            outputFilePath=f"data/updated_non_ccd_files/{entry_id}_{file_type}.cif.NEW"
        )

    else:
        file_updated = "N"

    if file_type in ["MMCIF", "STR", "CS"]:
        ch.remove_working_path()

    return file_updated


def update_mr_file(entry_id, df_atom_names_to_fix):
    """Find MR file with entry ID, read and update with new atom names

    The output files are called the same as the original file but with the suffix .NEW

    This finds rows where the old atom name and new atom names are found in
    the line with the correct whitespace around them. The old value is replaced
    with a mock value of XXXX or YYYY, recording which atom name + ccd id combindation
    has been replaced. Once all the atom names are updated in the row, then the mock
    values are replaced by the new atom names. This approach prevents the overwriting of
    the new values in a row.

    Args:
        entry_id (str): entry ID
        df_atom_names_to_fix (pd.DataFrame): DF with old/new atom mappings

    Returns:
        bool: If any changes have been made to block, return True
    """

    file_updated = "N/A"

    # Get the latest MR version
    ch = mmcifHandling(depID=entry_id)

    file_format = f"{entry_id}_mr_P*.mr.V*"
    archive_path = ch.get_archive_path()

    # Do nothing if there is no file to update
    files = glob.glob(os.path.join(archive_path, file_format))
    if len(files) == 0:
        ch.remove_working_path()

        return file_updated

    file_path = ch.copy_latest_mr_to_working()
    new_file_path = f"data/updated_non_ccd_files/{entry_id}_MR.mr.NEW"

    with open(file_path) as mr_file:
        with open(new_file_path, "w") as new_file:

            # Clear new file
            new_file.truncate(0)

            # For each line in MR file, check and replace atom names that need fixing
            for line in mr_file:

                new_line = line
                mock_value = "XXXX"
                updated_values = []

                for _, row in df_atom_names_to_fix.iterrows():

                    ccd_id = row["chem_comp_id"]
                    old_atom_name = row["id"]
                    new_atom_name = row["new_atom_id"]
                    len_old_name = len(old_atom_name)
                    len_new_name = len(new_atom_name)
                    len_diff = len_new_name - len_old_name

                    # Finds atom names separated from ccd id by a variable length
                    # of whitespace only. The atom name must follow a whitespace
                    pattern = r"((?<=\s){}\b)(?=\s+{})".format(old_atom_name, ccd_id)
                    pattern_found = re.search(pattern, new_line)

                    if pattern_found:

                        # If atom name goes from 4 to 1 characters
                        if len_old_name == 4 and len_new_name < 4:
                            space_pattern = r"((?<=\s){}\b)({})".format(
                                old_atom_name, (" " * -len_diff)
                            )
                            new_line = re.sub(
                                space_pattern, r"\1" + (-len_diff * " "), new_line
                            )

                            left_buffer = " "
                            right_buffer = " " * (3 - len_new_name)
                            new_atom_name = left_buffer + new_atom_name + right_buffer

                        # If atom name goes from 3 to 1 characters
                        elif len_old_name == 3 and len_new_name == 1:
                            space_pattern = r"((?<=\s){}\b)(?=\s+{})".format(
                                old_atom_name, (" " * -len_diff) + ccd_id
                            )
                            new_line = re.sub(
                                space_pattern, r"\1" + (-len_diff * " "), new_line
                            )
                            new_atom_name = new_atom_name + "  "

                        # If new name is longer and 4 chars, move name left 1 space
                        elif len_diff > 0 and len_new_name == 4:
                            space_pattern = r"((?<=\s){})(?=\s+{})".format(
                                " " + old_atom_name + (r"\s" * (len_diff - 1)), ccd_id
                            )
                            new_line = re.sub(space_pattern, old_atom_name, new_line)

                        # If name is longer, shorten gap by the length difference
                        elif len_diff > 0:
                            space_pattern = r"((?<=\s){})(?=\s+{})".format(
                                old_atom_name + (r"\s" * len_diff), ccd_id
                            )
                            new_line = re.sub(space_pattern, old_atom_name, new_line)

                        # If name is shorter, lengthen gap by the length difference
                        elif len_diff < 0:
                            space_pattern = r"((?<=\s){}\b)(?=\s+{})".format(
                                old_atom_name, (" " * -len_diff) + ccd_id
                            )
                            new_line = re.sub(
                                space_pattern, r"\1" + (-len_diff * " "), new_line
                            )

                        # Replace old atom name with new atom name
                        new_line = re.sub(pattern, mock_value, new_line)
                        mock_value = "YYYY"
                        updated_values.append((new_atom_name, ccd_id))
                        file_updated = "Y"

                # Replace mock values with new values
                if len(updated_values) > 0:
                    mock_pattern = r"((?<=\s){}\b)(?=\s+{})".format(
                        "XXXX", updated_values[0][1]
                    )
                    new_line = re.sub(mock_pattern, updated_values[0][0], new_line)
                if len(updated_values) > 1:
                    mock_pattern = r"((?<=\s){}\b)(?=\s+{})".format(
                        "YYYY", updated_values[1][1]
                    )
                    new_line = re.sub(mock_pattern, updated_values[1][0], new_line)
                if len(updated_values) > 2:
                    raise ValueError(
                        "MR file unexpectedly contains a row "
                        "where 2 or more atom names replaced."
                    )

                new_file.write(new_line)

    # If no changes, remove newly written file
    if file_updated != "Y":
        file_updated = "N"
        os.remove(new_file_path)

    ch.remove_working_path()

    return file_updated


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
            f"data/updated_non_ccd_files/{file_type}_{prd_id[4:]}.cif",
            gemmi.cif.Style.Aligned,
        )

        # Reformat with OneDep CIF parser
        cif_obj = mmCIFUtil(
            filePath=f"data/updated_non_ccd_files/{file_type}_{prd_id[4:]}.cif"
        )
        cif_obj.WriteCif(
            outputFilePath=f"data/updated_non_ccd_files/{file_type}_{prd_id[4:]}.cif"
        )

    return file_updated


def update_prd_audit(gemmi_obj):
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
    site = "PDBE"
    action_type = '"Other modification"'
    annotator = "MGB"
    details = '"Update atom names for backbone annotation"'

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


def run(update_prds=False):
    """Runs main function of standalone script

    Args:
        update_prds (bool): If true, also update PRDs

    Returns:
        Updated CIF and MR files
        csv file: Summary of updated entry files (mmCIF, STR, CS and MR)
        csv file: Summary of updated PRD files (PRD and PRDCC)

    """

    # Get site OneDep config info
    cICommon = ConfigInfoAppCommon()

    na_values = [""]

    status_to_include = [
        "REL",
        "AUTH",
        "HOLD",
        "HPUB",
        "REFI",
        "WAIT",
        "POLC",
        "PROC",
        "REPL",
    ]
    # status_to_exclude = ["OBS", "WDRN", "AUCO"]

    # Set annotation file
    annotation_csv_path = "data/fully_annotated_dataset.csv"

    # Read unified dataset
    df_ann = pd.read_csv(
        annotation_csv_path,
        na_values=na_values,
        keep_default_na=False,
    )

    df_ann.dropna(axis=0, how="all", inplace=True)

    df_ann_name_change_ccds = df_ann[df_ann["ids_changed"] == "Y"]

    df_name_changes = df_ann_name_change_ccds[
        df_ann_name_change_ccds["id"] != df_ann_name_change_ccds["new_atom_id"]
    ]

    df_name_changes = df_name_changes[
        ["chem_comp_id", "id", "new_atom_id"]
    ].drop_duplicates()

    set_ccds_with_name_changes = set(
        df_ann_name_change_ccds["chem_comp_id"].unique().tolist()
    )

    # Get all affected entries
    ccd_list_str = "(" + str(set_ccds_with_name_changes)[1:-1] + ")"

    query_get_entries = """
SELECT
    a.id,
    a.structure_id,
    UPPER(b.exp_method) as exp_method,
    UPPER(b.status_code) as status_code,
    b.process_site
FROM
    da_internal.chem_comp a,
    da_internal.rcsb_status b
WHERE
    a.structure_id = b.structure_id
    AND a.id IN {}
""".format(
        ccd_list_str
    )

    # Get SQL results and convert into DF
    sql_entry_results = WfDbApi().runSelectSQL(query_get_entries)
    df_sql_get_entries = pd.DataFrame(
        sql_entry_results,
        columns=["id", "structure_id", "exp_method", "status_code", "process_site"],
    )

    # Filter out all entries to work with
    df_entries_to_fix = df_sql_get_entries[
        df_sql_get_entries["status_code"].isin(status_to_include)
    ]

    list_entries_to_fix = df_entries_to_fix["structure_id"].unique().tolist()

    # Check all entry directories are uncompressed
    check_entries_uncompressed(list_entries_to_fix)

    # Create entry summary DF
    df_entry_summary = pd.DataFrame(
        columns=[
            "entry_id",
            "status",
            "mmcif_updated",
            "str_updated",
            "cs_updated",
            "mr_updated",
        ]
    )

    i = 1
    for entry_id in list_entries_to_fix:
        # Print progress
        print("Entry ID: ", entry_id, i)
        i += 1

        # Set summary data as 'N/A' by default
        entry_status = df_entries_to_fix.loc[
            df_entries_to_fix["structure_id"] == entry_id, "status_code"
        ].tolist()[0]

        ccds_to_fix_in_entry = df_entries_to_fix.loc[
            df_entries_to_fix["structure_id"] == entry_id, "id"
        ].tolist()

        atom_names_to_fix_in_entry = df_name_changes[
            df_name_changes["chem_comp_id"].isin(ccds_to_fix_in_entry)
        ]

        mmcif_updated = update_cif_file("MMCIF", entry_id, atom_names_to_fix_in_entry)

        str_updated = update_cif_file("STR", entry_id, atom_names_to_fix_in_entry)
        cs_updated = update_cif_file("CS", entry_id, atom_names_to_fix_in_entry)
        mr_updated = update_mr_file(entry_id, atom_names_to_fix_in_entry)

        # Add summary info for the files that need updating
        new_row = pd.DataFrame(
            {
                "status": [entry_status],
                "entry_id": [entry_id],
                "mmcif_updated": [mmcif_updated],
                "str_updated": [str_updated],
                "cs_updated": [cs_updated],
                "mr_updated": [mr_updated],
            }
        )

        # Append the new row to the DataFrame
        df_entry_summary = pd.concat([df_entry_summary, new_row], ignore_index=True)

    df_entry_summary.to_csv(
        "data/output_summaries/backbone_atom_rename_entry_summary.csv", index=False
    )

    if not update_prds:
        return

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
        "data/output_summaries/backbone_atom_rename_prd_summary.csv", index=False
    )


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()

    cmd_parser.add_argument(
        "--update_prds",
        action="store_true",
        help="Also update PRDs",
    )

    cmd_args = cmd_parser.parse_args()

    run(update_prds=cmd_args.update_prds)

"""From annotation spreadsheet, adds backbone and terminal annotation to CCD files

Processing steps:
- Reads the backbone annotation CSV file
- It checks for any comments and empty cells in the annotation spreadsheet
- If required it downloads the CCD file
- For each CCD in this file:
    - Reads the CCD file
    - Updates atom naming and leaving atoms
        - Needs to update both chem_comp_atom and chem_comp_bond
    - Adds new items for backbone/N/C-terminal flags
    - Adds audit data
    - Saves CCD file in new directory

Args:
    --exclude_rename: Do not update atom_id and alt_atom_id values
    --exclude_peptide: Do not update peptide CCDs with backbone data
    --exclude_non_peptide: Do not update non-peptide CCDs with backbone data
    --no_warn: Ignore critical warnings

"""

import argparse
import sys
from datetime import datetime

import gemmi
import pandas as pd
from wwpdb.io.file.mmCIFUtil import mmCIFUtil
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

# Local import
sys.path.append("../../../")
from remediation.utils.ligand import get_ccd_path
from remediation.utils.parse import gemmi_mmcif_category_to_df


def update_chem_comp_atom(gemmi_obj, new_ccd_data_df, excl_rename=False):
    """Updates chem_comp_atom data with new annotation data

    This is performed in-place so nothing is returned.

    Args:
        gemmi_obj (gemmi.cif.Block): CIF block object containing CCD data
        new_ccd_data_df (pd.DataFrame): DF containing new annotations for CCD
        excl_rename (bool): If True, do not update atom_id and alt_atom_id values

    Returns:
        None

    """

    chem_comp_atom_df = gemmi_mmcif_category_to_df(gemmi_obj, "_chem_comp_atom.")

    # Cols to replace existing cols
    cols_to_replace_existing = [
        "new_leaving_atom_flag",
        "new_atom_id",
        "new_alt_atom_id",
    ]

    # New columns
    new_cols = [
        "pdbx_backbone_atom_flag",
        "pdbx_n_terminal_atom_flag",
        "pdbx_c_terminal_atom_flag",
    ]

    # If the backbone columns exist, drop them
    for column_name in new_cols:
        if column_name in chem_comp_atom_df.columns:
            chem_comp_atom_df.drop(column_name, axis=1, inplace=True)

    # Rename columns
    new_ccd_data_df = new_ccd_data_df.rename(
        columns={
            "id": "atom_id",
            "new_backbone_flag": new_cols[0],
            "new_N_term_flag": new_cols[1],
            "new_C_term_flag": new_cols[2],
        },
    )

    # Add new columns to chem_comp_atom DF
    chem_comp_atom_df = pd.merge(
        chem_comp_atom_df,
        new_ccd_data_df[["atom_id"] + new_cols + cols_to_replace_existing],
        on="atom_id",
        how="left",
    )

    # Update leaving atom, atom_id and alt_atom_id
    chem_comp_atom_df["pdbx_leaving_atom_flag"] = chem_comp_atom_df[
        "new_leaving_atom_flag"
    ]

    if not excl_rename:
        chem_comp_atom_df["atom_id"] = chem_comp_atom_df["new_atom_id"]
        chem_comp_atom_df["alt_atom_id"] = chem_comp_atom_df["new_alt_atom_id"]
    else:
        pass

    # Reorder cols and drop any extra cols
    chem_comp_atom_cols = list(chem_comp_atom_df.columns)
    chem_comp_atom_cols = chem_comp_atom_cols[:9] + new_cols + chem_comp_atom_cols[9:-6]
    chem_comp_atom_df = chem_comp_atom_df[chem_comp_atom_cols]

    # Update the Gemmi CCD using transformed DF
    loop = gemmi_obj.find_loop("_chem_comp_atom.comp_id").get_loop()
    gemmi_obj.init_mmcif_loop("_chem_comp_atom", chem_comp_atom_cols)
    loop.set_all_values(chem_comp_atom_df.to_numpy().transpose())


def update_chem_comp_bond(gemmi_obj, new_ccd_data_df):
    """Updates chem_comp_bond data with atom ids

    This is performed in-place so nothing is returned.

    Args:
        gemmi_obj (gemmi.cif.Block): CIF block object containing CCD data
        new_ccd_data_df (pd.DataFrame): DF containing new annotations for CCD

    Returns:
        None

    """

    # Only change category if atom name change flagged
    if new_ccd_data_df["ids_changed"].iloc[0] == "N":
        return None

    chem_comp_bond_df = gemmi_mmcif_category_to_df(gemmi_obj, "_chem_comp_bond.")
    chem_comp_bond_cols = list(chem_comp_bond_df.columns)

    # Map to dictionary
    atom_map_dict = pd.Series(
        new_ccd_data_df.new_atom_id.values, index=new_ccd_data_df.id
    ).to_dict()

    # Replace atom ids
    chem_comp_bond_df.replace({"atom_id_1": atom_map_dict}, inplace=True)
    chem_comp_bond_df.replace({"atom_id_2": atom_map_dict}, inplace=True)

    # Update the Gemmi CCD using transformed DF
    loop = gemmi_obj.find_loop("_chem_comp_bond.comp_id").get_loop()
    gemmi_obj.init_mmcif_loop("_chem_comp_bond", chem_comp_bond_cols)
    loop.set_all_values(chem_comp_bond_df.to_numpy().transpose())


def update_modified_date(gemmi_obj):
    """Updates chem_comp.pdbx_modified_date

    This is performed in-place so nothing is returned.

    Args:
        gemmi_obj (gemmi.cif.Block): CIF block object containing CCD data

    Returns:
        None

    """

    date = str(datetime.today().strftime("%Y-%m-%d"))
    gemmi_obj.set_pair("_chem_comp.pdbx_modified_date", date)


def update_chem_comp_audit(gemmi_obj):
    """Updates pdbx_chem_comp_audit data with new row

    This is performed in-place so nothing is returned.

    Args:
        gemmi_obj (gemmi.cif.Block): CIF block object containing CCD data

    Returns:
        None

    """

    chem_comp_audit_df = gemmi_mmcif_category_to_df(gemmi_obj, "_pdbx_chem_comp_audit.")
    chem_comp_audit_cols = list(chem_comp_audit_df.columns)

    ccd_id = gemmi_obj.find_value("_chem_comp.id")
    action_type = '"Modify backbone"'
    date = str(datetime.today().strftime("%Y-%m-%d"))
    site = "PDBE"
    annotator = "MGB"
    details = "?"

    new_row = pd.DataFrame(
        [
            {
                "comp_id": ccd_id,
                "action_type": action_type,
                "date": date,
                "processing_site": site,
                "annotator": annotator,
                "details": details,
            }
        ],
        columns=chem_comp_audit_cols,
    )

    chem_comp_audit_df = pd.concat([chem_comp_audit_df, new_row])

    # Remove old table
    table = gemmi_obj.find_mmcif_category("_pdbx_chem_comp_audit.")
    table_loc = gemmi_obj.get_index("_pdbx_chem_comp_audit.comp_id")
    table.erase()

    # Write new table
    gemmi_obj.init_mmcif_loop("_pdbx_chem_comp_audit", chem_comp_audit_cols)
    loop = gemmi_obj.find_loop("_pdbx_chem_comp_audit.comp_id").get_loop()
    loop.set_all_values(chem_comp_audit_df.to_numpy().transpose())

    # Move loop to original position
    table_loc_new = gemmi_obj.get_index("_pdbx_chem_comp_audit.comp_id")
    gemmi_obj.move_item(table_loc_new, table_loc)


def update_peptide_ccds(cICommon, peptide_ccd_ids, bb_ann_df, excl_rename):
    """Update all peptide CCDs

    This is performed in-place with the output written to disk.

    Args:
        cICommon (obj): Config info obj
        peptide_ccd_ids (list): list of all CCD IDs annotated with peptide backbone
        bb_ann_df (pd.DataFrame): DF containing peptide backbone annotation data
        excl_rename (bool): Flag to indicate if atom renaming should be performed
    """

    for ccd_id in peptide_ccd_ids:

        ccd_df = bb_ann_df.loc[bb_ann_df["chem_comp_id"] == ccd_id].copy()

        # Read ccd as Gemmi obj
        ccd_path = get_ccd_path(ccd_id, cICommon)
        gemmi_ccd = gemmi.cif.read(ccd_path)[-1]

        # Update CCD categories
        update_chem_comp_atom(gemmi_ccd, ccd_df, excl_rename)

        if not excl_rename:
            update_chem_comp_bond(gemmi_ccd, ccd_df)

        update_modified_date(gemmi_ccd)
        update_chem_comp_audit(gemmi_ccd)

        # Write the new CCD to file
        gemmi_ccd.write_file(
            f"data/updated_ccd_files/{ccd_id}.cif",
            gemmi.cif.Style.Aligned,
        )

        # Reformat with OneDep CIF parser
        cif_obj = mmCIFUtil(filePath=f"data/updated_ccd_files/{ccd_id}.cif")
        cif_obj.WriteCif(outputFilePath=f"data/updated_ccd_files/{ccd_id}.cif")

    # Create summary csv
    summary_df = bb_ann_df[["chem_comp_id", "ids_changed"]].drop_duplicates()
    summary_df = summary_df.sort_values(by="chem_comp_id")
    summary_df = summary_df.rename(
        columns={"chem_comp_id": "ccd_id", "ids_changed": "atom_ids_changed"}
    )
    summary_df.to_csv(
        "data/output_summaries/backbone_atom_ccd_summary.csv", index=False
    )


def update_non_peptide_ccds(cICommon, peptide_ccd_ids):
    """Update all non-peptide CCDs with blank backbone items

    This is performed in-place with the output written to disk.

    Args:
        cICommon (obj): Config info obj
        peptide_ccd_ids (list): list of all CCD IDs annotated with peptide backbone
    """

    new_cols = [
        "pdbx_backbone_atom_flag",
        "pdbx_n_terminal_atom_flag",
        "pdbx_c_terminal_atom_flag",
    ]

    query_get_all_ccd = """
        SELECT cc.Component_ID
        FROM compv4.chem_comp cc
        """

    # List of all non-peptide CCD IDs
    sql_results = WfDbApi().runSelectSQL(query_get_all_ccd)
    non_peptide_ccd_ids = [item for sublist in sql_results for item in sublist]
    non_peptide_ccd_ids = sorted(list(set(non_peptide_ccd_ids) - set(peptide_ccd_ids)))

    ccds_to_exclude = ["UNL", "UVL", "UVR"]
    non_peptide_ccd_ids = [
        item for item in non_peptide_ccd_ids if item not in ccds_to_exclude
    ]

    for ccd_id in non_peptide_ccd_ids:

        # Read as gemmi obj
        ccd_path = get_ccd_path(ccd_id, cICommon)
        gemmi_ccd = gemmi.cif.read(ccd_path)[-1]

        # Update chem_comp_atom
        chem_comp_atom_df = gemmi_mmcif_category_to_df(gemmi_ccd, "_chem_comp_atom.")

        # If the backbone columns exist, drop them
        for column_name in new_cols:
            if column_name in chem_comp_atom_df.columns:
                chem_comp_atom_df.drop(column_name, axis=1, inplace=True)

        col_ins_pos = chem_comp_atom_df.columns.get_loc("pdbx_stereo_config") + 1
        chem_comp_atom_df.insert(col_ins_pos, "pdbx_c_terminal_atom_flag", "N")
        chem_comp_atom_df.insert(col_ins_pos, "pdbx_n_terminal_atom_flag", "N")
        chem_comp_atom_df.insert(col_ins_pos, "pdbx_backbone_atom_flag", "N")
        cols = list(chem_comp_atom_df.columns)

        try:
            loop = gemmi_ccd.find_loop("_chem_comp_atom.comp_id").get_loop()
            gemmi_ccd.init_mmcif_loop("_chem_comp_atom", cols)
            loop.set_all_values(chem_comp_atom_df.to_numpy().transpose())

        # If contains only 1 atom, create pairs and move to original position
        except AttributeError:
            cat_loc = gemmi_ccd.get_index("_chem_comp_atom.comp_id")
            i = 1
            for item in reversed(chem_comp_atom_df.columns):
                gemmi_ccd.set_pair(
                    "_chem_comp_atom." + item, chem_comp_atom_df[item][0]
                )
                item_loc = gemmi_ccd.get_index("_chem_comp_atom." + item)
                gemmi_ccd.move_item(item_loc, cat_loc + 1)
                i += 1

        # Write the new CCD to file
        gemmi_ccd.write_file(
            f"data/updated_ccd_files/{ccd_id}.cif",
            gemmi.cif.Style.Aligned,
        )

        # Reformat with OneDep CIF parser
        cif_obj = mmCIFUtil(filePath=f"data/updated_ccd_files/{ccd_id}.cif")
        cif_obj.WriteCif(outputFilePath=f"data/updated_ccd_files/{ccd_id}.cif")


def run(
    exclude_rename=False,
    exclude_peptide=False,
    exclude_non_peptide=False,
    no_warn=False,
):
    """Runs main function of standalone script

    Args:
        exclude_rename (bool): If True, don't update the atom IDs
        exclude_peptide (bool): If True, don't update peptide CCDs
        exclude_non_peptide (bool): If True, don't update non-peptide CCDs
        no_warn (bool): When True, skip all critical warnings about the input dataset

    Returns:
        CIF files: Containing new backbone data

    """

    # Get site OneDep config info
    cICommon = ConfigInfoAppCommon()

    na_values = [""]

    # Read unified dataset
    annotation_df = pd.read_csv(
        "data/fully_annotated_dataset.csv",
        na_values=na_values,
        keep_default_na=False,
    )

    # List all peptide CCD IDs to add backbone annotation to
    peptide_ccd_ids = annotation_df["chem_comp_id"].dropna().unique().tolist()

    # Remove gaps from df
    annotation_df = annotation_df.dropna(axis=0, how="all")

    # Warning that there are unresolved issues in the comments
    if (not no_warn) and (not pd.isnull(annotation_df["comments"]).all()):
        raise ValueError("Unresolved issues in the annotation comments")

    # Warning that there are gaps in the annotation
    any_missing_annotation = (
        annotation_df[
            [
                "new_atom_id",
                "new_leaving_atom_flag",
                "new_backbone_flag",
                "new_N_term_flag",
                "new_C_term_flag",
                "new_alt_atom_id",
            ]
        ]
        .isnull()
        .values.any()
    )

    if (not no_warn) and any_missing_annotation:
        raise ValueError("Annotation dataset is incomplete and contains empty cells")

    # Update peptide CCDs with backbone items and name standardisation
    if not exclude_peptide:
        update_peptide_ccds(cICommon, peptide_ccd_ids, annotation_df, exclude_rename)

    # Update non-peptide CCDs with ? values for backbone items
    if not exclude_non_peptide:
        update_non_peptide_ccds(cICommon, peptide_ccd_ids)


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()

    cmd_parser.add_argument(
        "--exclude_rename",
        help="Do not update atom_id and alt_atom_id values",
        action="store_true",
    )

    cmd_parser.add_argument(
        "--exclude_peptide",
        help="Do not update backbone data for peptide CCDs",
        action="store_true",
    )

    cmd_parser.add_argument(
        "--exclude_non_peptide",
        help="Do not update backbone data for non-peptide CCDs",
        action="store_true",
    )

    cmd_parser.add_argument(
        "--no_warn",
        help="Ignores critical warnings",
        action="store_true",
    )

    cmd_args = cmd_parser.parse_args()

    run(
        exclude_rename=cmd_args.exclude_rename,
        exclude_peptide=cmd_args.exclude_peptide,
        exclude_non_peptide=cmd_args.exclude_non_peptide,
        no_warn=cmd_args.no_warn,
    )

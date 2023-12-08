"""From annotation spreadsheet, updates atom naming in CCD files

Processing steps:
- Reads the annotation CSV file
- It checks for any comments and empty cells in the annotation spreadsheet
- If required it downloads the CCD file
- For each CCD in this file:
    - Reads the CCD file
    - Updates atom naming
        - Needs to update both chem_comp_atom and chem_comp_bond
    - Adds audit data
    - Saves CCD file in new directory

Args:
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


def update_chem_comp_atom(gemmi_obj, new_ccd_data_df):
    """Updates chem_comp_atom data with new annotation data

    This is performed in-place so nothing is returned.

    Args:
        gemmi_obj (gemmi.cif.Block): CIF block object containing CCD data
        new_ccd_data_df (pd.DataFrame): DF containing new annotations for CCD

    Returns:
        None

    """

    chem_comp_atom_df = gemmi_mmcif_category_to_df(gemmi_obj, "_chem_comp_atom.")

    # Cols to replace existing cols
    cols_to_replace_existing = [
        "new_atom_id",
        "new_alt_atom_id",
    ]

    # Rename columns
    new_ccd_data_df = new_ccd_data_df.rename(
        columns={
            "id": "atom_id",
        },
    )

    # Update atom_id and alt_atom_id
    chem_comp_atom_df["atom_id"] = chem_comp_atom_df["new_atom_id"]
    chem_comp_atom_df["alt_atom_id"] = chem_comp_atom_df["new_alt_atom_id"]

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


def update_chem_comp_audit(gemmi_obj, site, action_type, annotator, details):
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
    date = str(datetime.today().strftime("%Y-%m-%d"))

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


def update_ccds(cICommon, ccd_ids, ann_df):
    """Update all CCDs with new atom naming

    This is performed in-place with the output written to disk.

    Args:
        cICommon (obj): Config info obj
        ccd_ids (list): list of all CCD IDs annotated with updated atom names
        ann_df (pd.DataFrame): DF containing atom mapping annotation data
    """

    for ccd_id in ccd_ids:

        ccd_df = ann_df.loc[ann_df["chem_comp_id"] == ccd_id].copy()

        # Read ccd as Gemmi obj
        ccd_path = get_ccd_path(ccd_id, cICommon)
        gemmi_ccd = gemmi.cif.read(ccd_path)[-1]

        # Update CCD categories
        update_chem_comp_atom(gemmi_ccd, ccd_df)
        update_chem_comp_bond(gemmi_ccd, ccd_df)
        update_modified_date(gemmi_ccd)
        update_chem_comp_audit(gemmi_ccd)

        # Write the new CCD to file
        gemmi_ccd.write_file(
            f"data/updated_ccds/{ccd_id}.cif",
            gemmi.cif.Style.Aligned,
        )

        # Reformat with OneDep CIF parser
        cif_obj = mmCIFUtil(filePath=f"data/updated_ccds/{ccd_id}.cif")
        cif_obj.WriteCif(outputFilePath=f"data/updated_ccds/{ccd_id}.cif")

    # Create summary csv
    summary_df = ann_df[["chem_comp_id"]].drop_duplicates()
    summary_df = summary_df.sort_values(by="chem_comp_id")
    summary_df = summary_df.rename(
        columns={"chem_comp_id": "ccd_id"}
    )
    summary_df.to_csv(
        "data/output_summaries/atom_rename_ccd_summary.csv", index=False
    )

def run(
    no_warn=False,
):
    """Runs main function of standalone script

    Args:
        no_warn (bool): When True, skip all critical warnings about the input dataset

    Returns:
        CCD files: Containing updated atom naming

    """

    # Get site OneDep config info
    cICommon = ConfigInfoAppCommon()

    na_values = [""]

    # Read unified dataset
    annotation_df = pd.read_csv(
        "data/atom_mapping.csv",
        na_values=na_values,
        keep_default_na=False,
    )

    # List all peptide CCD IDs to update atom naming annotation to
    ccd_ids = annotation_df["chem_comp_id"].dropna().unique().tolist()

    # Remove gaps from df
    annotation_df = annotation_df.dropna(axis=0, how="all")

    # Warning that there are unresolved issues in the comments
    if (not no_warn) and (not pd.isnull(annotation_df["comments"]).all()):
        raise ValueError("Unresolved issues in the annotation comments")

    # Warning that there are gaps in the annotation
    any_missing_annotation = (
        annotation_df[
            [
                "chem_comp_id",
                "atom_id",
                "new_atom_id",
            ]
        ]
        .isnull()
        .values.any()
    )

    if (not no_warn) and any_missing_annotation:
        raise ValueError("Annotation dataset is incomplete and contains empty cells")

    # Update CCDs with atom renaming
    update_ccds(cICommon, ccd_ids, annotation_df)


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()

    cmd_parser.add_argument(
        "--no_warn",
        help="Ignores critical warnings",
        action="store_true",
    )

    cmd_args = cmd_parser.parse_args()

    run(
        no_warn=cmd_args.no_warn,
    )

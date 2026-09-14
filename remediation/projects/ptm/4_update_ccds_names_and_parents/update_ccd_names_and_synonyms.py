"""Updates CCD name and synonyms.

Processing steps:
- Reads CSV file containing CCD IDs, names and synonyms to be modified.
- For each CCD in this file:
    - Reads the CCD file
    - Updates CCD name in chem_comp.name
    - Update audit record
    - Update synonyms
        - Add old name to synonyms in pdbx_chem_comp_synonyms if needed
        - Remove synonym from pdbx_chem_comp_synonyms if required
        - if pdbx_chem_comp_synonyms is modified
            - Update audit record
            - Update list of synonyms in chem_comp.pdbx_synonyms
            - Update order number in pdbx_chem_comp_synonyms
    - Save CCD file in new directory
"""

from datetime import datetime
import pandas as pd
import sys

# Local import
sys.path.append("../../../../")
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.ligand import add_audit_row
from audit_cli import filter_df_to_ccds


def add_synonym(ccd_obj, synonym, comp_id):
    """Adds synonym to pdbx_chem_comp_synonyms category.

    Args:
        ccd_obj (mmCIF_handling.mmcifHandling): CCD CIF obj where synonym are added.
        synonym (str): Synonym to be added.
        comp_id (str): CCD ID.

    Returns:
        None

    """

    # Get synonyms in CIF file
    cat = ccd_obj.get_category_list_of_dictionaries("pdbx_chem_comp_synonyms")

    # Dictionary used to add data to category
    synonym_dict = {
        "items": ["ordinal", "comp_id", "name", "provenance", "type"],
        "values": [["1", comp_id, synonym, "PDB", ""]],
    }

    if not cat:  # if no synonyms in file, add new category.
        ccd_obj.add_new_category("pdbx_chem_comp_synonyms", synonym_dict)

    else:  # Add synonyms to present category.
        ccd_obj.add_data_to_category({"pdbx_chem_comp_synonyms": synonym_dict})


def delete_synonym(ccd_obj, synonym):
    """Removes synonym from pdbx_chem_comp_synonyms category.

    Args:
        ccd_obj (mmCIF_handling.mmcifHandling): CCD CIF obj where synonym is deleted.
       synonym (str): Synonym to be removed.

    Returns:
        None

    """
    # Get list of synonyms in pdbx_chem_comp_synonyms category.
    names = ccd_obj.get_cat_item_values("pdbx_chem_comp_synonyms", "name")

    # Get index of synonym to be removed in list of synonyms.
    try:
        index = names.index(synonym)  # Get index inb list

        if len(names) == 1:  # Remove whole category if only one synonym present
            ccd_obj.remove_category("pdbx_chem_comp_synonyms")

        else:  # Remove synonym based in index
            ccd_obj.remove_row("pdbx_chem_comp_synonyms", row=index)

    except:  # Raise exception if synonym not found.
        print("Synonym to be removed can not be found in pdbx_chem_comp_synonym.")


def update_synonyms_item(ccd_obj):
    """Updates list of synonyms in chem_comp.pdbx_synonyms.

    Synonyms in the list must be separated by semicolon and space.

    Args:
       ccd_obj (mmCIF_handling.mmcifHandling): CCD CIF obj where synonyms are updated.

    Returns:
       None

    """

    # Get list of synonyms in pdbx_chem_comp_synonyms
    names = ccd_obj.get_cat_item_values("pdbx_chem_comp_synonyms", "name")

    synonyms = ""
    # Add synonyms to string
    if len(names) == 1:  # Only one synonyms
        synonyms = names[0]

    elif not names:  # No synonyms
        synonyms = "?"

    else:  # Multiple synonyms
        for index, synonym in enumerate(names):
            if index == 0:
                synonyms += synonym

            else:
                synonyms += f"; {synonym}"  # Add semicolon for additional synonyms.

    # Add synonyms to chem_comp.pdbx_synonyms
    ccd_obj.set_item("chem_comp", "pdbx_synonyms", synonyms)


def update_synonym_loop_ordinal(ccd_obj):
    """Updates synonyms ordinal in pdbx_chem_comp_synonyms.

    Updates ordinal after modifications has been done to pdbx_chem_comp_synonyms.

    Args:
        ccd_obj (mmCIF_handling.mmcifHandling): CCD CIF obj to be updated.

    Returns:
        None

    """
    # List of order number
    numbers = ccd_obj.get_cat_item_values("pdbx_chem_comp_synonyms", "ordinal")

    # Update numbering only when synonyms in the list
    if len(numbers) != 0:
        for index in range(len(numbers)):
            ccd_obj.set_item(
                "pdbx_chem_comp_synonyms", "ordinal", str(index + 1), row_index=index
            )


def check_old_name_in_cif(ccd_obj, old_name):
    """Checks whether old name matches the name in CIF file.

    Checks whether CCD old name provided in the CSV file matches the name in CIF file
    chem_comp category. Returns True if both values are the same

    Args:
        ccd_obj (mmCIF_handling.mmcifHandling): CCD CIF obj to be updated.
        old_name (str): Old name defined in the CSV file.

    Returns:
        Bool: Returns True if old name matches the name in CIF file,
              otherwise it returns False.
    """

    # Get chem_comp in CIF file
    chem_comp = ccd_obj.get_category_list_of_dictionaries("chem_comp")[0]
    ccd_id = chem_comp["id"]

    # Old name in Cif file
    cif_name = chem_comp["name"]

    # Check if old name matches the Cif file
    if old_name != cif_name:
        print(
            f"Mismatch - CCD {ccd_id}, old name: {old_name},"
            f" in CIF file: {cif_name}\n"
        )
        return False

    return True


def run(
    ccd_csv_path,
    ccd_input_dir,
    ccd_output_dir,
    summary_output_path,
    annotator="MGB",
    processing_site="PDBE",
    details="PTM remediation",
    ccd_ids=None,
):
    """Updates CCD names and synonyms.

    Updates order number after modifications has been done to pdbx_chem_comp_synonyms.

    Args:
        ccd_csv_path (str): Path to CSV file with information about CCD that needs
                            modification and the modification needed. Such file must
                            have the following headers:
                                - ccd_id
                                - old_name
                                - new_name
                                - move_old_name_to_synonyms_loop
                                - synonym_to_remove_from_synonyms_loop
        ccd_input_dir (str): Path to folder containing CCD CIF files to be modified.
        ccd_output_dir (str): Path to folder where modified files will be saved.
        summary_output_path (str): Path to folder where output summary will be saved.

    Returns:
        None

    """

    # Date today
    date = datetime.today().strftime("%Y-%m-%d")

    # Open CSV file to Pandas data frame.
    df = pd.read_csv(ccd_csv_path, dtype=str, keep_default_na=False, na_values=["_"])
    df = filter_df_to_ccds(df, ccd_ids)

    # Open output summary CSV file
    df_summary = pd.read_csv(summary_output_path, dtype=str, keep_default_na=False)

    for _, row in df.iterrows():
        # open CCD CIF file
        ccd_id = row["ccd_id"]

        print(f"Running name update for {ccd_id}")

        ccd_path = f"{ccd_input_dir}/{ccd_id}.cif"
        ccd_obj = mmcifHandling.read_cif(ccd_path)

        # Update name
        old_name = ccd_obj.get_cat_item_value("chem_comp", "name", row=0)
        new_name = row["new_name"]

        # Check if old name matches the one in the cif file
        if not check_old_name_in_cif(ccd_obj, old_name):
            print(
                "Warning there is a mismatch in the current CCD name "
                "between input CSV and current CCD value"
            )

        # Update chem_com name with new value
        ccd_obj.set_item("chem_comp", "name", new_name)

        # Update audit
        add_audit_row(ccd_obj, "Modify name", date, processing_site, annotator, details)

        # Update modification date
        ccd_obj.set_item("chem_comp", "pdbx_modified_date", date)

        # Modify Synonym
        synonym_modified = False  # Track if synonym list in the file is modified

        # Add old name to synonyms
        if row["move_old_name_to_synonyms_loop"] == "Y":
            add_synonym(ccd_obj, old_name, ccd_id)
            synonym_modified = True

        # Remove synonym indicated in synonym_to_remove_from_synonyms_loop
        synonym = row["synonym_to_remove_from_synonyms_loop"]

        if synonym != "":
            delete_synonym(ccd_obj, synonym)
            synonym_modified = True

        # Update synonyms list and audit record if synonym list was modified.
        if synonym_modified:
            # Update synonyms
            update_synonyms_item(ccd_obj)

            # Update audit
            add_audit_row(
                ccd_obj, "Modify synonyms", date, processing_site, annotator, details
            )

            # Update synonym number order
            update_synonym_loop_ordinal(ccd_obj)

            # Update summary dataset
            df_summary.loc[df_summary["ccd_id"] == ccd_id, "synonym_updated"] = "Y"

        # Write new file
        output_file = f"{ccd_output_dir}/{ccd_id}.cif"
        ccd_obj.set_output_mmcif(output_file)
        ccd_obj.write_mmcif()

        df_summary.loc[df_summary["ccd_id"] == ccd_id, "name_updated"] = "Y"

    # Write output summary
    df_summary.to_csv(summary_output_path, index=False)


if __name__ == "__main__":
    import argparse

    from audit_cli import add_audit_arguments, add_ccd_argument, parse_ccd_ids

    parser = argparse.ArgumentParser(
        description="Update CCD chemical names and synonyms."
    )
    add_audit_arguments(parser)
    add_ccd_argument(parser)
    args = parser.parse_args()

    run(
        "data/input_datasets/ccds_with_names_to_update.csv",
        "data/updated_ccd_files",
        "data/updated_ccd_files",
        "data/output_summaries/update_ccd_summary.csv",
        annotator=args.annotator,
        processing_site=args.processing_site,
        details=args.details,
        ccd_ids=parse_ccd_ids(args.ccd),
    )

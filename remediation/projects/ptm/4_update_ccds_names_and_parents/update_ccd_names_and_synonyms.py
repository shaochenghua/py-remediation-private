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


def add_synonym(cif, synonym, comp_id):
    """Adds synonym to pdbx_chem_comp_synonyms category.

    Args:
        cif (mmCIF_handling.mmcifHandling): CIF object where synonym will be added.
        synonym (str): Synonym to be added.
        comp_id (str): CCD ID.

    Returns:
        None

    """

    # Get synonyms in CIF file
    cat = cif.get_category_list_of_dictionaries("pdbx_chem_comp_synonyms")

    # Dictionary used to add data to category
    synonym_dict = {
        "items": ["ordinal", "comp_id", "name", "provenance", "type"],
        "values": [["1", comp_id, synonym, "PDB", ""]],
    }

    if cat == []:  # if no synonyms in file, add new category.
        cif.add_new_category("pdbx_chem_comp_synonyms", synonym_dict)

    else:  # Add synonyms to present category.
        cif.add_data_to_category({"pdbx_chem_comp_synonyms": synonym_dict})


def delete_synonym(cif, synonym):
    """Removes synonym from pdbx_chem_comp_synonyms category.

    Args:
        cif (mmCIF_handling.mmcifHandling): CCD CIF object from where the synonym will deleted.
       synonym (str): Synonym to be removed.

    Returns:
        None

    """
    # Get list of synonyms in pdbx_chem_comp_synonyms category.
    names = cif.get_cat_item_values("pdbx_chem_comp_synonyms", "name")

    # Get index of synonym to be removed in list of synonyms.
    try:
        index = names.index(synonym)  # Get index inb list

        if len(names) == 1:  # Remove whole category if only one synonym present
            cif.remove_category("pdbx_chem_comp_synonyms")

        else:  # Remove synonym based in index
            cif.remove_row("pdbx_chem_comp_synonyms", row=index)

    except:  # Rise exception if synonym not found.
        print("Synonym to be removed can not be found in pdbx_chem_comp_synonym.")


def update_synonyms(cif):
    """Updates list of synonyms in chem_comp.pdbx_synonyms.

    Synonyms in the list must be separated by semicolon and space.

    Args:
       cif (mmCIF_handling.mmcifHandling): CCD CIF object where synonyms will be updated.

    Returns:
       None

    """

    # Get list of synonyms in pdbx_chem_comp_synonyms
    names = cif.get_cat_item_values("pdbx_chem_comp_synonyms", "name")

    # String with synonyms list
    synonyms = ""

    # Add synonyms to string
    if len(names) == 1:  # Only one synonyms
        synonyms = names[0]

    elif names == []:  # No synonyms
        synonyms = "?"

    else:  # Multiple synonyms
        for index, synonym in enumerate(names):
            if index == 0:
                synonyms += synonym

            else:
                synonyms += "; {}".format(
                    synonym
                )  # Add semicolon for additional synonyms.

    # Add synonyms to chem_comp.pdbx_synonyms
    cif.set_item("chem_comp", "pdbx_synonyms", synonyms)


def update_audit_synonym(cif, ccd_id):
    """Updates pdbx_chem_comp_audit record.

    Updates pdbx_chem_comp_audit record if synonyms list were modified.

    Args:
        cif (mmCIF_handling.mmcifHandling): CCD CIF object to be updated.
        ccd_id (str): CCD ID.

    Returns:
        None

    """

    # Get current date.
    date = datetime.today().strftime("%Y-%m-%d")

    # Dictionary used to add data to category
    audit_dict = {
        "items": [
            "comp_id",
            "action_type",
            "date",
            "processing_site",
            "annotator",
            "details",
        ],
        "values": [[ccd_id, "Modify synonyms", date, "PDBE", "MGB", "PTM remediation"]],
    }

    # Add record to pdbx_chem_comp_audit
    cif.add_data_to_category({"pdbx_chem_comp_audit": audit_dict})


def update_audit_name(cif, ccd_id):
    """Updates pdbx_chem_comp_audit record.

    Updates pdbx_chem_comp_audit record if CCD name was modified.

    Args:
        cif (mmCIF_handling.mmcifHandling): CCD CIF object to be updated.
        ccd_id (str): CCD ID.

    Returns:
        None

    """

    # Get current date.
    date = datetime.today().strftime("%Y-%m-%d")

    # Dictionary used to add data to category
    audit_dict = {
        "items": [
            "comp_id",
            "action_type",
            "date",
            "processing_site",
            "annotator",
            "details",
        ],
        "values": [[ccd_id, "Modify name", date, "PDBE", "MGB", "PTM remediation"]],
    }

    # Add record to pdbx_chem_comp_audit
    cif.add_data_to_category({"pdbx_chem_comp_audit": audit_dict})


def update_synonym_number(cif):
    """Updates synonyms order number in pdbx_chem_comp_synonyms.

    Updates order number after modifications has been done to pdbx_chem_comp_synonyms.

    Args:
        cif (mmCIF_handling.mmcifHandling): CCD CIF object to be updated.

    Returns:
        None

    """
    # List of order number
    numbers = cif.get_cat_item_values("pdbx_chem_comp_synonyms", "ordinal")

    # Update numbering only when synonyms in the list
    if len(numbers) != 0:
        for index in range(len(numbers)):
            cif.set_item(
                "pdbx_chem_comp_synonyms", "ordinal", str(index + 1), row_index=index
            )

def check_old_name_in_cif(cif, old_name):
    """Checks whether old name matches the name in CIF file.

    Checks whether CCD old name provided in the CSV file matches the name in CIF file chem_comp
    category. Returns True if both values are the same

    Args:
        cif (mmCIF_handling.mmcifHandling): CCD CIF object to be updated.
        old_name (str): Old name defined in the CSV file.

    Returns:
        Bool: Returns True if old name matches the name in CIF file, otherwise it returns False.
    """

    # Get chem_comp in CIF file
    chem_comp = cif.get_category_list_of_dictionaries("chem_comp")[0]
    ccd_id = chem_comp["id"]

    # Old name in Cif file
    cif_name = chem_comp["name"]

    # Check if old parent matches the Cif file
    if old_name != cif_name:

        print(
            f"Mismatch - CCD {ccd_id}, old name: {old_name}, in CIF file: {cif_name}\n"
        )
        return False

    return True


def main(ccd_csv_path, ccd_input_path, ccd_output_path, summary_output_path):
    """Updates CCD names and synonyms.

    Updates order number after modifications has been done to pdbx_chem_comp_synonyms.

    Args:
        ccd_csv_path (str): Path to CSV file with information about CCD that needs modification
                            and the modification needed. Such file must have the following headers:
                            ccd_id, old_name, new_name, move_old_name_to_synonyms_loop, synonym_to_remove_from_synonyms_loop
        ccd_input_path (str): Path to folder containing CCD CIF files to be modified.
        ccd_output_path (str): Path to folder where modified files will be saved.
        summary_output_path (str): Path to folder where output summary will be saved.

    Returns:
        None
    """

    # Open CSV file to Pandas data frame.
    df = pd.read_csv(ccd_csv_path, dtype=str, keep_default_na=False, na_values=["_"])

    # Open output summary CSV file
    df_summary = pd.read_csv(summary_output_path, dtype=str, keep_default_na=False)

    for _, row in df.iterrows():

        # open CCD CIF file
        ccd_id = row["ccd_id"]

        print(f"Running name update for {ccd_id}")

        path = "{}/{}.cif".format(ccd_input_path, ccd_id)
        cif = mmcifHandling.read_cif(path)

        # Update name
        old_name = cif.get_cat_item_value("chem_comp", "name", row=0)
        new_name = row["new_name"]

        # Check if old name matches the one in the cif file
        if not check_old_name_in_cif(cif, old_name):
            print(
                "Warning there is a mismatch in the current CCD name "
                "between input CSV and current CCD value"
            )

        # Update chem_com name with new value
        cif.set_item("chem_comp", "name", new_name)

        # Update audit
        update_audit_name(cif, ccd_id)

        # Update modification date
        date = datetime.today().strftime("%Y-%m-%d")
        cif.set_item("chem_comp", "pdbx_modified_date", date)

        # Modify Synonym
        synonym_modified = False  # Track if synonym list in the file is modified

        # Add old name to synonyms
        if row["move_old_name_to_synonyms_loop"] == "Y":
            add_synonym(cif, old_name, ccd_id)
            synonym_modified = True

        # Remove synonym indicated in synonym_to_remove_from_synonyms_loop
        synonym = row["synonym_to_remove_from_synonyms_loop"]

        if synonym != '':
            delete_synonym(cif, synonym)
            synonym_modified = True

        # Update synonyms list and audit record if synonym list was modified.
        if synonym_modified:
            # Update synonyms
            update_synonyms(cif)

            # Update audit
            update_audit_synonym(cif, ccd_id)

            # Update synonym number order
            update_synonym_number(cif)

            # Update summary dataset
            df_summary.loc[df_summary['ccd_id'] == ccd_id, 'synonym_updated'] = 'Y'

        # Write new file
        output_file = f"{ccd_output_path}/{ccd_id}.cif"
        cif.set_output_mmcif(output_file)
        cif.write_mmcif()

        df_summary.loc[df_summary['ccd_id'] == ccd_id, 'name_updated'] = 'Y'

    # Write output summary
    df_summary.to_csv(summary_output_path, index=False)


if __name__ == "__main__":

    print('HERE HERE')
    # Inputs path
    ccd_input_path = "data/ccd_to_update_name_synonym"
    ccd_csv_path = "data/input_datasets/ccds_with_names_to_update_TEST.csv"

    # Outputs path
    ccd_output_path = "updated_ccd/name_synonym_changed"
    output_summary_csv_path = "data/output_summaries/update_ccd_summary.csv"

    main(ccd_csv_path, ccd_input_path, ccd_output_path, output_summary_csv_path)

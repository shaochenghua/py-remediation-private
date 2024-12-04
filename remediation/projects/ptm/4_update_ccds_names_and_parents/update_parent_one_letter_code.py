"""Updates CCD parent, from https://rcsbpdb.atlassian.net/browse/DAOTHER-9277 task 2.

Updates CCD parent 1-letter code.

Processing steps:
- Reads CSV file containing CCD IDs and parent to be modified.
- For each CCD ID in this file:
    - Reads the CCD file
    - Check if old 1-letter parent in CSV matches the current value in cif file. Process CCD if they are the same.
    - Updates CCD parent with 1-letter code new parent
    - Convert updated 1-letter name to 3-letter name. Check if it matches the current 3- letter name in cif file.

    - if file was updated and one-letter code matches the 3-letter code.
        - Update audit record
        - Save CCD file in new directory
"""


from datetime import datetime
import pandas as pd
import sys

# Local import
sys.path.append("../../../../")
from remediation.utils.mmcif import mmcifHandling


def check_current_parent_in_cif(cif, current_parent):
    """Check current parent matches parent in CIF file.

    Check if current one letter parent (from CSV file) matches one_letter_code value in chem_comp
    category.

    Args:
        cif (mmCIF_handling.mmcifHandling): CCD CIF object to be checked.
        current_parent (str): Parent One-letter code from CSV file.

    Returns:
        Bool: Returns True if current parent is the same as in one_letter_code, False otherwise.
    """

    chem_comp = cif.get_category_list_of_dictionaries("chem_comp")[0]
    ccd_id = chem_comp["id"]

    # Parent in Cif file
    cif_one_letter_parent = chem_comp["one_letter_code"]

    # Check if old parent matches the Cif file
    if current_parent in ("", "?", "None", "UNK"):
        if cif_one_letter_parent != "":
            print(
                f"Mismatch - CCD {ccd_id}, old parent: {current_parent}, in CIF file: {cif_one_letter_parent}\n"
            )
            return False

    else:
        if current_parent != cif_one_letter_parent:
            print(
                f"Mismatch - CCD {ccd_id}, old parent: {current_parent}, in CIF file: {cif_one_letter_parent}\n"
            )
            return False

    return True


def update_one_letter_parent(cif, new_parent):
    """Update parent in Cif file with new parent.

    chem-comp category is updated with parent one-letter code.

    Args:
        cif (mmCIF_handling.mmcifHandling): CCD CIF object to be updated.
        new_parent (str): New parent defined in the CSV file.

    Returns:
        Bool: Returns True if parent was updated.
    """

    current_one_letter = cif.get_cat_item_value("chem_comp", "one_letter_code", row=0)

    # Convert current parent to ?.
    if current_one_letter == "":
        current_one_letter = "?"

    # Convert new parent to ? if not known.
    if new_parent in ("None", "UNK", ""):
        new_parent = "?"

    if current_one_letter != new_parent:
        # Update cif file
        cif.set_item("chem_comp", "one_letter_code", new_parent)

        return True

    else:
        ccd_id = cif.get_cat_item_value("chem_comp", "id", row=0)

        print(f"CCD {ccd_id} NOT updated.\n")

        return False


def single_to_three_letter(single_letter_parent):
    """Converts parent amino acid one-letter code to 3-letter code.

    Each amino acid in the parent one-letter name will be converted to 3-letter code:
    'S' -> 'SER', 'SG' -> 'SER, GLY'

    Args:
        single_letter_parent (str): Parent name in one-letter code

    Returns:
        three_letter_parent (str): Parent name in 3-letter code

    """

    # Dictionary that maps 1-letter codes to 3-letter codes.
    one_to_three = {
        "A": "ALA",
        "V": "VAL",
        "I": "ILE",
        "L": "LEU",
        "M": "MET",
        "F": "PHE",
        "Y": "TYR",
        "W": "TRP",
        "S": "SER",
        "T": "THR",
        "N": "ASN",
        "Q": "GLN",
        "C": "CYS",
        "G": "GLY",
        "P": "PRO",
        "R": "ARG",
        "H": "HIS",
        "K": "LYS",
        "D": "ASP",
        "E": "GLU",
        "U": "SEC",
    }

    # Parent name in 3-letter code
    three_letter_parent = ""

    for index, letter in enumerate(single_letter_parent):
        if letter in ("None", "UNK", ""):
            three_letter = "?"

        else:
            three_letter = one_to_three[letter]

        if index == 0:
            three_letter_parent += three_letter

        else:
            three_letter_parent += f", {three_letter}"

    return three_letter_parent


def check_three_letter_parent(cif):
    """Check if parent 3-letter code matches one-letter code.

    Prints any mismatches

    Args:
        cif (mmCIF_handling.mmcifHandling): CCD CIF object to be updated.

    Returns:
        None
    """

    # Get CCD info
    ccd_id = cif.get_cat_item_value("chem_comp", "id", row=0)
    current_one_letter = cif.get_cat_item_value("chem_comp", "one_letter_code", row=0)
    current_three_letter = cif.get_cat_item_value(
        "chem_comp", "mon_nstd_parent_comp_id", row=0
    )

    # Convert current_one_letter code to 3-letter code.
    three_letter_code = single_to_three_letter(current_one_letter)

    # check if current 3-letter code matches the one obtained from one-letter code.
    if three_letter_code != current_three_letter:
        print(
            f"Mismatch - CCD {ccd_id}, From one letter parent: {three_letter_code}, in CIF file: {current_three_letter}\n"
        )


def update_audit_parent(cif, ccd_id):
    """Updates pdbx_chem_comp_audit record.

    Updates pdbx_chem_comp_audit record if CCD parent was modified.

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
        "values": [
            [ccd_id, "Modify parent residue", date, "PDBE", "MGB", "PTM remediation"]
        ],
    }

    # Add record to pdbx_chem_comp_audit
    cif.add_data_to_category({"pdbx_chem_comp_audit": audit_dict})


def main(ccd_csv_path, ccd_input_path, ccd_output_path, summary_output_path):
    """Updates CCD parent.

        Updates CCD parent with new value provided in CSV file.

    Args:
        ccd_csv_path (str): Path to CSV file with information about CCD that needs modification
                            and the modification needed. Such file must have the following headers:
                            CCD_id,	current_parent,	new_parent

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
        # Open CCD CIF file
        ccd_id = row["ccd_id"]

        print(f"Running parent 1-letter code update for {ccd_id}")

        path = "{}/{}.cif".format(ccd_input_path, ccd_id)
        cif = mmcifHandling.read_cif(path)

        # Check if old name matches the one in the cif file
        if not check_current_parent_in_cif(cif, row["current_parent"]):
            print(
                "Warning there is a mismatch in the current parent 1 letter code "
                "between input CSV and current CCD value"
            )

        # Add new parent
        new_parent = row["new_parent"]
        updated = update_one_letter_parent(cif, new_parent)
        check_three_letter_parent(cif)

        if updated:
            # Update audit.
            update_audit_parent(cif, ccd_id)

            # Update modification date
            date = datetime.today().strftime("%Y-%m-%d")
            cif.set_item("chem_comp", "pdbx_modified_date", date)

            # Write new file
            output_file = f"{ccd_output_path}/{ccd_id}.cif"
            cif.set_output_mmcif(output_file)
            cif.write_mmcif()

            # Update summary dataset
            df_summary.loc[
                df_summary["ccd_id"] == ccd_id, "parent_one_letter_code_updated"
            ] = "Y"

        else:
            continue

    # Write output summary
    df_summary.to_csv(summary_output_path, index=False)


if __name__ == "__main__":
    # Inputs path
    ccd_input_path = "data/ccd_to_update_parent/One_letter_CCD"
    ccd_csv_path = "data/input_datasets/ccds_with_one_letter_codes_to_update.csv"

    # Output path
    ccd_output_path = "updated_ccd/one_letter_code_updated"
    output_summary_csv_path = "data/output_summaries/update_ccd_summary.csv"

    main(ccd_csv_path, ccd_input_path, ccd_output_path, output_summary_csv_path)

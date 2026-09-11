"""Updates CCD parent 1-letter code

Completed as part of DAOTHER-9277 task 2

Processing steps:
- Reads CSV file containing CCD IDs and parent to be modified.
- For each CCD ID in this file:
    - Reads the CCD file
    - Check if old 1-letter parent in CSV matches the current value in cif file.
    Process CCD if they are the same.
    - Updates CCD parent with 1-letter code new parent
    - Convert updated 1-letter name to 3-letter name. Check if it matches the current
    3- letter name in cif file.

    - if file was updated and one-letter code matches the 3-letter code.
        - Update audit record
        - Save CCD file in new directory
"""


from datetime import datetime
import pandas as pd
import sys

# Local import
sys.path.append("../../../../")
from remediation.utils.ligand import std_amino_acids_one_to_three_letter_dict
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.ligand import add_audit_row


def check_old_parent_in_cif(ccd_obj, old_one_letter_parent):
    """Check old parent matches parent in CIF file.

    Check if old one letter parent (from CSV file) matches one_letter_code value in
    chem_comp category.

    Args:
        ccd_obj (mmCIF_handling.mmcifHandling): CCD CIF obj to be checked.
        old_one_letter_parent (str): Old parent One-letter code from CSV file.

    Returns:
        Bool: Returns True if old parent is the same as in one_letter_code,
              False otherwise.
    """

    chem_comp = ccd_obj.get_category_list_of_dictionaries("chem_comp")[0]
    ccd_id = chem_comp["id"]

    # Parent in Cif file
    ccd_one_letter_parent = chem_comp["one_letter_code"]

    # Check if old parent matches the Cif file
    null_values = ("", "?", "None", "UNK")
    if old_one_letter_parent in null_values and ccd_one_letter_parent != "":
        mismatch = True
    elif (
            old_one_letter_parent not in null_values
            and old_one_letter_parent != ccd_one_letter_parent
    ):
        mismatch = True
    else:
        mismatch = False

    if mismatch:
        print(
            f"Mismatch - CCD {ccd_id}, old parent: {old_one_letter_parent}, "
            f"in CIF file: {ccd_one_letter_parent}\n"
        )
        return False

    else:
        return True


def update_one_letter_parent(ccd_obj, new_parent):
    """Update parent in Cif file with new parent.

    chem-comp category is updated with parent one-letter code.

    Args:
        ccd_obj (mmCIF_handling.mmcifHandling): CCD CIF obj to be updated.
        new_parent (str): New parent defined in the CSV file.

    Returns:
        Bool: Returns True if parent was updated.
    """

    current_one_letter = ccd_obj.get_cat_item_value(
        "chem_comp", "one_letter_code", row=0
    )

    # Convert current parent to ?.
    if current_one_letter == "":
        current_one_letter = "?"

    # Convert new parent to ? if not known.
    if new_parent in ("None", "UNK", ""):
        new_parent = "?"

    if current_one_letter != new_parent:
        # Update cif file
        ccd_obj.set_item("chem_comp", "one_letter_code", new_parent)

        return True

    else:
        ccd_id = ccd_obj.get_cat_item_value("chem_comp", "id", row=0)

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

    # Parent name in 3-letter code
    three_letter_parent = ""

    # Convert 1-letter to 3-letter codes (including multi-residue parents)
    for index, letter in enumerate(single_letter_parent):
        if letter in ("None", "UNK", ""):
            three_letter = "?"
        else:
            three_letter = std_amino_acids_one_to_three_letter_dict[letter]

        if index == 0:
            three_letter_parent += three_letter
        else:
            three_letter_parent += f", {three_letter}"

    return three_letter_parent


def check_three_letter_parent(ccd_obj):
    """Check if parent 3-letter code matches one-letter code.

    Prints any mismatches

    Args:
        ccd_obj (mmCIF_handling.mmcifHandling): CCD CIF obj to be updated.

    Returns:
        None
    """

    # Get CCD info
    ccd_id = ccd_obj.get_cat_item_value("chem_comp", "id", row=0)
    current_one_letter = ccd_obj.get_cat_item_value(
        "chem_comp", "one_letter_code", row=0
    )
    current_three_letter = ccd_obj.get_cat_item_value(
        "chem_comp", "mon_nstd_parent_comp_id", row=0
    )

    # Convert current_one_letter code to 3-letter code.
    three_letter_code = single_to_three_letter(current_one_letter)

    # check if current 3-letter code matches the one obtained from one-letter code.
    if three_letter_code != current_three_letter:
        print(
            f"Mismatch - CCD {ccd_id}, From one letter parent: {three_letter_code}, "
            f"in CIF file: {current_three_letter}\n"
        )


def run(ccd_csv_path, ccd_input_dir, ccd_output_dir, summary_output_path):
    """Updates CCD parent.

    Updates CCD parent with new value provided in CSV file.

    Args:
        ccd_csv_path (str): Path to CSV file with information about CCD that needs
                            modification and the modification needed. Such file must
                            have the following headers:
                                - CCD_id
                                - current_parent
                                - new_parent
        ccd_input_dir (str): Path to folder containing CCD CIF files to be modified.
        ccd_output_dir (str): Path to folder where modified files will be saved.
        summary_output_path (str): Path to folder where output summary will be saved.

    Returns:
        None

    """

    # Set update date
    date = datetime.today().strftime("%Y-%m-%d")

    # Open CSV file to Pandas data frame.
    df = pd.read_csv(ccd_csv_path, dtype=str, keep_default_na=False, na_values=["_"])

    # Open output summary CSV file
    df_summary = pd.read_csv(summary_output_path, dtype=str, keep_default_na=False)

    for _, row in df.iterrows():
        # Open CCD CIF file
        ccd_id = row["ccd_id"]

        print(f"Running parent 1-letter code update for {ccd_id}")

        ccd_path = f"{ccd_input_dir}/{ccd_id}.cif"
        ccd_obj = mmcifHandling.read_cif(ccd_path)

        # Check if old name matches the one in the cif file
        if not check_old_parent_in_cif(ccd_obj, row["current_parent"]):
            print(
                "Warning there is a mismatch in the current parent 1 letter code "
                "between input CSV and current CCD value"
            )

        # Add new parent
        new_parent = row["new_parent"]
        updated = update_one_letter_parent(ccd_obj, new_parent)
        check_three_letter_parent(ccd_obj)

        if updated:
            # Update audit
            add_audit_row(
                ccd_obj,
                "Modify one letter code",
                date,
                "PDBE",
                "MGB",
                "PTM remediation",
            )

            # Update modification date
            ccd_obj.set_item("chem_comp", "pdbx_modified_date", date)

            # Write new file
            output_file = f"{ccd_output_dir}/{ccd_id}.cif"
            ccd_obj.set_output_mmcif(output_file)
            ccd_obj.write_mmcif()

            # Update summary dataset
            df_summary.loc[
                df_summary["ccd_id"] == ccd_id, "parent_one_letter_code_updated"
            ] = "Y"

    # Write output summary
    df_summary.to_csv(summary_output_path, index=False)


if __name__ == "__main__":

    # Inputs path
    ccd_input_path = "data/updated_ccd_files"
    summary_csv_path = "data/input_datasets/ccds_with_one_letter_codes_to_update.csv"

    # Output path
    ccd_output_path = "data/updated_ccd_files"
    output_summary_csv_path = "data/output_summaries/update_ccd_summary.csv"

    run(summary_csv_path, ccd_input_path, ccd_output_path, output_summary_csv_path)

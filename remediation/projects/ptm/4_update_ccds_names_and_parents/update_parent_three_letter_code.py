"""Updates CCD parent, from https://rcsbpdb.atlassian.net/browse/DAOTHER-9277 task 1.

Updates CCD parent 3-letter and single letter codes.

Processing steps:
- Reads CSV file containing CCD IDs and parent to be modified.
- For each CCD ID in this file:
    - Reads the CCD file
    - Check if old parent matches the value in cif file. Process CCD if they are the same.
    - Updates CCD parent with 3-letter code new parent
    - Convert 3-letter name to single letter name
    - Updates CCD parent with single-letter code
    - Update audit record
    - Save CCD file in new directory
"""

from datetime import datetime
import pandas as pd
import sys

# Local import
sys.path.append("../../../../")
from remediation.utils.mmcif import mmcifHandling


def check_old_parent_in_cif(cif, old_parent):
    """Checks whether old parent matches the parent in CIF file.

    Checks whether old parent provided in the CSV file matches the parent in CIF file chem_comp
    category. Returns True if both values are the same

    Args:
        cif (mmCIF_handling.mmcifHandling): CCD CIF object to be updated.
        old_parent (str): Old parent defined in the CSV file.

    Returns:
        Bool: Returns True if old name matches the parent in CIF file, otherwise it returns False.
    """

    # Get chem_comp in CIF file
    chem_comp = cif.get_category_list_of_dictionaries("chem_comp")[0]
    ccd_id = chem_comp["id"]

    # Parent in Cif file
    cif_parent = chem_comp["mon_nstd_parent_comp_id"]

    # Check if old parent matches the Cif file
    if old_parent in ("", "?", "None", "UNK"):
        if cif_parent != "":
            print(
                f"Mismatch - CCD {ccd_id}, old parent: {old_parent}, in CIF file: {cif_parent}\n"
            )
            return False

    else:
        if old_parent != cif_parent:
            print(
                f"Mismatch - CCD {ccd_id}, old parent: {old_parent}, in CIF file: {cif_parent}\n"
            )
            return False

    return True


def three_to_single_letter(three_letter_parent):
    """Converts parent amino acid 3-letter code to single letter code.

    Each amino acid in the parent name will be converted to single letter code and combined in a
    parent name with single letters eg. 'SER' -> 'S',  'SER, GLY' -> 'SG'

    Args:
        three_letter_parent (str): Parent name in 3-letter code.

    Returns:
        single_letter_parent (str): Parent name in single letter code.
    """

    # Dictionary that maps 3-letter codes to single letter codes.
    three_to_one = {
        "ALA": "A",
        "VAL": "V",
        "ILE": "I",
        "LEU": "L",
        "MET": "M",
        "PHE": "F",
        "TYR": "Y",
        "TRP": "W",
        "SER": "S",
        "THR": "T",
        "ASN": "N",
        "GLN": "Q",
        "CYS": "C",
        "GLY": "G",
        "PRO": "P",
        "ARG": "R",
        "HIS": "H",
        "LYS": "K",
        "ASP": "D",
        "GLU": "E",
        "DAL": "A",
        "DVA": "V",
        "DIL": "I",
        "DLE": "L",
        "MED": "M",
        "DPN": "F",
        "DTY": "Y",
        "DTR": "W",
        "DSN": "S",
        "DTH": "T",
        "DSG": "N",
        "DGN": "Q",
        "DCY": "C",
        "DPR": "P",
        "DAR": "R",
        "DHI": "H",
        "DLY": "K",
        "DAS": "D",
        "DGL": "E",
    }

    # Parent name in single letter code
    single_letter_parent = ""

    # Split parent name for each amino acid
    three_letter_list = three_letter_parent.split(",")

    for code in three_letter_list:
        code = code.strip()  # remove white space on amino acid code

        if code in ("None", "UNK", "?"):
            one_letter = "?"

        else:
            one_letter = three_to_one[code]

        # Add letter to parent name
        single_letter_parent += one_letter

    return single_letter_parent


def update_parent(cif, new_parent):
    """Update parent in Cif file with new parent.

    chem-comp category is updated with parent 3-letter and single letter codes.

    Args:
        cif (mmCIF_handling.mmcifHandling): CCD CIF object to be updated.
        new_parent (str): New parent defined in the CSV file.

    Returns:
        None
    """

    # Convert new parent to ? if not known.
    if new_parent in ("None", "UNK", ""):
        new_parent = "?"

    # Get single letter parent.
    single_letter_parent = three_to_single_letter(new_parent)

    # Update cif file
    cif.set_item("chem_comp", "mon_nstd_parent_comp_id", new_parent)
    cif.set_item("chem_comp", "one_letter_code", single_letter_parent)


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

    # Update modification date
    date = datetime.today().strftime("%Y-%m-%d")
    cif.set_item("chem_comp", "pdbx_modified_date", date)


def check_output(output_file_path, new_parent):
    """Check if output CIF file was updated correctly.

    Args:
        output_file_path (str): Path to folder where modified files will be saved.
        new_parent (str): New parent defined in the CSV file.

    Returns:
        None
    """

    new_cif = mmcifHandling.read_cif(output_file_path)

    # Information in CIF file
    ccd_id = new_cif.get_cat_item_value("chem_comp", "id", row=0)
    cif_parent = new_cif.get_cat_item_value(
        "chem_comp", "mon_nstd_parent_comp_id", row=0
    )

    if new_parent in ("None", "?", "UNK"):
        new_parent = ""

    # Check if parent in cif file is the same as in the CSV file
    if new_parent != cif_parent:
        print("ERROR - ", ccd_id)


def main(ccd_csv_path, ccd_input_path, ccd_output_path, summary_output_path):
    """Updates CCD parent.

    Updates CCD parent with new value provided in CSV file.

    Args:
        ccd_csv_path (str): Path to CSV file with information about CCD that needs modification
                            and the modification needed. Such file must have the following headers:
                            CCD_id,	Old parent,	New parent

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

        print(f"Running parent 3-letter code update for {ccd_id}")

        path = "{}/{}.cif".format(ccd_input_path, ccd_id)

        cif = mmcifHandling.read_cif(path)

        # Check if old name matches the one in the cif file
        if not check_old_parent_in_cif(cif, row["Old parent"]):
            print(
                "Warning there is a mismatch in the current 3 letter code "
                "between input CSV and current CCD value"
            )

        # Add new parent
        new_parent = row["New parent"]
        update_parent(cif, new_parent)
        update_audit_parent(cif, ccd_id)

        # Write new file
        output_file = f"{ccd_output_path}/{ccd_id}.cif"
        cif.set_output_mmcif(output_file)
        cif.write_mmcif()

        # Check that output is correct
        check_output(output_file, new_parent)

        # Update summary dataset
        df_summary.loc[
            df_summary["ccd_id"] == ccd_id, "parent_three_letter_code_updated"
        ] = "Y"

        df_summary.loc[
            df_summary["ccd_id"] == ccd_id, "parent_one_letter_code_updated"
        ] = "Y"

    # Write output summary
    df_summary.to_csv(summary_output_path, index=False)


if __name__ == "__main__":
    # Inputs path
    ccd_input_path = "data/ccd_to_update_parent/Three_letter_CCD"
    ccd_csv_path = "data/input_datasets/ccds_with_parents_to_update.csv"

    # Outputs path
    ccd_output_path = "updated_ccd/three_letter_code_updated"
    output_summary_csv_path = "data/output_summaries/update_ccd_summary.csv"

    main(ccd_csv_path, ccd_input_path, ccd_output_path, output_summary_csv_path)

"""Updates CCD parent 3-letter and single letter codes

Completed as part of DAOTHER-9277 task 2

Processing steps:
- Reads CSV file containing CCD IDs and parent to be modified.
- For each CCD ID in this file:
    - Reads the CCD file
    - Check if old parent matches the value in cif file. Skip (and log) if they differ.
    - Updates CCD parent with 3-letter code new parent
    - Convert 3-letter name to single letter name
    - Updates CCD parent with single-letter code
    - Update audit record
    - Save CCD file in new directory
"""

from datetime import datetime
import os
import pandas as pd
import sys

# Local import
sys.path.append("../../../../")
from remediation.utils.ligand import std_amino_acids_three_to_one_letter_dict
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.ligand import add_audit_row
from audit_cli import filter_df_to_ccds

MISMATCH_LOG = "data/output_summaries/parent_update_mismatches.csv"


def _record_mismatch(row_dict):
    os.makedirs(os.path.dirname(MISMATCH_LOG), exist_ok=True)
    write_header = (
        not os.path.isfile(MISMATCH_LOG) or os.path.getsize(MISMATCH_LOG) == 0
    )
    pd.DataFrame([row_dict]).to_csv(
        MISMATCH_LOG, mode="a", index=False, header=write_header
    )


def check_old_parent_in_ccd(ccd_obj, current_parent):
    """Checks whether old parent matches the parent in CCD file.

    Checks whether old parent provided in the CSV file matches the parent in CCD file
    chem_comp category. Returns True if both values are the same

    Args:
        ccd_obj (mmCIF_handling.mmcifHandling): CCD CIF object to be updated.
        current_parent (str): Old parent defined in the CSV file.

    Returns:
        tuple: (matches, cif_parent). matches is True if CSV Old parent matches the CCD.
    """

    # Get chem_comp in CCD file
    chem_comp = ccd_obj.get_category_list_of_dictionaries("chem_comp")[0]
    ccd_id = chem_comp["id"]

    # Parent in CCD file
    ccd_parent = chem_comp.get("mon_nstd_parent_comp_id", "")

    # Check if old parent matches the CCD file (?, None, UNK, empty count as null)
    null_values = ("", "?", "None", "UNK")
    csv_null = current_parent in null_values
    cif_null = ccd_parent in null_values
    if csv_null and not cif_null:
        mismatch = True
    elif not csv_null and current_parent != ccd_parent:
        mismatch = True
    else:
        mismatch = False

    if mismatch:
        print(
            f"SKIP {ccd_id}: Old parent mismatch (CSV={current_parent!r}, "
            f"CIF={ccd_parent!r})"
        )
        return False, ccd_parent

    return True, ccd_parent


def three_to_single_letter(three_letter_parent):
    """Converts parent amino acid 3-letter code to single letter code.

    Each amino acid in the parent name will be converted to single letter code and
    combined in a parent name with single letters eg. 'SER' -> 'S',  'SER, GLY' -> 'SG'

    Args:
        three_letter_parent (str): Parent name in 3-letter code.

    Returns:
        single_letter_parent (str): Parent name in single letter code.
    """

    # Parent name in single letter code
    single_letter_parent = ""

    # Split parent name for each amino acid
    three_letter_list = three_letter_parent.split(",")

    for code in three_letter_list:
        code = code.strip()  # remove white space on amino acid code

        if code in ("None", "UNK", "?"):
            one_letter = "?"

        else:
            one_letter = std_amino_acids_three_to_one_letter_dict[code]

        # Add letter to parent name
        single_letter_parent += one_letter

    return single_letter_parent


def update_parent(ccd_obj, new_parent):
    """Update parent in CCD file with new parent.

    chem-comp category is updated with parent 3-letter and single letter codes.

    Args:
        ccd_obj (mmCIF_handling.mmcifHandling): CCD CIF object to be updated.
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
    ccd_obj.set_item("chem_comp", "mon_nstd_parent_comp_id", new_parent)
    ccd_obj.set_item("chem_comp", "one_letter_code", single_letter_parent)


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
    """Updates CCD parent.

    Updates CCD parent with new value provided in CSV file.

    Args:
        ccd_csv_path (str): Path to CSV file with information about CCD that needs
                            modification and the modification needed. Such file must
                            have the following headers:
                                - CCD_id
                                - Old parent
                                - New parent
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
    df = filter_df_to_ccds(df, ccd_ids)

    # Open output summary CSV file
    df_summary = pd.read_csv(summary_output_path, dtype=str, keep_default_na=False)

    n_updated = 0
    n_skipped = 0

    for _, row in df.iterrows():
        # Open CCD CIF file
        ccd_id = row["ccd_id"]

        print(f"Running parent 3-letter code update for {ccd_id}")

        ccd_path = f"{ccd_input_dir}/{ccd_id}.cif"
        ccd_obj = mmcifHandling.read_cif(ccd_path)

        matches, cif_parent = check_old_parent_in_ccd(ccd_obj, row["Old parent"])
        if not matches:
            n_skipped += 1
            _record_mismatch(
                {
                    "ccd_id": ccd_id,
                    "process": "parent_three_letter",
                    "csv_old": row["Old parent"],
                    "cif_value": cif_parent,
                    "csv_new": row["New parent"],
                    "action": "skipped",
                }
            )
            df_summary.loc[
                df_summary["ccd_id"] == ccd_id, "parent_three_letter_code_updated"
            ] = "SKIPPED_MISMATCH"
            continue

        # Add new parent
        new_parent = row["New parent"]
        update_parent(ccd_obj, new_parent)

        # Update audit
        add_audit_row(
            ccd_obj,
            "Modify parent residue",
            date,
            processing_site,
            annotator,
            details,
        )

        # Update modification date
        ccd_obj.set_item("chem_comp", "pdbx_modified_date", date)

        # Write new file
        output_file = f"{ccd_output_dir}/{ccd_id}.cif"
        ccd_obj.set_output_mmcif(output_file)
        ccd_obj.write_mmcif()

        # Check that output is correct
        check_output(output_file, new_parent)

        # Update summary dataset
        df_summary.loc[
            df_summary["ccd_id"] == ccd_id, "parent_three_letter_code_updated"
        ] = "Y"

        df_summary.loc[
            df_summary["ccd_id"] == ccd_id, "parent_one_letter_code_updated"
        ] = "Y"
        n_updated += 1

    # Write output summary
    df_summary.to_csv(summary_output_path, index=False)
    print(
        f"Parent 3-letter: updated {n_updated}, skipped {n_skipped} "
        f"(mismatches in {MISMATCH_LOG})"
    )


if __name__ == "__main__":
    import argparse

    from audit_cli import add_audit_arguments, add_ccd_argument, parse_ccd_ids

    parser = argparse.ArgumentParser(
        description="Update CCD parent 3-letter (and derived 1-letter) codes."
    )
    add_audit_arguments(parser)
    add_ccd_argument(parser)
    args = parser.parse_args()

    run(
        "data/input_datasets/ccds_with_parents_to_update.csv",
        "data/updated_ccd_files",
        "data/updated_ccd_files",
        "data/output_summaries/update_ccd_summary.csv",
        annotator=args.annotator,
        processing_site=args.processing_site,
        details=args.details,
        ccd_ids=parse_ccd_ids(args.ccd),
    )

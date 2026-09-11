"""Updates CCD release status of entries that neet to be obsoleted,
 from https://rcsbpdb.atlassian.net/browse/DAOTHER-9751

 Processing steps:
- Reads CSV file containing CCD IDs that will be obsoleted.
- For each CCD ID in this file:
    - Reads the CCD file
    - updates release status
    - if file was updated
        - Update audit record
        - Save CCD file in new directory

TODO:

- Add a check at the start of the process to ensure that these entries are not in any
  existing mmCIF files. This can be done with the following steps:
    - Load the SQL engine class: from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi
    - Create a query that searches da_internal_combine.chem_comp (column "id") and
      creates a list of CCDs that are found in this table but also marked as to
      obsolete.
      - I would recommend running a fairly basic query here, then filtering and
        reformatting it with pandas
    - Print this list as an error and exit the process before updating the CCD files
    - If possible, also get a list of all the entries that contain the CCD and print it
      like this:
        - Error, the following CCDs are still found in entries:
            - 0WV: D_1290038423, D_1290047766
            - G0R: D_1292122395, D_1292125997
            ...
- Add a second check in the same location that does the same check but in PRDs
    - Uses the same steps as above but instead queries the following data:
        - prdv4.pdbx_reference_entity_poly_seq (column "mon_id")

- For example queries look at the queries in:
    - py-remediation/remediation/projects/ptm/5_fix_entries/find_unrel_entry_data.py
"""

import sys
from datetime import datetime
import pandas as pd

# Local import
sys.path.append("../../../../")
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.ligand import add_audit_row


def update_release_status(ccd_obj):
    """Updates release status in ccd based on current status.

    The entry release status will be updated to 'OBS' or 'REF_ONLY' if current status
    is 'REl' or 'HOLD' respectively.

    Args:
        ccd_obj (mmCIF_handling.mmcifHandling): CCD CIF obj to be updated.

    Returns:
        Bool: returns true if ccd is updated, false if current status is different from
              'REl' or 'HOLD'.
    """

    # Get current release status
    current_status = ccd_obj.get_cat_item_value(
        "chem_comp", "pdbx_release_status", row=0
    )

    if current_status == "REL":
        new_status = "OBS"

    elif current_status == "HOLD":
        new_status = "REF_ONLY"

    else:
        ccd_id = ccd_obj.get_cat_item_value("chem_comp", "id", row=0)

        print(
            f"\nERROR - Current release status for ccd {ccd_id} is {current_status}, "
            f"it should be either REL or REF_ONLY\n"
        )

        return False

    # Update status
    ccd_obj.set_item("chem_comp", "pdbx_release_status", new_status)

    return True


def update_audit_status(ccd_obj, date):
    """Updates pdbx_chem_comp_audit record

    Args:
        ccd_obj (mmCIF_handling.mmcifHandling): CCD CIF obj to be updated.
        date (str): String of date to add to new audit row

    Returns:
        None
    """

    # Get current release status
    status = ccd_obj.get_cat_item_value("chem_comp", "pdbx_release_status", row=0)

    if status == "OBS":
        audit_action = "Obsolete component"

    elif status == "REF_ONLY":
        audit_action = "Other modification"

    else:
        audit_action = "Other modification"

    # Update audit
    add_audit_row(ccd_obj, audit_action, date, "PDBE", "MGB", "PTM remediation")


def run(ccd_csv_path, ccd_input_dir, ccd_output_dir, summary_output_path):
    """Updates CCD release status and audit record of CCDs to obsolete.

        Updates CCD release status and audit record of CCDs to obsolete found in
        the CSV file.

    Args:
        ccd_csv_path (str): Path to CSV with info about CCD that will be obsoleted.
        ccd_input_dir (str): Path to folder containing CCD CIF files to be modified.
        ccd_output_dir (str): Path to folder where modified files will be saved.
        summary_output_path (str): Path to folder where output summary will be saved.

    Returns:
        None
    """

    # Get current date.
    date = datetime.today().strftime("%Y-%m-%d")

    # Open CSV file to Pandas data frame.
    df = pd.read_csv(ccd_csv_path, dtype=str, keep_default_na=False, na_values=[""])

    # Open output summary CSV file
    df_summary = pd.read_csv(summary_output_path, dtype=str, keep_default_na=False)

    for _, row in df.iterrows():
        # Open CCD CIF file
        ccd_id = row["ccds_to_obsolete"]

        ccd_path = f"{ccd_input_dir}/{ccd_id}.cif"
        ccd_obj = mmcifHandling.read_cif(ccd_path)

        # Update release status
        updated = update_release_status(ccd_obj)

        if updated:
            # Update audit.
            update_audit_status(ccd_obj, date)

            # Update modification date
            ccd_obj.set_item("chem_comp", "pdbx_modified_date", date)

            print(f"{ccd_id} - Obsoleted")

            # Write new file
            output_file = f"{ccd_output_dir}/{ccd_id}.cif"
            ccd_obj.set_output_mmcif(output_file)
            ccd_obj.write_mmcif()

            # Update summary dataset
            df_summary.loc[
                df_summary["ccd_id"] == ccd_id, "ccd_obsoleted"
            ] = "Y"

    # Write output summary
    df_summary.to_csv(summary_output_path, index=False)


if __name__ == "__main__":

    # Inputs path
    ccd_input_path = "data/updated_ccd_files"
    summary_csv_path = "data/input_datasets/ccds_to_obsolete.csv"

    # Output path
    ccd_output_path = "data/updated_ccd_files"
    output_summary_csv_path = "data/output_summaries/update_ccd_summary.csv"

    # Run script
    run(summary_csv_path, ccd_input_path, ccd_output_path, output_summary_csv_path)

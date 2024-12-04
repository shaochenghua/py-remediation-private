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
"""

import sys
from datetime import datetime
import pandas as pd

# Local import
sys.path.append("../../../../")
from remediation.utils.mmcif import mmcifHandling


def update_release_status(cif):
    """Updates release status in ccd based on current status.

    The entry release status will be updated to 'OBS' or 'REF_ONLY' if current status
    is 'REl' or 'HOLD' respectively.

    Args:
        cif (mmCIF_handling.mmcifHandling): CCD CIF object to be updated.

    Returns:
        Bool: returns true if ccd is updated, false if current status is different from
              'REl' or 'HOLD'.
        """

    # Get current release status
    current_status = cif.get_cat_item_value("chem_comp", "pdbx_release_status", row=0)

    if current_status == 'REL':

        new_status = 'OBS'

    elif current_status == 'HOLD':

        new_status = 'REF_ONLY'

    else:

        ccd_id = cif.get_cat_item_value("chem_comp", "id", row=0)

        print(f'\nERROR - Current release status for ccd {ccd_id} is {current_status}, it should be either REL or REF_ONLY\n')

        return False

    # Update status
    cif.set_item("chem_comp", "pdbx_release_status", new_status)

    return True


def update_audit_status(cif):
    """Updates pdbx_chem_comp_audit record.

    Args:
        cif (mmCIF_handling.mmcifHandling): CCD CIF object to be updated.

    Returns:
        None
    """

    # Get current date.
    date = datetime.today().strftime("%Y-%m-%d")

    # Get current release status
    status = cif.get_cat_item_value("chem_comp", "pdbx_release_status", row=0)

    # Get ccd id
    ccd_id = cif.get_cat_item_value("chem_comp", "id", row=0)

    if status == "OBS":

        audit_action = "Obsolete component"

    elif status == "REF_ONLY":

        audit_action = "Other modification"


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
            [ccd_id, audit_action, date, "EBI", "MGB", "PTM remediation"]
        ],
    }

    # Add record to pdbx_chem_comp_audit
    cif.add_data_to_category({"pdbx_chem_comp_audit": audit_dict})

    # update date when modified if needed
    cif.set_item("chem_comp", "pdbx_modified_date", date)


def main(ccd_csv_path, ccd_path, ccd_output_path):
    """Updates CCD release status and audit record of CCDs to obsolete.

        Updates CCD release status and audit record of CCDs to obsolete found in
        the CSV file.

    Args:
        ccd_csv_path (str): Path to CSV file with information about CCD that will be obsoleted.
        ccd_path (str): Path to folder containing CCD CIF files to be modified.
        ccd_output_path (str): Path to folder where modified files will be saved.
        status (str): Release status. It should be either "OBS" or "REF_ONLY"

    Returns:
        None
    """

    # Open CSV file to Pandas data frame.
    df = pd.read_csv(ccd_csv_path, dtype=str, keep_default_na=False, na_values=[""])

    for _, row in df.iterrows():

        # Open CCD CIF file
        ccd_id = row["ccds_to_obsolete"]

        path = "{}/{}.cif".format(ccd_path, ccd_id)

        cif = mmcifHandling.read_cif(path)

        updated = update_release_status(cif)

        if updated:
            # Update audit.
            update_audit_status(cif)

            print(f'{ccd_id} - Updated')

            # Write new file
            output_file = f"{ccd_output_path}/{ccd_id}.cif"
            cif.set_output_mmcif(output_file)
            cif.write_mmcif()



if __name__ == "__main__":
    # Inputs path
    ccd_csv_path = 'data/ccd_to_obsolete/ccds_to_obsolete.csv'
    ccd_path = 'data/ccd_to_obsolete'

    # Output path
    ccd_output_path = 'updated_ccd/obsoleted_ccd'

    # Run script
    main(ccd_csv_path, ccd_path, ccd_output_path)


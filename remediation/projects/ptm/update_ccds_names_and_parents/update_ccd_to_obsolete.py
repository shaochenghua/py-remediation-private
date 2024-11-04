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
from remediation.utils.ligand import read_ccd


def update_release_status(cif, status):
    """Updates release status in ccd.

    Args:
        cif (mmCIF_handling.mmcifHandling): CCD CIF object to be updated.
        status (str): Release status. It should be either "OBS" or "REF_ONLY"

    Returns:
        Bool: returns true if ccd is updated, false if there is an error in status name

        """

    if status not in ("OBS", "REF_ONLY"):

        print('\nERROR - Incorrect status provided. It should be either "OBS" or "REF_ONLY"\n' )

        return False

    cif.set_item("chem_comp", "pdbx_release_status", status)

    return True


def update_audit_status(cif, ccd_id, status):
    """Updates pdbx_chem_comp_audit record.

    Args:
        cif (mmCIF_handling.mmcifHandling): CCD CIF object to be updated.
        ccd_id (str): CCD ID.
        status (str): Release status. It should be either "OBS" or "REF_ONLY"

    Returns:
        None
    """

    # Get current date.
    date = datetime.today().strftime("%Y-%m-%d")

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


def main(ccd_csv_path, ccd_path, ccd_output_path, status):
    """Updates CCD release status and audit record of CCDs to obsolete.

        Updates CCD release status and audit record of CCDs to obsolete foun in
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

        cif = read_ccd(path)

        updated = update_release_status(cif, status)

        if updated:
            # Update audit.
            update_audit_status(cif, ccd_id, status)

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
    ccd_output_path = 'updated_ccd'

    # Run script
    main(ccd_csv_path, ccd_path, ccd_output_path, 'OBS')


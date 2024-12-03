"""Add PCM data to all CCDs that require it

Copies the CCD from the local CVS before updating and writing CCD locally in
data/updated_ccd_files

Definitions
###########

PCM_ANN_CSV
  - CSV containing all PCM annotation data in data/input_datasets
  - By this stage the data should not need much reformatting

CCDS_WITH_PCM_FLAG_SET_TO_NO
  - CSV containing list of all CCDs where _chem_comp.pdbx_pcm should be set to 'N'

PCM_ANN_DF
  - PCM_ANN_CSV converted into Pandas DF

Logic
#####

1. Read PCM_ANN_CSV as pandas DF PCM_ANN_DF

2. Read CSV file containing CCDS_WITH_PCM_FLAG_SET_TO_NO as pandas DF

3. ccd_with_pcm_list = unique CCD IDs in PCM_ANN_DF

4. ccd_pcm_flag_no_list = unique CCD IDs in CCDS_WITH_PCM_FLAG_SET_TO_NO DF

5. For each ccd_id in ccd_with_pcm_list:
    - Copy CCD to local data/input_ccds
    - Read CCD as mmcif object
    - PCM_ANN_DF_ONE_CCD = Filter PCM_ANN_DF to keep only rows for ccd_id
    - Reformat and reorder rows, adding ordinals if necessary
        - This might already have been done when creating input dataset
    - Convert PCM_ANN_DF_ONE_CCD into mmcif category
    - Add category to end of CCD file
    - Add item _chem_comp.pdbx_pcm = 'Y'
    - Write CCD file to data/updated_ccd_files

6. For each ccd_id in ccd_pcm_flag_no_list:
    - Copy CCD to local data/input_ccds
    - Read CCD as mmcif object
    - Add item _chem_comp.pdbx_pcm = 'N'
    - Write CCD file to data/updated_ccd_files

"""

from datetime import datetime
import sys

import pandas as pd

from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../../")
from remediation.utils.ligand import get_ccd_path
from remediation.utils.mmcif import mmcifHandling


def run():
    """Runs main function of standalone script"""

    # Get site OneDep config info
    cICommon = ConfigInfoAppCommon()

    pcm_ann_csv_path = "data/input_datasets/full_pcm_annotation.csv"
    pcm_no_flag_ann_csv_path = "data/input_datasets/ccds_to_set_pcm_flag_to_no.csv"
    output_path = "data/updated_ccd_files"

    # Read PCM datasets
    df_ann = pd.read_csv(pcm_ann_csv_path, keep_default_na=False)
    df_set_flag_to_no = pd.read_csv(pcm_no_flag_ann_csv_path, keep_default_na=False)

    # Drop reviewed column of df_ann
    df_ann = df_ann.drop(columns=["reviewed"])

    # Find CCDs affected
    ccds_with_pcm = df_ann["comp_id"].unique().tolist()
    ccds_set_flag_to_no = (
        df_set_flag_to_no["ccds_to_set_ptm_flag_to_no"].unique().tolist()
    )

    # Store summary data as list
    summary_2d_list = []

    for ccd_id in ccds_with_pcm:
        print(f"Running CCD update for {ccd_id}")

        # Get from CVS when running live, currently testing locally
        ccd_path = get_ccd_path(ccd_id, cICommon)
        ccd_obj = mmcifHandling("")
        ccd_obj.set_input_mmcif(ccd_path)
        ccd_obj.parse_mmcif()

        # Find PCM rows to add to CCD
        df_ccd_pcm_rows = df_ann[df_ann["comp_id"] == ccd_id]

        # Remove existing category
        ccd_obj.remove_category("pdbx_chem_comp_pcm")

        # Convert PCM data into the input format for creating a new mmCIF category
        mmcif_items = df_ccd_pcm_rows.columns
        mmcif_values = df_ccd_pcm_rows.values.tolist()
        pdbx_chem_comp_pcm = {"items": mmcif_items, "values": mmcif_values}

        if len(df_ccd_pcm_rows) != 0:
            ccd_obj.add_new_category("pdbx_chem_comp_pcm", pdbx_chem_comp_pcm)
            ccd_obj.set_item("chem_comp", "pdbx_pcm", "Y")
            update_modified_date_item(ccd_obj)
            add_audit_row(ccd_obj)

            # Write output
            ccd_obj.set_output_mmcif(f"{output_path}/{ccd_id}.cif")
            ccd_obj.write_mmcif()

            # Add to summary dataset
            summary_2d_list.append([ccd_id, "Y", "Y"])

    for ccd_id in ccds_set_flag_to_no:
        print(f"Running CCD update for {ccd_id}")

        # Get from CVS when running live, currently testing locally
        ccd_path = get_ccd_path(ccd_id, cICommon)
        ccd_obj = mmcifHandling("")
        ccd_obj.set_input_mmcif(ccd_path)

        ccd_obj.set_item("chem_comp", "pdbx_pcm", "N")
        update_modified_date_item(ccd_obj)
        add_audit_row(ccd_obj)

        ccd_obj.set_output_mmcif(f"{output_path}/{ccd_id}.cif")
        ccd_obj.write_mmcif()

        # Add to summary dataset
        summary_2d_list.append([ccd_id, "N", "N"])

    df_summary = pd.DataFrame(
        summary_2d_list, columns=["ccd_id", "pcm_data_added", "pdbx_pcm_value"]
    )
    df_summary.to_csv("data/output_summaries/add_pcm_data_summary.csv", index=False)


def update_modified_date_item(ccd_obj):
    """Add PCM row to audit data

    ccd_obj is modified in place to update chem_comp.pdbx_modified_date.

    Args:
        ccd_obj (obj): mmcifHandling obj containing parsed CCD data

    """

    modified_date = str(datetime.today().strftime("%Y-%m-%d"))
    ccd_obj.set_item("chem_comp", "pdbx_modified_date", modified_date)


def add_audit_row(ccd_obj):
    """Add PCM row to audit data

    ccd_obj is modified in place to update pdbx_chem_comp_audit.

    Args:
        ccd_obj (obj): mmcifHandling obj containing parsed CCD data

    """

    ccd_id = ccd_obj.get_cat_item_value("chem_comp", "id")
    audit_date = str(datetime.today().strftime("%Y-%m-%d"))

    keys = ["comp_id", "action_type", "date", "processing_site", "annotator", "details"]
    pdbx_chem_comp_pcm = {
        "pdbx_chem_comp_audit": {
            "items": keys,
            "values": [
                [ccd_id, "Modify PCM", audit_date, "PDBE", "MGB", "PTM remediation"]
            ],
        }
    }

    ccd_obj.add_data_to_category(pdbx_chem_comp_pcm)


if __name__ == "__main__":
    run()

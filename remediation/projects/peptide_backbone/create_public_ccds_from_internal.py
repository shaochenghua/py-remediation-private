"""Create public CCD files from the updated set of internal CCDs

Processing steps:
- Obtain a list of all CCDs updated from fully_annotated_dataset.csv
- For each CCD ID, read the updated CCD, remove the internal items and write to
  updated_public_ccd_files

"""

import sys

import gemmi
import pandas as pd

# Local import
sys.path.append("../../../")
from remediation.utils.parse import gemmi_mmcif_category_to_df


def remove_internal_audit_items(gemmi_obj):
    """Removes the internal items from .pdbx_chem_comp_audit

    This is performed in-place so nothing is returned.

    Args:
        gemmi_obj (gemmi.cif.Block): CIF block object containing CCD data

    Returns:
        None

    """

    chem_comp_audit_df = gemmi_mmcif_category_to_df(gemmi_obj, "_pdbx_chem_comp_audit.")
    chem_comp_audit_df.drop(["annotator", "details"], axis=1, inplace=True)
    chem_comp_audit_cols = list(chem_comp_audit_df.columns)

    # Remove old table
    table = gemmi_obj.find_mmcif_category("_pdbx_chem_comp_audit.")
    table_loc = gemmi_obj.get_index("_pdbx_chem_comp_audit.comp_id")
    table.erase()

    # Write new table
    gemmi_obj.init_mmcif_loop("_pdbx_chem_comp_audit", chem_comp_audit_cols)
    loop = gemmi_obj.find_loop("_pdbx_chem_comp_audit.comp_id").get_loop()
    loop.set_all_values(chem_comp_audit_df.to_numpy().transpose())

    # Move loop to original position
    table_loc_new = gemmi_obj.get_index("_pdbx_chem_comp_audit.comp_id")
    gemmi_obj.move_item(table_loc_new, table_loc)


def run():
    """Runs main function of standalone script

    Returns:
        CIF CCD files: Containing updated public CCD data

    """

    na_values = [""]

    # Read unified dataset
    annotation_df = pd.read_csv(
        "data/fully_annotated_dataset.csv",
        na_values=na_values,
        keep_default_na=False,
    )

    # List all CCD IDs
    ccd_ids = annotation_df["chem_comp_id"].dropna().unique().tolist()

    for ccd_id in ccd_ids:

        ccd_path = f"data/updated_ccd_files/{ccd_id}.cif"
        gemmi_ccd = gemmi.cif.read(ccd_path)[-1]

        remove_internal_audit_items(gemmi_ccd)

        gemmi_ccd.write_file(
            f"data/updated_public_ccd_files/{ccd_id}.cif",
            gemmi.cif.Style.Aligned,
        )


if __name__ == "__main__":
    run()

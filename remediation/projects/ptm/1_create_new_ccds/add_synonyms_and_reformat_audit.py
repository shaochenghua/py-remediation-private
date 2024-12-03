"""
This script does last-minute changes to the formatting of the CCDs:

1. For all CCDs, it adds synonyms for open-eye
    - Only done if the open-eye name and _chem_comp.name differ
        - E.g. T8C is the same for both so don't add synonyms
    - Take from _pdbx_chem_comp_identifier but only when
        type = "SYSTEMATIC NAME"
        program = "OpenEye OEToolkits"

2. Change the audit data so that it's all on one row
    - Remove the last 2 rows and replace with a new row

3. Remove values in pdbx_model_coordinates_db_code and move to
   pdbx_chem_comp_audit.details

4. Updates _chem_comp.pdbx_modified_date

"""

from datetime import datetime
import os
import sys

# Local import
sys.path.append("../../../../")
from remediation.utils.mmcif import mmcifHandling


def add_systematic_synonyms(ccd_obj):
    """Add OpenEye systematic names to synonyms item and category

    ccd_obj is modified in place.

    Args:
        ccd_obj (obj): mmcifHandling obj containing parsed CCD data

    """

    ccd_id = ccd_obj.get_cat_item_value("chem_comp", "id")
    ccd_name = ccd_obj.get_cat_item_value("chem_comp", "name")
    ccd_synonyms = ccd_obj.get_cat_item_value("chem_comp", "pdbx_synonyms")

    chem_comp_identifier = ccd_obj.get_category_list_of_dictionaries(
        "pdbx_chem_comp_identifier", False
    )

    open_eye_name = None

    for row in chem_comp_identifier:
        if (
            row["type"].upper() == "SYSTEMATIC NAME"
            and row["program"].upper() == "OPENEYE OETOOLKITS"
        ):
            open_eye_name = row["identifier"]

    if open_eye_name and (ccd_name != open_eye_name):
        if len(ccd_synonyms) == 0:
            ccd_obj.set_item("chem_comp", "pdbx_synonyms", open_eye_name)

    synonyms_cat = ccd_obj.get_category_list_of_dictionaries(
        "pdbx_chem_comp_synonyms", False
    )

    synonym_new_row = {
        "pdbx_chem_comp_synonyms": {
            "items": ["ordinal", "comp_id", "name", "provenance", "type"],
            "values": [[len(synonyms_cat) + 1, ccd_id, open_eye_name, "PDB", "?"]],
        }
    }

    ccd_obj.add_data_to_category(synonym_new_row)

    return None


def fix_audit(ccd_obj):
    """Reformat pdbx_chem_comp_audit to avoid rows that have duplicate key values

    ccd_obj is modified in place to update pdbx_chem_comp_audit.

    Args:
        ccd_obj (obj): mmcifHandling obj containing parsed CCD data

    """

    ccd_id = ccd_obj.get_cat_item_value("chem_comp", "id")
    date = str(datetime.today().strftime("%Y-%m-%d"))

    pdbx_chem_comp_audit = {
        "items": [
            "comp_id",
            "action_type",
            "date",
            "processing_site",
            "annotator",
            "details",
        ],
        "values": [
            [ccd_id, "Create component", date, "PDBE", "MGB", "?"],
            [ccd_id, "Modify descriptor", date, "PDBE", "MGB", "?"],
            [
                ccd_id,
                "Other modification",
                date,
                "PDBE",
                "MGB",
                "The model coordinates were created with ACEDRG so are pseudo-model. "
                "CCD created and modified as part of PTM remediation project",
            ],
        ],
    }

    ccd_obj.remove_category("pdbx_chem_comp_audit")
    ccd_obj.add_new_category("pdbx_chem_comp_audit", pdbx_chem_comp_audit)

    return None


def update_modified_date(ccd_obj):
    """Update _chem_comp.pdbx_modified_date

    ccd_obj is modified in place to update _chem_comp.pdbx_modified_date.

    Args:
        ccd_obj (obj): mmcifHandling obj containing parsed CCD data

    """

    date = str(datetime.today().strftime("%Y-%m-%d"))
    ccd_obj.set_item("chem_comp", "pdbx_modified_date", date)

    return None


def move_model_code_to_audit(ccd_obj):
    """Move model code from pdbx_model_coordinates_db_code to chem_comp_audit.details

    This is only done where the model code is not empty

    ccd_obj is modified in place to update pdbx_chem_comp_audit.

    Args:
        ccd_obj (obj): mmcifHandling obj containing parsed CCD data

    """

    model_id = ccd_obj.get_cat_item_value("chem_comp", "pdbx_model_coordinates_db_code")

    if len(model_id) != 0:
        ccd_obj.set_item("chem_comp", "pdbx_model_coordinates_db_code", "?")

        audit_details = f"The model coordinates were created with ACEDRG so are " \
                        f"pseudo-model. CCD created and modified as part of PTM " \
                        f"remediation project. First model is {model_id}."

        ccd_obj.set_item_where(
            "pdbx_chem_comp_audit",
            "details",
            audit_details,
            "action_type",
            "Other modification"
        )


def run():
    """Run main functionality of standalone script"""

    ccd_ids_to_update = [
        file.split(".")[0]
        for file in os.listdir("data/backbone_and_leaving_data_added_ccds")
        if file.endswith(".cif")
    ]

    ccd_ids_to_update = sorted(list(set(ccd_ids_to_update)))

    for ccd_id in ccd_ids_to_update:
        ccd_path = f"data/backbone_and_leaving_data_added_ccds/{ccd_id}.cif"
        ccd_output_path = f"data/fully_annotated_ccds/{ccd_id}.cif"
        ccd_obj = mmcifHandling("")
        ccd_obj.set_input_mmcif(ccd_path)
        ccd_obj.set_output_mmcif(ccd_output_path)

        add_systematic_synonyms(ccd_obj)
        fix_audit(ccd_obj)
        move_model_code_to_audit(ccd_obj)
        update_modified_date(ccd_obj)

        ccd_obj.write_mmcif()


if __name__ == "__main__":
    run()

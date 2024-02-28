"""
This is a very rough plan of the structure of the split remediation code

It should be organised similar to the add_backbone_annotation_to_all_non_ccd_files
except it should exclude PRDs, which will be handled with a separate ( but similar)
script.

It should have a run function which:
    - Reads ccds_to_split csv
    - Reads split_map csv
    - For each row in ccds_to_split csv find all entries that contain the CCDs to split
    - For each entry then run a subfunction that performs the whole remediation of
      that entry

Subfunction for entry-level remediation:
    - Read the CCDs affected and save data required for remediation
    - Perform checks on the mmCIF to determine how remediation needs to occur
        - (E.g. if CCD has any standalone ligands that need to be accounted for)
    - Have a function for the update of each category, that way we can reorder them or
      alter how they run without impacting the other categories
    - Go through pseudocode and create separate functions for each of the
      categories


"""


import pandas as pd
import sys

# Local import
sys.path.append("../../../../")
from remediation.utils.mmcif import mmcifHandling


def split_ccd_in_entry(
    mmcif_obj,
    df_atom_mapping,
    split_data,
):
    """Split CCD into two CCDs and reflect change in all mmCIF items

    AT THE MOMENT THIS JUST HANDLES IF 1 CCD IN SEQ AND OTHER NOT IN SEQ

    mmcif_obj is modified in place.

    Args:
        mmcif_obj (obj): mmcifHandling obj containing parsed mmCIF data
        df_atom_mapping (pd.DataFrame): DF containing atom mapping between CCDs
        split_data (dict): Information about CCD split

    Returns:
        None

    """

    # First update atom_site
    update_atom_site(mmcif_obj, df_atom_mapping, split_data)


def update_atom_site(mmcif_obj, df_atom_mapping, split_data):
    atom_site_dict = mmcif_obj.get_category_list_of_dictionaries("atom_site", False)

    df_atom_site = pd.DataFrame(atom_site_dict)

    df_atom_site_filtered = df_atom_site[
        df_atom_site["label_comp_id"] == split_data["ccd_id_to_split"]
    ]

    atom_id_map = df_atom_mapping.set_index(['merged_ccd_id', 'merged_atom_id']).to_dict()["split_ccd_id", 'split_atom_id']
    print(atom_id_map)

    # Set session path as this folder

    # Get mapping
    # GenMappingFile mapping.cif generate-mapping.log generate-mapping.clog

    # UpdateEntry cif_file cif_file update.log update.clog -mapping mapping.cif

    # Find all instances that are in polypeptide sequences
    # Get a list of their seq and chain IDs

    # For loop through each  element in this list

    # For first CCD mapping
    # If CCD is in peptide sequence then rename and keep in place
    # also keep chain ID the same

    # Else move rows to region just before HOH section
    # Replace chain number with ? - This will be completed using OneDep tools
    # If not possible then try to create function to do this

    # For second
    # If CCD is in peptide sequence then rename and keep in place
    # also keep chain ID the same
    # For all rows incl. and after these with the same chain ID, add 1 to seq ID

    # Else
    # Move rows to region just before HOH section
    # Replace chain number with ? -

    # Re-make atom numbering in atom site and chain numbering
    # This is done in using TransMoD processes

    # Update values in df['label_comp_id'] based on the mapping
    df_atom_site_filtered['label_comp_id'] = df_atom_site_filtered.apply(
        lambda row: atom_id_map.get((row['label_comp_id'], row['label_atom_id']),
                                    row['label_comp_id']), axis=1)


    print(df_atom_site_filtered)


def convert_to_bool(value):
    """Convert a string value to a boolean.

    Args:
        value (str): The string value to convert. Should be 'Y' or 'N'.

    Returns:
        bool: True if the input value is 'Y', False otherwise.

    """

    return value == "Y"


def test_run():
    """Test function to run splitting function on D_1292127598 with inputs hardcoded"""

    # Hard code dep_id
    dep_id = "D_1292127598"

    # Read mmcif input file

    # Read mapping file into DF
    df_atom_map = pd.read_csv("data/test_datasets/split_mapping.csv", dtype=str)

    # Read split dataset file into DF
    df_to_split = pd.read_csv("data/test_datasets/ccds_to_split.csv", dtype=str)

    # Parse df_to_split
    df_to_split["in_seq_1"] = df_to_split["in_seq_1"].map(convert_to_bool)
    df_to_split["in_seq_2"] = df_to_split["in_seq_2"].map(convert_to_bool)

    for index, row in df_to_split.iterrows():
        # Parse mmCIF file
        mmcif_obj = mmcifHandling(depID=dep_id)
        mmcif_obj.set_input_mmcif("data/test_datasets/D_1292127598_model_P1.cif.V19m")
        mmcif_obj.parse_mmcif()

        # Filter atom_map
        df_atom_map_filtered = df_atom_map[
            df_atom_map["merged_ccd_id"] == row["ccd_id_to_split"]
        ]

        split_ccd_in_entry(
            mmcif_obj,
            df_atom_map,
            dict(row),
        )


if __name__ == "__main__":
    test_run()

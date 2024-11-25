"""Create cif mapping file for all split and merge mappings,


"""

import argparse
import numpy as np
import pandas as pd
import sys

from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../../")
from remediation.utils.ligand import get_ccd_path
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.parse import mmcif_category_to_df, replace_mmcif_category_with_df


def create_list_of_map_dfs(df_multi_map):
    """For a DF containing multiple mappings, create list of DFs with 1 mapping each

    The input DF must contain multiple CCD atom mappings separated by blank lines

    Args:
        df_multi_map (pandas.DataFrame): DF containing multiple CCD atom mappings

    Returns:
        list: list of DFs where each DF contains a single CCD atom mapping

    """

    # Add a blank row to the start of the df
    blank_row = pd.Series(
        [np.NAN] * len(df_multi_map.columns), index=df_multi_map.columns
    )
    df_multi_map = pd.concat(
        [pd.DataFrame([blank_row]), df_multi_map], ignore_index=True
    )

    # Find blank lines in mapping df
    blank_line_indices = df_multi_map.index[df_multi_map.isnull().all(axis=1)].tolist()

    # If the last section doesn't end with a blank line, add the last index
    if df_multi_map.tail(1).notnull().all(axis=1).values[0]:
        blank_line_indices.append(len(df_multi_map))

    # Create list of separate DFs for each mapping
    output_df_list = [
        df_multi_map.iloc[blank_line_indices[i] + 1 : blank_line_indices[i + 1]]
        for i in range(len(blank_line_indices) - 1)
    ]

    return output_df_list


def gen_split_mapping_cifs(cICommon, map_path, output_path):
    """Generate split mapping CIF files for all CCDs to split

    Output mapping CIF files are written to output_path

    Args:
        cICommon (obj): Config info obj
        map_path (str): Path to mapping datasets
        output_path (str): Path to output directory

    Returns:
        None

    """

    # Read split summary and atom mapping CSVs
    df_summary = pd.read_csv(f"{map_path}/ccds_to_split.csv")
    df_atom_mappings = pd.read_csv(f"{map_path}/split_mapping.csv")

    # For each row in split summary generate mapping
    for index, row in df_summary.iterrows():
        merged_ccd_id = row["ccd_id_to_split"]
        split_ccd_id_1 = row["ccd_id_split_1"]
        split_ccd_id_2 = row["ccd_id_split_2"]
        in_seq_1 = row["in_seq_1"]
        in_seq_2 = row["in_seq_2"]

        # Identify row to map to (excluding map number)
        df_atom_map = df_atom_mappings[
            df_atom_mappings["mapping_id"].str.split("_", n=1).str[1]
            == f"{merged_ccd_id}_to_{split_ccd_id_1}_{split_ccd_id_2}"
            ]

        # Read CCD to split
        ccd_path = get_ccd_path(row["ccd_id_to_split"], cICommon)
        ccd_obj = mmcifHandling("")
        ccd_obj.set_input_mmcif(ccd_path)
        ccd_obj.parse_mmcif()

        # Set _chem_comp items
        ccd_obj.set_item("chem_comp", "pdbx_release_status", "REF_ONLY")
        subcomp_str = f"{split_ccd_id_1} {split_ccd_id_2}"
        ccd_obj.set_item("chem_comp", "pdbx_subcomponent_list", subcomp_str)
        ccd_obj.set_item("chem_comp", "three_letter_code", "?")

        # Update chem_comp_atom
        df_chem_comp_atom = mmcif_category_to_df(ccd_obj, "chem_comp_atom")

        # Update subcomponent IDs
        df_merged = pd.merge(
            df_chem_comp_atom,
            df_atom_map,
            left_on=["comp_id", "atom_id"],
            right_on=["merged_ccd_id", "merged_atom_id"],
            how="left",
        )

        df_chem_comp_atom["pdbx_component_comp_id"] = df_merged["split_ccd_id"]
        df_chem_comp_atom["pdbx_component_atom_id"] = df_merged["split_atom_id"]

        # Populate pdbx_component_comp_id
        df_chem_comp_atom.loc[
            df_chem_comp_atom["pdbx_component_comp_id"] == split_ccd_id_1,
            "pdbx_polymer_type",
        ] = (
            "polymer" if in_seq_1 == "Y" else "non-polymer"
        )
        df_chem_comp_atom.loc[
            df_chem_comp_atom["pdbx_component_comp_id"] == split_ccd_id_2,
            "pdbx_polymer_type",
        ] = (
            "polymer" if in_seq_2 == "Y" else "non-polymer"
        )

        # Populate pdbx_component_id
        df_chem_comp_atom.loc[
            df_chem_comp_atom["pdbx_polymer_type"] == "polymer", "pdbx_component_id"
        ] = 1
        df_chem_comp_atom.loc[
            df_chem_comp_atom["pdbx_polymer_type"] == "non-polymer", "pdbx_component_id"
        ] = 2
        df_chem_comp_atom["pdbx_component_id"] = df_chem_comp_atom[
            "pdbx_component_id"
        ].astype(int)

        # Populate pdbx_residue_numbering
        df_chem_comp_atom.loc[
            df_chem_comp_atom["pdbx_component_comp_id"] == split_ccd_id_1,
            "pdbx_residue_numbering",
        ] = 1
        df_chem_comp_atom.loc[
            df_chem_comp_atom["pdbx_component_comp_id"] == split_ccd_id_2,
            "pdbx_residue_numbering",
        ] = 2
        df_chem_comp_atom["pdbx_residue_numbering"] = df_chem_comp_atom[
            "pdbx_residue_numbering"
        ].astype(int)

        # Reorder items
        df_chem_comp_atom = df_chem_comp_atom[
            [
                "comp_id",
                "atom_id",
                "alt_atom_id",
                "type_symbol",
                "charge",
                "pdbx_align",
                "pdbx_aromatic_flag",
                "pdbx_leaving_atom_flag",
                "pdbx_stereo_config",
                "pdbx_backbone_atom_flag",
                "pdbx_n_terminal_atom_flag",
                "pdbx_c_terminal_atom_flag",
                "model_Cartn_x",
                "model_Cartn_y",
                "model_Cartn_z",
                "pdbx_model_Cartn_x_ideal",
                "pdbx_model_Cartn_y_ideal",
                "pdbx_model_Cartn_z_ideal",
                "pdbx_component_atom_id",
                "pdbx_component_comp_id",
                "pdbx_ordinal",
                "pdbx_residue_numbering",
                "pdbx_polymer_type",
                "pdbx_component_id",
            ]
        ]

        replace_mmcif_category_with_df(ccd_obj, "chem_comp_atom", df_chem_comp_atom)

        # Write output
        ccd_obj.set_output_mmcif(
            f"{output_path}/{merged_ccd_id}_to_{split_ccd_id_1}_{split_ccd_id_2}_mapping.cif"
        )
        ccd_obj.write_mmcif()


def gen_merge_mapping_cifs(cICommon, map_path, output_path):
    """!!!!!The format of this mapping file is not clear yet!!!!!

    Generate merge mapping CIF files for all CCDs to merge

    Output mapping CIF files are written to output_path

    Args:
        cICommon (obj): Config info obj
        map_path (str): Path to mapping datasets
        output_path (str): Path to output directory

    Returns:
        None

    """

    pass


def run(map_type, map_path, output_path):
    """Runs main function of standalone script

    Args:
        map_type (str): Type of mapping (split, merge or all)
        map_path (str): Path to folder containing mapping CSVs
        output_path (str): Path to folder to write output map CIFs

    Returns:
        CIF files for each mapping in output map CIFs

    """

    # Get site OneDep config info
    cICommon = ConfigInfoAppCommon()

    if map_type == "split":
        gen_split_mapping_cifs(cICommon, map_path, output_path)

    elif map_type == "merge":
        gen_merge_mapping_cifs(cICommon, map_path, output_path)

    elif map_type == "all":
        gen_split_mapping_cifs(cICommon, map_path, output_path)
        gen_merge_mapping_cifs(cICommon, map_path, output_path)


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()

    cmd_parser.add_argument(
        "--type",
        help="Run for merge, split or all mappings",
        choices=["split", "merge", "all"],
    )

    cmd_parser.add_argument(
        "--map_path",
        help="Path to folder containing mapping CSVs",
    )

    cmd_parser.add_argument(
        "--output_path",
        help="Path to folder to write output map CIFs ",
    )

    cmd_args = cmd_parser.parse_args()

    run(
        map_type=cmd_args.type,
        map_path=cmd_args.map_path,
        output_path=cmd_args.output_path,
    )

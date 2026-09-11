"""Runs removal of all instances of a CCD from polypeptide sequence for one entry


The input of the script is:
- Dep_ID
- CCD ID to remove from polypeptide sequences

The output of the script is:
- CIF output file where for all instances of the CCD, it is removed from the polymer

Logic:

- Read the mmCIF file
- Parse the struct_conn to find any instances of the CCD to remove from polymer
- For each instance of the CCD to remove:
    - Check that both CCDs are in the same polypeptide asym id  (DONE)
        - Check they have matching label_asym_ids
        - Check the asym_id is described as 'polypeptide(d)', 'peptide nucleic acid' or
         'polypeptide(l)' in _entity_poly

    - Check they are neighbouring residues on the N- or C-terminus
        - If it is being added to the N-terminus the CCDs should have the labels:
          (entity starting number) and (entity starting number + 1)
        - If it is being added to the C-terminus the CCDs should have the labels:
          (entity ending number -1) and (entity ending number)

    - These checks require:
        - A mapping between _entity_poly and _struct_asym
        - The start and end label_seq_ids for the entity from _entity_poly_seq
    - If the instance doesn't pass any of the checks then skip it
    - Store all IDs required to create split_arg_list
        - There can be multiple instances so put into a list
- Run the SplitPolymer command which should be added in the utils/ann_pack.py
    - This should be called remove_ccd_from_polymer
    - it should run the following command:
    {annot_pack_path}/bin/SplitPolymer -input {input_pdb} -output {output_pdb} -split {split_arg_str}}
        - If there are multiple CCDs to remove, add multiple -split args

Structure of split_arg_list:
{struct_conn.ptnrX_auth_asym_id}:{struct_conn.ptnrY_label_comp_id}_{struct_conn.ptnrY_label_seq_id}_{struct_conn.ptnrZ_label_comp_id}_{struct_conn.ptnrZ_label_seq_id}

- Where:
    - ptnrX is the polymer being removed from
      (i.e the ptnr the CCD to be removed is attached to)
    - ptnrY is the first residue in the polymer sequence
    - ptnrZ is the second residue in the polymer sequence

- This means that if the CCD being removed is on the N-terminus, it is ptnrY. If it is
  on the C-terminus, it is ptnrZ

- Make sure that the partners are in the right order when doing this, the order needs to
  be reversed if the partners are in reverse
  - The order of partners is not always in N->C order

- Multiple -split args are required, similar to the merge script

Example Entries:

Entry ID - CCD ID - Details
1DGI - MYR - MYR needs to be removed from polypeptide sequence (N-terminal)
8DL7 - SQI - SQI needs to be removed from polypeptide sequence (C-terminal)

TODO now:


TODO Later:

- Not sure if to use the auth_comp_id values or label_comp_id. If for some cases it
  doesn't work, try to switch to auth_comp_id


"""

import csv
import os
import pandas as pd
import sys

from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../")
from remediation.utils.ann_pack import run_split_polymer
from remediation.utils.fixes.data_handling import find_struct_conns_by_ccd
from remediation.utils.mmcif import mmcifHandling


def check_both_poly(cif, link_series, log_dict):
    """Check whether CCDs in link belong to the same polymer.

     Method uses label_asym_id from polymer CCD to find the respective entity_id using
     information from categories entity_poly and struct_asym. Returns True if both CCDs
     in the link share the same label_asym_id and the respective chain is a polymer
     sequence.

    Args:
        cif (mmCIF_handling.mmcifHandling): CIF object to be updated.
        link_series (Pandas series): Series containing link information.
        log_dict (dict): Log dict summarising changes to the model file.

    Returns:
        Tuple: Returns tuple with values (bool, dict) where bool is True if both CCDs in
               a link are both in the same polymer sequence. Dict contains updated log
               dict
    """

    # Get entity_poly and struct_asym categories
    entity_poly = cif.get_category_list_of_dictionaries("entity_poly")
    struct_asym = cif.get_category_list_of_dictionaries("struct_asym")

    # Convert to dataframes
    entity_poly_df = pd.DataFrame(entity_poly)
    struct_asym_df = pd.DataFrame(struct_asym)

    # Merge both dataframes using entity_id
    merged_df = pd.merge(
        entity_poly_df,
        struct_asym_df,
        how="left",
        left_on=["entity_id"],
        right_on=["entity_id"],
    )

    if len(merged_df) == 0:
        return False, log_dict

    # Filter using label_asym_id from polymer CCD
    merged_df = merged_df[merged_df["id"] == link_series["poly_label_asym_id"]]

    if len(merged_df) == 0:
        return False, log_dict

    # Check if entity is a polymer sequence
    is_poly = merged_df.iloc[0]["type"].lower() in (
        "polypeptide(l)",
        "polypeptide(d)",
        "peptide nucleic acid",
    )

    # Check if both CCDs in the link have the same label_asym_id
    same_asym_id = link_series["poly_label_asym_id"] == link_series["lig_label_asym_id"]

    if is_poly and same_asym_id:
        log_dict["both_ccds_in_polypeptide"] = "Y"
        return True, log_dict

    else:
        return False, log_dict


def check_ccds_position(cif, link_series, log_dict):
    """Check whether CCDs are located at either end of the sequence.

    Also returns the terminus the modification occurs on (N-terminal or C-terminal)

    Args:
        cif (mmCIF_handling.mmcifHandling): CIF object to be updated.
        link_series (Pandas series): Series containing link information.
        log_dict (dict): Log dict summarising changes to the model file.


    Returns:
        Tuple: Returns tuple with values (bool, str1, dict). Bool is True if both CCDs
               are consecutive and located at either terminal end. String indicates
               where CCDs are located ('C-terminal' or 'N-terminal'). Dict contains
               the updated dict log information.
    """

    # Get pdbx_poly_seq_scheme and struct_asym categories
    struct_asym = cif.get_category_list_of_dictionaries("struct_asym")
    poly_seq_scheme = cif.get_category_list_of_dictionaries("pdbx_poly_seq_scheme")

    # Transform to dataframes
    struct_asym_df = pd.DataFrame(struct_asym)
    poly_seq_scheme_df = pd.DataFrame(poly_seq_scheme)

    # Filter struct_asym to get entity_id using chain_id
    struct_asym_df = struct_asym_df[
        struct_asym_df["id"] == link_series["poly_label_asym_id"]
    ]

    # Get entity_id for label_asym_id
    poly_entity = struct_asym_df.iloc[0]["entity_id"]

    # Filter poly_seq_scheme by entity_id, label_asym_id
    # and rows with same value in auth_seq_num
    mask_entity = (
        (poly_seq_scheme_df["entity_id"] == poly_entity)
        & (poly_seq_scheme_df["asym_id"] == link_series["poly_label_asym_id"])
        & (poly_seq_scheme_df["auth_seq_num"] != "")
    )
    poly_seq_scheme_df = poly_seq_scheme_df[mask_entity]

    # Get polymer sequence start and end.
    entity_start = poly_seq_scheme_df.iloc[0]["seq_id"]
    entity_end = poly_seq_scheme_df.iloc[-1]["seq_id"]

    # Difference between CCDs label_seq_id.
    ccds_diff = int(link_series["lig_label_seq_id"]) - int(
        link_series["poly_label_seq_id"]
    )

    # Check if CCDs are consequetive and if located at either end.
    if ccds_diff == -1 and link_series["lig_label_seq_id"] == entity_start:
        log_dict["ccd_on_terminus"] = "Y"
        return True, "N-terminal", log_dict

    elif ccds_diff == 1 and link_series["lig_label_seq_id"] == entity_end:
        log_dict["ccd_on_terminus"] = "Y"
        return True, "C-terminal", log_dict

    else:
        return False, "", log_dict


def get_split_arg_list(links_to_process):
    """Get split_arg_list for split command

     Method uses information from links to create a split_arg_list
     used for the split command.

     Args:
        links_to_process (list): List of pandas series containing information for each
                                link that needs processing.

    Returns:
        split_arg_list (list): split_arg_list used to complete the split command.
                               e.g. ["A:MYR_1_GLY_2", "B:MYR_1_GLY_2"]
    """

    split_arg_list = []
    for link, lig_position in links_to_process:
        if lig_position == "N-terminal":
            split_arg_list.append(
                "{}:{}_{}_{}_{}".format(
                    link["lig_auth_asym_id"],
                    link["lig_label_comp_id"],
                    link["lig_label_seq_id"],
                    link["poly_label_comp_id"],
                    link["poly_label_seq_id"],
                )
            )

        elif lig_position == "C-terminal":
            split_arg_list.append(
                "{}:{}_{}_{}_{}".format(
                    link["lig_auth_asym_id"],
                    link["poly_label_comp_id"],
                    link["poly_label_seq_id"],
                    link["lig_label_comp_id"],
                    link["lig_label_seq_id"],
                )
            )

    # Remove duplicate values
    split_arg_list = list(set(split_arg_list))

    return split_arg_list


def run(ccds_to_remove, input_path, output_path, log_path):
    """Remove CCD_id from polymer sequence.

     Main function that runs splitting command for a given entry

     Args:
        ccds_to_remove (list): List of CCD IDs to remove from polymer sequence
        input_path (str): Path to input CIF file.
        output_path (str): Path to output CIF file.
        log_path (str): Path where log output will be written (as CSV rows)

    Returns:
        None
    """

    cI = ConfigInfo(getSiteId())
    cICommon = ConfigInfoAppCommon(getSiteId())

    # Load annotation pack and other env variables
    annot_pack_path = cI.get("SITE_ANNOT_TOOLS_PATH")
    cc_path = cICommon.get_site_cc_cvs_path()

    # Set env variables
    os.environ["RCSBROOT"] = annot_pack_path
    os.environ["COMP_PATH"] = cc_path

    # Read mmcif
    cif = mmcifHandling.read_cif(input_path)

    # create log row
    log_dict = {
        "dep_id": cif.get_cat_item_value("struct", "entry_id"),
        "ccds_removed": "N",
        "ccd_found_in_struct_conn": "N",
        "both_ccds_in_polypeptide": "N",
        "ccd_on_terminus": "N",
    }

    ccds_removed = False
    for ccd_id in ccds_to_remove:
        # Get links containing CCD_id
        links_df = find_struct_conns_by_ccd(cif, ccd_id)

        if len(links_df) != 0:
            log_dict["ccd_found_in_struct_conn"] = "Y"

        # Check all links found
        links_to_process = []
        for _, row in links_df.iterrows():
            # Reset check output values
            check_position_result = False
            lig_position = ""

            # Check 1: Check if CCDs in link are in the same polymer sequence
            check_both_poly_result, log_dict = check_both_poly(cif, row, log_dict)

            # Check 2: Check if CCDs one end of polymer sequence
            if check_both_poly_result:
                check_position_result, lig_position, log_dict = check_ccds_position(
                    cif, row, log_dict
                )

            if check_both_poly_result and check_position_result:
                links_to_process.append((row, lig_position))

        # Stop processing if no correct links found
        if len(links_to_process) == 0:
            continue

        # Get split_arg_list for all links found
        split_arg_list = get_split_arg_list(links_to_process)

        run_split_polymer(annot_pack_path, input_path, output_path, split_arg_list)

        # Here update struct_ref categories

        log_dict["ccds_removed"] = "Y"
        ccds_removed = True

    # Write log to CSV
    log_exists = os.path.exists(log_path)
    with open(log_path, "a", newline="\n") as file:
        writer = csv.DictWriter(file, fieldnames=log_dict.keys(), lineterminator="\n")

        # Make new file if log doesn't exist
        if not log_exists:
            writer.writeheader()

        writer.writerow(log_dict)

    return ccds_removed


"""Runs addition of all instances of a CCD to polypeptide sequence for one entry

The input of the script is:
- Dep_ID
- CCD ID to add to polypeptide sequences
- string to indicate if it is on the N- or C- terminus

The output of the script is:
- CIF output file where for all instances of the CCD, it is added to the polymer

Logic:
- Read the mmCIF file
- Parse the struct_conn to find any instances of the CCD to add
- For each instance of the CCD to add:

    - Check that the CCD to add is a non-polymer (DONE)

    - Check that the chain it is being added to is described as 'polypeptide(d)',
      'peptide nucleic acid' or 'polypeptide(l)' in _entity_poly  (DONE)

    - Check that polymer CCD it is linked to in the struct_conn is on the correct
      terminus (DONE)
        - Assess if the CCD linked to the "CCD to add" is on correct terminus
            - If it is being added to the N-terminus the CCD should be the
              starting label_seq_id
            - If it is being added to the C-terminus the CCD should be the
              ending label_seq_id

    - These checks require:
        - A mapping between _pdbx_entity_nonpoly and _struct_asym
        - A mapping between _entity_poly and _struct_asym
        - The start and end label_seq_ids for the entity from _entity_poly_seq

    - If the instance doesn't pass any of these checks then skip it
    - Store all IDs required to create group_arg_list (DONE)
        - There can be multiple instances so put into a list

- Run the MergePolymer command which should be in the utils/ann_pack.py
    - This should be called add_ccd_to_polymer
    - it should run the following command:
    {annot_pack_path}/bin/MergePolymer -input {input_pdb} -output {output_pdb} -group {group_arg_list}}
        - If there are multiple CCDs to add, add multiple -split args


If it is N-term:
{struct_conn.ptnrY_auth_asym_id}_{struct_conn.ptnrY_label_comp_id}_{struct_conn.ptnrY_auth_seq_id}_{struct_conn.pdbx_ptnrY_PDB_ins_code},{struct_conn.ptnrX_auth_asym_id}

If it is C-term:
{struct_conn.ptnrX_auth_asym_id},{struct_conn.ptnrY_auth_asym_id}_{struct_conn.ptnrY_label_comp_id}_{struct_conn.ptnrY_auth_seq_id}_{struct_conn.pdbx_ptnrY_PDB_ins_code}

- Where:
    - ptnrX is the polymer being added to
    - ptnrY is the residue being added to the polymer

- Make sure that the partners are in the right order when doing this, the order needs to
  be reversed if the partners are in reverse
  - The order of partners is not always in N->C order

- Multiple -group args are required, similar to the merge script

Example Entries:

Entry ID - CCD ID - Terminus Details
1BHQ - ACE - n_terminus - ACE needs to be added to both chains (N-terminal)
4TKY - NH2 - c_terminus - NH2 needs to be added to entity 2 (C-terminal)

TODO now:



TODO Later:

- Not sure if to use the auth_comp_id values or label_comp_id. If for some cases it
  doesn't work, try to switch to auth_comp_id

- We need to make sure that the code here can easily be run by other scripts.
     - This is because it needs to be run in merge_ccd_in_entry.py and might be useful
       for other remediations

- At the end of the merging, run other annotation pack tools including:
    - struct_conn generation
    - solvent update
    - distant solvent update
    - na features calculation (likely not needed as it's not affecting nucleic acids)
    - secondary structure calculation
- Information for how to run all of these can be found here:
    -https://rcsbpdb.atlassian.net/wiki/spaces/wwpdbproject/pages/2322628643/Running+Annotation+Processes+From+Command+Line

"""

import csv
import os
import pandas as pd
import sys

from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../")
from remediation.utils.ann_pack import run_merge_polymer
from remediation.utils.fixes.data_handling import find_struct_conns_by_ccd
from remediation.utils.mmcif import mmcifHandling


def check_lig_non_poly(cif, link_series, log_dict):
    """Check whether ligand CCD is not part of the polymer sequence.

    Args:
        cif (mmCIF_handling.mmcifHandling): CIF object to be updated.
        link_series (Pandas series): Series containing link information.
        log_dict (dict): Log dict summarising changes to the model file.

    Returns:
        Tuple: Returns tuple with values (bool, dict) where bool is True if ligand CCDs
               is a non polymer. Dict contains updated log dict
    """

    # Get pdbx_nonpoly_scheme and pdbx_entity_nonpoly categories
    non_poly = cif.get_category_list_of_dictionaries("pdbx_nonpoly_scheme")
    entity_nonpoly = cif.get_category_list_of_dictionaries("pdbx_entity_nonpoly")

    # Convert to dataframe
    non_poly_df = pd.DataFrame(non_poly)
    entity_nonpoly_df = pd.DataFrame(entity_nonpoly)

    if len(non_poly_df) == 0:
        return False, log_dict

    # Filter using CCD label_comp_id, label_asym_id and auth_seq_id
    non_poly_df = non_poly_df[
        (non_poly_df["mon_id"] == link_series["lig_label_comp_id"])
        & (non_poly_df["asym_id"] == link_series["lig_label_asym_id"])
        & (non_poly_df["pdb_seq_num"] == link_series["lig_auth_seq_id"])
    ]

    if len(non_poly_df) == 0:
        return False, log_dict

    # Get entities in pdbx_entity_nonpoly
    entities = entity_nonpoly_df["entity_id"].tolist()

    # Get ligand CCD entity_id
    lig_entity = non_poly_df.iloc[0]["entity_id"]

    # Check whether lig_entity found in the non_polymer entity list
    if lig_entity in entities:
        log_dict["ccd_is_non_poly"] = "Y"
        return True, log_dict

    else:
        return False, log_dict


def check_attached_to_polypeptide(cif, link_series, log_dict):
    """Check whether polymer CCD is part of the polymer sequence.

    Args:
        cif (mmCIF_handling.mmcifHandling): CIF object to be updated.
        link_series (Pandas series): Series containing link information.
        log_dict (dict): Log dict summarising changes to the model file.

    Returns:
        Tuple: Returns tuple with values (bool, dict) where bool is True if polymer CCD
               is part of a polymer. Dict contains updated log dict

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
    if merged_df.iloc[0]["type"].lower() in (
        "polypeptide(l)",
        "polypeptide(d)",
        "peptide nucleic acid",
    ):
        log_dict["ccd_attached_to_polypeptide"] = "Y"
        return True, log_dict

    else:
        return False, log_dict


def check_lig_position(cif, link_series, terminal_site, log_dict):
    """Check whether ligand CCDs is located at the specified end of the sequence.

    Args:
        cif (mmCIF_handling.mmcifHandling): CIF object to be updated.
        link_series (Pandas series): Series containing link information.
        terminal_site (str): String indicating where ligand CCD will be added
                            ('n_terminus' or 'c_terminus')
        log_dict (dict): Log dict summarising changes to the model file.


    Returns:
        Tuple: Returns tuple with values (bool, dict) where bool is True if ligand CCD
               located at the terminal_site. Dict contains updated log dict

    """

    # Get pdbx_poly_seq_scheme and struct_asym categories
    poly_seq_scheme = cif.get_category_list_of_dictionaries("pdbx_poly_seq_scheme")
    struct_asym = cif.get_category_list_of_dictionaries("struct_asym")

    # Transform to dataframes
    struct_asym_df = pd.DataFrame(struct_asym)
    poly_seq_scheme_df = pd.DataFrame(poly_seq_scheme)

    # Filter struct_asym to get polymer entity_id using chain_id
    struct_asym_df = struct_asym_df[
        struct_asym_df["id"] == link_series["poly_label_asym_id"]
    ]

    # Get polymer entity_id
    poly_entity = struct_asym_df.iloc[0]["entity_id"]

    # Filter poly_seq_scheme by entity_id, label_asym_id
    # and rows with some value in auth_seq_num
    mask_entity = (
        (poly_seq_scheme_df["entity_id"] == poly_entity)
        & (poly_seq_scheme_df["asym_id"] == link_series["poly_label_asym_id"])
        & (poly_seq_scheme_df["auth_seq_num"] != "")
    )
    poly_seq_scheme_df = poly_seq_scheme_df[mask_entity]

    # Get polymer sequence start and end.
    entity_start = poly_seq_scheme_df.iloc[0]["seq_id"]
    entity_end = poly_seq_scheme_df.iloc[-1]["seq_id"]

    # Check whether terminal_site matches to the polymer label_seq_id
    if (
        terminal_site == "n_terminus"
        and entity_start == link_series["poly_label_seq_id"]
    ):
        log_dict["ccd_on_terminus"] = "Y"
        return True, log_dict

    elif (
        terminal_site == "c_terminus" and entity_end == link_series["poly_label_seq_id"]
    ):
        log_dict["ccd_on_terminus"] = "Y"
        return True, log_dict

    else:
        return False, log_dict


def get_group_arg_list(links_to_process, terminal_site):
    """Get group_arg_list for merge command

     Method uses information from links to create a group_arg_list
     used for the merge command.

     Args:
        links_to_process (list): List of pandas series containing information for each
                                 link that needs processing.
        terminal_site (str): String indicating where ligand CCD will be added
                            ('n_terminus' or 'c_terminus')

    Returns:
        group_arg_list (list): group_arg_list used to complete the merge command.
                               e.g. ["1_ACE_132_,1", "2_ACE_432_,2"]
    """

    group_arg_list = []
    for link in links_to_process:
        if terminal_site == "n_terminus":
            group_arg_list.append(
                "{}_{}_{}_{},{}".format(
                    link["lig_auth_asym_id"],
                    link["lig_label_comp_id"],
                    link["lig_auth_seq_id"],
                    link["lig_PDB_ins_code"],
                    link["poly_auth_asym_id"],
                )
            )

        elif terminal_site == "c_terminus":
            group_arg_list.append(
                "{},{}_{}_{}_{}".format(
                    link["poly_auth_asym_id"],
                    link["lig_auth_asym_id"],
                    link["lig_label_comp_id"],
                    link["lig_auth_seq_id"],
                    link["lig_PDB_ins_code"],
                )
            )

    # Remove duplicate values
    group_arg_list = list(set(group_arg_list))

    return group_arg_list


def run(add_polypeptide_df, ccds_to_add, input_path, output_path, log_path):
    """Add CCD_id to polymer sequence.

     Main function that runs merge command for a given entry

     Args:
        add_polypeptide_df (pd.DataFrame): DF containing CCDs to add to polypeptide
        ccds_to_add (list): List of CCD IDs to add to polymer sequence
        input_path (str): Path to input CIF file.
        output_path (str): Path to output CIF file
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

    # Read mmCIF
    cif = mmcifHandling.read_cif(input_path)

    # create log row
    log_dict = {
        "dep_id": cif.get_cat_item_value("struct", "entry_id"),
        "ccds_added": "N",
        "ccd_found_in_struct_conn": "N",
        "ccd_is_non_poly": "N",
        "ccd_attached_to_polypeptide": "N",
        "ccd_on_terminus": "N",
    }

    ccds_added = False
    for ccd_id in ccds_to_add:
        # Get terminal site data
        terminal_site = add_polypeptide_df.loc[
            add_polypeptide_df["ccd_id"] == ccd_id, "terminus_to_add_to"
        ].values[0]

        # Get links containing CCD ID
        links_df = find_struct_conns_by_ccd(cif, ccd_id)

        if len(links_df) != 0:
            log_dict["ccd_found_in_struct_conn"] = "Y"

        # Check all links found
        links_to_process = []
        for _, row in links_df.iterrows():
            # Reset check bool values
            check_poly_result = False
            check_position_result = False

            # Check 1: ligand CCD in non_poly
            check_non_poly_result, log_dict = check_lig_non_poly(cif, row, log_dict)

            # Check 2: Other CCD belongs to polymer chain
            if check_non_poly_result:
                check_poly_result, log_dict = check_attached_to_polypeptide(
                    cif, row, log_dict
                )

            # Check 3: Check that polymer CCD on the correct position
            if check_poly_result:
                check_position_result, log_dict = check_lig_position(
                    cif, row, terminal_site, log_dict
                )

            if check_non_poly_result and check_poly_result and check_position_result:
                links_to_process.append(row)

        # Stop processing if no correct links found
        if len(links_to_process) == 0:
            continue

        # Get group_arg_list for all links found
        group_arg_list = get_group_arg_list(links_to_process, terminal_site)

        run_merge_polymer(annot_pack_path, input_path, output_path, group_arg_list)

        # Here update struct_ref categories

        log_dict["ccds_added"] = "Y"
        ccds_added = True

    # Write log to CSV
    log_exists = os.path.exists(log_path)
    with open(log_path, "a", newline="\n") as file:
        writer = csv.DictWriter(file, fieldnames=log_dict.keys(), lineterminator="\n")

        # Make new file if log doesn't exist
        if not log_exists:
            writer.writeheader()

        writer.writerow(log_dict)

    return ccds_added

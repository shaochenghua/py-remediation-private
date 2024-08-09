"""Runs CCD merging for one entry/CCD ID combination

TODO now:

- Try to use dep_id rather than entry_id. This is what will be used in the rollout
  - I have renamed the test example from 7OQ8.cif to D_1292116220.cif
  - This obviously means that searching the ccds_to_merge.csv for affected entries no
    longer works but this should be removed (see below)

- Rather than getting the entries to update from the file ccds_to_merge.csv, the entry
  ID should be hard coded in
  - Also hard code the CCD being merged (in this case BME).
  - This is because the script will be run on one entry at a time, and the only
    information it will have is the entry_id and the CCD being merged (e.g. BME)
  - The column entries_affected in ccds_to_merge.csv isn't used in this script, it is
    used in a separate script that generates a full list of entries and how they need
    remediating.
  - This means that this column does not need to be parsed or used at all in this script
  - get_entries_names can be deleted.

- Due to the above, the script needs to run a loop through ccds_to_merge.csv and run the
  merge for all the rows where the input CCD matches ccd_id_to_merge.
  - If we're clever about this only 1 merge command needs to be used per combination of
    Entry ID and CCD ID

- Move the function run_merge_on_entry to the util run_merge so that it inputs the merge mapping file and only runs
  the UpdateEntry command using the merge  mapping file
  - This util is found in py_remedation/remedation/utils/pcm_remediation.py
  - When doing this, rename the log files so the title is more informative
    - See split function for example log file names
    - E.g. split_{dep_id}_{resid_details}_UpdateEntry_1.log


- In get_pdbx_match_header_dict use cICommon.get_site_cc_cvs_path() or the util
  get_ccd_path (in py_remedation/remedation/utils/ligands.py) as these work for 5
  letter CCD codes not just 3 letter ccd codes
  - The correct path for PDBe is e.g.:
    /nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3M/MYK/MYK.cif
  - The correct path for RCSB is e.g.:
            /wwpdb_da/da_top/reference/components/ligand-dict-v3/M/MYK/MYK.cif
  - The correct path for PDBj is:
    - Not sure

- Avoid turning pandas DFs into dictionaries, there is usually an easier way than this.
  - Try to turn the logic completely into pandas rather than for looping dictionaries
    - The link_dict is the only exception to this where a dictionary seems better
  - E.g. the logic is_mapping_complete can be done using pure pandas, this nested for loop is very complex to understand
  - E.g. on L633 you can use: for index, row in df_ccds_to_merge.iterrows()
  - You can assign all the merged_ccd_ids to a list with:
    - merged_ccd_list = mapping_df["merged_ccd_id"].unique().to_list()
  - Then on L634 you can use: ccds_to_merge_df[~ccds_to_merge_df['merged_ccd_id'].isin(merged_ccd_list)
  - is_mapping_complete logic can be done in pandas and it will be much easier to read

Avoid using global variables.
  - cc_pack is not needed in any functions if you use get_ccd_path
  - annot_pack_path is needed in run_merge_on_entry but you can pass it in as an argument

- Change the output paths so that the updated cif file gets saved in:
  - data/fixed_entries

- In the function get_entries_names, the following code is best to convert a string into
  a python list:
  - df["entries_affected"] = df["entries_affected"].str.strip("[]").str.split(",")
  - This turns the column from type 'str' into an object which holds a python list

- Is the path to the model files the one in the archive or a local copy?
- Get entries to modify when 'entries_affected' say "all".
- Deal with PRDs. The temporary files need PRD file path.
- This script does not yet work when merging two residues within a entity sequence,
  for example in the case of 4L8 + 2X0 to Z3B

TODO Later:

- At the moment this just works for merging a non-polymer CCD with a polypeptide CCD
    - It does not yet work for merging two polypeptide CCDs
      (e.g the case of BOC + VAL - 7AGC)
    - We can get it to work for N/C-terminal residues that need merging
    - To do this we need to add the following processes
        - A check to identify if the merge is between two peptide residues
        - If it is, then run the command to split the terminal residue from the peptide
          sequence
        - Next generate the temporary mapping files
        - Then run the merge command as usual

- At the end of the merging, run other annotation pack tools including:
    - struct_conn generation
    - solvent update
    - distant solvent update
    - na features calculation (likely not needed as it's not affecting nucleic acids)
    - secondary structure calculation
- Information for how to run all of these can be found here:
    -https://rcsbpdb.atlassian.net/wiki/spaces/wwpdbproject/pages/2322628643/Running+Annotation+Processes+From+Command+Line

- At the moment the code might not work if there are multiple alt_ids. This is very rare
  so hard to test, but it would be good to warn the user about this so we can at least
  identify any cases of it.
"""


from wwpdb.scripts import mmCIF_handling
import pandas as pd
from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
import os
import re


def find_links(link_series, pdb_cif):
    """Finds links with CCDs that need merging.

    Function that looks in strct_conn category for links where CCDs need merging.
    It returns a list of link dictionaries.

    Args:
        link_series (pd.Series): Series with information about CCDs that need merging.
                                     Series come from ccds_to_merge.csv file.
        pdb_cif (mmCIF_handling instance): mmCIF_handling instance for model file.

    Returns:
        links_to_merge (list): List of struct_conn link dictionaries.

    """

    # Get link from CCD to merge series
    link_to_merge = {
        (link_series["ccd_id_to_merge"], link_series["link_atom_1"]),
        (link_series["ccd_id_to_merge_with"], link_series["link_atom_2"]),
    }

    # Get struct_conn info
    struct_conn = pdb_cif.get_category_list_of_dictionaries("struct_conn")

    links_to_merge = []

    for link_dict in struct_conn:
        link = {
            (link_dict["ptnr1_label_comp_id"], link_dict["ptnr1_label_atom_id"]),
            (link_dict["ptnr2_label_comp_id"], link_dict["ptnr2_label_atom_id"]),
        }

        if link == link_to_merge:
            links_to_merge.append(link_dict)

    return links_to_merge


def get_atoms_info(link_dict, pdb_cif):
    """Get atoms information that match residues in link.

    Function converts atom_site category to a dataframe and filtrates it to find atoms
    that belong to residues in the input link dictionary. This dataframe is additionally
    filtrated using model number found ('pdbx_PDB_model_num'). The function returns a
    list of dataframes, where is data frame correspond to the atoms in a model that
    belong to that link.

    Args:
        link_dict (dict): Struct_conn link dictionary.
        pdb_cif (mmCIF_handling instance): mmCIF_handling instance for model file.

    Returns:
        model_df_list (list): List of dataframes. each data fram correspond to the atoms
                              in a link in the respective model.

    """

    # Get atom_site info as dataframe
    atom_site_list = pdb_cif.get_category_list_of_dictionaries("atom_site")
    atom_site_df = pd.DataFrame(atom_site_list)

    # Mask to find atoms in a link
    mask_res = (
        (atom_site_df["label_comp_id"] == link_dict["ptnr1_label_comp_id"])
        & (atom_site_df["label_seq_id"] == link_dict["ptnr1_label_seq_id"])
        & (atom_site_df["label_asym_id"] == link_dict["ptnr1_label_asym_id"])
    ) | (
        (atom_site_df["label_comp_id"] == link_dict["ptnr2_label_comp_id"])
        & (atom_site_df["label_seq_id"] == link_dict["ptnr2_label_seq_id"])
        & (atom_site_df["label_asym_id"] == link_dict["ptnr2_label_asym_id"])
    )

    # dataframe with all atoms that belong to residues in the link.
    atoms_df = atom_site_df[mask_res].drop(
        [
            "Cartn_x",
            "Cartn_y",
            "Cartn_z",
            "occupancy",
            "B_iso_or_equiv",
            "pdbx_formal_charge",
        ],
        axis=1,
    )

    # List of unique models in the atom dataframe
    unique_models = atoms_df["pdbx_PDB_model_num"].unique()

    # Get a lisr of dataframes for each model
    model_df_list = []

    for model_num in unique_models:
        # Mask to find atoms for a given model
        model_mask = atoms_df["pdbx_PDB_model_num"] == model_num

        model_df = atoms_df[model_mask]

        model_df_list.append(model_df)

    return model_df_list


def get_pdbx_match_mapping_dict(model_df, mapping_df):
    """Get pdbx_match_mapping category dictionary.

    Function uses atoms in a link dataframe and mapping to new merged CCD to create the
    required dictionary for the category pdbx_match_mapping in the new merge CIF file.

    Args:
        model_df (pd.DataFrame): Data frame with atoms in a link.
        mapping_df (pd.DataFrame): Dataframe with mapping to merged CCD.

    Returns:
        pdbx_match_mapping_dict (dict): Dictionary used to create pdbx_match_mapping
                                        category.

    """

    # Base dictionary for pdbx_match_mapping category
    pdbx_match_mapping_dict = {
        "items": [
            "pdbx_model_ID",
            "pdbx_auth_asym_id",
            "pdbx_auth_comp_id",
            "pdbx_auth_seq_id",
            "pdbx_auth_ins_code",
            "pdbx_auth_atom_id",
            "pdbx_new_comp_id",
            "pdbx_new_seq_id",
            "pdbx_new_atom_id",
            "pdbx_polymer_type",
            "pdbx_component_id",
        ],
        "values": [],
    }

    # Merge model atoms in a link to the mapping datadrame
    atom_mapping_df = pd.merge(
        model_df,
        mapping_df,
        how="left",
        left_on=["label_comp_id", "label_atom_id"],
        right_on=["split_ccd_id", "split_atom_id"],
    )

    atom_mapping_df = atom_mapping_df.replace({float("nan"): None})

    # Populate values in pdbx_match_mapping_dict with info for each atom
    for index in atom_mapping_df.index:
        series = atom_mapping_df.iloc[index]

        series_dict = {
            "pdbx_model_ID": series["pdbx_PDB_model_num"],
            "pdbx_auth_asym_id": series["auth_asym_id"],
            "pdbx_auth_comp_id": series["auth_comp_id"],
            "pdbx_auth_seq_id": series["auth_seq_id"],
            "pdbx_auth_ins_code": series["pdbx_PDB_ins_code"],
            "pdbx_auth_atom_id": series["auth_atom_id"],
            "pdbx_new_comp_id": series["merged_ccd_id"],
            "pdbx_new_seq_id": series["auth_seq_id"],
            "pdbx_new_atom_id": series["merged_atom_id"],
            "pdbx_polymer_type": "non-polymer",
            "pdbx_component_id": "?",
        }

        values = list(series_dict.values())

        pdbx_match_mapping_dict["values"].append(values)

    return pdbx_match_mapping_dict


def is_mapping_complete(pdbx_match_mapping_dict):
    """Check if mapping is complete.

    Function  check is any value in the mapping is None, in that case it returns False.

    Args:
        pdbx_match_mapping_dict (dict): pdbx_match_mapping category dictionary.

    Returns:
        bool: True if mapping is complete, otherwise False.

    """
    values = pdbx_match_mapping_dict["values"]

    for value_list in values:
        if None in value_list:
            new_comp_ids = [
                values[index][6]
                for index in range(len(values))
                if values[index][6] != None
            ]

            comp_ids = tuple(set([values[index][2] for index in range(len(values))]))

            comp_id = value_list[2]
            atom = value_list[5]
            new_comp_id = new_comp_ids[0]

            print(
                f"\n-ERROR- Incomplete mapping for {comp_id} {atom} to {new_comp_id} "
                f"({comp_ids[0]} and {comp_ids[1]} merging to {new_comp_id}).\n"
            )

            return False

    return True


def get_mapping_dict_list(link_dict, pdb_cif, mapping_df):
    """Get list of pdbx_match_mapping category dictionaries found in the CIF model file.

    Args:
        link_dict (dict): Struct_conn link dictionary.
        pdb_cif (mmCIF_handling instance): mmCIF_handling instance for model file.
        mapping_df (pd.DataFrame): Dataframe with mapping to merged CCD.

    Returns:
        pdbx_match_mapping_dict_list (list): list of pdbx_match_mapping dictionaries
        found in the CIF model.

    """

    # Get list of atoms in a link per model_num
    model_df_list = get_atoms_info(link_dict, pdb_cif)

    # Map each model model_df_list to new merged CCD and
    # get pdbx_match_mapping dictionary
    pdbx_match_mapping_dict_list = []

    for index, model_df in enumerate(model_df_list):
        pdbx_match_mapping_dict = get_pdbx_match_mapping_dict(model_df, mapping_df)

        if is_mapping_complete(pdbx_match_mapping_dict):
            pdbx_match_mapping_dict_list.append(pdbx_match_mapping_dict)

        else:
            return []

    return pdbx_match_mapping_dict_list


def get_pdbx_match_header_dict(ccd_id):
    """Get pdbx_match_header category dictionary.

    Args:
        ccd_id (str): Merged CCD ID

    Returns:
        pdbx_match_header_dict (dict): pdbx_match_header category dictionary

    """

    CCD_path = "{}/{}/{}/{}.cif".format(cc_path, ccd_id[0], ccd_id, ccd_id)

    # basic pdbx_match_header category dictionary
    pdbx_match_header_dict = {
        "items": ["het_id", "prd_id", "comp_file"],
        "values": [[ccd_id, "?", CCD_path]],
    }

    return pdbx_match_header_dict


def print_merge_cif(pdbx_match_mapping_dict, pdbx_match_header_dict, file_num):
    """Print temporary merge cif file.

    Args:
        pdbx_match_mapping_dict (dict): pdbx_match_mapping category dictionary.
        pdbx_match_header_dict (dict): pdbx_match_header category dictionary.
        file_num (int): temporary file number.

    Returns:
        filename (str): Temporary file name.

    """
    merged_ccd = pdbx_match_header_dict["values"][0][0]

    # Create CIF file
    filename = f"TEMP_{merged_ccd}_{file_num}.cif"

    print(filename)

    with open(filename, "w") as file:
        file.write(f"data_merge_{merged_ccd}_{file_num}")

    # Create mmCIF_handling object
    cif = mmCIF_handling.mmcifHandling("")

    cif.set_input_mmcif(filename)

    cif.parse_mmcif()

    cif.set_output_mmcif(filename)

    # Add new categories
    cif.add_new_category("pdbx_match_header", pdbx_match_header_dict)

    cif.add_new_category("pdbx_match_mapping", pdbx_match_mapping_dict)

    cif.write_mmcif()

    return filename


def get_temporary_merge_files(cif_path, mapping_df, link_series):
    """Produce temporary merge cif files.

    Args:
        cif_path(str): Path to CIF file model.
        mapping_df (pd.DataFrame): Dataframe with mapping to merged CCD.
        link_series (pd.Series): Series with information about CCDs that need merging.
                                 Series come from ccds_to_merge.csv file.

    Returns:
        temp_file_list (list): List of temporary mapping files.

    """

    # open CIF model file
    pdb_cif = mmCIF_handling.mmcifHandling("")

    pdb_cif.set_input_mmcif(cif_path)

    pdb_cif.parse_mmcif()

    # Find links where CCDs need merging
    links_to_merge = find_links(link_series, pdb_cif)

    # Create temporary merge file

    # get pdbx_match_header category dictionary
    pdbx_match_header_dict = get_pdbx_match_header_dict(link_series["ccd_id_merged"])

    # get pdbx_match_mapping dictionaries and print temporaty file

    count = 1

    temp_file_list = []

    for link_dict in links_to_merge:
        # get list of pdbx_match_mapping dictionaries to print
        pdbx_match_mapping_dict_list = get_mapping_dict_list(
            link_dict, pdb_cif, mapping_df
        )

        if len(pdbx_match_mapping_dict_list) != 0:
            for pdbx_match_mapping_dict in pdbx_match_mapping_dict_list:
                temp_file_name = print_merge_cif(
                    pdbx_match_mapping_dict, pdbx_match_header_dict, count
                )

                temp_file_list.append(temp_file_name)

                count += 1

        else:
            return []

    return temp_file_list


def run_merge_on_entry(cif_path, mapping_df, link_series, delete_temp_file=True):
    """Run merging command on cif file using temporary merge cif files.

    Args:
        cif_path(str): Path to CIF file model.
        mapping_df (pd.DataFrame): Dataframe with mapping to merged CCD.
        link_series (pd.Series): Series with information about CCDs that need merging.
                                 Series come from ccds_to_merge.csv file.
        delete_temp_file (bool): Deletes temporary files if True

    Returns:
        bool: True if the merge was successful. False if the CCDs had mapping issues.

    """

    # Get temporary mapping files
    temp_file_list = get_temporary_merge_files(cif_path, mapping_df, link_series)

    # if no temporary files are produce, the merging is not run
    if not temp_file_list:
        return False

    # Prepare merging command line
    new_file_name = f"{cif_path[:-4]}_new.cif"

    update_entry_cmd = (
        f"{annot_pack_path}/bin/UpdateEntry -input {cif_path} -output {new_file_name}"
    )

    for temp_file in temp_file_list:
        update_entry_cmd += f" -mapping {temp_file}"

    update_entry_cmd += " -merge_polymer_residue -log log5 >& log6"

    # Run command
    os.system(update_entry_cmd)

    # Remove temporary files
    if delete_temp_file:
        for temp_file in temp_file_list:
            os.remove(temp_file)

    return True


def open_mapping_file(file_path):
    """Open mapping CSV file.

    Args:
        file_path (str): Path to CSV file with mapping information.

    Returns:
        mapping_df_dict (dict): Dictionary that maps merged CCD id
                                with the respective mapping dataframe.
    """

    # Open mapping file as dtaframe
    mapping_file_df = pd.read_csv(file_path)
    mapping_file_df = mapping_file_df.replace({float("nan"): None})

    # Get llist of unique mapping ids
    mapping_ids = list(mapping_file_df["mapping_id"].unique())

    if None in mapping_ids:
        mapping_ids.remove(None)

    # Filter using mapping ids
    mapping_df_dict = {}

    for mapping_id in mapping_ids:
        mask = mapping_file_df["mapping_id"] == mapping_id

        mapping_df = mapping_file_df[mask]

        merged_ccd_id = mapping_df["merged_ccd_id"].iloc[0]

        mapping_df_dict[merged_ccd_id] = mapping_df

    return mapping_df_dict


def open_ccds_to_merge_file(file_path):
    """Open file with CCDs that need merging and the entries affected.

    Args:
        file_path (str): Path to CSV file with CCDs that need merging and entries
                         affected.

    Returns:
        ccds_to_merge_dict (dict): Dictionary that maps merged CCD id
                                   with link information and entries affected
                                   (as a Series).
    """

    # Open CSV file
    ccd_to_merge_df = pd.read_csv(file_path)

    # Get each row in the file as series
    ccds_to_merge_dict = {}

    for index in ccd_to_merge_df.index:
        ccd_to_merge_series = ccd_to_merge_df.iloc[index]

        merged_ccd_id = ccd_to_merge_series["ccd_id_merged"]

        ccds_to_merge_dict[merged_ccd_id] = ccd_to_merge_series

    return ccds_to_merge_dict


def get_entries_names(entries_str):
    """Get list of entries from the CSV file under "entries_affected" column.

    Method will search for each 4-letter PDB accession code in the string provided.
    If string is "all", the entry list will be generated from another file (pending).

    Args:
        entries_str (str): String containing entries affected the CSV file, under the
                           column "entries_affected".

    Returns:
        entries_list (list): List of PDB accession codes for entries affected.

    """

    if entries_str == "all":
        #### PLACEHOLDER FOR ENTRY SEARCH #####
        entries_list = []

    else:
        entries = re.findall("\w{4}", entries_str)

        entries_list = []

        for entry_id in entries:
            entries_list.append(f"{entry_id}.cif")

    return entries_list


def run(ccds_to_merge_file_path, mapping_file_path, delete_temp_file=True):
    """Run merging script on the input files.

    Args:
        ccds_to_merge_file_path (str): Path to the CSV file containing informaton about
                                        CCDs to merge and entries affected.
        mapping_file_path (str): Path to CSV file containing mapping information between
                                 CCDs that need merging and the resulting new CCD.
        delete_temp_file (bool): Deletes temporary files if True.

    Returns:
        None

    """
    global cc_path, annot_pack_path

    ## Obtain env variables
    cI = ConfigInfo(getSiteId())
    cICommon = ConfigInfoAppCommon(getSiteId())
    annot_pack_path = cI.get("SITE_ANNOT_TOOLS_PATH")
    site_pack_path = cI.get("SITE_PACKAGES_PATH")
    pdb2glycan_path = f"{site_pack_path}/pdb2glycan/bin/PDB2Glycan"
    cc_path = cICommon.get_site_cc_cvs_path()
    prd_path = cICommon.get_site_prd_cvs_path()

    # Set env variables
    os.environ["RCSBROOT"] = annot_pack_path
    os.environ["COMP_PATH"] = cc_path
    os.environ["PRD_PATH"] = prd_path
    os.environ["PDB2GLYCAN"] = pdb2glycan_path

    # Open input files
    ccds_to_merge_dict = open_ccds_to_merge_file(ccds_to_merge_file_path)
    mapping_df_dict = open_mapping_file(mapping_file_path)

    # Processing entries defined in ccds_to_merge_dict
    for merged_ccd_id in ccds_to_merge_dict.keys():
        if merged_ccd_id not in mapping_df_dict.keys():
            print(
                f"- ERROR - No mapping information for merged CCD id {merged_ccd_id}. "
                f"{merged_ccd_id} missing from {mapping_file_path} "
            )

            continue

        mapping_df = mapping_df_dict[merged_ccd_id]

        ccds_to_merge_series = ccds_to_merge_dict[merged_ccd_id]

        entries_list = get_entries_names(ccds_to_merge_series["entries_affected"])

        for entry_file in entries_list:
            model_file_path = f"data/test_datasets/{entry_file}"
            run_merge_on_entry(
                model_file_path,
                mapping_df,
                ccds_to_merge_series,
                delete_temp_file=delete_temp_file,
            )


if __name__ == "__main__":
    run(
        "data/test_datasets/ccds_to_merge.csv",
        "data/test_datasets/merge_mapping.csv",
        delete_temp_file=True,
    )

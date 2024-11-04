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
import sys

# Local import
sys.path.append("../../../../")
from remediation.utils.ligand import get_ccd_path


def merge_columns(df, from_column, to_column):
    """Merge two columns with similar column name into one.

        name     name_X  -->   name
        _____    _____         _____
          Y        -             Y
          Y        -             Y
          -        N             N
          -        N             N

        Args:
    		df (Pandas dataframe): Links review dataframe

            from_column (str): Column name from where values will be taken.

            to_column (str): Column name to where values will be moved to.

        Returns:
            None
    """

    for index in df.index:

        series = df.iloc[index]

        from_value = series[from_column]
        to_value = series[to_column]

        if from_value != '' and to_value == '':

            df.at[index, to_column] = from_value


def open_mapping_file(file_path):
    """Open mapping CSV file.

    Args:
        file_path (str): Path to CSV file with mapping information.

    Returns:
        mapping_file_df (dataframe): Mapping file as pandas dataframe
    """

    # Open mapping file as dataframe
    mapping_file_df = pd.read_csv(file_path, dtype=str, keep_default_na=False)

    return mapping_file_df


def open_ccds_to_merge_file(file_path):
    """Open file with CCDs that need merging and the entries affected.

    Args:
        file_path (str): Path to CSV file with CCDs that need merging and entries
                         affected.

    Returns:
        ccd_to_merge_df (DataFrame): ccds to merge file as pandas dataframe.
    """

    # Open CSV file
    ccd_to_merge_df = pd.read_csv(file_path, dtype=str, keep_default_na=False)

    return ccd_to_merge_df


def find_links(ccd_to_merge_df, pdb_cif):
    """Finds links with CCDs that need merging.

        Function that looks in strct_conn category for links where CCDs need merging based
        on ccds_to_merge.csv file. To find links, struct_conn data as data frame is merged with
        ccd_to_merge_df, then, rows without information from ccd_to_merge_df are deleted.


        Args:
            ccd_to_merge_df (pd.DataFrame): Dataframe from ccds_to_merge.csv file.
            pdb_cif (mmCIF_handling instance): mmCIF_handling instance for model file.

        Returns:
            merged_df (pd.DataFrame): Dataframe with links found in the struct_conn that need merging,
                                      data from struct-conn was merged with information from
                                      ccd_to_merge_df.

    """

    # Get struct_conn info for covalent links
    struct_conn = pdb_cif.get_category_list_of_dictionaries("struct_conn")

    struct_conn_df = pd.DataFrame(struct_conn)

    covale_df = struct_conn_df[struct_conn_df['conn_type_id'] == 'covale']

    # clean up the ccd_to_merge_df
    ccd_to_merge_df =ccd_to_merge_df.drop('entries_affected', axis=1)
    ccd_to_merge_df = ccd_to_merge_df.drop('comments', axis=1)

    ### try merging using ccd-res and res-ccd options
    merged_df = pd.merge(covale_df, ccd_to_merge_df,
                         how='left',
                         left_on=["ptnr1_label_comp_id", "ptnr1_label_atom_id", "ptnr2_label_comp_id","ptnr2_label_atom_id" ],
                         right_on = ["ccd_id_to_merge", "link_atom_1", "ccd_id_to_merge_with", "link_atom_2"])

    merged_df = pd.merge(merged_df, ccd_to_merge_df,
                     how='left',
                     left_on=["ptnr1_label_comp_id", "ptnr1_label_atom_id", "ptnr2_label_comp_id",
                              "ptnr2_label_atom_id"],
                     right_on=["ccd_id_to_merge_with", "link_atom_2", "ccd_id_to_merge", "link_atom_1"])

    # Clean up the data frame
    merged_df = merged_df.fillna('')

    ccd_to_merge_columns_columns = ccd_to_merge_df.columns

    merged_columns = merged_df.columns

    # Move all data to a single column
    for target_column in ccd_to_merge_columns_columns:

        if target_column not in merged_columns:

            to_column = target_column + '_x'
            from_column = target_column + '_y'

            merge_columns(merged_df, from_column, to_column)

            # rename column to original value in ccd_to_merge_df
            merged_df.rename(columns={to_column:target_column}, inplace=True)

        else:

            to_column = target_column
            from_column = target_column + '_y'

            merge_columns(merged_df, from_column, to_column)

        merged_df = merged_df.drop(from_column, axis='columns')

    # Remove unwanted links

    mask = (merged_df['ccd_id_to_merge'] != '')

    merged_df = merged_df[mask]

    return merged_df


def get_mapping(mapping_file_df, link_series):
    """Open mapping CSV file.

    Args:
        mapping_file_df (DataFrame): Mapping file as pandas dataframe
        link_series (Series): struct_conn link series.


    Returns:
        mapping_df (dataframe): Mapping information for the ccd_id_merged.
    """

    merged_ccd = link_series['ccd_id_merged']

    mask = (mapping_file_df['merged_ccd_id'] == merged_ccd )

    mapping_df = mapping_file_df[mask]

    return mapping_df


def get_pdbx_match_header_dict(ccd_id, cICommon):
    """Get pdbx_match_header category dictionary for a specific CCD id.

    Args:
        ccd_id (str): Merged CCD ID
        cICommon : ConfigInfoAppCommon instance

    Returns:
        pdbx_match_header_dict (dict): pdbx_match_header category dictionary

    """

    CCD_path = get_ccd_path(ccd_id, cICommon)

    # basic pdbx_match_header category dictionary
    pdbx_match_header_dict = {
        "items": ["het_id", "prd_id", "comp_file"],
        "values": [[ccd_id, "?", CCD_path]],
    }

    return pdbx_match_header_dict


def get_atoms_info(link_series, pdb_cif):
    """Get atoms information that match residues in link.

    Function converts atom_site category to a dataframe and filtrates it to find atoms
    that belong to residues in the link_series. The function returns a dataframe,
    which may contain all models that matched the link_series (for NMR entries).

    Args:
        link_series (series): Struct_conn link series.
        pdb_cif (mmCIF_handling instance): mmCIF_handling instance for model file.

    Returns:
        atoms_df (DataFrame): DataFrame correspond to the atoms
                              in a link in the respective model.

    """

    # Get atom_site info as dataframe
    atom_site_list = pdb_cif.get_category_list_of_dictionaries("atom_site")
    atom_site_df = pd.DataFrame(atom_site_list)

    # Mask to find atoms in a link
    mask_res = (
        (atom_site_df["label_comp_id"] == link_series["ptnr1_label_comp_id"])
        & (atom_site_df["label_seq_id"] == link_series["ptnr1_label_seq_id"])
        & (atom_site_df["label_asym_id"] == link_series["ptnr1_label_asym_id"])
        & ((atom_site_df["label_alt_id"] == link_series["pdbx_ptnr1_label_alt_id"])|(atom_site_df["label_alt_id"] == ''))


    ) | (
        (atom_site_df["label_comp_id"] == link_series["ptnr2_label_comp_id"])
        & (atom_site_df["label_seq_id"] == link_series["ptnr2_label_seq_id"])
        & (atom_site_df["label_asym_id"] == link_series["ptnr2_label_asym_id"])
        & ((atom_site_df["label_alt_id"] == link_series["pdbx_ptnr2_label_alt_id"])|(atom_site_df["label_alt_id"] == ''))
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

    return atoms_df


def get_pdbx_match_mapping_dict(model_df, mapping_df):
    """Get pdbx_match_mapping category dictionary.

    Function uses atoms in model dataframe and mapping to new merged CCD to create the
    required dictionary for the category pdbx_match_mapping in the new merge CIF file.

    Args:
        model_df (pd.DataFrame): Data frame with atoms in a residue matching a link.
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


def get_mapping_dict_list(models_info_df, mapping_df):
    """Get list of pdbx_match_mapping category dictionaries found in the CIF model file.

    Args:
        models_info_df (DataFrame): Data frame with atoms in a residue matching a link.

        mapping_df (pd.DataFrame): Dataframe with mapping to merged CCD.

    Returns:
        pdbx_match_mapping_dict_list (list): list of pdbx_match_mapping dictionaries
        found in the CIF model.

    """
    # get pdbx_match_mapping dictionary
    pdbx_match_mapping_dict_list = []


    # get number of models in models_info_df

    model_num_list = models_info_df['pdbx_PDB_model_num'].unique()


    for model_num in model_num_list:

        mask = (models_info_df['pdbx_PDB_model_num'] == model_num)

        model_df = models_info_df[mask]

        pdbx_match_mapping_dict = get_pdbx_match_mapping_dict(model_df, mapping_df)

        if is_mapping_complete(pdbx_match_mapping_dict):


            pdbx_match_mapping_dict_list.append(pdbx_match_mapping_dict)


        else:
            return []

        return pdbx_match_mapping_dict_list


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


def get_temporary_merge_files(pdb_cif, links_to_merge, mapping_file_df, cICommon):
    """Produce temporary merge cif files.

    Args:

        pdb_cif (mmCIF_handling instance): mmCIF_handling instance for model file.
        links_to_merge (DataFrame): Dataframe with links found in the struct_conn that need merging,
                                    data from struct-conn was merged with information from
                                    ccd_to_merge_df.
        mapping_file_df (DataFrame): Mapping file as pandas dataframe
        cICommon: ConfigInfoAppCommon instance

    Returns:
        temp_file_list (list): List of temporary mapping files.
    """

    # Create temporary merge file

    pdbx_match_mapping_dict_list = []

    for index, link_series in links_to_merge.iterrows():

        models_info_df = get_atoms_info(link_series, pdb_cif)


        ### get mapping for the link series

        mask = (mapping_file_df['merged_ccd_id'] == link_series['ccd_id_merged'])

        mapping_df = mapping_file_df[mask]


        ### get get_pdbx_match_mapping_dict_list
        pdbx_match_mapping_dict_list += get_mapping_dict_list(models_info_df, mapping_df)

    ccd_merged = links_to_merge.iloc[0]["ccd_id_merged"]

    ## get pdbx_match_header category dictionary
    pdbx_match_header_dict = get_pdbx_match_header_dict(ccd_merged, cICommon)


    # Print temporary files
    count = 1

    temp_file_list = []

    if len(pdbx_match_mapping_dict_list) != 0:

        for pdbx_match_mapping_dict in pdbx_match_mapping_dict_list:

            temp_file_name = print_merge_cif(pdbx_match_mapping_dict,
                                             pdbx_match_header_dict,
                                             count)

            temp_file_list.append(temp_file_name)

            count += 1

    else:

        return []

    return temp_file_list


def run_merge_on_entry(depID, output_file_path, CCD_to_merge, mapping_file_path, ccds_to_merge_file_path):
    """Run merge script on entry.


    Args:
        depID (str): PDB entry depID.
        output_file_path (str): Path to where output files will be saved.
        CCD_to_merge (str): CCD ID that will be merged to a residue in an entry.
        mapping_file_path (str): Path to the mapping csv file.
        ccds_to_merge_file_path (str): Path to csv file with information of CCDs and
                                    residues that need merging.

    Returns:
        bool: True if script runs completely, otherwise False.

    """

    print(f'\n### {depID} - {CCD_to_merge}')

    ### Obtain env variables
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


    ### Get mapping file
    mapping_file_df = open_mapping_file(mapping_file_path)


    ### Get all possible CCD and residue combinations to merge based on CCD_to_merge

    ccd_to_merge_df = open_ccds_to_merge_file(ccds_to_merge_file_path)

    # Filter ccd_to_merge df to find only the one that contain ccd_to_merge
    mask = (ccd_to_merge_df['ccd_id_to_merge'] == CCD_to_merge)

    ccd_to_merge_df = ccd_to_merge_df[mask]


    ### Find links that need merging in cif file

    ## open CIF model file from archive

    pdb_cif = mmCIF_handling.mmcifHandling(depID=depID)

    latest_file_path = pdb_cif.get_latest_model()

    pdb_cif.set_input_mmcif(latest_file_path)

    pdb_cif.parse_mmcif()
    #
    # # ## From local path
    # #
    # pdb_cif = mmCIF_handling.mmcifHandling("")
    #
    # latest_file_path = depID
    #
    # pdb_cif.set_input_mmcif(depID)
    #
    # pdb_cif.parse_mmcif()

    ### Find links that need merging based on ccd_to_merge_df

    links_to_merge = find_links(ccd_to_merge_df, pdb_cif)

    ### Produce temporary files for merging

    temp_file_list = get_temporary_merge_files(pdb_cif, links_to_merge, mapping_file_df, cICommon)

    print('\nTemp files: ', temp_file_list)


    ### Run Merge Command

    # if no temporary files are produce, the merging is not run
    if not temp_file_list:

        return False

    # Prepare merging command line
    new_file_name = f"{output_file_path}/{depID}_new.cif"


    # Command to be run
    update_entry_cmd = (
        f"{annot_pack_path}/bin/UpdateEntry -input {latest_file_path} -output {new_file_name}"
    )

    for temp_file in temp_file_list:

        update_entry_cmd += f" -mapping {temp_file}"

    update_entry_cmd += " -merge_polymer_residue -log log5 >& log6"

    # Run command
    os.system(update_entry_cmd)

    # Remove temporary file
    for temp_file in temp_file_list:

        os.remove(temp_file)

    return True


### Archive test

if __name__ == "__main__":

    run_merge_on_entry('D_1292102561',
                       '/nfs/public/services/onedep_gpfs/homes/cristian/PTM/py-remediation/remediation/projects/ptm/fix_entries/test_datasets',
                       'H2S',
                       "test_datasets/merge_mapping_TEST.csv",
                       "test_datasets/ccds_to_merge.csv")


### Local test: uncomment lines 671 to 677 and comment lines 661 to 667

# if __name__ == "__main__":
#
#     output_file_path = '/nfs/public/services/onedep_gpfs/homes/cristian/PTM/py-remediation/remediation/projects/ptm/fix_entries/test_datasets'
#     open_mapping_file_path = "test_datasets/merge_mapping_TEST.csv"
#     ccds_to_merge_file_path = "test_datasets/ccds_to_merge.csv"
#
#
#     run_merge_on_entry('test_datasets/1xda.cif', output_file_path, 'MYR',
#                         open_mapping_file_path, ccds_to_merge_file_path)
#
#
#
#     run_merge_on_entry('test_datasets/3hyv.cif',  output_file_path, 'H2S',
#                        open_mapping_file_path, ccds_to_merge_file_path)
#
#
#     run_merge_on_entry('test_datasets/6rtp.cif',  output_file_path, 'H2S',
#                        open_mapping_file_path, ccds_to_merge_file_path)
#







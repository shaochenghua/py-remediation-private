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
    - Store all IDs required to create split_arg_str
        - There can be multiple instances so put into a list
- Run the SplitPolymer command which should be added in the utils/ann_pack.py
    - This should be called remove_ccd_from_polymer
    - it should run the following command:
    {annot_pack_path}/bin/SplitPolymer -input {input_pdb} -output {output_pdb} -split {split_arg_str}}
        - If there are multiple CCDs to remove, add multiple -split args

Structure of split_arg_str:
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

- We need to make sure that the code here can easily be run by other scripts.
     - This is because it might be useful for other remediations

- At the end of the merging, run other annotation pack tools including:
    - struct_conn generation
    - solvent update
    - distant solvent update
    - na features calculation (likely not needed as it's not affecting nucleic acids)
    - secondary structure calculation
- Information for how to run all of these can be found here:
    -https://rcsbpdb.atlassian.net/wiki/spaces/wwpdbproject/pages/2322628643/Running+Annotation+Processes+From+Command+Line

"""
import sys
import pandas as pd
from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
import os



# Local import
sys.path.append("../../../../")
from remediation.utils.ligand import read_ccd


def find_CCD_struct_conn(cif, CCD_id):
    """Finds struct_conn record for CCD_id.

   Args:
       cif (mmCIF_handling.mmcifHandling): CIF object to be updated.
       CCD_id (str): CCD used to find link records.

   Returns:
       links_df (Pandas dataframe): Dataframe containing struct_conn records where CCD_id is found.
   """

    # struct_conn category
    cat = cif.get_category_list_of_dictionaries('struct_conn')

    # List of dictionaries for each link information
    link_dict_list = []

    for link in cat:

        if CCD_id == link['ptnr1_label_comp_id']: # Conditions find where CCD is ptnr1 or ptnr2

            link_dict = {'lig_label_comp_id': link['ptnr1_label_comp_id'], # {lig_label_comp_id}
                         'lig_label_asym_id': link['ptnr1_label_asym_id'],
                         'lig_label_seq_id': link['ptnr1_label_seq_id'],
                         'lig_PDB_ins_code': link['pdbx_ptnr1_PDB_ins_code'],#{pdbx_lig_PDB_ins_code}
                         'lig_auth_seq_id': link['ptnr1_auth_seq_id'], #{lig_auth_seq_id}
                         'lig_auth_asym_id': link['ptnr1_auth_asym_id'],  #{lig_auth_asym_id}

                         'poly_label_comp_id': link['ptnr2_label_comp_id'],
                         'poly_label_asym_id': link['ptnr2_label_asym_id'],
                         'poly_label_seq_id': link['ptnr2_label_seq_id'],
                         'poly_auth_seq_id': link['ptnr2_auth_seq_id'],
                         'poly_auth_asym_id': link['ptnr2_auth_asym_id'], # {poly_auth_asym_id}

                         'id': link['id']}

            link_dict_list.append(link_dict)

        elif CCD_id == link['ptnr2_label_comp_id']:

            link_dict = {'poly_label_comp_id': link['ptnr1_label_comp_id'],
                         'poly_label_asym_id': link['ptnr1_label_asym_id'],
                         'poly_label_seq_id': link['ptnr1_label_seq_id'],
                         'poly_auth_seq_id': link['ptnr1_auth_seq_id'],
                         'poly_auth_asym_id': link['ptnr1_auth_asym_id'], # {poly_auth_asym_id}

                         'lig_label_comp_id': link['ptnr2_label_comp_id'], # {lig_label_comp_id}
                         'lig_label_asym_id': link['ptnr2_label_asym_id'],
                         'lig_label_seq_id': link['ptnr2_label_seq_id'],
                         'lig_PDB_ins_code': link['pdbx_ptnr2_PDB_ins_code'],#{pdbx_lig_PDB_ins_code}
                         'lig_auth_seq_id': link['ptnr2_auth_seq_id'], #{lig_auth_seq_id}
                         'lig_auth_asym_id': link['ptnr2_auth_asym_id'], #{lig_auth_asym_id}}

                         'id': link['id']}

            link_dict_list.append(link_dict)

    if len(link_dict_list) == 0:  # Rise error if no links found

        print('ERROR - CCD not found in struct_conn category.\n')

    # Convert to dataframe
    links_df = pd.DataFrame(link_dict_list)

    return links_df


def check_both_poly(cif, link_series):
    """Check whether CCDs in link belong to the same polymer.

    Method uses label_asym_id from polymer CCD to find the respective entity_id using information from
    categories entity_poly and struct_asym. Returns True if both CCDs in the link share the same
    label_asym_id and the respective chain is a polymer sequence.

   Args:
       cif (mmCIF_handling.mmcifHandling): CIF object to be updated.
       link_series (Pandas series): Series containing link information.

   Returns:
       Tuple: Returns tuple with values (bool, str) where bool is True if both CCDs in a link are both in the same polymer sequence.
              String contains log information when bool is false.
   """

    # Get entity_poly and struct_asym categories
    entity_poly = cif.get_category_list_of_dictionaries('entity_poly')
    struct_asym = cif.get_category_list_of_dictionaries('struct_asym')

    # Convert to dataframes
    entity_poly_df = pd.DataFrame(entity_poly)
    struct_asym_df = pd.DataFrame(struct_asym)

    # Merge both dataframes using entity_id
    merged_df = pd.merge(entity_poly_df, struct_asym_df,
                         how='left',
                         left_on=['entity_id'],
                         right_on=['entity_id'])

    # Filter using label_asym_id from polymer CCD
    mask = (merged_df['id'] == link_series['poly_label_asym_id'])

    masked_df = merged_df[mask]

    # Check if entity is a polymer sequence
    is_poly = masked_df.iloc[0]['type'] in ('polypeptide(L)', 'polypeptide(d)', 'peptide nucleic acid')

    # Check if both CCDs in the link have the same label_asym_id
    same_asym_id = link_series['poly_label_asym_id'] == link_series['lig_label_asym_id']


    if  is_poly and same_asym_id:

        return True, ''

    else:

        return False, ' - Link CCDs not in the asym_id or not in polymer'


def check_ccds_position(cif, link_series):
    """Check whether CCDs are located at either end of the sequence.

    Args:
        cif (mmCIF_handling.mmcifHandling): CIF object to be updated.
        link_series (Pandas series): Series containing link information.

    Returns:
        Tuple: Returns tuple with values (bool, str1, str2). Bool is True if both CCDs are consecutive and located at either terminal end.
              String 1 indicates where CCDs are located ('C-terminal' or 'N-terminal').
              String 2 contains log information when bool is false.
    """

    # Get pdbx_poly_seq_scheme and struct_asym categories
    struct_asym = cif.get_category_list_of_dictionaries('struct_asym')
    poly_seq_scheme = cif.get_category_list_of_dictionaries('pdbx_poly_seq_scheme')

    # Transform to dataframes
    struct_asym_df = pd.DataFrame(struct_asym)
    poly_seq_scheme_df = pd.DataFrame(poly_seq_scheme)

    # Filter struct_asym to get entity_id using chain_id
    mask = (struct_asym_df['id'] == link_series['poly_label_asym_id'])

    struct_asym_df = struct_asym_df[mask]

    # Get entity_id for label_asym_id
    poly_entity = struct_asym_df.iloc[0]['entity_id']


    # Filter poly_seq_scheme by entity_id, label_asym_id and rows with some value in auth_seq_num
    mask_entity = ((poly_seq_scheme_df['entity_id'] == poly_entity) &
                   (poly_seq_scheme_df['asym_id'] == link_series['poly_label_asym_id']) &
                   (poly_seq_scheme_df['auth_seq_num'] != ''))

    poly_seq_scheme_df = poly_seq_scheme_df[mask_entity]

    # get polymer sequence start and end.
    entity_start = poly_seq_scheme_df.iloc[0]['seq_id']
    entity_end = poly_seq_scheme_df.iloc[-1]['seq_id']


    # Difference between CCDs label_seq_id.
    ccds_diff =  int(link_series['lig_label_seq_id']) - int(link_series['poly_label_seq_id'])

    # Check if CCDs are consequetive and if located at either end.
    if ccds_diff == -1 and link_series['lig_label_seq_id'] == entity_start:

        return True, 'N-terminal', ''

    elif ccds_diff == 1 and link_series['lig_label_seq_id'] == entity_end:

        return True, 'C-terminal', ''

    else:

        return False, '', ' - Link CCDs not in N-terminal or C-terminal end'


def get_split_arg_str(links_to_process):
    """Get split_arg_str for split command

    Method uses information from links to create a split_arg_str
    used for the split command.

    Args:
       links_to_process (list): List of pandas series containing information for each link that needs processing.

   Returns:
       split_arg_str (str): split_arg_str used to complete the split command.
   """

    split_arg_str = ''

    for link, lig_position in links_to_process:

        if lig_position == 'N-terminal':

            split_arg_str += ' -split {}:{}_{}_{}_{}'.format(link['lig_auth_asym_id'],
                                                    link['lig_label_comp_id'], link['lig_label_seq_id'], #Y Lig
                                                    link['poly_label_comp_id'], link['poly_label_seq_id'],)# Z poly


        elif lig_position == 'C-terminal':

            split_arg_str += ' -split {}:{}_{}_{}_{}'.format(link['lig_auth_asym_id'],
                                                    link['poly_label_comp_id'], link['poly_label_seq_id'], #Y, poly
                                                    link['lig_label_comp_id'], link['lig_label_seq_id'],) # Z ligand

    return split_arg_str


def remove_ccd_from_polymer(PDB_path, CCD_id):
    """Remove CCD_id from polymer sequence.

    Main function that runs splitting command for a given entry

    Args:
       PDB_path (str): Path to model CIF file.
       CCD_id (str): CCD id for residue that needs to be removed from polymer sequence.

   Returns:
       None
   """

    print(f'\nProcessing entry {PDB_path}')

    #Open cif file
    cif = read_ccd(PDB_path)

    # Get links containing CCD_id
    links_df = find_CCD_struct_conn(cif, CCD_id)

    # Stop if no links found
    if len(links_df) == 0:

        return

    # check all links found
    links_to_process = []

    for _, row in links_df.iterrows():

        error_log = ''

        # Check if CCDs in link are in the same polymer sequence
        check1, log1 = check_both_poly(cif, row)

        error_log += log1


        # Check if CCDs at either end of polymer sequence
        check2, lig_position, log2 = check_ccds_position(cif, row)

        error_log += log2

        # Overall check

        id = row['id']

        if check1 and check2:

            links_to_process.append((row, lig_position))

            print(f'struct_conn id {id} - OK')

        else:

            print(f'struct_conn id {id} - ERROR{error_log}')

    # Get split_arg_str for all links found
    split_arg_str = get_split_arg_str(links_to_process)

    # Obtain env variables
    cI = ConfigInfo(getSiteId())
    cICommon = ConfigInfoAppCommon(getSiteId())
    annot_pack_path = cI.get("SITE_ANNOT_TOOLS_PATH")
    cc_path = cICommon.get_site_cc_cvs_path()

    # Set env variables
    os.environ["RCSBROOT"] = annot_pack_path
    os.environ["COMP_PATH"] = cc_path

    # Cif file output name
    output_name = f'{PDB_path[:-4]}_V2.cif'

    # split command
    command = f'{annot_pack_path}/bin/SplitPolymer -input {PDB_path} -output {output_name}{split_arg_str}'

    # Run command
    os.system(command)


if __name__ == "__main__":
    # N-terminal
    remove_ccd_from_polymer('entries_to_split/5L3F.cif', '6FH')
    remove_ccd_from_polymer('entries_to_split/5LMY.cif', 'MYR')
    remove_ccd_from_polymer('entries_to_split/6RQS.cif', 'BTN') # Not modeled
    remove_ccd_from_polymer('entries_to_split/3D2Y.cif', 'AH0')

    # C-terminal
    remove_ccd_from_polymer('entries_to_split/1A07.cif', 'DIP')
    remove_ccd_from_polymer('entries_to_split/5MBW.cif', 'CLR') #Not modeled
    remove_ccd_from_polymer('entries_to_split/6WO2.cif', 'U67')


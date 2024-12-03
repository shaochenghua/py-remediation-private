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
    - Store all IDs required to create group_arg_str (DONE)
        - There can be multiple instances so put into a list

- Run the MergePolymer command which should be in the utils/ann_pack.py
    - This should be called add_ccd_to_polymer
    - it should run the following command:
    {annot_pack_path}/bin/MergePolymer -input {input_pdb} -output {output_pdb} -group {group_arg_str}}
        - If there are multiple CCDs to add, add multiple -split args

Structure of group_arg_str:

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
1BHQ - ACE - N-terminal - ACE needs to be added to both chains (N-terminal)
4TKY - NH2 - C-terminal - NH2 needs to be added to entity 2 (C-terminal)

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


def check_lig_non_poly(cif, link_series):
    """Check whether ligand CCD is not part of the polymer sequence.

   Args:
       cif (mmCIF_handling.mmcifHandling): CIF object to be updated.
       link_series (Pandas series): Series containing link information.

   Returns:
       Tuple: Returns tuple with values (bool, str) where bool is True if ligand CCDs is a non polymer.
              String contains log information when bool is false.
   """

    # Get pdbx_nonpoly_scheme and pdbx_entity_nonpoly categories
    non_poly = cif.get_category_list_of_dictionaries('pdbx_nonpoly_scheme')
    entity_nonpoly = cif.get_category_list_of_dictionaries('pdbx_entity_nonpoly')

    # Convert to dataframe
    non_poly_df = pd.DataFrame(non_poly)
    entity_nonpoly_df = pd.DataFrame(entity_nonpoly)

    # Filter using CCD label_comp_id, label_asym_id and auth_seq_id
    mask = ((non_poly_df['mon_id'] == link_series['lig_label_comp_id']) &
            (non_poly_df['asym_id'] == link_series['lig_label_asym_id']) &
            (non_poly_df['pdb_seq_num'] == link_series['lig_auth_seq_id']) )

    # Filtered non_poly_df
    non_poly_df = non_poly_df[mask]

    #Get entities in pdbx_entity_nonpoly
    entities = entity_nonpoly_df['entity_id'].tolist()

    # Get ligand CCD entity_id
    lig_entity = non_poly_df.iloc[0]['entity_id']

    # Check whether lig_entity found in the non_polymer entity list
    if lig_entity in entities:

        return True, ''

    else:

        return False, ' - Ligand CCD not in pdbx_entity_nonpoly'


def check_entity_poly(cif, link_series):
    """Check whether polymer CCD is part of the polymer sequence.

   Args:
       cif (mmCIF_handling.mmcifHandling): CIF object to be updated.
       link_series (Pandas series): Series containing link information.

   Returns:
       Tuple: Returns tuple with values (bool, str) where bool is True if polymer CCDs is part of a polymer.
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
    if masked_df.iloc[0]['type'] in ('polypeptide(L)', 'polypeptide(d)', 'peptide nucleic acid'):

        return True, ''

    else:

        return False, ' - Polymer CCD not par of polymer sequence'


def check_lig_position(cif, link_series, target_flag):
    """Check whether ligand CCDs is located at the specified end of the sequence.

    Args:
        cif (mmCIF_handling.mmcifHandling): CIF object to be updated.
        link_series (Pandas series): Series containing link information.
        target_flag (str): String indicating where ligand CCD will be added ('C-terminal' or 'N-terminal')

    Returns:
        Tuple: Returns tuple with values (bool, str) where bool is True if ligand CCD is located at the target_flag.
               String contains log information when bool is false.
    """

    # Get pdbx_poly_seq_scheme and struct_asym categories

    poly_seq_scheme = cif.get_category_list_of_dictionaries('pdbx_poly_seq_scheme')
    struct_asym = cif.get_category_list_of_dictionaries('struct_asym')

    # Transform to dataframes
    struct_asym_df = pd.DataFrame(struct_asym)
    poly_seq_scheme_df = pd.DataFrame(poly_seq_scheme)

    # Filter struct_asym to get polymer entity_id using chain_id
    mask = (struct_asym_df['id'] == link_series['poly_label_asym_id'])

    struct_asym_df = struct_asym_df[mask]

    # Get polymer entity_id
    poly_entity = struct_asym_df.iloc[0]['entity_id']

    # Filter poly_seq_scheme by entity_id, label_asym_id and rows with some value in auth_seq_num
    mask_entity = ((poly_seq_scheme_df['entity_id'] == poly_entity) &
                   (poly_seq_scheme_df['asym_id'] == link_series['poly_label_asym_id']) &
                   (poly_seq_scheme_df['auth_seq_num'] != ''))

    poly_seq_scheme_df = poly_seq_scheme_df[mask_entity]

    # get polymer sequence start and end.
    entity_start = poly_seq_scheme_df.iloc[0]['seq_id']
    entity_end = poly_seq_scheme_df.iloc[-1]['seq_id']

    # Check whether target_flag matches to the polymer label_seq_id
    if target_flag == 'N-terminal' and  entity_start == link_series['poly_label_seq_id']:

        return True, ''

    elif target_flag == 'C-terminal' and  entity_end == link_series['poly_label_seq_id']:

        return True, ''

    else:
        return False, f' - Ligand CCD not located at {target_flag}'


def get_group_arg_str(links_to_process, target_flag):
    """Get group_arg_str for merge command

      Method uses information from links to create a group_arg_str
      used for the merge command.

      Args:
         links_to_process (list): List of pandas series containing information for each link that needs processing.
         target_flag (str): String indicating where ligand CCD will be added ('C-terminal' or 'N-terminal')

     Returns:
         group_arg_str (str): group_arg_str used to complete the merge command.
     """

    group_arg_str = ''

    for link in links_to_process:

        if target_flag == 'N-terminal':

            group_arg_str += ' -group {}_{}_{}_{},{}'.format(link['lig_auth_asym_id'], link['lig_label_comp_id'],
                                                    link['lig_auth_seq_id'], link['lig_PDB_ins_code'],
                                                    link['poly_auth_asym_id'],)


        elif target_flag == 'C-terminal':

            group_arg_str += ' -group {},{}_{}_{}_{}'.format(link['poly_auth_asym_id'], link['lig_auth_asym_id'],
                                                    link['lig_label_comp_id'], link['lig_auth_seq_id'],
                                                    link['lig_PDB_ins_code'],)

    return group_arg_str


def add_ccd_to_polymer(PDB_path, CCD_id, target_flag):
    """Add CCD_id to polymer sequence.

    Main function that runs merge command for a given entry

    Args:
       PDB_path (str): Path to model CIF file.
       CCD_id (str): CCD id for residue that needs to be merged to polymer sequence.
       target_flag (str): String indicating where ligand CCD will be added ('C-terminal' or 'N-terminal')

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

        # check 1: ligand CCD in non_poly
        check1, log1 = check_lig_non_poly(cif, row)
        error_log += log1

        # check 2: Other CCD belongs to polymer chain
        check2, log2 = check_entity_poly(cif, row)
        error_log += log2

        # Check 3: Check that polymer CCD on the correct position
        check3, log3 = check_lig_position(cif, row, target_flag)
        error_log += log3

        id = row['id']

        if check1 and check2 and check3:

            links_to_process.append(row)
            print(f'struct_conn id {id} - OK')

        else:

            print(f'struct_conn id {id} - ERROR{error_log}')

    # Stop processing if no correct links found
    if len(links_to_process) == 0:

        return

    # Get group_arg_str for all links found
    group_arg_str = get_group_arg_str(links_to_process, target_flag)

    ### Obtain env variables
    cI = ConfigInfo(getSiteId())
    cICommon = ConfigInfoAppCommon(getSiteId())

    annot_pack_path = cI.get("SITE_ANNOT_TOOLS_PATH")
    cc_path = cICommon.get_site_cc_cvs_path()

    # Set env variables
    os.environ["RCSBROOT"] = annot_pack_path
    os.environ["COMP_PATH"] = cc_path

    # Cif file output name
    output_name = f'{PDB_path[:-4]}_V2.cif'

    # get merge command
    command = f'{annot_pack_path}/bin/MergePolymer -input {PDB_path} -output {output_name}{group_arg_str}'

    os.system(command)



if __name__ == "__main__":
    add_ccd_to_polymer('entries_to_add/1HMD.cif', 'ACE', 'C-terminal')
    add_ccd_to_polymer('entries_to_add/6YX0.cif', 'PWQ', 'N-terminal')
    add_ccd_to_polymer('entries_to_add/6XTM.cif', 'SOA', 'N-terminal')

    add_ccd_to_polymer('entries_to_add/1KOB.cif', 'VAL', 'C-terminal')
    add_ccd_to_polymer('entries_to_add/5KHY.cif', 'ETA', 'C-terminal')
    add_ccd_to_polymer('entries_to_add/6FI4.cif', '60H', 'C-terminal')




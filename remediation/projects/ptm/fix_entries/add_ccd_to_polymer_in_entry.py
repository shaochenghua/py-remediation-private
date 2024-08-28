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
    - Check that the CCD to add is a non-polymer
    - Check that the chain it is being added to is described as 'polypeptide(d)',
      'peptide nucleic acid' or 'polypeptide(l)' in _entity_poly
    - Check that polymer CCD it is linked to in the struct_conn is on the correct
      terminus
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
    - Store all IDs required to create group_arg_str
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

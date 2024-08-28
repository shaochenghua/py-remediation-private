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
    - Check that both CCDs are in the same polypeptide asym id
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

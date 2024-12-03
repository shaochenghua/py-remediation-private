New CCDs Creation for PTM remediation
-------------------------------------

### Background

New CCDs needed to be created for the PTM remediation to describe:

1. The new chemical groups created when incorrectly handled protein modifications are
split or merged

2. PTMs that did not exist in the PDB archive before the PTM remediation but are 
described in UniProt and are likely to enter the PDB archive in the future

### Performing new CCD creation and release

The majority of the process for creating the CCDs was done locally using ACEDRG based on 
SMILES strings. The script for performing this is in the ptm_analysis repo at PDBe. The 
output CCDs of this have been copied to data/template_ccds.

Once ACEDRG was used to create a template CCD, the output files were copied here to run
the automated and manual annotation of the CCD, in the following steps:

1. Run LigMod automated annotation using "chem-comp-annotate-comp"
2. Manually add leaving atoms, backbone atom items and atom renaming
3. Update synonyms and reformat audit category with `add_synonyms_and_reformat_audit.py`

Once this was performed, the CCDs were dict checked, copied to cvs repository and 
committed in the steps:

1. `python dict_check_new_ccds.py`
2. `python copy_to_cvs.py`
3. `python commit_new_ccds_to_cvs.py --list_file test_commit_list.txt`
4. `python commit_new_ccds_to_cvs.py --list_file all_new_ccd_files.txt`

Step 3 was performed to test that the CVS commit worked before attempting to commit all 
the CCDs


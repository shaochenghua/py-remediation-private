PTM CCD remediation - Adding PCM data
-------------------------------------

### Background

This will be performed once some of the entries containing PCM data have already been 
released. 

This process performs the following:
- The CCD will have their names and parent data updated

All of this will be performed by PDBe, the other sites need to take no action.

The CCDs are written locally first and then will be copied over to the local CVS
before being committed to the remote CVS.

### INCOMPLETE ISSUES THAT NEED FIXING BEFORE REMEDIATION IS PERFORMED

The obsolete script first needs to check if the CCD is used in any entries
- If it is, then it needs to produce a warning during the run
- It should ideally also check if there are any PRDs that contain the CCD
- This functionality should be then carefully tested

The obsolete script needs to be moved so that it is a separate stage (stage 6)
- This is because it can only be run once the entries have been updated
- If it is run before this it will flag many entries that contain the CCDs but are about
  to be remediated

rename the script update_ccd_to_obsolete.py to update_ccds_to_obsolete.py

Does the update_parent_three_letter_code need to check if it was updated in the same
way as it is done for the one letter code

Some of the code needs refactoring and better commenting
  - There is a lot of code duplication and some code could be abstracted
    - E.g. audit writing could be abstracted

  - Copy over all the most recent input datasets to `data/input_datasets`
    - This will ensure that the data is correct and up-to-date

### Testing

Scripts not systematically tested:
- add_updated_ccds_to_cvs.py
- commit_ccds_to_cvs.py
- run_pt2.sh
- run_pt3.sh
- run_pt4.sh
- Do one test of the whole process and read all check logs

Scripts where testing complete:
- update_parent_three_letter_code.py
- update_parent_one_letter_code.py
- update_ccd_names_and_synonyms.py
- run_checks.py
- run_pt1.sh
- create_lists_to_cvs_commit.py
- create_template_output_summary.py
- copy_ccds_affected_to_local.py
- update_ccd_to_obsolete.py (except check if CCD is found in any entries/PRDs)

### Performing rollout

1. Make local copy of whole CCD CVS repos
- Run this as user w3_pdb05
- change directory into homes/mbage/backups/
- set CVSROOT:
`export CVSROOT=":pserver:USER:PASS@rcsb-cvs-1.rutgers.edu:/cvs-ligands"`
- checkout ccd CVS:
`cvs co ligand-dict-v3`

2. Make sure that the directory 'data/updated_ccd_files' is empty

3. Change to directory containing remediation scripts:

`cd ../py_remediation/remediation/projects/ptm/update_ccds_names_and_parents`

3. Add PTM data to CCDs and create lists of CVS files to commit:

`bash run_pt1.sh`

Carefully check the data printed to terminal and make sure there are no errors and
warnings

4. Check the logs of the dict checks for CCDs

5. Copy updated CCDs to local CVS:

`bash run_pt2.sh`

6. Check the updated CCDs and PRDs are in local CVS

7. Test run of CVS commit on small number of CCDs

`bash run_pt3.sh`

8. Checkout one CCD from remote CVS to test if commit successful (in home dir):
- checkout the 3 ccds:
`cvs co ligand-dict-v3/6/6CV/6CV.cif`
`cvs co ligand-dict-v3/E/EO2/EO2.cif`
`cvs co ligand-dict-v3/3/30F/30F.cif`

9. Commit updated CCDs to remote CVS:

`bash run_pt4.sh`

10. Check log files of commit to CVS

11. Checkout one CCD from remote CVS to test if commit successful (in home dir):
- checkout 2 ccds:
`cvs co ligand-dict-v3/0/0CS/0CS.cif`
`cvs co ligand-dict-v3/Y/YPZ/YPZ.cif`

12. Copy whole of `data/` directory into home directory as a record of the remediation
- Call it `ptm_remediation_rollouts/update_ccds_names_and_parents`

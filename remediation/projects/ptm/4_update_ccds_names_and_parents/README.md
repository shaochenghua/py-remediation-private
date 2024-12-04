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

The obsolete process is written but has not been added to the bash scripts

The following files have not been carefully tested yet:
- add_updated_ccds_to_cvs.py
- commit_ccds_to_cvs.py
- copy_ccds_affected_to_local.py
- create_lists_to_cvs_commit.py
- create_template_output_summary.py
- README.md
- run_checks.py
- run_pt1.sh
- run_pt2.sh
- run_pt3.sh
- run_pt4.sh
- update_ccd_names_and_synonyms.py
- update_parent_one_letter_code.py
- update_parent_three_letter_code.py
- update_ccd_to_obsolete.py

For some reason some of the scripts run but not correctly produce output
  - E.g. the naming script.
  - It might be that this is because the later scripts are overwriting the output

copy_ccds_affected_to_local needs to be modified to also include CCDs to obsolete



The obsolete code needs to log the data in the output summary CSV file

- Some of the code needs refactoring and better commenting
  - There is a lot of code duplication and some code could be abstracted
    - E.g. audit writing could be abstracted

- Copy over all the most recent input datasets to `data/input_datasets`
  - This will ensure that the data is correct and up-to-date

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

4. Check the logs of the dict and chemrefui checks for CCDs

5. Copy updated CCDs to local CVS:

`bash run_pt2.sh`

6. Check peptide CCDs and PRDs are in local CVS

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

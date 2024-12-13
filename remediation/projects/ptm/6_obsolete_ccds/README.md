PTM CCD remediation - Obsoleting CCDs
-------------------------------------

### Background

This will be performed once all the entries have been fixed and re-released.

This process performs the following:
- The CCDs that are no longer used in the archive will have their status set to:
  - OBS for REL CCDs
  - REF_ONLY for HOLD CCDs

All of this will be performed by PDBe, the other sites need to take no action.

The CCDs are written locally first and then will be copied over to the local CVS
before being committed to the remote CVS.

### OUTSTANDING ISSUES TO FIX

- The obsolete script first needs to check if the CCD is used in any entries
  - If it is, then it needs to produce a warning during the run
  - It should ideally also check if there are any PRDs that contain the CCD
  - This functionality should be then carefully tested
  - (This is being implemented by Cristian)


- Just before the remediation, copy over all the most recent input datasets from the 
`ptm_analysis` repo to `data/input_datasets`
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
- update_ccd_to_obsolete.py (except check if CCD is found in any entries/PRDs)
- run_pt1.sh
- create_lists_to_cvs_commit.py
- create_template_output_summary.py
- run_checks.py

### Performing rollout

1. Make local copy of whole CCD CVS repos
- Run this as user w3_pdb05
- change directory into homes/mbage/backups/
- set CVSROOT:

`export CVSROOT=":pserver:USER:PASS@rcsb-cvs-1.rutgers.edu:/cvs-ligands"`
- checkout ccd CVS:

`cvs co ligand-dict-v3`

2. Make sure that the directory `data/updated_ccd_files` is empty
3. Change to directory containing remediation scripts:

`cd ../py_remediation/remediation/projects/ptm/obsolete_ccds`

4. Update the CCDs locally and create lists of CVS files to commit:

`bash run_pt1.sh`

- Carefully check the data printed to terminal and make sure there are no errors and
warnings

5. Check the logs of the dict checks for CCDs
6. Copy updated CCDs to local CVS:

`bash run_pt2.sh`

7. Check the updated CCDs are in local CVS

8. Test run of CVS commit on small number of CCDs

`bash run_pt3.sh`

9. Checkout one CCD from remote CVS to test if commit successful (in home dir):
- checkout the 3 ccds:

`cvs co ligand-dict-v3/6/6CV/6CV.cif`

`cvs co ligand-dict-v3/WV/A1LWV/A1LWV.cif`

`cvs co ligand-dict-v3/K/KLF/KLF.cif`


10. Commit updated CCDs to remote CVS:

`bash run_pt4.sh`

11. Check log files of commit to CVS

12. Checkout one CCD from remote CVS to test if commit successful (in home dir):
- checkout 2 ccds:

`cvs co ligand-dict-v3/3/3AH/3AH.cif`

`cvs co ligand-dict-v3/D/DYS/DYS.cif`

13. Copy whole of `data/` directory into home directory as a record of the remediation
- Call it `ptm_remediation_rollouts/obsolete_ccds`

PTM CCD remediation - Adding PCM data
-------------------------------------

### Background

This remediation will be performed before any changes to the entry files. The PCM data 
will be copied to the CCD files. 

This process performs the following:
- The CCD will be updated with the new PCM data categories added

All of this will be performed by PDBe, the other sites need to take no action.

The CCDs are written locally first and then will be copied over to the local CVS
before being committed to the remote CVS.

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

`cd ../py_remediation/remediation/projects/ptm/update_ccds_add_pcm_data`

4. Add PTM data to CCDs and create lists of CVS files to commit:

`bash run_pt1.sh`

5. Check the logs of the dict and chemrefui checks for CCDs

6. Copy updated CCDs to local CVS:

`bash run_pt2.sh`

7. Check that the updated CCDs are in local CVS

8. Test run of CVS commit on small number of CCDs

`bash run_pt3.sh`

9. Checkout one CCD from remote CVS to test if commit successful (in home dir):
- checkout the 3 ccds:
`cvs co ligand-dict-v3/0/004/004.cif`
`cvs co ligand-dict-v3/2/2KT/2KT.cif`
`cvs co ligand-dict-v3/P/PLM/PLM.cif`

10. Commit updated CCDs to remote CVS:

`bash run_pt4.sh`

11. Check log files of commit to CVS

12. Checkout one CCD from remote CVS to test if commit successful (in home dir):
- checkout 2 ccds:
`cvs co ligand-dict-v3/S/SEP/SEP.cif`
`cvs co ligand-dict-v3/M/MYR/MYR.cif`

13. Copy whole of `data/` directory into home directory as a record of the remediation
- Call it `ptm_remediation_rollouts/update_ccds_add_pcm_data`

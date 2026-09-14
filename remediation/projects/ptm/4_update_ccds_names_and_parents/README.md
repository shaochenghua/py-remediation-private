PTM CCD remediation - Updating CCD chemical names and parents
-------------------------------------------------------------

### Background

This will be performed once the entries containing PCMs but requiring no fixes are 
re-released. It must be performed before the entries requiring PCM fixes are 
remediated.

This process performs the following:
- The CCD will have their names and parent data updated

All of this will be performed by PDBe, the other sites need to take no action.

The CCDs are written locally first and then will be copied over to the local CVS
before being committed to the remote CVS.

### OUTSTANDING ISSUES TO FIX

- Parent 3-letter and 1-letter updates now skip a CCD when CSV "old" does not
  match the current CIF, and append `data/output_summaries/parent_update_mismatches.csv`.

- Just before the remediation, copy over all the most recent input datasets from the 
`ptm_analysis` repo to `data/input_datasets`
  - This will ensure that the data is correct and up-to-date

### Audit fields

The three CCD update scripts write `pdbx_chem_comp_audit` from CLI flags (defaults
remain MGB / PDBE / PTM remediation):

```
python update_parent_one_letter_code.py --annotator DH --processing-site PDBE --details "PTM remediation: parent 1-letter codes"
python update_parent_three_letter_code.py --annotator DH --processing-site PDBE --details "PTM remediation: parent 3-letter codes"
python update_ccd_names_and_synonyms.py --annotator DH --processing-site PDBE --details "PTM remediation: names and synonyms"
```

Or pass the same values through `run_pt1.sh`:

```
ANNOTATOR=DH PROCESSING_SITE=PDBE AUDIT_DETAILS="PTM remediation: names, parents, 1-letter" bash run_pt1.sh
```

To test a subset, pass `--ccd` (comma-separated) on the copy/update scripts, or `CCD=` for `run_pt1.sh`. Scripts that do not have that ID in their CSV skip it.

```
CCD=EO2 ANNOTATOR=DH PROCESSING_SITE=PDBE AUDIT_DETAILS="PTM remediation test EO2" bash run_pt1.sh
python update_parent_three_letter_code.py --ccd EO2 --annotator DH --processing-site PDBE --details "PTM remediation test EO2"
python update_ccd_names_and_synonyms.py --ccd EO2,6CV --annotator DH
```

### Testing

Scripts where testing complete:
- update_parent_three_letter_code.py
- update_parent_one_letter_code.py
- update_ccd_names_and_synonyms.py
- run_checks.py
- run_pt1.sh
- create_lists_to_cvs_commit.py
- create_template_output_summary.py
- copy_ccds_affected_to_local.py
- update_ccd_to_obsolete.py (except check if CCD is found in any entries/PRDs)- add_updated_ccds_to_cvs.py
- commit_ccds_to_cvs.py
- run_pt2.sh
- run_pt3.sh
- run_pt4.sh
- Do one test of the whole process and read all check logs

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

3. Add update the CCDs locally and create lists of CVS files to commit:

`bash run_pt1.sh`

- Carefully check the data printed to terminal and make sure there are no errors or
warnings

4. Check the logs of the dict checks for CCDs

5. Copy updated CCDs to local CVS:

`bash run_pt2.sh`

6. Check the updated CCDs are in local CVS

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

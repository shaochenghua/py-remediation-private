Peptide backbone remediation
----------------------------

### Background

This remediation was performed on 3-6/11/2023.

These scripts use Gemmi to read and write mmCIF files. This is not advised because it 
can cause formatting issues. All update scripts convert the Gemmi output into the OneDep
mmCIF format at the end of the process. In any future remediation, Gemmi should be 
avoided. 

### Performing backbone remediation - ALL SITES

1. Change to directory containing remediation scripts

`cd py-remediation/remediation/projects/peptide-backbone`

2. Run bash remediation script

`bash run_remediation.sh`

3. Check the output files

- All dict checks in `data/check_output`
- All entry misc_check_DIFF.log files in `data/checkoutput`
  - These contain the new lines added by the misc check after backbone added
  - To get context of these lines, look at associated entry misc_check.log file
- spot check data files in `data/update_non_ccd_files`

4. Once the output files are checked and ready to copy to archive, run the following:

`python add_updated_entry_files_to_OneDep.py --copy_to_archive > data/check_output_files/archive_copy.log`

5. Read through the file `data/check_output_files/archive_copy.log` to ensure no errors

### Performing backbone remediation - PDBE ONLY

1. Make local copy of whole CCD/PRD/PRDCC CVS repos
- Run this as user w3_pdb05
- change directory into homes/mbage/ptm/
- set CVSROOT:
`export CVSROOT=":pserver:USER:PASS@rcsb-cvs-1.rutgers.edu:/cvs-ligands"`
- checkout ccd, prd and prdcc CVS:
`cvs co ligand-dict-v3`
`cvs co prd-v3`
`cvs co prdcc-v3`

2. Change to directory containing remediation scripts:

`cd py_remediation/remediation/projects/peptide-backbone`

3. Update the peptide CCD and PRDs and create lists of CVS files to commit:

`bash run_remediation_pdbe_only_pt1.sh`

4. Check the logs of the dict checks for peptide CCDs and PRDs

5. Copy peptide CCDs and PRDs to local CVS:

`bash run_remediation_pdbe_only_pt2.sh`

6. Check peptide CCDs and PRDs are in local CVS

7. Test run of CVS commit on small number of CCDs

`bash run_remediation_pdbe_only_pt3.sh`

8. Checkout one CCD from remote CVS to test if commit successful (in home dir):
- checkout 1 ccd:
`cvs co ligand-dict-v3/0/00C/00C.cif`

9. Commit peptide CCDs and PRDs to remote CVS:

`bash run_remediation_pdbe_only_pt4.sh`

10. Check log files of commit to CVS

11. Checkout one CCD from remote CVS to test if commit successful (in home dir):
- checkout 1 ccd:
`cvs co ligand-dict-v3/S/SEP/SEP.cif`
- checkout 1 prd:
`cvs co prd-v3/1/PRD_000001.cif`
- checkout 1 prdcc:
`cvs co prdcc-v3/1/PRDCC_000001.cif`

12. Move ccd_cvs_commit_output.log to peptide_ccd_cvs_commit_output.log

13. Tell other sites they can sync CVS and start running remediation script

14. Move updated CCDs from `data/updated_ccd_files` into a backup folder in home dir

15. Update all CCDs (excl. peptide CCDs) and run all checks

`bash run_remediation_pdbe_only_pt5.sh`

16. Update all entries and run all checks

`bash run_remediation_pdbe_only_pt6.sh`

17. Check CCD and Entry dict/misc checks

18. Copy all CCDs to local CVS

`bash run_remediation_pdbe_only_pt7.sh`

19. Check all updated CCDs are in local CVS

20. Commit all CCDs to remote CVS:

`bash run_remediation_pdbe_only_pt8.sh`

21. Checkout one CCD from remote CVS to test if commit successful (in home dir):
- checkout 1 ccd:
`cvs co ligand-dict-v3/0/001/001.cif`

22. Copy entry files to archive

`bash run_remediation_pdbe_only_pt9.sh`

### Script details

Run all the scripts from the `backbone_remediation` directory:

`cd ptm_remediation/pdbe/ptm/backbone_remediation`

Update all entries containing atoms renamed during remediation (site specific):

`python add_backbone_annotation_to_all_non_ccd_files.py`

Update all entries and PRDs containing atoms renamed during remediation:

`python add_backbone_annotation_to_all_non_ccd_files.py --update_prds`

Create all CCDs with new backbone items (incl. non-peptide CCDs):

`python add_backbone_annotation_to_ccd.py`

Create only CCDs affected by backbone remediation:

`python add_backbone_annotation_to_ccd.py --exclude_non_peptide`

Run dict and misc checks

`python run_checks.py --type ALL`

- The type can be set to MMCIF, CCD, PRD or ALL

Convert internal CCD files into public CCD files:

`python create_public_ccds_from_internal.py`

Once these scripts are run, all the data is stored in subdirectories located in:

`ptm_remediation/pdbe/ptm/backbone_remediation/data`

Once the new entry files have been checked, they can be copied to archive with:

`python add_updated_entry_files_to_OneDep.py --copy_to_archive`

Once the CCD/PRD files have been checked, they can be copied to archive with:

`python add_updated_ccds_cvs.py --copy_to_archive`
`python add_updated_prds_cvs.py --copy_to_archive`

All updated local CCD and PRD CVS repos can be pushed to the remote cvs with:

`python commit_ccds_to_cvs.py`
`python commit_prds_to_cvs.py`


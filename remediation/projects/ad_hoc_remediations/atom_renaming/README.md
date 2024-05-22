Atom renaming remediation
-------------------------

### !!!!!!

THIS IS NOT WORKING YET. THE FOLLOWING NEED TO BE FIXED BEFORE IT WORKS:

- PROLIFERATE THE PRD AUDIT ITEM VALUES SO THEY ARE SCRIPT-LEVEL ARGS
  - IN update_atom_names_in_prds.py
- PROLIFERATE THE CCD AUDIT ITEM VALUES SO THEY ARE SCRIPT-LEVEL ARGS
  - IN update_atom_names_in_ccds.py
- CHANGE ABSOLUTE PATHS TO RELATIVE PATHS FOR THE FOLLOWING COMMIT SCRIPTS:
  - commit_ccds_to_cvs.py
  - commit_prds_to_cvs.py

### Background

This directory contains the scripts required to update CCD atom names based on an input 
dataset of atom mappings. It is heavily based on the peptide-backbone remediation 
scripts.

These scripts use Gemmi to read and write mmCIF files. This is not advised because it 
can cause formatting issues. All update scripts convert the Gemmi output into the OneDep
mmCIF format at the end of the process. In any future remediation, Gemmi should be 
avoided. 

### Performing atom renaming - ALL SITES (EXCEPT SITE LEADING REMEDIATION)

1. Change to directory containing remediation scripts

`cd py-remediation/remediation/projects/ad_hoc_remediations/atom_renaming`

2. Run bash remediation script

`bash run_remediation.sh`

3. Check the output files

- All dict checks in `data/check_output`
- All entry misc_check_DIFF.log files in `data/checkoutput`
  - These contain the new lines added by the misc check after the files were updated
  - To get context of these lines, look at associated entry misc_check.log file
- spot check data files in `data/updated_entries`

4. Once the output files are checked and ready to copy to archive, run the following:

`python add_updated_entry_files_to_archive.py --copy_to_archive > data/check_output_files/archive_copy.log`

5. Read through the file `data/check_output_files/archive_copy.log` to ensure no errors

6. Run re-release process for all affected entries

### Performing atom renaming - SITE LEADING REMEDIATION ONLY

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

`cd py-remediation/remediation/projects/ad_hoc_remediations/atom_renaming`

3. Update the peptide CCD and PRDs and create lists of CVS files to commit:

`bash run_remediation_pdbe_only_pt1.sh`

4. Check the logs of the dict checks for peptide CCDs and PRDs

5. Copy peptide CCDs and PRDs to local CVS:

`bash run_remediation_pdbe_only_pt2.sh`

6. Check peptide CCDs and PRDs are in local CVS

7. Commit peptide CCDs and PRDs to remote CVS:

`bash run_remediation_pdbe_only_pt3.sh`

10. Check log files of commit to CVS

11. Checkout one CCD from remote CVS to test if commit successful (in home dir):
- checkout 1 ccd:
`cvs co ligand-dict-v3/S/SEP/SEP.cif`
- checkout 1 prd:
`cvs co prd-v3/1/PRD_000001.cif`
- checkout 1 prdcc:
`cvs co prdcc-v3/1/PRDCC_000001.cif`

13. Tell other sites they can sync CVS and start running remediation script

16. Update all entries and run all checks

`bash run_remediation_pdbe_only_pt4.sh`

17. Check CCD and Entry dict/misc checks

22. Copy entry files to archive

`bash run_remediation_pdbe_only_pt5.sh`

6. Run re-release process for all affected entries

### Script details

HERE COMPLETELY REDO THIS INFO SO THAT IT IS CORRECT


PTM remediation summary
-----------------------

This is a complex remediation that affects CCD, PRD and entry files. Therefore, it is
run in multiple stages, where individual aspects of the remediation are performed.
The stages will be done in the following order:

1. Create new CCDs that describe a PCM that is either:
- A natural PTM that is not yet in the archive 
- Incorrectly handled and requires a new CCD to correctly annotate

2. Update CCD files to add the new PCM data categories:
- _pdbx_chem_comp_pcm
- _chem_comp.pdbx_pcm

3. Update PDB entry files that contain PCMs but DO NOT have any of the following:
- struct_conns to remove
- CCDs to rename
- CCDs with parents to change
- CCDs to split/merge/replace
- CCDs to add or remove from a polypeptide sequence
- PRDs where any of the above changes the PRD definition

4. Update CCD files to update the following CCD categories:
- _chem_comp.name
- _chem_comp.pdbx_synonyms
- _pdbx_chem_comp_synonyms
- _chem_comp.mon_nstd_parent_comp_id
- _chem_comp.one_letter_code

5. Update PDB entry files that contain PCMs and require any of the following:
- struct_conns to remove
- CCDs to rename
- CCDs with parents to change
- CCDs to split/merge/replace
- CCDs to add or remove from a polypeptide sequence
- NMR files to update
- PRDs where any of the above changes the PRD definition

6. Obsolete CCDs that are no longer used and should not be used in future entries


### Directory structure

Within this project, the stages have been split into subdirectories:
- `1_create_new_ccds` - Stage 1
- `2_update_ccds_add_pcm_data` - Stage 2
- `3_pcm_remediate_entries` - Stage 3
- `4_update_ccds_names_and_parents` - Stage 4
- `5_fix_entries` - Stage 5
- `6-obsolete_ccds` - Stage 6

Within each directory there is a `README.md` that describes the rollout process for this 
stage.

How to run the remaining PDBe work (PRD dictionaries, stage 4 CCDs, stage 5
entries + NMR) is in `HOW_TO_RUN.md`.


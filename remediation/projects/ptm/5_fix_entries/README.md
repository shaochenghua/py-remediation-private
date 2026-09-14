PTM remediation - Entries that require fixes
--------------------------------------------

### Background

These scripts are used to fix entries where PCMs have been incorrectly handled and 
require changes before re-release. They also fix unreleased entries. 

They perform the following processes on entry files:
- Remove struct_conn records
- Merge CCDs
- Split CCDs
- Replace CCDs
- Add a CCD to the N/C-terminus of a polymer sequence
- Remove a CCD from the N/C-terminus of a polymer sequence
- Update the residue parent and one-letter code data

The remediation scripts must be run in a OneDep production environment

### OUTSTANDING ISSUES TO FIX

- (In replace_ccds_in_entry.py) CRITICAL in the line that defines the inst_id format:

```
inst_id_rows = atom_site_rows.apply(
            lambda r: f"1_"
            f"{r['auth_asym_id']}_"
            f"{r['label_comp_id']}_"
            f"{r['auth_seq_id']}_"
            f"{r['pdbx_PDB_ins_code']}",
            axis=1,
        ) 
```

THE 1_ AT THE START ABSOLUTELY MUST BE CHANGED SO THAT IT IS THE TRUE VALUE AND NOT JUST
1 ALWAYS. THIS VALUE MUST BE TAKEN FROM `_atom_site.pdbx_PDB_model_num`. ALSO IT IS
ESSENTIAL THAT IT REPLACES FOR ALL PDB MODELS THE CCD IS FOUND IN, NOT JUST THE FIRST.

- (For all processes) Test what happens to the secondary structure data when skip helix
  and skip sheets are set. These should prevent the secondary structure from changing
  but we need to ensure this because depositors sometimes have been very specific about
  this. When we moved legacy entries to OneDep we set these skip operations to prevent
  the secondary structure changing due to automated processes.

- At the end of the run_remediation.py for loop, if the mmcif file is not updated then 
it should be deleted from the folder.
    - This reduces the number of misc/dict checks that must be performed

- Make sure that when running there are no temporary files that are not deleted during
  the run (e.g. log files and mapping cif files)

- The method for obtaining which unreleased entries are affected is incomplete and needs
  to be reviewed. Especially for the following processes:
  - Splitting CCDs
  - Merging CCDs
  - CCDs to add to polymer
  - Not all of the columns are populated correctly:
```
      NOT SURE - split - 56 Y, 9948 N
      NOT SURE - merge - 648 Y, 9356 N
      NOT FINE - NEEDS TO BE NON-POLYMER add polymer - 333 Y, 9667 N
      FINE - rm polymer - 71 Y, 9929 N
      FINE - struct_conn ~ 2700 Y
      FINE - reparent - 65 Y, 9933 N
      FINE - one letter - 31 Y, 9959 N
      FINE - PRD - 18 Y, 9983 N
      FINE - NMR - 51 Y, 9950 N
```

- (In split_ccds_in_entry.py) BE CAREFUL FOR ALL MERGE/SPLIT/REPLACE CODE THAT IF IT IS 
DONE FOR MULTIPLE CASES THE ENTITIES ARE HANDLED CORRECTLY, 
  - E.G. in 1XDA if you try to merge all LYS + MYR to MYK 
  - THEN IT WILL SPLIT THE ENTITY INTO TWO INCORRECTLY


- The merge process does not work when the two CCDs to merge are both in the polypeptide
  sequence. This mostly occurs on the N-/C-termini, which can be easily resolved by
  removing the terminal CCD from the sequence using the existing code to do this. Once
  removed from the sequence, the merge process can be performed successfully
  - The logic would be:
    - If merge is between two peptide residues and terminal
      - Then run the process to split the terminal residue 
        from the peptide sequence. Then run merge process.
    - If merge is between two non-terminal peptide residues then produce an error
    - Else just run the merge process
  - Examples of this include:
    - 7AGC - BOC + VAL need merging
    - 2X0 + 4L8 to Z3B


- None of the scripts update the struct_ref categories in the model file. We need to 
  write new code to update these categories because there is no existing OneDep tool to 
  update these. 
  - We should test how Maxit regenerates these categories when it is completely deleted 
  - This affects the following processes:
    - Merging CCDs
    - Replacing CCDs
    - Splitting CCDs
    - Adding a CCD to the N-/C-terminus of a polymer
    - Removing a CCD from the N-/C-terminus of a polymer
    - Updating the CCD parent and one-letter code in the entry files

    
- NMR STR/CS/MR files are remapped for split / merge / replace (CCD identity
  changes). Rename, parent, and one-letter updates stay on the CCD then
  re-release; they do not rewrite NMR files.
  - `--nmr` is a normal process on `run_remediation_2026.py` (on by default
    when no process flags are given). Inventory `nmr_files_to_update=Y` gates
    which entries get it. `has_prd_likely_affected=Y` does not skip anything.
  - If STR is in the archive, only STR is remapped (CS and MR are left
    unchanged). If there is no STR, CS and/or MR are remapped when they exist.
    MR is a best-effort regex remap.
  - Split keeps one NMR sequence slot: the in-seq product keeps the seq id;
    out-of-seq atoms (e.g. WP9 → 4HH + BE2) stay at the same seq id with the new
    Comp_ID. No new NMR entity is created.
  - PRD / PRDCC dictionaries are a separate step (`update_prds.py`), not the
    entry loop. Local NMR test: `update_nmr_local.py` (writes `{dep_id}_*.NEW`).
    Archive copy of STR/CS/MR uses `add_updated_entry_files_to_OneDep.py`.
    PRD/PRDCC CVS copy uses `add_updated_prds_to_cvs.py`.


- Test runs of all scripts at all sites
  - Handling of cases which produce an error and cannot be fixed in an automated way


- In some rare cases, the process of adding a CCD to the N- or C-terminus does not work
  because there are unmodelled CCDs that are on the terminus that clash with the 
  addition of the CCD to the polymer. These cases will need manual review, it might be
  possible to fix these automatically with a combination of the commands SplitPolymer 
  (to remove the residue missing coordinates) before running MergePolymer, but it might
  require a manual remediation.


- In some cases the merge process fails at the annotation pack tool stage. This produces
  lots of UpdateEntry tool errors. When this occurs it should write this to a log file
  and continue the processing
  - At the moment if this occurs it still says that the merge process was performed
  - For example for the entry D_1290026030:

```
*** Error in `/nfs/public/services/onedep_gpfs/resources/tools/tools-centos-7.9/packages/annotation/bin/UpdateEntry': double free or corruption (fasttop): 0x00000000065c11f0 ***
======= Backtrace: =========
/lib64/libc.so.6(+0x81329)[0x7f33cd85f329]
/nfs/public/services/onedep_gpfs/resources/tools/tools-centos-7.9/packages/annotation/bin/UpdateEntry[0x62cbe8]
/nfs/public/services/onedep_gpfs/resources/tools/tools-centos-7.9/packages/annotation/bin/UpdateEntry[0x5fe88e]
/nfs/public/services/onedep_gpfs/resources/tools/tools-centos-7.9/packages/annotation/bin/UpdateEntry[0x5ed13a]
/nfs/public/services/onedep_gpfs/resources/tools/tools-centos-7.9/packages/annotation/bin/UpdateEntry[0x5c7559]
/nfs/public/services/onedep_gpfs/resources/tools/tools-centos-7.9/packages/annotation/bin/UpdateEntry[0x5cbe7e]
/nfs/public/services/onedep_gpfs/resources/tools/tools-centos-7.9/packages/annotation/bin/UpdateEntry[0x54b4e1]
/nfs/public/services/onedep_gpfs/resources/tools/tools-centos-7.9/packages/annotation/bin/UpdateEntry[0x40bbf4]
/nfs/public/services/onedep_gpfs/resources/tools/tools-centos-7.9/packages/annotation/bin/UpdateEntry[0x49dacc]
/nfs/public/services/onedep_gpfs/resources/tools/tools-centos-7.9/packages/annotation/bin/UpdateEntry[0x405d81]
/lib64/libc.so.6(__libc_start_main+0xf5)[0x7f33cd800555]
/nfs/public/services/onedep_gpfs/resources/tools/tools-centos-7.9/packages/annotation/bin/UpdateEntry[0x404ec9]
======= Memory map: ========
00400000-007d2000 r-xp 00000000 00:28 73544253783                        /nfs/public/services/onedep_gpfs/resources/tools/tools-centos-7.9/packages/annotation/bin/UpdateEntry"""
```


- The merge code might not work if there are multiple alt_ids. This is very rare
  so hard to test, but it would be good to warn the user about this so we can at least
  identify any cases of it.


- Need to check that the merging still works in the following situations
  - When an entry needs multiple CCDs to be merged
  - When an entry has a CCD that can be mapped in multiple ways
    - E.g. BOC, 2X0/Z3B etc. 


- Will need to make sure it works for when the CCD is split into two non-standard CCDs
  - Struct_ref_seq_dif might not be updated for these cases e.g. O12 to ORN + DAO


- There are some known bugs with the split script. For example it crashes if struct_conn
  does not exist any more.
```
Running fixes for D_1001407491
Traceback (most recent call last):
  File "/autofs/wwpdb_da_group_data/data_depgrp/PTM/py-remediation/remediation/projects/ptm/5_fix_entries/run_remediation.py", line 526, in <module>
    run(
  File "/autofs/wwpdb_da_group_data/data_depgrp/PTM/py-remediation/remediation/projects/ptm/5_fix_entries/run_remediation.py", line 438, in run
    ccds_merged = merge_ccds_in_entry.run(
  File "/autofs/wwpdb_da_group_data/data_depgrp/PTM/py-remediation/remediation/projects/ptm/5_fix_entries/../../../../remediation/utils/fixes/merge_ccds_in_entry.py", line 468, in run
    links_to_merge = find_links(merge_df_filtered, mmcif_obj)
  File "/autofs/wwpdb_da_group_data/data_depgrp/PTM/py-remediation/remediation/projects/ptm/5_fix_entries/../../../../remediation/utils/fixes/merge_ccds_in_entry.py", line 41, in find_links
    covale_df = struct_conn_df[struct_conn_df["conn_type_id"] == "covale"]
  File "/wwpdb_da/da_top/wwpdb_python/lib/python3.10/site-packages/pandas/core/frame.py", line 3761, in __getitem__
    indexer = self.columns.get_loc(key)
  File "/wwpdb_da/da_top/wwpdb_python/lib/python3.10/site-packages/pandas/core/indexes/range.py", line 349, in get_loc
    raise KeyError(key)
KeyError: 'conn_type_id' 
```


- Another bug in the merge script affects a legacy RCSB entry:
```
Running fixes for D_1000170266
Error: Check mapping files - Fault detected in command:
/wwpdb_da/da_top/tools/packages/annotation/bin/GenMappingFile -orig_cif A_NPH_117_.orig.cif -merge_cif A_NPH_117_.merge.cif -comp_cif A_NPH_117_.comp.cif -chopper_cif ../mappings/NPH_to_CYS_YSN_mapping.cif -output A_NPH_117_.mapping.cif -option split
-log temp.log 
```

##### Issues to handle shortly before the remediation starts

- Just before the remediation, copy over all the most recent input datasets from the 
`ptm_analysis` repo to `data/input_datasets`
  - This will ensure that the data is correct and up-to-date

### Testing scripts

The master script (`run_remediation.py`) first copies the archive model file locally to 
`data/updated_mmcif_files` before any changes are made. All processes save their output
to the subdirectories in the `data` directory. This allows local testing of the scripts. 

DO NOT run the script `add_updated_entry_files_to_OneDep.py` with the flag 
`--copy_to_archive` unless performing the final remediation.

Scripts not systematically tested:
- find_unrel_entry_data.py
- add_updated_entry_files_to_OneDep.py
- run_checks.py
- run_remediation.py
- split process
- merge process
- replace process
- add to polymer process
- remove from polymer process
- reparenting process

Scripts tested on a variety of examples:
- struct_conn removal

Scripts tested on all examples:


Testing complete:


### Known entries that require manual fixes

5MBW - CLR needs removing from sequence but has no coordinates. 
       Not removed because it forms no struct_conn

### Code overview

1. `run_remediation.py`
   - The master script that coordinates the file update processes
   - It finds all the REL and unREL entries to remediate and what needs remediating
   - Then it loops through each entry and calls the remediation functions required
   - The following flags can be used: 
     - `--rm_struct_conns`
     - `--reparent`
     - `--update_one_letter_code`
     - `--add_to_polymer`
     - `--rm_from_polymer`
     - `--split`
     - `--merge`
     - `--replace`
     - `--fix_nmr_and_prd_entries`
   - Multiple processes can be run at once by using multiple flags, e.g.
     - To run merge split replace use command:
     - `python run_remediation.py --merge --split --replace`

   This historical script was used for the earlier PTM stages. Do not change it.
   For remaining split/merge work, use `run_remediation_2026.py`.

1b. `run_remediation_2026.py`
   - Same processes as `run_remediation.py`, with OpenBind-style entry lists and dry-run
   - Default is dry-run (no files written). Pass `--write` to apply local mmCIF updates
   - With `--entry-list` / `--entry-file`, atom-mapping checks only require recipes
     used by those entries. A full run (no ID list) still checks the whole catalog.
   - If no `--split` / `--merge` / `--nmr` / … flag is given, every process is enabled.
     Each entry still only runs the tasks its inventory columns call for
     (so `--entry-list 2YII --write` does merge and struct-conn removal;
     `--entry-list 8QRX --write` also remaps NMR).
     `--nmr` remaps STR if present, else CS and/or MR. PRD-affected rows are not
     skipped; PRD dictionaries are updated with `update_prds.py`, not this script.
   - Extra flags:
     - `--entry-file` / `--csv` — IDs in a text/CSV file
     - `--entry-list` — comma-separated PDB IDs or deposition IDs
     - `--dry-run` / `--write`
     - `--input-file` — local mmCIF to inspect during dry-run
     - `--limit` — process at most N entries
     - Progress bar if `tqdm` is installed (`pip install tqdm`)
   - `--rm_struct_conns` runs after split/merge/replace so the `link / skip`
     loop is still in the mmCIF when PCM/`GetLinkAndSSBond` runs. Combining
     `--merge --rm_struct_conns` is the intended way to drop leftover covales
     (e.g. BME–MDO) after a merge.
   - Examples:

     ```bash
     python run_remediation_2026.py --entry-list 2YII
     python run_remediation_2026.py --entry-list 2YII --write
     python run_remediation_2026.py --merge --entry-list 139L
     python run_remediation_2026.py --merge --split --entry-file subset.txt
     python run_remediation_2026.py --merge --entry-list 139L --write
     python run_remediation_2026.py --split --nmr --entry-list 8QRX --write
     python run_remediation_2026.py --replace --entry-list 5O0Z --write
     ```

   Local NMR remap without OneDep (`update_nmr_local.py`). Output is
   `{dep_id}_STR.cif.NEW` / `_CS.cif.NEW` / `_MR.mr.NEW`, same as OneDep staging:

     ```bash
     python update_nmr_local.py --pdb-id 8QRX --str path/to/D_1292133649_nmr-data-str_P1.cif.V7 --out-dir out
     python update_nmr_local.py --pdb-id 5MGQ --cs path/to/cs.cif --mr path/to/file.mr --out-dir out
     ```

   PRD / PRDCC dictionaries (`update_prds.py`; independent of the entry loop):

     ```bash
     python update_prds.py --prd-id PRD_002234
     python update_prds.py --prd-id PRD_002234 --write
     python update_prds.py --prd-id PRD_002234 --prd path/to/PRD_002234.cif --prdcc path/to/PRDCC_002234.cif --out-dir out --write
     python add_updated_prds_to_cvs.py
     python add_updated_prds_to_cvs.py --copy_to_cvs
     ```


2. All the functions that perform the remediation fixes are stored in:
   - `py-remediation/remediation/utils/fixes`
   - These run the annotation pack tools which are called from:
     - `py-remediation/remediation/utils/ann_pack.py`
             

3. `find_unrel_entry_data.py`
   - Contains the code to find all the unreleased entries that require fixes
   - This does not need to be run separately, it is called by the master script
           

4. `run_checks.py`
   - Runs dict and misc checks for all output files in the folder 
   `data/updated_mmcif_files/`
          

5. `add_updated_entry_files_to_OneDep.py`
   - Copies the updated files from the local directory back to the OneDep archive
   - Default is dry-run (no workflow kill, no copy, no deletion)
   - `--write` on `run_remediation_2026.py` never kills workflows; only this script
     with `--copy_to_archive` does
   - Reads `data/output_summaries/summary_log.csv`, but only copies a dep_id if a
     local staging file still exists (`.NEW`)
   - Also copies `{dep_id}_STR.cif.NEW`, `_CS.cif.NEW`, `_MR.mr.NEW` from
     `data/updated_nmr_files/` when the summary log says those were updated
   - After a successful archive copy, the local `.NEW` file is deleted so a later
     batch cannot copy it again
   - Appends `data/output_summaries/archive_copy_log.csv`
   - To avoid accidentally running this, the flag `--copy_to_archive` must be added
     for the copy to be performed.

5b. `add_updated_prds_to_cvs.py`
   - Copies remapped PRD and PRDCC CIFs from `data/updated_prd_files/` into local
     prd-v3 / prdcc-v3. Reads `data/output_summaries/prd_summary_log.csv` from
     `update_prds.py`. Default is dry-run; `--copy_to_cvs` writes.

   Before wiping the server copy of this folder and re-scp'ing code, retrieve
   `data/output_summaries/` and any remaining `data/updated_mmcif_files/` (and
   `data/updated_nmr_files/` if used). Those directories are produced on the
   server and are not in the laptop checkout. Better: rsync code without deleting
   those data directories.

6. `update_inventory.py`
   - Run only on the inventory copy (not at partner sites)
   - Entries: partner step-5 logs and/or OneDep `release_details.txt` update
     `re_release_status` in `ptm_remediation_list_of_affected_entries.csv`
     (`OK` > `ARCHIVED` > `WRITTEN` > `TODO`)
   - PRDs: `prd_summary_log.csv` / CVS commit log update `dict_status` in
     `data/input_datasets/ptm_prd_dict_status.csv`
     (`COMMITTED` > `WRITTEN` > `TODO`; `N/A` if no Comp_ID remap).
     Never overwrites `ptm_remediation_list_of_affected_prds.csv`.
   - CCDs: stage-4 `update_ccd_summary.csv` / CCD CVS commit log update `dict_status`
     on `4_update_ccds_names_and_parents/data/input_datasets/ptm_remediation_list_of_affected_ccds.csv`
   - Default is dry-run. Pass `--write` to save.
   - Examples:

     ```bash
     python update_inventory.py --summary-log path/summary_log.csv
     python update_inventory.py --prd-summary-log path/prd_summary_log.csv
     python update_inventory.py --ccd-summary path/update_ccd_summary.csv
     python update_inventory.py --release-log path/release_details.txt
     python update_inventory.py --logs-dir path/to/partner_logs --write
     ```
                

### Input and Output files

All files required for the entry remediation are stored in:
- `data/input_datasets`

This includes the following files:
- `ptm_remediation_list_of_affected_entries.csv` - Describes all REL entries that require remediation
- `ptm_remediation_list_of_affected_prds.csv` - Unique PRDs from that inventory, with split/merge/replace remaps vs entry-only flags (read-only for inventory updates)
- `complete_link_review_data.csv` - Contains data for identfying the struct_conns to remove
- `ccds_with_parents_to_update.csv` - Describes CCDs to reparent
- `ccds_with_one_letter_codes_to_update.csv` - Describes CCDs to update 1-letter code 
- `ccds_to_add_or_remove_from_polypeptide_sequence.csv` - Describes CCDs to add/remove from polymer sequence
- `ccds_to_split.csv` - Describes CCD to split
- `ccds_to_merge.csv` - Describes CCD to merge 
- `ccds_to_replace.csv` - Describes CCD to replace 
- `split_mapping.csv` - Provides atom mappings for all split processes
- `merge_mapping` - Provides atom mappings for all merge processes
- `replace_mapping` - Provides atom mappings for all replace processes

Output files are written to the following subdirectories:
- `data/updated_mmcif_files` - All updated mmCIF model files
- `data/updated_nmr_files` - Remapped NMR STR / CS / MR files
- `data/updated_prd_files` - Remapped PRD (`PRD_*.cif`) and PRDCC (`PRDCC_*.cif`) files
- `data/output_summaries` - CSV summaries outlining which processes performed

### Perform remediation to remove struct_conns - All sites
1. Change to directory containing remediation scripts

`cd py-remediation/remediation/projects/ptm/fix_entries`

2. Run bash remediation script

`python run_remediation.py --rm_struct_conns > data/check_output_files/run_remediation.log`

3. Run the dictionary and misc checks on the output files

`python run_checks.py`

4. Check the output files 
- All dict checks in `data/check_output_files`
- All entry misc_check_DIFF.log files in `data/check_output_files`
  - These contain the new lines added by the misc check after backbone added
  - To get context of these lines, look at associated entry misc_check.log file
- Spot check data files in `data/updated_mmcif_files`

Once the output files are checked and ready to copy to archive, run the following:

`python add_updated_entry_files_to_OneDep.py --copy_to_archive > data/check_output_files/archive_copy.log`


### Perform remediation of PCM CCDs -- PDBE ONLY

Before performing the remediation of CCD names and parents, the CCDs must be updated
in CVS. This will be done at PDBe before the CCD names and parents are updated in the 
entry files.

The steps for performing the CCD part of the remediation can be found in:
`py-remediation/remediation/projects/ptm/update_ccds_names_and_parents/README.md`

### Perform multi-process remediation of PCM entries - All sites

Once the CCDs are updated by PDBe and synced to all sites, the remaining PCM entries 
can be remediated. 

1. Change to directory containing remediation scripts

`cd py-remediation/remediation/projects/ptm/fix_entries`

2. Run remediation script

`python run_remediation.py --reparent --update_one_letter_code --add_to_polymer --rm_from_polymer --split --merge --replace > data/check_output_files/run_remediation.log`

3. Run the dictionary and misc checks on the output files

`python run_checks.py`

4. Check the output files 
- All dict checks in `data/check_output_files`
- All entry misc_check_DIFF.log files in `data/check_output_files`
  - These contain the new lines added by the misc check after backbone added
  - To get context of these lines, look at associated entry misc_check.log file
- Spot check data files in `data/updated_mmcif_files`

Once the output files are checked and ready to copy to archive, run the following:

`python add_updated_entry_files_to_OneDep.py --copy_to_archive > data/check_output_files/archive_copy.log`

5. Read through the file `data/check_output_files/archive_copy.log` to ensure no errors

6. Re-release all REL entries affected, even those which did not update any files
- This will help identify any that need to be updated but failed during the pipeline
- Any entries that were not updated and did not need updating will be blocked because no 
  changes were made.
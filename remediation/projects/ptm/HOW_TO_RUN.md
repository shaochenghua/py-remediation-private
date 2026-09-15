How to run remaining PTM work
-----------------------------

Stages 1–3 are done. This is the PDBe run order for what is left.

1. Update **PRD / PRDCC** dictionary files (PDBe only; independent of entries)
2. Update **CCD** names, parents, and 1-letter codes (PDBe only; finish this before stage 5)
3. Update **entry** mmCIF files and **NMR** files (all sites for entries)

Use annotator **DH**, site **PDBE**, details **PTM remediation**.

On OneDep, activate the production environment before any `--write`, CVS copy, or archive copy.

Do **not** run `run_remediation.py`. That script is historical. Entry work uses `run_remediation_2026.py`.


1. PRD and PRDCC dictionaries
-----------------------------

These are ligand-dictionary CIFs (`prd-v3` / `prdcc-v3`), not PDB entry files. They can be done before or after stage 5.

The PRD list has 103 IDs because those dictionaries sit on entries in the PTM inventory. Only **split / merge / replace** change residue IDs inside the PRD/PRDCC CIF. The writer only runs those.

- **82** (`prd_prdcc_id_remap=Y`) — Comp_IDs in the dictionary must change (e.g. DNP → DPP). Run `update_prds.py`.
- **21** (`N`) — the linked entries still need PTM work (rename, reparent, 1-letter, add/remove polymer, drop struct_conn), but **no residue ID in the PRD file changes**. Do not rewrite those dictionaries. Stage 4 and/or stage 5 still handle the entries.

List: `5_fix_entries/data/input_datasets/ptm_remediation_list_of_affected_prds.csv`

Official PRD/PRDCC files live in ligand CVS (`prd-v3` / `prdcc-v3`), not in the entry archive. On OneDep, site-config already points at those working copies (e.g. `prd-v3/4/PRD_002234.cif`). You only need a `cvs co` if that tree is missing, or you want a fresh copy before commit (as `w3_pdb05`):

```
export CVSROOT=":pserver:USER:PASS@rcsb-cvs-1.rutgers.edu:/cvs-ligands"
cvs co prd-v3
cvs co prdcc-v3
```

Laptop tests skip CVS: pass `--prd` / `--prdcc` file paths instead.

### Laptop test (no OneDep)

```
cd remediation/projects/ptm/5_fix_entries
python update_prds.py --prd-id PRD_002234 \
  --prd path/to/PRD_002234.cif \
  --prdcc path/to/PRDCC_002234.cif \
  --out-dir path/to/out \
  --annotator DH --processing-site PDBE --details "PTM remediation" \
  --write
```

Check `out/PRD_002234.cif` and `out/PRDCC_002234.cif`. Residue IDs should change (example: DNP → DPP). Unique PRDCC atom IDs such as `N2` should not. Add a `pdbx_prd_audit` row on the PRD file only; do not add audit to PRDCC.

### On OneDep server

```
cd remediation/projects/ptm/5_fix_entries

python update_prds.py                      # dry-run all 82
python update_prds.py --prd-id PRD_002234  # dry-run one
python update_prds.py --prd-id PRD_002234 --write
python update_prds.py --write              # all 82
```

`--write` writes local copies only:

- `data/updated_prd_files/PRD_*.cif` and `PRDCC_*.cif`
- `data/output_summaries/prd_summary_log.csv`

Then copy those files **into the local CVS working copy** (first command is a dry-run). That is why the checkout exists: `cvs commit` can only run from a CVS tree, not from `data/updated_prd_files/`.

```
python add_updated_prds_to_cvs.py
python add_updated_prds_to_cvs.py --copy_to_cvs
```

Commit from that `prd-v3` / `prdcc-v3` tree (same idea as `peptide_backbone/commit_prds_to_cvs.py`; there is no PTM wrapper yet). Commit one PRD first, then the rest.

Then run `update_inventory.py` for PRD dictionary status (see **When to run update_inventory.py**).


2. Stage 4 — CCD names, parents, 1-letter
-----------------------------------------

PDBe only. Other sites do nothing here. Finish and sync ligand CVS **before** stage 5, so entry reparent / 1-letter / chemical-name updates see the new CCDs.

Folder: `remediation/projects/ptm/4_update_ccds_names_and_parents`  
More detail: that folder’s `README.md`.

### Checkout CCD CVS (once)

```
export CVSROOT=":pserver:USER:PASS@rcsb-cvs-1.rutgers.edu:/cvs-ligands"
cvs co ligand-dict-v3
```

### Update locally, then commit

`data/updated_ccd_files` must be empty before you start.

```
cd remediation/projects/ptm/4_update_ccds_names_and_parents

ANNOTATOR=DH PROCESSING_SITE=PDBE AUDIT_DETAILS="PTM remediation: names, parents, 1-letter" bash run_pt1.sh
```

That copies CCDs from CVS, updates names / synonyms / parent 1-letter / parent 3-letter, then dict-checks.

One CCD first:

```
CCD=EO2 ANNOTATOR=DH PROCESSING_SITE=PDBE AUDIT_DETAILS="PTM remediation test EO2" bash run_pt1.sh
```

If a CSV “old” parent does not match the CIF, that CCD is skipped and listed in `data/output_summaries/parent_update_mismatches.csv`.

Then:

```
bash run_pt2.sh   # copy updated CCDs into local CVS
bash run_pt3.sh   # commit the small test list (6CV / EO2 / 30F)
# check remote CVS, then:
bash run_pt4.sh   # commit the full list
```

After a successful commit, check out a couple of CCDs from remote CVS. Keep a copy of `data/` as a record.

Tracking list (757 CCDs; do not add status columns to the three recipe CSVs):

`data/input_datasets/ptm_remediation_list_of_affected_ccds.csv`

Then run `update_inventory.py` for CCD dictionary status (see **When to run update_inventory.py**).


3. Stage 5 — entries and NMR
----------------------------

All sites update **model mmCIF**. NMR files are remapped in the **same** run as that entry’s model.

Folder: `remediation/projects/ptm/5_fix_entries`  
Script: `run_remediation_2026.py`  
List: `data/input_datasets/ptm_remediation_list_of_affected_entries.csv`

`--write` only writes local staging files. It does **not** kill workflows or copy to the archive.

### Typical run

```
cd remediation/projects/ptm/5_fix_entries

python run_remediation_2026.py --entry-list 2YII          # dry-run
python run_remediation_2026.py --entry-list 2YII --write  # local files
```

If you pass no `--split` / `--merge` / … flags, **every** process is on, including NMR. Each entry still only does the tasks marked `Y` in the inventory.

Useful extras:

- `--entry-list 2YII,8QRX` or `--entry-file ids.txt`
- `--split` `--merge` `--replace` `--rm_struct_conns` `--reparent`
  `--update_one_letter_code` `--add_to_polymer` `--rm_from_polymer` `--nmr`
- `--limit N`

`--rm_struct_conns` runs after split / merge / replace, so leftover covales (for example BME–MDO keep=NO) can be dropped.

`has_prd_likely_affected=Y` is only a note in the inventory. It does **not** skip the entry, and this script does **not** update PRD files (that is job 1).

### NMR

If `nmr_files_to_update=Y`, NMR is remapped with the model.

Look in the archive for STR, CS, and/or MR:

- If **STR** exists → update STR only
- If there is **no STR** → update CS and/or MR if they exist

On OneDep you do not pass file paths. Example (8QRX has STR):

```
python run_remediation_2026.py --entry-list 8QRX --write
```

That is enough: no process flags means `--nmr` is included. To restrict to split + NMR only:

```
python run_remediation_2026.py --split --nmr --entry-list 8QRX --write
```

Optional laptop test (no OneDep). Output names use the **deposition ID**, same as OneDep (`D_…_STR.cif.NEW`):

```
python update_nmr_local.py --pdb-id 8QRX \
  --str path/to/D_1292133649_nmr-data-str_P1.cif.V7 --out-dir out
python update_nmr_local.py --pdb-id 5MGQ \
  --cs path/to/cs.cif --mr path/to/file.mr --out-dir out
```

Staging on OneDep:

- `data/updated_mmcif_files/{dep_id}_MMCIF.cif.NEW`
- `data/updated_nmr_files/{dep_id}_STR.cif.NEW` (or `_CS.cif.NEW` / `_MR.mr.NEW`)

### Checks and copy to archive

```
python run_checks.py
```

Copy to the archive only when the local `.NEW` files look right. First command is a dry-run. `--copy_to_archive` kills workflows, copies mmCIF **and** NMR `.NEW` files, then deletes those local files so they cannot be copied twice.

```
python add_updated_entry_files_to_OneDep.py
python add_updated_entry_files_to_OneDep.py --copy_to_archive
```

Partner sites: copy off `data/output_summaries/` (and any leftover `updated_mmcif_files` / `updated_nmr_files`) before wiping a server checkout. Do not rsync-delete those directories.

Then run `update_inventory.py` for entry status (see **When to run update_inventory.py**).


When to run update_inventory.py
-------------------------------

Run this **only on the inventory copy** (this git checkout), not at partner sites. Dry-run first; add `--write` when the proposed updates look right. Status never goes backwards.

From `remediation/projects/ptm/5_fix_entries`.

**PRD dictionaries** — `dict_status` in `data/input_datasets/ptm_prd_dict_status.csv` (`TODO` → `WRITTEN` → `COMMITTED`). The 21 remap=`N` rows stay `N/A`. This does **not** rewrite `ptm_remediation_list_of_affected_prds.csv`.

- After `update_prds.py --write` on OneDep:

```
python update_inventory.py --prd-summary-log data/output_summaries/prd_summary_log.csv --write
```

- After those PRDs are committed to ligand CVS:

```
python update_inventory.py --commit-log path/to/prd_cvs_commit_output.log --write
```

**CCD dictionaries** — `dict_status` on `4_update_ccds_names_and_parents/data/input_datasets/ptm_remediation_list_of_affected_ccds.csv`.

- After `run_pt1.sh` (local CCD files written):

```
python update_inventory.py --ccd-summary ../4_update_ccds_names_and_parents/data/output_summaries/update_ccd_summary.csv --write
```

- After `run_pt3.sh` / `run_pt4.sh` (CVS commit):

```
python update_inventory.py --commit-log ../4_update_ccds_names_and_parents/data/cvs_commit_logs/ccd_cvs_commit_output.log --write
```

**Entries** — `re_release_status` on `ptm_remediation_list_of_affected_entries.csv` (`TODO` → `WRITTEN` → `ARCHIVED` → `OK`). Partners send logs; you apply them here.

- After `run_remediation_2026.py --write` (local mmCIF/NMR written):

```
python update_inventory.py --summary-log path/summary_log.csv --write
```

- After `--copy_to_archive`:

```
python update_inventory.py --archive-copy-log path/archive_copy_log.csv --write
```

- After OneDep re-release:

```
python update_inventory.py --release-log path/release_details.txt --write
```

Several logs at once (auto-detects the files above):

```
python update_inventory.py --logs-dir path/to/partner_logs --write
```


Not in this file
----------------

- Stages 1–3 (new CCDs, PCM on CCDs, re-release with no structural fix)
- Stage 6 obsolete unused CCDs (`6_obsolete_ccds`)
- Known merge/split bugs and manual entries: `5_fix_entries/README.md`

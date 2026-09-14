PTM how to run: PRDs, stage 4 CCDs, stage 5 entries + NMR
--------------------------------------------------------

Operator notes for the remaining PDBe work. Stages 1–3 are already done.
This file is the run order; each stage folder still has its own README for
background and known issues.

Suggested order:

1. PRD / PRDCC dictionary (independent of entries; PDBe only)
2. Stage 4 CCD names / parents / 1-letter (PDBe only; before stage 5)
3. Stage 5 entry mmCIF + NMR (all sites for entries; NMR with the entry)

Annotator defaults used below: DH / PDBE / `PTM remediation`.

Activate the OneDep production environment before any `--write`, CVS copy, or
archive copy. Do not run `run_remediation.py` for this work (historical).


1. PRD and PRDCC
----------------

PRD and PRDCC are ligand-dictionary files (prd-v3 / prdcc-v3), not entry mmCIF.
They can be updated before or after stage 5. Only split / merge / replace
change Comp_IDs in these files. Rename, parent, one-letter, polymer add/remove,
and struct_conn stay on the CCD and/or the entry.

Inventory:

`5_fix_entries/data/input_datasets/ptm_remediation_list_of_affected_prds.csv`

- 103 unique PRDs, 146 linked TODO entries
- Run the writer only where `prd_prdcc_id_remap=Y` (82 PRDs)
- `prd_prdcc_id_remap=N` (21 PRDs): no Comp_ID change; leave the dictionary
  files alone

On OneDep, paths come from site-config:

```
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.ligand import get_prd_path, get_prdcc_path

cICommon = ConfigInfoAppCommon()
get_prd_path("PRD_002234", cICommon)
# {prd-v3}/4/PRD_002234.cif
get_prdcc_path("PRD_002234", cICommon)
# {prdcc-v3}/4/PRDCC_002234.cif
```

### Checkout local CVS (once)

As for CCD CVS, as user `w3_pdb05`:

```
export CVSROOT=":pserver:USER:PASS@rcsb-cvs-1.rutgers.edu:/cvs-ligands"
cvs co prd-v3
cvs co prdcc-v3
```

### Laptop test (no OneDep)

From `remediation/projects/ptm/5_fix_entries`. Maps are the union of split /
merge / replace recipes for the entries listed on that PRD row.

```
python update_prds.py --prd-id PRD_002234 \
  --prd path/to/PRD_002234.cif \
  --prdcc path/to/PRDCC_002234.cif \
  --out-dir path/to/out \
  --annotator DH --processing-site PDBE --details "PTM remediation" \
  --write
```

Check `out/PRD_002234.cif` and `out/PRDCC_002234.cif` (Comp_IDs remapped;
PRDCC unique atom IDs such as `N2` unchanged).

### OneDep write

Standalone driver (not `run_remediation_2026.py`):

```
cd remediation/projects/ptm/5_fix_entries
python update_prds.py
python update_prds.py --prd-id PRD_002234
python update_prds.py --prd-id PRD_002234 --write
python update_prds.py --write
```

`--write` reads prd-v3 / prdcc-v3 via site-config and writes:

- `data/updated_prd_files/PRD_002234.cif`
- `data/updated_prd_files/PRDCC_002234.cif`
- `data/output_summaries/prd_summary_log.csv`

Copy into local ligand CVS (default is dry-run):

```
python add_updated_prds_to_cvs.py
python add_updated_prds_to_cvs.py --copy_to_cvs
```

Commit from the prd-v3 / prdcc-v3 checkouts (same idea as
`peptide_backbone/commit_prds_to_cvs.py`; a PTM wrapper is not in this folder
yet). Test one PRD first, then the rest.


2. Stage 4 — CCD names, parents, 1-letter
-----------------------------------------

PDBe only. Other sites take no action. Must finish and sync ligand CVS before
stage 5 entry reparent / 1-letter / chemical-name re-release.

Folder: `remediation/projects/ptm/4_update_ccds_names_and_parents`

Full notes: that folder’s `README.md`.

Input CSVs:

- `data/input_datasets/ccds_with_names_to_update.csv`
- `data/input_datasets/ccds_with_parents_to_update.csv`
- `data/input_datasets/ccds_with_one_letter_codes_to_update.csv`

### Checkout CCD CVS (once)

```
export CVSROOT=":pserver:USER:PASS@rcsb-cvs-1.rutgers.edu:/cvs-ligands"
cvs co ligand-dict-v3
```

### Empty staging, then update locally

```
cd remediation/projects/ptm/4_update_ccds_names_and_parents
# data/updated_ccd_files must be empty
ANNOTATOR=DH PROCESSING_SITE=PDBE \
  AUDIT_DETAILS="PTM remediation: names, parents, 1-letter" \
  bash run_pt1.sh
```

`run_pt1.sh` copies CCDs from CVS, updates names / synonyms, parent 1-letter,
parent 3-letter, then dict-checks.

Single-CCD test:

```
CCD=EO2 ANNOTATOR=DH PROCESSING_SITE=PDBE \
  AUDIT_DETAILS="PTM remediation test EO2" bash run_pt1.sh
```

Parent 3-letter / 1-letter skip a CCD when the CSV “old” value does not match
the CIF, and append `data/output_summaries/parent_update_mismatches.csv`.

### Copy to local CVS, test commit, full commit

```
bash run_pt2.sh
bash run_pt3.sh
# spot-check remote CVS, then:
bash run_pt4.sh
```

`run_pt3.sh` commits the small list in
`data/cvs_to_commit_file_lists/test_commit_list.txt` (6CV / EO2 / 30F).
`run_pt4.sh` commits `ccd_list_to_commit.txt`.

After a successful commit, check out a couple of CCDs from remote CVS. Keep a
copy of `data/` as a rollout record.


3. Stage 5 — entries and NMR
----------------------------

All sites for model mmCIF. NMR STR / CS / MR are remapped in the same write
as that entry’s model (split / merge / replace only).

Folder: `remediation/projects/ptm/5_fix_entries`

Master script: `run_remediation_2026.py` (not `run_remediation.py`).

Inventory:

`data/input_datasets/ptm_remediation_list_of_affected_entries.csv`

`--write` only writes local staging files. It does not kill workflows or copy
to the OneDep archive.

### Dry-run, then a small write

```
cd remediation/projects/ptm/5_fix_entries

python run_remediation_2026.py --entry-list 2YII
python run_remediation_2026.py --entry-list 2YII --write
```

No process flags means every process is enabled; each entry still only runs
tasks flagged `Y` in the inventory.

Useful flags:

- `--entry-list` / `--entry-file` — PDB IDs or deposition IDs
- `--split` `--merge` `--replace` `--rm_struct_conns` `--reparent`
  `--update_one_letter_code` `--add_to_polymer` `--rm_from_polymer` `--nmr`
- `--limit N`

`--nmr` is a normal process flag. With no process flags, it is on (like the
others). Each entry still only remaps NMR when `nmr_files_to_update=Y`.
`has_prd_likely_affected=Y` is inventory only; it does not skip the entry and
this script does not update PRD files (`update_prds.py` does that).

`--rm_struct_conns` runs after split / merge / replace so leftover covales
(e.g. BME–MDO keep=NO) can be dropped.

### NMR (with the entry)

NMR is remapped in the same write as the model. The archive is searched for
whatever combination exists (STR, CS, MR, CS+MR, CS+STR, CS+MR+STR, …). If STR
is present, only STR is updated. If there is no STR, every CS and/or MR file
that exists is updated. MR is a best-effort regex remap. Split keeps one
sequence slot; out-of-seq atoms keep the same seq id with the new Comp_ID.

Laptop (no OneDep). Output uses the inventory deposition ID
(`{dep_id}_STR.cif.NEW`, same as OneDep staging):

```
python update_nmr_local.py --pdb-id 8QRX \
  --str path/to/D_1292133649_nmr-data-str_P1.cif.V7 --out-dir out
python update_nmr_local.py --pdb-id 5MGQ \
  --cs path/to/cs.cif --mr path/to/file.mr --out-dir out
```

OneDep example (8QRX, split WP9 → 4HH + BE2, has STR):

```
python run_remediation_2026.py --split --nmr --entry-list 8QRX --write
```

With no process flags, `--nmr` is included automatically:

```
python run_remediation_2026.py --entry-list 8QRX --write
```

Staging:

- `data/updated_mmcif_files/{dep_id}_MMCIF.cif.NEW`
- `data/updated_nmr_files/{dep_id}_STR.cif.NEW` (and/or `_CS.cif.NEW`, `_MR.mr.NEW`)

### Checks, archive copy, inventory

```
python run_checks.py
```

Copy to archive only when the local `.NEW` files are ready. Default is
dry-run:

```
python add_updated_entry_files_to_OneDep.py
python add_updated_entry_files_to_OneDep.py --copy_to_archive
```

That script also copies NMR `.NEW` files when `summary_log.csv` says they were
updated. After a successful copy it deletes the local `.NEW` so it cannot be
copied twice.

Update `re_release_status` on the inventory copy (not at partner sites):

```
python update_inventory.py --summary-log path/summary_log.csv
python update_inventory.py --logs-dir path/to/partner_logs --write
```

Status is never downgraded: OK > ARCHIVED > WRITTEN > TODO.

Partner sites: retrieve `data/output_summaries/` (and leftover
`data/updated_mmcif_files/` / `data/updated_nmr_files/`) before wiping a
server checkout. Do not rsync-delete those directories.


What this runbook does not cover
--------------------------------

- Stages 1–3 (new CCDs, PCM on CCDs, re-release with no structural fix)
- Stage 6 obsolete unused CCDs (`6_obsolete_ccds`)
- Known merge/split bugs and manual entries: see `5_fix_entries/README.md`

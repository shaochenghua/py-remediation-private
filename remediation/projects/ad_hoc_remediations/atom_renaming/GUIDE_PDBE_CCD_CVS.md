# Guide — PDBe: new mapping → CCD CVS (pt1–pt3)

PDBe always leads CCD CVS changes (pt1 also updates related PRDs where present). Run on a **OneDep host** (`w3_pdb05`).

After pt3, continue with [GUIDE_ENTRY_UPDATES.md](GUIDE_ENTRY_UPDATES.md) on PDBe, or tell other sites to sync CCD CVS and run that guide locally.

---

## 0. Prepare mapping (laptop or OneDep)

1. Receive rename spreadsheet(s) from the annotator (CSV), usually one file per `comp_id` in a folder.
2. Back up the current pending mapping if it still has rows you might need:
   ```bash
   cp data/atom_mapping.csv data/atom_mapping_full.csv
   ```
3. Merge into `data/atom_mapping.csv` on your laptop (from this directory):
   ```bash
   python local_dev/merge_atom_mapping.py --source-dir "/path/to/folder"
   ```
   Replaces the pending mapping. Use `--append` to add rows without removing existing ones. The script renames `chem_comp_id` → `comp_id`, strips whitespace, and writes `comp_id`, `atom_id`, `new_atom_id` only.
4. **Smoke test:** use a small subset first (e.g. one `comp_id`), then restore full file for production.
5. Deploy code + data to OneDep (`scp` the `remediation` tree; git is not required on production).

---

## 1. OneDep setup

```bash
source /wwpdb_da/site-config/init/env.csh -h `hostname`
cd py-remediation/remediation/projects/ad_hoc_remediations/atom_renaming
```

---

## 2. pt1 — update CCD/PRD, checks, commit lists

```bash
bash run_remediation_pdbe_only_pt1_update_ccd_prd_checks_and_commit_lists.sh
```

Review data/output_summaries/`atom_rename_ccd_summary.csv` (`updated` vs `skipped_conflict`), dict check logs, and `atom_mapping_applied.csv`. Stop if unexpected conflicts (including `type_symbol` mismatches such as `N4`→`O4`).

**Commit the applied mapping for other sites** (laptop or any host with git):

```bash
git add data/output_summaries/atom_mapping_applied.csv
git commit -m "Add atom_mapping_applied.csv for <batch label>"
git push
```

Other wwPDB sites use this file from git when running [GUIDE_ENTRY_UPDATES.md](GUIDE_ENTRY_UPDATES.md). Do not rely on ad hoc file transfer.

---

## 3. pt2 — copy into local CVS checkout

```bash
bash run_remediation_pdbe_only_pt2_copy_to_local_cvs.sh
```

---

## 4. pt3 — commit to remote CVS

```bash
bash run_remediation_pdbe_only_pt3_commit_cvs.sh
```

Review `data/cvs_commit_logs/`. Tell other sites when they can sync CCD CVS and pull the git commit that contains `atom_mapping_applied.csv`.

---

## 5. Archive successful run (laptop + git, not OneDep)

After a successful batch, copy `atom_mapping_applied.csv` (if pt1 ran only on OneDep) and other summaries/logs from OneDep to your laptop, then:

```bash
cd remediation/projects/ad_hoc_remediations/atom_renaming
python archive_remediation_run.py --label <date_or_batch>
git add data/mapping_archive/ data/output_summaries/atom_mapping_applied.csv
git commit -m "Archive atom renaming mapping <label>"
```

Example:
python archive_remediation_run.py --label 2026-06-17

Saves `data/mapping_archive/atom_mapping_<label>.csv` (+ `.meta.txt`), then **removes rows** for comp_ids in `atom_mapping_applied.csv` from `data/atom_mapping.csv` (conflicted comp_ids are kept). Use `--keep-mapping` to skip the trim.

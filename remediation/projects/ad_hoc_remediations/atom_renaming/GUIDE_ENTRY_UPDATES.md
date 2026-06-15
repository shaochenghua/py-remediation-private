# Guide — PDBe and other sites: entry updates (pt4–pt5)

Updates deposited entries using `atom_mapping_applied.csv` from pt1.

- **PDBe:** run after [GUIDE_PDBE_CCD_CVS.md](GUIDE_PDBE_CCD_CVS.md) (pt1–pt3).
- **Other sites:** run only **after** PDBe has committed CCD CVS and you have synced.

---

## 0. Prerequisites

- Pull the latest `py-remediation` branch for this batch. Confirm
  `data/output_summaries/atom_mapping_applied.csv` is present (committed by PDBe
  after pt1).
- CCD CVS changes are live at your site (**other sites:** sync CCD CVS from PDBe
  before pt4).
- OneDep environment active:
  ```bash
  source /wwpdb_da/site-config/init/env.csh -h `hostname`
  cd py-remediation/remediation/projects/ad_hoc_remediations/atom_renaming
  ```

---

## 1. pt4 — update entries (optional mmCIF checks)

Run **pt4a** to update entries. Optionally run **pt4b** (dictionary checks) and/or **pt4c** (misc checks) on the updated mmCIF files in `data/updated_entries/`.

Misc checks (pt4c) compare each updated file against the current archive model and report only new warnings/errors — this is the slow step.

**pt4a (required):**

```bash
bash run_remediation_pt4a_update_entries_locally.sh
```

**pt4b (optional, dictionary checks):**

```bash
bash run_remediation_pt4b_dict_checks.sh
```

**pt4c (optional, misc checks):**

```bash
bash run_remediation_pt4c_misc_checks.sh
```

`run_remediation_pt4.sh` and `run_remediation.sh` are aliases for pt4a.

Review `atom_rename_entry_summary.csv` and `data/updated_entries/` after pt4a. Review `data/check_output_files/` after pt4b/pt4c.

---

## 2. pt5 dry run — review archive paths

```bash
bash run_remediation_pt5_dryrun.sh
```

Check `data/check_output_files/archive_copy_dryrun.log` and `atom_rename_archive_copy_summary.csv`.

---

## 3. pt5 copy to archive

```bash
bash run_remediation_pt5_copy_to_archive.sh
```

Review `data/check_output_files/archive_copy.log` OK/FAILED summary. Re-release affected entries.

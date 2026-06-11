# Guide — PDBe and other sites: entry updates (pt4–pt5)

Updates deposited entries using `atom_mapping_applied.csv` from pt1.

- **PDBe:** run after [GUIDE_PDBE_CCD_CVS.md](GUIDE_PDBE_CCD_CVS.md) (pt1–pt3).
- **Other sites:** run only **after** PDBe has committed CCD CVS and you have synced.

---

## 0. Prerequisites

- `atom_mapping_applied.csv` exists (from PDBe pt1, or copied from PDBe).
- CCD CVS changes are live at your site (other sites: sync first).
- OneDep environment active:
  ```bash
  source /wwpdb_da/site-config/init/env.csh -h `hostname`
  cd py-remediation/remediation/projects/ad_hoc_remediations/atom_renaming
  ```

---

## 1. pt4 — update entries + mmCIF checks

**PDBe:**

```bash
bash run_remediation_pdbe_only_pt4.sh
```

**Other sites:**

```bash
bash run_remediation.sh
```

Review `atom_rename_entry_summary.csv` and `data/updated_entries/`.

---

## 2. pt5 dry run — review archive paths

```bash
bash run_remediation_pdbe_only_pt5_dryrun.sh
```

Check `data/check_output_files/archive_copy_dryrun.log` and `atom_rename_archive_copy_summary.csv`.

---

## 3. pt5 copy to archive

```bash
bash run_remediation_pdbe_only_pt5_copy_to_archive.sh
```

Review `data/check_output_files/archive_copy.log` OK/FAILED summary. Re-release affected entries.

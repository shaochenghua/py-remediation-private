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

**pt4b (optional, dictionary checks + allowlist validation):**

```bash
bash run_remediation_pt4b_dict_checks.sh
```

By default this runs **8 parallel workers** (`JOBS=8`), then validates all diag logs against the
acceptable-error allowlist. Override parallelism if needed:

```bash
JOBS=4 bash run_remediation_pt4b_dict_checks.sh
```

Progress is printed as `Completed (X/Y): …` as each entry finishes. With `jobs > 1`, CifCheck
output is suppressed to avoid interleaved logs; re-run a single entry with `--jobs 1` for full
CifCheck diagnostics. Use `JOBS=1` for fully sequential, verbose output.

CifCheck writes `*_MMCIF.cif.NEW-diag.log` files under `data/check_output_files/`. Many entries
report dictionary errors at this stage because only a subset of mmCIF categories are updated in
pt4a; OneDep refreshes the rest on re-upload and release. See
[DICT_CHECK_ACCEPTABLE_ERRORS.md](DICT_CHECK_ACCEPTABLE_ERRORS.md) for the known acceptable
patterns (validated on batch run Jun 2026 and test re-release `D_1000200911`).

Review `data/output_summaries/dict_check_validation_summary.csv` after pt4b; investigate any rows
with `unexpected_errors` before pt5. The script exits non-zero if unexpected errors are found.

To re-validate an existing log directory without re-running CifCheck:

```bash
CHECK_DIR=/path/to/check_output_files python validate_dict_check_output.py
```

**pt4c (optional, misc checks):**

```bash
bash run_remediation_pt4c_misc_checks.sh
```

`run_remediation_pt4.sh` and `run_remediation.sh` are aliases for pt4a.

Review `atom_rename_entry_summary.csv` and `data/updated_entries/` after pt4a. Review `data/check_output_files/` after pt4b/pt4c.

**Note on parallelism:** pt4b dict checks are a good fit for parallel runs (independent read-only
`CifCheck` subprocesses per file). **pt4a** (`update_atom_names_in_entries.py`) is still sequential:
each entry copies files from archive, may update several formats (mmCIF, STR, CS, MR), and appends to
shared summary/detail CSVs and a single log file. Parallelizing pt4a is feasible but needs more care
(aggregating results, isolated working directories, and safer failure handling on writes).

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

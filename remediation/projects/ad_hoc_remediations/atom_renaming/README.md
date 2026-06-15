Atom renaming remediation
-------------------------

### Background

This project updates CCD atom names across the wwPDB data ecosystem from an input
mapping spreadsheet (`data/atom_mapping.csv`). It is based on the peptide-backbone
remediation pattern: Gemmi for edits, `mmCIFUtil` reformat, dict checks, CVS commit,
then entry archive copy.

Audit metadata is configured in `audit_config.py` (PDBe, DH, *Modify atom id*).

### Input data

| File | Purpose |
|------|---------|
| `data/atom_mapping.csv` | Full mapping input (all CCDs to attempt) |
| `data/output_summaries/atom_mapping_applied.csv` | Written by CCD step (pt1); **committed to git** — comp_ids that passed CCD remediation; used by PRD and entry steps |

Expected columns: `comp_id`, `atom_id`, `new_atom_id`, optional `comments`.

### Operational guides

| Guide | Who | File |
|-------|-----|------|
| CCD CVS (pt1–pt3) + archive | PDBe | [GUIDE_PDBE_CCD_CVS.md](GUIDE_PDBE_CCD_CVS.md) |
| Entry updates (pt4–pt5) | PDBe + other sites | [GUIDE_ENTRY_UPDATES.md](GUIDE_ENTRY_UPDATES.md) |

---

## Script reference (pt1–pt5)

### Script details

| Script | Input | Output / logs |
|--------|-------|----------------|
| `update_atom_naming_in_ccds.py` | `atom_mapping.csv` | `data/updated_ccds/`, `atom_mapping_applied.csv`, `atom_rename_ccd_detail.csv`, `atom_rename_ccd_summary.csv`, `data/logs/update_atom_naming_in_ccds.log` |
| `update_atom_names_in_prds.py` | `atom_mapping_applied.csv` | `data/updated_prds/`, `atom_rename_prd_detail.csv`, `atom_rename_prd_summary.csv`, `data/logs/update_atom_names_in_prds.log` |
| `update_atom_names_in_entries.py` | `atom_mapping_applied.csv` | `data/updated_entries/`, `atom_rename_entry_detail.csv`, `atom_rename_entry_summary.csv`, `data/logs/update_atom_names_in_entries.log` |
| `run_checks.py` | `--type CCD\|PRD\|MMCIF\|ALL`; for MMCIF also `--checks dict\|misc\|all` (default `all`) | Dict and/or misc logs in `data/check_output_files/` |
| `create_lists_to_cvs_commit.py` | CCD/PRD summaries | `data/cvs_to_commit_file_lists/*.txt` (CCDs with status `updated` only) |
| `commit_ccds_to_cvs.py` | `--list_file` | `data/cvs_commit_logs/ccd_cvs_commit_output.log` |
| `commit_prds_to_cvs.py` | PRD commit lists | `data/cvs_commit_logs/prd_*.log` |
| `add_updated_entry_files_to_archive.py` | entry summary | Dry run or `--copy_to_archive`; writes `atom_rename_archive_copy_summary.csv` + OK/FAILED summary |

### Behaviour notes

- **CCD:** all-or-nothing per comp_id; conflicts skip the CCD file and exclude it from `atom_mapping_applied.csv`. Renames that would change `type_symbol` (e.g. `N4`→`O4`) are rejected in pt1.
- **PRD / entries:** evaluate before write; obsolete-atom gate makes re-runs idempotent on entries. Entry updates strip CIF quotes from atom_id fields before matching (same as pt1).
- **Category lists:** `data/cif_items_to_update/*.csv` drive which mmCIF items are updated

### Local testing (no OneDep)

See `local_dev/test_4du.py` and `local_dev/atom_renaming_working_doc.md` (gitignored).

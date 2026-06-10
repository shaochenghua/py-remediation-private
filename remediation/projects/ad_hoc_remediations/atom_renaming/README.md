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
| `data/output_summaries/atom_mapping_applied.csv` | Written by CCD step — comp_ids that passed CCD remediation; used by PRD and entry steps |

Expected columns: `comp_id`, `atom_id`, `new_atom_id`, optional `new_alt_atom_id`, optional `comments`.

### Performing atom renaming — other sites (after CVS sync)

1. `cd py-remediation/remediation/projects/ad_hoc_remediations/atom_renaming`
2. Place `data/atom_mapping.csv` (or use applied mapping from PDBe if provided)
3. `bash run_remediation.sh` — updates entries only, using `atom_mapping_applied.csv`
4. Review logs in `data/logs/` and summaries in `data/output_summaries/`
5. Dry run archive copy: `python add_updated_entry_files_to_archive.py`
6. Copy to archive: `python add_updated_entry_files_to_archive.py --copy_to_archive > data/check_output_files/archive_copy.log`
7. Re-release affected entries

### Performing atom renaming — PDBe leads (pt1–pt5)

**pt1** — update dictionaries and build commit lists:

`bash run_remediation_pdbe_only_pt1.sh`

Runs: CCD update → PRD update → dict checks → `create_lists_to_cvs_commit.py`

**pt2** — copy updated CCD/PRD files into local CVS checkout

**pt3** — commit to remote CVS (`commit_ccds_to_cvs.py`, `commit_prds_to_cvs.py`)

**pt4** — update entries + checks (`update_atom_names_in_entries.py` uses applied mapping)

**pt5** — archive copy (dry run first, then `--copy_to_archive`)

### Script details

| Script | Input | Output / logs |
|--------|-------|----------------|
| `update_atom_naming_in_ccds.py` | `atom_mapping.csv` | `data/updated_ccds/`, `atom_mapping_applied.csv`, `atom_rename_ccd_detail.csv`, `atom_rename_ccd_summary.csv`, `data/logs/update_atom_naming_in_ccds.log` |
| `update_atom_names_in_prds.py` | `atom_mapping_applied.csv` | `data/updated_prds/`, `atom_rename_prd_detail.csv`, `atom_rename_prd_summary.csv`, `data/logs/update_atom_names_in_prds.log` |
| `update_atom_names_in_entries.py` | `atom_mapping_applied.csv` | `data/updated_entries/`, `atom_rename_entry_detail.csv`, `atom_rename_entry_summary.csv`, `data/logs/update_atom_names_in_entries.log` |
| `run_checks.py` | `--type CCD\|PRD\|MMCIF\|ALL` | Dict (+ misc for mmCIF) logs in `data/check_output_files/` |
| `create_lists_to_cvs_commit.py` | CCD/PRD summaries | `data/cvs_to_commit_file_lists/*.txt` (CCDs with status `updated` only) |
| `commit_ccds_to_cvs.py` | `--list_file` | `data/cvs_commit_logs/ccd_cvs_commit_output.log` |
| `commit_prds_to_cvs.py` | PRD commit lists | `data/cvs_commit_logs/prd_*.log` |
| `add_updated_entry_files_to_archive.py` | entry summary | Dry run by default; `--copy_to_archive` to copy |

### Behaviour notes

- **CCD:** all-or-nothing per comp_id; conflicts skip the CCD file and exclude it from `atom_mapping_applied.csv`
- **PRD / entries:** evaluate before write; obsolete-atom gate makes re-runs idempotent on entries
- **Category lists:** `data/cif_items_to_update/*.csv` drive which mmCIF items are updated

### Local testing (no OneDep)

See `local_dev/test_4du.py` and `local_dev/atom_renaming_working_doc.md` (gitignored).

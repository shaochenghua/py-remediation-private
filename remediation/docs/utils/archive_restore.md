# Archive Restore Utility

## Overview

The archive restore utility (`restore_archive_from_previous.py`) rolls back a bad archive
file by copying an **earlier `.V*` version** to the **next** version. This follows the
standard wwPDB archive pattern: versions are appended, not deleted.

**Example:** after a bad remediation copy created model V18, copy V17 to V19 so the
latest model is again the pre-remediation content. V18 remains on disk but is no longer
`latest`.

The utility uses `remediation.utils.mmcif.mmcifHandling` and the same PathInfo /
`copy_output_to_next_*` methods as pt5 archive copy and `py-wwpdb_scripts` remediation
scripts.

## Supported file types

| Type | Archive content | mmcifHandling methods |
|------|-----------------|------------------------|
| `model` | Model mmCIF | `get_latest_model`, `get_next_model`, `copy_output_to_next_model` |
| `str` | NMR combined structure | `get_latest_str`, `get_next_str`, `copy_output_to_next_str` |
| `cs` | Chemical shifts (pdbx) | `get_latest_cs`, `get_next_cs`, `copy_output_to_next_cs` |
| `mr` | Molecular restraints | `get_latest_mr`, `get_next_mr`, `copy_output_to_next_mr` |

By default only **model** is restored. Use `--include-from-summary` or `--file-types`
for NMR auxiliary files.

## Requirements

- OneDep production environment (PathInfo, archive paths, `killAllWF`)
- Python packages: `pandas`, `wwpdb.apps.wf_engine`, `remediation.utils.mmcif`
- Write access to deposition archive directories
- Active workflows on target entries should be killed before restore (handled when applying)

## Command-line usage

Run from the py-remediation repo root or any directory where `remediation` is importable.

### Dry run — single entry

```bash
python remediation/utils/restore_archive_from_previous.py -e D_1000223683
```

### Dry run — entry list

```bash
python remediation/utils/restore_archive_from_previous.py \
  --entry-list entries_to_restore.txt
```

### Parse deposition IDs from an archive copy log

Useful when pt5 (or similar) printed a summary line like `OK (448): D_..., D_...`:

```bash
python remediation/utils/restore_archive_from_previous.py \
  --from-archive-copy-log /path/to/ssh_log.txt
```

### Apply restore to archive

```bash
python remediation/utils/restore_archive_from_previous.py \
  --entry-list entries_to_restore.txt \
  --restore_to_archive
```

Always dry-run first and inspect paths printed for a few entries.

### Restore model plus auxiliary files from a project summary CSV

When a remediation project tracked which file types were updated (e.g.
`atom_rename_entry_summary.csv` with `mmcif_status`, `str_status`, …):

```bash
python remediation/utils/restore_archive_from_previous.py \
  --entry-list entries_to_restore.txt \
  --summary-csv data/output_summaries/atom_rename_entry_summary.csv \
  --include-from-summary \
  --output-summary archive_restore_summary.csv \
  --restore_to_archive
```

### Explicit file types for all entries

```bash
python remediation/utils/restore_archive_from_previous.py \
  -e D_1292118040 \
  --file-types model,str,mr \
  --restore_to_archive
```

### Go back more than one version

If the good file is two versions behind latest:

```bash
python remediation/utils/restore_archive_from_previous.py \
  -e D_1000223683 \
  --versions-back 2
```

## CLI reference

| Option | Description |
|--------|-------------|
| `-e`, `--entry` | Single deposition ID |
| `--entry-list` | Text file, one ID per line (`#` comments allowed) |
| `--from-archive-copy-log` | Extract IDs from `OK (N): D_..., ...` line |
| `--summary-csv` | Project summary CSV path |
| `--summary-entry-col` | Entry ID column (default: `entry_id`) |
| `--summary-updated-status` | Value meaning “was updated” (default: `updated`) |
| `--include-from-summary` | Also restore STR/CS/MR when summary columns say updated |
| `--file-types` | Comma-separated types for **all** entries (`model,str,cs,mr`) |
| `--versions-back` | Source = latest minus N (default: `1`) |
| `--workflow-killer` | Name passed to `killAllWF` (default: `ArchiveRestoreKiller`) |
| `--output-summary` | Write results CSV |
| `--restore_to_archive` | Apply changes (default is dry run) |

## Programmatic usage

```python
from remediation.utils.restore_archive_from_previous import (
    restore_entry,
    restore_entries,
    load_entry_ids,
    write_summary_csv,
)

# Single entry, dry run
rows = restore_entry("D_1000223683", apply=False)
for row in rows:
    print(row["file_type"], row["status"], row["message"])

# Batch apply
entry_ids = load_entry_ids(entry_list_path="entries.txt")
rows = restore_entries(
    entry_ids,
    include_from_summary=True,
    summary_df=summary_df,  # pandas DataFrame
    apply=True,
)
write_summary_csv(rows, "archive_restore_summary.csv")
```

## Result statuses

Each row in the output summary has:

| Column | Meaning |
|--------|---------|
| `entry_id` | Deposition ID |
| `file_type` | `model`, `str`, `cs`, or `mr` |
| `status` | `planned`, `ok`, or error code |
| `latest_path` | Current latest archive path |
| `source_path` | Path copied from (previous version) |
| `dest_path` | Next version path written (apply only) |
| `message` | Human-readable detail |

| Status | Meaning |
|--------|---------|
| `planned` | Dry run — copy would succeed |
| `ok` | Restored to next version |
| `missing_latest` | No latest file on disk |
| `missing_source` | Previous version file not found |
| `no_source_version` | `--versions-back` too large |
| `workflow_kill_failed` | `killAllWF` did not return OK |
| `copy_failed` | `copy_output_to_next_*` returned False |

## Important considerations

1. **Dry run first** — default mode only prints planned copies; no archive changes.
2. **Do not delete bad versions** — append a new good version instead; OneDep expects monotonic `.V*`.
3. **Workflow kill** — applying runs `killAllWF` once per entry before copying.
4. **Per-file-type versioning** — model, STR, CS, and MR have independent version numbers; each is restored separately.
5. **Summary CSV coupling** — `--include-from-summary` uses columns `mmcif_status`, `str_status`, `cs_status`, `mr_status` with value `updated` by default. Override with `--summary-updated-status` if your project uses different labels.

## Typical remediation workflow

1. Identify entries with bad archive copies (project log or entry list).
2. Dry-run restore for a sample entry; confirm source/dest paths and version numbers.
3. Dry-run the full batch; review summary CSV.
4. Apply `--restore_to_archive`.
5. Re-run the remediation update step and archive copy with fixed code/data.
6. Re-release.

## Related modules

- **[mmCIF Utilities](mmcif.md)** — `mmcifHandling` class used for path resolution and copy
- **Atom renaming cleanup wrapper** — `projects/ad_hoc_remediations/atom_renaming/data/cleanup_20260615/restore_archive_model_from_previous.py` (project-specific defaults)

## Example: atom renaming rollback

After a bad pt5 batch for atom renaming:

```bash
cd remediation/projects/ad_hoc_remediations/atom_renaming

python data/cleanup_20260615/restore_archive_model_from_previous.py \
  --include-from-summary \
  --restore_to_archive
```

That wrapper supplies default paths to the entry list and summary CSV for that project.

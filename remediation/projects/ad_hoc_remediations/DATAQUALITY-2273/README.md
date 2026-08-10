# DATAQUALITY-2273 — `status_code_sf` vs missing public SF

Entries where `_pdbx_database_status.status_code_sf` is `REL` but no structure factors appear in the public archive. Spot checks show a mix of:

1. **No SF in the OneDep archive** — status is wrong; clear SF status on the model
2. **SF present in the OneDep archive but never released** — leave the model alone; release SF manually

RelMod re-release is **out of scope**.

## Requirements

- OneDep environment activated (`wwpdb.scripts.mmCIF_handling`, `database_handling`, archive access)

## Usage

Dry-run (default — classifies entries, does **not** write):

```bash
python fix_status_code_sf.py --entry_file list.txt
```

If `list.txt` is next to the script, `--entry_file` can be omitted:

```bash
python fix_status_code_sf.py
```

Write next model archive version for no-SF entries:

```bash
python fix_status_code_sf.py --entry_file list.txt --write
```

Optional comma-separated IDs and output directory:

```bash
python fix_status_code_sf.py --entry_list "1dxr,1dyp" --dry-run --output-dir ./output
```

## Behaviour

For each PDB ID (or depID):

1. Resolve depID and locate the latest model / SF via `mmCIF_handling`
2. If **SF exists** in the OneDep archive → record for **manual SF release** (no model edit)
3. If **SF is missing**:
   - Set `_pdbx_database_status.status_code_sf` to `?`
   - Set `_pdbx_database_status.date_of_sf_release` to `?` when that attribute is present and non-null
   - With `--write`, write the next model archive version

## Output

Timestamped files under `--output-dir` (default: current directory):

| File | Description |
|------|-------------|
| `fix_status_code_sf_results_<ts>.csv` | Per-entry details |
| `needs_manual_sf_release_<ts>.txt` | SF present in archive — release manually (`entry_id<TAB>depid<TAB>reason`) |
| `no_sf_status_updated_<ts>.txt` | No SF — status cleared / dry-run planned |
| `failed_<ts>.txt` | Failures |
| `fix_status_code_sf_<ts>.log` | Full processing log |

### Status values

| status | meaning |
|--------|---------|
| `needs_manual_sf_release` | SF found in OneDep archive |
| `no_sf_updated` | No SF; status fields cleared (or would be, in dry-run) |
| `skipped` | No SF; fields already `?` / null |
| `failed` | Missing model, resolve error, etc. |

`written` is `Y` (next model version written), `dry-run`, or `N`.

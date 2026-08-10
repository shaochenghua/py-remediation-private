# DATAQUALITY-2273 — `status_code_sf` vs missing public SF

Entries where `_pdbx_database_status.status_code_sf` is `REL` but no structure factors appear in the public archive. Spot checks show a mix of:

1. **No SF in the OneDep archive** — status is wrong; clear SF status on the model
2. **SF present in the OneDep archive but never released** — leave the model alone; release SF manually

RelMod re-release is **out of scope** for the status script (done separately).

## Scripts

| Script | Purpose |
|--------|---------|
| `fix_status_code_sf.py` | Classify SF presence; clear `status_code_sf` / `date_of_sf_release` when SF is absent |
| `fix_sf_split_categories.py` | Fix RelMod-blocked SFs with non-contiguous `_reflns` (and any other split pair-categories) |
| `fix_blocked_other_sf_local.py` | Local one-off: repair `1qlb` / `2izq` SF → `blocked_other/*.V2` |
| `clear_sf_status_unrecoverable.py` | Force-clear SF status for truncated/empty SF (`1e5i`, `1e9l`, `1gy1`) |

## Requirements

- OneDep environment activated (`wwpdb.scripts.mmCIF_handling`, `database_handling`, archive access)
- `gemmi` (for `fix_sf_split_categories.py`)

---

## 1. Status-code remediation

Dry-run (default):

```bash
python fix_status_code_sf.py --entry_file list.txt
```

Write next model archive version for no-SF entries:

```bash
python fix_status_code_sf.py --entry_file list.txt --write
```

For each PDB ID: if SF exists in the OneDep archive → list for manual SF release; if missing → set `status_code_sf` and `date_of_sf_release` (when present) to `?`.

---

## 2. Split-category SF fix (RelMod BLOCKED)

After SF re-release, RelMod may report `Duplicate category name reflns`. That is usually **not** a true duplicate category — `_reflns.*` items are interleaved with other categories (see `example/` V1 vs V4). Items for each category must be contiguous.

### Blocked entry lists (from `re-release_initial_log.txt`)

| File | Count | Notes |
|------|------:|-------|
| `blocked_entries.txt` | 65 | All BLOCKED (`pdb`, `depid`, `issue`) |
| `blocked_split_reflns.txt` | 60 | `Duplicate category name reflns` — handled by the fix script |
| `blocked_other.txt` | 5 | Other syntax / data-value errors — **not** handled here (`1qlb`, `1e5i`, `1e9l`, `1gy1`, `2izq`) |

### Usage

```bash
# Dry-run
python fix_sf_split_categories.py --entry_file blocked_split_reflns.txt

# Write next SF archive version
python fix_sf_split_categories.py --entry_file blocked_split_reflns.txt --write
```

Local test against the example:

```bash
python fix_sf_split_categories.py \
  --input-file example/D_1290035089_sf_P1.cif.V1 \
  --output-file /tmp/fixed.cif --write
```

### Behaviour

1. Detect non-contiguous pair-categories in the latest SF
2. Rebuild the CIF via gemmi mmCIF categories (contiguous pairs/loops)
3. With `--write`, copy to the next SF archive version

Then re-run RelMod SF re-release for the fixed entries.

---

## 3. Other blocked SF issues

From `blocked_other_details.txt` / `blocked_other/`:

| Entry | Issue | Action |
|-------|--------|--------|
| `1qlb` | `_refln` tags mangled into data rows | Fixed → `blocked_other/D_1290004041_sf_P1.cif.V2` (re-upload manually) |
| `2izq` | 3 rows with `l=0` glued to intensity | Fixed → `blocked_other/D_1290029500_sf_P1.cif.V2` (re-upload manually) |
| `1e5i`, `1e9l`, `1gy1` | Truncated / empty SF (not recoverable) | Clear model SF status as absent |

```bash
python clear_sf_status_unrecoverable.py --entry_file unrecoverable_sf.txt
python clear_sf_status_unrecoverable.py --entry_file unrecoverable_sf.txt --write
```

This always clears `status_code_sf` / `date_of_sf_release` (does not check archive SF presence).

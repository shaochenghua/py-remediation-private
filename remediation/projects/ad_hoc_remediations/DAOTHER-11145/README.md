# DAOTHER-11145 — recover rolled-back based-on-previous coordinates

On coordinate re-upload, based-on-previous merged metadata into tempdep
`model_P1.cif.V1` (the previous model) and deposited those old coordinates.
The new upload was converted, then discarded (DAOTHER-11144).

This script rebuilds the file that should have been deposited and writes it as
the **next archive model version**. Annotators then reprocess from the start of
the annotation pipeline.

## What is written

For each deposition ID:

1. Fingerprint `_atom_site` on:
   - latest archive `model`
   - latest deposit-ui `model-upload-convert` (fallback: `model-upload`)
   - original `model-upload` V1 (fallback: `model` V1)
2. Skip unless archive still matches the original/V1 coordinates and **not**
   the latest convert
3. Build recovered mmCIF from the rolled-back **archive V1**:
   - always replace `_atom_site` from convert
   - never replace `_entity` (keep V1 names / src-linked ids)
   - replace `_struct_asym`, `_entity_poly`, `_entity_poly_seq`, and
     `_pdbx_poly_seq_scheme` from convert **only when they differ** and the
     chain→entity mapping still matches V1
   - if that mapping was remapped (convert entity ids are a different
     assignment), keep V1 entity tables and rewrite
     `atom_site.label_entity_id` onto the V1 `_struct_asym` map
   - copy convert secondary-structure and `_pdbx_unobs_or_zero_occ_atoms`
     when present (`_struct_conn` is left on V1; annotation rebuilds it)
   - all other categories stay from V1 (EM assembly, `_entity_src_gen`,
     depUI flags, depositor seq info, authors, …)
4. With `--write`, copy that file to archive `Vnext`

Default is dry-run. `--force` writes even when the fingerprint is inconclusive.

## Requirements

- `gemmi`
- OneDep environment (`wwpdb.scripts.mmCIF_handling`, PathInfo, archive access)
  for batch archive runs
- `tqdm` optional

Local `--convert-file` / `--archive-file` needs only Python 3 and `gemmi`.

## Usage

Activate the OneDep site environment, then run on a host that can see
deposit-ui and archive.

### Dry-run (default)

```bash
python recover_based_on_previous_coords.py --entry_file affected_entries.txt
```

### Write next archive model versions

```bash
python recover_based_on_previous_coords.py --entry_file affected_entries.txt --write
```

Then restart annotation from the beginning in WFM.

### One deposition

```bash
python recover_based_on_previous_coords.py --entry_list D_1292161768 --write
```

### Local files (no archive)

```bash
python recover_based_on_previous_coords.py \
  --convert-file D_1292161768_model-upload-convert_P1.cif.V3 \
  --archive-file D_1292161768_model-deposit_P1.cif.V1 \
  --output-file /tmp/D_1292161768_recovered.cif \
  --write
```

## Inspect candidates (read-only)

Fingerprint hashes fail after annotation. Use this before `--write` on
scan `CANDIDATE` / recovery `skipped` rows.

It compares `_atom_site` on three files:

| Role | File |
|------|------|
| current | latest archive `model` (else latest tempdep `model`) |
| convert | latest `model-upload-convert` (else latest `model-upload`) |
| old | `model-upload` V1 |

It checks (1) whether convert-only / V1-only atom identities are in the
current file, (2) which file the current xyz are closer to, (3) whether
the convert xyz themselves are still present. Hydrogens are skipped.

```bash
python inspect_based_on_previous_coords.py --entry_list D_1292147278,D_1292149752,D_1292149833,D_1292158406
```

| `verdict` | `action` |
|-----------|----------|
| `NOT_AFFECTED` | `skip` |
| `AFFECTED` and current is archive | `recover` — then recovery `--write` for that ID, if locked PROC/AUTH/HPUB/REL |
| `AFFECTED` and current is tempdep / no archive | `depositor_reupload` |
| `INCONCLUSIVE` | `inspect` |

Do not pass `action=recover` IDs to recovery `--write` if they are unlocked or WDRN.

## Input list

`affected_entries.txt` is one `D_` ID per line (`#` comments allowed). A scan
CSV with a `dep_set_id` column also works.

## Output

Each run writes timestamped files in the current directory:

- `recover_based_on_previous_coords_YYYYMMDD_HHMMSS.log`
- `recover_based_on_previous_coords_results_YYYYMMDD_HHMMSS.csv`

| Column | Meaning |
|--------|---------|
| `status` | `updated`, `skipped`, or `failed` |
| `n_atoms_*` / `coord_sig_*` | fingerprints for old / convert / archive |
| `categories_copied` | convert categories actually copied (varies per entry) |
| `written` | `Y` only when `--write` created archive `Vnext` |

## Tests

From this directory:

```bash
python -m unittest tests.test_recover_based_on_previous_coords tests.test_inspect_based_on_previous_coords -v
```

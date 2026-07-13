# SF Space Group Harmonize

Ad-hoc remediation script to copy `_symmetry.space_group_name_H-M` (and `_symmetry.Int_Tables_number` when present in both files) from the latest archive model file into the latest archive structure-factor (SF) file when the values differ.

## Requirements

- OneDep environment activated (archive access via `PathInfo` / `mmCIF_handling`)
- `mmcif` Python package (`IoAdapterCore`)

## Usage

Dry-run (default — reports what would change, does **not** write):

```bash
python sf_space_group_harmonize.py --depids "D_1290036435, D_1290054982"
```

Write next SF archive version (`…_sf_P1.cif.V<next>`):

```bash
python sf_space_group_harmonize.py --depids "D_1290036435,D_1290054982" --write
```

Optional output directory for CSV / summary / log files:

```bash
python sf_space_group_harmonize.py --depids "D_1290036435, D_1290054982" --dry-run --output-dir ./output
```

### Input

`--depids` accepts deposition IDs separated by comma or comma-space, for example:

```text
D_1200005536, D_1200005540, D_1000220974
```

## Behaviour

For each deposition ID:

1. Retrieve latest model (`…_model_P1.cif.V<ordinal>`) and latest SF (`…_sf_P1.cif.V<ordinal>`)
2. Compare `_symmetry.space_group_name_H-M`
3. If different, set the SF value from the model
4. If `_symmetry.Int_Tables_number` is present in **both** files and differs, copy the model value into the SF
5. Edge cases (missing category/attribute, multi-row symmetry, missing files): **skip with a warning** and record as failed in the CSV
6. Already matching values: recorded as skipped

Re-release via RelMod is **out of scope**.

## Output

Timestamped files are written under `--output-dir` (default: current directory):

| File | Description |
|------|-------------|
| `sf_space_group_harmonize_results_<ts>.csv` | Per-entry details |
| `sf_space_group_harmonize_worked_<ts>.txt` | Worked / dry-run planned updates (`depid<TAB>reason`) |
| `sf_space_group_harmonize_failed_<ts>.txt` | Failures (`depid<TAB>reason`) |
| `sf_space_group_harmonize_<ts>.log` | Full processing log |

### CSV columns

`depid`, `status`, `model_file`, `sf_file`, `model_space_group`, `sf_space_group_old`, `sf_space_group_new`, `model_int_tables_number`, `sf_int_tables_number_old`, `sf_int_tables_number_new`, `space_group_updated`, `int_tables_updated`, `written`, `output_path`, `reason`

### Status values

| status | meaning |
|--------|---------|
| `updated` | Values differed; change applied in memory (and written if `--write`) |
| `skipped` | Values already match |
| `failed` | Edge case / missing files / error |

`written` is `Y` (archive next version written), `dry-run`, or `N`.

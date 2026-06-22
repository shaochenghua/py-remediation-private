# NMR Method Remediation Script

This script processes mmCIF files to remediate NMR method classifications in the `_pdbx_nmr_refine.method` field. It applies standardized method names based on keyword matching and handles missing method values using a CSV mapping file.

## Installation

1. Install the required dependencies:

```bash
pip install -r requirements.txt
```

Or install manually:

```bash
pip install pandas gemmi tqdm
```

The script also requires `wwpdb` packages (`mmCIFUtil`, `mmCIF_handling`, `WfDbApi`) available in the remediation environment.

## Usage

### Single file processing

Process a local mmCIF file for testing. Writes an incremented version file (e.g. V7 → V8).

```bash
python nmr_method_remediation.py -i input/D_1292149805_model_P1.cif.V7
```

### Batch processing from a depid list file

Process multiple entries from a text file containing one deposition ID per row:

```bash
python nmr_method_remediation.py input/nmr_method_test_list_PDBE.txt
```

**Input file format:**

```
D_1292149805
D_1292149806
D_1292149807
# Comments start with #
```

Pre-generated test lists by process site are available in `input/`:

- `input/nmr_method_test_list_BNL.txt`
- `input/nmr_method_test_list_RCSB.txt`
- `input/nmr_method_test_list_PDBE.txt`
- `input/nmr_method_test_list_PDBJ.txt`

### Batch processing from database by process site

Fetch depids from `da_internal_combine` and process all matching NMR entries at a given site:

```bash
python nmr_method_remediation.py --process-site PDBE
```

Short form:

```bash
python nmr_method_remediation.py -s BNL
```

This runs the following query (with `process_site` set to the given value):

```sql
SELECT a.Structure_ID, a.process_site, a.status_code, b.method
FROM da_internal_combine.rcsb_status a, da_internal_combine.exptl b
WHERE a.structure_id = b.structure_id
AND b.method IN ('SOLUTION NMR', 'SOLID-STATE NMR')
AND a.status_code NOT IN ('OBS', 'POLC', 'WDRN')
AND a.process_site = '<process_site>'
ORDER BY a.process_site
```

`Structure_ID` values from the query are used as depids for remediation.

**Note:** Specify either a depid list file or `--process-site`, not both.

## Features

- **Method classification**: Applies keyword-based rules to standardize NMR method names
- **CSV mapping**: Handles missing or null method values using `NMR_remediation_null_na_comb.csv`
- **Database lookup**: Optionally fetches depids by process site from `da_internal_combine`
- **Version management**: Creates new version files in the archive (e.g. V7 → V8)
- **Progress tracking**: Displays a `tqdm` progress bar during batch processing
- **Results CSV**: Records the outcome for every entry processed
- **Run summary**: Prints worked, skipped, and failed entry counts and lists to the console
- **Summary text files**: Writes worked, failed, and REL re-release depid lists to text files

## Method Classification

The script classifies methods into standardized categories:

- **Torsion angle dynamics simulated annealing** (torsion, angle, TAD, DYANA, CYANA, DIANA, CANDID)
- **Molecular dynamics simulated annealing** (molecular dynamic, MD, restrained, CNS)
- **Distance geometry simulated annealing** (simulated, distance, annealing, DG, SA, ARIA, XPLOR)

Depids listed in `NMR_remediation_null_na_comb.csv` use the `updated_method` value from that file instead of keyword classification.

## Input Files

### Required files

- **mmCIF files**: Structure files to be processed (from archive or local path with `-i`)
- **`NMR_remediation_null_na_comb.csv`**: Mapping file for missing method values (must be in the working directory)

### CSV mapping file format

```csv
depid,pdb_id,process_site,current_method,updated_method,notes
D_1000170007,103d,BNL,NULL,simulated annealing / molecular dynamics,https://...
D_1000170010,104d,BNL,NULL,simulated annealing / molecular dynamics,https://...
```

## Output

### Files generated

| File | Description |
|------|-------------|
| Updated mmCIF files | Remediated structure files written to the archive (batch) or as a new version file (single-file mode) |
| `nmr_remediation_results.csv` | Per-entry remediation outcome |
| `nmr_remediation_worked.txt` | One depid per line for successfully updated entries |
| `nmr_remediation_failed.txt` | Failed entries as `depid<TAB>reason` |
| `nmr_remediation_rel_rerelase.txt` | Updated entries already at REL status, as `depid<TAB>pdb_id` (for re-release via RelMod) |
| `nmr_remediation_log.txt` | Detailed processing log |

### Results CSV format

```csv
depid,updated,old_value,new_value,reason
D_1292149805,Y,DGSA-distance geometry simulated annealing,distance geometry simulated annealing,Method classification applied
D_1292149806,Y,? (missing field),simulated annealing / molecular dynamics,Method added from CSV mapping (field was missing)
D_1292149807,N,simulated annealing / molecular dynamics,simulated annealing / molecular dynamics,Value already matches target value from CSV mapping
D_9999999999,N,N/A,N/A,Model file not found or not accessible
```

`updated` is `Y` if the mmCIF file was changed, `N` otherwise.

### Possible reasons

| Reason | `updated` | Meaning |
|--------|-----------|---------|
| Method updated from CSV mapping | Y | Existing method replaced with CSV target value |
| Method added from CSV mapping (field was missing) | Y | Method field was missing and set from CSV |
| Method classification applied | Y | Method updated by keyword classification |
| Value already matches target value from CSV mapping | N | No change needed; CSV target already present |
| Value already matches classified target value | N | No change needed; classification produced same value |
| No pdbx_nmr_refine category | N | mmCIF has no `pdbx_nmr_refine` category |
| No method field found and not in CSV mapping | N | No method field and depid not in CSV |
| Model file not found or not accessible | N | Could not retrieve model file from archive |
| Error processing entry: … | N | Unexpected error during processing |

### Console summary

At the end of a run, a summary is printed to the console:

```
============================================================
NMR Remediation Summary
============================================================
Total processed: 170
Worked (updated): 45
Skipped (no change needed): 120
Failed: 5

Worked entries:
  D_1000170007
  ...

Failed entries:
  D_9999999999 - Model file not found or not accessible

REL entries requiring re-release: 12
REL entries (updated, need re-release):
  D_1000170007 (103d)
  ...
============================================================
```

Updated entries with `status_code = REL` in `da_internal_combine.rcsb_status` are written to `nmr_remediation_rel_rerelase.txt` for manual re-release through RelMod.

## How It Works

1. **Entry selection**: Reads depids from a list file, or queries `da_internal_combine` by process site
2. **File loading**: Retrieves the latest model mmCIF from the archive (or reads a local file with `-i`)
3. **CSV mapping**: Loads `NMR_remediation_null_na_comb.csv` once for the run
4. **Method processing**:
   - If depid is in the CSV mapping, compare current value to `updated_method` and update if needed
   - Otherwise apply keyword-based classification to the existing method value
5. **File updates**: Writes updated files to the next archive version when a change is made
6. **Reporting**: Writes results CSV, summary text files, and prints the run summary

## Troubleshooting

### Debug output

The script includes debug logging to help troubleshoot issues:

- Shows loaded CSV mapping keys
- Displays depid extraction from filenames
- Logs method field detection and processing

### Common issues

- **Missing method fields**: Handled automatically via CSV mapping when the depid is listed in `NMR_remediation_null_na_comb.csv`
- **DepID extraction**: Automatically extracts depid from filenames (everything before `_model`)
- **File permissions**: Ensure write access for output files and archive directories
- **Database access**: `--process-site` requires a configured `WfDbApi` connection to `da_internal_combine`

## Dependencies

- **pandas**: Data manipulation and CSV handling
- **tqdm**: Progress bar for batch processing
- **gemmi**: mmCIF file processing (optional, for advanced features)
- **mmCIFUtil / mmCIF_handling**: mmCIF file processing and archive access
- **WfDbApi**: Database queries for `--process-site` mode

---

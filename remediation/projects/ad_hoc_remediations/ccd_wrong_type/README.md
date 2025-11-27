# CCD Type Update Script

## Overview

This script (`update_ccd_type.py`) updates CCD (Chemical Component Dictionary) files with new values for `chem_comp.type` and `chem_comp.pdbx_type` fields based on information provided in a CSV file.

The script is designed to safely update CCD files in production, with support for local testing mode to verify changes before applying them to production files.

## Features

- **CSV-based updates**: Reads update instructions from a CSV file
- **Dual output modes**: 
  - **Local mode**: Outputs files to a local directory for testing/dry runs
  - **Production mode**: Writes updated files back to production paths
- **Validation**: Checks that old values in the CSV match the current values in the CCD files
- **Audit trail**: Automatically adds audit records to track changes
- **Error handling**: Continues processing remaining CCDs if individual updates fail
- **Empty value handling**: Skips empty new values with warnings
- **Log file output**: Automatically creates a detailed log file in the output directory
- **Flexible path configuration**: Can specify CCD root path directly or use config

## Requirements

- Python environment with OneDep/wwPDB libraries:
  - `wwpdb.io.file.mmCIFUtil`
  - `wwpdb.utils.config.ConfigInfo`
- Access to production environment (for reading/writing CCD files)
- CSV file with update instructions (see CSV Format section)

## CSV File Format

The CSV file must contain the following columns:

- `Component_ID`: The CCD identifier (e.g., "ATP", "BJF")
- `old_chem_comp.type`: Current/expected value of `chem_comp.type` (for validation)
- `new_chem_comp.type`: New value for `chem_comp.type` (empty values will be skipped)
- `old_chem_comp.pdbx_type`: Current/expected value of `chem_comp.pdbx_type` (for validation)
- `new_chem_comp.pdbx_type`: New value for `chem_comp.pdbx_type` (empty values will be skipped)
- Additional columns (e.g., `number_of_entries_affected`, `details`) are ignored but can be present

### Example CSV Row

```csv
Component_ID,old_chem_comp.type,new_chem_comp.type,old_chem_comp.pdbx_type,new_chem_comp.pdbx_type,...
BJF,NON-POLYMER,L-PEPTIDE LINKING,HETAIN,ATOMP,...
```

### Empty Values

If `new_chem_comp.type` or `new_chem_comp.pdbx_type` are empty in the CSV:
- The script will skip updating that field
- A warning will be logged
- If both fields are empty, the entire update for that CCD will be skipped

## Usage

### Basic Usage (Local Mode - for Testing)

```bash
python update_ccd_type.py \
  --csv_file ccds_with_ccd_type_to_update.csv \
  --annotator YOUR_NAME \
  --output_dir ./output \
  --output_mode local \
  --ccd_root_path "/nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3"
```

**Note**: If `SITE_CC_CVS_PATH` is configured in your environment, you can omit the `--ccd_root_path` argument.

### Production Mode (Actual Updates)

```bash
python update_ccd_type.py \
  --csv_file ccds_with_ccd_type_to_update.csv \
  --annotator YOUR_NAME \
  --output_dir /path/to/production \
  --output_mode production \
  --ccd_root_path "/nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3"
```

### Processing a Subset of CCDs

You can process only specific CCDs from the CSV using either:

**Command line list:**
```bash
python update_ccd_type.py \
  --csv_file ccds_with_ccd_type_to_update.csv \
  --ccd_list "BJF,TUK,DBU" \
  --annotator YOUR_NAME \
  --output_dir ./output \
  --output_mode local
```

**File with CCD list (one per line):**
```bash
python update_ccd_type.py \
  --csv_file ccds_with_ccd_type_to_update.csv \
  --ccd_list_file my_ccd_list.txt \
  --annotator YOUR_NAME \
  --output_dir ./output \
  --output_mode local
```

### Debug Mode

Add `-d` or `--debug` for verbose logging:

```bash
python update_ccd_type.py \
  -d \
  --csv_file ccds_with_ccd_type_to_update.csv \
  --annotator YOUR_NAME \
  --output_dir ./output \
  --output_mode local
```

## Command Line Arguments

| Argument | Required | Description |
|----------|----------|-------------|
| `--csv_file` | Yes | Path to CSV file containing update instructions |
| `--annotator` | Yes | Name of the annotator performing the update |
| `--output_dir` | Yes | Output directory (for local mode) or production path (for production mode) |
| `--output_mode` | No | Output mode: `local` (default) or `production` |
| `--siteID` | No | Site ID (default: `PDBE`) |
| `--ccd_root_path` | No | Root path to CCD directory (e.g., `/nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3`). If not provided, tries to get from config variable `SITE_CC_CVS_PATH` |
| `--ccd_list` | No | Comma-separated list of CCD IDs to process (optional, overrides CSV) |
| `--ccd_list_file` | No | File containing CCD IDs, one per line (optional, overrides CSV) |
| `-d, --debug` | No | Enable debug logging |

## Output Modes

### Local Mode (`--output_mode local`)

- **Purpose**: Testing and verification before production updates
- **Input**: Reads CCD files from production paths
- **Output**: Writes updated files to the specified `--output_dir` directory
- **Use case**: Review changes, verify updates are correct, perform dry runs

### Production Mode (`--output_mode production`)

- **Purpose**: Apply actual updates to production CCD files
- **Input**: Reads CCD files from production paths
- **Output**: Writes updated files back to production paths (overwrites original files)
- **Use case**: Final update after testing and verification

## What the Script Does

For each CCD in the CSV file:

1. **Reads the CCD file** from production path
2. **Validates old values** (if provided in CSV) match current values in the file
   - Logs warnings if mismatches are found but continues processing
3. **Checks for empty new values**
   - Skips empty fields with warnings
   - Skips entire update if both fields are empty
4. **Updates the fields**:
   - `chem_comp.type` (if new value provided)
   - `chem_comp.pdbx_type` (if new value provided)
   - `chem_comp.pdbx_modified_date` (always updated to today's date)
5. **Adds audit record** to `pdbx_chem_comp_audit` category with:
   - Component ID
   - Date (today)
   - Processing site
   - Action type: "Modify linking type"
   - Annotator name
   - Details: "DATAQUALITY-1962"
6. **Writes the updated file** to output location

## Logging

The script provides detailed logging to both console and a log file:

- **Console output**: Real-time progress and status messages
- **Log file**: Complete log saved to `update_ccd_type_YYYYMMDD_HHMMSS.log` in the output directory
- **Log levels**:
  - **INFO**: Successful updates, processing status
  - **WARNING**: Value mismatches, empty values, skipped updates
  - **ERROR**: File not found, processing failures
  - **DEBUG**: Detailed information (when `-d` flag is used)

The log file contains timestamps for each entry and includes all console output. At the end, a summary is printed to both console and log file:
```
============================================================
Processing complete:
  Success: 150
  Errors:  5
  Total:   155
============================================================
Log file saved to: ./output/update_ccd_type_20241127_143022.log
```

## Workflow Recommendation

1. **Test in Local Mode First**
   ```bash
   python update_ccd_type.py \
     --csv_file ccds_with_ccd_type_to_update.csv \
     --annotator YOUR_NAME \
     --output_dir ./test_output \
     --output_mode local \
     --ccd_root_path "/nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3"
   ```

2. **Review Output Files**
   - Check the generated files in `./test_output`
   - Verify the updates are correct
   - Review the log file (`update_ccd_type_*.log`) for detailed information about successes, warnings, and errors

3. **Process a Small Subset** (optional)
   ```bash
   python update_ccd_type.py \
     --csv_file ccds_with_ccd_type_to_update.csv \
     --ccd_list "BJF,TUK" \
     --annotator YOUR_NAME \
     --output_dir ./test_output \
     --output_mode local \
     --ccd_root_path "/nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3"
   ```

4. **Apply to Production** (when ready)
   ```bash
   python update_ccd_type.py \
     --csv_file ccds_with_ccd_type_to_update.csv \
     --annotator YOUR_NAME \
     --output_dir /path/to/production \
     --output_mode production \
     --ccd_root_path "/nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3"
   ```

## Error Handling

The script is designed to be robust:

- **Missing files**: Logs error and continues with next CCD
- **Value mismatches**: Logs warning but continues (allows for case sensitivity differences)
- **Empty values**: Skips with warning
- **Processing errors**: Logs error and continues with remaining CCDs

All errors are logged, and a summary is provided at the end.

## Notes

- The script reads from production paths regardless of output mode (you can only run this in production anyway)
- **CCD file path structure**:
  - **3-character CCD IDs** (e.g., `A1G`): Uses first letter → `/A/A1G/A1G.cif`
  - **5-character CCD IDs** (e.g., `A1H2D`): Uses last two letters → `/2D/A1H2D/A1H2D.cif`
- The script automatically creates output directories if they don't exist (for local mode)
- Audit records are always added to track who made the change and when
- The `pdbx_modified_date` field is always updated to today's date
- A detailed log file is automatically created in the output directory with all processing details

## Related Scripts

- `synonyms.py`: Similar script for updating CCD synonyms (reference implementation)
- `dlccd.py`: Script for downloading CCD files (download-only)

## Support

For issues or questions, check:
- Log file in output directory for detailed error messages and processing history
- CSV file format matches expected structure
- Production environment access and permissions
- OneDep library availability
- CCD root path is correctly specified (use `--ccd_root_path` if config variable is not set)
- CCD ID length matches expected path structure (3 or 5 characters)


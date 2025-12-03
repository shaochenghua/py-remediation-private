# CVS Commit Script

## Overview

This script (`commit_ccds_to_cvs.py`) commits CCD (Chemical Component Dictionary) files to CVS (Central Versioning System) repository. It is designed to be used after `update_ccd_type.py` to commit the updated CCD files to CVS.

The script supports multiple input methods, comprehensive logging, and includes a dry-run mode for safe testing before actual commits.

## Features

- **Multiple input methods**: 
  - Comma-separated list of CCD IDs
  - File containing CCD IDs (one per line)
  - Folder containing CCD `.cif` files (automatically extracts CCD IDs)
  - Can combine multiple input methods
- **Dry-run mode**: Test commits without actually committing to CVS
- **Comprehensive logging**: Detailed logs to both console and file
- **Summary CSV**: Generates a report showing success/failure for each CCD
- **Error handling**: Continues processing remaining CCDs if individual commits fail
- **Path validation**: Checks that files exist before attempting to commit
- **Flexible configuration**: Can specify CVS path directly or use config
- **Supports both 3-character and 5-character CCD IDs**: Automatically handles path structure

## Requirements

- Python environment with OneDep/wwPDB libraries:
  - `wwpdb.utils.config.ConfigInfoApp` (for getting CVS path from config)
  - `wwpdb.remediation.utils.cvs` (for CVS commit utilities, if py-remediation is installed)
- Access to production CVS repository
- CVS must be installed and accessible in the system PATH
- Files must already exist in the CVS working directory and be tracked by CVS

## Usage

### Basic Usage - Commit from List

```bash
python commit_ccds_to_cvs.py \
  --ccd_list "BJF,TUK,DBU" \
  --commit_message "Update CCD type fields"
```

### Commit from File

Create a text file with one CCD ID per line (e.g., `ccds_to_commit.txt`):
```
BJF
TUK
DBU
```

Then run:
```bash
python commit_ccds_to_cvs.py \
  --ccd_list_file ccds_to_commit.txt \
  --commit_message "Update CCD type fields"
```

### Commit from Folder (After update_ccd_type.py)

After running `update_ccd_type.py` in production mode, commit the updated files:

```bash
python commit_ccds_to_cvs.py \
  --ccd_folder /path/to/production \
  --commit_message "Update CCD type fields - DATAQUALITY-1962"
```

Or if you have a local output folder with `.cif` files:

```bash
python commit_ccds_to_cvs.py \
  --ccd_folder ./output \
  --commit_message "Update CCD type fields" \
  --cvs_path "/nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3"
```

### Dry-Run Mode (Recommended First Step)

**Always test with `--dry-run` first** to verify everything works before committing:

```bash
python commit_ccds_to_cvs.py \
  --ccd_list "BJF,TUK" \
  --commit_message "Update CCD type fields" \
  --dry-run
```

This will:
- Check that all files exist in CVS repository
- Show what would be committed
- Generate a summary CSV
- **Not actually commit anything**

### Combine Multiple Input Methods

You can combine different input methods - all unique CCD IDs will be collected:

```bash
python commit_ccds_to_cvs.py \
  --ccd_list "BJF,TUK" \
  --ccd_list_file more_ccds.txt \
  --commit_message "Update CCD type fields"
```

### With Custom Output Directory

```bash
python commit_ccds_to_cvs.py \
  --ccd_list "BJF,TUK,DBU" \
  --commit_message "Update CCD type fields" \
  --output_dir ./logs \
  --summary_csv commit_results.csv
```

### With Explicit CVS Path

If the CVS path cannot be obtained from config:

```bash
python commit_ccds_to_cvs.py \
  --ccd_list "BJF,TUK,DBU" \
  --commit_message "Update CCD type fields" \
  --cvs_path "/nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3"
```

### Debug Mode

For verbose logging:

```bash
python commit_ccds_to_cvs.py \
  -d \
  --ccd_list "BJF,TUK" \
  --commit_message "Update CCD type fields" \
  --dry-run
```

## Command Line Arguments

| Argument | Required | Description |
|----------|----------|-------------|
| `--commit_message` | Yes | Commit message for CVS |
| `--ccd_list` | No* | Comma-separated list of CCD IDs (e.g., `"BJF,TUK,DBU"`) |
| `--ccd_list_file` | No* | File containing CCD IDs, one per line |
| `--ccd_folder` | No* | Folder containing CCD `.cif` files (will find all `.cif` files) |
| `--cvs_path` | No | Path to CVS repository root (e.g., `/nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3`). If not provided, tries to get from config. |
| `--output_dir` | No | Output directory for logs and summary CSV (default: current directory) |
| `--summary_csv` | No | Filename for summary CSV (default: `cvs_commit_summary_YYYYMMDD_HHMMSS.csv`) |
| `--dry-run` | No | Dry run mode: simulate commits without actually committing to CVS |
| `-d, --debug` | No | Enable debug logging |

\* At least one of `--ccd_list`, `--ccd_list_file`, or `--ccd_folder` must be provided.

## Output Files

### Log File

A detailed log file is created in the output directory:
- **Filename**: `cvs_commit_YYYYMMDD_HHMMSS.log`
- **Location**: Specified by `--output_dir` (default: current directory)
- **Contents**: 
  - All commit attempts
  - Success/failure messages
  - Error details
  - Processing summary

### Summary CSV

A summary CSV report is generated showing the status of each CCD:
- **Filename**: `cvs_commit_summary_YYYYMMDD_HHMMSS.csv` (or custom name via `--summary_csv`)
- **Columns**:
  - `ccd_id`: The CCD identifier
  - `status`: `Success`, `Failed`, or `Would commit (dry-run)`
  - `error_message`: Error message if commit failed (empty if successful)

**Example CSV output:**
```csv
ccd_id,status,error_message
BJF,Success,
TUK,Success,
DBU,Failed,File not found in CVS repository: /path/to/DBU/DBU.cif
```

## Dry-Run Mode

The `--dry-run` flag allows you to test the script without actually committing files to CVS. This is **highly recommended** before running actual commits.

### What Dry-Run Does

- ✅ Validates that all CCD files exist in the CVS repository
- ✅ Shows the relative paths that would be committed
- ✅ Logs what would happen (with `[DRY RUN]` prefix)
- ✅ Generates a summary CSV showing which files would be committed successfully
- ❌ **Does NOT** actually run any CVS commit commands

### Dry-Run Output

In dry-run mode, the log will show:
```
[DRY RUN] Would commit CCD: BJF with message: 'Update CCD type fields'
[DRY RUN] File path: B/BJF/BJF.cif
```

And the summary CSV will show:
```csv
ccd_id,status,error_message
BJF,Would commit (dry-run),
```

## Workflow Recommendation

### Step 1: Update CCD Files

First, run `update_ccd_type.py` to update the CCD files:

```bash
python update_ccd_type.py \
  --csv_file ccds_with_ccd_type_to_update.csv \
  --annotator YOUR_NAME \
  --output_dir ./output \
  --output_mode production \
  --ccd_root_path "/nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3"
```

### Step 2: Test Commit (Dry-Run)

Test the commit process with a small subset:

```bash
python commit_ccds_to_cvs.py \
  --ccd_list "BJF,TUK" \
  --commit_message "Update CCD type fields - DATAQUALITY-1962" \
  --dry-run
```

Review the log file and summary CSV to ensure everything looks correct.

### Step 3: Commit All Files

Once satisfied with the dry-run results, commit all files:

```bash
# Option 1: From the output folder
python commit_ccds_to_cvs.py \
  --ccd_folder ./output \
  --commit_message "Update CCD type fields - DATAQUALITY-1962"

# Option 2: From a list file
python commit_ccds_to_cvs.py \
  --ccd_list_file all_updated_ccds.txt \
  --commit_message "Update CCD type fields - DATAQUALITY-1962"

# Option 3: From a comma-separated list
python commit_ccds_to_cvs.py \
  --ccd_list "BJF,TUK,DBU,..." \
  --commit_message "Update CCD type fields - DATAQUALITY-1962"
```

## CCD File Path Structure

The script automatically handles the CVS repository path structure:

- **3-character CCD IDs** (e.g., `BJF`): Uses first letter → `B/BJF/BJF.cif`
- **5-character CCD IDs** (e.g., `A1H2D`): Uses last two letters → `2D/A1H2D/A1H2D.cif`

## Error Handling

The script is designed to be robust:

- **Missing files**: Logs error and continues with next CCD
- **CVS commit failures**: Logs error and continues (with `suppress_errors=True`)
- **Invalid CCD IDs**: Skips with warning
- **Processing errors**: Logs error and continues with remaining CCDs

All errors are logged, and a summary is provided at the end showing:
- Number of successful commits
- Number of failed commits
- Total CCDs processed

## Troubleshooting

### Issue: "File not found in CVS repository"

**Possible causes:**
- CCD file doesn't exist in CVS working directory
- Incorrect CCD ID
- Path calculation error
- Files haven't been updated yet (run `update_ccd_type.py` first)

**Solution:**
- Verify file exists: Check the CVS repository path manually
- Ensure `update_ccd_type.py` was run in production mode first
- Check CCD ID format (should be uppercase, typically 3 or 5 characters)
- Use `--dry-run` to see what paths are being checked

### Issue: "Error occurred during CVS commit"

**Possible causes:**
- Not in CVS repository directory (script handles this automatically)
- Using absolute path instead of relative path (script handles this automatically)
- File doesn't exist or isn't tracked by CVS
- CVS authentication issues
- File has no changes to commit

**Solution:**
- Verify you have CVS access and credentials
- Check that files are tracked by CVS: `cvs status <file_path>`
- Verify files have changes: `cvs diff <file_path>`
- Ensure updated files are in CVS working directory

### Issue: "CVS command not found"

**Possible causes:**
- CVS is not installed
- CVS is not in system PATH

**Solution:**
- Install CVS if not available
- Verify CVS is accessible: `which cvs` (Linux/Mac) or check PATH on Windows

### Issue: "No CCD IDs found"

**Possible causes:**
- No input method provided
- Empty input file
- Folder contains no `.cif` files
- Invalid CCD IDs in input

**Solution:**
- Provide at least one of: `--ccd_list`, `--ccd_list_file`, or `--ccd_folder`
- Check that input file contains valid CCD IDs (one per line)
- Verify folder contains `.cif` files with valid CCD IDs in filenames

### Issue: "Could not get CVS path from config"

**Possible causes:**
- `ConfigInfoAppCommon` not available
- `SITE_CC_CVS_PATH` not set in config

**Solution:**
- Provide `--cvs_path` argument explicitly
- Check OneDep environment configuration

## Integration with update_ccd_type.py

This script is designed to work seamlessly with `update_ccd_type.py`:

1. **Run update_ccd_type.py** in production mode to update CCD files
2. **Run commit_ccds_to_cvs.py** to commit the updated files to CVS

Example workflow:

```bash
# Step 1: Update files
python update_ccd_type.py \
  --csv_file ccds_with_ccd_type_to_update.csv \
  --annotator YOUR_NAME \
  --output_dir /path/to/production \
  --output_mode production \
  --ccd_root_path "/nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3"

# Step 2: Test commit (dry-run)
python commit_ccds_to_cvs.py \
  --ccd_list_file ccds_with_ccd_type_to_update.csv \
  --commit_message "Update CCD type fields - DATAQUALITY-1962" \
  --dry-run

# Step 3: Actual commit
python commit_ccds_to_cvs.py \
  --ccd_list_file ccds_with_ccd_type_to_update.csv \
  --commit_message "Update CCD type fields - DATAQUALITY-1962"
```

## Notes

- The script changes the working directory to the CVS repository root before committing (required for CVS operations)
- All commit attempts are logged to the specified log file
- Log files are appended to (not overwritten) - each run adds to the log
- The script processes CCDs in sorted order for consistency
- Summary CSV is always generated, showing success/failure for each CCD
- Dry-run mode is recommended before actual commits
- Files must already exist in CVS working directory and be tracked by CVS
- The script uses relative paths for CVS operations (converts automatically)

## Related Scripts

- `update_ccd_type.py`: Script for updating CCD type fields (run before this script)
- CVS utilities: `wwpdb.remediation.utils.cvs` (if py-remediation is installed)

## Support

For issues or questions:
- Check log file in output directory for detailed error messages
- Review summary CSV for status of each CCD
- Verify CVS repository access and permissions
- Ensure files exist in CVS working directory
- Use `--dry-run` mode to test before actual commits
- Check that `update_ccd_type.py` was run successfully first


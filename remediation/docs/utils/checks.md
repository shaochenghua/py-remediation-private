# Checks Utilities Documentation

**Module:** `remediation/utils/checks.py`  
**Part of:** Utils Documentation Suite

This document provides comprehensive documentation for utility functions and classes used to validate and check mmCIF, CCD, and PRD files using OneDep validation tools.

> 📚 **See also:** [Utils Documentation README](README.md) | [Documentation Plan](DOCUMENTATION_PLAN.md)

## Table of Contents

1. [Overview](#overview)
2. [Functions](#functions)
3. [Classes](#classes)
   - [dict_cif_checker](#dict_cif_checker)
   - [misc_checker](#misc_checker)
4. [Usage Examples](#usage-examples)
5. [Important Considerations](#important-considerations)

---

## Overview

The `checks.py` module provides utilities for validating CIF files using OneDep's validation tools:

- **Dictionary checks** - Validates files against the mmCIF dictionary using CifCheck
- **Miscellaneous checks** - Validates files using MiscChecking tool for additional quality checks
- **Entry validation** - Checks if entries are uncompressed and accessible

These tools are essential for quality assurance in remediation workflows, ensuring that modified files conform to mmCIF standards and OneDep requirements.

---

## Functions

### `check_entries_uncompressed()`

**Description:**  
Checks if all entries in a list are uncompressed and accessible in the archive folder. Raises an error if any entries are compressed or missing.

**Signature:**
```python
def check_entries_uncompressed(entry_list):
```

**Parameters:**
- `entry_list` (list): List of internal entry IDs (deposition IDs)

**Returns:**
- `None` if all entries are uncompressed

**Raises:**
- `FileNotFoundError`: If any entries are not found in the archive folder (likely compressed)

**How It Works:**
1. Gets the archive storage path from OneDep configuration
2. Lists all uncompressed entries in the archive directory
3. Compares the input list with available entries
4. Raises `FileNotFoundError` if any entries are missing (compressed)

**Example Usage:**
```python
from remediation.utils.checks import check_entries_uncompressed

# Check if entries are uncompressed
entry_list = ["D_0000123456", "D_0000123457", "D_0000123458"]
try:
    check_entries_uncompressed(entry_list)
    print("All entries are uncompressed and accessible")
except FileNotFoundError as e:
    print(f"Error: {e}")
    # Some entries are compressed and need to be uncompressed first
```

---

## Classes

### `dict_cif_checker`

**Description:**  
Class to initialize and run the CifCheck tool on local CIF files. CifCheck validates files against the mmCIF dictionary to ensure they conform to the mmCIF standard.

**Initialization:**
```python
def __init__(self, file_path, first_block_only=False):
```

**Parameters:**
- `file_path` (str): Path to the CIF file to check
- `first_block_only` (bool): If `True`, only checks the first data block (default: `False`)

**Attributes:**
- `file` (str): Path to the file being checked
- `checker` (str): Path to the CifCheck executable
- `dict_path` (str): Path to the mmCIF dictionary database file
- `first_block_only` (bool): Whether to check only the first block

**Methods:**

#### `run()`

Runs the CifCheck tool on the specified file.

**Returns:** `None` (output is written to console/log)

**Command Executed:**
```bash
CifCheck -f <file_path> -dictSdb <dict_path> [-checkFirstBlock]
```

**Example Usage:**
```python
from remediation.utils.checks import dict_cif_checker

# Check a CCD file
ccd_file = "path/to/ATP.cif"
checker = dict_cif_checker(ccd_file)
checker.run()

# Check only first block of mmCIF file
mmcif_file = "path/to/D_0000123456_model.cif"
checker = dict_cif_checker(mmcif_file, first_block_only=True)
checker.run()
```

**What It Checks:**
- Dictionary compliance (items match mmCIF dictionary definitions)
- Data type validation
- Required items presence
- Loop structure correctness
- Category and item name validity

---

### `misc_checker`

**Description:**  
Class to initialize and run the MiscChecking tool on local mmCIF files. MiscChecking performs additional quality checks beyond dictionary validation, including cross-references, consistency checks, and data quality validation.

**Initialization:**
```python
def __init__(self, file_path):
```

**Parameters:**
- `file_path` (str): Path to the mmCIF file to check

**Attributes:**
- `file_path` (str): Path to the file being checked
- `file_name` (str): Extracted filename from path
- `depID` (str): Deposition ID extracted from filename
- `checker` (str): Path to the MiscChecking executable
- `latest_model_path` (str): Path to the latest model file for comparison

**Methods:**

#### `run()`

Runs MiscChecking on both the current (latest) and new (updated) mmCIF files, then compares the results to identify only new warnings/errors.

**Returns:** `None` (output files written to disk)

**What It Does:**
1. Runs MiscChecking on the latest model file (baseline)
2. Runs MiscChecking on the updated file
3. Compares the two outputs using `difflib`
4. Writes only new warnings/errors to a diff file
5. Removes output files if no differences found (no new issues)

**Output Files:**
- `{depID}.curr_misc_check.log` - Current model check results
- `{depID}.misc_check.log` - New file check results
- `{depID}.misc_check_DIFF.log` - Only new warnings/errors (differences)
- `{depID}.curr_misc_check_run.log` - Current model run log
- `{depID}.misc_check_run.log` - New file run log

**Example Usage:**
```python
from remediation.utils.checks import misc_checker

# Check an updated mmCIF file
updated_file = "path/to/D_0000123456_model.cif.NEW"
checker = misc_checker(updated_file)
checker.run()

# Check output files for new issues
# Look for {depID}.misc_check_DIFF.log to see only new warnings/errors
```

**What It Checks:**
- Cross-reference consistency (e.g., atom_site references to chem_comp)
- Data consistency across categories
- Value ranges and constraints
- Missing required cross-references
- Data quality issues
- Format compliance

**Internal Methods:**

#### `_get_file_name()`
Extracts filename from file path (finds "D_" and takes everything after).

#### `_run_cmd(inp, out, log)`
Runs the MiscChecking command-line tool with proper environment variables.

**Parameters:**
- `inp` (str): Input file path
- `out` (str): Output file path
- `log` (str): Log file path

**Environment Variables Set:**
- `RCSBROOT` - Path to RCSB annotation tools
- `COMP_PATH` - Path to CCD CVS repository

---

## Usage Examples

### Example 1: Basic Dictionary Check

```python
from remediation.utils.checks import dict_cif_checker

def check_ccd_file(ccd_path):
    """Check a CCD file against the dictionary"""
    checker = dict_cif_checker(ccd_path)
    checker.run()
    print(f"Dictionary check completed for {ccd_path}")

# Usage
check_ccd_file("ATP.cif")
```

### Example 2: Batch Dictionary Checking

```python
import os
from remediation.utils.checks import dict_cif_checker

def batch_dict_check(directory, file_extension=".cif"):
    """Check all CIF files in a directory"""
    files = [f for f in os.listdir(directory) if f.endswith(file_extension)]
    
    for filename in files:
        file_path = os.path.join(directory, filename)
        print(f"Checking: {file_path}")
        
        checker = dict_cif_checker(file_path)
        checker.run()

# Usage
batch_dict_check("updated_ccds/")
```

### Example 3: mmCIF File Validation

```python
from remediation.utils.checks import dict_cif_checker, misc_checker

def validate_mmcif_file(mmcif_path):
    """Run both dict and misc checks on an mmCIF file"""
    print(f"Validating: {mmcif_path}")
    
    # Dictionary check (first block only for mmCIF)
    dict_checker = dict_cif_checker(mmcif_path, first_block_only=True)
    dict_checker.run()
    
    # Miscellaneous checks
    misc_checker_obj = misc_checker(mmcif_path)
    misc_checker_obj.run()
    
    print("Validation complete")

# Usage
validate_mmcif_file("D_0000123456_model.cif.NEW")
```

### Example 4: Checking Entries Before Processing

```python
from remediation.utils.checks import check_entries_uncompressed

def process_entries(entry_list):
    """Process entries after verifying they're uncompressed"""
    try:
        # Verify all entries are accessible
        check_entries_uncompressed(entry_list)
        print("All entries are uncompressed and ready for processing")
        
        # Proceed with processing
        for entry_id in entry_list:
            process_single_entry(entry_id)
            
    except FileNotFoundError as e:
        print(f"Cannot process: {e}")
        print("Please uncompress the entries first")

# Usage
entries = ["D_0000123456", "D_0000123457"]
process_entries(entries)
```

### Example 5: Complete Validation Workflow

```python
import os
from remediation.utils.checks import dict_cif_checker, misc_checker

def validate_remediation_output(output_dir):
    """Complete validation workflow for remediation output"""
    # Find all updated mmCIF files
    mmcif_files = [
        os.path.join(output_dir, f)
        for f in os.listdir(output_dir)
        if f.endswith("_MMCIF.cif.NEW")
    ]
    
    results = {
        "total": len(mmcif_files),
        "dict_errors": 0,
        "misc_errors": 0,
        "passed": 0
    }
    
    for mmcif_file in mmcif_files:
        print(f"Validating: {mmcif_file}")
        
        # Dictionary check
        dict_checker = dict_cif_checker(mmcif_file, first_block_only=True)
        dict_checker.run()
        
        # Misc check (compares with current version)
        misc_checker_obj = misc_checker(mmcif_file)
        misc_checker_obj.run()
        
        # Check for diff file (new issues)
        depid = os.path.basename(mmcif_file).split("_")[0]
        diff_file = f"{depid}.misc_check_DIFF.log"
        
        if os.path.exists(diff_file) and os.path.getsize(diff_file) > 0:
            results["misc_errors"] += 1
            print(f"  WARNING: New misc check issues found")
        else:
            results["passed"] += 1
            print(f"  OK: No new issues")
    
    print(f"\nValidation Summary:")
    print(f"  Total files: {results['total']}")
    print(f"  Passed: {results['passed']}")
    print(f"  Issues found: {results['misc_errors']}")
    
    return results

# Usage
validate_remediation_output("updated_mmcif_files/")
```

### Example 6: CCD and PRD Validation

```python
import os
from remediation.utils.checks import dict_cif_checker

def validate_ligand_files(file_type, directory):
    """Validate CCD or PRD files"""
    if file_type not in ["CCD", "PRD"]:
        raise ValueError("file_type must be 'CCD' or 'PRD'")
    
    # Get appropriate files
    if file_type == "CCD":
        files = [f for f in os.listdir(directory) if f.endswith(".cif")]
    else:  # PRD
        files = [f for f in os.listdir(directory) if f.startswith("PRD") and f.endswith(".cif")]
    
    for filename in files:
        file_path = os.path.join(directory, filename)
        print(f"Checking {file_type}: {file_path}")
        
        checker = dict_cif_checker(file_path)
        checker.run()

# Usage
validate_ligand_files("CCD", "updated_ccds/")
validate_ligand_files("PRD", "updated_prds/")
```

---

## Important Considerations

### 1. Tool Availability
- **CifCheck** and **MiscChecking** must be installed in the OneDep environment
- Tools are located in site packages path: `{SITE_PACKAGES_PATH}/dict/bin/CifCheck` and `{SITE_PACKAGES_PATH}/annotation/bin/MiscChecking`
- Dictionary file must be available: `{MMCIF_DICT_PATH}/mmcif_pdbx_v50.sdb`

### 2. File Paths
- All file paths should be absolute or relative to current working directory
- Files must exist and be readable
- For `misc_checker`, the file path must contain "D_" to extract depID

### 3. Output Handling
- **dict_cif_checker**: Output goes to console/stderr (no file written)
- **misc_checker**: Writes multiple output files to current directory
- Diff files are automatically removed if no differences found
- Log files are removed if no errors/warnings

### 4. Environment Variables
- `misc_checker` sets `RCSBROOT` and `COMP_PATH` environment variables
- These are required for MiscChecking to find necessary resources
- Variables are set temporarily during command execution

### 5. First Block Only Option
- Use `first_block_only=True` for mmCIF files (typically only first block needs checking)
- Use `first_block_only=False` (default) for CCD/PRD files (single block files)
- This speeds up validation for large mmCIF files

### 6. Comparison Logic (misc_checker)
- Compares new file against latest model file
- Only reports **new** warnings/errors (not existing ones)
- Useful for identifying issues introduced by remediation
- Empty diff file means no new issues

### 7. Error Handling
- `check_entries_uncompressed()` raises `FileNotFoundError` for compressed entries
- Dictionary and misc checks don't raise exceptions - check output/logs for errors
- Always review output files to determine validation status

### 8. Performance
- Dictionary checks are relatively fast
- Misc checks can be slower, especially for large files
- Running checks in batch may take significant time

---

## Troubleshooting

### Issue: "CifCheck not found" or "MiscChecking not found"
**Possible causes:**
- Tools not installed in OneDep environment
- Incorrect site packages path configuration

**Solution:**
- Verify tools exist: `ls {SITE_PACKAGES_PATH}/dict/bin/CifCheck`
- Check OneDep configuration: `ConfigInfoAppCommon().get_site_packages_path()`

### Issue: "Dictionary file not found"
**Possible causes:**
- mmCIF dictionary database not available
- Incorrect dictionary path configuration

**Solution:**
- Verify dictionary exists: `ls {MMCIF_DICT_PATH}/mmcif_pdbx_v50.sdb`
- Check configuration: `ConfigInfoAppCommon().get_mmcif_dict_path()`

### Issue: "misc_checker can't extract depID"
**Possible causes:**
- File path doesn't contain "D_" pattern
- Filename format doesn't match expected pattern

**Solution:**
- Ensure file path contains "D_" (e.g., "D_0000123456_model.cif")
- Check filename format matches OneDep conventions

### Issue: "No output files from misc_checker"
**Possible causes:**
- No differences found (files removed automatically)
- Check completed successfully with no new issues

**Solution:**
- This is normal behavior - empty diff means no new issues
- Check console output for any errors during execution

### Issue: "Entries not found" error
**Possible causes:**
- Entries are compressed in archive
- Entries don't exist
- Incorrect entry IDs

**Solution:**
- Uncompress entries before processing
- Verify entry IDs are correct
- Check archive path configuration

---

## Related Files

- **Module:** `remediation/utils/checks.py`
- **Related:** [mmCIF Utilities](mmcif.md) - Used by misc_checker to get latest model path
- **Dependencies:** OneDep validation tools (CifCheck, MiscChecking), mmCIF dictionary
- **Used in:** Quality assurance workflows, remediation validation scripts

---

## Version History

This documentation covers the checks utilities as of the current codebase state. The module provides validation capabilities through dictionary checking and miscellaneous quality checks.

**Note:** The validation tools (CifCheck and MiscChecking) are part of the OneDep infrastructure and must be available in the environment where these utilities are used.


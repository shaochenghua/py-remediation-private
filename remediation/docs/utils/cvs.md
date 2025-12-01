# CVS Commit Functions Documentation

**Module:** `remediation/utils/cvs.py`  
**Part of:** Utils Documentation Suite

This document provides comprehensive documentation for the function that can commit CCD (Chemical Component Dictionary) files to CVS programmatically.

> 📚 **See also:** [Utils Documentation README](README.md) | [Documentation Plan](DOCUMENTATION_PLAN.md)

## Table of Contents

1. [Core Utility Function](#core-utility-function)
2. [Helper Functions](#helper-functions)
3. [Usage Examples](#usage-examples)
4. [Important Considerations](#important-considerations)

---

## Core Utility Function

### `run_cvs_commit()`

**Location:** `remediation/utils/cvs.py`

**Description:**  
Executes a CVS commit command for a specified file. This is the core function used by all commit scripts.

**Signature:**
```python
def run_cvs_commit(file_id, file_path, message, output_log_path, suppress_errors=False):
```

**Parameters:**
- `file_id` (str): CCD/PRD ID for the file (used for logging purposes)
- `file_path` (str): Relative file path of file to commit to CVS (must be relative to CVS repo root)
- `message` (str): Commit message for the CVS commit
- `output_log_path` (str): File path where commit results will be logged
- `suppress_errors` (bool, optional): If `True`, commit errors do not terminate the script. Default: `False`

**Returns:**
- `bool`: `True` if commit was successful, `False` if an error occurred

**Raises:**
- `RuntimeError`: If commit fails and `suppress_errors=False`

**Important Notes:**
- **The current working directory (CWD) must already be within the CVS repository** for this function to work correctly
- The function uses `subprocess.run()` to execute: `cvs commit -m <message> <file_path>`
- All commit attempts are logged to the specified output log file
- Log entries are appended to the log file (not overwritten)

**Example Usage:**
```python
import os
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.cvs import run_cvs_commit
from remediation.utils.ligand import get_ccd_path

# Initialize config
cICommon = ConfigInfoAppCommon()

# Change to CVS repository directory
os.chdir(cICommon.get_site_cc_cvs_path())

# Get full path to CCD file, then convert to relative path
ccd_id = "ATP"
ccd_full_path = get_ccd_path(ccd_id, cICommon)
ccd_root_path = cICommon.get_site_cc_cvs_path()
ccd_relative_path = os.path.relpath(ccd_full_path, ccd_root_path)

# Commit the file
result = run_cvs_commit(
    file_id=ccd_id,
    file_path=ccd_relative_path,
    message="Update ATP structure",
    output_log_path="./commit_log.txt",
    suppress_errors=False
)

if result:
    print(f"Successfully committed {ccd_id}")
else:
    print(f"Failed to commit {ccd_id}")
```

---

## Helper Functions

### `get_ccd_path()`

**Location:** `remediation/utils/ligand.py`

**Description:**  
Retrieves the full path to a CCD file within the OneDep CVS repository structure.

**Signature:**
```python
def get_ccd_path(ccd_id, cICommon):
```

**Parameters:**
- `ccd_id` (str): CCD ID (will be converted to uppercase)
- `cICommon` (obj): Object containing the site's common OneDep config info (from `ConfigInfoAppCommon()`)

**Returns:**
- `str`: Full path where the CCD file is located in OneDep

**Path Structure:**
- Format: `{ccd_root_path}/{first_char}/{ccd_id}/{ccd_id}.cif`
- Example: For CCD ID "ATP", returns `/path/to/cvs/A/ATP/ATP.cif`

**Example Usage:**
```python
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.ligand import get_ccd_path
import os

cICommon = ConfigInfoAppCommon()

# Get full path
ccd_id = "ATP"
full_path = get_ccd_path(ccd_id, cICommon)
# Returns: /path/to/cvs/A/ATP/ATP.cif

# Convert to relative path for CVS commit
ccd_root_path = cICommon.get_site_cc_cvs_path()
relative_path = os.path.relpath(full_path, ccd_root_path)
# Returns: A/ATP/ATP.cif
```

**Note:** To get a relative path for CVS operations, use `os.path.relpath()` with the CVS root path.

---

## Usage Examples

### Example 1: Basic Programmatic Usage

```python
import os
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.cvs import run_cvs_commit
from remediation.utils.ligand import get_ccd_path

def commit_single_ccd(ccd_id, commit_message, log_path):
    """Commit a single CCD file to CVS"""
    cICommon = ConfigInfoAppCommon()
    
    # Change to CVS repository
    os.chdir(cICommon.get_site_cc_cvs_path())
    
    # Get paths
    ccd_full_path = get_ccd_path(ccd_id, cICommon)
    ccd_root_path = cICommon.get_site_cc_cvs_path()
    ccd_relative_path = os.path.relpath(ccd_full_path, ccd_root_path)
    
    # Commit
    result = run_cvs_commit(
        file_id=ccd_id,
        file_path=ccd_relative_path,
        message=commit_message,
        output_log_path=log_path,
        suppress_errors=False
    )
    
    return result

# Usage
success = commit_single_ccd(
    ccd_id="ATP",
    commit_message="Update structure",
    log_path="./commit_log.txt"
)
```

### Example 2: Batch Commit Multiple CCDs

```python
import os
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.cvs import run_cvs_commit
from remediation.utils.ligand import get_ccd_path

def commit_multiple_ccds(ccd_list, commit_message, log_path):
    """Commit multiple CCD files to CVS"""
    cICommon = ConfigInfoAppCommon()
    
    # Change to CVS repository
    os.chdir(cICommon.get_site_cc_cvs_path())
    
    results = {}
    for ccd_id in ccd_list:
        # Get paths
        ccd_full_path = get_ccd_path(ccd_id, cICommon)
        ccd_root_path = cICommon.get_site_cc_cvs_path()
        ccd_relative_path = os.path.relpath(ccd_full_path, ccd_root_path)
        
        # Commit with error suppression to continue on failure
        result = run_cvs_commit(
            file_id=ccd_id,
            file_path=ccd_relative_path,
            message=commit_message,
            output_log_path=log_path,
            suppress_errors=True  # Continue on error
        )
        
        results[ccd_id] = result
    
    return results

# Usage
ccd_ids = ["ATP", "GTP", "CTP"]
results = commit_multiple_ccds(
    ccd_list=ccd_ids,
    commit_message="Batch update",
    log_path="./commit_log.txt"
)

# Check results
for ccd_id, success in results.items():
    print(f"{ccd_id}: {'Success' if success else 'Failed'}")
```

### Example 3: Reading from File List

```python
import os
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.cvs import run_cvs_commit
from remediation.utils.ligand import get_ccd_path

def commit_from_file_list(list_file, commit_message, log_path):
    """Commit CCDs listed in a file"""
    cICommon = ConfigInfoAppCommon()
    
    # Read list of CCDs
    ccd_list = []
    with open(list_file, "r") as file:
        for line in file:
            ccd_id = line.strip()
            if ccd_id:  # Skip empty lines
                ccd_list.append(ccd_id)
    
    # Change to CVS repository
    os.chdir(cICommon.get_site_cc_cvs_path())
    
    # Commit each CCD
    for ccd_id in ccd_list:
        ccd_full_path = get_ccd_path(ccd_id, cICommon)
        ccd_root_path = cICommon.get_site_cc_cvs_path()
        ccd_relative_path = os.path.relpath(ccd_full_path, ccd_root_path)
        
        result = run_cvs_commit(
            file_id=ccd_id,
            file_path=ccd_relative_path,
            message=commit_message,
            output_log_path=log_path,
            suppress_errors=False
        )
        
        if result:
            print(f"Successfully committed CCD: {ccd_id}")
        else:
            print(f"Error committing CCD: {ccd_id}")

# Usage
commit_from_file_list(
    list_file="data/ccds_to_commit.txt",
    commit_message="PTM remediation update",
    log_path="./commit_log.txt"
)
```

---

## Important Considerations

### 1. Working Directory
- **Critical:** All CVS operations require the current working directory to be within the CVS repository
- Always use `os.chdir(cICommon.get_site_cc_cvs_path())` before calling CVS functions
- The function does not change directories automatically

### 2. File Paths
- Use **relative paths** (from CVS repo root) for CVS commit operations
- `get_ccd_path()` returns full paths - convert to relative using `os.path.relpath()`
- Absolute paths will cause CVS operations to fail
- Example conversion:
  ```python
  full_path = get_ccd_path(ccd_id, cICommon)
  root_path = cICommon.get_site_cc_cvs_path()
  relative_path = os.path.relpath(full_path, root_path)
  ```

### 3. Error Handling
- Set `suppress_errors=True` if you want to continue processing after a commit failure
- With `suppress_errors=False`, the script will raise `RuntimeError` on failure
- Always check return values to determine success/failure
- Review log files for detailed error information

### 4. Logging
- All operations log to specified output files
- Log files are appended to (not overwritten) - each run adds to the log
- Log format: `"{file_id} successfully committed \n"` or `"Error occurred during CVS commit of {file_id} \n"`
- Check log files to review commit history and errors

### 5. CVS Repository Access
- Ensure you have proper CVS credentials and access
- The CVS repository path is obtained from `ConfigInfoAppCommon().get_site_cc_cvs_path()`
- This requires proper OneDep configuration
- CVS must be installed and accessible in the system PATH

### 6. File State
- Files must already exist in the CVS working directory
- Files must be tracked by CVS (already added or previously committed)
- Files must have changes to commit (CVS will report if there are no changes)

---

## Troubleshooting

### Issue: "Error occurred during CVS commit"
**Possible causes:**
- Not in CVS repository directory
- Using absolute path instead of relative path
- File doesn't exist or isn't tracked by CVS
- CVS authentication issues
- File has no changes to commit

**Solution:**
- Verify you're in the correct directory: `os.getcwd()` should be the CVS repo
- Convert full paths to relative paths using `os.path.relpath()`
- Check that files exist and are tracked: `cvs status <file_path>`
- Verify CVS credentials and access

### Issue: "File not found"
**Possible causes:**
- CCD file doesn't exist in CVS working directory
- Incorrect CCD ID
- Path calculation error

**Solution:**
- Verify file exists: `os.path.exists(get_ccd_path(ccd_id, cICommon))`
- Check CCD ID format (should be uppercase, typically 3 characters)
- Ensure files are copied to CVS working directory before committing

### Issue: "No changes to commit"
**Possible causes:**
- File hasn't been modified
- Changes haven't been saved to CVS working directory

**Solution:**
- Verify file has changes: `cvs diff <file_path>`
- Ensure updated files are copied to CVS working directory before committing
- Check that you're committing the correct file

### Issue: "CVS command not found"
**Possible causes:**
- CVS is not installed
- CVS is not in system PATH

**Solution:**
- Install CVS if not available
- Verify CVS is accessible: `which cvs` (Linux/Mac) or check PATH on Windows

---

## Related Files

- **Core utility:** `remediation/utils/cvs.py`
- **Helper functions:** `remediation/utils/ligand.py` (contains `get_ccd_path()`)
- **Configuration:** Uses `wwpdb.utils.config.ConfigInfoApp.ConfigInfoAppCommon`

---

## Version History

This documentation covers the CVS commit functionality as of the current codebase state. The `cvs.py` module currently contains only the `run_cvs_commit()` function. For updates or modifications, refer to the source file and commit history.

# Ligand Utilities Documentation

**Module:** `remediation/utils/ligand.py`  
**Part of:** Utils Documentation Suite

This document provides comprehensive documentation for utility functions that retrieve file paths for ligand definitions (CCD, PRD, and PRDCC files) within the OneDep CVS repository structure.

> 📚 **See also:** [Utils Documentation README](README.md) | [Documentation Plan](DOCUMENTATION_PLAN.md)

## Table of Contents

1. [Overview](#overview)
2. [Functions](#functions)
3. [Usage Examples](#usage-examples)
4. [Path Structure Details](#path-structure-details)
5. [Integration with Other Modules](#integration-with-other-modules)
6. [Important Considerations](#important-considerations)

---

## Overview

The `ligand.py` module provides utility functions for obtaining file paths to ligand definition files stored in the OneDep CVS repository. These functions are essential for:

- Locating CCD (Chemical Component Dictionary) files
- Locating PRD (Protein Data Bank Reference Data) files
- Locating PRDCC (PRD Component) files
- Working with CVS commit operations (see [CVS Utilities](cvs.md))

All functions use the OneDep configuration system to determine the correct repository paths based on the site configuration.

---

## Functions

### `get_ccd_path()`

**Description:**  
Retrieves the full path to a CCD (Chemical Component Dictionary) file within the OneDep CVS repository structure.

**Signature:**
```python
def get_ccd_path(ccd_id, cICommon):
```

**Parameters:**
- `ccd_id` (str): CCD ID (e.g., "ATP", "GTP"). Will be automatically converted to uppercase.
- `cICommon` (obj): Object containing the site's common OneDep config info. Typically obtained from `ConfigInfoAppCommon()`.

**Returns:**
- `str`: Full absolute path where the CCD file is located in OneDep

**Path Structure:**
- Format: `{ccd_root_path}/{first_char}/{ccd_id}/{ccd_id}.cif`
- Example: For CCD ID "ATP", returns `/path/to/cvs/A/ATP/ATP.cif`
- The subdirectory is determined by the first character of the CCD ID

**Important Notes:**
- The function automatically converts the CCD ID to uppercase
- Returns the full absolute path (not relative)
- To get a relative path for CVS operations, use `os.path.relpath()` with the CVS root path
- The CCD root path is obtained from `cICommon.get_site_cc_cvs_path()`

**Example Usage:**
```python
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.ligand import get_ccd_path
import os

# Initialize config
cICommon = ConfigInfoAppCommon()

# Get full path to CCD file
ccd_id = "ATP"
full_path = get_ccd_path(ccd_id, cICommon)
# Returns: /path/to/cvs/A/ATP/ATP.cif

# Convert to relative path for CVS operations
ccd_root_path = cICommon.get_site_cc_cvs_path()
relative_path = os.path.relpath(full_path, ccd_root_path)
# Returns: A/ATP/ATP.cif

# Check if file exists
if os.path.exists(full_path):
    print(f"CCD file found: {full_path}")
else:
    print(f"CCD file not found: {full_path}")
```

---

### `get_prd_path()`

**Description:**  
Retrieves the full path to a PRD (Protein Data Bank Reference Data) file within the OneDep CVS repository structure.

**Signature:**
```python
def get_prd_path(prd_id, cICommon):
```

**Parameters:**
- `prd_id` (str): PRD ID (e.g., "PRD_000001"). Will be automatically converted to uppercase.
- `cICommon` (obj): Object containing the site's common OneDep config info. Typically obtained from `ConfigInfoAppCommon()`.

**Returns:**
- `str`: Full absolute path where the PRD file is located in OneDep

**Path Structure:**
- Format: `{prd_root_path}/{last_char}/{prd_id}.cif`
- Example: For PRD ID "PRD_000001", returns `/path/to/cvs/1/PRD_000001.cif`
- The subdirectory is determined by the last character of the PRD ID

**Important Notes:**
- The function automatically converts the PRD ID to uppercase
- Returns the full absolute path (not relative)
- To get a relative path for CVS operations, use `os.path.relpath()` with the PRD CVS root path
- The PRD root path is obtained from `cICommon.get_site_prd_cvs_path()`

**Example Usage:**
```python
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.ligand import get_prd_path
import os

# Initialize config
cICommon = ConfigInfoAppCommon()

# Get full path to PRD file
prd_id = "PRD_000001"
full_path = get_prd_path(prd_id, cICommon)
# Returns: /path/to/cvs/1/PRD_000001.cif

# Convert to relative path for CVS operations
prd_root_path = cICommon.get_site_prd_cvs_path()
relative_path = os.path.relpath(full_path, prd_root_path)
# Returns: 1/PRD_000001.cif
```

---

### `get_prdcc_path()`

**Description:**  
Retrieves the full path to a PRDCC (PRD Component) file within the OneDep CVS repository structure.

**Signature:**
```python
def get_prdcc_path(prd_id, cICommon):
```

**Parameters:**
- `prd_id` (str): PRD ID (e.g., "PRD_000001"). Will be automatically converted to uppercase.
- `cICommon` (obj): Object containing the site's common OneDep config info. Typically obtained from `ConfigInfoAppCommon()`.

**Returns:**
- `str`: Full absolute path where the PRDCC file is located in OneDep

**Path Structure:**
- Format: `{prdcc_root_path}/{last_char}/PRDCC_{prd_id_suffix}.cif`
- Example: For PRD ID "PRD_000001", returns `/path/to/cvs/1/PRDCC_000001.cif`
- The subdirectory is determined by the last character of the PRD ID
- The filename uses the format `PRDCC_{last_5_chars_of_prd_id}.cif`

**Important Notes:**
- The function automatically converts the PRD ID to uppercase
- Returns the full absolute path (not relative)
- To get a relative path for CVS operations, use `os.path.relpath()` with the PRDCC CVS root path
- The PRDCC root path is obtained from `cICommon.get_site_prdcc_cvs_path()`
- The PRDCC filename format extracts characters starting from position 4 (0-indexed) of the PRD ID

**Example Usage:**
```python
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.ligand import get_prdcc_path
import os

# Initialize config
cICommon = ConfigInfoAppCommon()

# Get full path to PRDCC file
prd_id = "PRD_000001"
full_path = get_prdcc_path(prd_id, cICommon)
# Returns: /path/to/cvs/1/PRDCC_000001.cif

# Convert to relative path for CVS operations
prdcc_root_path = cICommon.get_site_prdcc_cvs_path()
relative_path = os.path.relpath(full_path, prdcc_root_path)
# Returns: 1/PRDCC_000001.cif
```

---

## Usage Examples

### Example 1: Basic Path Retrieval

```python
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.ligand import get_ccd_path, get_prd_path, get_prdcc_path

# Initialize config
cICommon = ConfigInfoAppCommon()

# Get paths for different ligand types
ccd_path = get_ccd_path("ATP", cICommon)
prd_path = get_prd_path("PRD_000001", cICommon)
prdcc_path = get_prdcc_path("PRD_000001", cICommon)

print(f"CCD path: {ccd_path}")
print(f"PRD path: {prd_path}")
print(f"PRDCC path: {prdcc_path}")
```

### Example 2: Batch Processing Multiple CCDs

```python
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.ligand import get_ccd_path
import os

def get_ccd_paths(ccd_list, cICommon):
    """Get paths for a list of CCD IDs"""
    paths = {}
    for ccd_id in ccd_list:
        try:
            full_path = get_ccd_path(ccd_id, cICommon)
            if os.path.exists(full_path):
                paths[ccd_id] = full_path
            else:
                print(f"Warning: CCD file not found: {ccd_id}")
        except Exception as e:
            print(f"Error getting path for {ccd_id}: {e}")
    
    return paths

# Usage
cICommon = ConfigInfoAppCommon()
ccd_ids = ["ATP", "GTP", "CTP", "UTP"]
ccd_paths = get_ccd_paths(ccd_ids, cICommon)

for ccd_id, path in ccd_paths.items():
    print(f"{ccd_id}: {path}")
```

### Example 3: Integration with CVS Commit

```python
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.ligand import get_ccd_path
from remediation.utils.cvs import run_cvs_commit
import os

def commit_ccd(ccd_id, commit_message, log_path):
    """Commit a CCD file to CVS"""
    cICommon = ConfigInfoAppCommon()
    
    # Get full path
    ccd_full_path = get_ccd_path(ccd_id, cICommon)
    
    # Change to CVS repository
    ccd_root_path = cICommon.get_site_cc_cvs_path()
    os.chdir(ccd_root_path)
    
    # Convert to relative path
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
success = commit_ccd(
    ccd_id="ATP",
    commit_message="Update structure",
    log_path="./commit_log.txt"
)
```

### Example 4: Reading and Processing Ligand Files

```python
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.ligand import get_ccd_path
from remediation.utils.mmcif import mmcifHandling
import os

def process_ccd_file(ccd_id, cICommon):
    """Read and process a CCD file"""
    # Get file path
    ccd_path = get_ccd_path(ccd_id, cICommon)
    
    if not os.path.exists(ccd_path):
        print(f"CCD file not found: {ccd_path}")
        return None
    
    # Load CCD file using mmcifHandling
    # Note: This is a simplified example - actual usage may vary
    print(f"Processing CCD: {ccd_id}")
    print(f"File path: {ccd_path}")
    
    # Additional processing here...
    
    return ccd_path

# Usage
cICommon = ConfigInfoAppCommon()
ccd_path = process_ccd_file("ATP", cICommon)
```

---

## Path Structure Details

### CCD Files
- **Root Path:** Obtained from `cICommon.get_site_cc_cvs_path()`
- **Subdirectory:** First character of CCD ID (e.g., "A" for "ATP")
- **Filename:** `{ccd_id}.cif`
- **Full Pattern:** `{root}/{first_char}/{ccd_id}/{ccd_id}.cif`
- **Example:** `ATP` → `/path/to/cvs/A/ATP/ATP.cif`

### PRD Files
- **Root Path:** Obtained from `cICommon.get_site_prd_cvs_path()`
- **Subdirectory:** Last character of PRD ID (e.g., "1" for "PRD_000001")
- **Filename:** `{prd_id}.cif`
- **Full Pattern:** `{root}/{last_char}/{prd_id}.cif`
- **Example:** `PRD_000001` → `/path/to/cvs/1/PRD_000001.cif`

### PRDCC Files
- **Root Path:** Obtained from `cICommon.get_site_prdcc_cvs_path()`
- **Subdirectory:** Last character of PRD ID (e.g., "1" for "PRD_000001")
- **Filename:** `PRDCC_{prd_id[4:]}.cif` (characters from position 4 onwards)
- **Full Pattern:** `{root}/{last_char}/PRDCC_{prd_id[4:]}.cif`
- **Example:** `PRD_000001` → `/path/to/cvs/1/PRDCC_000001.cif`

---

## Integration with Other Modules

### CVS Utilities
The ligand path functions are commonly used with CVS commit operations:

```python
from remediation.utils.ligand import get_ccd_path
from remediation.utils.cvs import run_cvs_commit
```

See [CVS Utilities Documentation](cvs.md) for complete examples.

### mmCIF Handling
Ligand paths are often used to load files with mmCIF handling utilities:

```python
from remediation.utils.ligand import get_ccd_path
from remediation.utils.mmcif import mmcifHandling
```

---

## Important Considerations

### 1. Configuration Dependency
- All functions require a valid `ConfigInfoAppCommon` object
- The configuration must have the appropriate CVS path settings:
  - `SITE_CC_CVS_PATH` for CCD files
  - `SITE_PRD_CVS_PATH` for PRD files
  - `SITE_PRDCC_CVS_PATH` for PRDCC files

### 2. Case Sensitivity
- All ID parameters are automatically converted to uppercase
- Input IDs can be provided in any case (e.g., "atp", "ATP", "Atp" all work)

### 3. Path Format
- All functions return **absolute paths**, not relative paths
- For CVS operations, convert to relative paths using `os.path.relpath()`
- Example:
  ```python
  full_path = get_ccd_path(ccd_id, cICommon)
  root_path = cICommon.get_site_cc_cvs_path()
  relative_path = os.path.relpath(full_path, root_path)
  ```

### 4. File Existence
- These functions only return paths - they do not verify file existence
- Always check if files exist before using them:
  ```python
  path = get_ccd_path(ccd_id, cICommon)
  if os.path.exists(path):
      # Process file
  ```

### 5. OneDep Environment
- These functions are designed for OneDep production environments
- They rely on OneDep configuration and CVS repository structure
- May not work correctly outside of OneDep infrastructure

### 6. Path Structure Assumptions
- CCD files: Assumes 3-character IDs using first character for subdirectory
- PRD files: Assumes format like "PRD_XXXXXX" using last character for subdirectory
- PRDCC files: Assumes same PRD ID format, extracts suffix for filename

---

## Troubleshooting

### Issue: "Path not found" or incorrect paths
**Possible causes:**
- Configuration not properly initialized
- CVS paths not set in OneDep configuration
- Incorrect ID format

**Solution:**
- Verify `ConfigInfoAppCommon()` is properly initialized
- Check that CVS paths are configured: `cICommon.get_site_cc_cvs_path()`
- Verify ID format matches expected structure

### Issue: "File does not exist" after getting path
**Possible causes:**
- File hasn't been created yet
- File is in a different location
- CVS repository not properly set up

**Solution:**
- Check if file exists: `os.path.exists(path)`
- Verify CVS repository structure
- Ensure files are in the expected location

### Issue: "Relative path needed for CVS"
**Solution:**
- Convert absolute path to relative:
  ```python
  full_path = get_ccd_path(ccd_id, cICommon)
  root_path = cICommon.get_site_cc_cvs_path()
  relative_path = os.path.relpath(full_path, root_path)
  ```

---

## Related Files

- **Module:** `remediation/utils/ligand.py`
- **Related:** [CVS Utilities](cvs.md) - Uses these path functions for CVS operations
- **Related:** [mmCIF Utilities](mmcif.md) - Often used together for file processing
- **Configuration:** Uses `wwpdb.utils.config.ConfigInfoApp.ConfigInfoAppCommon`

---

## Version History

This documentation covers the ligand utilities as of the current codebase state. The module contains three main functions for retrieving paths to CCD, PRD, and PRDCC files.


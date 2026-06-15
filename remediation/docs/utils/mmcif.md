# mmCIF Utilities Documentation

**Module:** `remediation/utils/mmcif.py`  
**Part of:** Utils Documentation Suite

This document provides comprehensive documentation for utility functions and the `mmcifHandling` class for working with mmCIF files in the OneDep system.

> 📚 **See also:** [Utils Documentation README](README.md) | [Documentation Plan](DOCUMENTATION_PLAN.md)

## Table of Contents

1. [Overview](#overview)
2. [Standalone Functions](#standalone-functions)
3. [mmcifHandling Class](#mmcifhandling-class)
   - [Initialization](#initialization)
   - [File Path Retrieval Methods](#file-path-retrieval-methods)
   - [File Copying Methods](#file-copying-methods)
   - [Category Access Methods](#category-access-methods)
   - [Category Modification Methods](#category-modification-methods)
   - [File I/O Methods](#file-io-methods)
   - [Utility Methods](#utility-methods)
4. [Usage Examples](#usage-examples)
5. [Important Considerations](#important-considerations)

---

## Overview

The `mmcif.py` module provides comprehensive utilities for working with mmCIF files in the OneDep system. It includes:

- **Standalone functions** for database queries and configuration access
- **mmcifHandling class** for complete mmCIF file manipulation

This module is the primary interface for reading, modifying, and writing mmCIF files in remediation workflows. It integrates with OneDep's file system, database, and configuration infrastructure.

---

## Standalone Functions

### `get_depid_from_pdb()`

**Description:**  
Retrieves the deposition ID (depID) from a PDB ID by querying the OneDep database.

**Signature:**
```python
def get_depid_from_pdb(pdbid):
```

**Parameters:**
- `pdbid` (str): PDB ID (e.g., "1ABC")

**Returns:**
- `str` or `None`: Deposition ID (depID) if found, `None` otherwise

**Example:**
```python
from remediation.utils.mmcif import get_depid_from_pdb

depid = get_depid_from_pdb("1ABC")
if depid:
    print(f"Deposition ID: {depid}")
```

---

### `get_pdbid_from_depid()`

**Description:**  
Retrieves the PDB ID from a deposition ID (depID) by querying the OneDep database.

**Signature:**
```python
def get_pdbid_from_depid(depid):
```

**Parameters:**
- `depid` (str): Deposition ID (e.g., "D_0000123456")

**Returns:**
- `str` or `None`: PDB ID if found, `None` otherwise

**Example:**
```python
from remediation.utils.mmcif import get_pdbid_from_depid

pdbid = get_pdbid_from_depid("D_0000123456")
if pdbid:
    print(f"PDB ID: {pdbid}")
```

---

### `get_exp_method_from_depid()`

**Description:**  
Retrieves the experimental method from a deposition ID by querying the OneDep database.

**Signature:**
```python
def get_exp_method_from_depid(depid):
```

**Parameters:**
- `depid` (str): Deposition ID (e.g., "D_0000123456")

**Returns:**
- `str` or `None`: Experimental method if found, `None` otherwise

**Example:**
```python
from remediation.utils.mmcif import get_exp_method_from_depid

exp_method = get_exp_method_from_depid("D_0000123456")
if exp_method:
    print(f"Experimental method: {exp_method}")
```

---

### `return_lastest_mmcif_from_pdb()`

**Description:**  
Gets the path to the latest mmCIF model file for a given PDB ID. This function combines `get_depid_from_pdb()` and `mmcifHandling` to retrieve the file path.

**Signature:**
```python
def return_lastest_mmcif_from_pdb(pdbid):
```

**Parameters:**
- `pdbid` (str): PDB ID (e.g., "1ABC")

**Returns:**
- `str` or `None`: Path to latest mmCIF file if found, `None` otherwise

**Example:**
```python
from remediation.utils.mmcif import return_lastest_mmcif_from_pdb

mmcif_path = return_lastest_mmcif_from_pdb("1ABC")
if mmcif_path:
    print(f"mmCIF file: {mmcif_path}")
```

---

### `get_config_info_variable()`

**Description:**  
Retrieves a configuration variable value from the OneDep site configuration.

**Signature:**
```python
def get_config_info_variable(variable):
```

**Parameters:**
- `variable` (str): Configuration variable name (will be converted to uppercase)

**Returns:**
- Value of the configuration variable (type depends on variable)

**Example:**
```python
from remediation.utils.mmcif import get_config_info_variable

ccd_path = get_config_info_variable("SITE_CC_CVS_PATH")
print(f"CCD CVS path: {ccd_path}")
```

---

## mmcifHandling Class

The `mmcifHandling` class provides comprehensive functionality for working with mmCIF files in the OneDep system. It handles file path resolution, parsing, category manipulation, and file writing.

### Initialization

#### `__init__()`

**Description:**  
Initializes a new `mmcifHandling` instance for working with a specific deposition.

**Signature:**
```python
def __init__(
    self,
    depID,
    IoAdapter=IoAdapterCore(),
    log=sys.stderr,
    filesource="archive",
    milestone=None,
    instance_id=None,
    siteId=getSiteId(),
    skip_working_path=False,
):
```

**Parameters:**
- `depID` (str): Deposition ID (required)
- `IoAdapter` (object): mmCIF I/O adapter (default: `IoAdapterCore()`)
- `log` (file-like): Log file handler (default: `sys.stderr`)
- `filesource` (str): File source location (default: `"archive"`)
- `milestone` (str, optional): Milestone identifier
- `instance_id` (str, optional): Instance ID
- `siteId` (str): Site ID (default: from `getSiteId()`)
- `skip_working_path` (bool): If `True`, skip creating working directory (default: `False`)

**Example:**
```python
from remediation.utils.mmcif import mmcifHandling

# Basic initialization
mmcif_obj = mmcifHandling(depID="D_0000123456")

# With custom options
mmcif_obj = mmcifHandling(
    depID="D_0000123456",
    filesource="archive",
    skip_working_path=False
)
```

---

### File Path Retrieval Methods

These methods retrieve paths to various file types associated with the deposition.

#### `get_archive_path()`
Returns the archive path for the deposition.

#### `get_latest_model()`
Returns path to the latest model mmCIF file.

#### `get_first_model()`
Returns path to the first/original model mmCIF file.

#### `get_next_model()`
Returns path to the next version model mmCIF file.

#### `get_latest_sf()` / `get_next_sf()`
Returns path to latest/next structure factors file.

#### `get_latest_cs()` / `get_next_cs()`
Returns path to latest/next chemical shifts file.

#### `get_latest_mr()` / `get_next_mr()`
Returns path to latest/next molecular restraints file.

#### `get_latest_str()` / `get_next_str()`
Returns path to latest/next NMR combined structure file.

#### `get_latest_em_vol()`
Returns path to latest EM volume file.

#### `get_latest_pdbx_for_content_type(content_type)`
Returns path to latest pdbx file for a content type.

#### `get_latest_for_content_type_format(content_type, file_format, partition="1")`
Returns path to latest file for content type and format.

#### `get_first_for_content_type_format(content_type, file_format, partition="1")`
Returns path to first file for content type and format.

#### `get_next_for_content_type_format(content_type, file_format, partition="1")`
Returns path to next file for content type and format.

#### `get_latest_filename_for_content_type_format(content_type, file_format, partition="1")`
Returns filename (not full path) for latest file.

---

### File Copying Methods

These methods copy files to/from working directories.

#### `copy_first_model_to_working()`
Copies first model to working directory. Returns path or `False`.

#### `copy_latest_model_to_working()`
Copies latest model to working directory. Returns path or `False`.

#### `copy_latest_sf_to_working()` / `copy_latest_cs_to_working()` / `copy_latest_mr_to_working()` / `copy_latest_str_to_working()`
Copies latest structure factors/chemical shifts/restraints/NMR structure to working directory.

#### `copy_output_to_next_model()`
Copies output file to next model version. Returns `True`/`False`.

#### `copy_output_to_next_cs()` / `copy_output_to_next_mr()` / `copy_output_to_next_str()`
Copies output file to next version of CS/MR/STR files.

#### `copy_output_to_next(in_file, content_type, file_format, partition)`
Generic method to copy file to next version.

---

### Category Access Methods

These methods retrieve data from mmCIF categories.

#### `parse_mmcif()`
Parses the mmCIF file into memory. Must be called before accessing categories.

**Returns:** Parsed mmCIF data object or `None`

#### `get_category(category)`
Gets a category object from the parsed mmCIF data.

**Parameters:**
- `category` (str): Category name (e.g., `"atom_site"`)

**Returns:** Category object or `None`

#### `get_category_keys(category)`
Gets dictionary of category keys (items) and their indices.

**Returns:** Dictionary mapping item names to indices

#### `get_category_list_of_dictionaries(category)`
Gets category data as a list of dictionaries (one per row).

**Returns:** List of dictionaries, each representing a row

#### `get_cat_item_value(category, item, row=0)`
Gets a single item value from a category.

**Parameters:**
- `category` (str): Category name
- `item` (str): Item name
- `row` (int): Row index (default: 0)

**Returns:** Item value (string)

#### `get_cat_item_values(category, item)`
Gets all values for an item across all rows.

**Returns:** List of values

#### `get_cat_item_values_row(category, item, row)`
Gets item value from specific row.

**Returns:** Item value (string)

#### `get_cat_items_values(category, item_list)`
Gets values for multiple items from a category.

**Parameters:**
- `item_list` (list): List of item names

**Returns:** List of lists, each inner list contains values for one row

---

### Category Modification Methods

These methods modify mmCIF category data.

#### `set_item(category, item, value, row_index=0)`
Sets a single item value in a category.

**Parameters:**
- `category` (str): Category name
- `item` (str): Item name
- `value` (str): Value to set
- `row_index` (int): Row index (default: 0)

#### `set_item_where(category, item_to_set, value_to_set, item_to_test, value_to_test, item_to_test2=None, value_to_test2=None)`
Sets an item value where another item matches a condition.

**Parameters:**
- `item_to_set` (str): Item to modify
- `value_to_set` (str): New value
- `item_to_test` (str): Item to test
- `value_to_test` (str): Value to match
- `item_to_test2` (str, optional): Second test item
- `value_to_test2` (str, optional): Second test value

#### `add_new_category(category, cat_item_value_dict)`
Adds a new category to the mmCIF file.

**Parameters:**
- `cat_item_value_dict` (dict): Dictionary with `"items"` (list) and `"values"` (list of lists)

#### `add_data_to_category(cat_dict)`
Adds rows to an existing category or creates new category.

**Parameters:**
- `cat_dict` (dict): Dictionary with category structure (see format below)

#### `remove_category(category)`
Removes an entire category from the mmCIF file.

#### `remove_row(category, row=0)`
Removes a specific row from a category.

---

### File I/O Methods

#### `set_input_mmcif(input_path)`
Sets the input mmCIF file path.

#### `set_output_mmcif(output_path)`
Sets the output mmCIF file path.

#### `write_mmcif()`
Writes the modified mmCIF data to the output file.

---

### Utility Methods

#### `check_cif_dict_format(cif_dict)`
Validates the format of a category dictionary.

**Expected format:**
```python
{
    'category_name': {
        'items': ['item1', 'item2', ...],
        'values': [['value1', 'value2', ...], ...]
    }
}
```

**Returns:** `True` if format is valid, `False` otherwise

#### `remove_working_path()`
Removes the temporary working directory.

---

## Usage Examples

### Example 1: Basic File Access

```python
from remediation.utils.mmcif import mmcifHandling

# Initialize
mmcif_obj = mmcifHandling(depID="D_0000123456")

# Get latest model path
latest_model = mmcif_obj.get_latest_model()
print(f"Latest model: {latest_model}")

# Copy to working directory
working_file = mmcif_obj.copy_latest_model_to_working()
if working_file:
    print(f"Working file: {working_file}")
```

### Example 2: Reading Category Data

```python
from remediation.utils.mmcif import mmcifHandling

mmcif_obj = mmcifHandling(depID="D_0000123456")
mmcif_obj.set_input_mmcif(mmcif_obj.get_latest_model())
mmcif_obj.parse_mmcif()

# Get category as list of dictionaries
atom_site = mmcif_obj.get_category_list_of_dictionaries("atom_site")
print(f"Number of atoms: {len(atom_site)}")

# Get specific item values
pdb_ids = mmcif_obj.get_cat_item_values("database_2", "database_code")
print(f"PDB IDs: {pdb_ids}")

# Get single value
entry_id = mmcif_obj.get_cat_item_value("entry", "id", row=0)
print(f"Entry ID: {entry_id}")
```

### Example 3: Modifying Category Data

```python
from remediation.utils.mmcif import mmcifHandling

mmcif_obj = mmcifHandling(depID="D_0000123456")
mmcif_obj.set_input_mmcif(mmcif_obj.get_latest_model())
mmcif_obj.parse_mmcif()

# Set a single item value
mmcif_obj.set_item("entry", "id", "1ABC", row_index=0)

# Set item where condition matches
mmcif_obj.set_item_where(
    category="atom_site",
    item_to_set="label_atom_id",
    value_to_set="CA",
    item_to_test="label_comp_id",
    value_to_test="ALA"
)

# Set output and write
mmcif_obj.set_output_mmcif("output.cif")
mmcif_obj.write_mmcif()
```

### Example 4: Adding New Category

```python
from remediation.utils.mmcif import mmcifHandling

mmcif_obj = mmcifHandling(depID="D_0000123456")
mmcif_obj.set_input_mmcif(mmcif_obj.get_latest_model())
mmcif_obj.parse_mmcif()

# Add new category
new_category = {
    "items": ["id", "name", "value"],
    "values": [["1", "test", "data"]]
}
mmcif_obj.add_new_category("pdbx_test_category", new_category)

mmcif_obj.set_output_mmcif("output.cif")
mmcif_obj.write_mmcif()
```

### Example 5: Complete Remediation Workflow

```python
from remediation.utils.mmcif import mmcifHandling

def process_entry(depid):
    """Complete workflow for processing an entry"""
    # Initialize
    mmcif_obj = mmcifHandling(depID=depid)
    
    # Copy latest model to working directory
    working_file = mmcif_obj.copy_latest_model_to_working()
    if not working_file:
        print(f"Error: No model file for {depid}")
        return False
    
    # Set input and parse
    mmcif_obj.set_input_mmcif(working_file)
    mmcif_obj.parse_mmcif()
    
    # Perform modifications
    # ... your remediation logic here ...
    
    # Set output
    mmcif_obj.set_output_mmcif(working_file)
    
    # Write modified file
    mmcif_obj.write_mmcif()
    
    # Copy to next version
    success = mmcif_obj.copy_output_to_next_model()
    
    # Cleanup
    mmcif_obj.remove_working_path()
    
    return success

# Usage
success = process_entry("D_0000123456")
```

### Example 6: Using Standalone Functions

```python
from remediation.utils.mmcif import (
    get_depid_from_pdb,
    get_pdbid_from_depid,
    return_lastest_mmcif_from_pdb
)

# Convert PDB ID to depID
depid = get_depid_from_pdb("1ABC")
if depid:
    print(f"Deposition ID: {depid}")
    
    # Get latest mmCIF path
    mmcif_path = return_lastest_mmcif_from_pdb("1ABC")
    print(f"mmCIF file: {mmcif_path}")
    
    # Convert back
    pdbid = get_pdbid_from_depid(depid)
    print(f"PDB ID: {pdbid}")
```

---

## Important Considerations

### 1. Working Directory
- A temporary working directory is created by default
- Use `skip_working_path=True` to disable this
- Always call `remove_working_path()` when done to clean up

### 2. File Parsing
- Must call `parse_mmcif()` before accessing categories
- Set input path with `set_input_mmcif()` before parsing
- Parsing loads file into memory

### 3. File Writing
- Set output path with `set_output_mmcif()` before writing
- Call `write_mmcif()` to write changes
- Use `copy_output_to_next_*()` methods to save to archive

### 4. Category Access
- Categories are accessed by name (e.g., `"atom_site"`)
- Items within categories are accessed by item name
- Row indices start at 0

### 5. Data Types
- All values are returned as strings
- Convert to appropriate types if needed (int, float, etc.)

### 6. OneDep Integration
- Requires OneDep infrastructure and database access
- File paths are resolved through OneDep's `PathInfo` system
- Configuration is obtained from site config

### 7. Error Handling
- Methods return `None` or `False` on failure
- Check return values before proceeding
- Review log output for detailed error messages

---

## Related Files

- **Module:** `remediation/utils/mmcif.py`
- **Related:** [Archive Restore Utility](archive_restore.md) - Copy a previous archive `.V*` file to the next version
- **Related:** [Parse Utilities](parse.md) - Alternative parsing methods
- **Related:** [Ligand Utilities](ligand.md) - CCD file path utilities
- **Dependencies:** OneDep mmCIF parser, database APIs, PathInfo system

---

## Version History

This documentation covers the mmCIF utilities as of the current codebase state. The module provides comprehensive mmCIF file handling capabilities through the `mmcifHandling` class and supporting functions.


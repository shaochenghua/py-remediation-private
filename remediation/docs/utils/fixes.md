# Entry Fix Utilities Documentation

**Module:** `remediation/utils/fixes/`  
**Part of:** Utils Documentation Suite

This document provides comprehensive documentation for utility modules that perform various remediation fixes on PDB entries. These modules handle CCD (Chemical Component Dictionary) manipulations, struct_conn modifications, and entry updates.

> 📚 **See also:** [Utils Documentation README](README.md) | [Documentation Plan](DOCUMENTATION_PLAN.md) | [Annotation Pack Utilities](ann_pack.md)

## Table of Contents

1. [Overview](#overview)
2. [Data Handling Utilities](#data-handling-utilities)
3. [Add CCDs to Polymer](#add-ccds-to-polymer)
4. [Remove CCDs from Polymer](#remove-ccds-from-polymer)
5. [Split CCDs in Entry](#split-ccds-in-entry)
6. [Merge CCDs in Entry](#merge-ccds-in-entry)
7. [Replace CCDs in Entry](#replace-ccds-in-entry)
8. [Reparent CCDs in Entry](#reparent-ccds-in-entry)
9. [Remove Struct_conns](#remove-struct_conns)
10. [Usage Examples](#usage-examples)
11. [Important Considerations](#important-considerations)

---

## Overview

The `fixes/` directory contains 8 modules that perform various remediation operations on PDB entries:

1. **`data_handling.py`** - Shared utility functions for data processing
2. **`add_ccds_to_polymer_in_entry.py`** - Add non-polymer CCDs to polypeptide sequences
3. **`remove_ccds_from_polymer_in_entry.py`** - Remove CCDs from polypeptide sequences
4. **`split_ccds_in_entry.py`** - Split one polymer CCD into two CCDs
5. **`merge_ccds_in_entry.py`** - Merge two CCDs into one polymer CCD
6. **`replace_ccds_in_entry.py`** - Replace all instances of one CCD with another
7. **`reparent_ccds_in_entry.py`** - Update CCD parent information
8. **`remove_struct_conns.py`** - Remove struct_conn records from entries

**Common Patterns:**
- All modules have a `run()` function as the main entry point
- Most modules use annotation pack tools (via `remediation.utils.ann_pack`)
- Most modules require mapping files or DataFrames with remediation data
- All modules read/write mmCIF files using `mmcifHandling`
- Most modules generate CSV logs of operations

---

## Data Handling Utilities

**Module:** `remediation/utils/fixes/data_handling.py`

Shared utility functions used across multiple fix modules.

### `filter_df_by_ccds_and_entries()`

**Description:**  
Filters a DataFrame to keep rows that either:
- Run on all entries containing specified CCDs, OR
- Specifically name an entry to run the process on

**Signature:**
```python
def filter_df_by_ccds_and_entries(df, pdb_id, ccds_affected, ccd_col):
```

**Parameters:**
- `df` (pd.DataFrame): DataFrame containing CCDs to process
- `pdb_id` (str): PDB ID of the entry
- `ccds_affected` (list): List of CCDs to perform process on in entry
- `ccd_col` (str): Column name in DF to filter based on CCDs affected

**Returns:**
- `pd.DataFrame`: Filtered DataFrame

**How It Works:**
1. Filters rows where `ccd_col` is in `ccds_affected`
2. Handles entry-specific rows (where `entries_affected != "all"`)
3. Handles generic rows (where `entries_affected == "all"`)
4. Combines both types of rows

**Example Usage:**
```python
from remediation.utils.fixes.data_handling import filter_df_by_ccds_and_entries

# Filter split DataFrame for specific entry
filtered_df = filter_df_by_ccds_and_entries(
    df=split_df,
    pdb_id="1ABC",
    ccds_affected=["MYR", "ACE"],
    ccd_col="ccd_id_to_split"
)
```

---

### `check_all_atom_mappings_exist()`

**Description:**  
Validates that all required atom mappings exist for a given process (split, merge, or replace).

**Signature:**
```python
def check_all_atom_mappings_exist(map_type, df_summary, df_map):
```

**Parameters:**
- `map_type` (str): Type of mapping - "split", "merge", or "replace"
- `df_summary` (pd.DataFrame): DataFrame summarizing mappings required
- `df_map` (pd.DataFrame): DataFrame containing atom mappings

**Returns:**
- `None`

**Raises:**
- **SystemExit:** If any required mappings are missing

**How It Works:**
- Generates expected mapping IDs based on `map_type` and `df_summary`
- Compares with existing mapping IDs in `df_map`
- Exits with error message if mappings are missing

**Example Usage:**
```python
from remediation.utils.fixes.data_handling import check_all_atom_mappings_exist

# Validate split mappings
check_all_atom_mappings_exist(
    map_type="split",
    df_summary=split_summary_df,
    df_map=split_mapping_df
)
```

---

### `find_struct_conns_by_ccd()`

**Description:**  
Finds all `struct_conn` records that contain a specified CCD ID.

**Signature:**
```python
def find_struct_conns_by_ccd(mmcif_obj, ccd_id):
```

**Parameters:**
- `mmcif_obj` (mmcifHandling): CIF object to search
- `ccd_id` (str): CCD ID used to find link records

**Returns:**
- `pd.DataFrame`: DataFrame containing struct_conn records where `ccd_id` is found

**How It Works:**
1. Gets `struct_conn` category from mmCIF
2. Searches for rows where CCD is `ptnr1` or `ptnr2`
3. Normalizes data (ligand vs polymer partner)
4. Returns DataFrame with standardized column names

**Example Usage:**
```python
from remediation.utils.fixes.data_handling import find_struct_conns_by_ccd

# Find all links containing ACE
links_df = find_struct_conns_by_ccd(mmcif_obj, "ACE")
```

---

## Add CCDs to Polymer

**Module:** `remediation/utils/fixes/add_ccds_to_polymer_in_entry.py`

Adds non-polymer CCDs to polypeptide sequences at N- or C-termini.

### `run()`

**Description:**  
Main function that adds CCD IDs to polymer sequences. For each CCD to add:
1. Finds struct_conn records containing the CCD
2. Validates the CCD is non-polymer
3. Validates it's attached to a polypeptide
4. Validates it's at the correct terminus
5. Runs MergePolymer annotation pack tool

**Signature:**
```python
def run(add_polypeptide_df, ccds_to_add, input_path, output_path, log_path):
```

**Parameters:**
- `add_polypeptide_df` (pd.DataFrame): DataFrame containing CCDs to add to polypeptide
  - Required columns: `ccd_id`, `terminus_to_add_to` ("n_terminus" or "c_terminus")
- `ccds_to_add` (list): List of CCD IDs to add to polymer sequence
- `input_path` (str): Path to input CIF file
- `output_path` (str): Path to output CIF file
- `log_path` (str): Path where log output will be written (as CSV rows)

**Returns:**
- `bool`: True if CCDs were added, False otherwise

**Validation Checks:**
1. **`check_lig_non_poly()`** - Verifies CCD is in `pdbx_entity_nonpoly`
2. **`check_attached_to_polypeptide()`** - Verifies polymer is polypeptide type
3. **`check_lig_position()`** - Verifies CCD is at correct terminus

**Log Dictionary:**
- `dep_id` - Entry ID
- `ccds_added` - "Y" if added, "N" if not
- `ccd_found_in_struct_conn` - "Y" if found in struct_conn
- `ccd_is_non_poly` - "Y" if non-polymer
- `ccd_attached_to_polypeptide` - "Y" if attached to polypeptide
- `ccd_on_terminus` - "Y" if on correct terminus

**Example Usage:**
```python
from remediation.utils.fixes.add_ccds_to_polymer_in_entry import run
import pandas as pd

# Prepare data
add_df = pd.DataFrame({
    "ccd_id": ["ACE"],
    "terminus_to_add_to": ["n_terminus"]
})

# Run addition
result = run(
    add_polypeptide_df=add_df,
    ccds_to_add=["ACE"],
    input_path="input.cif",
    output_path="output.cif",
    log_path="add_ccds.log"
)
```

---

### Helper Functions

#### `check_lig_non_poly()`
Checks whether ligand CCD is not part of the polymer sequence.

#### `check_attached_to_polypeptide()`
Checks whether polymer CCD is part of a polypeptide sequence.

#### `check_lig_position()`
Checks whether ligand CCD is located at the specified end of the sequence (N- or C-terminus).

#### `get_group_arg_list()`
Creates group argument list for MergePolymer command from links to process.

---

## Remove CCDs from Polymer

**Module:** `remediation/utils/fixes/remove_ccds_from_polymer_in_entry.py`

Removes CCDs from polypeptide sequences at N- or C-termini.

### `run()`

**Description:**  
Main function that removes CCD IDs from polymer sequences. For each CCD to remove:
1. Finds struct_conn records containing the CCD
2. Validates both CCDs are in the same polypeptide
3. Validates CCDs are at terminal ends
4. Runs SplitPolymer annotation pack tool

**Signature:**
```python
def run(ccds_to_remove, input_path, output_path, log_path):
```

**Parameters:**
- `ccds_to_remove` (list): List of CCD IDs to remove from polymer sequence
- `input_path` (str): Path to input CIF file
- `output_path` (str): Path to output CIF file
- `log_path` (str): Path where log output will be written (as CSV rows)

**Returns:**
- `bool`: True if CCDs were removed, False otherwise

**Validation Checks:**
1. **`check_both_poly()`** - Verifies both CCDs are in the same polymer sequence
2. **`check_ccds_position()`** - Verifies CCDs are consecutive and at terminal ends

**Log Dictionary:**
- `dep_id` - Entry ID
- `ccds_removed` - "Y" if removed, "N" if not
- `ccd_found_in_struct_conn` - "Y" if found in struct_conn
- `both_ccds_in_polypeptide` - "Y" if both in polypeptide
- `ccd_on_terminus` - "Y" if on terminus

**Example Usage:**
```python
from remediation.utils.fixes.remove_ccds_from_polymer_in_entry import run

# Run removal
result = run(
    ccds_to_remove=["MYR"],
    input_path="input.cif",
    output_path="output.cif",
    log_path="remove_ccds.log"
)
```

---

### Helper Functions

#### `check_both_poly()`
Checks whether both CCDs in a link belong to the same polymer sequence.

#### `check_ccds_position()`
Checks whether CCDs are consecutive and located at either terminal end. Returns terminus location.

#### `get_split_arg_list()`
Creates split argument list for SplitPolymer command from links to process.

---

## Split CCDs in Entry

**Module:** `remediation/utils/fixes/split_ccds_in_entry.py`

Splits one polymer CCD instance into two CCDs within a PDB entry.

### `run()`

**Description:**  
Main function that splits CCDs in an entry. For each CCD to split:
1. Filters split DataFrame by entry
2. Generates mapping CIF files (if needed)
3. Finds all instances of the CCD in polypeptide chains
4. Runs split operation for each instance

**Signature:**
```python
def run(split_df, ccds_to_split, mapping_path, input_path, output_path):
```

**Parameters:**
- `split_df` (pd.DataFrame): DataFrame containing CCDs to split
  - Required columns: `ccd_id_to_split`, `ccd_id_split_1`, `ccd_id_split_2`, `entries_affected`
- `ccds_to_split` (list): List of CCDs to split in entry
- `mapping_path` (str): Path to directory containing mapping CIF files
- `input_path` (str): Path to input CIF file
- `output_path` (str): Path to output CIF file

**Returns:**
- `bool`: True if entry was modified, False otherwise

**How It Works:**
1. Filters split DataFrame by PDB ID and CCDs
2. For each split operation:
   - Locates mapping template file
   - Finds all instances in polypeptide chains
   - Runs `run_split()` for each instance
3. Uses annotation pack `run_split()` which calls:
   - `GetCombineCoord` - Prepares coordinate files
   - `GenMappingFile` - Generates mapping file
   - `UpdateEntry` - Updates entry with split

**Example Usage:**
```python
from remediation.utils.fixes.split_ccds_in_entry import run
import pandas as pd

# Prepare data
split_df = pd.DataFrame({
    "ccd_id_to_split": ["MYR"],
    "ccd_id_split_1": ["ACE"],
    "ccd_id_split_2": ["GLY"],
    "entries_affected": ["all"]
})

# Run split
result = run(
    split_df=split_df,
    ccds_to_split=["MYR"],
    mapping_path="./mappings",
    input_path="input.cif",
    output_path="output.cif"
)
```

---

### `write_split_mapping_cifs()`

**Description:**  
Generates split mapping CIF files for all CCDs to split. Creates mapping files that define how atoms map from the merged CCD to the two split CCDs.

**Signature:**
```python
def write_split_mapping_cifs(df_summary, df_map, output_path):
```

**Parameters:**
- `df_summary` (pd.DataFrame): DataFrame summarizing mappings required
- `df_map` (pd.DataFrame): DataFrame containing atom mapping
- `output_path` (str): Path to output directory

**Returns:**
- `None`

**What It Does:**
- Reads source CCD file
- Updates `chem_comp` category (sets release status, subcomponent list)
- Updates `chem_comp_atom` category with component mappings
- Writes mapping CIF file

---

## Merge CCDs in Entry

**Module:** `remediation/utils/fixes/merge_ccds_in_entry.py`

Merges two CCDs into one polymer CCD within a PDB entry.

### `run()`

**Description:**  
Main function that merges CCDs in an entry. For each CCD to merge:
1. Finds struct_conn links that need merging
2. Generates mapping CIF files for each link
3. Runs merge operation using UpdateEntry tool

**Signature:**
```python
def run(merge_df, ccds_to_merge, merge_map_df, input_path, output_path):
```

**Parameters:**
- `merge_df` (pd.DataFrame): DataFrame containing CCDs to merge
  - Required columns: `ccd_id_to_merge`, `ccd_id_to_merge_with`, `link_atom_1`, `link_atom_2`, `ccd_id_merged`, `entries_affected`
- `ccds_to_merge` (list): List of CCDs to merge in entry
- `merge_map_df` (pd.DataFrame): DataFrame containing atom mappings for CCDs to merge
- `input_path` (str): Path to input CIF file
- `output_path` (str): Path to output CIF file

**Returns:**
- `bool`: True if entry was modified, False otherwise

**How It Works:**
1. For each CCD to merge:
   - Filters merge DataFrame
   - Finds links in struct_conn using `find_links()`
   - Generates mapping CIF files using `get_merge_cif_files()`
   - Runs `run_merge()` annotation pack tool
2. Uses annotation pack `run_merge()` which calls `UpdateEntry` with `-merge_polymer_residue` flag

**Example Usage:**
```python
from remediation.utils.fixes.merge_ccds_in_entry import run
import pandas as pd

# Prepare data
merge_df = pd.DataFrame({
    "ccd_id_to_merge": ["ACE"],
    "ccd_id_to_merge_with": ["GLY"],
    "link_atom_1": ["C"],
    "link_atom_2": ["N"],
    "ccd_id_merged": ["ACEGLY"],
    "entries_affected": ["all"]
})

merge_map_df = pd.DataFrame({
    "merged_ccd_id": ["ACEGLY"],
    "split_ccd_id": ["ACE", "GLY"],
    "split_atom_id": ["C", "N"],
    "merged_atom_id": ["C", "N"]
})

# Run merge
result = run(
    merge_df=merge_df,
    ccds_to_merge=["ACE"],
    merge_map_df=merge_map_df,
    input_path="input.cif",
    output_path="output.cif"
)
```

---

### Helper Functions

#### `find_links()`
Finds links in struct_conn category where CCDs need merging based on merge DataFrame.

#### `get_atoms_info()`
Gets atom information that matches residues in a link.

#### `get_pdbx_match_mapping_dict()`
Creates `pdbx_match_mapping` category dictionary from model atoms and mapping DataFrame.

#### `get_mapping_dict_list()`
Gets list of `pdbx_match_mapping` dictionaries for all models in the CIF file.

#### `is_mapping_complete()`
Validates that all atoms in mapping have complete information (no None values).

#### `write_merge_cif()`
Writes temporary merge mapping CIF file with `pdbx_match_header` and `pdbx_match_mapping` categories.

#### `get_merge_cif_files()`
Produces temporary merge CIF files for all links that need merging.

#### `get_pdbx_match_header_dict()`
Gets `pdbx_match_header` category dictionary for a specific merged CCD ID.

---

## Replace CCDs in Entry

**Module:** `remediation/utils/fixes/replace_ccds_in_entry.py`

Replaces all instances of one CCD with another CCD within a PDB entry.

### `run()`

**Description:**  
Main function that replaces CCDs in an entry. Supports three types of replacements:
1. **Residue** - CCDs that are part of polypeptide sequences
2. **Linked** - CCDs linked to polypeptide sequences (via struct_conn)
3. **Standalone** - CCDs that form no struct_conn records

**Signature:**
```python
def run(replace_df, ccds_to_replace, replace_mapping_df, input_path, output_path):
```

**Parameters:**
- `replace_df` (pd.DataFrame): DataFrame containing CCDs to replace
  - Required columns: `ccd_id_to_replace`, `ccd_id_new`, `ccd_type` ("residue", "linked", or "standalone"), `entries_affected`
- `ccds_to_replace` (list): List of CCDs to replace in entry
- `replace_mapping_df` (pd.DataFrame): DataFrame containing replace atom mappings
  - Required columns: `original_ccd_id`, `original_atom_id`, `new_ccd_id`, `new_atom_id`
- `input_path` (str): Path to input CIF file
- `output_path` (str): Path to output CIF file

**Returns:**
- `bool`: True if entry was modified, False otherwise

**How It Works:**
1. Filters replace DataFrame by PDB ID and CCDs
2. Generates mapping file using `gen_replace_mapping_file()`
3. Runs `run_replace()` annotation pack tool
4. Uses annotation pack `run_replace()` which calls `updateInstance` tool

**Example Usage:**
```python
from remediation.utils.fixes.replace_ccds_in_entry import run
import pandas as pd

# Prepare data
replace_df = pd.DataFrame({
    "ccd_id_to_replace": ["OLD"],
    "ccd_id_new": ["NEW"],
    "ccd_type": ["residue"],
    "entries_affected": ["all"]
})

replace_mapping_df = pd.DataFrame({
    "original_ccd_id": ["OLD"],
    "original_atom_id": ["C1"],
    "new_ccd_id": ["NEW"],
    "new_atom_id": ["C1"]
})

# Run replace
result = run(
    replace_df=replace_df,
    ccds_to_replace=["OLD"],
    replace_mapping_df=replace_mapping_df,
    input_path="input.cif",
    output_path="output.cif"
)
```

---

### `gen_replace_mapping_file()`

**Description:**  
Generates replace mapping file by finding all instances of CCDs to replace in entry. Creates mapping file with `pdbx_instance_assignment` and `pdbx_atom_mapping` categories.

**Signature:**
```python
def gen_replace_mapping_file(mmcif_obj, replace_df, replace_mapping_df, output_map_path):
```

**Parameters:**
- `mmcif_obj` (mmcifHandling): Entry mmCIF object
- `replace_df` (pd.DataFrame): DataFrame containing CCDs to replace
- `replace_mapping_df` (pd.DataFrame): DataFrame containing replace atom mappings
- `output_map_path` (str): Path to output map file

**Returns:**
- `None`

**What It Does:**
- Filters atom_site rows based on `ccd_type`:
  - **Residue:** Only polypeptide chains
  - **Linked:** Linked to polypeptides (via struct_conn)
  - **Standalone:** No struct_conn records
- Creates instance IDs for each instance to replace
- Generates `pdbx_instance_assignment` category
- Generates `pdbx_atom_mapping` category
- Writes mapping CIF file

---

### `filter_atom_site_rows()`

**Description:**  
Filters atom_site rows to keep only those that match the replacement type (standalone or linked to polypeptide).

**Signature:**
```python
def filter_atom_site_rows(option, atom_site_rows, nonpoly_asym_ids, polypep_asym_ids, df_covale_links):
```

**Parameters:**
- `option` (str): Either "linked_to_polypep" or "standalone"
- `atom_site_rows` (pd.DataFrame): DataFrame of atom_site rows to filter
- `nonpoly_asym_ids` (list): List of non-polymer asym IDs
- `polypep_asym_ids` (list): List of polypeptide asym IDs
- `df_covale_links` (pd.DataFrame): DataFrame of covalent struct_conn records

**Returns:**
- `pd.DataFrame`: Filtered DataFrame containing atom_site rows

---

## Reparent CCDs in Entry

**Module:** `remediation/utils/fixes/reparent_ccds_in_entry.py`

Updates model file to reflect changes to CCD parents. This runs Maxit to update entry sequence data, then updates PCM data.

### `run()`

**Description:**  
Processes PDB entry to update CCD parents. Runs Maxit CIF2CIF conversion and regenerates struct_conn and PCM data.

**Signature:**
```python
def run(input_path, output_path):
```

**Parameters:**
- `input_path` (str): Path to input CIF file
- `output_path` (str): Path to output CIF file

**Returns:**
- `bool`: Always returns True

**What It Does:**
1. Runs `run_maxit_cif2cif()` - Updates CIF file using Maxit (updates `entity_poly` and other derived categories)
2. Runs `run_struct_conn_and_pcm_gen()` - Regenerates struct_conn and PCM data

**Example Usage:**
```python
from remediation.utils.fixes.reparent_ccds_in_entry import run

# Run reparent
result = run(
    input_path="input.cif",
    output_path="output.cif"
)
```

**Note:** This function is typically used after CCD parent information has been updated in the CCD files themselves. The function updates the entry to reflect these changes.

---

## Remove Struct_conns

**Module:** `remediation/utils/fixes/remove_struct_conns.py`

Removes struct_conn records from a single mmCIF model file.

### `run()`

**Description:**  
Main function that removes struct_conn records from an entry. Removes links specified in the DataFrame and adds skip loop for link task if needed.

**Signature:**
```python
def run(links_df, dep_id, input_path, output_path, log_path):
```

**Parameters:**
- `links_df` (pd.DataFrame): DataFrame containing links that need removing
  - Required columns: `ccd_id_1`, `atom_id_1`, `ccd_id_2`, `atom_id_2`
- `dep_id` (str): Dep_ID of entry (for logging)
- `input_path` (str): Path to input CIF file
- `output_path` (str): Path to output CIF file
- `log_path` (str): Path where log output will be written (as CSV rows)

**Returns:**
- `bool`: True if links were removed, False otherwise

**What It Does:**
1. Converts links DataFrame to tuple format
2. Finds struct_conn rows matching links
3. Removes matching rows (or entire category if all links removed)
4. Adds skip loop for "link" task if links were removed
5. Writes updated CIF file

**Log Dictionary:**
- `dep_id` - Entry ID
- `links_removed` - "Y" if removed, "N" if not
- `struct_conn_category_removed` - "Y" if entire category removed
- `skip_link_added` - "Y" if skip loop added
- `skip_link_already_existed` - "Y" if skip loop already existed
- `number_link_rows_removed` - Number of rows removed

**Example Usage:**
```python
from remediation.utils.fixes.remove_struct_conns import run
import pandas as pd

# Prepare data
links_df = pd.DataFrame({
    "ccd_id_1": ["ACE"],
    "atom_id_1": ["C"],
    "ccd_id_2": ["GLY"],
    "atom_id_2": ["N"]
})

# Run removal
result = run(
    links_df=links_df,
    dep_id="D_0000123456",
    input_path="input.cif",
    output_path="output.cif",
    log_path="remove_links.log"
)
```

---

### Helper Functions

#### `find_struct_conn_rows()`
Finds rows in struct_conn category that match links to be removed.

#### `remove_rows()`
Removes rows from a category based on row indices (handles index updates after removals).

#### `convert_links_df_to_tuples()`
Converts DataFrame of links to tuple format (sets of atom pairs).

#### `add_skip_loop()`
Adds skip loop for "link" task name in `pdbx_data_processing_status` category.

#### `update_entry()`
Main function that removes links from entry, updates CIF file, and adds skip loop if needed.

---

## Usage Examples

### Example 1: Complete Remediation Workflow

```python
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.fixes.add_ccds_to_polymer_in_entry import run as add_ccds
from remediation.utils.fixes.remove_struct_conns import run as remove_conns
from remediation.utils.fixes.reparent_ccds_in_entry import run as reparent
import pandas as pd

def remediate_entry(depid):
    """Complete remediation workflow"""
    mmcif_obj = mmcifHandling(depID=depid)
    
    # Get latest model
    input_file = mmcif_obj.get_latest_model()
    working_file = mmcif_obj.copy_latest_model_to_working()
    
    # Step 1: Remove incorrect struct_conns
    links_to_remove = pd.DataFrame({
        "ccd_id_1": ["OLD"],
        "atom_id_1": ["C"],
        "ccd_id_2": ["GLY"],
        "atom_id_2": ["N"]
    })
    remove_conns(
        links_df=links_to_remove,
        dep_id=depid,
        input_path=working_file,
        output_path=working_file,
        log_path="remove_links.log"
    )
    
    # Step 2: Add CCDs to polymer
    add_df = pd.DataFrame({
        "ccd_id": ["ACE"],
        "terminus_to_add_to": ["n_terminus"]
    })
    add_ccds(
        add_polypeptide_df=add_df,
        ccds_to_add=["ACE"],
        input_path=working_file,
        output_path=working_file,
        log_path="add_ccds.log"
    )
    
    # Step 3: Reparent CCDs
    reparent(
        input_path=working_file,
        output_path=working_file
    )
    
    # Copy to next version
    mmcif_obj.set_output_mmcif(working_file)
    mmcif_obj.copy_output_to_next_model()
    mmcif_obj.remove_working_path()

# Usage
remediate_entry("D_0000123456")
```

### Example 2: Split CCDs

```python
from remediation.utils.fixes.split_ccds_in_entry import run, write_split_mapping_cifs
import pandas as pd

# Prepare split data
split_df = pd.DataFrame({
    "ccd_id_to_split": ["MYR"],
    "ccd_id_split_1": ["ACE"],
    "ccd_id_split_2": ["GLY"],
    "entries_affected": ["all"]
})

# Prepare mapping data
mapping_df = pd.DataFrame({
    "mapping_id": ["1_MYR_to_ACE_GLY"],
    "merged_ccd_id": ["MYR"],
    "merged_atom_id": ["C1", "N1"],
    "split_ccd_id": ["ACE", "GLY"],
    "split_atom_id": ["C1", "N1"]
})

# Generate mapping files
write_split_mapping_cifs(
    df_summary=split_df,
    df_map=mapping_df,
    output_path="./mappings"
)

# Run split
result = run(
    split_df=split_df,
    ccds_to_split=["MYR"],
    mapping_path="./mappings",
    input_path="input.cif",
    output_path="output.cif"
)
```

### Example 3: Merge CCDs

```python
from remediation.utils.fixes.merge_ccds_in_entry import run
import pandas as pd

# Prepare merge data
merge_df = pd.DataFrame({
    "ccd_id_to_merge": ["ACE"],
    "ccd_id_to_merge_with": ["GLY"],
    "link_atom_1": ["C"],
    "link_atom_2": ["N"],
    "ccd_id_merged": ["ACEGLY"],
    "entries_affected": ["all"]
})

# Prepare mapping data
merge_map_df = pd.DataFrame({
    "merged_ccd_id": ["ACEGLY"],
    "split_ccd_id": ["ACE", "GLY"],
    "split_atom_id": ["C", "N"],
    "merged_atom_id": ["C", "N"]
})

# Run merge
result = run(
    merge_df=merge_df,
    ccds_to_merge=["ACE"],
    merge_map_df=merge_map_df,
    input_path="input.cif",
    output_path="output.cif"
)
```

### Example 4: Replace CCDs

```python
from remediation.utils.fixes.replace_ccds_in_entry import run
import pandas as pd

# Prepare replace data
replace_df = pd.DataFrame({
    "ccd_id_to_replace": ["OLD"],
    "ccd_id_new": ["NEW"],
    "ccd_type": ["residue"],  # or "linked" or "standalone"
    "entries_affected": ["all"]
})

# Prepare mapping data
replace_mapping_df = pd.DataFrame({
    "original_ccd_id": ["OLD"],
    "original_atom_id": ["C1", "C2", "N1"],
    "new_ccd_id": ["NEW"],
    "new_atom_id": ["C1", "C2", "N1"]
})

# Run replace
result = run(
    replace_df=replace_df,
    ccds_to_replace=["OLD"],
    replace_mapping_df=replace_mapping_df,
    input_path="input.cif",
    output_path="output.cif"
)
```

---

## Important Considerations

### 1. Input Data Format
- **DataFrames must have required columns** - Check module docstrings for exact requirements
- **CCD IDs must be uppercase** - Some functions may handle this, but it's safer to uppercase
- **Entry filtering** - Use `entries_affected` column with "all" or specific PDB IDs

### 2. Mapping Files
- **Mapping files are required** for split, merge, and replace operations
- **Mapping format must match** annotation pack tool requirements
- **Atom mappings must be complete** - All atoms must have mappings (no None values)

### 3. Annotation Pack Tools
- **Tools must be installed** - All modules depend on annotation pack tools
- **Environment variables** - Must be set (RCSBROOT, COMP_PATH, PRD_PATH, etc.)
- **Tool execution** - Most tools terminate on failure (use try/except for batch processing)

### 4. File Handling
- **Input files are not modified** - All operations write to output files
- **Temporary files** - Some operations create temporary files (usually cleaned up)
- **Working directories** - Use `mmcifHandling` working paths for temporary files

### 5. Validation
- **Pre-validation** - Most modules validate data before processing
- **Validation failures** - Skip problematic instances (check logs)
- **Log files** - Always check log files for validation results

### 6. Order of Operations
- **Remove struct_conns first** - If removing incorrect links
- **Add/Remove/Split/Merge** - Can be done in any order (but check dependencies)
- **Reparent last** - Usually done after all CCD changes
- **Annotation updates** - May need to run annotation pack tools after fixes

### 7. Multiple Instances
- **Some operations handle multiple instances** - Check module documentation
- **Split operations** - Must be run once per instance
- **Merge operations** - Can handle multiple links in one call

### 8. Error Handling
- **Most functions return bool** - Check return values
- **Log files contain details** - Always check logs for issues
- **System exits** - Some validation functions exit on errors

### 9. Performance
- **Large entries** - May take time to process
- **Multiple operations** - Consider batching or parallelization
- **File I/O** - Minimize file operations where possible

### 10. Testing
- **Test on small entries first** - Verify operations work correctly
- **Check output files** - Validate results before production use
- **Compare logs** - Ensure expected operations occurred

---

## Troubleshooting

### Issue: "Missing atom mappings"
**Possible causes:**
- Mapping DataFrame incomplete
- Mapping IDs don't match expected format
- Missing required columns

**Solution:**
- Run `check_all_atom_mappings_exist()` before processing
- Verify mapping DataFrame format matches requirements
- Check mapping IDs match expected pattern

### Issue: "No links found"
**Possible causes:**
- CCD not in struct_conn
- CCD ID incorrect
- Entry doesn't contain CCD

**Solution:**
- Check struct_conn category manually
- Verify CCD ID is correct (case-sensitive)
- Check entry actually contains the CCD

### Issue: "Validation failed"
**Possible causes:**
- CCD not at correct terminus
- CCD not in correct entity type
- Missing required data

**Solution:**
- Check log files for specific validation failures
- Verify entry structure matches requirements
- Check entity types and sequence positions

### Issue: "Tool execution failed"
**Possible causes:**
- Annotation pack not installed
- Environment variables not set
- Invalid input data

**Solution:**
- Verify annotation pack path: `ConfigInfo(getSiteId()).get("SITE_ANNOT_TOOLS_PATH")`
- Check environment variables are set
- Validate input CIF file format

### Issue: "Temporary files not cleaned up"
**Possible causes:**
- Process interrupted
- File permission issues
- Process crash

**Solution:**
- Manually remove temp files if needed
- Check file permissions
- Implement cleanup in error handlers

---

## Related Files

- **Modules:** `remediation/utils/fixes/*.py`
- **Related:** [Annotation Pack Utilities](ann_pack.md) - Used by fix modules
- **Related:** [mmCIF Utilities](mmcif.md) - Used for file handling
- **Related:** [Data Handling](data_handling.py) - Shared utilities
- **Dependencies:** OneDep annotation pack tools, mmCIF handling utilities

---

## Version History

This documentation covers the entry fix utilities as of the current codebase state. The modules provide comprehensive remediation capabilities for PDB entries, including CCD manipulations, struct_conn modifications, and entry updates.

**Note:** These modules are designed to work together in remediation workflows. Always test operations on small entries first and verify results before applying to production data.


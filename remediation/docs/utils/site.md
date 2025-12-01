# Site Utilities Documentation

**Module:** `remediation/utils/site.py`  
**Part of:** Utils Documentation Suite

This document provides comprehensive documentation for utility functions related to selecting and filtering wwPDB site identifiers for data processing.

> 📚 **See also:** [Utils Documentation README](README.md) | [Documentation Plan](DOCUMENTATION_PLAN.md)

## Table of Contents

1. [Overview](#overview)
2. [Functions](#functions)
3. [Usage Examples](#usage-examples)
4. [Site Mapping Reference](#site-mapping-reference)
5. [Important Considerations](#important-considerations)

---

## Overview

The `site.py` module provides utilities for selecting process site IDs based on wwPDB site names. This is useful for filtering data, queries, and processing operations to specific wwPDB sites or groups of sites.

**wwPDB Sites:**
- **PDBE** - Protein Data Bank in Europe
- **PDBJ** - Protein Data Bank Japan
- **RCSB** - Research Collaboratory for Structural Bioinformatics
- **ALL** - All wwPDB sites

**Process Sites:**
The function maps wwPDB sites to their associated process site identifiers, which may include legacy or alternative site names used in the database.

---

## Functions

### `select_sites()`

**Description:**  
Selects all process site IDs to filter by based on a wwPDB site name. This function maps high-level wwPDB site names to their corresponding process site identifiers used in the OneDep database.

**Signature:**
```python
def select_sites(site):
```

**Parameters:**
- `site` (str): wwPDB site name. Valid values:
  - `"PDBE"` - Protein Data Bank in Europe
  - `"PDBJ"` - Protein Data Bank Japan
  - `"RCSB"` - Research Collaboratory for Structural Bioinformatics
  - `"ALL"` - All wwPDB sites
  - Any other value defaults to all sites (same as "ALL")

**Returns:**
- `list`: List of process site ID strings to use for filtering data

**Site Mappings:**

| Input Site | Process Site IDs Returned |
|------------|---------------------------|
| `"PDBE"` | `["PDBE"]` |
| `"PDBJ"` | `["PDBJ", "OSAKA", "PDBC"]` |
| `"RCSB"` | `["RCSB", "NDB", "", "BNL"]` |
| `"ALL"` | `["PDBE", "PDBJ", "RCSB", "NDB", "", "OSAKA", "BNL", "PDBC"]` |
| Any other value | `["PDBE", "PDBJ", "RCSB", "NDB", "", "OSAKA", "BNL", "PDBC"]` (default) |

**Important Notes:**
- Case-sensitive: Input must match exactly (e.g., `"PDBE"` not `"pdbe"`)
- Empty string `""` in the returned list represents a legacy/unspecified process site
- The function returns all sites for any unrecognized input (default behavior)
- Process site IDs may include legacy names that are still used in the database

**Example Usage:**
```python
from remediation.utils.site import select_sites

# Get process sites for PDBE
pdbe_sites = select_sites("PDBE")
print(pdbe_sites)
# Output: ['PDBE']

# Get process sites for PDBJ
pdbj_sites = select_sites("PDBJ")
print(pdbj_sites)
# Output: ['PDBJ', 'OSAKA', 'PDBC']

# Get all process sites
all_sites = select_sites("ALL")
print(all_sites)
# Output: ['PDBE', 'PDBJ', 'RCSB', 'NDB', '', 'OSAKA', 'BNL', 'PDBC']
```

---

## Usage Examples

### Example 1: Basic Site Selection

```python
from remediation.utils.site import select_sites

# Select sites for different wwPDB organizations
pdbe_sites = select_sites("PDBE")
pdbj_sites = select_sites("PDBJ")
rcsb_sites = select_sites("RCSB")
all_sites = select_sites("ALL")

print(f"PDBE sites: {pdbe_sites}")
print(f"PDBJ sites: {pdbj_sites}")
print(f"RCSB sites: {rcsb_sites}")
print(f"All sites: {all_sites}")
```

### Example 2: Filtering Database Queries

```python
from remediation.utils.site import select_sites
from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

def get_entries_for_site(wwpdb_site):
    """Get entries for a specific wwPDB site"""
    # Get process site IDs
    process_sites = select_sites(wwpdb_site)
    
    # Create SQL query with site filter
    # Note: This is a simplified example - actual SQL may vary
    site_filter = "', '".join(process_sites)
    query = f"""
        SELECT Structure_ID, pdb_id, status_code
        FROM da_internal.rcsb_status
        WHERE process_site IN ('{site_filter}')
    """
    
    # Execute query
    db_api = WfDbApi()
    results = db_api.runSelectSQL(query)
    
    return results

# Usage
pdbe_entries = get_entries_for_site("PDBE")
print(f"Found {len(pdbe_entries)} PDBE entries")
```

### Example 3: Filtering DataFrame by Site

```python
import pandas as pd
from remediation.utils.site import select_sites

def filter_dataframe_by_site(df, site_column, wwpdb_site):
    """Filter a DataFrame by process site"""
    # Get process site IDs
    process_sites = select_sites(wwpdb_site)
    
    # Filter DataFrame
    filtered_df = df[df[site_column].isin(process_sites)]
    
    return filtered_df

# Usage
df = pd.DataFrame({
    'dep_id': ['D_00001', 'D_00002', 'D_00003'],
    'process_site': ['PDBE', 'PDBJ', 'RCSB'],
    'status': ['REL', 'REL', 'REL']
})

# Filter for PDBE entries
pdbe_df = filter_dataframe_by_site(df, 'process_site', 'PDBE')
print(pdbe_df)
# Output: DataFrame with only PDBE entries
```

### Example 4: Command-Line Argument Processing

```python
import argparse
from remediation.utils.site import select_sites

def parse_arguments():
    """Parse command-line arguments with site selection"""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "-s", "--site",
        required=True,
        choices=["PDBE", "PDBJ", "RCSB", "ALL"],
        help="wwPDB site to process (PDBE/PDBJ/RCSB/ALL)"
    )
    args = parser.parse_args()
    return args.site

def main():
    # Get site from command line
    wwpdb_site = parse_arguments()
    
    # Get process sites
    process_sites = select_sites(wwpdb_site)
    
    print(f"Processing entries for: {wwpdb_site}")
    print(f"Process sites: {process_sites}")
    
    # Use process_sites for filtering/processing
    # ...

if __name__ == "__main__":
    main()
```

### Example 5: Batch Processing by Site

```python
from remediation.utils.site import select_sites
from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

def process_entries_by_site(wwpdb_site, entry_list):
    """Process entries filtered by site"""
    # Get process site IDs
    process_sites = select_sites(wwpdb_site)
    
    # Filter entries by site
    db_api = WfDbApi()
    filtered_entries = []
    
    for entry_id in entry_list:
        # Check if entry belongs to the specified site
        query = f"""
            SELECT process_site
            FROM da_internal.rcsb_status
            WHERE Structure_ID = '{entry_id}'
        """
        result = db_api.runSelectSQL(query)
        
        if result and result[0][0] in process_sites:
            filtered_entries.append(entry_id)
    
    return filtered_entries

# Usage
all_entries = ["D_00001", "D_00002", "D_00003", "D_00004"]
pdbe_entries = process_entries_by_site("PDBE", all_entries)
print(f"PDBE entries: {pdbe_entries}")
```

### Example 6: Site Validation

```python
from remediation.utils.site import select_sites

def validate_site_input(site_input):
    """Validate and normalize site input"""
    # Normalize input
    site_upper = site_input.upper().strip()
    
    # Valid sites
    valid_sites = ["PDBE", "PDBJ", "RCSB", "ALL"]
    
    if site_upper in valid_sites:
        return site_upper
    else:
        print(f"Warning: Invalid site '{site_input}'. Using 'ALL' as default.")
        return "ALL"

def get_site_list(site_input):
    """Get process site list with validation"""
    validated_site = validate_site_input(site_input)
    return select_sites(validated_site)

# Usage
sites1 = get_site_list("PDBE")  # Valid
sites2 = get_site_list("pdbe")   # Normalized to PDBE
sites3 = get_site_list("INVALID")  # Defaults to ALL
```

---

## Site Mapping Reference

### PDBE (Protein Data Bank in Europe)
- **Process Sites:** `["PDBE"]`
- **Description:** Single process site identifier

### PDBJ (Protein Data Bank Japan)
- **Process Sites:** `["PDBJ", "OSAKA", "PDBC"]`
- **Description:** Includes main PDBJ site and legacy/alternative identifiers
  - `PDBJ` - Main PDBJ process site
  - `OSAKA` - Osaka-related process site
  - `PDBC` - Alternative PDBJ identifier

### RCSB (Research Collaboratory for Structural Bioinformatics)
- **Process Sites:** `["RCSB", "NDB", "", "BNL"]`
- **Description:** Includes RCSB and related process sites
  - `RCSB` - Main RCSB process site
  - `NDB` - Nucleic Acid Database (associated with RCSB)
  - `""` - Empty string represents legacy/unspecified site
  - `BNL` - Brookhaven National Laboratory (associated with RCSB)

### ALL (All Sites)
- **Process Sites:** `["PDBE", "PDBJ", "RCSB", "NDB", "", "OSAKA", "BNL", "PDBC"]`
- **Description:** All process site identifiers across all wwPDB sites

---

## Important Considerations

### 1. Case Sensitivity
- Input site names are **case-sensitive**
- Use uppercase: `"PDBE"`, `"PDBJ"`, `"RCSB"`, `"ALL"`
- Lowercase inputs will default to all sites

### 2. Empty String in Results
- The empty string `""` appears in RCSB and ALL site lists
- This represents a legacy/unspecified process site identifier
- It's a valid value for database filtering

### 3. Default Behavior
- Any unrecognized input returns all sites (same as "ALL")
- This provides a safe default but may mask input errors
- Consider validating input before calling the function

### 4. Process Site vs. wwPDB Site
- **wwPDB Site:** High-level organization (PDBE, PDBJ, RCSB)
- **Process Site:** Database identifier used in OneDep system
- One wwPDB site may map to multiple process sites (legacy names, etc.)

### 5. Database Usage
- Process site IDs are used in OneDep database queries
- Column name is typically `process_site` in status tables
- Use `IN` clause for filtering: `WHERE process_site IN (...)`

### 6. Legacy Site Names
- Some process site IDs represent legacy or alternative names
- These are maintained for backward compatibility
- All relevant process sites are included in the mapping

---

## Troubleshooting

### Issue: "No entries found" when filtering by site
**Possible causes:**
- Case sensitivity issue (e.g., using `"pdbe"` instead of `"PDBE"`)
- Process site column name mismatch in database
- Empty string `""` not handled correctly in SQL query

**Solution:**
- Verify input is uppercase: `select_sites("PDBE")` not `select_sites("pdbe")`
- Check database column name matches `process_site`
- Ensure SQL query properly handles empty string values

### Issue: "Getting all sites when expecting specific site"
**Possible causes:**
- Invalid input (defaults to all sites)
- Case sensitivity issue

**Solution:**
- Validate input before calling function
- Use uppercase site names
- Check function return value matches expected site list

### Issue: "Empty string in site list causing SQL errors"
**Solution:**
- Handle empty string in SQL queries:
  ```python
  process_sites = select_sites("RCSB")
  # Filter out empty string if needed
  process_sites = [s for s in process_sites if s]
  # Or handle in SQL:
  # WHERE process_site IN (...) OR process_site IS NULL
  ```

---

## Related Files

- **Module:** `remediation/utils/site.py`
- **Used in:** Database queries, entry filtering, site-specific processing
- **Related:** Database utilities, entry processing scripts

---

## Version History

This documentation covers the site utilities as of the current codebase state. The module contains one function for selecting process site IDs based on wwPDB site names.

**Note:** The site mappings reflect the current OneDep database structure. Process site identifiers may change if the database schema is updated.


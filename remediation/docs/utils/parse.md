# Parse Utilities Documentation

**Module:** `remediation/utils/parse.py`  
**Part of:** Utils Documentation Suite

This document provides comprehensive documentation for utility functions related to mmCIF file parsing, specifically for converting Gemmi mmCIF categories to pandas DataFrames.

> 📚 **See also:** [Utils Documentation README](README.md) | [Documentation Plan](DOCUMENTATION_PLAN.md)

## Table of Contents

1. [Overview](#overview)
2. [Functions](#functions)
3. [Usage Examples](#usage-examples)
4. [Important Considerations](#important-considerations)
5. [Integration with Other Modules](#integration-with-other-modules)

---

## Overview

The `parse.py` module provides utilities for parsing mmCIF files, specifically for converting Gemmi mmCIF category data into pandas DataFrames for easier manipulation and analysis.

**Important Note:** The function in this module uses Gemmi for parsing. According to the module documentation, **this should be avoided where possible** in favor of the in-built OneDep parser (see [mmCIF Utilities](mmcif.md)). However, it may be necessary when working with Gemmi objects that are already loaded or when specific Gemmi functionality is required.

---

## Functions

### `gemmi_mmcif_category_to_df()`

**Description:**  
Converts a Gemmi mmCIF category into a pandas DataFrame. This function extracts category data from a Gemmi CIF block object and converts it into a tabular format suitable for data manipulation and analysis.

**Signature:**
```python
def gemmi_mmcif_category_to_df(gemmi_obj, category_name):
```

**Parameters:**
- `gemmi_obj` (gemmi.cif.Block): Gemmi CIF block object containing mmCIF data (typically CCD data)
- `category_name` (str): Name of the mmCIF category/loop to extract, including the leading underscore and trailing dot (e.g., `"_chem_comp_atom."`)

**Returns:**
- `pd.DataFrame`: Pandas DataFrame containing the category data with columns corresponding to the category items

**How It Works:**
1. Extracts category tags (column names) from the Gemmi object
2. Removes the category name prefix from each tag to get clean column names
3. Extracts all rows of data from the category
4. Creates a pandas DataFrame with the extracted data

**Important Notes:**
- **Category name format:** Must include leading underscore and trailing dot (e.g., `"_chem_comp_atom."`)
- **Column names:** The function automatically strips the category name prefix from column tags
  - Example: `"_chem_comp_atom.id"` becomes `"id"` in the DataFrame
- **Data types:** All data is returned as strings in the DataFrame (Gemmi's default behavior)
- **Empty categories:** Returns an empty DataFrame if the category doesn't exist or has no data

**Example Usage:**
```python
import gemmi
from remediation.utils.parse import gemmi_mmcif_category_to_df

# Load a CIF file using Gemmi
gemmi_doc = gemmi.cif.read_file("path/to/file.cif")
gemmi_block = gemmi_doc[0]  # Get first block

# Convert a category to DataFrame
df_atom = gemmi_mmcif_category_to_df(gemmi_block, "_chem_comp_atom.")
print(df_atom.head())
# Output: DataFrame with columns like 'id', 'atom_id', 'type_symbol', etc.

# Convert another category
df_bond = gemmi_mmcif_category_to_df(gemmi_block, "_chem_comp_bond.")
print(df_bond.head())
```

---

## Usage Examples

### Example 1: Basic Category Extraction

```python
import gemmi
from remediation.utils.parse import gemmi_mmcif_category_to_df

# Load a CCD file
gemmi_doc = gemmi.cif.read_file("ATP.cif")
gemmi_block = gemmi_doc[0]

# Extract chem_comp_atom category
df_atoms = gemmi_mmcif_category_to_df(gemmi_block, "_chem_comp_atom.")

# Display basic info
print(f"Number of atoms: {len(df_atoms)}")
print(f"Columns: {df_atoms.columns.tolist()}")
print(df_atoms.head())
```

### Example 2: Processing Multiple Categories

```python
import gemmi
from remediation.utils.parse import gemmi_mmcif_category_to_df

def extract_ccd_categories(gemmi_block):
    """Extract multiple categories from a CCD file"""
    categories = {
        "atom": "_chem_comp_atom.",
        "bond": "_chem_comp_bond.",
        "angle": "_chem_comp_angle.",
        "torsion": "_chem_comp_torsion.",
    }
    
    data = {}
    for name, category_name in categories.items():
        try:
            df = gemmi_mmcif_category_to_df(gemmi_block, category_name)
            data[name] = df
            print(f"Extracted {name} category: {len(df)} rows")
        except Exception as e:
            print(f"Error extracting {name}: {e}")
            data[name] = None
    
    return data

# Usage
gemmi_doc = gemmi.cif.read_file("ATP.cif")
gemmi_block = gemmi_doc[0]
ccd_data = extract_ccd_categories(gemmi_block)
```

### Example 3: Modifying Category Data and Writing Back

This example shows a common pattern used in remediation scripts:

```python
import gemmi
from remediation.utils.parse import gemmi_mmcif_category_to_df

def update_atom_names(gemmi_block, old_name, new_name):
    """Update atom names in chem_comp_atom category"""
    # Extract category to DataFrame
    df_atoms = gemmi_mmcif_category_to_df(gemmi_block, "_chem_comp_atom.")
    
    if len(df_atoms) == 0:
        print("No atoms found in category")
        return False
    
    # Modify the DataFrame
    # Find rows with the old atom name and update
    mask = df_atoms['atom_id'] == old_name
    if mask.any():
        df_atoms.loc[mask, 'atom_id'] = new_name
        print(f"Updated {mask.sum()} atom name(s) from {old_name} to {new_name}")
        
        # Write back to Gemmi block
        # Convert DataFrame back to dictionary format
        category_dict = df_atoms.to_dict(orient='list')
        gemmi_block.set_mmcif_category("_chem_comp_atom.", category_dict, raw=True)
        return True
    else:
        print(f"Atom name {old_name} not found")
        return False

# Usage
gemmi_doc = gemmi.cif.read_file("ATP.cif")
gemmi_block = gemmi_doc[0]
update_atom_names(gemmi_block, "O1", "O1'")

# Save modified file
gemmi_doc.write_file("ATP_updated.cif")
```

### Example 4: Filtering and Analyzing Category Data

```python
import gemmi
from remediation.utils.parse import gemmi_mmcif_category_to_df

def analyze_ccd_atoms(gemmi_block):
    """Analyze atom data from a CCD file"""
    df_atoms = gemmi_mmcif_category_to_df(gemmi_block, "_chem_comp_atom.")
    
    if len(df_atoms) == 0:
        return None
    
    # Count atoms by type
    atom_counts = df_atoms['type_symbol'].value_counts()
    print("Atom type distribution:")
    print(atom_counts)
    
    # Filter specific atoms
    carbon_atoms = df_atoms[df_atoms['type_symbol'] == 'C']
    print(f"\nNumber of carbon atoms: {len(carbon_atoms)}")
    
    # Get atom IDs
    atom_ids = df_atoms['atom_id'].tolist()
    print(f"\nAtom IDs: {atom_ids}")
    
    return df_atoms

# Usage
gemmi_doc = gemmi.cif.read_file("ATP.cif")
gemmi_block = gemmi_doc[0]
df_atoms = analyze_ccd_atoms(gemmi_block)
```

### Example 5: Real-World Usage Pattern (Atom Renaming)

This example shows how the function is used in actual remediation scripts:

```python
import gemmi
from remediation.utils.parse import gemmi_mmcif_category_to_df

def update_cif_block(gemmi_block, df_categories_to_update, df_atom_names_to_fix):
    """Update atom names in multiple categories"""
    cif_updated = False
    
    for _, category_row in df_categories_to_update.iterrows():
        category_name = category_row["category"]  # e.g., "_chem_comp_atom."
        
        # Extract category to DataFrame
        df_category = gemmi_mmcif_category_to_df(gemmi_block, category_name)
        
        if len(df_category) == 0:
            continue
        
        # Process atom name changes
        for _, fix_row in df_atom_names_to_fix.iterrows():
            old_atom_name = fix_row["old_atom_id"]
            new_atom_name = fix_row["new_atom_id"]
            
            # Find and replace atom names in relevant columns
            update_columns = ["atom_id", "atom_id_1", "atom_id_2"]  # Example columns
            for col in update_columns:
                if col in df_category.columns:
                    mask = df_category[col] == old_atom_name
                    if mask.any():
                        df_category.loc[mask, col] = new_atom_name
                        cif_updated = True
        
        # Write updated category back to Gemmi block
        if cif_updated:
            category_dict = df_category.to_dict(orient='list')
            gemmi_block.set_mmcif_category(category_name, category_dict, raw=True)
    
    return cif_updated
```

---

## Important Considerations

### 1. When to Use This Function

**Use this function when:**
- You already have a Gemmi object loaded
- You need to work with Gemmi-specific functionality
- You're processing files that are already in Gemmi format
- You need to modify category data and write it back to a Gemmi object

**Avoid this function when:**
- You can use the OneDep mmCIF parser instead (preferred)
- You're working with OneDep `mmcifHandling` objects
- You need OneDep-specific features or validation

### 2. Category Name Format

**Critical:** The category name must include:
- Leading underscore: `_`
- Trailing dot: `.`

**Correct examples:**
- `"_chem_comp_atom."`
- `"_chem_comp_bond."`
- `"_pdbx_chem_comp_descriptor."`

**Incorrect examples:**
- `"chem_comp_atom"` (missing underscore and dot)
- `"_chem_comp_atom"` (missing trailing dot)
- `"chem_comp_atom."` (missing leading underscore)

### 3. Column Name Handling

The function automatically strips the category name prefix from column tags:
- Input tag: `"_chem_comp_atom.id"`
- Category name: `"_chem_comp_atom."`
- Result column: `"id"`

This ensures clean column names in the DataFrame without the category prefix.

### 4. Data Types

- All data is returned as strings (Gemmi's default)
- You may need to convert data types manually if needed:
  ```python
  df = gemmi_mmcif_category_to_df(gemmi_block, "_chem_comp_atom.")
  df['model_Cartn_x'] = df['model_Cartn_x'].astype(float)
  ```

### 5. Empty Categories

- Returns an empty DataFrame if the category doesn't exist
- Returns an empty DataFrame if the category has no rows
- Always check `len(df) > 0` before processing

### 6. Writing Data Back to Gemmi

When modifying DataFrames and writing back to Gemmi:
```python
# Convert DataFrame to dictionary format
category_dict = df.to_dict(orient='list')

# Write back to Gemmi block
gemmi_block.set_mmcif_category(category_name, category_dict, raw=True)
```

---

## Integration with Other Modules

### Gemmi Library
This function is specifically designed to work with Gemmi CIF objects:

```python
import gemmi
from remediation.utils.parse import gemmi_mmcif_category_to_df

gemmi_doc = gemmi.cif.read_file("file.cif")
gemmi_block = gemmi_doc[0]
df = gemmi_mmcif_category_to_df(gemmi_block, "_chem_comp_atom.")
```

### Pandas
The function returns pandas DataFrames, enabling all pandas operations:

```python
import pandas as pd
from remediation.utils.parse import gemmi_mmcif_category_to_df

df = gemmi_mmcif_category_to_df(gemmi_block, "_chem_comp_atom.")

# Use pandas operations
filtered = df[df['type_symbol'] == 'C']
grouped = df.groupby('type_symbol').size()
```

### OneDep mmCIF Parser (Alternative)
For OneDep-specific workflows, use the mmCIF utilities instead:

```python
from remediation.utils.mmcif import mmcifHandling

# Use OneDep parser instead of Gemmi
mmcif_obj = mmcifHandling(depID="...")
# Use mmcif_obj methods instead
```

---

## Troubleshooting

### Issue: "Category not found" or empty DataFrame
**Possible causes:**
- Category name format incorrect (missing underscore or dot)
- Category doesn't exist in the CIF file
- Category exists but has no data

**Solution:**
- Verify category name format: `"_category_name."`
- Check if category exists: `gemmi_block.find_mmcif_category(category_name)`
- Verify CIF file structure

### Issue: "Column names include category prefix"
**Possible causes:**
- Category name format incorrect
- Function logic issue

**Solution:**
- Ensure category name includes trailing dot: `"_chem_comp_atom."`
- Check that category name length calculation is correct

### Issue: "Data types are all strings"
**This is expected behavior:**
- Gemmi returns all data as strings
- Convert manually if needed:
  ```python
  df['numeric_column'] = df['numeric_column'].astype(float)
  ```

### Issue: "Cannot write DataFrame back to Gemmi"
**Solution:**
- Convert DataFrame to dictionary format:
  ```python
  category_dict = df.to_dict(orient='list')
  gemmi_block.set_mmcif_category(category_name, category_dict, raw=True)
  ```

---

## Related Files

- **Module:** `remediation/utils/parse.py`
- **Related:** [mmCIF Utilities](mmcif.md) - Alternative OneDep parser (preferred)
- **Dependencies:** `gemmi`, `pandas`
- **Used in:** Atom renaming projects, peptide backbone remediation, CCD updates

---

## Version History

This documentation covers the parse utilities as of the current codebase state. The module currently contains one function for converting Gemmi mmCIF categories to pandas DataFrames.

**Note:** Previous versions of this module may have contained additional functions (e.g., `mmcif_category_to_df`, `get_polypeptide_asym_ids`). These have been removed or moved to other modules. Always refer to the current source code for available functions.


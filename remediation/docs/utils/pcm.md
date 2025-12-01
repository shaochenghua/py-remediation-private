# PCM (Protein Modification) Utilities Documentation

**Module:** `remediation/utils/pcm.py`  
**Part of:** Utils Documentation Suite

This document provides comprehensive documentation for functions that generate `pdbx_modification_feature` and `has_protein_modification` categories in mmCIF files. These functions identify and annotate protein chemical modifications (PCMs) in PDB entries.

> 📚 **See also:** [Utils Documentation README](README.md) | [Documentation Plan](DOCUMENTATION_PLAN.md)

## Table of Contents

1. [Overview](#overview)
2. [Main Generation Functions](#main-generation-functions)
3. [Helper Generation Functions](#helper-generation-functions)
4. [Record Generation Functions](#record-generation-functions)
5. [Check/Validation Functions](#checkvalidation-functions)
6. [Utility Functions](#utility-functions)
7. [Usage Examples](#usage-examples)
8. [PCM Categories and Types](#pcm-categories-and-types)
9. [Important Considerations](#important-considerations)

---

## Overview

The `pcm.py` module provides comprehensive functionality for generating Protein Chemical Modification (PCM) annotations in mmCIF files. PCMs include:

- **Post-translational modifications** (PTMs)
- **Non-standard residues**
- **Chemical modifications** (e.g., phosphorylation, acetylation)
- **Cross-links** (disulfide bonds, isopeptide bonds)
- **Capping groups** (ACE, NH2)
- **Linked modifications** (covalently attached groups)

**Note:** This logic is also implemented in the annotation pack. This module provides a standalone implementation for remediation workflows.

**Key Concepts:**
- **PCM definitions** are stored in CCD files (`pdbx_chem_comp_pcm` category)
- **PCM annotations** are stored in entry files (`pdbx_modification_feature` category)
- The module analyzes `struct_conn` records to identify modifications
- CCD files must contain PCM definitions for proper annotation

---

## Main Generation Functions

### `gen_pdbx_modification_feature()`

**Description:**  
Main function that generates and overwrites the `pdbx_modification_feature` category in an mmCIF file. This is the primary entry point for PCM annotation.

**Signature:**
```python
def gen_pdbx_modification_feature(cICommon, mmcif_obj):
```

**Parameters:**
- `cICommon` (obj): Config info object (from `ConfigInfoAppCommon()`)
- `mmcif_obj` (obj): `mmcifHandling` object containing parsed mmCIF data

**Returns:**
- `list` or `None`: 
  - Returns a 2D list containing CCDs missing PCM definitions if any are found
  - Returns `None` if no CCDs are missing PCM definitions

**What It Does:**
1. Extracts entry ID from `database_2` category
2. Generates list of PCM-related `struct_conn` records
3. Collects all relevant CCD IDs
4. Loads PCM definitions from CCD files
5. Analyzes each `struct_conn` to identify PCM types:
   - Disulfide bridges
   - Isopeptide bonds
   - Non-standard linkages
   - ACE/NH2 capping
   - Linked modifications
   - Single CCD modifications
6. Generates `pdbx_modification_feature` records
7. Removes existing category and adds new one
8. Returns list of CCDs missing PCM definitions (if any)

**Important Notes:**
- **Modifies mmCIF object in place** - existing `pdbx_modification_feature` is removed
- **Requires access to CCD files** - reads PCM definitions from CCD CVS repository
- **Returns missing definitions** - helps identify CCDs that need PCM data added

**Example Usage:**
```python
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.pcm import gen_pdbx_modification_feature

# Initialize
cICommon = ConfigInfoAppCommon()
mmcif_obj = mmcifHandling(depID="D_0000123456")
mmcif_obj.set_input_mmcif(mmcif_obj.get_latest_model())
mmcif_obj.parse_mmcif()

# Generate PCM annotations
missing_pcm_data = gen_pdbx_modification_feature(cICommon, mmcif_obj)

if missing_pcm_data:
    print(f"Warning: {len(missing_pcm_data)} CCDs missing PCM definitions")
    for missing in missing_pcm_data:
        print(f"  - {missing['Comp_id']} (modified residue: {missing['Modified_residue_id']})")
else:
    print("All PCMs successfully annotated")

# Write updated file
mmcif_obj.set_output_mmcif("output.cif")
mmcif_obj.write_mmcif()
```

---

### `gen_has_protein_modification()`

**Description:**  
Generates and overwrites the `has_protein_modification` flag in the `pdbx_entry_details` category. Creates the category if it doesn't exist.

**Signature:**
```python
def gen_has_protein_modification(mmcif_obj):
```

**Parameters:**
- `mmcif_obj` (obj): `mmcifHandling` object containing parsed mmCIF data

**Returns:**
- `None`

**What It Does:**
1. Checks if `pdbx_modification_feature` category exists and has data
2. Sets `has_protein_modification` to "Y" if PCM data exists, "N" otherwise
3. Updates existing `pdbx_entry_details` or creates new category

**Important Notes:**
- **Modifies mmCIF object in place**
- Should be called after `gen_pdbx_modification_feature()`
- Creates `pdbx_entry_details` category if it doesn't exist

**Example Usage:**
```python
from remediation.utils.pcm import gen_pdbx_modification_feature, gen_has_protein_modification

# Generate PCM annotations first
gen_pdbx_modification_feature(cICommon, mmcif_obj)

# Then set the flag
gen_has_protein_modification(mmcif_obj)
```

---

## Helper Generation Functions

### `gen_pcm_link_list()`

**Description:**  
Creates a list of `struct_conn` records that describe all PCMs in the model.

**Signature:**
```python
def gen_pcm_link_list(mmcif_obj):
```

**Parameters:**
- `mmcif_obj` (obj): OneDep object containing all mmCIF model data

**Returns:**
- `list`: List of struct_conn records (as dictionaries) that define PCMs

**What It Does:**
1. Identifies polypeptide entities (POLYPEPTIDE(L), POLYPEPTIDE(D), PEPTIDE NUCLEIC ACID)
2. Finds all asymmetric unit IDs for polypeptides
3. Filters `struct_conn` records to those involving polypeptides
4. Adds `ptnr1_in_pep` and `ptnr2_in_pep` flags to each record

**Example Usage:**
```python
from remediation.utils.pcm import gen_pcm_link_list

pcm_links = gen_pcm_link_list(mmcif_obj)
print(f"Found {len(pcm_links)} PCM-related struct_conn records")
```

---

### `gen_pcm_ccd_list()`

**Description:**  
Creates a list of CCD IDs that describe all PCMs in the model.

**Signature:**
```python
def gen_pcm_ccd_list(pcm_link_list):
```

**Parameters:**
- `pcm_link_list` (list): List of struct_conn records that define PCMs

**Returns:**
- `list`: List of CCD IDs (strings) containing PCM definitions needed

**What It Does:**
1. Extracts CCD IDs from struct_conn records
2. Includes non-standard residues (not in standard amino acids)
3. Removes duplicates and sorts alphabetically

**Example Usage:**
```python
from remediation.utils.pcm import gen_pcm_link_list, gen_pcm_ccd_list

pcm_links = gen_pcm_link_list(mmcif_obj)
ccd_list = gen_pcm_ccd_list(pcm_links)
print(f"CCDs needed for PCM definitions: {ccd_list}")
```

---

## Record Generation Functions

These functions generate specific types of PCM records from `struct_conn` data.

### `gen_non_std_link_pcm_record()`

**Description:**  
Generates non-standard link PCM records for disulfide bridges, isopeptide bonds, and non-standard linkages.

**Signature:**
```python
def gen_non_std_link_pcm_record(sc_rec, pcm_category):
```

**Parameters:**
- `sc_rec` (dict): struct_conn record describing a non-standard linkage
- `pcm_category` (str): Type of non-std link ("Disulfide bridge", "Isopeptide bond", or "Non-standard linkage")

**Returns:**
- `list`: List containing one `pdbx_modification_feature` record (as dictionary)

**Example Usage:**
```python
from remediation.utils.pcm import gen_non_std_link_pcm_record

# For a disulfide bond
disulf_record = gen_non_std_link_pcm_record(struct_conn_record, "Disulfide bridge")
```

---

### `gen_ace_nh2_pcm_record()`

**Description:**  
Generates ACE or NH2 capping modification records.

**Signature:**
```python
def gen_ace_nh2_pcm_record(sc_rec, pcm_defs, cap_id):
```

**Parameters:**
- `sc_rec` (dict): struct_conn record
- `pcm_defs` (list): List of all CCD PCM definition records
- `cap_id` (str): "ACE" or "NH2"

**Returns:**
- `list`: List of ACE/NH2 PCM records (as dictionaries)

**Example Usage:**
```python
from remediation.utils.pcm import gen_ace_nh2_pcm_record

ace_records = gen_ace_nh2_pcm_record(struct_conn_record, pcm_definitions, "ACE")
```

---

### `gen_linked_pcm_records()`

**Description:**  
Generates linked PCM records where one CCD is in a peptide and the other is not (e.g., covalent modifications, lipids, carbohydrates).

**Signature:**
```python
def gen_linked_pcm_records(sc_rec, pcm_defs):
```

**Parameters:**
- `sc_rec` (dict): struct_conn record describing a linked PCM
- `pcm_defs` (list): List of all CCD PCM definition records

**Returns:**
- `list`: List of linked PCM records (as dictionaries)

**PCM Categories:**
- "Covalent chemical modification"
- "Lipid/lipid-like"
- "Carbohydrate"
- "Heme/heme-like"
- etc.

---

### `gen_single_ccd_pcm_records()`

**Description:**  
Generates single CCD PCM records for non-standard residues that are part of the peptide sequence.

**Signature:**
```python
def gen_single_ccd_pcm_records(sc_rec, pcm_defs):
```

**Parameters:**
- `sc_rec` (dict): struct_conn record describing a single CCD PCM
- `pcm_defs` (list): List of all CCD PCM definition records

**Returns:**
- `list`: List of single CCD PCM records (as dictionaries)

**PCM Categories:**
- "Named protein modification"
- "Non-standard residue"
- "Chromophore/chromophore-like"
- etc.

---

### `gen_dummy_pcm_records()`

**Description:**  
Generates dummy PCM records when a struct_conn describes a PCM but no PCM record has been created (usually because CCD is missing PCM data).

**Signature:**
```python
def gen_dummy_pcm_records(sc_rec):
```

**Parameters:**
- `sc_rec` (dict): struct_conn record describing an unannotated PCM

**Returns:**
- `list`: List containing one dummy PCM record (as dictionary)

**Category:** "PCM INCORRECTLY HANDLED OR CCD MISSING PCM OR BACKBONE DATA"

**Note:** Dummy records indicate missing PCM definitions in CCD files.

---

## Check/Validation Functions

### `check_sc_between_neighbors()`

**Description:**  
Checks if a struct_conn record is between two neighboring residues in a sequence.

**Signature:**
```python
def check_sc_between_neighbors(sc_rec):
```

**Parameters:**
- `sc_rec` (dict): struct_conn record

**Returns:**
- `bool`: `True` if ptnr1 and ptnr2 are neighbors (same asym_id, sequential seq_ids)

---

### `check_backbone_link()`

**Description:**  
Checks if the link is a backbone peptide bond between neighboring residues.

**Signature:**
```python
def check_backbone_link(sc_rec, terminal_atoms_dict, are_neighb):
```

**Parameters:**
- `sc_rec` (dict): struct_conn record
- `terminal_atoms_dict` (dict): Dictionary containing N-/C-terminal atoms for each CCD
- `are_neighb` (bool): Whether residues are neighbors

**Returns:**
- `bool`: `True` if link is a backbone peptide bond

**Logic:** Checks if linking atoms are C-terminal and N-terminal atoms of neighboring residues.

---

### `check_isopeptide()`

**Description:**  
Checks if the link is an isopeptide bond (peptide bond not in backbone).

**Signature:**
```python
def check_isopeptide(sc_rec, terminal_atoms_dict):
```

**Parameters:**
- `sc_rec` (dict): struct_conn record
- `terminal_atoms_dict` (dict): Dictionary containing N-/C-terminal atoms for each CCD

**Returns:**
- `bool`: `True` if link is an isopeptide bond

**Patterns Detected:**
- LYS NZ to GLU/GLN/ASP/ASN side chain carboxyl
- LYS NZ to backbone C-terminal carboxyl
- GLU/GLN/ASP/ASN side chain carboxyl to backbone N-terminal amino
- Includes D-amino acid versions

---

### `check_non_std_linkage()`

**Description:**  
Checks if the link is a non-standard linkage (between peptide residues, not disulfide or backbone).

**Signature:**
```python
def check_non_std_linkage(sc_rec, is_bb_link):
```

**Parameters:**
- `sc_rec` (dict): struct_conn record
- `is_bb_link` (bool): Whether link is a backbone link

**Returns:**
- `bool`: `True` if link is non-standard linkage

---

### `check_ace_nh2_pcm()`

**Description:**  
Checks if the link describes an ACE or NH2 capping residue.

**Signature:**
```python
def check_ace_nh2_pcm(sc_rec, cap_id, is_bb_link):
```

**Parameters:**
- `sc_rec` (dict): struct_conn record
- `cap_id` (str): "ACE" or "NH2"
- `is_bb_link` (bool): Whether link is a backbone link

**Returns:**
- `bool`: `True` if link describes ACE/NH2 capping

---

## Utility Functions

### `find_ccds_missing_pcm_defs()`

**Description:**  
Finds all CCDs that should describe a PCM but don't contain PCM data.

**Signature:**
```python
def find_ccds_missing_pcm_defs(sc_rec, pcm_link_type, pdbx_mod_feat_rows, entry_id):
```

**Parameters:**
- `sc_rec` (dict): struct_conn record
- `pcm_link_type` (str): Type of PCM the link describes
- `pdbx_mod_feat_rows` (list): List of rows to be added to pdbx_modification_feature
- `entry_id` (str): Entry ID

**Returns:**
- `list`: List of dictionaries describing CCDs missing PCM definitions

**Output Format:**
Each dictionary contains:
- `Comp_id`: CCD ID missing definition
- `Modified_residue_id`: Modified residue ID
- `Type`, `Category`, `Position`, etc.: "missing" or specific values
- `First_instance_model_db_code`: Entry ID where first found

---

### `reformat_pdbx_mod_feat()`

**Description:**  
Reformats pdbx_modification_feature from list of dictionaries to mmcifHandling input format. Orders records and adds ordinals.

**Signature:**
```python
def reformat_pdbx_mod_feat(pdbx_mod_feat_list_dicts):
```

**Parameters:**
- `pdbx_mod_feat_list_dicts` (list): List of dictionaries (one per record)

**Returns:**
- `dict`: Dictionary in mmcifHandling format with `"items"` and `"values"` keys

**What It Does:**
1. Sorts records by category priority, then by position
2. Adds ordinal numbers to each record
3. Reorders keys to standard format
4. Converts to mmcifHandling category format

**Category Priority Order:**
1. Named protein modification
2. Chromophore/chromophore-like
3. Non-standard residue
4. Terminal acetylation
5. Terminal amidation
6. Carbohydrate
7. Heme/heme-like
8. Lipid/lipid-like
9. Nucleotide monophosphate
10. Flavin
11. ADP-ribose
12. Biotin
13. Crosslinker
14. Covalent chemical modification
15. Disulfide bridge
16. Isopeptide bond
17. Non-standard linkage

---

## Usage Examples

### Example 1: Basic PCM Generation

```python
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.pcm import (
    gen_pdbx_modification_feature,
    gen_has_protein_modification
)

# Initialize
cICommon = ConfigInfoAppCommon()
mmcif_obj = mmcifHandling(depID="D_0000123456")

# Load and parse mmCIF
mmcif_obj.set_input_mmcif(mmcif_obj.get_latest_model())
mmcif_obj.parse_mmcif()

# Generate PCM annotations
missing_pcm_data = gen_pdbx_modification_feature(cICommon, mmcif_obj)

# Set has_protein_modification flag
gen_has_protein_modification(mmcif_obj)

# Write output
mmcif_obj.set_output_mmcif("output.cif")
mmcif_obj.write_mmcif()

if missing_pcm_data:
    print(f"Warning: {len(missing_pcm_data)} CCDs missing PCM definitions")
```

### Example 2: Complete Workflow with Error Handling

```python
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.pcm import (
    gen_pdbx_modification_feature,
    gen_has_protein_modification
)
import os

def add_pcm_to_entry(depid, output_path):
    """Add PCM annotations to an entry"""
    cICommon = ConfigInfoAppCommon()
    mmcif_obj = mmcifHandling(depID=depid)
    
    # Get latest model
    latest_model = mmcif_obj.get_latest_model()
    if not os.path.exists(latest_model):
        print(f"Error: Model file not found for {depid}")
        return None
    
    # Load and parse
    mmcif_obj.set_input_mmcif(latest_model)
    mmcif_obj.parse_mmcif()
    
    # Generate PCM data
    missing_pcm_data = gen_pdbx_modification_feature(cICommon, mmcif_obj)
    
    # Set flag
    gen_has_protein_modification(mmcif_obj)
    
    # Write output
    mmcif_obj.set_output_mmcif(output_path)
    mmcif_obj.write_mmcif()
    
    return missing_pcm_data

# Usage
missing = add_pcm_to_entry("D_0000123456", "output.cif")
```

### Example 3: Batch Processing with Missing Data Tracking

```python
import csv
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.pcm import gen_pdbx_modification_feature, gen_has_protein_modification

def process_entries(entry_list, output_dir):
    """Process multiple entries and track missing PCM data"""
    cICommon = ConfigInfoAppCommon()
    all_missing_data = []
    
    # Prepare output file
    missing_data_file = f"{output_dir}/missing_pcm_data.csv"
    with open(missing_data_file, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "Dep_ID", "Comp_id", "Modified_residue_id", "Type", "Category",
            "Position", "Polypeptide_position", "Comp_id_linking_atom",
            "Modified_residue_id_linking_atom", "First_instance_model_db_code"
        ])
        writer.writeheader()
    
    for depid in entry_list:
        print(f"Processing: {depid}")
        
        try:
            mmcif_obj = mmcifHandling(depID=depid)
            mmcif_obj.set_input_mmcif(mmcif_obj.get_latest_model())
            mmcif_obj.parse_mmcif()
            
            # Generate PCM data
            missing_pcm_data = gen_pdbx_modification_feature(cICommon, mmcif_obj)
            
            if missing_pcm_data:
                # Add depID to each missing record
                for missing in missing_pcm_data:
                    missing["Dep_ID"] = depid
                    all_missing_data.append(missing)
            
            # Set flag
            gen_has_protein_modification(mmcif_obj)
            
            # Write output
            output_path = f"{output_dir}/{depid}_with_PCM.cif"
            mmcif_obj.set_output_mmcif(output_path)
            mmcif_obj.write_mmcif()
            
            print(f"  Success: {depid}")
            
        except Exception as e:
            print(f"  Error processing {depid}: {e}")
    
    # Write all missing data
    if all_missing_data:
        with open(missing_data_file, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=all_missing_data[0].keys())
            writer.writerows(all_missing_data)
        print(f"\nMissing PCM data written to: {missing_data_file}")
    
    return all_missing_data

# Usage
entries = ["D_0000123456", "D_0000123457", "D_0000123458"]
missing_data = process_entries(entries, "output_mmcifs/")
```

### Example 4: Using Helper Functions

```python
from remediation.utils.pcm import (
    gen_pcm_link_list,
    gen_pcm_ccd_list,
    check_sc_between_neighbors,
    check_backbone_link
)

# Get PCM links
pcm_links = gen_pcm_link_list(mmcif_obj)
print(f"Found {len(pcm_links)} PCM-related links")

# Get required CCDs
ccd_list = gen_pcm_ccd_list(pcm_links)
print(f"Required CCDs: {ccd_list}")

# Analyze specific link
for link in pcm_links:
    are_neighbors = check_sc_between_neighbors(link)
    print(f"Link {link['id']}: neighbors={are_neighbors}")
```

---

## PCM Categories and Types

The module generates PCM records with the following categories:

### Standard PCM Categories
1. **Named protein modification** - Well-characterized modifications (e.g., phosphorylation)
2. **Chromophore/chromophore-like** - Light-absorbing groups
3. **Non-standard residue** - Modified amino acids
4. **Terminal acetylation** - N-terminal ACE cap
5. **Terminal amidation** - C-terminal NH2 cap
6. **Carbohydrate** - Sugar modifications
7. **Heme/heme-like** - Heme groups
8. **Lipid/lipid-like** - Lipid modifications
9. **Nucleotide monophosphate** - Nucleotide modifications
10. **Flavin** - Flavin groups
11. **ADP-ribose** - ADP-ribosylation
12. **Biotin** - Biotinylation
13. **Crosslinker** - Cross-linking agents
14. **Covalent chemical modification** - Other covalent modifications

### Linkage Categories
15. **Disulfide bridge** - Cysteine disulfide bonds
16. **Isopeptide bond** - Non-backbone peptide bonds
17. **Non-standard linkage** - Other non-standard covalent links

### Error Category
18. **PCM INCORRECTLY HANDLED OR CCD MISSING PCM OR BACKBONE DATA** - Dummy records for missing definitions

---

## Important Considerations

### 1. CCD File Requirements
- **CCD files must contain PCM definitions** in `pdbx_chem_comp_pcm` category
- **Terminal atom flags** must be set in `chem_comp_atom` category
- **pdbx_pcm flag** should be set in `chem_comp` category
- Missing PCM definitions result in dummy records

### 2. Struct_conn Requirements
- PCM identification relies on `struct_conn` records
- Links must be properly annotated with correct `conn_type_id`
- Both partners must have correct `label_comp_id` and `label_atom_id`

### 3. In-Place Modification
- `gen_pdbx_modification_feature()` **removes** existing `pdbx_modification_feature` category
- Always generates fresh annotations from struct_conn data
- Previous annotations are not preserved

### 4. Missing PCM Data
- Function returns list of missing definitions if found
- Missing data indicates CCDs need PCM definitions added
- Dummy records are created for missing definitions

### 5. Performance
- Loading CCD files can be slow for entries with many modifications
- Processing time scales with number of struct_conn records
- Consider batch processing for large datasets

### 6. Standard Amino Acids
- Standard amino acids are included in CCD list but don't need PCM definitions
- Only non-standard residues require PCM data
- ACE and NH2 are handled specially

### 7. Annotation Pack Alternative
- This logic is also in the annotation pack
- Annotation pack may be preferred for production workflows
- This module is useful for remediation and testing

### 8. Data Format
- PCM definitions in CCDs must match expected format
- Linking atoms must be correctly specified
- Modified residue IDs must match parent residues

---

## Troubleshooting

### Issue: "Many dummy PCM records generated"
**Possible causes:**
- CCD files missing PCM definitions
- PCM definitions in wrong format
- Linking atoms incorrectly specified

**Solution:**
- Check returned missing PCM data list
- Verify CCD files have `pdbx_chem_comp_pcm` category
- Ensure PCM definitions match struct_conn patterns

### Issue: "No PCM records generated for known modifications"
**Possible causes:**
- Struct_conn records missing or incorrect
- Residues not identified as in peptide
- Linking atoms don't match PCM definitions

**Solution:**
- Verify struct_conn records exist
- Check `ptnr1_in_pep` and `ptnr2_in_pep` flags
- Verify linking atom IDs match CCD definitions

### Issue: "Wrong PCM category assigned"
**Possible causes:**
- PCM definition category doesn't match expected
- Check functions not identifying link type correctly

**Solution:**
- Review PCM definitions in CCD files
- Check struct_conn data for correctness
- Verify terminal atom flags in CCDs

### Issue: "Performance issues with many entries"
**Possible causes:**
- Loading many CCD files is slow
- Large number of struct_conn records

**Solution:**
- Process in batches
- Cache CCD data if processing multiple entries
- Consider parallel processing

---

## Related Files

- **Module:** `remediation/utils/pcm.py`
- **Related:** [mmCIF Utilities](mmcif.md) - Used for file handling
- **Related:** [Ligand Utilities](ligand.md) - Used for CCD path resolution
- **Dependencies:** CCD files with PCM definitions, struct_conn data in entries
- **Used in:** PTM remediation projects, PCM annotation workflows

---

## Version History

This documentation covers the PCM utilities as of the current codebase state. The module provides comprehensive PCM annotation generation with 15 functions organized into logical groups.

**Note:** This logic is also implemented in the annotation pack. For production use, consider using the annotation pack tools instead of this standalone implementation.


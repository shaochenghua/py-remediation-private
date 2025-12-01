# Annotation Pack Utilities Documentation

**Module:** `remediation/utils/ann_pack.py`  
**Part of:** Utils Documentation Suite

This document provides comprehensive documentation for utility functions that wrap OneDep annotation pack tools. These functions provide programmatic access to annotation and remediation tools.

> 📚 **See also:** [Utils Documentation README](README.md) | [Documentation Plan](DOCUMENTATION_PLAN.md)

## Table of Contents

1. [Overview](#overview)
2. [Core Function](#core-function)
3. [Struct_conn Generation Functions](#struct_conn-generation-functions)
4. [Data Update Functions](#data-update-functions)
5. [File Conversion Functions](#file-conversion-functions)
6. [Polymer Manipulation Functions](#polymer-manipulation-functions)
7. [Usage Examples](#usage-examples)
8. [Important Considerations](#important-considerations)

---

## Overview

The `ann_pack.py` module provides wrapper functions for OneDep annotation pack tools. These tools perform various annotation, validation, and remediation operations on mmCIF files.

**Annotation Pack Tools:**
- **RcsbDpUtility-based tools** - Wrapped through `run_ann_pack_tool()`
- **Standalone executables** - Direct subprocess calls (MergePolymer, SplitPolymer, etc.)

**Tool Categories:**
- Struct_conn generation (disulfide bonds, PCM data)
- Data updates (geometry, solvent, secondary structure)
- File conversion (Maxit CIF2CIF)
- Polymer manipulation (merge, split, replace)

---

## Core Function

### `run_ann_pack_tool()`

**Description:**  
Generic wrapper function to run any annotation pack tool using RcsbDpUtility. This is the base function used by most other functions in this module.

**Signature:**
```python
def run_ann_pack_tool(tool_name, input_model_path, output_model_path, log_path=""):
```

**Parameters:**
- `tool_name` (str): Tool name in RcsbDpUtility (e.g., "annot-link-ssbond", "annot-validate-geometry")
- `input_model_path` (str): Relative path to input model file
- `output_model_path` (str): Output model file path
- `log_path` (str, optional): Path to output log file (if empty, no log file is created)

**Returns:**
- `None`

**Raises:**
- **SystemExit:** If the tool fails (exits with code 1)

**How It Works:**
1. Creates RcsbDpUtility instance
2. Imports input file
3. Runs the specified tool operation
4. Exports log file (if log_path provided)
5. Exports output file
6. Cleans up temporary files

**Important Notes:**
- **Terminates script on failure** - Uses `sys.exit(1)` if tool fails
- **Relative paths** - Input path should be relative to current working directory
- **Logging** - Log output goes to stderr by default, can be saved to file

**Example Usage:**
```python
from remediation.utils.ann_pack import run_ann_pack_tool

# Run a generic annotation pack tool
run_ann_pack_tool(
    tool_name="annot-link-ssbond",
    input_model_path="input.cif",
    output_model_path="output.cif",
    log_path="tool.log"
)
```

---

## Struct_conn Generation Functions

### `run_struct_conn_gen()`

**Description:**  
Regenerates `struct_conn` category for a model file. This identifies and annotates disulfide bonds and other covalent connections.

**Signature:**
```python
def run_struct_conn_gen(input_model_path, output_model_path, log_path=""):
```

**Parameters:**
- `input_model_path` (str): Relative path to input model
- `output_model_path` (str): Output model path
- `log_path` (str, optional): Path to log file

**Returns:**
- `None`

**Tool Used:** `annot-link-ssbond`

**What It Does:**
- Identifies disulfide bonds (CYS-CYS)
- Identifies other covalent connections
- Regenerates `struct_conn` category with proper annotations

**Example Usage:**
```python
from remediation.utils.ann_pack import run_struct_conn_gen

run_struct_conn_gen(
    input_model_path="model.cif",
    output_model_path="model_with_struct_conn.cif",
    log_path="struct_conn.log"
)
```

---

### `run_struct_conn_and_pcm_gen()`

**Description:**  
Regenerates both `struct_conn` and PCM (Protein Chemical Modification) data for a model file.

**Signature:**
```python
def run_struct_conn_and_pcm_gen(input_model_path, output_model_path, log_path=""):
```

**Parameters:**
- `input_model_path` (str): Relative path to input model
- `output_model_path` (str): Output model path
- `log_path` (str, optional): Path to log file

**Returns:**
- `None`

**Tool Used:** `annot-link-ssbond-with-ptm`

**What It Does:**
- Regenerates `struct_conn` category
- Generates `pdbx_modification_feature` category
- Sets `has_protein_modification` flag
- Requires CCD files with PCM definitions

**Example Usage:**
```python
from remediation.utils.ann_pack import run_struct_conn_and_pcm_gen

run_struct_conn_and_pcm_gen(
    input_model_path="model.cif",
    output_model_path="model_with_pcm.cif",
    log_path="pcm_gen.log"
)
```

**Note:** This is the annotation pack equivalent of using `remediation.utils.pcm.gen_pdbx_modification_feature()`.

---

## Data Update Functions

### `run_geometry_update()`

**Description:**  
Updates geometry validation data for a model file.

**Signature:**
```python
def run_geometry_update(input_model_path, output_model_path, log_path=""):
```

**Tool Used:** `annot-validate-geometry`

**What It Does:**
- Validates and updates geometry-related categories
- Checks bond lengths, angles, torsion angles
- Updates geometry validation flags

---

### `run_solvent_update()`

**Description:**  
Updates solvent positioning data for a model file.

**Signature:**
```python
def run_solvent_update(input_model_path, output_model_path, log_path=""):
```

**Tool Used:** `annot-reposition-solvent`

**What It Does:**
- Repositions solvent molecules
- Updates solvent-related categories
- Optimizes solvent placement

---

### `run_distant_solvent_update()`

**Description:**  
Updates distant solvent data (solvent molecules far from protein).

**Signature:**
```python
def run_distant_solvent_update(input_model_path, output_model_path, log_path=""):
```

**Tool Used:** `annot-distant-solvent`

**What It Does:**
- Identifies and updates distant solvent molecules
- May remove or reposition distant waters

---

### `run_secondary_structure_update()`

**Description:**  
Updates secondary structure annotations (helices, sheets, turns).

**Signature:**
```python
def run_secondary_structure_update(input_model_path, output_model_path, log_path=""):
```

**Tool Used:** `annot-secondary-structure`

**What It Does:**
- Regenerates secondary structure assignments
- Updates `struct_conf` category
- Identifies helices, beta sheets, turns

---

### `run_base_pair_info()`

**Description:**  
Updates nucleic acid base pair information for model files containing nucleic acids.

**Signature:**
```python
def run_base_pair_info(input_model_path, output_model_path, log_path=""):
```

**Tool Used:** `annot-base-pair-info`

**What It Does:**
- Identifies base pairs in nucleic acid structures
- Updates base pair annotation categories
- Calculates base pair parameters

---

## File Conversion Functions

### `run_maxit_cif2cif()`

**Description:**  
Updates CIF model file using Maxit. Can be used to update categories such as `entity_poly`.

**Signature:**
```python
def run_maxit_cif2cif(input_model_path, output_model_path):
```

**Parameters:**
- `input_model_path` (str): Relative path to input model
- `output_model_path` (str): Output model path

**Returns:**
- `None`

**Tool Used:** `cif2cif`

**What It Does:**
- Converts/updates CIF file format
- Updates derived categories (e.g., `entity_poly`)
- Validates and corrects CIF structure

**Example Usage:**
```python
from remediation.utils.ann_pack import run_maxit_cif2cif

run_maxit_cif2cif(
    input_model_path="model.cif",
    output_model_path="model_updated.cif"
)
```

---

## Polymer Manipulation Functions

These functions manipulate polymer sequences by merging, splitting, or replacing CCDs.

### `run_merge_polymer()`

**Description:**  
Merges either 2 polymer sequences or 1 non-polymer and 1 polymer sequence into a single polymer.

**Signature:**
```python
def run_merge_polymer(
    annot_pack_path, input_model_path, output_model_path, group_arg_list
):
```

**Parameters:**
- `annot_pack_path` (str): Absolute path to annotation pack installation
- `input_model_path` (str): Relative path to input model
- `output_model_path` (str): Output model path
- `group_arg_list` (list): List of group argument strings
  - Format: `["{asym_id}_{ccd_id}_{seq_id}_{ins_code},{asym_id}", ...]`
  - Example: `["1_ACE_132_,1", "2_ACE_432_,2"]`

**Returns:**
- `None`

**Raises:**
- **SystemExit:** If MergePolymer command fails

**Tool Used:** `MergePolymer` executable

**Example Usage:**
```python
from remediation.utils.ann_pack import run_merge_polymer

annot_pack_path = "/path/to/annotation/pack"
group_args = ["1_ACE_132_,1", "2_ACE_432_,2"]

run_merge_polymer(
    annot_pack_path=annot_pack_path,
    input_model_path="input.cif",
    output_model_path="output.cif",
    group_arg_list=group_args
)
```

---

### `run_split_polymer()`

**Description:**  
Splits a polymer sequence at specified positions.

**Signature:**
```python
def run_split_polymer(
    annot_pack_path, input_model_path, output_model_path, split_arg_list
):
```

**Parameters:**
- `annot_pack_path` (str): Absolute path to annotation pack installation
- `input_model_path` (str): Relative path to input model
- `output_model_path` (str): Output model path
- `split_arg_list` (list): List of split argument strings
  - Format: `["{asym_id}:{ccd1}_{seq1}_{ccd2}_{seq2}", ...]`
  - Example: `["A:MYR_1_GLY_2", "B:MYR_1_GLY_2"]`

**Returns:**
- `None`

**Raises:**
- **SystemExit:** If SplitPolymer command fails

**Tool Used:** `SplitPolymer` executable

**Example Usage:**
```python
from remediation.utils.ann_pack import run_split_polymer

annot_pack_path = "/path/to/annotation/pack"
split_args = ["A:MYR_1_GLY_2", "B:MYR_1_GLY_2"]

run_split_polymer(
    annot_pack_path=annot_pack_path,
    input_model_path="input.cif",
    output_model_path="output.cif",
    split_arg_list=split_args
)
```

---

### `run_split()`

**Description:**  
Within a PDB entry, splits 1 polymer CCD instance into two CCDs. For multiple instances, must be run multiple times.

**Signature:**
```python
def run_split(
    annot_pack_path,
    input_model_path,
    output_model_path,
    resid_details,
    mapping_template,
):
```

**Parameters:**
- `annot_pack_path` (str): Absolute path to annotation pack installation
- `input_model_path` (str): Relative path to input model
- `output_model_path` (str): Output model path
- `resid_details` (str): Details of residue to split
  - Format: `{auth_asym_id}_{ccd_id}_{auth_seq_id}_{PDB_ins_code or empty}`
  - Example: `"B_MYK_9_"`
- `mapping_template` (str): Path to mapping template file in .cif format

**Returns:**
- `None`

**Raises:**
- **SystemExit:** If any step fails

**Tools Used:**
- `GetCombineCoord` - Prepares coordinate files
- `GenMappingFile` - Generates mapping file
- `UpdateEntry` - Updates entry with split

**What It Does:**
1. Runs `GetCombineCoord` to extract coordinates
2. Runs `GenMappingFile` to create mapping file
3. Runs `UpdateEntry` to apply split
4. Cleans up temporary files

**Temporary Files Created:**
- `{resid_details}.orig.cif`
- `{resid_details}.merge.cif`
- `{resid_details}.comp.cif`
- `{resid_details}.mapping.cif`
- Various log files

**Example Usage:**
```python
from remediation.utils.ann_pack import run_split

annot_pack_path = "/path/to/annotation/pack"
resid_details = "B_MYK_9_"
mapping_template = "mapping_template.cif"

run_split(
    annot_pack_path=annot_pack_path,
    input_model_path="input.cif",
    output_model_path="output.cif",
    resid_details=resid_details,
    mapping_template=mapping_template
)
```

---

### `run_merge()`

**Description:**  
Within a PDB entry, merges 2 CCDs into 1 polymer CCD.

**Signature:**
```python
def run_merge(
    annot_pack_path,
    input_model_path,
    output_model_path,
    list_map_cif_files,
):
```

**Parameters:**
- `annot_pack_path` (str): Absolute path to annotation pack installation
- `input_model_path` (str): Relative path to input PDB entry
- `output_model_path` (str): Output path for PDB entry
- `list_map_cif_files` (list): List of mapping CIF file paths required for merge

**Returns:**
- `None`

**Raises:**
- **SystemExit:** If UpdateEntry command fails

**Tool Used:** `UpdateEntry` executable with `-merge_polymer_residue` flag

**What It Does:**
1. Runs `UpdateEntry` with multiple mapping files
2. Merges specified CCDs into polymer sequence
3. Cleans up temporary files

**Example Usage:**
```python
from remediation.utils.ann_pack import run_merge

annot_pack_path = "/path/to/annotation/pack"
mapping_files = ["merge_map1.cif", "merge_map2.cif"]

run_merge(
    annot_pack_path=annot_pack_path,
    input_model_path="input.cif",
    output_model_path="output.cif",
    list_map_cif_files=mapping_files
)
```

---

### `run_replace()`

**Description:**  
Within a PDB entry, replaces all instances of one CCD with another CCD.

**Signature:**
```python
def run_replace(
    annot_pack_path, input_model_path, output_model_path, mappings_template
):
```

**Parameters:**
- `annot_pack_path` (str): Absolute path to annotation pack installation
- `input_model_path` (str): Relative path to input PDB entry
- `output_model_path` (str): Output path for PDB entry
- `mappings_template` (str): Path to mapping template file in .cif format

**Returns:**
- `None`

**Raises:**
- **SystemExit:** If updateInstance command fails

**Tool Used:** `updateInstance` executable

**What It Does:**
- Replaces all instances of specified CCD with another CCD
- Uses mapping template to define replacement rules
- Updates all occurrences in the entry

**Example Usage:**
```python
from remediation.utils.ann_pack import run_replace

annot_pack_path = "/path/to/annotation/pack"
mapping_template = "replace_mapping.cif"

run_replace(
    annot_pack_path=annot_pack_path,
    input_model_path="input.cif",
    output_model_path="output.cif",
    mappings_template=mapping_template
)
```

---

## Usage Examples

### Example 1: Regenerate Struct_conn

```python
from remediation.utils.ann_pack import run_struct_conn_gen

# Regenerate struct_conn for a model
run_struct_conn_gen(
    input_model_path="model.cif",
    output_model_path="model_updated.cif",
    log_path="struct_conn.log"
)
```

### Example 2: Complete Annotation Workflow

```python
from remediation.utils.ann_pack import (
    run_struct_conn_and_pcm_gen,
    run_geometry_update,
    run_secondary_structure_update
)

def annotate_entry(input_file, output_file):
    """Complete annotation workflow"""
    # Generate struct_conn and PCM
    run_struct_conn_and_pcm_gen(
        input_file, "temp1.cif", "pcm.log"
    )
    
    # Update geometry
    run_geometry_update(
        "temp1.cif", "temp2.cif", "geometry.log"
    )
    
    # Update secondary structure
    run_secondary_structure_update(
        "temp2.cif", output_file, "ss.log"
    )

annotate_entry("input.cif", "annotated.cif")
```

### Example 3: Adding CCDs to Polymer

```python
from remediation.utils.ann_pack import run_merge_polymer
from wwpdb.utils.config.ConfigInfo import ConfigInfo

def add_ccd_to_polymer(input_file, output_file, group_args):
    """Add CCD to polymer sequence"""
    cI = ConfigInfo(getSiteId())
    annot_pack_path = cI.get("SITE_ANNOT_TOOLS_PATH")
    
    run_merge_polymer(
        annot_pack_path=annot_pack_path,
        input_model_path=input_file,
        output_model_path=output_file,
        group_arg_list=group_args
    )

# Usage
group_args = ["1_ACE_132_,1"]  # Add ACE at position 132 of chain 1
add_ccd_to_polymer("input.cif", "output.cif", group_args)
```

### Example 4: Removing CCDs from Polymer

```python
from remediation.utils.ann_pack import run_split_polymer
from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId

def remove_ccd_from_polymer(input_file, output_file, split_args):
    """Remove CCD from polymer by splitting"""
    cI = ConfigInfo(getSiteId())
    annot_pack_path = cI.get("SITE_ANNOT_TOOLS_PATH")
    
    run_split_polymer(
        annot_pack_path=annot_pack_path,
        input_model_path=input_file,
        output_model_path=output_file,
        split_arg_list=split_args
    )

# Usage
split_args = ["A:MYR_1_GLY_2"]  # Split at MYR position 1, GLY position 2 in chain A
remove_ccd_from_polymer("input.cif", "output.cif", split_args)
```

### Example 5: Replacing CCDs

```python
from remediation.utils.ann_pack import run_replace
from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId

def replace_ccd_in_entry(input_file, output_file, mapping_file):
    """Replace all instances of a CCD"""
    cI = ConfigInfo(getSiteId())
    annot_pack_path = cI.get("SITE_ANNOT_TOOLS_PATH")
    
    run_replace(
        annot_pack_path=annot_pack_path,
        input_model_path=input_file,
        output_model_path=output_file,
        mappings_template=mapping_file
    )

# Usage
replace_ccd_in_entry("input.cif", "output.cif", "replace_mapping.cif")
```

### Example 6: Complete Remediation Workflow

```python
from remediation.utils.ann_pack import (
    run_struct_conn_and_pcm_gen,
    run_geometry_update,
    run_maxit_cif2cif
)
from remediation.utils.mmcif import mmcifHandling

def remediate_entry(depid):
    """Complete remediation workflow"""
    mmcif_obj = mmcifHandling(depID=depid)
    
    # Get latest model
    input_file = mmcif_obj.get_latest_model()
    working_file = mmcif_obj.copy_latest_model_to_working()
    
    # Regenerate struct_conn and PCM
    run_struct_conn_and_pcm_gen(
        working_file, "temp1.cif", "pcm.log"
    )
    
    # Update geometry
    run_geometry_update(
        "temp1.cif", "temp2.cif", "geometry.log"
    )
    
    # Update with Maxit
    run_maxit_cif2cif(
        "temp2.cif", working_file
    )
    
    # Copy to next version
    mmcif_obj.set_output_mmcif(working_file)
    mmcif_obj.copy_output_to_next_model()
    
    # Cleanup
    mmcif_obj.remove_working_path()

# Usage
remediate_entry("D_0000123456")
```

---

## Important Considerations

### 1. Tool Availability
- **Annotation pack tools must be installed** in the OneDep environment
- Tools are located in `SITE_ANNOT_TOOLS_PATH`
- Executables must be in `{annot_pack_path}/bin/`
- RcsbDpUtility must be available for wrapper functions

### 2. Path Requirements
- **Input paths:** Should be relative to current working directory
- **Output paths:** Can be absolute or relative
- **Annotation pack path:** Must be absolute for polymer manipulation functions
- **Mapping files:** Must exist and be readable

### 3. Error Handling
- **All functions terminate on failure** - Use `sys.exit(1)`
- **No exceptions raised** - Check return codes or wrap in try/except
- **Error messages** printed to console before exit
- Consider wrapping in error handling for batch processing

### 4. Temporary Files
- **Polymer manipulation functions** create temporary files
- Files are automatically cleaned up after execution
- If process fails, temp files may remain (check for cleanup)

### 5. Log Files
- **Optional log files** can be created for most tools
- Logs contain detailed tool output
- Useful for debugging and verification

### 6. Environment Variables
- Some tools require environment variables (RCSBROOT, COMP_PATH, etc.)
- Set by calling code or annotation pack tools
- Check tool documentation for required variables

### 7. Tool Execution
- **RcsbDpUtility tools:** Use wrapper function (safer, handles cleanup)
- **Standalone executables:** Direct subprocess calls (more control)
- **Execution time:** Varies by tool and file size

### 8. File Modification
- **All functions modify files** - input files are not changed, output is new file
- **Overwrites output** if file exists
- Always use different output paths or backup originals

### 9. Annotation Pack Path
- Get from config: `ConfigInfo(getSiteId()).get("SITE_ANNOT_TOOLS_PATH")`
- Required for polymer manipulation functions
- Must point to valid annotation pack installation

### 10. Mapping Files
- **Required for split/merge/replace operations**
- Must be in correct CIF format
- Generated by other utilities or created manually
- Format must match tool requirements

---

## Troubleshooting

### Issue: "Tool not found" or "Command failed"
**Possible causes:**
- Annotation pack not installed
- Incorrect annotation pack path
- Tool executable missing
- Permissions issues

**Solution:**
- Verify annotation pack path: `ConfigInfo(getSiteId()).get("SITE_ANNOT_TOOLS_PATH")`
- Check tool exists: `ls {annot_pack_path}/bin/{ToolName}`
- Verify executable permissions
- Check OneDep environment setup

### Issue: "Input file not found"
**Possible causes:**
- Incorrect relative path
- File doesn't exist
- Working directory incorrect

**Solution:**
- Use absolute paths or verify relative paths
- Check file exists: `os.path.exists(input_path)`
- Verify current working directory

### Issue: "Mapping file errors"
**Possible causes:**
- Mapping file format incorrect
- Missing required data in mapping file
- File path incorrect

**Solution:**
- Verify mapping file format matches tool requirements
- Check mapping file contains required categories/items
- Verify file path is correct

### Issue: "Process exits unexpectedly"
**Possible causes:**
- Tool failure (returns non-zero exit code)
- Invalid input data
- Missing dependencies

**Solution:**
- Check log files for error messages
- Verify input file is valid mmCIF
- Check tool-specific requirements
- Wrap in try/except for better error handling

### Issue: "Temporary files not cleaned up"
**Possible causes:**
- Process interrupted before cleanup
- File permission issues
- Process crash

**Solution:**
- Manually remove temp files if needed
- Check file permissions
- Implement cleanup in error handlers

---

## Related Files

- **Module:** `remediation/utils/ann_pack.py`
- **Related:** [mmCIF Utilities](mmcif.md) - Used for file handling
- **Related:** [PCM Utilities](pcm.md) - Alternative PCM generation
- **Related:** [Fixes Utilities](../fixes/) - Use these functions for entry remediation
- **Dependencies:** OneDep annotation pack tools, RcsbDpUtility

---

## Version History

This documentation covers the annotation pack utilities as of the current codebase state. The module provides wrappers for 13 annotation pack tools organized into logical groups.

**Note:** These functions are wrappers around OneDep annotation pack tools. For detailed tool documentation, refer to the annotation pack documentation. The tools must be available in the OneDep environment for these functions to work.


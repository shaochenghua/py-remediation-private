# Crystal Growth Method Correction Scripts

This repository contains scripts for standardizing and correcting crystal growth method annotations in mmCIF files, using a controlled vocabulary and mapping table. The scripts are designed to preview, process, and apply corrections to entries based on a translation table and CSV input.

## Table of Contents

- [Overview](#overview)
- [Files](#files)
- [Installation](#installation)
- [Usage](#usage)
  - [Preview Corrections](#preview-corrections)
  - [Apply Corrections](#apply-corrections)
- [Translation Table](#translation-table)
- [Contributing](#contributing)
- [License](#license)

## Overview

The main goal of this project is to ensure consistent annotation of the `exptl_crystal_grow.method` field in mmCIF files, using a controlled vocabulary. The scripts use a mapping table (`grow_method.py`) to translate various free-text or inconsistent method descriptions to standardized terms.

## Files

- **grow_method.py**  
  Contains the `trans_table` dictionary mapping free-text growth method descriptions to controlled vocabulary terms.

- **preview_grow_method_updates.py**  
  Script to preview what corrections would be made to a list of entries, without making any changes.

- **process_grow_method_updates.py**  
  Script to process and apply corrections to entries, calling the update script for each entry that needs correction.

- **exptl_crystal_grow_method_incorrect.csv**  
  Input CSV file listing entries and their current (incorrect) growth method annotations.

- **run_update_grow_method.py**  
  Script that updates the exptl_crystal_grow.method field in the mmCIF file for a given entry, using the controlled vocabulary.

## Installation

1. Clone this repository:
   ```bash
   git clone <repo-url>
   cd exptl_crystal_grow_method
   ```

2. Install required dependencies or run in OneDep environement
   From wwpdb.scripts you will need mmCIF_handling and database_handling

3. Ensure you have access to the mmCIF files and any required database or file paths.

## Usage

### Preview Corrections

To see what corrections would be made, without making any changes:

```bash
python preview_grow_method_updates.py
```

- Reads `exptl_crystal_grow_method_incorrect.csv`
- Shows which entries would be updated and what the new values would be

### Apply Corrections

To apply corrections to the entries:

```bash
python process_grow_method_updates.py
```

- For each entry, finds the correct controlled vocabulary term using `grow_method.py`
- Calls `run_update_grow_method.py` to update the mmCIF file

#### Example: Manually update a single entry

You can also run the update script directly:

```bash
python run_update_grow_method.py --entry_list D_123456 --text_to_set "VAPOR DIFFUSION, HANGING DROP" --text_to_search_for "hanging drop"
```

## Translation Table

The translation table is in `grow_method.py`. If you want to add or update mappings, edit Python dictionary accordingly.

- If a mapping's value is an empty string (`""`), the script will set the field to empty.
---

**Note:**  
- For large-scale updates, always preview changes first to avoid unintended modifications. 

# Utils Module

Utility functions and classes for PDB archive remediation tasks.

## Quick Links

📚 **Comprehensive Documentation:** See [`docs/utils/`](../docs/utils/) for full documentation of all utility modules.

### Available Documentation

- **[CVS Utilities](../docs/utils/cvs.md)** - Functions for committing CCD files to CVS
- **[CVS Commit Script](../docs/utils/commit_cvs.md)** - General-purpose script for committing CCD files to CVS
- **[Ligand Utilities](../docs/utils/ligand.md)** - Functions for retrieving CCD/PRD/PRDCC file paths
- **[Parse Utilities](../docs/utils/parse.md)** - Functions for converting Gemmi mmCIF categories to DataFrames
- **[Site Utilities](../docs/utils/site.md)** - Functions for selecting wwPDB process site identifiers
- **[mmCIF Utilities](../docs/utils/mmcif.md)** - Comprehensive mmCIF file handling class and database functions
- **[Archive Restore Utility](../docs/utils/archive_restore.md)** - Roll back bad archive copies by appending a previous `.V*` version
- **[Checks Utilities](../docs/utils/checks.md)** - File validation using CifCheck and MiscChecking tools
- **[PCM Utilities](../docs/utils/pcm.md)** - Protein modification feature generation and annotation
- **[Annotation Pack Utilities](../docs/utils/ann_pack.md)** - Wrappers for OneDep annotation pack tools
- **[Entry Fix Utilities](../docs/utils/fixes.md)** - CCD manipulations and entry remediation
- **[Documentation Summary](../docs/utils/DOCUMENTATION_SUMMARY.md)** - Summary of all documented utilities
- **[Utils Documentation Index](../docs/utils/README.md)** - Overview of all documented modules

## Module Overview

This directory contains utility modules organized by functionality:

### Core Utilities
- **`cvs.py`** - CVS commit operations for CCD/PRD files
- **`commit_ccds_to_cvs.py`** - General-purpose script for committing CCD files to CVS with multiple input methods
- **`ligand.py`** - Ligand definitions and file path utilities
- **`mmcif.py`** - mmCIF file handling and database operations
- **`restore_archive_from_previous.py`** - Restore archive files from a previous version
- **`parse.py`** - mmCIF parsing utilities

### Validation & Processing
- **`checks.py`** - File validation and checking utilities
- **`ann_pack.py`** - Annotation pack tool wrappers
- **`pcm.py`** - Protein modification feature generation

### Configuration
- **`site.py`** - Site selection utilities

### Entry Fixes
- **`fixes/`** - Specialized utilities for entry remediation operations

## Usage

Most utilities require OneDep infrastructure and should be run from a OneDep production environment. See individual module documentation for specific usage examples.

## Documentation Status

- ✅ `cvs.py` - Fully documented
- ✅ `commit_ccds_to_cvs.py` - Fully documented
- ✅ `ligand.py` - Fully documented
- ✅ `parse.py` - Fully documented
- ✅ `site.py` - Fully documented
- ✅ `mmcif.py` - Fully documented
- ✅ `restore_archive_from_previous.py` - Fully documented
- ✅ `checks.py` - Fully documented
- ✅ `pcm.py` - Fully documented
- ✅ `ann_pack.py` - Fully documented
- ✅ `fixes/` directory - Fully documented (8 modules)
- 📋 All core utils modules documented!

For complete documentation, examples, and usage patterns, see the [full documentation](../docs/utils/).




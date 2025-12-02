# Utils Module

Utility functions and classes for PDB archive remediation tasks.

## Quick Links

📚 **Comprehensive Documentation:** See [`docs/utils/`](../../remediation/docs/utils/) for full documentation of all utility modules.

### Available Documentation

- **[CVS Utilities](../../remediation/docs/utils/cvs.md)** - Functions for committing CCD files to CVS
- **[Ligand Utilities](../../remediation/docs/utils/ligand.md)** - Functions for retrieving CCD/PRD/PRDCC file paths
- **[Parse Utilities](../../remediation/docs/utils/parse.md)** - Functions for converting Gemmi mmCIF categories to DataFrames
- **[Site Utilities](../../remediation/docs/utils/site.md)** - Functions for selecting wwPDB process site identifiers
- **[mmCIF Utilities](../../remediation/docs/utils/mmcif.md)** - Comprehensive mmCIF file handling class and database functions
- **[Checks Utilities](../../remediation/docs/utils/checks.md)** - File validation using CifCheck and MiscChecking tools
- **[PCM Utilities](../../remediation/docs/utils/pcm.md)** - Protein modification feature generation and annotation
- **[Annotation Pack Utilities](../../remediation/docs/utils/ann_pack.md)** - Wrappers for OneDep annotation pack tools
- **[Entry Fix Utilities](../../remediation/docs/utils/fixes.md)** - CCD manipulations and entry remediation
- **[Documentation Summary](../../remediation/docs/utils/DOCUMENTATION_SUMMARY.md)** - Summary of all documented utilities
- **[Utils Documentation Index](../../remediation/docs/utils/README.md)** - Overview of all documented modules

## Module Overview

This directory contains utility modules organized by functionality:

### Core Utilities
- **`cvs.py`** - CVS commit operations for CCD/PRD files
- **`ligand.py`** - Ligand definitions and file path utilities
- **`mmcif.py`** - mmCIF file handling and database operations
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
- ✅ `ligand.py` - Fully documented
- ✅ `parse.py` - Fully documented
- ✅ `site.py` - Fully documented
- ✅ `mmcif.py` - Fully documented
- ✅ `checks.py` - Fully documented
- ✅ `pcm.py` - Fully documented
- ✅ `ann_pack.py` - Fully documented
- ✅ `fixes/` directory - Fully documented (8 modules)
- 📋 All core utils modules documented!

For complete documentation, examples, and usage patterns, see the [full documentation](../../remediation/docs/utils/).



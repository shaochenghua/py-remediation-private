# Utils Documentation

This directory contains comprehensive documentation for all utility modules in the `remediation/utils/` directory.

## Available Documentation

### ✅ Completed
- **[CVS Utilities](cvs.md)** - Functions for committing CCD files to CVS
- **[CVS Commit Script](commit_cvs.md)** - General-purpose script for committing CCD files to CVS
- **[Ligand Utilities](ligand.md)** - Functions for retrieving CCD/PRD/PRDCC file paths programmatically
- **[Parse Utilities](parse.md)** - Functions for converting Gemmi mmCIF categories to pandas DataFrames
- **[Site Utilities](site.md)** - Functions for selecting wwPDB process site identifiers
- **[mmCIF Utilities](mmcif.md)** - Comprehensive mmCIF file handling class and database functions
- **[Archive Restore Utility](archive_restore.md)** - Roll back bad archive copies by appending a previous `.V*` version
- **[Checks Utilities](checks.md)** - File validation using CifCheck and MiscChecking tools
- **[PCM Utilities](pcm.md)** - Protein modification feature generation and annotation
- **[Annotation Pack Utilities](ann_pack.md)** - Wrappers for OneDep annotation pack tools
- **[Entry Fix Utilities](fixes.md)** - CCD manipulations and entry remediation

## Quick Links
- [CVS Utilities](cvs.md) - CVS commit/add operations
- [CVS Commit Script](commit_cvs.md) - General-purpose script for committing CCD files to CVS
- [Ligand Utilities](ligand.md) - CCD/PRD/PRDCC file path utilities
- [Parse Utilities](parse.md) - Gemmi mmCIF category to DataFrame conversion
- [Site Utilities](site.md) - wwPDB site selection and filtering
- [mmCIF Utilities](mmcif.md) - mmCIF file handling and database functions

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

## Module Overview

The `remediation/utils/` directory contains utility modules organized by functionality:

- **Core Utilities:** `cvs.py`, `commit_ccds_to_cvs.py`, `ligand.py`, `mmcif.py`, `parse.py`, `restore_archive_from_previous.py`
- **Validation:** `checks.py`
- **Processing:** `ann_pack.py`, `pcm.py`
- **Configuration:** `site.py`
- **Entry Fixes:** `fixes/` directory with specialized remediation utilities

For detailed information about each module, refer to the individual documentation files. See [Documentation Summary](DOCUMENTATION_SUMMARY.md) for a complete overview.


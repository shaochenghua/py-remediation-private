# Utils Documentation Summary

**Status:** ✅ **All modules documented** (Completed January 2025)

This document provides a summary of the completed documentation for all utility modules in the `remediation/utils/` directory.

## Documentation Structure

All documentation files are located in `docs/utils/` with the following naming convention:
- Main module: `{module_name}.md` (e.g., `cvs.md`, `ligand.md`)
- Sub-modules: `{submodule_name}.md` (e.g., `fixes.md` for the fixes directory)

## Completed Documentation

### Core Utilities
- ✅ **[CVS Utilities](cvs.md)** - CVS commit operations
- ✅ **[Ligand Utilities](ligand.md)** - CCD/PRD/PRDCC file path utilities
- ✅ **[Parse Utilities](parse.md)** - Gemmi mmCIF category to DataFrame conversion
- ✅ **[mmCIF Utilities](mmcif.md)** - Comprehensive mmCIF file handling class and database functions
- ✅ **[Archive Restore Utility](archive_restore.md)** - Restore archive files from a previous `.V*` version

### Validation & Processing
- ✅ **[Checks Utilities](checks.md)** - File validation using CifCheck and MiscChecking tools
- ✅ **[Annotation Pack Utilities](ann_pack.md)** - Wrappers for OneDep annotation pack tools
- ✅ **[PCM Utilities](pcm.md)** - Protein modification feature generation and annotation

### Configuration
- ✅ **[Site Utilities](site.md)** - wwPDB site selection and filtering

### Entry Fixes
- ✅ **[Entry Fix Utilities](fixes.md)** - CCD manipulations and entry remediation (8 modules)

## Documentation Statistics

- **Total Modules Documented:** 18 Python files
- **Main Modules:** 10
- **Fixes Subdirectory Modules:** 8
- **Total Functions/Classes Documented:** ~75+

## Module Breakdown

### Main Utils Modules (10)
1. `cvs.py` - CVS commit operations
2. `ligand.py` - Ligand file path utilities
3. `parse.py` - mmCIF parsing utilities
4. `site.py` - Site selection utilities
5. `mmcif.py` - mmCIF file handling
6. `restore_archive_from_previous.py` - Archive version rollback utility
7. `checks.py` - File validation and checks
8. `pcm.py` - Protein modification feature generation
9. `ann_pack.py` - Annotation pack tools
10. `fixes/` directory - Entry fix utilities

### Fixes Subdirectory (8 modules)
1. `data_handling.py` - Shared data processing utilities
2. `add_ccds_to_polymer_in_entry.py` - Add CCDs to polymer
3. `remove_ccds_from_polymer_in_entry.py` - Remove CCDs from polymer
4. `split_ccds_in_entry.py` - Split CCDs
5. `merge_ccds_in_entry.py` - Merge CCDs
6. `replace_ccds_in_entry.py` - Replace CCDs
7. `reparent_ccds_in_entry.py` - Reparent CCDs
8. `remove_struct_conns.py` - Remove struct_conn records

## Documentation Features

Each documentation file includes:
- **Overview** - Module purpose and functionality
- **Function/Class Documentation** - Detailed signatures, parameters, returns
- **Usage Examples** - Practical code examples
- **Important Considerations** - Best practices and warnings
- **Troubleshooting** - Common issues and solutions
- **Related Modules** - Cross-references to related utilities

## Quick Access

- **[Main Documentation Index](README.md)** - Overview and quick links
- **[CVS Utilities](cvs.md)** - CVS operations
- **[Ligand Utilities](ligand.md)** - File path utilities
- **[mmCIF Utilities](mmcif.md)** - File handling
- **[Entry Fix Utilities](fixes.md)** - Remediation operations

---

**Last Updated:** January 2025  
**Status:** All core utility modules fully documented ✅


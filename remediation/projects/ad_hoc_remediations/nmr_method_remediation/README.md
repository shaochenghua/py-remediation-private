# NMR Method Remediation Script

This script processes mmCIF files to remediate NMR method classifications in the `_pdbx_nmr_refine.method` field. It applies standardized method names based on keyword matching and handles missing method values using a CSV mapping file.

## Installation

1. Install the required dependencies:
```bash
pip install -r requirements.txt
```

Or install manually:
```bash
pip install pandas gemmi
```

## Usage

### Single File Processing
```bash
# Process a single mmCIF file
python nmr_method_remediation.py -i input/D_1292149805_model_P1.cif.V7
```

### Batch Processing
```bash
# Process multiple entries from a file containing deposition IDs
python nmr_method_remediation.py input/nmr_method_test_list.txt
```

**Input file format for batch processing:**
```
D_1292149805
D_1292149806
D_1292149807
# Comments start with #
```

## Features

- **Method Classification**: Applies keyword-based rules to standardize NMR method names
- **CSV Mapping**: Handles missing method values using `NMR_remediation_null_na_comb.csv`
- **Version Management**: Creates new version files (e.g., V7 → V8) automatically
- **Comprehensive Logging**: Tracks all changes and generates CSV reports
- **Debug Support**: Detailed logging for troubleshooting

## Method Classification

The script classifies methods into standardized categories:

- **Simulated Annealing / Torsion Angle Dynamics** (torsion, angle, TAD, DYANA, CYANA, DIANA, CANDID)
- **Simulated Annealing / Molecular Dynamics** (molecular dynamic, MD, restrained, CNS)
- **Simulated Annealing / DGSA-Distance Geometry** (simulated, distance, annealing, DG, SA, ARIA, XPLOR)

## Input Files

### Required Files
- **mmCIF files**: Structure files to be processed
- **`NMR_remediation_null_na_comb.csv`**: Mapping file for missing method values

### CSV Mapping File Format
```csv
depid,pdb_id,process_site,current_method,updated_method,notes
D_1000170007,103d,BNL,NULL,simulated annealing / molecular dynamics,https://...
D_1000170010,104d,BNL,NULL,simulated annealing / molecular dynamics,https://...
```

## Output

### Files Generated
- **Updated mmCIF files**: Original files with remediated method values
- **Version files**: New versions (e.g., `D_1292149805_model_P1.cif.V8`)
- **`nmr_remediation_results.csv`**: Detailed log of all changes made

### CSV Output Format
```csv
depid,updated,old_value,new_value,reason
D_1292149805,Y,DGSA-distance geometry simulated annealing,simulated annealing / DGSA-distance geometry,Method classification applied
D_1292149806,Y,?,simulated annealing / molecular dynamics,Method replaced from CSV mapping
```

## How It Works

1. **File Loading**: Reads mmCIF files using mmCIFUtil
2. **CSV Mapping**: Loads remediation mappings once for efficiency
3. **Method Processing**: 
   - Checks if depid exists in CSV mapping (handles missing "?" values)
   - Applies keyword-based classification for other entries
4. **File Updates**: Writes updated files with new version numbers
5. **Logging**: Records all changes in CSV format

## Troubleshooting

### Debug Output
The script includes debug logging to help troubleshoot issues:
- Shows loaded CSV mapping keys
- Displays depid extraction from filenames
- Logs method field detection and processing

### Common Issues
- **Missing method fields**: Handled automatically via CSV mapping
- **DepID extraction**: Automatically extracts depid from filenames (everything before `_model`)
- **File permissions**: Ensure write access for output files

## Dependencies

- **pandas**: Data manipulation and CSV handling
- **gemmi**: mmCIF file processing (optional, for advanced features)
- **mmCIFUtil**: Local mmCIF utility for file processing

---


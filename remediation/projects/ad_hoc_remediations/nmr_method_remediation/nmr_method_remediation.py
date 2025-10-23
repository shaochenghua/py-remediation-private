#!/usr/bin/env python3
"""
File:    nmr_method_remediation.py
Author:  Sudakshina Ganguly,Deborah Harrus
# README
## Summary
Script for remediating NMR method classifications in mmCIF files.
Parses mmCIF files to extract _pdbx_nmr_refine.method values, applies classification logic,
and updates the files with standardized method names.

## Updates
2025-10-22: Working as expected

## TO DO:
When ready uncomment the line that copies the updated file to the next model in archive directory
"""
import argparse
import logging
import os
import pandas as pd
import sys

from wwpdb.io.file.mmCIFUtil import mmCIFUtil
from wwpdb.scripts import mmCIF_handling as mmCIF_handling

# Configure logging
logger = logging.getLogger()
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s', handlers=[
    logging.FileHandler("nmr_remediation_log.txt"),  # Log to a file
    logging.StreamHandler()  # Log to the console
])

def classify_nmr_method(method_text):
    """
    Apply classification logic to NMR method text.
    Returns standardized method name based on keyword matching.
    """
    if pd.isna(method_text) or method_text is None:
        return method_text
    
    # Convert to string and lowercase for matching
    method_str = str(method_text).lower()
    
    # Classification logic from method_update.py
    if 'torsion' in method_str or 'angle' in method_str:
        return 'simulated annealing / torsion angle dynamics'
    elif 'molecular dynamic' in method_str:
        return 'simulated annealing / molecular dynamics'
    elif 'md' in method_str:
        return 'simulated annealing / molecular dynamics'
    elif 'simulated' in method_str or 'distance' in method_str or 'annealing' in method_str:
        return 'simulated annealing / DGSA-distance geometry'
    elif 'simulating' in method_str:
        return 'simulated annealing / DGSA-distance geometry'
    elif 'tad' in method_str:
        return 'simulated annealing / torsion angle dynamics'
    elif 'dg' in method_str or 'sa' in method_str:
        return 'simulated annealing / DGSA-distance geometry'
    elif 'restrained' in method_str:
        return 'simulated annealing / molecular dynamics'
    elif 'cns' in method_str:
        return 'simulated annealing / molecular dynamics'
    elif 'aria' in method_str:
        return 'simulated annealing / DGSA-distance geometry'
    elif 'xplor' in method_str or 'x-plor' in method_str:
        return 'simulated annealing / DGSA-distance geometry'
    elif 'dyana' in method_str or 'cyana' in method_str or 'diana' in method_str:
        return 'simulated annealing / torsion angle dynamics'
    elif 'candid' in method_str:
        return 'simulated annealing / torsion angle dynamics'
    else:
        # Return original method if no classification matches
        return method_text

def load_null_method_mapping():
    """Load the mapping from CSV file for handling '?' values."""
    csv_file = "NMR_remediation_null_na_comb.csv"
    mapping = {}
    
    try:
        if os.path.exists(csv_file):
            df = pd.read_csv(csv_file)
            for _, row in df.iterrows():
                depid = row['depid']
                updated_method = row['updated_method']
                mapping[depid] = updated_method
            logging.info(f"Loaded {len(mapping)} null method mappings from {csv_file}")
        else:
            logging.warning(f"CSV file {csv_file} not found, no null method mapping available")
    except Exception as e:
        logging.error(f"Error loading null method mapping: {str(e)}")
    
    return mapping

def function_to_perform_remediation(cifObj, depid=None, null_method_mapping=None):
    """
    Perform NMR method remediation on mmCIF file.
    Reads _pdbx_nmr_refine.method, applies classification, and updates the file.
    
    Args:
        cifObj: mmCIFUtil object containing the mmCIF data
        depid: Optional deposition ID for logging purposes
        null_method_mapping: Dictionary mapping depid to updated method (loaded once)
    
    Returns:
        tuple: (cifObj if changes were made, else None, remediation_results)
    """
    # Use provided mapping or load it if not provided (fallback)
    if null_method_mapping is None:
        null_method_mapping = load_null_method_mapping()
    
    # Check if pdbx_nmr_refine category exists
    pdbx_nmr_refine_data = cifObj.GetValue('pdbx_nmr_refine')
    
    # Debug: Print the content of pdbx_nmr_refine_data for troubleshooting
    print(f"DEBUG - pdbx_nmr_refine_data content for depid {depid}:")
    print(f"Type: {type(pdbx_nmr_refine_data)}")
    print(f"Length: {len(pdbx_nmr_refine_data) if pdbx_nmr_refine_data else 'None'}")
    print(f"Content: {pdbx_nmr_refine_data}")
    print("=" * 50)
    
    if not pdbx_nmr_refine_data:
        logging.warning("No pdbx_nmr_refine category found in file")
        return None, [{'depid': depid, 'updated': 'N', 'old_value': 'N/A', 'new_value': 'N/A', 'reason': 'No pdbx_nmr_refine category'}]
    
    # Track if any changes were made
    changes_made = False
    remediation_results = []
    
    # Debug: Log the null_method_mapping content
    print(f"DEBUG - null_method_mapping keys: {list(null_method_mapping.keys())[:10]}...")  # Show first 10 keys
    print(f"DEBUG - Looking for depid: {depid}")
    print(f"DEBUG - depid in mapping: {depid in null_method_mapping}")
    print("=" * 50)
    
    # Check if depid is in CSV mapping FIRST - this handles cases where method field is missing due to "?" values
    if depid in null_method_mapping:
        updated_method = null_method_mapping[depid]
        logging.info(f"✅ FOUND in CSV mapping! Adding method '{updated_method}' for depid {depid}")
        
        # Update the method field (this will add it if it doesn't exist)
        cifObj.UpdateSingleRowValue("pdbx_nmr_refine", "method", 0, updated_method)
        changes_made = True
        remediation_results.append({
            'depid': depid,
            'updated': 'Y',
            'old_value': '? (missing field)',
            'new_value': updated_method,
            'reason': 'Method added from CSV mapping (field was missing)'
        })
    else:
        # Check if method item exists in the data for normal processing
        if not pdbx_nmr_refine_data or 'method' not in pdbx_nmr_refine_data[0]:
            logging.warning("No method field found in pdbx_nmr_refine category and depid not in CSV mapping")
            return None, [{'depid': depid, 'updated': 'N', 'old_value': 'N/A', 'new_value': 'N/A', 'reason': 'No method field found and not in CSV mapping'}]
        
        # Process each row in the pdbx_nmr_refine data for normal classification
        for row_idx, row_data in enumerate(pdbx_nmr_refine_data):
            if 'method' in row_data:
                original_method = row_data['method']
                logging.info(f"❌ NOT FOUND in CSV mapping for depid {depid}, applying normal classification")
                
                # Apply normal classification logic for depids not in CSV mapping
                updated_method = classify_nmr_method(original_method)
                
                # Check if the method was actually changed
                if updated_method != original_method:
                    logging.info(f"Updating method from '{original_method}' to '{updated_method}' for row {row_idx}")
                    cifObj.UpdateSingleRowValue("pdbx_nmr_refine", "method", row_idx, updated_method)
                    changes_made = True
                    remediation_results.append({
                        'depid': depid,
                        'updated': 'Y',
                        'old_value': original_method,
                        'new_value': updated_method,
                        'reason': 'Method classification applied'
                    })
                else:
                    logging.info(f"No change needed for method: '{original_method}' for row {row_idx}")
                    remediation_results.append({
                        'depid': depid,
                        'updated': 'N',
                        'old_value': original_method,
                        'new_value': original_method,
                        'reason': 'No classification change needed'
                    })
    
    # Return the cifObj if changes were made, otherwise return None
    return (cifObj if changes_made else None, remediation_results)

def run_process_entries(depid_list, worked_entries):
    """Process multiple entries from depid list."""
    # Load null method mapping once for all entries
    null_method_mapping = load_null_method_mapping()
    
    all_remediation_results = []
    for depid in depid_list:
        logging.info(f"Processing DepID: {depid}")
        results = run_process_entry(depid, worked_entries, null_method_mapping)
        if results:
            all_remediation_results.extend(results)
    
    # Write CSV log of all remediation results
    if all_remediation_results:
        write_remediation_csv(all_remediation_results)
    
    return worked_entries

def run_process_entry(depid, worked_entries, null_method_mapping=None):
    """Process a single entry from database."""
    ch = mmCIF_handling.mmcifHandling(depID=depid)

    # Get the latest model file from archive directory
    working_cif = ch.copy_latest_model_to_working()
    logging.info(working_cif)

    if working_cif:
        working_path = ch.working_path
        logging.info("working path: "+working_path)

        # Perform action on cif object
        cifObj = mmCIFUtil(filePath=working_cif)
        doc, remediation_results = function_to_perform_remediation(cifObj, depid, null_method_mapping)

        if doc is not None:
            # Write out the updated cif file
            doc.WriteCif(working_cif)
            ch.set_output_mmcif(output_path=working_cif)

            # Copy the updated file to the next model in archive directory
            #ch.copy_output_to_next_model()
            logging.info("SUCCESSFULLY updated entry "+depid+"")
            worked_entries.append(depid)

            # Remove the temporary files
            ch.remove_working_path()
            logging.info("SUCCESSFULLY removed temporary files.")
        else:
            logging.error("WARNING: Nothing to update in "+depid+"")

        # Return remediation results for CSV logging
        return remediation_results

    else:
        logging.error("ERROR: No model file found for entry "+depid+"")
        return None

def extract_depid_from_filename(filename):
    """Extract depid from filename by taking everything before '_model'."""
    basename = os.path.basename(filename)
    if '_model' in basename:
        return basename.split('_model')[0]
    else:
        return basename

def run_process_file(input_file):
    """Process a single local file for testing."""

    working_path = os.getcwd()
    print("working path: "+working_path)
    
    # Load null method mapping once for single file processing
    null_method_mapping = load_null_method_mapping()
    
    # Extract depid from filename
    depid = extract_depid_from_filename(input_file)
    print(f"Extracted depid from filename: {depid}")
    
    cifObj = mmCIFUtil(filePath=input_file)
    doc, remediation_results = function_to_perform_remediation(cifObj, depid=depid, null_method_mapping=null_method_mapping)
    if doc is not None:
        # Create output filename with incremented version
        output_file = increment_version_in_filename(input_file)
        
        # Write out the updated file
        doc.WriteCif(output_file)
        
        logging.info("SUCCESSFULLY updated file: %s", output_file)
        logging.info("Original file unchanged: %s", input_file)
        
        # Write CSV log for single file processing
        if remediation_results:
            write_remediation_csv(remediation_results)
        
        return doc
    else:
        logging.info("No changes needed for file: %s", input_file)
        return None

def read_entries_from_depid_file(depid_file):
    """Read deposition IDs from file (one per row)."""
    depid_list = []
    with open(depid_file, 'r') as f:
        for line in f:
            depid = line.strip()
            if depid and not depid.startswith('#'):  # Skip empty lines and comments
                depid_list.append(depid)
                logging.info("Adding depid to process: %s", depid)
    return depid_list

def write_remediation_csv(remediation_results):
    """Write remediation results to CSV file."""
    if not remediation_results:
        return
    
    # Flatten the results if they contain nested lists
    flattened_results = []
    for result in remediation_results:
        if isinstance(result, list):
            flattened_results.extend(result)
        else:
            flattened_results.append(result)
    
    # Create DataFrame and write to CSV
    df = pd.DataFrame(flattened_results)
    csv_filename = "nmr_remediation_results.csv"
    df.to_csv(csv_filename, index=False)
    logging.info(f"Remediation results written to {csv_filename}")

def increment_version_in_filename(filename):
    """Increment version number in filename (e.g., V7 -> V8)"""
    import re
    
    # Pattern to match V followed by digits at the end of filename
    pattern = r'V(\d+)(\.[^.]*)?$'
    match = re.search(pattern, filename)
    
    if match:
        version_num = int(match.group(1))
        extension = match.group(2) if match.group(2) else ''
        new_version = version_num + 1
        new_filename = re.sub(pattern, f'V{new_version}{extension}', filename)
        return new_filename
    else:
        # If no version found, add V1 before the extension
        name, ext = os.path.splitext(filename)
        return f"{name}_V1{ext}"

def main():
    parser = argparse.ArgumentParser(description='NMR Method Remediation Script')
    parser.add_argument('depid_file', nargs='?', help='File containing list of deposition IDs (one per row)')
    parser.add_argument('-i', '--input', help='input mmCIF file for testing', type=str)
    args = parser.parse_args()

    if not sys.argv[1:]:
        parser.print_help()
        exit()

    if args.input:
        # Process single file for testing
        run_process_file(input_file=args.input)

    else:   
        if not args.depid_file:
            print("Error: depid_file is required for batch processing")
            parser.print_help()
            exit()
        
        # Get the list of depIDs to process
        depid_list = read_entries_from_depid_file(args.depid_file)

        # Process the depids
        worked_entries = []
        run_process_entries(depid_list=depid_list, worked_entries=worked_entries)
        logging.info("SUCCESSFULLY processed entries: %s", worked_entries)

if '__main__' in __name__:
    main()

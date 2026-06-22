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
"""
import argparse
import logging
import os
import pandas as pd
import sys

from tqdm import tqdm

from wwpdb.io.file.mmCIFUtil import mmCIFUtil
from wwpdb.scripts import mmCIF_handling as mmCIF_handling
from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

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
        return 'torsion angle dynamics simulated annealing'
    elif 'molecular dynamic' in method_str:
        return 'molecular dynamics simulated annealing'
    elif 'md' in method_str:
        return 'molecular dynamics simulated annealing'
    elif 'simulated' in method_str or 'distance' in method_str or 'annealing' in method_str:
        return 'distance geometry simulated annealing'
    elif 'simulating' in method_str:
        return 'distance geometry simulated annealing'
    elif 'tad' in method_str:
        return 'torsion angle dynamics simulated annealing'
    elif 'dg' in method_str or 'sa' in method_str:
        return 'distance geometry simulated annealing'
    elif 'restrained' in method_str:
        return 'molecular dynamics simulated annealing'
    elif 'cns' in method_str:
        return 'molecular dynamics simulated annealing'
    elif 'aria' in method_str:
        return 'distance geometry simulated annealing'
    elif 'xplor' in method_str or 'x-plor' in method_str:
        return 'distance geometry simulated annealing'
    elif 'dyana' in method_str or 'cyana' in method_str or 'diana' in method_str:
        return 'torsion angle dynamics simulated annealing'
    elif 'candid' in method_str:
        return 'torsion angle dynamics simulated annealing'
    else:
        # Return original method if no classification matches
        return method_text

def load_null_method_mapping():
    """Load the mapping from CSV file for handling '?' values."""
    csv_file = "NMR_remediation_null_na_comb.csv"
    mapping = {}
    
    try:
        if os.path.exists(csv_file):
            df = pd.read_csv(csv_file, encoding='utf-8-sig')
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

def _format_method_value(method_value):
    """Return a display string for a method value, or a placeholder if missing."""
    if method_value is None or pd.isna(method_value):
        return '? (missing field)'
    method_str = str(method_value).strip()
    if not method_str or method_str.upper() in ('?', 'NULL', 'NA', 'N/A'):
        return '? (missing field)'
    return method_str

def _methods_match(current_value, target_value):
    """Compare method values, treating missing placeholders as equivalent."""
    current = _format_method_value(current_value)
    target = str(target_value).strip()
    if current == '? (missing field)':
        return False
    return current.casefold() == target.casefold()

def _make_result(depid, updated, old_value, new_value, reason):
    """Build a single remediation result record."""
    return {
        'depid': depid,
        'updated': updated,
        'old_value': old_value,
        'new_value': new_value,
        'reason': reason,
    }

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
        return None, [_make_result(depid, 'N', 'N/A', 'N/A', 'No pdbx_nmr_refine category')]
    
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
        current_method = pdbx_nmr_refine_data[0].get('method') if pdbx_nmr_refine_data else None
        old_value = _format_method_value(current_method)

        if _methods_match(current_method, updated_method):
            logging.info(f"CSV mapping target already present for depid {depid}: '{updated_method}'")
            remediation_results.append(_make_result(
                depid, 'N', old_value, updated_method,
                'Value already matches target value from CSV mapping',
            ))
        else:
            if old_value == '? (missing field)':
                reason = 'Method added from CSV mapping (field was missing)'
            else:
                reason = 'Method updated from CSV mapping'
            logging.info(f"Updating method from '{old_value}' to '{updated_method}' for depid {depid}")
            cifObj.UpdateSingleRowValue("pdbx_nmr_refine", "method", 0, updated_method)
            changes_made = True
            remediation_results.append(_make_result(depid, 'Y', old_value, updated_method, reason))
    else:
        # Check if method item exists in the data for normal processing
        if not pdbx_nmr_refine_data or 'method' not in pdbx_nmr_refine_data[0]:
            logging.warning("No method field found in pdbx_nmr_refine category and depid not in CSV mapping")
            return None, [_make_result(
                depid, 'N', 'N/A', 'N/A', 'No method field found and not in CSV mapping',
            )]
        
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
                    remediation_results.append(_make_result(
                        depid, 'Y', original_method, updated_method, 'Method classification applied',
                    ))
                else:
                    logging.info(f"No change needed for method: '{original_method}' for row {row_idx}")
                    remediation_results.append(_make_result(
                        depid, 'N', original_method, original_method,
                        'Value already matches classified target value',
                    ))
    
    # Return the cifObj if changes were made, otherwise return None
    return (cifObj if changes_made else None, remediation_results)

def _is_failure_reason(reason):
    """Return True if the remediation reason indicates a processing failure."""
    if reason.startswith('Error processing entry:'):
        return True
    return reason in {
        'Model file not found or not accessible',
        'No pdbx_nmr_refine category',
        'No method field found and not in CSV mapping',
    }

def _flatten_remediation_results(remediation_results):
    """Flatten nested remediation result lists into a single list."""
    flattened_results = []
    for result in remediation_results:
        if isinstance(result, list):
            flattened_results.extend(result)
        else:
            flattened_results.append(result)
    return flattened_results

def categorize_remediation_results(remediation_results):
    """
    Categorize remediation results into updated, skipped, and failed entries.

    Returns:
        tuple: (updated_entries, failed_entries, skipped_entries)
        failed_entries and skipped_entries are lists of (depid, reason) tuples.
    """
    updated_entries = []
    failed_entries = []
    skipped_entries = []
    seen_depids = set()

    for result in _flatten_remediation_results(remediation_results):
        depid = result['depid']
        if depid in seen_depids:
            continue
        seen_depids.add(depid)

        if result['updated'] == 'Y':
            updated_entries.append(depid)
        elif _is_failure_reason(result['reason']):
            failed_entries.append((depid, result['reason']))
        else:
            skipped_entries.append((depid, result['reason']))

    return updated_entries, failed_entries, skipped_entries

def write_depid_list(filename, depids):
    """Write one depid per line to a text file."""
    with open(filename, 'w', encoding='utf-8') as f:
        for depid in depids:
            f.write(f"{depid}\n")

def write_failed_entries_file(filename, failed_entries):
    """Write failed entries with reasons to a text file."""
    with open(filename, 'w', encoding='utf-8') as f:
        for depid, reason in failed_entries:
            f.write(f"{depid}\t{reason}\n")

def write_rel_rerelase_file(filename, rel_entries):
    """Write updated REL entries that require re-release (depid and pdb_id)."""
    with open(filename, 'w', encoding='utf-8') as f:
        for depid, pdb_id in rel_entries:
            f.write(f"{depid}\t{pdb_id}\n")

def get_rel_entries_for_rerelase(updated_depids):
    """
    Return updated depids that are already REL and will need to be re-released.

    Returns:
        list of (depid, pdb_id) tuples ordered by pdb_id
    """
    if not updated_depids:
        return []

    safe_depids = []
    for depid in updated_depids:
        if not depid or not all(ch.isalnum() or ch == '_' for ch in depid):
            logging.warning("Skipping invalid depid for REL status query: %s", depid)
            continue
        safe_depids.append(depid)

    if not safe_depids:
        return []

    depid_list_str = "', '".join(safe_depids)
    sql = f"""
        SELECT Structure_ID, pdb_id
        FROM da_internal_combine.rcsb_status
        WHERE Structure_ID IN ('{depid_list_str}')
        AND status_code = 'REL'
        ORDER BY pdb_id
    """
    rows = WfDbApi().runSelectSQL(sql)
    return [(row[0], row[1]) for row in rows]

def report_run_summary(remediation_results, worked_filename='nmr_remediation_worked.txt',
                       failed_filename='nmr_remediation_failed.txt',
                       rel_rerelase_filename='nmr_remediation_rel_rerelase.txt'):
    """Print and write a summary of updated, skipped, and failed entries."""
    updated_entries, failed_entries, skipped_entries = categorize_remediation_results(remediation_results)
    total = len(updated_entries) + len(failed_entries) + len(skipped_entries)

    summary_lines = [
        '',
        '=' * 60,
        'NMR Remediation Summary',
        '=' * 60,
        f'Total processed: {total}',
        f'Worked (updated): {len(updated_entries)}',
        f'Skipped (no change needed): {len(skipped_entries)}',
        f'Failed: {len(failed_entries)}',
        '',
        'Worked entries:',
    ]
    if updated_entries:
        summary_lines.extend(f'  {depid}' for depid in updated_entries)
    else:
        summary_lines.append('  (none)')

    summary_lines.append('')
    summary_lines.append('Skipped entries (no change needed):')
    if skipped_entries:
        summary_lines.extend(f'  {depid} - {reason}' for depid, reason in skipped_entries)
    else:
        summary_lines.append('  (none)')

    summary_lines.append('')
    summary_lines.append('Failed entries:')
    if failed_entries:
        summary_lines.extend(f'  {depid} - {reason}' for depid, reason in failed_entries)
    else:
        summary_lines.append('  (none)')

    rel_rerelase_entries = []
    if updated_entries:
        try:
            rel_rerelase_entries = get_rel_entries_for_rerelase(updated_entries)
        except Exception as e:
            logging.error("Could not query REL status for re-release list: %s", e)

    summary_lines.append('')
    summary_lines.append(f'REL entries requiring re-release: {len(rel_rerelase_entries)}')
    summary_lines.append('REL entries (updated, need re-release):')
    if rel_rerelase_entries:
        summary_lines.extend(f'  {depid} ({pdb_id})' for depid, pdb_id in rel_rerelase_entries)
    else:
        summary_lines.append('  (none)')
    summary_lines.append('=' * 60)

    for line in summary_lines:
        tqdm.write(line)

    write_depid_list(worked_filename, updated_entries)
    write_failed_entries_file(failed_filename, failed_entries)
    write_rel_rerelase_file(rel_rerelase_filename, rel_rerelase_entries)
    logging.info("Worked entries written to %s", worked_filename)
    logging.info("Failed entries written to %s", failed_filename)
    logging.info(
        "REL entries requiring re-release written to %s (%d entries)",
        rel_rerelase_filename, len(rel_rerelase_entries),
    )

def run_process_entries(depid_list):
    """Process multiple entries from depid list."""
    # Load null method mapping once for all entries
    null_method_mapping = load_null_method_mapping()
    
    all_remediation_results = []
    for depid in tqdm(depid_list, desc='Processing entries', unit='entry'):
        all_remediation_results.extend(
            run_process_entry(depid, null_method_mapping)
        )
    
    write_remediation_csv(all_remediation_results)
    report_run_summary(all_remediation_results)
    return all_remediation_results

def run_process_entry(depid, null_method_mapping=None):
    """Process a single entry from database."""
    try:
        ch = mmCIF_handling.mmcifHandling(depID=depid)

        # Get the latest model file from archive directory
        working_cif = ch.copy_latest_model_to_working()
        logging.info(working_cif)

        if not working_cif:
            logging.error("ERROR: No model file found for entry "+depid+"")
            return [_make_result(
                depid, 'N', 'N/A', 'N/A', 'Model file not found or not accessible',
            )]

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
            ch.copy_output_to_next_model()
            logging.info("SUCCESSFULLY updated entry "+depid+"")

            # Remove the temporary files
            ch.remove_working_path()
            logging.info("SUCCESSFULLY removed temporary files.")
        else:
            logging.info("No file changes written for entry "+depid+"")

        return remediation_results
    except Exception as e:
        logging.error("ERROR processing entry %s: %s", depid, str(e))
        return [_make_result(depid, 'N', 'N/A', 'N/A', f'Error processing entry: {e}')]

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
    else:
        logging.info("No file changes written for file: %s", input_file)

    write_remediation_csv(remediation_results)
    report_run_summary(remediation_results)
    return doc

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

def read_entries_from_process_site(process_site):
    """
    Fetch Structure_ID (depid) values from da_internal_combine for a process site.

    Selects NMR entries that are not OBS, POLC, or WDRN.
    """
    process_site = process_site.strip().upper()
    if not process_site.isalnum():
        raise ValueError(f"Invalid process_site value: {process_site!r}")

    sql = f"""
        SELECT a.Structure_ID, a.process_site, a.status_code, b.method
        FROM da_internal_combine.rcsb_status a, da_internal_combine.exptl b
        WHERE a.structure_id = b.structure_id
        AND b.method IN ('SOLUTION NMR', 'SOLID-STATE NMR')
        AND a.status_code NOT IN ('OBS', 'POLC', 'WDRN')
        AND a.process_site = '{process_site}'
        ORDER BY a.process_site
    """
    logging.info("Querying database for NMR entries at process_site %s", process_site)
    rows = WfDbApi().runSelectSQL(sql)

    if not rows:
        logging.warning("No entries found for process_site %s", process_site)
        return []

    depid_list = []
    for row in rows:
        depid = row[0]
        depid_list.append(depid)
        logging.info(
            "Adding depid from database: %s (site=%s, status=%s, method=%s)",
            depid, row[1], row[2], row[3],
        )

    logging.info("Retrieved %d depids for process_site %s", len(depid_list), process_site)
    return depid_list

def write_remediation_csv(remediation_results):
    """Write remediation results to CSV file."""
    if not remediation_results:
        logging.warning("No remediation results to write")
        return

    # Flatten the results if they contain nested lists
    flattened_results = _flatten_remediation_results(remediation_results)

    columns = ['depid', 'updated', 'old_value', 'new_value', 'reason']
    df = pd.DataFrame(flattened_results, columns=columns)
    csv_filename = "nmr_remediation_results.csv"
    df.to_csv(csv_filename, index=False)
    updated_count = (df['updated'] == 'Y').sum()
    logging.info(
        "Remediation results written to %s (%d entries, %d updated, %d not updated)",
        csv_filename, len(df), updated_count, len(df) - updated_count,
    )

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
    parser.add_argument(
        '-s', '--process-site',
        help='Process site (e.g. BNL, RCSB, PDBE, PDBJ); fetches depids from da_internal_combine',
        type=str,
    )
    args = parser.parse_args()

    if not sys.argv[1:]:
        parser.print_help()
        exit()

    if args.input:
        # Process single file for testing
        run_process_file(input_file=args.input)

    else:
        if args.process_site and args.depid_file:
            parser.error("Specify either depid_file or --process-site, not both")

        if args.process_site:
            depid_list = read_entries_from_process_site(args.process_site)
        elif args.depid_file:
            depid_list = read_entries_from_depid_file(args.depid_file)
        else:
            print("Error: depid_file or --process-site is required for batch processing")
            parser.print_help()
            exit()

        run_process_entries(depid_list=depid_list)

if '__main__' in __name__:
    main()



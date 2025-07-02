#!/usr/bin/env python3
"""
Script to process crystal growth method updates for entries in the CSV file.
This script reads the CSV file, uses the translation table from grow_method.py,
and runs the update script for each entry that needs correction.
"""

import csv
import subprocess
import sys
import os
from grow_method import trans_table

def read_csv_entries(csv_file):
    """Read entries from the CSV file."""
    entries = []
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            entry_id = row['ENTRY_ID']
            grow_method = row['GROW_METHOD']
            entries.append({
                'entry_id': entry_id,
                'grow_method': grow_method
            })
    return entries

def find_correction(grow_method):
    """Find the corrected method using the translation table."""
    # First try exact match
    if grow_method in trans_table:
        return trans_table[grow_method]
    
    # Try case-insensitive match
    for key, value in trans_table.items():
        if key.lower() == grow_method.lower():
            return value
    
    # Try partial match (contains)
    for key, value in trans_table.items():
        if grow_method.lower() in key.lower() or key.lower() in grow_method.lower():
            return value
    
    return None

def run_update_script(entry_id, text_to_set, text_to_search_for):
    """Run the update script for a single entry."""
    cmd = [
        'python', 'run_update_grow_method.py',
        '--entry_list', entry_id,
        '--text_to_set', text_to_set,
        '--text_to_search_for', text_to_search_for
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        print(f"Successfully updated {entry_id}: {text_to_search_for} -> {text_to_set}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error updating {entry_id}: {e}")
        print(f"Command output: {e.stdout}")
        print(f"Error output: {e.stderr}")
        return False

def main():
    csv_file = 'exptl_crystal_grow_method_incorrect.csv'
    
    if not os.path.exists(csv_file):
        print(f"Error: CSV file {csv_file} not found")
        sys.exit(1)
    
    # Read entries from CSV
    print("Reading entries from CSV file...")
    entries = read_csv_entries(csv_file)
    print(f"Found {len(entries)} entries")
    
    # Process each entry
    updated_count = 0
    skipped_count = 0
    error_count = 0
    
    for entry in entries:
        entry_id = entry['entry_id']
        grow_method = entry['grow_method']
        
        print(f"\nProcessing {entry_id}: {grow_method}")
        
        # Find correction
        corrected_method = find_correction(grow_method)
        
        # Accept empty string as a valid correction
        if corrected_method is not None:
            print(f"  Found correction: {grow_method} -> {corrected_method}")
            
            # Run update script
            success = run_update_script(entry_id, corrected_method, grow_method)
            
            if success:
                updated_count += 1
            else:
                error_count += 1
        else:
            print(f"  No correction found for: {grow_method}")
            skipped_count += 1
    
    # Summary
    print(f"\n{'='*50}")
    print("SUMMARY")
    print(f"{'='*50}")
    print(f"Total entries processed: {len(entries)}")
    print(f"Successfully updated: {updated_count}")
    print(f"Skipped (no correction found): {skipped_count}")
    print(f"Errors: {error_count}")

if __name__ == "__main__":
    main() 
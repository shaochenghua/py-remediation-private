#!/usr/bin/env python3
"""
Preview script to show what crystal growth method corrections would be made.
This script reads the CSV file, uses the translation table from grow_method.py,
and shows what corrections would be applied without actually running the update script.
"""

import csv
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
    corrections = []
    no_correction = []
    
    for entry in entries:
        entry_id = entry['entry_id']
        grow_method = entry['grow_method']
        
        # Find correction
        corrected_method = find_correction(grow_method)
        
        # Accept empty string as a valid correction
        if corrected_method is not None:
            corrections.append({
                'entry_id': entry_id,
                'original': grow_method,
                'corrected': corrected_method
            })
        else:
            no_correction.append({
                'entry_id': entry_id,
                'method': grow_method
            })
    
    # Show corrections
    print(f"\n{'='*80}")
    print("CORRECTIONS TO BE APPLIED")
    print(f"{'='*80}")
    print(f"{'Entry ID':<10} {'Original Method':<50} {'Corrected Method':<30}")
    print("-" * 90)
    
    for correction in corrections:
        print(f"{correction['entry_id']:<10} {correction['original']:<50} {correction['corrected']:<30}")
    
    # Show entries with no correction
    if no_correction:
        print(f"\n{'='*80}")
        print("ENTRIES WITH NO CORRECTION FOUND")
        print(f"{'='*80}")
        print(f"{'Entry ID':<10} {'Method':<70}")
        print("-" * 80)
        
        for entry in no_correction:
            print(f"{entry['entry_id']:<10} {entry['method']:<70}")
    
    # Summary
    print(f"\n{'='*50}")
    print("SUMMARY")
    print(f"{'='*50}")
    print(f"Total entries: {len(entries)}")
    print(f"Entries with corrections: {len(corrections)}")
    print(f"Entries with no correction: {len(no_correction)}")
    
    if corrections:
        print(f"\nTo apply these corrections, run:")
        print(f"python process_grow_method_updates.py")

if __name__ == "__main__":
    main() 
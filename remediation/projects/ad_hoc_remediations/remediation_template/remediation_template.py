#!/usr/bin/env python3
"""
File:    remediation_template.py
Author:  Deborah Harrus
# README
## Summary
Template script for doing remediation on batches of files at each site.
Opens a CVS file that pre-contains at least a column called "ENTRY_ID" containing the PDB ID code of the entry to remediate.
Other columns can vary depending on the remediation to be done.
For each ENTRY_ID:
- retrieve Structure_ID (depid) from the database and creates a dictionary with depID as key and entry_id as value (entries_to_process)
- filter by process_site (provided as argument)
- get latest model file
- perform action on the file
- writes to the next version of the file in the archive
- removes temporary files
- logs success or error messages
## Requirements
In order to use, you need to change the function_to_perform_remediation function to do something with the data.
## Example usage
python remediation_template.py -s PDBE remediation_data.csv 
## Identified process sites:
- RCSB
- NDB
- PDBJ
- OSAKA
- BNL
- PDBE
- PDBC
## Updates
2025-02-12: initial version
"""
import argparse
import csv
import gemmi
import logging
import os
import pandas as pd
import sys

#from wwpdb.io.file.mmCIFUtil import mmCIFUtil
from wwpdb.scripts.database_handling import database_handling
from wwpdb.scripts import mmCIF_handling as mmCIF_handling
from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

# Configure logging
logger = logging.getLogger()
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s', handlers=[
    logging.FileHandler("log.txt"),  # Log to a file
    logging.StreamHandler()  # Log to the console
])

def function_to_perform_remediation(input_file, csv_data, entry_id):
    # do something with the input_file and csv_data
    logging.info("Processing file: %s", input_file)
    
    # Read mmCIF file
    doc = gemmi.cif.read(input_file)
    if len(doc) == 0:
        logging.error("No blocks found in mmCIF file: %s", input_file)
        return
    
    block = doc[0]  # First block
    logging.info("Selected block: %s", block.name)

    # Load data from CSV
    remediation_df = pd.read_csv(csv_data)
    
    # Identify duplicate row IDs to remove
    if entry_id in remediation_df["ENTRY_ID"].values:
        logging.info("Doing remediation on entry: %s", entry_id)
        # Here add your code to do something with the data
    return doc

def run_process_entries(entries, csv_data, worked_entries):
    for depid, entry_id in entries.items():
        logging.info(f"DepID: {depid}, Entry ID: {entry_id}")
        run_process_entry(depid, entry_id, csv_data, worked_entries)
    return worked_entries

def run_process_entry(depid, entry_id, csv_data, worked_entries):
    ch = mmCIF_handling.mmcifHandling(depID=depid)

    # Get the latest model file from archive directory
    working_cif = ch.copy_latest_model_to_working()
    logging.info(working_cif)

    if working_cif:
        working_path = ch.working_path
        logging.info("working path: "+working_path)

        # Perform action on cif object
        doc = function_to_perform_remediation(working_cif,csv_data,entry_id)

        # Write out the updated cif file
        doc.write_file(working_cif)
        ch.set_output_mmcif(output_path=working_cif)

        # Copy the updated file to the next model in archive directory
        ch.copy_output_to_next_model()
        logging.info("SUCCESSFULLY updated entry "+entry_id+"")
        worked_entries.append(depid)

        # Remove the temporary files
        ch.remove_working_path()
        logging.info("SUCCESSFULLY removed temporary files.")

    else:
        logging.error("ERROR: No model file found for entry "+entry_id+"")

def run_process_file(input_file, csv_data):
    working_path = os.getcwd()
    logging.info("working path: "+working_path)

    # Perform action on mmCIF file using gemmi
    doc = function_to_perform_remediation(input_file,csv_data,entry_id="9eng")     # hardcoding entry for testing purposes

    # Write out the updated cif file using gemmi
    doc.write_file(input_file)
    logging.info("SUCCESSFULLY updated file "+input_file+"")

def read_entries_from_csv(csv_data, process_site):
    depid_dict = {}  # Dictionary to store depID as key and entry_id as value
    with open(csv_data, 'r', newline='') as csvfile:
        reader = csv.DictReader(csvfile)

        for row in reader:
            entry_id = row['ENTRY_ID']
            if not entry_id.startswith('D_'):
                depid = database_handling().get_depID(pdbid=entry_id)
                sql = f"""
                        SELECT process_site
                        FROM da_internal_combine.rcsb_status
                        WHERE Structure_ID = '{depid}';
                        """
                sql_result = WfDbApi().runSelectSQL(sql)
                process_site_from_db = sql_result[0][0] if sql_result else None
                logging.info("Process site: %s", process_site_from_db)

                # Filter by process_site
                if process_site_from_db == process_site:
                    depid_dict[depid] = entry_id  # Store depID as key, entry_id as value
                    logging.info("Adding to dictionary: %s -> %s", depid, entry_id)

    return depid_dict

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('csv_data', help='CSV file containing list of entries and data to process')
    parser.add_argument('-s', '--site', help='process site', type=str)
    parser.add_argument('-i', help='input file which has duplicates in pdbx_struct_oper_list', type=str)
    args = parser.parse_args()

    if not sys.argv[1:]:
        parser.print_help()
        exit()

    if args.i:
        run_process_file(input_file=args.i, csv_data=args.csv_data)

    else:
        # Get the list of depIDs to process
        entries_to_process = read_entries_from_csv(args.csv_data,args.site)

        # Process the depids
        worked_entries = []
        run_process_entries(entries=entries_to_process, csv_data=args.csv_data, worked_entries=worked_entries)
        logging.info("SUCCESSFULLY processed entries: %s", worked_entries)

if '__main__' in __name__:
    main()


## Overview
Template script for doing remediation on batches of files at each site.
Opens a CVS file that pre-contains at least a column called "ENTRY_ID" containing the PDB ID code of the entry to remediate.
Other columns can vary depending on the remediation to be done.

For each ENTRY_ID:
- retrieve Structure_ID (depid) from the database and creates a dictionary with depID as key and entry_id as value (entries_to_process)
- filter by process_site (provided as argument)
- get latest model file
- perform action on the file <------- you need to change this for each remediation
- writes to the next version of the file in the archive
- removes temporary files
- logs success or error messages
  
## Requirements
In order to use, you need to change the function_to_perform_remediation function to do something with the data.

## Example usage
python remediation_template.py -s PDBE remediation_data.csv 

## Identified process sites
- RCSB
- NDB
- PDBJ
- OSAKA
- BNL
- PDBE
- PDBC

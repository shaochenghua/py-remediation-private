# Overview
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
  
# Requirements
In order to use, you need to change the function_to_perform_remediation function to do something with the data.

# Example usage

## Testing and debugging
For testing and debugging, you can use this kind of usage on a local file:
```
python remediation_template.py -i D_xxx_model_P1.cif.V14 remediation_data.csv 
```

## Performing the remediation on the archive
Once you are happy with the output and your function is fully tested, you can use the following to run the actual remediation at your site:
```
python remediation_template.py -s PDBE remediation_data.csv 
```

! This will write directly to archive so be very careful !

# Identified process sites
- RCSB
- NDB
- PDBJ
- OSAKA
- BNL
- PDBE
- PDBC

# Script diagram overview
<img src="remediation_template.png">

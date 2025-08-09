# Add pdbx_contact_author for legacy entries without it

To run it, log into a server/vm/docker that your OneDep service is running, or a server where OneDep env and archive files are accessible.
Clone this git repo to any folder of your choice. 

The OneDep env needs to be activated first.  

The update is specially separated into a 2-step: Pick entries to be reviewed, and Update entries. Below are example runs.

Step 1: 
```
cd py-remediation/remediation/projects/add_pdbx_contact_author/source
python pickEntries.py -h
python pickEntries.py 10 -s PDBE -c
```
This step will pick 10 entries and create "data/to_process.list" for next Step. 

Step 2: 
```
python updateEntriesUpdateContact.py -h
python updateEntriesUpdateContact.py -t 
python updateEntriesUpdateContact.py -k 
```
This step will update the 10 entries selected above.
The 2nd row will do a test run to write to file to data/data_temp/ where you can review to see if everything is OK. 
The last row of commond will update the OneDep model coordinates file and copy to the archive directly. 
The log file in the log folder will be created. 
The data folder will have two result files: success.list for successfully updated and failed.list for entries not updated.

Keep picking up more entries until all have been updated.
unlocked entries will be skipped and will need manual update.

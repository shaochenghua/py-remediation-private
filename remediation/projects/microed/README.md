# Remediate wwPDB MicroED entries

To run it, log into a OneDep server, clone this git repo

The OneDep env needs to be activated first.  

```
cd py-remediation/remediation/projects/microed/source
python updateEntriesUpdateContact.py -h
python updateEntriesUpdateContact.py -t 
python updateEntriesUpdateContact.py -k 
```
The 2nd row will do a test run to write to file to data/data_temp/ where you can review to see if everything is OK. 
The last row of commond will update the OneDep model coordinates file and copy to the archive directly. 
The log file in the log folder will be created. 
The data folder will have two result files: success.list for successfully updated and failed.list for entries not updated.

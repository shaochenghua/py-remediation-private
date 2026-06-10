# py-remediation sf_update_by_model remediation task
2025-04-20 instruction to update SF file by copying space group and unit cell parameters from model coordinates file, in order to resolve inconsistency between SF and model.
Entry lists for each site have been confirmed and pre-generated in data_support_static/ folder

To run it, log into a server/vm/docker that your OneDep service is running, or a server where OneDep env and archive files are accessible.
Clone this git repo to any folder of your choice. 

The OneDep env needs to be activated first.  

The update is specially separated into a 2-step process so that it's easier to do various checking and review. Below are example runs.

Step 1: Taking RCSB OneDep entries as example.
```
cd py-remediation/remediation/projects/sf_update_by_model/source
python pickEntriesToUpdate_sf_update.py -h
python pickEntriesToUpdate_sf_update.py 10 -s RCSB-OneDep -c
```
This step will pick 10 entries (that haven't been processed) from a list of pre-processed RCSB OneDep entries, and create data folder and "data/to_process.list" for next Step. 
The -c option will also do varous databases checking to not to select entries that is unlocked or pending post-rel update. 
Change the site from RCSB-OneDep to PDBE for PDBe entries' update, PDBC for PDBc entries, PDBJ-OneDep for PDBj OneDep entries, PDBJ-Legacy for PDBj Legacy entries. 

Step 2: 
```
python updateEntriesSpecial_sf_update.py -h
python updateEntriesSpecial_sf_update.py -t
python updateEntriesSpecial_sf_update.py
```
This step will update the 10 entries selected above. The 2nd row will do a test run to write to file to data/data_test/ where you can review to see if everything is OK. 
The last row of commond will update the SF file and copy to the archive directly. 
The log folder and log/updateEntriesSpecial_sf_update..log will be created. 
The data folder will have two result files: success.list for successfully updated and fail.list for failure that has to be updated manually. 
The common reasons for failure include: corrupted file in the archive; the dep_id was already added to pdbx_initial_refinement_model. You can check the log to see why an entry failed. 

The help text of both scripts are worth of reading. 

Finally, you have to re-release the updated SF file manaully through RelMod. At the conclusion of the 2nd step, a list will be print out on screen for you to copy and paste to RelMod. For each entry you have to pick not to release the model and re-release the SF file. 


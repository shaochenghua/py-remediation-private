# remediation script for general task
Entry lists for each site should have been pre-generated in data_support_static/ folder

To run it, log into a server/vm/docker that your OneDep service is running, or a server where OneDep env and archive files are accessible.
Clone this git repo to any folder of your choice. 

The OneDep env needs to be activated first.  

The update is specially separated into steps: Pick entries for update, create update reference file, and Update entries picked.
Below are example runs.

```
cd py-remediation/remediation/projects/general/source
python pickEntriesToUpdate.py -h
python pickEntriesToUpdate.py 10 -s RCSB-OneDep -c
```
This step will pick 10 entries (that haven't been processed) from a list of pre-processed RCSB OneDep entries, and create data folder and "data/to_process.list" for next Step. 
The -c option will also do varous databases checking to not to select entries that is unlocked or pending post-rel update. 
Change the site from RCSB-OneDep to PDBE for PDBe entries' update, PDBC for PDBc entries, PDBJ-OneDep for PDBj OneDep entries, PDBJ-Legacy for PDBj Legacy entries. 

```
python updateEntries.py -h
subsequence update depends on the tasks
```
This step will update the 10 entries selected above.
The log folder and log/updateEntriesSpecial.log will be created. 
The data folder will have two result files: success.list for successfully updated and skipped.list for entries not updated for any reason.

Finally, you have to re-release the updated file manaully through RelMod. 

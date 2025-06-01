# Add Phenix into em_software for 3DEM entries refined by Phenix

Review internal OneDep model coordinates file, if Phenix is found in REMARK, and Phenix is not marked as refinement software, add Phenix to em_software as refinement software

To run it, log into a server/vm/docker that your OneDep service is running, or a server where OneDep env and archive files are accessible.
Clone this git repo to any folder of your choice. 

The OneDep env needs to be activated first.  

The update is specially separated into a 2-step: Pick entries to be reviewed, and Update entries. Below are example runs.

Step 1: 
```
cd py-remediation/remediation/projects/em_software_add_refinement/source
python pickEntries_em_software.py -h
python pickEntries_em_software.py 10 -s hold
```
This step will pick 10 hold entries (that haven't been reviewed) and create "data/to_process.list" for next Step. 

Step 2: 
```
python updateEntriesSpecial_em_software.py -h
python updateEntriesSpecial_em_software.py -t 
python updateEntriesSpecial_em_software.py -k
```
This step will update the 10 entries selected above.
The 2nd row will do a test run to write to file to data/data_temp/ where you can review to see if everything is OK. 
The last row of commond will update the OneDep model coordinates file and copy to the archive directly. 
The log folder and log/updateEntriesSpecial_em_software.log will be created. 
The data folder will have two result files: success.list for successfully updated and skipped.list for entries reviewed but not updated because they don't satisfy the condition, e.g. Phenix not used or Phenix already in em_software

** Attention:
when "-s released" is used, you have to re-release the updated file manaully through RelMod. At the conclusion of the 2nd step, a list will be print out on screen for you to copy and paste to RelMod.

when "-s hold" is used, it's better to run it when annotators are not working, or else the script will interupt the existing workflow. After update, DO NOT release the hold entries. 

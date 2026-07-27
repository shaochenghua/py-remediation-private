Metalloprotein remediation script
---------------------------------

The script does the following:

1. Use OneDep session manager to create a temporary session directory as working directory

2. Use ConfigInfo* APIs to find proper applications and resources under OneDep System

3. Use PathInfo API to find the latest/next verison of model coordinate file names

4. The _runRemediationProgram() method calls "MetalCoordinationRemediation" program from annotation-pack
   package and does the following:

   4.1. Re-calculate LINK records

   4.2. Split/Merge/Rename ligand(s) for some entries

   4.3. Ouput metal-containing ligand instance list that are needed for "MetalCoord" program and data
        merging process

5. The _runFindGeoMetalCoordProgram() method runs "FindGeo" and "MetalCoord" programs via RcsbDpUtility API

6. The _runMergeProgram() method reads metal cordination annotation results from json output files, merges
   them into model coordinates file with "MergeMetalCoordinationAnnotation" program from annotation-pack
   package, and copy the updated file back to data archive directory


Both "FindGeo" and "MetalCoord" programs are compute-intensive. For some entries it requires substantial CPU
and memory resources to complete. To manage resources more efficiently, the RcsbDpUtility APIs set a default
one-hour timeout. If the "FindGeo/MetalCoord" programs run for more than an hour without finishing, the API
automatically kills the process. 
 
The script runs using a hybrid of multiple, sequential processing steps to achieve the best performance.

For a machine with 4 or fewer CPUs, it runs sequential processing.

For a machine with more than 4 CPUs, it runs multiprocessing using half the number of CPUs.



How to run the script
---------------------

The script requires the latest version of annotation-pack (VERSION # 11.313). It needs to be run by the
OneDep System default user who has write permission to the data archive and session directories. At RCSB,
the user ID is "wwwdev". 


1. check out the script from Github:

git clone https://github.com/wwPDB/py-remediation.git

2. run the script

${home_dir}/py-remediation/remediation/projects/metalloprotein/shell_scripts/update.(c)sh ${dep_id_list_file} >& ${log_file}  &


The "${dep_id_list_file}" file includes the depID list like:

D_1000000344
D_1000000375
............
D_1000008107


The "${log_file}" file looks like:

+env.csh - Site id WWPDB_DEPLOY_DEVEL_C7_2_RU tools path: /wwpdb_da/da_top/tools
+env.csh - Application python path: /wwpdb_da/da_top/wwpdb_web/source/python
Temporary session directory: /wwpdb_da/da_top/sessions_devel/sessions/3bf6f745d0edc162392403117a425eb8cfa2b2d5
......

Summary:
D_1000000344: Finished.
D_1000000375: Finished.
......
D_1000008107: Finished.
Start: 2026 07 23 13:06:14
End: 2026 07 23 13:09:50
Completed in 215.4484 seconds.


If the script runs successfully the "Temporary session directory" will be empty at the end of the process.


For the testing run, the "Temporary session directory" contains subdirectories, one for each entry, named
by its depId. The subdirectory contains the following files:

clog
clog1
${depId}.annotation.txt
${depId}.cif
${depId}.FindGeo.json
${depId}.metal-containing-atom.txt
${depId}.MetalCoord.json
${depId}_updated.cif
MergeMetalCoordinationAnnotation.log
MetalCoordinationRemediation.log
output1.log
output.log

The "${depId}_updated.cif" is the final file that will be copied back to data archive directory.

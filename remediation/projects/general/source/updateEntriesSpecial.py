# =============================================================================
# Author:  Chenghua Shao
# Date:    2024-08-16
# Updates:
#          2025-04-08 refactor to use separate special operations
#          2025-06-01 refactor to adjust to wwpdb remediation github
# =============================================================================
# must activate OneDep env before running script, e.g.
# source /wwpdb_da/site-config/init/env.csh -h `hostname`

import os
import sys
import argparse
import importlib
import logging
from datetime import datetime

DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(DIR)
ROOT_DIR = os.path.dirname(PROJECT_DIR)
UTIL_DIR = os.path.join(ROOT_DIR, "general", "util")
sys.path.insert(0, DIR)
sys.path.insert(0, UTIL_DIR)

from file_io.getFilePath import getFilePath

logger = logging.getLogger(__name__)


def readList(filepath, col=0, sep=None, b_skip_header=False):
    l_id = []
    with open(filepath) as file:
        if b_skip_header:
            file.readline()
            
        for line in file:
            if line.strip():
                if sep:
                    l_line = line.strip().split(sep)
                else:
                    l_line = line.strip().split()
                id = l_line[col].strip()
                if id not in l_id:
                    l_id.append(id)
    return l_id

def updateAll(l_dep_id, site_id, b_test, l_special, folder, b_killWF=False):
    """
    update list of entries
    """
    temp_folder = os.path.join(folder, "data_temp")
    l_success = []
    l_fail = []
    dFilepath = {}

    # process special operation class
    module_name = l_special[0]  # special class name

    if len(l_special) > 1:  
        l_par = l_special[1:]  # special class parameters
    else:
        l_par = []

    # handle SF file
    if module_name == "updateSf":
        file_type = "sf_cif"
    else:
        file_type = "model_cif"

    if module_name == "updateSf":
        lCatsToCheck = ["symmetry", "cell", "refln"]
    elif module_name == "updatePhenix":
        lCatsToCheck=["atom_site", "em_software", "pdbx_database_status"]
    else:
        lCatsToCheck=["atom_site"]
        
    # import special class
    up = importlib.import_module(module_name)
    op = up.UpdateOneSpecial()
    # cls = globals()["UpdateOne"]
    # op = cls()

    # use instant checking to avoid losing track on IDs processed
    filepath_status = os.path.join(folder, "instant_status_tracking.list")  
    with open(filepath_status, 'a') as file_status:  # use this file context to track progress in case of crash
        for dep_id in l_dep_id:  # go through the entire list
            logger.info("to process %s" % dep_id)
            if b_test:
                (filepath_in, filepath_out) = getFilePath(dep_id, site_id, temp_folder, file_type=file_type)
            else:
                (filepath_in, filepath_out) = getFilePath(dep_id, site_id, file_type=file_type)

            logger.info("input filepath: %s", filepath_in)
            logger.info("output filepath: %s", filepath_out)

            if filepath_in:
                logger.info("found input file at %s", filepath_in)
            else:
                logger.warning("failed to access input file at %s" % filepath_in)
                l_fail.append(dep_id)
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                file_status.write(f"{dep_id},update-abort,{current_time}\n")
                continue

            if not op.read(filepath_in, size_limit=100000000):
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                file_status.write(f"{dep_id},update-abort,{current_time}\n") 
                continue

            if not op.update(l_par, dep_id=dep_id, site_id=site_id):
                l_fail.append(dep_id)
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                file_status.write(f"{dep_id},update-abort,{current_time}\n") 
                continue

            if not op.writeTempCheck(lCatsToCheck=lCatsToCheck, temp_folder=temp_folder):  # write temperary file for verification
                logger.error('failed to write temparary file for %s', dep_id)
                l_fail.append(dep_id)
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                file_status.write(f"{dep_id},update-abort,{current_time}\n") 
                continue

            if b_killWF:
                op.killWF()  # kill WFE only on successfully updated entry

            if not op.write(filepath_out):  # write file to destination
                logger.error('failed to write output file %s', filepath_out)
                l_fail.append(dep_id)
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                file_status.write(f"{dep_id},update-abort,{current_time}\n") 
                continue

            if not os.path.isfile(filepath_out):
                logger.error('failed to access output file %s', filepath_out)
                l_fail.append(dep_id)
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                file_status.write(f"{dep_id},update-abort,{current_time}\n") 
                continue

            l_success.append(dep_id)
            current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            file_status.write(f"{dep_id},update-done,{current_time}\n") 
            
            logger.info('succeeded in generating update for %s', dep_id)
            dFilepath[dep_id] = filepath_out
            
            file_status.flush()  # ensure data is written immediately not buffered

    filepath_success = os.path.join(folder, "success.list")
    with open(filepath_success, 'a') as file_success:
        for dep_id in l_success:
            l_row = [dep_id, dFilepath[dep_id]]
            file_success.write('\t'.join(l_row))
            file_success.write('\n')

    filepath_fail = os.path.join(folder, "skipped.list")
    with open(filepath_fail, 'a') as file_fail:
        for dep_id in l_fail:
            file_fail.write(dep_id)
            file_fail.write('\n')

    logger.info("updated %s entries", len(l_success))
    logger.info("entries successfully updated are recorded in %s", filepath_success)
    logger.info("entries not updated are recorded in %s", filepath_fail)

    print("All deposition ids NOT updated are listed below:\n")
    print(','.join(l_fail))  
    print('\n')
    
    print("All successfully updated deposition ids are listed below:\n")
    print(','.join(l_success))  # print the list, as input for RelMod
    print('\n')

def parseInput(folder):
    """parse input parameters
    """
    parser = argparse.ArgumentParser(description="Update entries based on input parameters.")
    parser.add_argument("-s", "--site_id", dest="site_id", default=None, help="Only use this option to grab files not on the server where you run the script. site_id must be in OneDep site config, e.g. WWPDB_DEPLOY_PRODUCTION_RU,  WWPDB_DEPLOY_LEGACY_RU, WWPDB_DEPLOY_DEPGRP1_RU, WWPDB_DEPLOY_TEST_RU")
    parser.add_argument("-t", "--test", action="store_true", default=False, help="Write to /tmp folder instead of the archive, for test run to check output")
    parser.add_argument("-l", "--id_list", dest="id_list", default=os.path.join(folder, "to_process.list"), help="Filepath of deposition id list to be updated, default to data/entry_update/to_process.list")
    parser.add_argument("-k", "--killWF", action="store_true", default=False, help="kill Work Flow Engine run")

    # parse input parameters:
    args = parser.parse_args()
    site_id = args.site_id  # don't provide site_id if running at an OneDep server associated with the intended file archive
    logger.info("site id set as %s", site_id)
    b_test = args.test  # write to test folder if True
    logger.info("test marker set as %s", b_test)
    filepath_list = args.id_list  # list of ids to be updated
    logger.info("input dep id list read from %s", filepath_list)
    b_killWF = args.killWF # update the first block only if True
    logger.info("kill Work Flow Engine set as %s", b_killWF)
    
    # read id list to be updated
    if not os.path.isfile(filepath_list):
        logger.error("failed to find file with list of entries to be updated at %s", filepath_list)
        sys.exit()
    l_dep_id = readList(filepath_list)
    logger.info("%s entries to be processed, 1st %s, last %s", len(l_dep_id), l_dep_id[0], l_dep_id[-1])
        
    return (l_dep_id, site_id, b_test, b_killWF)

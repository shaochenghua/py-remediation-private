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
import json
import argparse
from mmcif.io.IoAdapterCore import IoAdapterCore

DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(DIR)
DATA_DIR = os.path.join(PROJECT_DIR, 'data')
DATA_TEMP_DIR = os.path.join(DATA_DIR, 'data_temp')
DATA_SUPPORT_DIR = os.path.join(PROJECT_DIR, 'data_support_static')
DATA_REF_DIR = os.path.join(PROJECT_DIR, 'data_reference_generated')

if not os.path.isdir(DATA_TEMP_DIR):
    os.makedirs(DATA_TEMP_DIR)

LOG_DIR = os.path.join(PROJECT_DIR, 'log')
if not os.path.isdir(LOG_DIR):
    os.makedirs(LOG_DIR)

ROOT_DIR = os.path.dirname(PROJECT_DIR)
UTIL_DIR = os.path.join(ROOT_DIR, "general", "util")
GENERAL_DIR = os.path.join(ROOT_DIR, "general", "source")

sys.path.insert(0, DIR)
sys.path.insert(0, UTIL_DIR)

from file_io.getFilePath import getFilePath  # need change if not in OneDep env
from update_entry.updateBase import UpdateOne
from operate_mmcif.convertCatDataFormat import convertCatObjToDict

import logging
log_format = logging.Formatter('%(asctime)s - %(levelname)s - %(module)s - %(funcName)s:%(lineno)d - %(message)s')

c_handler = logging.StreamHandler()
# c_handler.setLevel(logging.INFO)
c_handler.setFormatter(log_format)

filename_log = os.path.basename(__file__).split('.')[0] + ".log"
filepath_log = os.path.join(LOG_DIR, filename_log)
f_handler = logging.FileHandler(filepath_log)
# f_handler.setLevel(logging.DEBUG)
f_handler.setFormatter(log_format)

logger = logging.getLogger()
logger.setLevel(logging.INFO)
logger.addHandler(f_handler)
logger.addHandler(c_handler)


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


def updateOneContact(filepath_add_cat, filepath_in, filepath_out, dep_id, b_first, b_killWF):
    io = IoAdapterCore()
    l_dc = io.readFile(filepath_add_cat)
    dc_to_add = l_dc[0]
    op = UpdateOne()
    if not op.read(filepath_in, size_limit=100000000):
        logger.error("failed to read from %s", filepath_in)
        return False

    if op.addDataCategory(dc_to_add):
        logger.info('succeeded in adding to %s the categories in %s', dep_id, filepath_add_cat)
    else:
        cat_obj = dc_to_add.getObj("pdbx_contact_author")
        d_cat_from = convertCatObjToDict(cat_obj)
        if op.mergeCat(d_cat_from, l_merge_by_items=["_pdbx_contact_author.email"]):
            logger.info('succeeded in merging to %s the categories in %s', dep_id, filepath_add_cat)
        else:
            logger.error('failed to add to %s the categories in %s', dep_id, filepath_add_cat)
            return False

    if not op.writeTempCheck(temp_folder=DATA_TEMP_DIR):  # write temperary file for verification
        logger.error('failed to write temparary file for %s', dep_id)
        return False

    if b_killWF:
        op.killWF()  # kill WFE only on successfully updated entry

    if not op.write(filepath_out, b_first=b_first):  # write file to destination
        logger.error('failed to write output file %s', filepath_out)
        return False

    if not os.path.isfile(filepath_out):
        logger.error('failed to access output file %s', filepath_out)
        return False

    return True


def updateAll(l_dep_id, site_id=None, b_test=False, b_first=None, b_killWF=False):
    """
    update list of entries
    """
    l_success = []
    l_fail = []
    dFilepath = {}

    
    for dep_id in l_dep_id:  # go through the entire list
        logger.info("to process %s" % dep_id)
        
        fn_add_cat = dep_id + ".cif"
        filepath_add_cat = os.path.join(DATA_SUPPORT_DIR, "mmcif_to_add", fn_add_cat)
        if not os.path.isfile(filepath_add_cat):
            logger.error('failed to find file of categories to add at %s', filepath_add_cat)
            l_fail.append(dep_id)
            continue
        
        if b_test:
            (filepath_in, filepath_out) = getFilePath(dep_id, site_id, DATA_TEMP_DIR)
        else:
            (filepath_in, filepath_out) = getFilePath(dep_id, site_id)
        
        logger.info("input filepath: %s", filepath_in)
        logger.info("output filepath: %s", filepath_out)

        if filepath_in:
            logger.info("found input file at %s", filepath_in)
        else:
            logger.warning("failed to access input file at %s" % filepath_in)
            l_fail.append(dep_id)
            continue

        if updateOneContact(filepath_add_cat, filepath_in, filepath_out, dep_id, b_first, b_killWF):
            l_success.append(dep_id)
            logger.info('succeeded in generating update for %s', dep_id)
            dFilepath[dep_id] = filepath_out
        else:
            logger.error("failed to update input file at %s" % filepath_in)
            l_fail.append(dep_id)

    filepath_success = os.path.join(DATA_DIR, "success.list")
    with open(filepath_success, 'w') as file_success:
        for dep_id in l_success:
            l_row = [dep_id, dFilepath[dep_id]]
            file_success.write('\t'.join(l_row))
            file_success.write('\n')

    filepath_fail = os.path.join(DATA_DIR, "fail.list")
    with open(filepath_fail, 'w') as file_fail:
        for dep_id in l_fail:
            file_fail.write(dep_id)
            file_fail.write('\n')

    logger.info("updated %s entries", len(l_success))
    logger.info("entries successfully updated are recorded in %s", filepath_success)
    logger.info("entries failed update are recorded in %s", filepath_fail)

    print("All deposition ids NOT updated are listed below:\n")
    print(','.join(l_fail))  
    print('\n')
    
    print("All successfully updated deposition ids are listed below:\n")
    print(','.join(l_success))  # print the list, as input for RelMod
    print('\n')

def parseInput():
    """parse input parameters
    """
    parser = argparse.ArgumentParser(description="Update entries based on input parameters.")
    parser.add_argument("-s", "--site_id", dest="site_id", default=None, help="Only use this option to grab files not on the server where you run the script. site_id must be in OneDep site config, e.g. WWPDB_DEPLOY_PRODUCTION_RU,  WWPDB_DEPLOY_LEGACY_RU, WWPDB_DEPLOY_DEPGRP1_RU, WWPDB_DEPLOY_TEST_RU")
    parser.add_argument("-t", "--test", action="store_true", default=False, help="Write to test folder instead of the archive, for test run to check output")
    parser.add_argument("-l", "--id_list", dest="id_list", default=os.path.join(DATA_DIR, "to_process.list"), help="Filepath of deposition id list to be updated, default to data/entry_update/to_process.list")
    parser.add_argument("-f", "--first", action="store_true", default=False, help="write the first datablock only")
    parser.add_argument("-k", "--killWF", action="store_true", default=False, help="kill Work Flow Engine run")

    # parse input parameters:
    args = parser.parse_args()
    site_id = args.site_id  # don't provide site_id if running at an OneDep server associated with the intended file archive
    logger.info("site id set as %s", site_id)
    b_test = args.test  # write to test folder if True
    logger.info("test marker set as %s", b_test)
    filepath_list = args.id_list  # list of ids to be updated
    logger.info("input dep id list read from %s", filepath_list)

    b_first = args.first # update the first block only if True
    logger.info("write 1st data block set as %s", b_first)
    
    b_killWF = args.killWF # update the first block only if True
    logger.info("kill Work Flow Engine set as %s", b_killWF)

    # read id list to be updated
    if not os.path.isfile(filepath_list):
        logger.error("failed to find file with list of entries to be updated at %s", filepath_list)
        sys.exit()
    l_dep_id = readList(filepath_list)
    logger.info("%s entries to be processed, 1st %s, last %s", len(l_dep_id), l_dep_id[0], l_dep_id[-1])

    return (l_dep_id,  site_id, b_test, b_first, b_killWF) 


def main():
    (l_dep_id, site_id, b_test, b_first, b_killWF) = parseInput()
    updateAll(l_dep_id, site_id, b_test, b_first, b_killWF)
        
    
if __name__ == "__main__":
    main()

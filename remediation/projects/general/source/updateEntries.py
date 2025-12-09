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


def updateAll(l_dep_id, d_par_by_id={}, site_id=None, b_test=False,filepath_add_cat=None, filepath_add_cat_json=None, b_first=None, b_killWF=False):
    """
    update list of entries
    """
    l_success = []
    l_fail = []
    dFilepath = {}

    if filepath_add_cat:
        if not os.path.isfile(filepath_add_cat):
            logger.error('failed to find file of categories to add at %s', filepath_add_cat)
            return False
        io = IoAdapterCore()
        l_dc = io.readFile(filepath_add_cat)
        dc_to_add = l_dc[0]

    if filepath_add_cat_json:
        if not os.path.isfile(filepath_add_cat_json):
            logger.error('failed to find file of json categories to add at %s', filepath_add_cat_json)
            return False
        with open(filepath_add_cat_json) as f:
            d_cats_to_add_by_entry = json.load(f)
    else:
        d_cats_to_add_by_entry = {}

    for dep_id in l_dep_id:  # go through the entire list
        logger.info("to process %s" % dep_id)
        if b_test:
            (filepath_in, filepath_out) = getFilePath(dep_id, site_id, DATA_TEMP_DIR)
        else:
            (filepath_in, filepath_out) = getFilePath(dep_id, site_id)
        
        logger.info("input filepath: %s", filepath_in)
        logger.info("output filepath: %s", filepath_out)
        
        if d_par_by_id:
            d_par = d_par_by_id[dep_id]
            logger.info('to update %s by par ref dict %s', dep_id, d_par)
        else:
            d_par = {}
            logger.info('no reference parameters for %s', dep_id)

        if filepath_in:
            logger.info("found input file at %s", filepath_in)
        else:
            logger.warning("failed to access input file at %s" % filepath_in)
            l_fail.append(dep_id)
            continue

        op = UpdateOne() # data update
        
        if not op.read(filepath_in, size_limit=100000000):
            continue
        
        if d_par:
            if not op.replaceValueByItemIndex(d_par):  # replace
                logger.error('failed to run replacement in %s', filepath_in)
                l_fail.append(dep_id)
                continue
        
        if filepath_add_cat:
            if not op.addDataCategory(dc_to_add):
                logger.error('failed to add to %s the categories in %s', dep_id, filepath_add_cat)
                l_fail.append(dep_id)
                continue
            
        if d_cats_to_add_by_entry:
            d_cats = d_cats_to_add_by_entry[dep_id]
            for cat_name in d_cats:
                d_cat = d_cats[cat_name]
                if not op.addCat(d_cat, tf_replace=True):
                    logger.error('failed to add to %s in %s', cat_name, dep_id)
            
        if not op.writeTempCheck(temp_folder=DATA_TEMP_DIR):  # write temperary file for verification
            logger.error('failed to write temparary file for %s', dep_id)
            l_fail.append(dep_id)
            continue

        if b_killWF:
            op.killWF()  # kill WFE only on successfully updated entry
        
        if not op.write(filepath_out, b_first=b_first):  # write file to destination
            logger.error('failed to write output file %s', filepath_out)
            l_fail.append(dep_id)
            continue
        
        if not os.path.isfile(filepath_out):
            logger.error('failed to access output file %s', filepath_out)
            l_fail.append(dep_id)
            continue

        l_success.append(dep_id)
        logger.info('succeeded in generating update for %s', dep_id)
        dFilepath[dep_id] = filepath_out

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
    parser.add_argument("-p", "--par_json", dest="par_json", help="Filename of the update reference json file in data_reference_generated/, generated by scripts in source/generate_reference/")
    parser.add_argument("-a", "--add_cat", dest="add_cat", help="Filename of the data categories to be add in data_support_static/")
    parser.add_argument("-b", "--add_cat_json", dest="add_cat_json", help="Filename of the json file with individual entries' specific dictionayr to be added in data_support_static/")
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
    filename_json = args.par_json  # reference json file for update parameters
    if filename_json:
        filepath_json = os.path.join(DATA_REF_DIR, filename_json)
    else:
        filepath_json = None
    logger.info("input Json reference file from %s", filepath_json)

    filename_add_cat = args.add_cat  # category to add
    if filename_add_cat:
        filepath_add_cat = os.path.join(DATA_SUPPORT_DIR, filename_add_cat)
    else:
        filepath_add_cat = None
    logger.info("input categrory template from %s", filepath_add_cat)

    filename_add_cat_json = args.add_cat_json  # json file of categories to add
    if filename_add_cat_json:
        filepath_add_cat_json = os.path.join(DATA_SUPPORT_DIR, filename_add_cat_json)
    else:
        filepath_add_cat_json = None
    logger.info("input json of categrories by entry from %s", filepath_add_cat_json)
    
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
    
    # read reference json file into parameter dictionary with id as key
    if filepath_json:
        if not os.path.isfile(filepath_json):
            logger.error("failed to find reference json file at %s", filepath_json)
            sys.exit()
        with open(filepath_json) as file:
            d_par_by_id = json.load(file)
        logger.info("succeeded to parse parameter reference for %s entries", len(list(d_par_by_id.keys())))
    else:
        d_par_by_id = {}

    return (l_dep_id, d_par_by_id, site_id, b_test, filepath_add_cat, filepath_add_cat_json, b_first, b_killWF) 


def main():
    (l_dep_id, d_par_by_id, site_id, b_test, filepath_add_cat, filepath_add_cat_json, b_first, b_killWF) = parseInput()
    updateAll(l_dep_id, d_par_by_id, site_id, b_test, filepath_add_cat, filepath_add_cat_json, b_first)
        
    
if __name__ == "__main__":
    main()

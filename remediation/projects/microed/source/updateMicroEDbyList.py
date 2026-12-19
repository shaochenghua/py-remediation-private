# =============================================================================
# Author:  Chenghua Shao
# Date:    2026-12-12
# Updates:
# =============================================================================
# update One MicroED
# must activate OneDep env before running script, e.g.
# source /wwpdb_da/site-config/init/env.csh -h `hostname`


import os
import sys
import json
import argparse
import re
from mmcif.io.IoAdapterCore import IoAdapterCore

DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(DIR)
DATA_DIR = os.path.join(PROJECT_DIR, 'data')
DATA_TEMP_DIR = os.path.join(DATA_DIR, 'data_temp')
if not os.path.isdir(DATA_TEMP_DIR):
    os.makedirs(DATA_TEMP_DIR)

DATA_SUPPORT_DIR = os.path.join(PROJECT_DIR, 'data_support_static')
DATA_REF_DIR = os.path.join(PROJECT_DIR, 'data_reference_generated')
TEST_DIR = os.path.join(PROJECT_DIR, "tests")
TEST_DATA_DIR = os.path.join(TEST_DIR, "test_data")
LOG_DIR = os.path.join(PROJECT_DIR, 'log')
if not os.path.isdir(LOG_DIR):
    os.makedirs(LOG_DIR)

ROOT_DIR = os.path.dirname(PROJECT_DIR)
UTIL_DIR = os.path.join(ROOT_DIR, "general", "util")
GENERAL_DIR = os.path.join(ROOT_DIR, "general", "source")

sys.path.insert(0, DIR)
sys.path.insert(0, UTIL_DIR)

# from file_io.getFilePath import getFilePath  # need change if not in OneDep env
from updateMicroEDOne import updateOne
from misc.readCsv import readCsvByKey
from file_io.getFilePath import getFilePath

import logging
log_format = logging.Formatter('%(asctime)s - %(levelname)s - %(module)s - %(funcName)s:%(lineno)d - %(message)s')

c_handler = logging.StreamHandler()
c_handler.setFormatter(log_format)
# c_handler.setLevel(logging.INFO)

filename_log = os.path.basename(__file__).split('.')[0] + ".log"
filepath_log = os.path.join(LOG_DIR, filename_log)
f_handler = logging.FileHandler(filepath_log)
f_handler.setFormatter(log_format)
# f_handler.setLevel(logging.DEBUG)

logger = logging.getLogger()
logger.setLevel(logging.INFO)
logger.addHandler(f_handler)
logger.addHandler(c_handler)


def readList(filepath, col=0, sep=None, b_skip_header=False):
    if not os.path.isfile(filepath):
        logger.error("failed to find file at %s", filepath)
        sys.exit()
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
    logger.info("%s entries to be processed, 1st %s, last %s", len(l_id), l_id[0], l_id[-1])
    return l_id


def readRef(filepath):
    if not os.path.isfile(filepath):
        logger.error("failed to find file at %s", filepath)
        sys.exit()
    (l_, d_ref, l_h) = readCsvByKey(filepath, "dep_id")
    return d_ref


def updateList(l_dep_id, d_ref, site_id, b_test, b_killWF):
    """
    update list of entries
    """
    l_missing = []
    l_success = []
    l_fail = []
    dFilepath = {}
    
    for dep_id in l_dep_id:  # go through the entire list
        logger.info("to process %s" % dep_id)
        if b_test:
            (filepath_in, filepath_out) = getFilePath(dep_id, site_id, DATA_TEMP_DIR)
        else:
            (filepath_in, filepath_out) = getFilePath(dep_id, site_id)
        
        if filepath_in:
            logger.info("found input file at %s", filepath_in)
        else:
            logger.warning("missing input file at %s" % filepath_in)
            l_missing.append(dep_id)
            continue

        d_par_one = {}
        d_par_one["dep_id"] = dep_id
        # d_par_one["pdb_id"] = d_ref[dep_id]["pdb_id"] 
        d_par_one["fp_in"] = filepath_in
        d_par_one["fp_out"] = filepath_out
        d_par_one["ref_cif"] = os.path.join(DATA_SUPPORT_DIR, "empty-data-categories.cif")
        d_par_one["b_killWF"] = b_killWF
        d_par_one["b_first"] = False
        d_par_one["mapping"] = os.path.join(DATA_SUPPORT_DIR, "mapping_items_em_ed")
        d_par_one["d_ed_type"] = {"aggregation_state": d_ref[dep_id]["aggregation_state"],
                                  "serial": d_ref[dep_id]["serial"]}

        try:
            if updateOne(d_par_one):
                l_success.append(dep_id)
                logger.info('succeeded in generating update for %s', dep_id)
                dFilepath[dep_id] = filepath_out
            else:
                logger.error("failed to update input file at %s" % filepath_in)
                l_fail.append(dep_id)
        except Exception:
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

    filepath_missing = os.path.join(DATA_DIR, "missing.list")
    with open(filepath_missing, 'w') as file_missing:
        for dep_id in l_missing:
            file_missing.write(dep_id)
            file_missing.write('\n')
            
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
    parser.add_argument("-s", "--site_id", dest="site_id", default=None, help="Do not need to provide if you run the script on a OneDep server that have access to the intended files. Only use this option to grab files not on the server where you run the script. Site_id must be in OneDep site config, e.g. WWPDB_DEPLOY_PRODUCTION_RU,  WWPDB_DEPLOY_LEGACY_RU, WWPDB_DEPLOY_DEPGRP1_RU, WWPDB_DEPLOY_TEST_RU")
    parser.add_argument("-t", "--test", action="store_true", default=False, help="Write to test folder data/data_temp instead of the archive, for testing")
    parser.add_argument("-k", "--killWF", action="store_true", default=False, help="kill Work Flow Engine if WF is run on any entry")
    parser.add_argument("-l", "--id_list", dest="id_list", default=os.path.join(DATA_SUPPORT_DIR, "id.list"), help="Path for file with deposition id list to be updated")
    parser.add_argument("-r", "--reference", dest="reference", default=os.path.join(DATA_SUPPORT_DIR, "EC-type-manual-correction.tsv"), help="Path of the support file")

    args = parser.parse_args()
    site_id = args.site_id
    b_test = args.test
    b_killWF = args.killWF
    fp_list = args.id_list
    fp_ref = args.reference

    return (fp_list, fp_ref, site_id, b_test, b_killWF) 


def main():
    (fp_list, fp_ref, site_id, b_test, b_killWF) = parseInput()

    l_dep_id = readList(fp_list)
    d_ref = readRef(fp_ref)
    logger.info(d_ref)
    
    updateList(l_dep_id, d_ref, site_id, b_test, b_killWF)

    
if __name__ == "__main__":
    main()

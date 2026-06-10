import os
import sys
import json

DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(os.path.dirname(DIR))
UTIL_DIR = os.path.join(ROOT_DIR, 'util')
DATA_DIR = os.path.join(ROOT_DIR, 'data')
DATA_SUPPORT_DIR = os.path.join(DATA_DIR, 'data_support')
DATA_REF_DIR = os.path.join(DATA_DIR, 'data_reference')
if not os.path.isdir(DATA_REF_DIR):
    os.makedirs(DATA_REF_DIR)

LOG_DIR = os.path.join(ROOT_DIR, 'log')
if not os.path.isdir(LOG_DIR):
    os.makedirs(LOG_DIR)

sys.path.insert(0, UTIL_DIR)
sys.path.insert(0, DATA_SUPPORT_DIR)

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

def main():
    from dict_for_ref_gen import d_par
    
    filename_list = "dep_id.list"
    filename_json = "update_reference_by_dep_id.json"
    
    filepath_list = os.path.join(DATA_SUPPORT_DIR, filename_list)
    if os.path.isfile(filepath_list):
        logger.info('To read deposition ids from %s', filepath_list)
    else:
        logger.error('Failed to find deposition id list file at %s', filepath_list)
        sys.exit()
        
    filepath_json = os.path.join(DATA_REF_DIR, filename_json)
    
    with open(filepath_list) as file:
        l_id = file.read().splitlines()
    if l_id:
        logger.info('Read %s ids starting %s and ending %s', len(l_id), l_id[0], l_id[-1])
    else:
        logger.error('Failed to read ids from %s', filepath_list)
        sys.exit()
    
    d_par_by_id = {}
    for id in l_id:
        d_par_by_id[id] = d_par
    
    with open(filepath_json, 'w') as file:
        json.dump(d_par_by_id, file, indent=2)
        logger.info('Wrote reference file into %s', filepath_json)


if __name__ == "__main__":
    main()

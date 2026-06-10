import os
import sys

DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(DIR)
DATA_DIR = os.path.join(PROJECT_DIR, 'data')
DATA_TEMP_DIR = os.path.join(DATA_DIR, 'data_temp')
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
sys.path.insert(0, GENERAL_DIR)

from file_io.getFilePath import getFilePath
from updateEntriesSpecial import *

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
    folder = DATA_DIR
    l_special = ["updatePhenix"]
    (l_dep_id, site_id, b_test, b_killWF) = parseInput(folder)
    updateAll(l_dep_id, site_id, b_test, l_special, folder, b_killWF)
        
    
if __name__ == "__main__":
    main()

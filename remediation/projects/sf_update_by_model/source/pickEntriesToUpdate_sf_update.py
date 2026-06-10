import os
import sys
import argparse

DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(DIR)
DATA_DIR = os.path.join(PROJECT_DIR, 'data')
DATA_TEMP_DIR = os.path.join(DATA_DIR, 'data_temp')
if not os.path.isdir(DATA_TEMP_DIR):
    os.makedirs(DATA_TEMP_DIR)
DATA_SUPPORT_DIR = os.path.join(PROJECT_DIR, 'data_support_static')
ROOT_DIR = os.path.dirname(PROJECT_DIR)
UTIL_DIR = os.path.join(ROOT_DIR, "general", "util")
GENERAL_DIR = os.path.join(ROOT_DIR, "general", "source")
sys.path.insert(0, DIR)
sys.path.insert(0, UTIL_DIR)
sys.path.insert(0, GENERAL_DIR)

try:
    from database.commonQuery import Query
except ModuleNotFoundError:
    print("Warning!!! OneDep DB not connected, run local process")

from pickEntries import inputArg, readId, queryId, processId

    
def main():
    (N, site, b_check) = inputArg()
    l_id = readId(site, folder=DATA_SUPPORT_DIR)
    if b_check:
        l_id = queryId(l_id)
    processId(N, l_id, folder=DATA_DIR)


if __name__ == "__main__":
    main()


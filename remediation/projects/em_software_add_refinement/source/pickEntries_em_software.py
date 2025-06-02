import os
import sys
import argparse

DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(DIR)
DATA_DIR = os.path.join(PROJECT_DIR, 'data')
DATA_TEMP_DIR = os.path.join(DATA_DIR, 'data_temp')
if not os.path.isdir(DATA_TEMP_DIR):
    os.makedirs(DATA_TEMP_DIR)

ROOT_DIR = os.path.dirname(PROJECT_DIR)
UTIL_DIR = os.path.join(ROOT_DIR, "general", "util")
GENERAL_DIR = os.path.join(ROOT_DIR, "general", "source")

sys.path.insert(0, DIR)
sys.path.insert(0, UTIL_DIR)
sys.path.insert(0, GENERAL_DIR)

from database.commonQuery import Query
from pickEntries import processId

def inputArg():
    parser = argparse.ArgumentParser(description="""
    Pick specified number of entries for review/update in the next step. 
    Record the newly picked IDs in data/to_process.list, and append the IDs to data/picked_all.list. 
    """)

    parser.add_argument("num_entry", metavar='N', type=int, help="number of entries to be processed")
    parser.add_argument("-s", "--status", required=True, dest="status", help="select one from released/hold")
                        
    args = parser.parse_args()
    N = args.num_entry  # number of entries to update and re-release
    status = args.status

    if status not in ("released", "hold"):
        print("wront method input, stop")
        sys.exit()
        
    return (N, status)

def queryId(status, exp_method):
    Q = Query()
    
    l_id_pending = Q.getListPostRelPending(return_id="dep_set_id")
    print("find %s post-release pending update entries in DB" % str(len(l_id_pending)))
    
    l_id_unlock = Q.getListUnlock(return_id="dep_set_id")
    print("find %s unlocked entries in DB" % str(len(l_id_unlock)))
    
    if status == "released":
        l_id_rel = Q.getListRel("da_internal", return_id="structure_id", method=exp_method)
        print("find %s released entries in DB" % str(len(l_id_rel)))
        l_id = list(set(l_id_rel) - set(l_id_pending) - set(l_id_unlock))
    elif status == "hold":
        l_id_hold = Q.getListHold("da_internal", return_id="structure_id", method=exp_method)
        print("find %s hold entries in DB" % str(len(l_id_hold)))
        l_id = list(set(l_id_hold) - set(l_id_unlock))
    else:
        print("wrong status, stop")
        sys.exit()

    return l_id


def main():
    (N, status) = inputArg()
    l_id = queryId(status=status, exp_method="ELECTRON MICROSCOPY")
    processId(N, l_id, folder=DATA_DIR)


if __name__ == "__main__":
    main()

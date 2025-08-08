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

sys.path.insert(0, DIR)
sys.path.insert(0, UTIL_DIR)

try:
    from database.commonQuery import Query
except ModuleNotFoundError:
    print("Warning!!! OneDep DB not connected, run local process")


def inputArg():
    parser = argparse.ArgumentParser(description="""
    Pick specified number of entries for review/update in the next step. 
    Record the newly picked IDs in data/to_process.list, and append the IDs to data/picked_all.list. 
    """)
    parser.add_argument("num_entry", metavar='N', type=int, help="number of entries to be processed")
    parser.add_argument("-s", "--site", dest="site", help="select one from PDBE/PDBC/PDBJ-OneDep/PDBJ-Legacy/RCSB-OneDep/RCSB-GroupDep/RCSB-Legacy/")
    parser.add_argument("-l", "--list", dest="list", help="filepath of input id list")
    parser.add_argument("-c", "--checkDB", action="store_true", help="option to check database to skip entries not in REL status, unlocked, or pending post-release re-upload process")
                        
    args = parser.parse_args()
    N = args.num_entry  # number of entries to update and re-release
    site = args.site
    b_check = args.checkDB
    
    return (N, site, b_check)

def readId(site, folder=DATA_SUPPORT_DIR):
    filename_list = site + ".list"
    filepath_list = os.path.join(folder, filename_list)
    if os.path.isfile(filepath_list):
        with open(filepath_list) as f:
            l_id = f.read().splitlines()
    else:
        print("Wrong site. Please re-run and choose proper site. Use -h option for help")
        
        sys.exit()

    return list(set(l_id))

def queryId(l_id):
    Q = Query()
    
    l_id_rel = Q.getListRel("da_internal", return_id="structure_id")
    print("find %s released entries in DB" % str(len(l_id_rel)))
    
    l_id_pending = Q.getListPostRelPending(return_id="dep_set_id")
    print("find %s post-release pending update entries in DB" % str(len(l_id_pending)))
    
    l_id_unlock = Q.getListUnlock(return_id="dep_set_id")
    print("find %s unlocked entries in DB" % str(len(l_id_unlock)))

    l_id_filtered = []
    for id in l_id:
        if l_id_rel and (id not in l_id_rel):
            print("warning! %s is not in REL status, skip it" % id)
            continue

        if l_id_pending and (id in l_id_pending):
            print("warning! %s is pending post-release update, skip it" % id)
            continue

        if l_id_unlock and (id in l_id_unlock):
            print("warning! %s is unlocked, skip it" % id)
            continue
        
        l_id_filtered.append(id)

    return l_id_filtered

def processId(N, l_id, folder=DATA_DIR):
    print(folder)
    # read existing id picked
    filename_picked_all = "picked_all.list"
    filepath_picked_all = os.path.join(folder, filename_picked_all) 
    if os.path.isfile(filepath_picked_all):
        with open(filepath_picked_all) as f:
            l_picked_all = f.read().splitlines()
    else:
        l_picked_all = []

    # pick N
    n_count = 0
    l_picked = []
    for id in l_id:  # scan through the entire list, update N structues that haven't been updated.
        if id in l_picked_all:  # exclude already picked
            continue
        
        l_picked.append(id)
        n_count += 1 
        if n_count >= N:  # exit loop to update
            break

    # write N to data/to_process.list
    filename_to_process = "to_process.list"
    filepath_to_process = os.path.join(folder, filename_to_process)
    with open(filepath_to_process, 'w') as f:
        for id in l_picked:
            f.write(id)
            f.write('\n')

    # append N to data/processed_all.list
    l_picked_all.extend(l_picked)
    l_picked_all = list(set(l_picked_all))
    with open(filepath_picked_all, 'w') as f:
        for id in l_picked_all:
            f.write(id)
            f.write('\n')

    print("write %s entries to data/to_process.list" % len(l_picked))
    print("write %s entries to data/picked_all.list" % len(l_picked_all))
    if len(l_picked) == 0:
        print("\n!!! no more entries to be processed")


def main():
    (N, site, b_check) = inputArg()
    l_id = readId(site)
    if b_check:
        l_id = queryId(l_id)
    processId(N, l_id)


if __name__ == "__main__":
    main()

import os
import sys
import json

DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(DIR)
UTIL_DIR = os.path.join(ROOT_DIR, 'util')
DATA_SUPPORT_DIR = os.path.join(ROOT_DIR, 'data_support')
DATA_REF_DIR = os.path.join(ROOT_DIR, 'data_ref')
if not os.path.isdir(DATA_REF_DIR):
    os.mkdir(DATA_REF_DIR)

sys.path.insert(0, UTIL_DIR)
from readCsv import readCsvByKey


def main():
    filename_table = "Ren_map_resolution_group2.csv"
    filename_json = "parameters_Ren_group2.json"
    filename_list = "id.list"
    
    filepath_table = os.path.join(DATA_SUPPORT_DIR, filename_table)
    filepath_json = os.path.join(DATA_REF_DIR, filename_json)
    filepath_list = os.path.join(DATA_SUPPORT_DIR, filename_list)
    
    l_item = ["_em_3d_reconstruction.resolution", "_em_3d_reconstruction.resolution_method"]

    (l_, d_, l_h) = readCsvByKey(filepath_table, key_col="dep_id", sep=' ')
    
    d_par_by_id = {}
    for id in l_:
        d_par = {}
        for item in l_item:
            d_par[item] = d_[id][item]
        d_par_by_id[id] = d_par
    
    with open(filepath_json, 'w') as file:
        json.dump(d_par_by_id, file, indent=2)

    with open(filepath_list, 'w') as file:
        for id in l_:
            file.write(id)
            file.write("\n")

            
if __name__ == "__main__":
    main()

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
from DB_onedep import DBconnect


def convertPdbToDepId(l_pdb_id):
    db = DBconnect('da_internal_combine')

    query = """select structure_id, pdb_id
    from rcsb_status
    where pdb_id in %s
    """ % str(tuple(l_pdb_id))

    d_dep_by_pdb = {}
    rows = db.run(query)
    for row in rows:
        (dep_id, pdb_id) = row
        d_dep_by_pdb[pdb_id] = dep_id

    db.close()
    
    return d_dep_by_pdb

def convertDictId(d_par_by_pdb_id):
    l_pdb_id = list(d_par_by_pdb_id.keys())
    d_dep_by_pdb = convertPdbToDepId(l_pdb_id)
    
    d_par_by_dep_id = {}
    for pdb_id, value in d_par_by_pdb_id.items():
        dep_id = d_dep_by_pdb[pdb_id]
        d_par_by_dep_id[dep_id] = value

    return d_par_by_dep_id

def main():
    filename_input = "G_1002226_G_1002229_title.list"
    filename_json = "parameters_G_1002226_G_1002229.json"
    filename_list = "G_1002226_G_1002229_id.list"
    
    filepath_input = os.path.join(DATA_SUPPORT_DIR, filename_input)
    filepath_json = os.path.join(DATA_REF_DIR, filename_json)
    filepath_list = os.path.join(DATA_SUPPORT_DIR, filename_list)
    
    
    d_par_by_pdb_id = {}

    with open(filepath_input) as file:
        for line in file:
            l_line = line.split(':')
            pdb_id = l_line[0].strip().upper()
            title = l_line[1].strip()

            d_par = {}
            d_par["_struct.title"] = title
            
            d_par_by_pdb_id[pdb_id] = d_par

    d_par_by_id = convertDictId(d_par_by_pdb_id)
    
    with open(filepath_json, 'w') as file:
        json.dump(d_par_by_id, file, indent=2)

    with open(filepath_list, 'w') as file:
        for id in d_par_by_id:
            file.write(id)
            file.write("\n")

            
if __name__ == "__main__":
    main()

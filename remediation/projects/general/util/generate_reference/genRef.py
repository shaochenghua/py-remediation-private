import os
import sys
import json
import argparse
from mmcif.io.IoAdapterCore import IoAdapterCore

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
from readCsv import readCsvByKey
from DB_onedep import DBconnect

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


class GenRef:
    def __init__(self):
        # input parser construction
        parser = argparse.ArgumentParser(description="use support file to generate reference file")
        parser.add_argument("-i", "--input", dest="input", required=True, help="filepath of the input parameter file")
        parser.add_argument("-t", "--inputtype", dest="inputtype", help="type of the input parameter type, must be category/table")
        parser.add_argument("-l", "--list", dest="list", help="filepath of the input id list file, used only with category data input")
        parser.add_argument("-d", "--idtype", dest="idtype", default="dep", help="id type, must be pdb/dep/emdb")
        parser.add_argument("-o", "--output", dest="output", default=os.path.join(DATA_REF_DIR, "update_reference_by_dep_id.json"), help="filepath of the output json reference file")
        parser.add_argument("-s", "--idlist", dest="idlist", default=os.path.join(DATA_REF_DIR, "dep_id.list"), help="filepath of the output dep_id list file")

        # parse input parameters:
        args = parser.parse_args()
        self.filepath_par = args.input
        self.type_par = args.inputtype
        self.type_id = args.idtype
        self.filepath_list = args.list
        self.filepath_json = args.output
        self.filepath_idlist = args.idlist
        if self.type_id != "dep":
            self.db = DBconnect("da_internal_combine")

    def generate(self):
        if self.type_par == "category":
            self.genRefByCat()
        elif self.type_par == "table":
            self.genRefByTable()
        self.writeRefJson()
        self.writeIdList()
        self.clean()

    def convertId(self, id):
        if self.type_id == "dep":
            return id
        elif self.type_id == "pdb":
            query = """select structure_id, pdb_id 
            from rcsb_status 
            where pdb_id = '%s'
            """ % id
            rows = self.db.run(query)
        elif self.type_id == "emdb":
            query = """select structure_id 
            from database_2 
            where database_id='EMDB' 
            and database_code='%s'
            """ % id
        else:
            return None

        if rows:
            return rows[0][0]
        else:
            return None

    def genRefByCat(self):
        if os.path.isfile(self.filepath_par):
            logger.info('to read id and parameters from %s', self.filepath_par)
        else:
            logger.error('failed to parameter input file at %s', self.filepath_par)
            sys.exit()
        
        if os.path.isfile(self.filepath_list):
            logger.info('to read deposition ids from %s', self.filepath_list)
        else:
            logger.error('failed to find deposition id list file at %s, STOP', self.filepath_list)
            sys.exit()
            
        with open(self.filepath_list) as file:
            l_id = file.read().splitlines()
            if l_id:
                logger.info('Read %s ids starting %s and ending %s', len(l_id), l_id[0], l_id[-1])
            else:
                logger.error('Failed to read ids from %s', filepath_list)
                sys.exit()

        d_one = {}
        io = IoAdapterCore()
        l_dc = io.readFile(self.filepath_par)
        for dc in l_dc:
            if dc.getName() == 'replace':
                for cat_name in dc.getObjNameList():
                    cat = dc.getObj(cat_name)
                    for item in cat.getItemNameList():
                        d_one[item] = {}
                        attr = item.split('.')[-1]
                    for i in range(cat.getRowCount()):
                        d_one[item][i] = cat.getValue(attr, i)

        self.d_par_by_id = {}
        for id in l_id:
            self.d_par_by_id[id] = d_one

    def genRefByTable(self):
        if os.path.isfile(self.filepath_par):
            logger.info('to read id and parameters from %s', self.filepath_par)
        else:
            logger.error('failed to parameter input file at %s', self.filepath_par)
            sys.exit()
        (l_id, d_id, l_h) = readCsvByKey(self.filepath_par, 'id')
        if not l_id:
            logger.error('failed to read any id from %s, STOP', self.type_id, self.filepath_par)
            sys.exit()
        logger.info('read %s %s ids, start at %s and end at %s', len(l_id), self.type_id, l_id[0], l_id[-1])

        self.d_par_by_id = {}
        for id in l_id:
            dep_id = self.convertId(id)
            if not dep_id:
                logger.error('id %s does not correspond valide dep_id', id)
                continue
            index = d_id[id]['index']
            l_item = l_h[2:]

            d_one = {}
            for item in l_item:
                d_one[item] = {}
                d_one[item][index] = d_id[id][item]

            self.d_par_by_id[dep_id] = d_one

    def writeRefJson(self):
        with open(self.filepath_json, 'w') as file:
            json.dump(self.d_par_by_id, file, indent=2)
            logger.info('Wrote reference file into %s', self.filepath_json)

    def writeIdList(self):
        with open(self.filepath_idlist, 'w') as file:
            for id in self.d_par_by_id:
                file.write(id)
                file.write('\n')
            logger.info('Wrote processed id list into %s', self.filepath_idlist)
            
    def clean(self):
        if self.type_id != "dep":
            self.db.close()

                
def main():
    genref = GenRef()
    genref.generate() 

    
if __name__ == "__main__":
    main()

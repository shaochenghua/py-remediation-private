import argparse
import importlib
import json
import logging
import os
import sys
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
sys.path.insert(0, DATA_SUPPORT_DIR)

from misc.readCsv import readCsvByKey
from database.DB_onedep import DBconnect

log_format = logging.Formatter('%(asctime)s - %(levelname)s - %(module)s - %(funcName)s:%(lineno)d - %(message)s')

c_handler = logging.StreamHandler()
c_handler.setLevel(logging.INFO)
c_handler.setFormatter(log_format)

filename_log = os.path.basename(__file__).split('.')[0] + ".log"
filepath_log = os.path.join(LOG_DIR, filename_log)
f_handler = logging.FileHandler(filepath_log)
f_handler.setLevel(logging.DEBUG)
f_handler.setFormatter(log_format)

logger = logging.getLogger()
logger.setLevel(logging.INFO)
logger.addHandler(f_handler)
logger.addHandler(c_handler)


class GenRef:
    def __init__(self):
        # input parser construction
        parser = argparse.ArgumentParser(description="use input parameter file to generate reference file")
        parser.add_argument("-i", "--input", dest="input_file", required=True, help="input parameter filename in the data_support_static folder")
        parser.add_argument("-t", "--inputtype", dest="input_type", required=True, help="type of the input parameter type")
        parser.add_argument("-l", "--list", dest="input_list", help="input id list filename in the data_support_static folder, used only with general input parameter")
        parser.add_argument("-d", "--idtype", dest="id_type", default="dep", help="id type, must be pdb/dep/emdb")

        # parse input parameters:
        args = parser.parse_args()
        
        self.input_file = os.path.join(DATA_SUPPORT_DIR, args.input_file)
        if not os.path.isfile(self.input_file):
            logger.error('failed to find input parameter file at %s', self.input_file)
            sys.exit()
 
        self.input_type = args.input_type
        self.id_type = args.id_type

        if args.input_list:
            self.input_list = os.path.join(DATA_SUPPORT_DIR, args.input_list)
        else:
            self.input_list = None
        
        self.output_file = os.path.join(DATA_REF_DIR, "reference.json")
        self.output_list = os.path.join(DATA_REF_DIR, "id.list")

        # start DB connection to convert id
        if self.id_type != "dep":
            self.db = DBconnect("da_internal_combine")

    def generate(self):
        if self.input_type == "cif-category":
            self.genRefByCat()
        elif self.input_type == "tsv":
            self.genRefByTable()
        elif self.input_type == "python-dict":
            self.genRefByDict()
        self.writeRefJson()
        self.writeIdList()
        self.clean()

    def convertId(self, id):
        if self.id_type == "dep":
            return id
        elif self.id_type == "pdb":
            query = """select structure_id, pdb_id 
            from rcsb_status 
            where pdb_id = '%s'
            """ % id
            rows = self.db.run(query)
        elif self.id_type == "emdb":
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
        if not os.path.isfile(self.input_list):
            logger.error('failed to find deposition id list file at %s, STOP', self.input_list)
            sys.exit()
            
        with open(self.input_list) as file:
            l_id = file.read().splitlines()
            if l_id:
                logger.info('Read %s ids starting %s and ending %s', len(l_id), l_id[0], l_id[-1])
            else:
                logger.error('Failed to read ids from %s', input_file)
                sys.exit()

        d_one = {}
        io = IoAdapterCore()
        l_dc = io.readFile(self.input_file)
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
        (l_id, d_id, l_h) = readCsvByKey(self.input_file, 'id')
        if not l_id:
            logger.error('failed to read any id from %s, STOP', self.input_file)
            sys.exit()
        logger.info('read %s %s ids, start at %s and end at %s', len(l_id), self.id_type, l_id[0], l_id[-1])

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

    def genRefByDict(self):
        dict_module = importlib.import_module(os.path.basename(self.input_file).split('.')[0])
        d_par = dict_module.d_par

        if (not self.input_list) or (not os.path.isfile(self.input_list)):
            logger.error('failed to read any id from %s, STOP', self.input_list)
            sys.exit()
            
        with open(self.input_list) as file:
            l_id = file.read().splitlines()

        self.d_par_by_id = {}
        for id in l_id:
            self.d_par_by_id[id] = d_par        

    def writeRefJson(self):
        with open(self.output_file, 'w') as file:
            json.dump(self.d_par_by_id, file, indent=2)
            logger.info('Wrote reference file into %s', self.output_file)

    def writeIdList(self):
        with open(self.output_list, 'w') as file:
            for id in self.d_par_by_id:
                file.write(id)
                file.write('\n')
            logger.info('Wrote processed id list into %s', self.output_list)
            
    def clean(self):
        if self.id_type != "dep":
            self.db.close()

                
def main():
    genref = GenRef()
    genref.generate()
    genref.clean()

    
if __name__ == "__main__":
    main()

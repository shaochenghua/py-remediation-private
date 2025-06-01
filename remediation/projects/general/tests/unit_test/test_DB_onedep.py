"""
Unit test for DB_onedep.py
"""

import unittest
import os
import sys
from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId

DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(os.path.dirname(DIR))
SRC_DIR = os.path.join(ROOT_DIR, 'source')
UTIL_DIR = os.path.join(SRC_DIR, 'util')
sys.path.append(UTIL_DIR)
from DB_onedep import DBconnect

class testDB(unittest.TestCase):
    def setUp(self):
        self.site_id = getSiteId()

    def tearDown(self):
        pass

    # def test_da_internal_combine(self):
    #     db_name = "da_internal_combine"
    #     db = DBconnect(db_name, self.site_id)
    #     query = """select count(*)
    #     from rcsb_status
    #     where pdb_id <> ""
    #     and status_code = "REL"
    #     """
    #     rows = db.run(query)
    #     db.close()
    #     print("test %s, number of released PDB entries %s" % (db_name, str(rows[0][0])))
    #     self.assertTrue(rows)

    # def test_cleanv1(self):
    #     db_name = "cleanv1"
    #     db = DBconnect(db_name, self.site_id)
    #     query = """select count(*)
    #     from pdb_entry
    #     where pdb_id <> ""
    #     and status_code = "REL"
    #     """
    #     rows = db.run(query)
    #     db.close()
    #     print("test %s, number of released PDB entries %s" % (db_name, str(rows[0][0])))
    #     self.assertTrue(rows)
        
    # def test_compv1(self):
    #     db_name = "compv1"
    #     db = DBconnect(db_name, self.site_id)
    #     query = """select count(*)
    #     from chem_comp
    #     """
    #     rows = db.run(query)
    #     db.close()
    #     print("test %s, number of ligands %s" % (db_name, str(rows[0][0])))
    #     self.assertTrue(rows)
        
    def test_da_internal(self):
        db_name = "da_internal"
        db = DBconnect(db_name, self.site_id)
        query = """select count(*)
        from rcsb_status
        where pdb_id <> ""
        and status_code = "REL"
        """
        rows = db.run(query)
        db.close()
        print("test %s, number of released PDB entries %s" % (db_name, str(rows[0][0])))
        self.assertTrue(rows)

    def test_status(self):
        db_name = "status"
        db = DBconnect(db_name, self.site_id)
        query = """select count(*)
        from deposition
        """
        rows = db.run(query)
        db.close()
        print("test %s, number of deposition %s" % (db_name, str(rows[0][0])))
        self.assertTrue(rows)
    
    # def test_depui_django(self):
    #     db_name = "depui_django"
    #     db = DBconnect(db_name, self.site_id)
    #     query = """select count(*)
    #     from depui_deposition
    #     """
    #     rows = db.run(query)
    #     db.close()
    #     print("test %s, number of depui_deposition %s" % (db_name, str(rows[0][0])))
    #     self.assertTrue(rows)

        
if __name__ == "__main__":
    unittest.main()

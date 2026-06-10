"""
Unit test for DB_onedep.py
"""

import unittest
import os
import sys
from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId

DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(DIR)))
UTIL_DIR = os.path.join(ROOT_DIR, "general", "util")
print(UTIL_DIR)

sys.path.insert(0, DIR)
sys.path.insert(0, UTIL_DIR)

from database.DB_onedep import DBconnect

class testDB(unittest.TestCase):
    def setUp(self):
        self.site_id = getSiteId()

    def tearDown(self):
        pass
       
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

    def test_da_internal_alternate(self):
        db_name = "da_internal"
        db = DBconnect(db_name, self.site_id, b_alternate=True)
        query = """select count(*)
        from rcsb_status
        where pdb_id <> ""
        and status_code = "REL"
        """
        rows = db.run(query)
        db.close()
        print("test %s, number of released PDB entries %s" % (db_name, str(rows[0][0])))
        self.assertTrue(rows)

    def test_status_alternate(self):
        db_name = "status"
        db = DBconnect(db_name, self.site_id, b_alternate=True)
        query = """select count(*)
        from deposition
        """
        rows = db.run(query)
        db.close()
        print("test %s, number of deposition %s" % (db_name, str(rows[0][0])))
        self.assertTrue(rows)

        
if __name__ == "__main__":
    unittest.main()

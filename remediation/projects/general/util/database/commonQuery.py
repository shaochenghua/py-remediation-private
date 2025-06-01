import os
import sys
import logging

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)
from DB_onedep import DBconnect

logger = logging.getLogger(__name__)


class Query(object):
    def __init__(self):
        self.d_table = {'da_internal_combine': 'rcsb_status',
                        'da_internal': 'rcsb_status',
                        'cleanv1': 'pdb_entry',
                        'status': 'deposition',
                        }
        self.d_dep_id = {'da_internal_combine': 'structure_id',
                         'da_internal': 'structure_id',
                         'cleanv1': 'structure_id',
                         'status': 'dep_site_id',
                        }

    def __get_list(self, rows, index_of_id=0):
        l_ = []
        for row in rows:
            id = row[index_of_id]
            l_.append(id)
        return l_

    def getListHold(self, db_name="da_internal", return_id = "pdb_id", method="ALL", site_id=None):
        if method == "ALL":
            query = """select distinct %s 
            from %s 
            where status_code in ("PROC", "AUTH", "HPUB", "HOLD", "AUCO", "REPL", "WAIT", "REFI", "POLC") 
            and (pdb_id IS NOT NULL and pdb_id <> "")
            """ % (return_id, self.d_table[db_name])
        else:
            query = """select distinct %s 
            from %s 
            where status_code in ("PROC", "AUTH", "HPUB", "HOLD", "AUCO", "REPL", "WAIT", "REFI", "POLC") 
            and (pdb_id IS NOT NULL and pdb_id <> "")
            and exp_method = "%s"
            """ % (return_id, self.d_table[db_name], method)
         
        try:
            db = DBconnect(db_name, site_id=site_id)
            rows = db.run(query)
        except UnboundLocalError:
            logger.error("Cannot connect to DB %s at site %s" % (db_name, site_id))
            return []
        
        l_id = self.__get_list(rows)
        logger.debug("get list of released ids successfully")
        db.close()
        return l_id
        
    def getListRel(self, db_name="da_internal", return_id = "pdb_id", method="ALL", site_id=None):
        if method == "ALL":
            query = """select distinct %s 
            from %s 
            where status_code = "REL"
            and (pdb_id IS NOT NULL and pdb_id <> "")
            """ % (return_id, self.d_table[db_name])
        else:
            query = """select distinct %s 
            from %s 
            where status_code = "REL"
            and (pdb_id IS NOT NULL and pdb_id <> "")
            and exp_method = "%s"
            """ % (return_id, self.d_table[db_name], method)
        
        try:
            db = DBconnect(db_name, site_id=site_id)
            rows = db.run(query)
        except UnboundLocalError:
            logger.error("Cannot connect to DB %s at site %s" % (db_name, site_id))
            return []
        
        l_id = self.__get_list(rows)
        logger.debug("get list of released ids successfully")
        db.close()
        return l_id

    def getListPostRelPending(self, db_name="status", return_id = "pdb_id", site_id=None):
        try:
            db = DBconnect(db_name, site_id=site_id)
            query = """select distinct %s 
            from %s 
            where post_rel_status IS NOT NULL
            and status_code = "REL" 
            """ % (return_id, self.d_table[db_name])
            rows = db.run(query)
        except UnboundLocalError:
            logger.error("Cannot connect to DB %s at site %s" % (db_name, site_id))
            return []

        l_id = self.__get_list(rows)
        logger.debug("get list of post rel pending ids successfully")
        db.close()
        return l_id
    
    def getListUnlock(self, db_name="status", return_id = "pdb_id", site_id=None):
        try:
            db = DBconnect(db_name, site_id=site_id)
            query = """select distinct %s 
            from %s 
            where locking = "WFM"
            """ % (return_id, self.d_table[db_name])
            rows = db.run(query)
        except UnboundLocalError:
            logger.error("Cannot connect to DB %s at site %s" % (db_name, site_id))
            return []

        l_id = self.__get_list(rows)
        logger.debug("get list of post rel pending ids successfully")
        db.close()
        return l_id
    
def main():
    db_name = "da_internal_combine"
    Q = Query()
    l_id_rel = Q.getListRel(db_name)
    print(len(l_id_rel))


if __name__ == "__main__":
    main()

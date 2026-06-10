import os
import sys

from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId
from wwpdb.utils.db.MyDbUtil import MyDbQuery
from wwpdb.utils.db.MyConnectionBase import MyConnectionBase
from wwpdb.utils.db.MyDbUtil import MyDbConnect

import logging
logger = logging.getLogger(__name__)

class DBconnect(MyConnectionBase):
    def __init__(self, db_name, site_id=None, b_alternate=False):
        if not site_id:
            site_id = getSiteId()

        super().__init__(siteId=site_id)
        
        d_mapping = {}
        d_mapping["da_internal_combine"] = "DA_INTERNAL_COMBINE"
        d_mapping["da_internal"] = "DA_INTERNAL"
        d_mapping["status"] = "STATUS"
        d_mapping["prd"] = "PRD"
        d_mapping["ccd"] = "CC"

        if db_name in d_mapping:
            db = d_mapping[db_name]
        else:
            logger.error("DB name %s is not recognized", db_name)
            sys.exit("wrong DB name")

        if b_alternate:
            try:
                logger.info("Try connect to %s by alternate setting", db_name)
                db_connection = self.connectAlternate(site_id, db_name)
                self.db_query = MyDbQuery(db_connection)
                logger.info("successfully connected to %s through alternate setting", db_name)
            except Exception as e:
                logger.error("Failed to connect to %s  with alternate setting, error %s", db_name, e)
                sys.exit("fail DB connection")
        else:
            try:
                logger.info("Try connect to database %s through MyConnectionBase default")
                self.setResource(resourceName=db)
                self.openConnection()
                self.db_query = MyDbQuery(self.getConnection())
                logger.info("successfully connected to %s through MyConnectionBase default", db_name)
            except Exception as e:
                logger.error("Cannot connect to database %s through MyConnectionBase default with error %s", db_name, e)
                try:
                    logger.info("Try connect to %s by alternate setting", db_name)
                    db_connection = self.connectAlternate(site_id, db_name)
                    self.db_query = MyDbQuery(db_connection)
                except Exception as e:
                    logger.error("Failed to connect to %s  with alternate setting, error %s", db_name, e)
                    sys.exit("failed DB connection")

    def connectAlternate(self, site_id, db):
        d_ = self.__readConfig(site_id)
        db_instance = MyDbConnect(dbServer="mysql",
                                  dbHost=d_[db]['host'],
                                  dbName=db,
                                  dbUser=d_[db]['user'],
                                  dbPw=d_[db]['passwd'],
                                  dbPort=d_[db]['port'])
                        
        logger.info("Try connect to %s at port %s", db, d_[db]['port'])
                        
        db_connection = db_instance.connect()
        return db_connection

    def __readConfig(self, site_id):
        config = ConfigInfo(site_id)
        d_ = {}

        l_db_name1=['cleanv1', 'da_internal_combine', 'compv1']
        # the above three are at the same host1 at RCSB
        host1=config.get('SITE_DA_INTERNAL_COMBINE_DB_HOST_NAME')
        user1=config.get('SITE_INSTANCE_DB_USER_NAME')
        passwd1=config.get('SITE_INSTANCE_DB_PASSWORD')
        dbport=config.get('SITE_DA_INTERNAL_COMBINE_DB_PORT_NUMBER')
        for db in l_db_name1:
            d_[db] = {}
            d_[db]['host'] = host1
            d_[db]['user'] = user1
            d_[db]['passwd'] = passwd1
            d_[db]['port'] = dbport
            
        l_db_name2=['status', 'da_internal', 'depui_django']
        # the above three are at the same host2 at RCSB
        host2=config.get('SITE_DB_HOST_NAME')
        user2=config.get('SITE_DB_USER_NAME')
        passwd2=config.get('SITE_DB_PASSWORD')
        dbport2=config.get('SITE_DB_PORT_NUMBER')
        for db in l_db_name2:
            d_[db] = {}
            d_[db]['host'] = host2
            d_[db]['user'] = user2
            d_[db]['passwd'] = passwd2
            d_[db]['port'] = dbport2
            
        return d_

    def run(self, query):
        return self.db_query.selectRows(query)

    def close(self):
        self.closeConnection()

import os
import sys

from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId
from wwpdb.utils.db.MyDbUtil import MyDbQuery
from wwpdb.utils.db.MyConnectionBase import MyConnectionBase

import logging
logger = logging.getLogger(__name__)

class DBconnect(MyConnectionBase):
    def __init__(self, db_name, site_id=None):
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

        try:
            self.setResource(resourceName=db)
            self.openConnection()
            self.db_query = MyDbQuery(self.getConnection())
        except Exception as e:
            logger.error("Cannot connect to database %s with error %s", db_name, e)
            sys.exit("fail DB connection")

    def run(self, query):
        return self.db_query.selectRows(query)

    def close(self):
        self.closeConnection()

import os
import sys
import filecmp
import logging
DIR = os.path.dirname(os.path.abspath(__file__))
UTIL_DIR = os.path.dirname(DIR)

sys.path.insert(0, DIR)
sys.path.insert(0, UTIL_DIR)
from processEntry import Entry
from operate_mmcif.cifFileCheck import Check

logger = logging.getLogger(__name__)

try:
    from wwpdb.apps.wf_engine.engine.WFEapplications import killAllWF
except ModuleNotFoundError as e:
    logger.warning("failed to import WFE, proceed without it, error %s", e)

class UpdateOne(Entry):
    def __init__(self):
        super().__init__()
        logger.debug("initiated UpdateOne in %s", __name__)
        self.filepath_in = None
        self.dep_id = None

    def read(self, filepath_in, size_limit=None):
        if size_limit:
            if os.path.getsize(filepath_in) > size_limit:
                logger.error("filesize of %s is greater than the size limit %s", filepath_in, size_limit)
                return False
            
        self.readEntry(filepath_in)
        logger.info("to read file from %s" % filepath_in)
        self.filepath_in = filepath_in
        filename = filepath_in.split("/")[-1]

        if filename.startswith("D_"):
            dep_id = '_'.join(filename.split('_')[:2])
            if len(dep_id) == 12:
                self.dep_id = dep_id
            else:
                logger.error("error, input file path %s does not have 12-char deposition id", filepath_in)
                return False
        else:
            logger.error("error, input file path %s is not standard OneDep filepath", filepath_in)
            return False
        return True

    def killWF(self):
        if not self.dep_id:
            logger.info("failed to kill WF, missing dep_id")
            return False

        status = killAllWF(self.dep_id, "wfekiller")
        if status == "OK":
            logger.info("succeeded to kill WF for %s", self.dep_id)
            return True
        else:
            logger.warning("failed to kill WF for %s with status %s", self.dep_id, status)
            return False

    def write(self, filepath_out, b_first=False):
        try:
            if self.writeEntry(filepath_out, b_first=b_first):
                logger.info("wrote file to %s" % filepath_out)
                self.clean()
                return True
            else:
                logger.warning("failed to write file to %s", filepath_out)
                self.clean()
                return False
        except Exception as e:
            logger.warning("failed to write file to %s, %s", (filepath_out, e))
            self.clean()
            return False
        
    def writeTempCheck(self, lCatsToCheck=["atom_site"], temp_folder="/tmp/"):
        """try writting the file to temp folder first and check whether the output file is proper
        stop process and return False if any testing below fails
        """
        filename = self.filepath_in.split('/')[-1]
        filepath_temp = os.path.join(temp_folder, filename)
        try:
            if self.writeEntry(filepath_temp):
                logger.info("to write file to temp %s", filepath_temp)

                checker = Check(filepath_temp)
                checker.checkMandatoryCat(lCatsToCheck)
                if not checker.checkMandatoryCat(lCatsToCheck):
                    logger.warning("failed to generate mandatory cats %s" % ','.join(lCatsToCheck))
                    self.clean()
                    return False

                if filecmp.cmp(filepath_temp, self.filepath_in):
                    logger.warning("no update was made to the the model file, skip the entry")
                    self.clean()
                    return False
                os.remove(filepath_temp)
            else:
                logger.info("failed to write file to %s", filepath_temp) 
                self.clean()
                return False
        except Exception as e:
            logger.info("failed to write file to %s with %s", filepath_temp, e) 
            self.clean()
            return False
        
        logger.info("succeeded in testing writting output file, resume to write to the designated location")
        
        return True

    def updateEntryByItemValue(self, d_value_by_item, row_to_update):
        """function to update entry based on simple dictionary of item value pair without index parameter.
        By default, this operation assumes the item will have only one value as provided and
        will update as such.
        
        Parameters
        ----------
        d_value_by_item : dict
            dictionary of mmcif item value pair, e.g. {"_entry.id":"2HYV"}
        index_to_update : str, optional
            "first", update the 1st row;
            "last", update the last row;
            "all", update all rows with the same value

        Returns
        ----------
        bool
            whether the update is successful
 
        """
        for item in d_value_by_item:
            logger.info("update %s with value %s", item, d_value_by_item[item])
            
            try:
                (cat, attr) = item.strip('_').split('.')
            except ValueError as e:
                logger.error("incorrect mmcif item provided in simple parameter dictionary %s", d_value_by_item)
                logger.error(e)
                return False
            
            if cat not in self.dc0.getObjNameList():
                logger.error("cannot find data category %s in file %s", cat, self.filepath_in)
                return False
            
            c_cat = self.dc0.getObj(cat)
            #logger.info("data before update %s", c_cat.data)

            if row_to_update == "first":
                c_cat.setValue(d_value_by_item[item], attr, 0)
            elif row_to_update == "last":
                c_cat.setValue(d_value_by_item[item], attr, c_cat.getRowCount()-1)
            elif row_to_update == "all":
                for i in range(c_cat.getRowCount()):
                    c_cat.setValue(d_value_by_item[item], attr, i)

            #logger.info("data after update %s", c_cat.data)
            logger.info("success in updating %s", item)
        return True
            
    def replaceValueByItemIndex(self, d_value_by_item_index):
        """function to update entry to replace by dictionary of item_index_value
        
        Parameters
        ----------
        d_value_by_item_index : dict
            dictionary of mmcif item value pair, e.g. 
            {item: {index_set1: value1, index_set2: value2}}, 
            take wild card of index {item: {'*': value}} for all rows

        Returns
        ----------
        bool
            whether the update is successful
 
        """
        for item in d_value_by_item_index:
            logger.info("update %s with value %s", item, d_value_by_item_index[item])
            d_value_by_index = d_value_by_item_index[item]
            
            try:
                (cat, attr) = item.strip('_').split('.')
            except ValueError as e:
                logger.error("incorrect mmcif item provided in parameter dictionary %s", d_value_by_item_index)
                logger.error(e)
                return False
            
            if cat not in self.dc0.getObjNameList():
                logger.error("cannot find data category %s in file %s", cat, self.filepath_in)
                return False
            
            c_cat = self.dc0.getObj(cat)
            #logger.info("data before update %s", c_cat.data)

            for s_index in d_value_by_index:
                value =  d_value_by_index[s_index]
                if s_index == '*':
                    for i in range(c_cat.getRowCount()):
                        c_cat.setValue(value, attr, i)
                    break
                else:
                    i = int(s_index.strip())                
                    c_cat.setValue(value, attr, i)
            #logger.info("data after update %s", c_cat.data)
            logger.info("success in updating %s", item)
        return True


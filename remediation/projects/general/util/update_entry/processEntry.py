#!/usr/bin/env python3
# =============================================================================
# Author:  Chenghua Shao
# Date:    2020-01-01
# Updates:
# =============================================================================
"""
process Entry mmcif file, with collection of common functions on categories and entry
"""

import os
import sys
from mmcif.io.IoAdapterCore import IoAdapterCore

DIR = os.path.dirname(os.path.abspath(__file__))
UTIL_DIR = os.path.dirname(DIR)
sys.path.insert(0, DIR)
sys.path.insert(0, UTIL_DIR)

from operate_mmcif.convertCatDataFormat import convertDictToCatObj, convertCatObjToDict
from operate_mmcif.mergeCats import mergeCatItemsUnionValuesByKeys, checkKeyValuePresence

import logging
logger = logging.getLogger(__name__)


class Entry(object):
    def __init__(self):
        self.io_obj = IoAdapterCore()
        self.ret = False

    def addCat(self, d_cat, tf_replace=True):
        """
        Add data category to model container, based on cat dictionary
        If the category object exists in model, replace it with the d_cat
        if the tf_replace is set True

        Parameters
        ----------
        d_cat : dict
            cat dictionary with keys of mmcif items for the category, and
            values as list for each key.
        tf_replace : bool
            whether to replace, if the category already exists. 

        Returns
        -------
        bool
            True for successful addition.

        """
        if not d_cat:
            return False
        
        cat_obj = convertDictToCatObj(d_cat)  # convert cat dict to cat obj
        if cat_obj:
            cat_name = cat_obj.getName()
            if cat_name not in self.dc0.getObjNameList():
                self.dc0.append(cat_obj)  # add cat obj
                logger.debug("added cat %s to model" % cat_name)
                return True
            else:
                if tf_replace:
                    self.dc0.replace(cat_obj)  # replace if category already exists
                    logger.debug("replace cat %s in model" % cat_name)
                    return True
                else:
                    return False
        else:
            logger.debug("cannot convert and add cat %s to model")
            return False

    def addDataCategory(self, dc_to_add):
        try:
            for cat_name in dc_to_add.getObjNameList():
                if cat_name in self.dc0.getObjNameList():
                    logger.warning('category %s to add is already present', cat_name)
                    return False
                
                cat_to_add = dc_to_add.getObj(cat_name)
                self.dc0.append(cat_to_add)
                
            return True
        
        except Exception as e:
            logger.error(e)
            return False

    def checkValuePresence(self, d_cat_from):
        cat_name = list(d_cat_from.keys())[0].split('.')[0].strip('_')
        logger.debug("check present of key values in category %s" % cat_name)
        if cat_name not in self.dc0.getObjNameList():
            logger.debug("category %s doesn't exist in model" % cat_name)
            return None

        cat_obj_in_model = self.dc0.getObj(cat_name)
        d_cat_in_model = convertCatObjToDict(cat_obj_in_model)

        return checkKeyValuePresence(d_cat_in_model, d_cat_from, list(d_cat_from.keys()))  

    def clean(self):
        self.l_dc = None
        self.dc0 = None
        self.ret = False

    def getRows(self, sCatName, lSearchBy):
        if sCatName not in self.dc0.getObjNameList():
            logger.error("cannot find category for %s", sCatName)
            return []
        else:
            try:
                lRows = []
                cCat = self.dc0.getObj(sCatName)
                lIndex = self.searchCat(cCat, lSearchBy)
                
                for i in lIndex:
                    lRows.append(cCat.getRowAttributeDict(i))
                return lRows
            except Exception as err:
                logger.error("fail to update category %s with error %s", sCatName, err)
                return []
        
    def getValueByItem(self, item):
        [cat_name, attr] = item.split('.')
        cat_name = cat_name.strip('_')
        if cat_name not in self.dc0.getObjNameList():
            return None
        cat = self.dc0.getObj(cat_name)
        if cat:
            if attr not in cat.getAttributeList():
                return None
            l_value = cat.getAttributeValueList(attr)
            return l_value
        else:
            return None
        
    def mergeCat(self, d_cat_from, l_merge_by_items=[], tf_replace=False):
        """
        Merge cat dictionary data into the current data category in model
        If the category doesn't exist in model, add it

        Parameters
        ----------
        d_cat_from : dict
            cat dictionary with keys of mmcif items for the category, and
            values as list for each key.
            If d_cat_from has new items (not in the existing cat), the new
            item will be added to the existing cat, and assign null value for
            the existing rows.
        l_merge_by_items : list
            list of items as merge reference to avoid adding redundant rows.
            For each row in d_cat_from, there is a combination of values for these items,
            and such value combination is compared to those in the existing category. 
            If no match is found, this row will be added as a new row to the existing cat; 
            If a match is found, this row will be merged into the matched existing row.
            The merge follows the following rules:
            (1) For new items in d_cat_from (not in the existing cat), use value from d_cat_from;
            (2) For items shared by both, replace the existing cat with d_cat_from if:
                (2a) tf_replace=True or
                (2b) value is empty for any item in the existing cat

        Returns
        -------
        bool
            True for successful merge.

        """
        if not d_cat_from:
            return False
        
        cat_name = list(d_cat_from.keys())[0].split('.')[0].strip('_')
        logger.debug("merge category %s from dict with key %s and 1st row value %s" % (
            cat_name, d_cat_from.keys(), list(d_cat_from.values())[0]))
        if cat_name not in self.dc0.getObjNameList():
            logger.debug("add category %s from dict with key %s and 1st row value %s" % (
            cat_name, d_cat_from.keys(), list(d_cat_from.values())[0]))
            return self.addCat(d_cat_from)

        cat_obj_in_model = self.dc0.getObj(cat_name)
        d_cat_in_model = convertCatObjToDict(cat_obj_in_model)
        logger.debug("merge category %s to dict with key %s and 1st row value %s" % (
            cat_name, d_cat_in_model.keys(), list(d_cat_in_model.values())[0])) 
        
        if d_cat_in_model:
            d_cat_updated = mergeCatItemsUnionValuesByKeys(
                d_cat_in_model, d_cat_from, l_merge_by_items, tf_replace)
            logger.info("merged category %s as dict with key %s and 1st row value %s" % (
                cat_name, d_cat_updated.keys(), list(d_cat_updated.values())[0]))
        else:
            d_cat_updated = d_cat_from
        cat_obj_updated = convertDictToCatObj(d_cat_updated)
        
        if not cat_obj_updated:
            logger.debug("cannot converted merged cat %s" % cat_name)

        self.dc0.replace(cat_obj_updated)
        logger.debug("merged cat %s to model OK")
        
        return True

    def readEntry(self, filepath_in):
        self.l_dc = self.io_obj.readFile(filepath_in)
        self.dc0 = self.l_dc[0]
    
    def reorderItem(self, item, start=1):
        [cat_name, attr] = item.split('.')
        cat_name = cat_name.strip('_')
        if cat_name not in self.dc0.getObjNameList():
            return False

        cat_obj = self.dc0.getObj(cat_name)
        l_ordinal = range(start, cat_obj.getRowCount()+1) 
        for i in range(cat_obj.getRowCount()):
            cat_obj.setValue(str(l_ordinal[i]), attr, i)
        return True

    def replaceCat(self, d_cat):
        """
        Replace data category to model container, based on cat dictionary
        If the category doesn't exist in model, add it

        Parameters
        ----------
        d_cat : dict
            cat dictionary with keys of mmcif items for the category, and
            values as list for each key.

        Returns
        -------
        bool
            True for successful replacement

        """
        self.addCat(d_cat, tf_replace=True)

    def removeRow(self, sCatName, lSearchBy):
        if sCatName not in self.dc0.getObjNameList():
            logger.error("cannot find category for %s", sCatName)
            return False
        else:
            try:
                cCat = self.dc0.getObj(sCatName)
                lIndex = self.searchCat(cCat, lSearchBy)
                logger.warning("cannot find row to remove for %s", sCatName)
                if not lIndex:
                    return False

                lData = []
                for i in range(cCat.getRowCount()):
                    if i not in lIndex:
                        lData.append(cCat.data[i])
                        
                cCat.data = lData
                return True
            
            except Exception as err:
                logger.error("fail to update category %s with error %s", sCatName, err)
                return False

    def removeRowByIndex(self, cat, index):
        if cat not in self.dc0.getObjNameList():
            logger.error("cannot find category for %s", cat)
            return False
        else:
            try:
                c_cat = self.dc0.getObj(cat)

                l_data = []
                for i in range(c_cat.getRowCount()):
                    if str(i) != index:
                        l_data.append(c_cat.data[i])
                        
                c_cat.data = l_data
                return True
            
            except Exception as err:
                logger.error("fail to update category %s with error %s", cat, err)
                return False

    def replaceRow(self, sCatName, lReplaceBy, lSearchBy=[]):
        if sCatName not in self.dc0.getObjNameList():
            logger.error("cannot find category for %s", sCatName)
            return False
        else:
            try:
                cCat = self.dc0.getObj(sCatName)
                lIndex = self.searchCat(cCat, lSearchBy)
                          
                if not lIndex:
                    return False

                for i in lIndex:
                    for (attr, value) in lReplaceBy:
                        cCat.setValue(value, attr, i)
                return True
            
            except Exception as err:
                logger.error("fail to update category %s with error %s", sCatName, err)
                return False
            
    def searchCat(self, cCat, lSearchBy):
        lIndexAll = list(range(cCat.getRowCount()))
        
        if not lSearchBy:
            lIndex = lIndexAll
        else:
            lIndex = []
            for i in lIndexAll:
                dRow = cCat.getRowAttributeDict(i)
                if self.searchRow(dRow, lSearchBy):
                    lIndex.append(i)
                    
        return lIndex

    def searchRow(self, dRow, lSearchBy):
        if not lSearchBy:
            return True
        
        for (attr, value) in lSearchBy:
            if dRow[attr] != value:
                return False
        return True
    
    def swapItems(self, item1, item2, b_ignore_missing=True):
        try:
            (cat, attr1) = item1.strip('_').split('.')
            (cat, attr2) = item2.strip('_').split('.')
            
            if cat not in self.dc0.getObjNameList():
                logger.warning("cannot find data category %s", cat)
                if b_ignore_missing:
                    return True
                else:
                    return False
                
            c_cat = self.dc0.getObj(cat)
            for i in range(c_cat.getRowCount()):
                value1 = c_cat.getValue(attr1, i)
                value2 = c_cat.getValue(attr2, i)
                c_cat.setValue(value2, attr1, i)
                c_cat.setValue(value1, attr2, i)
            return True
        except Exception as e:
            logger.error(e)
            return False
    
    def writeEntry(self, filepath_out, b_first=False):
        try:
            if b_first:
                logger.info("to write the 1st data block only to %s", filepath_out)
                self.l_dc = [self.dc0]
                
            self.io_obj.writeFile(filepath_out, self.l_dc)

            if os.path.isfile(filepath_out):
                return True
            else:
                logger.error("failed to find output file at %s", filepath_out)
                return False
        except Exception as e:
            logger.error("failed to write file to %s", filepath_out)
            return False

        
def main():
    filename = "D_1000170026_model_P1.cif.V3_added"
    folder_in = "/net/users/chenghua/Projects/Remediation/pdbx_initial_refinement_model/data_support"
    folder_out = "/net/users/chenghua/Projects/Remediation/pdbx_initial_refinement_model/data"
    filepath_in = os.path.join(folder_in, filename)
    filepath_out = os.path.join(folder_out, filename)

    d_cat = {"_pdbx_initial_refinement_model.id": ['1'],
             "_pdbx_initial_refinement_model.entity_id_list": ['?'],
             "_pdbx_initial_refinement_model.type": ['experimental model'],
             "_pdbx_initial_refinement_model.source_name": ["PDB"],
             "_pdbx_initial_refinement_model.accession_code": ["1GSS2"],
             "_pdbx_initial_refinement_model.details": ["PDB ENTRY 1GSS"]
    }

    
    entry = Entry()
    entry.readEntry(filepath_in)
    entry.getValueByItem("_refine.pdbx_starting_model")
    print(entry.model_in_refine)
    entry.mergeCat(d_cat, ["_pdbx_initial_refinement_model.source_name",
                           "_pdbx_initial_refinement_model.accession_code"])
    entry.reorderItem("_pdbx_initial_refinement_model.id")
    entry.writeEntry(filepath_out)
    entry.clean()

    
if __name__ == "__main__":
    main()
        
         
    



# =============================================================================
# Author:  Chenghua Shao
# Date:    2025-06-01
# Updates:
# =============================================================================
# must activate OneDep env before running script, e.g.
# source /wwpdb_da/site-config/init/env.csh -h `hostname`
""" review internal OneDep model coordinates file, if Phenix is found in REMARK,
and Phenix is not marked as refinement software, add Phenix to em_software as
refinement software
"""
import os
import sys
import re
import filecmp
import logging
from mmcif.io.IoAdapterCore import IoAdapterCore
from mmcif.api.DataCategory import DataCategory
from wwpdb.io.locator.PathInfo import PathInfo

DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(DIR)
ROOT_DIR = os.path.dirname(PROJECT_DIR)
UTIL_DIR = os.path.join(ROOT_DIR, "general", "util")

sys.path.insert(0, DIR)
sys.path.insert(0, UTIL_DIR)

from update_entry.updateBase import UpdateOne
from operate_mmcif.cifFileCheck import Check

logger = logging.getLogger(__name__)


def checkText(text):
    text = text.upper()
    re_phenix = re.compile(r"PROGRAM\s*:\s*PHENIX")
    re_electron = re.compile(r"SCATTERING TABLE:\s*ELECTRON")
    re_map = re.compile(r"MODEL TO MAP FIT")
    l_text = text.split('\n')
    b_phenix = False
    b_electron = False
    b_map = False
    for line in l_text:
        if re_phenix.search(line):
            b_phenix = True
        if re_electron.search(line):
            b_electron = True
        if re_map.search(line):
            b_map = True
    b_phenix_em = b_phenix and b_electron
    b_phenix_map = b_phenix and b_map
    b_all = b_phenix_em or b_phenix_map
    return b_all


class UpdateOneSpecial(UpdateOne):
    def __init__(self):
        super().__init__()
        logger.debug("initiated UpdateOneSpecial in %s", __name__)

    def update(self, l_par, dep_id, site_id):
        # verify method is 3DEM, skip if not
        if "exptl" not in self.dc0.getObjNameList():
            logger.error("model file missing exptl category for %s, stop", dep_id)
            return False
        c_exptl = self.dc0.getObj("exptl")
        l_method = c_exptl.getAttributeValueList("method")
        if 'ELECTRON MICROSCOPY' not in l_method:
            logger.error("%s is not a 3DEM entry, stop", dep_id)
            return False
        
        # check whether Phenix is in database_PDB_remark, stop process if not found
        if "database_PDB_remark" not in self.dc0.getObjNameList():
            logger.info("cannot find database_PDB_remark for %s", dep_id)
            return False  # no need to update
        
        c_remark = self.dc0.getObj("database_PDB_remark")

        b_phenix_in_remark = False
        for i in range(c_remark.getRowCount()):
            if c_remark.getValue("id", i).strip() == "3":
                text = c_remark.getValue("text", i)
                b_phenix_in_remark = checkText(text)
                break

        if b_phenix_in_remark:
            logger.info("found Phenix in remark for %s", dep_id)
        else:
            logger.info("cannot find Phenix in remark for %s, skip update", dep_id)
            return False  # no need to update

        if "em_software" not in self.dc0.getObjNameList():
            logger.info("missing em_software for %s, to add it as a new category", dep_id)
            c_soft = DataCategory("em_software",attributeNameList=["id","category","name"],rowList=[["1","MODEL REFINEMENT","PHENIX"]])
            self.dc0.append(c_soft)
            return True

        # check whether Phenix is in em_software, stop if found
        c_soft = self.dc0.getObj("em_software")
        b_phenix_in_em_software = False
        for i in range(c_soft.getRowCount()):
            if c_soft.getValue("category", i).upper() == "MODEL REFINEMENT":
                if c_soft.getValue("name", i).upper() == "PHENIX":
                    logger.info("found Phenix in em_software for %s, skip update", dep_id)
                    return False
                
        logger.info("to add PHENIX in em_software")
        for i in range(c_soft.getRowCount()):
            if c_soft.getValue("category", i).upper() == "MODEL REFINEMENT":
                name = c_soft.getValue("name", i).strip()
                if name in ('', '.', '?'):  # update row with empty refinement software name
                    c_soft.setValue("PHENIX", "name", i)
                    return True
                
        # add Phenix into a new row
        try:
            index_new = c_soft.getRowCount()
            l_em_software_id = c_soft.getAttributeValueList("id")
            try:
                l_id_num = []
                for each in l_em_software_id:
                    l_id_num.append(int(each))
                id_new = str(max(l_id_num) + 1)
            except Exception as e:
                logger.warning("failed to index em_software cateogory with error: %s", e)
                id_new = '99'
            for attr in c_soft.getAttributeList():
                c_soft.setValue(id_new, "id", index_new)
                c_soft.setValue("MODEL REFINEMENT", "category" , index_new)
                c_soft.setValue("PHENIX", "name", index_new)
            return True
        except Exception as e:
            logger.error("failed to add Phenix into a new row with error: %s", e)
            return False

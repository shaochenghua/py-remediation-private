# =============================================================================
# Author:  Chenghua Shao
# Date:    2025-06-03
# Updates:
# =============================================================================
# must activate OneDep env before running script, e.g.
# source /wwpdb_da/site-config/init/env.csh -h `hostname`
""" review internal OneDep model coordinates file, and SF file 
by a pre-reviewed entry list.
Update SF file unit cell parameters based on model file.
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


class UpdateOneSpecial(UpdateOne):
    def __init__(self):
        super().__init__()
        logger.debug("initiated UpdateOneSpecial in %s", __name__)

    def update(self, l_par, dep_id, site_id):
        onedep_path = PathInfo(siteId=site_id)
        filepath_model = onedep_path.getModelPdbxFilePath(dep_id)
        logger.info("found model file at %s", filepath_model)

        return self.updateSfByModel(filepath_model)

    def updateSfByModel(self, filepath_model):
        io = IoAdapterCore()
        dc0_model = io.readFile(filepath_model)[0]
        symmetry_model = dc0_model.getObj("symmetry")
        cell_model = dc0_model.getObj("cell")
        logger.info("parsed symmetry and cell from model file")
        
        symmetry_sf = self.dc0.getObj("symmetry")
        cell_sf = self.dc0.getObj("cell")
        logger.info("parsed symmetry and cell from SF file")

        if self.updateSymmetry(symmetry_sf, symmetry_model) or self.updateCell(cell_sf, cell_model):
            logger.info("updated SF file symmetry and/or cell")
            return True
        else:
            logger.warning("no update made to SF file on symmetry or cell")
            return False

    def updateSymmetry(self, symmetry_sf, symmetry_model):
        if not symmetry_model:
            logger.error("failed to find symmetry cat in model file")
            return False
        if symmetry_model.getRowCount() > 1:
            logger.error("model file has >1 rows in symmetry cat, stopped")
            return False
        if symmetry_sf and symmetry_sf.getRowCount() > 1:
            logger.error("SF file has >1 rows in symmetry cat, stopped")
            return False

        if not symmetry_sf:
            self.addDataCategory(symmetry_model)
            logger.info("added symmetry cat into SF based on model")
            return True
        else:
            b_sg_updated = False
            
            sg_model = symmetry_model.getValue("space_group_name_H-M", 0)
            if "space_group_name_H-M" not in symmetry_sf.getAttributeList():
                symmetry_sf.appendAttributeExtendRows("space_group_name_H-M", sg_model)
                logger.info("added space group into SF based on model")
                b_sg_updated = True
            else:
                sg_sf = symmetry_sf.getValue("space_group_name_H-M", 0)
                if sg_sf == sg_model:
                    logger.info("SF and model has the same space group, skip symmetry update")
                    b_sg_updated = False
                else:
                    symmetry_sf.setValue(sg_model, "space_group_name_H-M", 0)
                    logger.info("updated space group in SF based on model")
                    b_sg_updated = True

            b_sg_num_updated = False        
            if "Int_Tables_number" in symmetry_sf.getAttributeList():
                sg_num_model = symmetry_model.getValue("Int_Tables_number", 0)
                sg_num_sf = symmetry_sf.getValue("Int_Tables_number", 0)
                if sg_num_sf != sg_num_model:
                    symmetry_sf.setValue(sg_num_model, "Int_Tables_number", 0)
                    logger.info("updated space group table number in SF based on model")
                    b_sg_num_updated = True

            return b_sg_updated or b_sg_num_updated

    def updateCell(self, cell_sf, cell_model):
        if not cell_model:
            logger.error("failed to find cell cat in model file")
            return False
        if cell_model.getRowCount() > 1:
            logger.error("model file has >1 rows in cell cat, stopped")
            return False
        if cell_sf and cell_sf.getRowCount() > 1:
            logger.error("SF file has >1 rows in cell cat, stopped")
            return False

        if not cell_sf:
            self.addDataCategory(cell_model)
            logger.info("added cell cat into SF based on model")
            return True
        else:
            b_updated = False
            for attr in ["length_a","length_b","length_c","angle_alpha","angle_beta","angle_gamma"]:
                value_model = cell_model.getValue(attr, 0)

                if attr not in cell_sf.getAttributeList():
                    cell_sf.appendAttributeExtendRows(value_model, attr, 0)
                    logger.info("added _cell.%s in SF based on model", attr)
                    b_updated = True
                else:
                    value_sf = cell_sf.getValue(attr, 0)
                    if value_sf != value_model:
                        cell_sf.setValue(value_model, attr, 0)
                        logger.info("updated _cell.%s in SF based on model", attr)
                        b_updated = True
        return b_updated

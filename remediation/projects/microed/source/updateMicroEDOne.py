# =============================================================================
# Author:  Chenghua Shao
# Date:    2026-12-12
# Updates:
# =============================================================================
# update One MicroED
# must activate OneDep env before running script, e.g.
# source /wwpdb_da/site-config/init/env.csh -h `hostname`


import os
import sys
import json
import argparse
import re
import math
from mmcif.io.IoAdapterCore import IoAdapterCore

DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(DIR)
DATA_DIR = os.path.join(PROJECT_DIR, 'data')
DATA_TEMP_DIR = os.path.join(DATA_DIR, 'data_temp')
if not os.path.isdir(DATA_TEMP_DIR):
    os.makedirs(DATA_TEMP_DIR)

DATA_SUPPORT_DIR = os.path.join(PROJECT_DIR, 'data_support_static')
DATA_REF_DIR = os.path.join(PROJECT_DIR, 'data_reference_generated')
TEST_DIR = os.path.join(PROJECT_DIR, "tests")
TEST_DATA_DIR = os.path.join(TEST_DIR, "test_data")
LOG_DIR = os.path.join(PROJECT_DIR, 'log')
if not os.path.isdir(LOG_DIR):
    os.makedirs(LOG_DIR)

ROOT_DIR = os.path.dirname(PROJECT_DIR)
UTIL_DIR = os.path.join(ROOT_DIR, "general", "util")
GENERAL_DIR = os.path.join(ROOT_DIR, "general", "source")

sys.path.insert(0, DIR)
sys.path.insert(0, UTIL_DIR)

# from file_io.getFilePath import getFilePath  # need change if not in OneDep env
from update_entry.updateBase import UpdateOne
from operate_mmcif.convertCatDataFormat import convertCatObjToDict, convertDictToCatObj

import logging
log_format = logging.Formatter('%(asctime)s - %(levelname)s - %(module)s - %(funcName)s:%(lineno)d - %(message)s')

c_handler = logging.StreamHandler()
c_handler.setFormatter(log_format)
# c_handler.setLevel(logging.INFO)

filename_log = os.path.basename(__file__).split('.')[0] + ".log"
filepath_log = os.path.join(LOG_DIR, filename_log)
f_handler = logging.FileHandler(filepath_log)
f_handler.setFormatter(log_format)
# f_handler.setLevel(logging.DEBUG)

logger = logging.getLogger()
logger.setLevel(logging.INFO)
logger.addHandler(f_handler)
logger.addHandler(c_handler)


def cleanValue(d_value):
    d_clean = {}
    for item, value in d_value.items():
        try:
            if float(value) == 0:
                value = "?"
        except ValueError:
            pass
        
        if item == "_exptl_crystal_grow.pdbx_details":
            if not re.search(r"crystal", value, re.I):
                value = "?"
        if item == "_diffrn_detector.type":
            value = value.split("(")[0].strip()
            if re.search(r"GENERIC", value, re.I):
                value = "?"
            if value == "OTHER":
                value = "?"
        if item in ("_reflns.pdbx_Rmerge_I_obs", "_reflns.pdbx_Rsym_value"):
            try:
                value = str(float(value)/100)
            except ValueError:
                value = "?"
        
                
        d_clean[item] = value
        
    return d_clean


def processSoftware(dc):
    # parse em_software
    if "em_software" not in dc.getObjNameList():
        return False
    d_em = convertCatObjToDict(dc.getObj("em_software"))
    d_mapping = {}
    d_mapping["MODEL REFINEMENT"] = "refinement"
    d_mapping["CRYSTALLOGRAPHY MERGING"] = "data scaling"
    d_mapping["DIFFRACTION INDEXING"] = "data reduction"
    d_mapping["SYMMETRY DETERMINATION"] = "data processing"
    d_mapping["MOLECULAR REPLACEMENT"] = "phasing"
    d_mapping["MODEL FITTING"] = "model building"
    d_mapping["IMAGE ACQUISITION"] = "data collection"
    d_value = {}
    recon = None
    
    # process em_software and translate the _em_software.category to _software.classification
    for i in range(len(d_em["_em_software.id"])):
        category = d_em["_em_software.category"][i]
        name = d_em["_em_software.name"][i].strip()
        if name not in ("", "?", ".") and category in d_mapping:
            # print(name, category)
            try:
                classification = d_mapping[category]
                d_value[classification] = {"_software.name": name,
                                           "_software.version": d_em["_em_software.version"][i],
                                           "_software.description": d_em["_em_software.details"][i]}
            except KeyError:
                pass
            if category == "RECONSTRUCTION":
                recon = {"_software.name": name,
                         "_software.version": d_em["_em_software.version"][i],
                         "_software.description": d_em["_em_software.details"][i]}
                
    # if "MODEL REFINEMENT" category is missing or empty, grab RECONSTRUCTION software for refinement
    if recon:
        if "refinement" in d_value:
            if d_value["refinement"]["_software.name"].strip() in ["", "?", "."]:
                if recon["_software.name"] not in ["", "?", "."]:
                    d_value["refinement"] = recon
        else:
            if recon["_software.name"] not in ["", "?", "."]:
                d_value["refinement"] = recon
    # logger.info(d_value)

    # parse current software category
    d_ed = convertCatObjToDict(dc.getObj("software"))
    l_classification = d_ed["_software.classification"]
    # print(l_classification)
                    
    if d_value:
        for classification in d_value:
            if classification in l_classification:
                i = l_classification.index(classification)
                current_name = d_ed["_software.name"][i].strip()
                if current_name in ("", "?", "."):
                    for key in ["_software.name", "_software.version", "_software.description"]:
                        d_ed[key][i] = d_value[classification][key]
            else:
                for key in d_ed:
                    if key == "_software.classification":
                        d_ed[key].append(classification)
                    elif key in ["_software.name", "_software.version", "_software.description"]:
                        d_ed[key].append(d_value[classification][key])
                    else:
                        d_ed[key].append("?")

    # clean rows without name and reorder _software.pdbx_ordinal
    d_new = {}
    l_key = list(d_ed.keys())
    for key in l_key:
        d_new[key] = []
        
    ordinal = 1
    for i in range(len(d_ed["_software.pdbx_ordinal"])):
        if d_ed["_software.name"][i].strip() not in ("", "?", "."):
            for key in l_key:
                if key == "_software.pdbx_ordinal":
                    d_new[key].append(str(ordinal))
                    ordinal += 1
                else:
                    d_new[key].append(d_ed[key][i])

    dc.append(convertDictToCatObj(d_new))
    
    return True


def processInitialModel(dc):
    if "em_3d_fitting_list" not in dc.getObjNameList():
        cleanInitialModel(dc)
        return False
    
    d_fitting = convertCatObjToDict(dc.getObj("em_3d_fitting_list"))
    d_mapping = {}
    d_mapping["_em_3d_fitting_list.type"] = "_pdbx_initial_refinement_model.type"
    d_mapping["_em_3d_fitting_list.source_name"] = "_pdbx_initial_refinement_model.source_name"
    d_mapping["_em_3d_fitting_list.accession_code"] = "_pdbx_initial_refinement_model.accession_code"
    d_mapping["_em_3d_fitting_list.details"] = "_pdbx_initial_refinement_model.details"
    # d_mapping["_em_3d_fitting_list.pdb_entry_id"] = None

    # process 3d fitting category
    l_value = []
    d_value = {}
    for i in range(len(d_fitting["_em_3d_fitting_list.id"])):
        d_one = {}
        pdb_entry_id = d_fitting["_em_3d_fitting_list.pdb_entry_id"][i].strip().upper()
        if pdb_entry_id in ("", "?", "."):
            pdb_entry_id = "?"

        if pdb_entry_id != "?":
            t_entry = (pdb_entry_id, "experimental model", "PDB")
            l_value.append(t_entry)
            d_value[t_entry] = d_fitting["_em_3d_fitting_list.details"][i].strip()
        else:
            for item_fit, item_init in d_mapping.items():
                if d_fitting[item_fit][i].strip() in ("", "?", "."):
                    d_one[item_init] = "?"
                else:
                    d_one[item_init] = d_fitting[item_fit][i].strip()
            d_one["_pdbx_initial_refinement_model.accession_code"] = d_one["_pdbx_initial_refinement_model.accession_code"].upper()
            t_entry = (d_one["_pdbx_initial_refinement_model.accession_code"],
                       d_one["_pdbx_initial_refinement_model.type"],
                       d_one["_pdbx_initial_refinement_model.source_name"])
            if t_entry != ("?", "?", "?"):
                if t_entry not in l_value:
                    l_value.append(t_entry)
                    d_value[t_entry] = d_fitting["_em_3d_fitting_list.details"][i].strip()

    logger.info("l_value %s", l_value)
    if not l_value:
        cleanInitialModel(dc)
        return False


    # fill in initial_refinement_model category
    d_initial = convertCatObjToDict(dc.getObj("pdbx_initial_refinement_model"))
    l_current = []
    for i in range(len(d_initial["_pdbx_initial_refinement_model.id"])):
        t_current = (d_initial["_pdbx_initial_refinement_model.accession_code"][i].upper().strip(),
                     d_initial["_pdbx_initial_refinement_model.type"][i].strip(),
                     d_initial["_pdbx_initial_refinement_model.source_name"][i].strip())
        l_current.append(t_current)
    # logger.info(l_current)

    if len(l_current) == 1 and l_current[0] == ("?", "?", "?"):
        d_initial["_pdbx_initial_refinement_model.accession_code"][0] = l_current[0][0]
        d_initial["_pdbx_initial_refinement_model.type"][0] = l_current[0][1]
        d_initial["_pdbx_initial_refinement_model.source_name"][0] = l_current[0][2]
        d_initial["_pdbx_initial_refinement_model.details"][0] = d_value[l_current[0]]
        if len(l_value) > 1:
            for i in range(1, len(l_value)):
                t_new = l_value[i]
                (accession_code, type, source_name) = t_new
                details = d_value[t_new]
                for item in d_initial:
                    if item == "_pdbx_initial_refinement_model.accession_code":
                        d_initial[item].append(accession_code)
                    elif item == "_pdbx_initial_refinement_model.type":
                        d_initial[item].append(type)
                    elif item == "_pdbx_initial_refinement_model.source_name":
                        d_initial[item].append(source_name)
                    elif item == "_pdbx_initial_refinement_model.details":
                        d_initial[item].append(details)
                    else:
                        d_initial[item].append("?")
    else:
        for t_new in l_value:
            if t_new not in l_current:
                for item in d_initial:
                    (accession_code, type, source_name) = t_new
                    details = d_value[t_new]
                    for item in d_initial:
                        if item == "_pdbx_initial_refinement_model.accession_code":
                            d_initial[item].append(accession_code)
                        elif item == "_pdbx_initial_refinement_model.type":
                            d_initial[item].append(type)
                        elif item == "_pdbx_initial_refinement_model.source_name":
                            d_initial[item].append(source_name)
                        elif item == "_pdbx_initial_refinement_model.details":
                            d_initial[item].append(details)
                        else:
                            d_initial[item].append("?")
                
    # reorder _software.pdbx_ordinal
    for i in range(len(d_initial["_pdbx_initial_refinement_model.id"])):
        d_initial["_pdbx_initial_refinement_model.id"][i] = str(i+1)
    # logger.info(d_initial)
    
    dc.append(convertDictToCatObj(d_initial))
    cleanInitialModel(dc)
    return True


def cleanInitialModel(dc):
    c_cat = dc.getObj("pdbx_initial_refinement_model")
    d_cat = convertCatObjToDict(c_cat)
    d_new = {}
    for key in d_cat:
        d_new[key] = []

    l_key_value = d_cat["_pdbx_initial_refinement_model.type"]
    for i in range(len(l_key_value)):
        value = l_key_value[i].strip()
        if value not in ("", "?", "."):
            for key in d_cat:
                d_new[key].append(d_cat[key][i])
    if d_new["_pdbx_initial_refinement_model.type"]:
        dc.append(convertDictToCatObj(d_new))
    else:
        dc.remove("pdbx_initial_refinement_model")

        
def updateOne(d_par_one):
    # First explicit all input parameter dictionary to confirm and for understanding the context
    dep_id = d_par_one["dep_id"]
    # pdb_id = d_par_one["pdb_id"]
    fp_in = d_par_one["fp_in"]
    fp_out = d_par_one["fp_out"]
    ref_cif = d_par_one["ref_cif"]
    b_killWF = d_par_one["b_killWF"]
    b_first = d_par_one["b_first"]
    mapping = d_par_one["mapping"]
    d_ed_type = d_par_one["d_ed_type"]
    logger.info("parsed all input arguments OK")

    io = IoAdapterCore()

    # read empty categories that are required for output file
    l_dc_empty = io.readFile(ref_cif)
    dc_to_add = l_dc_empty[0]
    logger.info("read empty categories OK")

    # read item-to-item mapping file between ed_group and em_group
    d_mapping = {}
    with open(mapping) as f:
        for line in f:
            l_line = line.strip().split()
            if len(l_line) == 2:
                d_mapping[l_line[0]] = l_line[1]
    logger.info("read mapping file OK")

    # read input file, which is also the target file
    op = UpdateOne()
    if not op.read(fp_in):
        logger.error("failed to read from %s", fp_in)
        return False
    logger.info("read input file OK")

    # read values from em_group data items in the mapping
    d_value = {}
    for item_ed, item_em in d_mapping.items():
        [cat_em, attr_em] = item_em.strip("_").split(".")
        if cat_em not in op.dc0.getObjNameList():
            d_value[item_ed] = ""
            continue
        cat = op.dc0.getObj(cat_em)
        if attr_em not in cat.getAttributeList():
            d_value[item_ed] = ""
            continue
        d_value[item_ed] = cat.getValue(attr_em, 0).strip() # take the 1st value because all entries appear having only single loop for em_group categories
    cat = None # nultify the variable for re-use
    logger.info("parsed input file OK")
    # logger.debug(d_value)

    # clean parsed values
    d_value = cleanValue(d_value)
    logger.info("clean parsed value OK")

    # add empty categories, skip of the categories are already present
    for cat_name in dc_to_add.getObjNameList():
        if cat_name in op.dc0.getObjNameList():
            logger.warning('category %s to add is already present, skip adding', cat_name)
        else:
            cat_to_add = dc_to_add.getObj(cat_name)
            op.dc0.append(cat_to_add)
    logger.info("added empty categories to input file OK")

    # fill the empty categories, skip if the value is present for any item 
    for item_ed, value in d_value.items():
        if value in ("", "?", "."):
            logger.debug("no meanining value parsed for %s, skip", item_ed)
            continue
        logger.debug("fill %s with %s", item_ed, value)
        [cat_ed, attr_ed] = item_ed.strip("_").split(".")
        cat = op.dc0.getObj(cat_ed)
        if attr_ed not in cat.getAttributeList():
            cat.appendAttributeExtendRows(attr_ed, defaultValue="?")
        if cat.getValue(attr_ed, 0).strip() not in ("", "?", "."):
            logger.info("%s already has value in target file, skip", item_ed)
            continue
        cat.setValue(value, attributeName=attr_ed, rowIndex=0)
    logger.info("filled empty categories to input file OK")

    # copy and process from _em_software to _software
    processSoftware(op.dc0)
    logger.info("copy software OK")

    # process _pdbx_initial_refinement_model
    processInitialModel(op.dc0)
    logger.info("process initial model record OK")

    # process ED type
    pdbx_exptl_subtype = op.dc0.getObj("pdbx_exptl_subtype")
    if d_ed_type["aggregation_state"] == "3D ARRAY":
        pdbx_exptl_subtype.setValue("Microcrystal Electron Diffraction", attributeName="method_type", rowIndex=0)
    elif d_ed_type["aggregation_state"] == "2D ARRAY":
        pdbx_exptl_subtype.setValue("2-Dimensional Electron Crystallography", attributeName="method_type", rowIndex=0)
    elif d_ed_type["aggregation_state"] == "quasi-crystalline array":
        pdbx_exptl_subtype.setValue("Other Electron Diffraction", attributeName="method_type", rowIndex=0)

    diffrn = op.dc0.getObj("diffrn")
    if d_ed_type["serial"].upper() == "Y":
        diffrn.setValue("Y", attributeName="pdbx_serial_crystal_experiment", rowIndex=0)
    else:
        diffrn.setValue("N", attributeName="pdbx_serial_crystal_experiment", rowIndex=0)
    logger.info("process ED type record OK")

    # add wavelength
    if "_diffrn_source.voltage" in d_value:
        if d_value["_diffrn_source.voltage"].strip() not in ("", "?", "."):
            try:
                voltage = int(d_value["_diffrn_source.voltage"].strip())
            except ValueError:
                voltage = None
    if voltage and voltage > 0:
        wavelength = 0.3879 / math.sqrt(voltage * (1 + 0.97845e-3 * voltage))
        s_value = str(round(wavelength, 4))
        diffrn_radiation_wavelength = op.dc0.getObj("diffrn_radiation_wavelength")
        diffrn_radiation_wavelength.setValue(s_value, "wavelength", 0)
        diffrn_source = op.dc0.getObj("diffrn_source")
        diffrn_source.setValue(s_value, "pdbx_wavelength_list", 0)
    logger.info("update wavelength OK")

    # add entry id
    refine = op.dc0.getObj("refine")
    refine.setValue(dep_id, "entry_id", 0)
    reflns = op.dc0.getObj("reflns")
    reflns.setValue(dep_id, "entry_id", 0)
    logger.info("update entry_id OK")

    # update _diffrn_measurement.rotation_mode
    diffrn_measurement = op.dc0.getObj("diffrn_measurement")
    if diffrn_measurement.getValue("rotation_mode", 0).strip() in ("", "?", "."):
        if d_ed_type["aggregation_state"] == "3D ARRAY":
            if dep_id in ("D_1000160238", "D_1292102979", "D_1292102995"):
                diffrn_measurement.setValue("stepwise", "rotation_mode", 0)
            else:
                diffrn_measurement.setValue("rotation", "rotation_mode", 0)
        else:
            diffrn_measurement.setValue("stepwise", "rotation_mode", 0)
    logger.info("update rotation mode OK")       
    
    # write temperary file for verification
    if not op.writeTempCheck(temp_folder=DATA_TEMP_DIR):  
        logger.error('failed to write temparary file for %s', dep_id)
        return False
    logger.info("wrote temp file OK")

    # kill WFE only on entry that can be successfully updated
    if b_killWF:
        op.killWF()
        logger.info("killed WF OK")

    # write output file
    if not op.write(fp_out, b_first=b_first):  # write file to destination
        logger.error('failed to write output file %s', fp_out)
        return False

    # verify output file
    if not os.path.isfile(fp_out):
        logger.error('failed to access output file %s', fp_out)
        return False
    logger.info("wrote output file OK")

    return True


def main():
    d_par_one = {}
    d_par_one["dep_id"] = "D_1000288020"
    fn = "D_1000288020_model_P1.cif.V26"
    # d_par_one["dep_id"] = "D_1000306314"
    # fn = "D_1000306314_model_P1.cif.V7"
    d_par_one["fp_in"] = os.path.join(TEST_DATA_DIR, fn)
    d_par_one["fp_out"] = os.path.join(DATA_TEMP_DIR, fn)
    d_par_one["ref_cif"] = os.path.join(DATA_SUPPORT_DIR, "empty-data-categories.cif")
    d_par_one["b_killWF"] = False
    d_par_one["b_first"] = False
    d_par_one["mapping"] = os.path.join(DATA_SUPPORT_DIR, "mapping_items_em_ed")
    d_par_one["d_ed_type"] = {"aggregation_state": "3D ARRAY", "serial": ""}
    # d_par_one["pdb_id"] = "XXXX"
    updateOne(d_par_one)
    
    
if __name__ == "__main__":
    main()

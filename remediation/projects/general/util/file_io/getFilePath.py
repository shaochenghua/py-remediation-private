import os
import logging
logger = logging.getLogger(__name__)

try:
    from wwpdb.utils.config.ConfigInfo import ConfigInfo,getSiteId
    from wwpdb.io.locator.PathInfo import PathInfo
except ModuleNotFoundError:
    print("OneDep enviroment has not been invoked, run local unit test only")
    pass


def getFilePath(dep_id, site_id, test_folder=None, file_type="model_cif"):
    try:
        if site_id:
            onedep_path = PathInfo(siteId=site_id)  #specify site id
        else:
            onedep_path = PathInfo()  #use the server site id
    except Exception as e:
        logger.warning("OneDep module PathInfo doesn't work, please make sure the archive file is accessible")
        return (None, None)
    try:
        if file_type == "model_cif":
            filepath_in = onedep_path.getModelPdbxFilePath(dep_id)
        elif file_type == "sf_cif":
            filepath_in = onedep_path.getStructureFactorsPdbxFilePath(dep_id)
    except Exception as e:
        logger.error("cannot find filepath for %s" % dep_id)
        return (None, None)
    
    if not os.path.isfile(filepath_in):
        return (None, None)
    
    if test_folder:
        filename = filepath_in.split('/')[-1]
        filepath_out = os.path.join(test_folder, filename)
    else:
        if file_type == "model_cif":
            filepath_out = onedep_path.getModelPdbxFilePath(dep_id, versionId="next")
        elif file_type == "sf_cif":
            filepath_out = onedep_path.getStructureFactorsPdbxFilePath(dep_id, versionId="next")

    return (filepath_in, filepath_out)

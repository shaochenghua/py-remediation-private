"""Converts PRD audit process site from PDBe to PDBE

This saves the PRDs locally, and then they were committed manually to CVS
"""

import sys
from datetime import datetime

from wwpdb.io.file.mmCIFUtil import mmCIFUtil
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

# Local import
sys.path.append("../../../")
from remediation.utils.ligand import get_prd_path


def run():
    """Runs main function of standalone script"""

    # Get site OneDep config info
    cICommon = ConfigInfoAppCommon()

    # Set input data
    cat_name = "pdbx_prd_audit"
    item_name = "processing_site"
    date = str(datetime.today().strftime("%Y-%m-%d"))

    # Get PRDs with error
    sql_query = """
    SELECT DISTINCT pa.prd_id
    FROM prdv4.pdbx_prd_audit pa
    WHERE BINARY pa.processing_site = 'PDBe'
    ORDER BY pa.prd_id
    """

    sql_results = WfDbApi().runSelectSQL(sql_query)
    prd_id_list = [item for sublist in sql_results for item in sublist]

    for prd_id in prd_id_list:
        prd_path = get_prd_path(prd_id, cICommon)

        cif_obj = mmCIFUtil(filePath=prd_path)
        audit_cat = cif_obj.GetValue(cat_name)

        i = 0
        for row in audit_cat:
            if row[item_name] == "PDBe":
                cif_obj.UpdateSingleRowValue(cat_name, item_name, i, "PDBE")
            i += 1

        # Add new audit row
        new_audit_line = [
            {
                "prd_id": prd_id,
                "date": date,
                "processing_site": "PDBE",
                "action_type": "Modify audit",
                "annotator": "MGB",
                "details": "?",
            }
        ]
        cif_obj.InsertData(cat_name, new_audit_line)

        cif_obj.WriteCif(outputFilePath=prd_id + ".cif")


if __name__ == "__main__":
    run()

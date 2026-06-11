"""From annotation spreadsheet, performs atom renaming on prd files

Processing steps:
- Reads atom_mapping_applied.csv from the CCD step (not the original atom_mapping.csv)
- Evaluates each mapping row before writing PRD / PRDCC files
- Obtains list of all PRDs containing CCDs with atom name changes
- Updates PRD and PRDCC files when remediation is required
- Writes per-atom detail and per-PRD summary files

"""

import argparse
import logging
import os
import sys
from datetime import datetime

import gemmi
import pandas as pd
from wwpdb.io.file.mmCIFUtil import mmCIFUtil
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

import path_setup  # noqa: F401
from remediation.utils.ligand import get_prd_path, get_prdcc_path
from remediation.utils.parse import gemmi_mmcif_category_to_df

from audit_config import (
    AUDIT_ACTION_TYPE,
    AUDIT_ANNOTATOR,
    AUDIT_DETAILS,
    AUDIT_PROCESSING_SITE,
)
from entry_rename_eval import (
    ENTRY_SKIPPED_COMPLETE,
    ENTRY_SKIPPED_CONFLICT,
    ENTRY_UPDATED,
    apply_entry_renames,
    evaluate_entry_renames,
    merge_entry_plans,
    summarise_entry_plan,
)
from mapping_config import ATOM_MAPPING_APPLIED, load_applied_mapping

LOG_DIR = "data/logs"
DETAIL_CSV = "data/output_summaries/atom_rename_prd_detail.csv"
SUMMARY_CSV = "data/output_summaries/atom_rename_prd_summary.csv"


def setup_logging():
    os.makedirs(LOG_DIR, exist_ok=True)
    log_path = os.path.join(LOG_DIR, "update_atom_names_in_prds.log")

    log_format = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(funcName)s - %(message)s"
    )

    logger = logging.getLogger("atom_renaming.prd")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(log_format)
    logger.addHandler(stream_handler)

    file_handler = logging.FileHandler(log_path, mode="a")
    file_handler.setFormatter(log_format)
    logger.addHandler(file_handler)

    return logger


def _log_plan(logger, plan):
    logger.info(
        "PRD %s %s evaluation:",
        plan["entry_id"],
        plan["file_type"],
    )
    for record in plan["atom_rows"]:
        if record["status"] == "not_in_entry":
            continue
        logger.info(
            "  %s %s -> %s: %s (%s) [old=%s new=%s]",
            record["comp_id"],
            record["atom_id"],
            record["new_atom_id"],
            record["status"],
            record["reason"],
            record["occurrences_old"],
            record["occurrences_new"],
        )
    for reason in plan["blocking_reasons"]:
        logger.warning("  blocking: %s", reason)


def _file_status_from_plan(plan):
    if plan["can_update"]:
        return ENTRY_UPDATED
    if plan["skip_complete"]:
        return ENTRY_SKIPPED_COMPLETE
    return ENTRY_SKIPPED_CONFLICT


def update_prd_audit(gemmi_obj, site, action_type, annotator, details):
    prd_audit_df = gemmi_mmcif_category_to_df(gemmi_obj, "_pdbx_prd_audit.")
    prd_audit_cols = list(prd_audit_df.columns)

    prd_id = gemmi_obj.find_value("_pdbx_reference_molecule.prd_id")
    date = str(datetime.today().strftime("%Y-%m-%d"))

    new_row = pd.DataFrame(
        [
            {
                "prd_id": prd_id,
                "date": date,
                "processing_site": site,
                "action_type": action_type,
                "annotator": annotator,
                "details": details,
            }
        ],
        columns=prd_audit_cols,
    )

    prd_audit_df = pd.concat([prd_audit_df, new_row])

    table = gemmi_obj.find_mmcif_category("_pdbx_prd_audit.")
    table_loc = gemmi_obj.get_index("_pdbx_prd_audit.prd_id")
    table.erase()

    gemmi_obj.init_mmcif_loop("_pdbx_prd_audit", prd_audit_cols)
    loop = gemmi_obj.find_loop("_pdbx_prd_audit.prd_id").get_loop()
    loop.set_all_values(prd_audit_df.to_numpy().transpose())

    table_loc_new = gemmi_obj.get_index("_pdbx_prd_audit.prd_id")
    gemmi_obj.move_item(table_loc_new, table_loc)


def update_prd_file(file_type, prd_id, df_atom_names_to_fix, cICommon, logger):
    """Evaluate and update a PRD or PRDCC file when required."""

    if file_type not in ["PRD", "PRDCC"]:
        raise ValueError("File name does not match accepted type")

    if file_type == "PRD":
        file_path = get_prd_path(prd_id, cICommon)
    else:
        file_path = get_prdcc_path(prd_id, cICommon)

    empty_plan = {
        "entry_id": prd_id,
        "file_type": file_type,
        "can_update": False,
        "skip_complete": True,
        "atom_rows": [],
        "blocking_reasons": [],
    }

    if not os.path.exists(file_path):
        return "N", empty_plan

    gemmi_obj = gemmi.cif.read(file_path)
    df_categories_to_update = pd.read_csv(
        os.path.join(
            "data/cif_items_to_update",
            f"{file_type}_items_to_update.csv",
        )
    )

    block_plans = []
    for block in gemmi_obj:
        block_plans.append(
            evaluate_entry_renames(
                block,
                df_categories_to_update,
                df_atom_names_to_fix,
                prd_id,
                file_type,
            )
        )
    plan = merge_entry_plans(block_plans)
    _log_plan(logger, plan)

    if plan["can_update"]:
        logger.info("PRD %s %s: applying renames", prd_id, file_type)
        for block in gemmi_obj:
            apply_entry_renames(block, df_categories_to_update, df_atom_names_to_fix)

        if file_type == "PRD":
            update_prd_audit(
                gemmi_obj[0],
                AUDIT_PROCESSING_SITE,
                AUDIT_ACTION_TYPE,
                AUDIT_ANNOTATOR,
                AUDIT_DETAILS,
            )

        output_path = f"data/updated_prds/{file_type}_{prd_id[4:]}.cif"
        gemmi_obj.write_file(output_path, gemmi.cif.Style.Aligned)

        cif_obj = mmCIFUtil(filePath=output_path)
        cif_obj.WriteCif(outputFilePath=output_path)
        logger.info("PRD %s %s: written to %s", prd_id, file_type, output_path)
        return "Y", plan

    if plan["skip_complete"]:
        logger.info("PRD %s %s: no update required", prd_id, file_type)
    else:
        logger.warning("PRD %s %s: not updated due to conflict(s)", prd_id, file_type)

    return "N", plan


def run(mapping_path=ATOM_MAPPING_APPLIED):
    logger = setup_logging()
    logger.info("Starting PRD atom renaming")

    cICommon = ConfigInfoAppCommon()
    os.makedirs("data/updated_prds", exist_ok=True)
    os.makedirs(os.path.dirname(SUMMARY_CSV), exist_ok=True)

    na_values = [""]
    df_ann = load_applied_mapping(logger, mapping_path=mapping_path, na_values=na_values)

    df_name_changes = df_ann[df_ann["atom_id"] != df_ann["new_atom_id"]]
    df_name_changes = df_name_changes[
        ["comp_id", "atom_id", "new_atom_id"]
    ].drop_duplicates()

    set_ccds_with_name_changes = set(df_ann["comp_id"].astype(str).unique().tolist())
    if len(set_ccds_with_name_changes) == 0:
        logger.info("No comp_id values in applied mapping; finishing without PRD updates")
        pd.DataFrame(columns=["prd_id", "prd_updated", "prdcc_updated"]).to_csv(
            SUMMARY_CSV, index=False
        )
        pd.DataFrame().to_csv(DETAIL_CSV, index=False)
        return

    ccd_list_str = "(" + str(set_ccds_with_name_changes)[1:-1] + ")"

    query_get_prds = """
SELECT DISTINCT t3.*
FROM (
SELECT DISTINCT
    cca.pdbx_component_comp_id AS comp_id,
    cca.comp_id AS prd_id
FROM
    prdv4.chem_comp_atom cca
WHERE
    cca.pdbx_component_comp_id IN {}
UNION
SELECT DISTINCT
    preps.mon_id AS comp_id,
    preps.prd_id AS prd_id
FROM
    prdv4.pdbx_reference_entity_poly_seq preps
WHERE
    preps.mon_id IN {}
) t3
    """.format(
        ccd_list_str, ccd_list_str
    )

    sql_prd_results = WfDbApi().runSelectSQL(query_get_prds)
    df_sql_get_prds = pd.DataFrame(
        sql_prd_results,
        columns=["comp_id", "prd_id"],
    )

    list_prds_to_fix = df_sql_get_prds["prd_id"].unique().tolist()
    logger.info("Loaded %s PRD(s) to process", len(list_prds_to_fix))

    if len(list_prds_to_fix) == 0:
        logger.info(
            "No PRD(s) reference mapped comp_id(s); finishing without PRD updates"
        )
        pd.DataFrame(columns=["prd_id", "prd_updated", "prdcc_updated"]).to_csv(
            SUMMARY_CSV, index=False
        )
        pd.DataFrame().to_csv(DETAIL_CSV, index=False)
        logger.info("Wrote per-atom detail to %s", DETAIL_CSV)
        logger.info("Wrote PRD summary to %s", SUMMARY_CSV)
        return

    detail_rows = []
    summary_rows = []

    for i, prd_id in enumerate(list_prds_to_fix, start=1):
        logger.info("Processing PRD %s (%s/%s)", prd_id, i, len(list_prds_to_fix))

        comp_ids_to_fix_in_prd = df_sql_get_prds.loc[
            df_sql_get_prds["prd_id"] == prd_id, "comp_id"
        ].tolist()

        atom_names_to_fix_in_prd = df_name_changes[
            df_name_changes["comp_id"].isin(comp_ids_to_fix_in_prd)
        ]

        prd_updated, prd_plan = update_prd_file(
            "PRD", prd_id, atom_names_to_fix_in_prd, cICommon, logger
        )
        prdcc_updated, prdcc_plan = update_prd_file(
            "PRDCC", prd_id, atom_names_to_fix_in_prd, cICommon, logger
        )

        detail_rows.extend(prd_plan["atom_rows"])
        detail_rows.extend(prdcc_plan["atom_rows"])

        summary_rows.append(
            {
                "prd_id": prd_id,
                "prd_updated": prd_updated,
                "prdcc_updated": prdcc_updated,
                "prd_status": _file_status_from_plan(prd_plan),
                "prdcc_status": _file_status_from_plan(prdcc_plan),
                **{
                    f"prd_{key}": value
                    for key, value in summarise_entry_plan(prd_plan).items()
                    if key not in ("entry_id", "file_type")
                },
            }
        )

    pd.DataFrame(detail_rows).to_csv(DETAIL_CSV, index=False)
    pd.DataFrame(summary_rows).to_csv(SUMMARY_CSV, index=False)
    logger.info("Wrote per-atom detail to %s", DETAIL_CSV)
    logger.info("Wrote PRD summary to %s", SUMMARY_CSV)


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()
    cmd_parser.add_argument(
        "--mapping",
        default=ATOM_MAPPING_APPLIED,
        help="Applied atom mapping CSV from CCD step (default: %(default)s)",
    )
    cmd_args = cmd_parser.parse_args()
    run(mapping_path=cmd_args.mapping)

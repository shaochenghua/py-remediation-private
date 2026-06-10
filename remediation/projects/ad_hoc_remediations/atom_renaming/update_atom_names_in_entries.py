"""From annotation spreadsheet, performs atom renaming on entry files

Processing steps:
- Reads atom_mapping_applied.csv from the CCD step (not the original atom_mapping.csv)
- Sets the entry statuses to include
- Obtains list of all entries containing CCDs with atom name changes
- Check all entries are uncompressed
- For each entry, evaluates atom rename mapping per file type
- Skips file output when mapping is already satisfied or conflicts remain
- Updates atom names in mmCIF file when remediation is required
- If entry is NMR, updates CS/STR/MR files
- Writes per-atom detail and per-entry summary files

"""

import argparse
import glob
import logging
import os
import sys

import gemmi
import pandas as pd
from wwpdb.io.file.mmCIFUtil import mmCIFUtil
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

# Local import
sys.path.append("../../../")
from remediation.utils.checks import check_entries_uncompressed
from remediation.utils.mmcif import mmcifHandling

from entry_rename_eval import (
    ENTRY_SKIPPED_COMPLETE,
    ENTRY_SKIPPED_CONFLICT,
    ENTRY_SKIPPED_NO_FILE,
    ENTRY_UPDATED,
    apply_entry_renames,
    apply_mr_renames,
    evaluate_entry_renames,
    evaluate_mr_renames,
    merge_entry_plans,
    summarise_entry_plan,
)
from mapping_config import ATOM_MAPPING_APPLIED, load_applied_mapping

LOG_DIR = "data/logs"
DETAIL_CSV = "data/output_summaries/atom_rename_entry_detail.csv"
SUMMARY_CSV = "data/output_summaries/atom_rename_entry_summary.csv"


def setup_logging():
    os.makedirs(LOG_DIR, exist_ok=True)
    log_path = os.path.join(LOG_DIR, "update_atom_names_in_entries.log")

    log_format = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(funcName)s - %(message)s"
    )

    logger = logging.getLogger("atom_renaming.entry")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(log_format)
    logger.addHandler(stream_handler)

    file_handler = logging.FileHandler(log_path, mode="w")
    file_handler.setFormatter(log_format)
    logger.addHandler(file_handler)

    return logger


def _log_plan(logger, plan):
    logger.info(
        "Entry %s %s evaluation:",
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


def _file_status_from_plan(plan, file_exists):
    if not file_exists:
        return ENTRY_SKIPPED_NO_FILE
    if plan["can_update"]:
        return ENTRY_UPDATED
    if plan["skip_complete"]:
        return ENTRY_SKIPPED_COMPLETE
    return ENTRY_SKIPPED_CONFLICT


def update_cif_file(file_type, entry_id, df_atom_names_to_fix, logger):
    """Find CIF file with entry ID, evaluate and update atom names when required."""

    file_formats_dict = {
        "MMCIF": f"{entry_id}_model_P*.cif.V*",
        "STR": f"{entry_id}_nmr-data-str_P*.cif.V*",
        "CS": f"{entry_id}_cs_P*.cif.V*",
    }

    if file_type in ["MMCIF", "STR", "CS"]:
        ch = mmcifHandling(depID=entry_id)
        archive_path = ch.get_archive_path()
    else:
        raise ValueError("File name does not match accepted type")

    files = glob.glob(os.path.join(archive_path, file_formats_dict[file_type]))
    if len(files) == 0:
        ch.remove_working_path()
        if file_type == "MMCIF":
            raise FileNotFoundError(
                f"mmCIF file for {entry_id} not found, check it's uncompressed"
            )
        empty_plan = {
            "entry_id": entry_id,
            "file_type": file_type,
            "can_update": False,
            "skip_complete": True,
            "atom_rows": [],
            "blocking_reasons": [],
        }
        return _file_status_from_plan(empty_plan, file_exists=False), empty_plan

    if file_type == "MMCIF":
        file_path = ch.copy_latest_model_to_working()
    elif file_type == "STR":
        file_path = ch.copy_latest_str_to_working()
    elif file_type == "CS":
        file_path = ch.copy_latest_cs_to_working()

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
                entry_id,
                file_type,
            )
        )
    plan = merge_entry_plans(block_plans)
    _log_plan(logger, plan)

    file_status = _file_status_from_plan(plan, file_exists=True)

    if plan["can_update"]:
        logger.info("Entry %s %s: applying renames", entry_id, file_type)
        for block in gemmi_obj:
            apply_entry_renames(block, df_categories_to_update, df_atom_names_to_fix)

        output_path = f"data/updated_entries/{entry_id}_{file_type}.cif.NEW"
        gemmi_obj.write_file(output_path, gemmi.cif.Style.Aligned)

        cif_obj = mmCIFUtil(filePath=output_path)
        cif_obj.WriteCif(outputFilePath=output_path)
        logger.info("Entry %s %s: written to %s", entry_id, file_type, output_path)
    elif plan["skip_complete"]:
        logger.info(
            "Entry %s %s: no update required; mapping already satisfied",
            entry_id,
            file_type,
        )
    else:
        logger.warning(
            "Entry %s %s: not updated due to conflict(s)",
            entry_id,
            file_type,
        )

    ch.remove_working_path()
    return file_status, plan


def update_mr_file(entry_id, df_atom_names_to_fix, logger):
    """Find MR file with entry ID, evaluate and update atom names when required."""

    ch = mmcifHandling(depID=entry_id)
    file_format = f"{entry_id}_mr_P*.mr.V*"
    archive_path = ch.get_archive_path()

    files = glob.glob(os.path.join(archive_path, file_format))
    if len(files) == 0:
        ch.remove_working_path()
        empty_plan = {
            "entry_id": entry_id,
            "file_type": "MR",
            "can_update": False,
            "skip_complete": True,
            "atom_rows": [],
            "blocking_reasons": [],
        }
        return _file_status_from_plan(empty_plan, file_exists=False), empty_plan

    file_path = ch.copy_latest_mr_to_working()
    with open(file_path) as mr_file:
        file_text = mr_file.read()

    plan = evaluate_mr_renames(file_text, df_atom_names_to_fix, entry_id)
    _log_plan(logger, plan)
    file_status = _file_status_from_plan(plan, file_exists=True)
    new_file_path = f"data/updated_entries/{entry_id}_MR.mr.NEW"

    if plan["can_update"]:
        logger.info("Entry %s MR: applying renames", entry_id)
        new_text, changed = apply_mr_renames(file_text, df_atom_names_to_fix)
        if changed:
            with open(new_file_path, "w") as new_file:
                new_file.write(new_text)
            logger.info("Entry %s MR: written to %s", entry_id, new_file_path)
        else:
            file_status = ENTRY_SKIPPED_COMPLETE
    elif plan["skip_complete"]:
        logger.info("Entry %s MR: no update required", entry_id)
    else:
        logger.warning("Entry %s MR: not updated due to conflict(s)", entry_id)

    ch.remove_working_path()
    return file_status, plan


def run(mapping_path=ATOM_MAPPING_APPLIED):
    """Runs main function of standalone script."""

    logger = setup_logging()
    logger.info("Starting entry atom renaming")

    os.makedirs("data/updated_entries", exist_ok=True)
    os.makedirs(os.path.dirname(DETAIL_CSV), exist_ok=True)

    na_values = [""]
    status_to_include = [
        "REL",
        "AUTH",
        "HOLD",
        "HPUB",
        "REFI",
        "WAIT",
        "POLC",
        "PROC",
        "REPL",
    ]

    df_ann = load_applied_mapping(logger, mapping_path=mapping_path, na_values=na_values)

    df_name_changes = df_ann[df_ann["atom_id"] != df_ann["new_atom_id"]]
    df_name_changes = df_name_changes[
        ["comp_id", "atom_id", "new_atom_id"]
    ].drop_duplicates()

    set_ccds_with_name_changes = set(df_ann["comp_id"].astype(str).unique().tolist())
    if len(set_ccds_with_name_changes) == 0:
        logger.info("No comp_id values in applied mapping; finishing without entry updates")
        pd.DataFrame(
            columns=[
                "entry_id",
                "status",
                "mmcif_status",
                "str_status",
                "cs_status",
                "mr_status",
            ]
        ).to_csv(SUMMARY_CSV, index=False)
        pd.DataFrame().to_csv(DETAIL_CSV, index=False)
        return

    ccd_list_str = "(" + str(set_ccds_with_name_changes)[1:-1] + ")"

    query_get_entries = """
SELECT
    a.id AS comp_id,
    a.structure_id,
    UPPER(b.exp_method) as exp_method,
    UPPER(b.status_code) as status_code,
    b.process_site
FROM
    da_internal.chem_comp a,
    da_internal.rcsb_status b
WHERE
    a.structure_id = b.structure_id
    AND a.id IN {}
""".format(
        ccd_list_str
    )

    sql_entry_results = WfDbApi().runSelectSQL(query_get_entries)
    df_sql_get_entries = pd.DataFrame(
        sql_entry_results,
        columns=["comp_id", "structure_id", "exp_method", "status_code", "process_site"],
    )

    df_entries_to_fix = df_sql_get_entries[
        df_sql_get_entries["status_code"].isin(status_to_include)
    ]
    list_entries_to_fix = df_entries_to_fix["structure_id"].unique().tolist()

    check_entries_uncompressed(list_entries_to_fix)
    logger.info("Loaded %s entries to process", len(list_entries_to_fix))

    detail_rows = []
    summary_rows = []

    for i, entry_id in enumerate(list_entries_to_fix, start=1):
        logger.info("Processing entry %s (%s/%s)", entry_id, i, len(list_entries_to_fix))

        entry_status = df_entries_to_fix.loc[
            df_entries_to_fix["structure_id"] == entry_id, "status_code"
        ].tolist()[0]

        comp_ids_to_fix_in_entry = df_entries_to_fix.loc[
            df_entries_to_fix["structure_id"] == entry_id, "comp_id"
        ].tolist()

        atom_names_to_fix_in_entry = df_name_changes[
            df_name_changes["comp_id"].isin(comp_ids_to_fix_in_entry)
        ]

        mmcif_status, mmcif_plan = update_cif_file(
            "MMCIF", entry_id, atom_names_to_fix_in_entry, logger
        )
        str_status, str_plan = update_cif_file(
            "STR", entry_id, atom_names_to_fix_in_entry, logger
        )
        cs_status, cs_plan = update_cif_file(
            "CS", entry_id, atom_names_to_fix_in_entry, logger
        )
        mr_status, mr_plan = update_mr_file(entry_id, atom_names_to_fix_in_entry, logger)

        for plan in (mmcif_plan, str_plan, cs_plan, mr_plan):
            detail_rows.extend(plan["atom_rows"])

        summary_rows.append(
            {
                "entry_id": entry_id,
                "status": entry_status,
                "mmcif_status": mmcif_status,
                "str_status": str_status,
                "cs_status": cs_status,
                "mr_status": mr_status,
                **{
                    f"mmcif_{key}": value
                    for key, value in summarise_entry_plan(mmcif_plan).items()
                    if key not in ("entry_id", "file_type")
                },
            }
        )

    detail_df = pd.DataFrame(detail_rows)
    summary_df = pd.DataFrame(summary_rows).sort_values(by="entry_id")

    detail_df.to_csv(DETAIL_CSV, index=False)
    summary_df.to_csv(SUMMARY_CSV, index=False)

    logger.info("Wrote per-atom detail to %s", DETAIL_CSV)
    logger.info("Wrote per-entry summary to %s", SUMMARY_CSV)


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()
    cmd_parser.add_argument(
        "--mapping",
        default=ATOM_MAPPING_APPLIED,
        help="Applied atom mapping CSV from CCD step (default: %(default)s)",
    )
    cmd_args = cmd_parser.parse_args()
    run(mapping_path=cmd_args.mapping)

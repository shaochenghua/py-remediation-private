"""From annotation spreadsheet, updates atom naming in CCD files

Processing steps:
- Reads the annotation CSV file
- It checks for any comments and empty cells in the annotation spreadsheet
- If required it downloads the CCD file
- For each CCD in this file:
    - Evaluates whether all mapping rows can be applied (handles prior manual edits)
    - Skips the CCD without writing when conflicts remain
    - Updates atom naming when the full mapping is applicable
        - Needs to update both chem_comp_atom and chem_comp_bond
    - Adds audit data
    - Saves CCD file in new directory
    - Logs per-atom outcomes and per-CCD summary
    - Writes atom_mapping_applied.csv for the entry update step (pt4)

Args:
    --no_warn: Ignore critical warnings

"""

import argparse
import logging
import os
import sys

import gemmi
import pandas as pd
from wwpdb.io.file.mmCIFUtil import mmCIFUtil
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../")
from remediation.utils.ligand import get_ccd_path

from audit_config import (
    AUDIT_ACTION_TYPE,
    AUDIT_ANNOTATOR,
    AUDIT_DETAILS,
    AUDIT_PROCESSING_SITE,
)
from ccd_rename_eval import (
    CCD_SKIPPED_COMPLETE,
    CCD_SKIPPED_CONFLICT,
    CCD_SKIPPED_NO_MAPPING,
    CCD_UPDATED,
    evaluate_ccd_renames,
    summarise_plan,
    update_chem_comp_atom,
    update_chem_comp_audit,
    update_chem_comp_bond,
    update_modified_date,
)
from mapping_config import ATOM_MAPPING_SOURCE, write_applied_mapping

LOG_DIR = "data/logs"
DETAIL_CSV = "data/output_summaries/atom_rename_ccd_detail.csv"
SUMMARY_CSV = "data/output_summaries/atom_rename_ccd_summary.csv"


def setup_logging():
    """Configure console and file logging for the CCD update run."""

    os.makedirs(LOG_DIR, exist_ok=True)
    log_path = os.path.join(LOG_DIR, "update_atom_naming_in_ccds.log")

    log_format = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(funcName)s - %(message)s"
    )

    logger = logging.getLogger("atom_renaming.ccd")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(log_format)
    logger.addHandler(stream_handler)

    file_handler = logging.FileHandler(log_path, mode="w")
    file_handler.setFormatter(log_format)
    logger.addHandler(file_handler)

    return logger


def validate_new_alt_atom_ids(gemmi_obj, ccd_df, comp_id):
    """Backward-compatible validation wrapper around evaluate_ccd_renames."""

    plan = evaluate_ccd_renames(gemmi_obj, ccd_df, comp_id)
    if plan["blocking_reasons"]:
        raise ValueError(plan["blocking_reasons"][0])


def _log_plan(logger, plan):
    comp_id = plan["comp_id"]
    logger.info("CCD %s evaluation:", comp_id)
    for record in plan["atom_rows"]:
        logger.info(
            "  %s -> %s: %s (%s)",
            record["atom_id"],
            record["new_atom_id"],
            record["status"],
            record["reason"],
        )
    for reason in plan["blocking_reasons"]:
        logger.warning("  blocking: %s", reason)


def update_ccds(cICommon, comp_ids, ann_df, logger):
    """Update all CCDs with new atom naming

    This is performed in-place with the output written to disk.

    Args:
        cICommon (obj): Config info obj
        comp_ids (list): list of all comp_id values annotated with updated atom names
        ann_df (pd.DataFrame): DF containing atom mapping annotation data
        logger (logging.Logger): Logger for run output
    """

    os.makedirs("data/updated_ccds", exist_ok=True)
    os.makedirs(os.path.dirname(DETAIL_CSV), exist_ok=True)

    detail_rows = []
    summary_rows = []

    for comp_id in comp_ids:
        logger.info("Processing CCD %s", comp_id)
        ccd_df = ann_df.loc[ann_df["comp_id"] == comp_id].copy()

        if len(ccd_df) == 0:
            logger.warning("CCD %s: no mapping rows found; skipping", comp_id)
            summary_rows.append(
                {
                    "comp_id": comp_id,
                    "ccd_status": CCD_SKIPPED_NO_MAPPING,
                    "message": "no mapping rows for comp_id",
                    **{
                        key: 0
                        for key in (
                            "will_rename",
                            "will_update_alt",
                            "already_applied",
                            "already_correct",
                            "no_change",
                            "conflicts",
                        )
                    },
                }
            )
            continue

        ccd_path = get_ccd_path(comp_id, cICommon)
        logger.info("CCD %s: reading %s", comp_id, ccd_path)
        gemmi_ccd = gemmi.cif.read(ccd_path)[-1]

        plan = evaluate_ccd_renames(gemmi_ccd, ccd_df, comp_id)
        _log_plan(logger, plan)
        counts = summarise_plan(plan)
        detail_rows.extend(plan["atom_rows"])

        if plan["can_update"]:
            logger.info(
                "CCD %s: applying %s rename(s) and %s alt update(s)",
                comp_id,
                counts["will_rename"],
                counts["will_update_alt"],
            )
            update_chem_comp_atom(gemmi_ccd, ccd_df)
            update_chem_comp_bond(gemmi_ccd, ccd_df)
            update_modified_date(gemmi_ccd)
            update_chem_comp_audit(
                gemmi_ccd,
                AUDIT_PROCESSING_SITE,
                AUDIT_ACTION_TYPE,
                AUDIT_ANNOTATOR,
                AUDIT_DETAILS,
            )

            output_path = f"data/updated_ccds/{comp_id}.cif"
            gemmi_ccd.write_file(output_path, gemmi.cif.Style.Aligned)

            cif_obj = mmCIFUtil(filePath=output_path)
            cif_obj.WriteCif(outputFilePath=output_path)

            logger.info("CCD %s: written to %s", comp_id, output_path)
            summary_rows.append(
                {
                    **counts,
                    "ccd_status": CCD_UPDATED,
                    "message": "mapping applied",
                }
            )
            continue

        if plan["skip_complete"]:
            logger.info(
                "CCD %s: no update required; mapping already satisfied or only "
                "identity rows remain",
                comp_id,
            )
            summary_rows.append(
                {
                    **counts,
                    "ccd_status": CCD_SKIPPED_COMPLETE,
                    "message": "no changes required",
                }
            )
            continue

        logger.warning(
            "CCD %s: not updated due to %s conflict(s); see detail log",
            comp_id,
            counts["conflicts"],
        )
        summary_rows.append(
            {
                **counts,
                "ccd_status": CCD_SKIPPED_CONFLICT,
                "message": "; ".join(plan["blocking_reasons"]),
            }
        )

    detail_df = pd.DataFrame(detail_rows)
    summary_df = pd.DataFrame(summary_rows).sort_values(by="comp_id")

    detail_df.to_csv(DETAIL_CSV, index=False)
    summary_df.to_csv(SUMMARY_CSV, index=False)

    logger.info("Wrote per-atom detail to %s", DETAIL_CSV)
    logger.info("Wrote per-CCD summary to %s", SUMMARY_CSV)
    logger.info(
        "CCD run complete: %s updated, %s skipped (conflict), %s skipped (complete)",
        len(summary_df[summary_df["ccd_status"] == CCD_UPDATED]),
        len(summary_df[summary_df["ccd_status"] == CCD_SKIPPED_CONFLICT]),
        len(summary_df[summary_df["ccd_status"] == CCD_SKIPPED_COMPLETE]),
    )

    write_applied_mapping(ann_df, summary_df, logger)


def run(
    no_warn=False,
):
    """Runs main function of standalone script

    Args:
        no_warn (bool): When True, skip all critical warnings about the input dataset

    Returns:
        CCD files: Containing updated atom naming

    """

    logger = setup_logging()
    logger.info("Starting CCD atom renaming")

    cICommon = ConfigInfoAppCommon()

    na_values = [""]

    annotation_df = pd.read_csv(
        ATOM_MAPPING_SOURCE,
        na_values=na_values,
        keep_default_na=False,
    )

    if "new_alt_atom_id" not in annotation_df.columns:
        annotation_df["new_alt_atom_id"] = annotation_df["new_atom_id"]
    else:
        annotation_df["new_alt_atom_id"] = annotation_df["new_alt_atom_id"].fillna(
            annotation_df["new_atom_id"]
        )

    comp_ids = annotation_df["comp_id"].dropna().unique().tolist()

    annotation_df = annotation_df.dropna(axis=0, how="all")

    if (not no_warn) and (
        "comments" in annotation_df.columns
        and not pd.isnull(annotation_df["comments"]).all()
    ):
        raise ValueError("Unresolved issues in the annotation comments")

    any_missing_annotation = (
        annotation_df[
            [
                "comp_id",
                "atom_id",
                "new_atom_id",
            ]
        ]
        .isnull()
        .values.any()
    )

    if (not no_warn) and any_missing_annotation:
        raise ValueError("Annotation dataset is incomplete and contains empty cells")

    logger.info("Loaded mapping for %s CCD(s)", len(comp_ids))
    update_ccds(cICommon, comp_ids, annotation_df, logger)


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()

    cmd_parser.add_argument(
        "--no_warn",
        help="Ignores critical warnings",
        action="store_true",
    )

    cmd_args = cmd_parser.parse_args()

    run(
        no_warn=cmd_args.no_warn,
    )

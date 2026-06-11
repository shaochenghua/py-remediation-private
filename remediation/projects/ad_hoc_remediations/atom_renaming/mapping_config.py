"""Paths and helpers for atom mapping files across remediation steps."""

import os

import pandas as pd

from ccd_rename_eval import CCD_SKIPPED_COMPLETE, CCD_UPDATED

ATOM_MAPPING_SOURCE = "data/atom_mapping.csv"
ATOM_MAPPING_APPLIED = "data/output_summaries/atom_mapping_applied.csv"

# CCD outcomes that are safe to propagate to deposited entries (pt4).
APPLIED_CCD_STATUSES = (CCD_UPDATED, CCD_SKIPPED_COMPLETE)


def write_applied_mapping(annotation_df, summary_df, logger):
    """Write mapping rows for CCDs that passed CCD remediation (step pt1).

    Includes CCDs that were updated and CCDs already satisfying the mapping
    (skipped_already_complete). Excludes conflict and other failure outcomes.
    """

    os.makedirs(os.path.dirname(ATOM_MAPPING_APPLIED), exist_ok=True)

    if len(summary_df) == 0:
        applied_comp_ids = []
    else:
        applied_comp_ids = (
            summary_df.loc[
                summary_df["ccd_status"].isin(APPLIED_CCD_STATUSES), "comp_id"
            ]
            .astype(str)
            .unique()
            .tolist()
        )

    applied_df = annotation_df[
        annotation_df["comp_id"].astype(str).isin(applied_comp_ids)
    ].copy()
    applied_df.to_csv(ATOM_MAPPING_APPLIED, index=False)

    source_comp_ids = set(annotation_df["comp_id"].astype(str).unique())
    excluded_comp_ids = sorted(source_comp_ids - set(applied_comp_ids))

    logger.info("Wrote applied mapping to %s", ATOM_MAPPING_APPLIED)
    logger.info(
        "Applied mapping: %s comp_id(s), %s row(s)",
        len(applied_comp_ids),
        len(applied_df),
    )
    if excluded_comp_ids:
        logger.warning(
            "Excluded from applied mapping (%s comp_id(s)): %s",
            len(excluded_comp_ids),
            ", ".join(excluded_comp_ids),
        )

    return applied_df


def load_applied_mapping(logger, mapping_path=ATOM_MAPPING_APPLIED, na_values=None):
    """Load the applied mapping produced by update_atom_naming_in_ccds.py."""

    if na_values is None:
        na_values = [""]

    if not os.path.isfile(mapping_path):
        raise FileNotFoundError(
            f"Applied mapping not found at {mapping_path}. "
            "Run update_atom_naming_in_ccds.py first (PDBe pt1)."
        )

    df = pd.read_csv(mapping_path, na_values=na_values, keep_default_na=False)
    df.dropna(axis=0, how="all", inplace=True)

    comp_ids = df["comp_id"].dropna().astype(str).unique().tolist()
    logger.info(
        "Loaded applied mapping from %s: %s comp_id(s), %s row(s)",
        mapping_path,
        len(comp_ids),
        len(df),
    )

    if len(comp_ids) == 0:
        logger.warning(
            "Applied mapping is empty; no CCDs passed step 1 — "
            "entry remediation will not run"
        )

    return df

"""Archive a completed remediation mapping and trim the live pending file.

Creates:
  data/mapping_archive/atom_mapping_<label>.csv — copy of the mapping used
  data/mapping_archive/atom_mapping_<label>.meta.txt — date, comp_ids, trim notes

Also removes comp_id rows from data/atom_mapping.csv when they appear in
atom_mapping_applied.csv (CCD updated or skipped_already_complete). Comp_ids
with skipped_conflict are left in place for a later retry.

Example (after a successful A1IQX smoke test, on laptop with git):

  python archive_remediation_run.py --label A1IQX
"""

import argparse
import os
import shutil
from datetime import date

import pandas as pd

from mapping_config import APPLIED_CCD_STATUSES, ATOM_MAPPING_APPLIED

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MAPPING_SOURCE = os.path.join(SCRIPT_DIR, "data", "atom_mapping.csv")
APPLIED_MAPPING_PATH = os.path.join(SCRIPT_DIR, ATOM_MAPPING_APPLIED)
CCD_SUMMARY_PATH = os.path.join(
    SCRIPT_DIR, "data", "output_summaries", "atom_rename_ccd_summary.csv"
)
MAPPING_ARCHIVE_ROOT = os.path.join(SCRIPT_DIR, "data", "mapping_archive")


def _default_label():
    if not os.path.isfile(MAPPING_SOURCE):
        return "run"
    df = pd.read_csv(MAPPING_SOURCE)
    comp_ids = sorted(df["comp_id"].dropna().astype(str).unique().tolist())
    if len(comp_ids) == 0:
        return "run"
    if len(comp_ids) <= 3:
        return "_".join(comp_ids)
    return f"{len(comp_ids)}_ccds"


def _write_mapping_meta(label, archived_comp_ids, removed_comp_ids):
    meta_path = os.path.join(MAPPING_ARCHIVE_ROOT, f"atom_mapping_{label}.meta.txt")
    with open(meta_path, "w", encoding="utf-8") as meta:
        meta.write(f"label: {label}\n")
        meta.write(f"archived_on: {date.today().isoformat()}\n")
        meta.write(f"comp_ids: {', '.join(archived_comp_ids)}\n")
        meta.write(
            f"removed_from_atom_mapping: {', '.join(removed_comp_ids) or 'none'}\n"
        )


def _comp_ids_passed_ccd_step():
    """Comp_ids that passed pt1 and are safe to drop from the pending mapping."""

    if os.path.isfile(APPLIED_MAPPING_PATH):
        df = pd.read_csv(APPLIED_MAPPING_PATH)
        return set(df["comp_id"].dropna().astype(str).unique().tolist())

    if os.path.isfile(CCD_SUMMARY_PATH):
        df = pd.read_csv(CCD_SUMMARY_PATH)
        mask = df["ccd_status"].isin(APPLIED_CCD_STATUSES)
        return set(df.loc[mask, "comp_id"].dropna().astype(str).unique().tolist())

    return set()


def _trim_atom_mapping(keep_mapping=False):
    """Remove rows for comp_ids that passed CCD remediation from atom_mapping.csv."""

    if keep_mapping:
        return []

    mapping_df = pd.read_csv(MAPPING_SOURCE)
    passed = _comp_ids_passed_ccd_step()
    if not passed:
        print(
            "No atom_mapping_applied.csv or CCD summary found — "
            "atom_mapping.csv left unchanged."
        )
        return []

    in_mapping = set(mapping_df["comp_id"].dropna().astype(str).unique().tolist())
    to_remove = sorted(in_mapping & passed)
    if not to_remove:
        print("No passed comp_id(s) overlap atom_mapping.csv — mapping left unchanged.")
        return []

    remaining = mapping_df[~mapping_df["comp_id"].astype(str).isin(to_remove)]
    remaining.to_csv(MAPPING_SOURCE, index=False)
    print(
        f"Removed {len(mapping_df) - len(remaining)} row(s) for comp_id(s): "
        f"{', '.join(to_remove)} from data/atom_mapping.csv"
    )
    print(
        f"Remaining: {len(remaining)} row(s), "
        f"{remaining['comp_id'].nunique()} comp_id(s)"
    )
    return to_remove


def run(label=None, keep_mapping=False):
    if not os.path.isfile(MAPPING_SOURCE):
        raise FileNotFoundError(f"No {MAPPING_SOURCE} found — nothing to archive.")

    label = label or _default_label()
    os.makedirs(MAPPING_ARCHIVE_ROOT, exist_ok=True)

    mapping_archive_path = os.path.join(
        MAPPING_ARCHIVE_ROOT, f"atom_mapping_{label}.csv"
    )
    if os.path.exists(mapping_archive_path):
        raise FileExistsError(
            f"Mapping archive already exists: {mapping_archive_path}\n"
            "Use a different --label or remove the existing file."
        )

    mapping_df = pd.read_csv(MAPPING_SOURCE)
    archived_comp_ids = sorted(
        mapping_df["comp_id"].dropna().astype(str).unique().tolist()
    )
    shutil.copy2(MAPPING_SOURCE, mapping_archive_path)

    removed_comp_ids = _trim_atom_mapping(keep_mapping=keep_mapping)
    _write_mapping_meta(label, archived_comp_ids, removed_comp_ids)

    print(f"Mapping archive: {mapping_archive_path}")
    return mapping_archive_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Archive completed atom mapping and trim pending atom_mapping.csv."
    )
    parser.add_argument(
        "--label",
        help="Short run name (default: comp_id(s) from atom_mapping.csv, e.g. A1IQX)",
    )
    parser.add_argument(
        "--keep-mapping",
        action="store_true",
        help="Do not remove passed comp_id rows from data/atom_mapping.csv",
    )
    args = parser.parse_args()
    run(label=args.label, keep_mapping=args.keep_mapping)

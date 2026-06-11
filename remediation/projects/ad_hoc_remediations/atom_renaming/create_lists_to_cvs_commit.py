"""Creates lists of CCD, PRD and PRDCC files to commit to CVS."""

import os

import pandas as pd

from ccd_rename_eval import CCD_UPDATED

CCD_SUMMARY_CSV = "data/output_summaries/atom_rename_ccd_summary.csv"
PRD_SUMMARY_CSV = "data/output_summaries/atom_rename_prd_summary.csv"
CCD_LIST_PATH = "data/cvs_to_commit_file_lists/ccd_files.txt"
PRD_LIST_PATH = "data/cvs_to_commit_file_lists/prd_files.txt"
PRDCC_LIST_PATH = "data/cvs_to_commit_file_lists/prdcc_files.txt"

PRD_SUMMARY_COLUMNS = ["prd_id", "prd_updated", "prdcc_updated"]


def _load_prd_summary():
    """Load PRD summary CSV, tolerating a missing or empty file."""

    if not os.path.isfile(PRD_SUMMARY_CSV) or os.path.getsize(PRD_SUMMARY_CSV) == 0:
        return pd.DataFrame(columns=PRD_SUMMARY_COLUMNS)
    try:
        return pd.read_csv(PRD_SUMMARY_CSV)
    except pd.errors.EmptyDataError:
        return pd.DataFrame(columns=PRD_SUMMARY_COLUMNS)


def write_ccd_list():
    """List CCD comp_ids that were written to data/updated_ccds/."""

    os.makedirs(os.path.dirname(CCD_LIST_PATH), exist_ok=True)

    if os.path.isfile(CCD_SUMMARY_CSV):
        summary_df = pd.read_csv(CCD_SUMMARY_CSV)
        comp_ids = (
            summary_df.loc[summary_df["ccd_status"] == CCD_UPDATED, "comp_id"]
            .astype(str)
            .unique()
            .tolist()
        )
    else:
        updated_dir = "data/updated_ccds"
        comp_ids = [
            os.path.splitext(filename)[0]
            for filename in os.listdir(updated_dir)
            if filename.endswith(".cif")
        ]

    with open(CCD_LIST_PATH, "w") as file:
        for comp_id in sorted(comp_ids):
            file.write(comp_id + "\n")


def write_prd_list():
    prd_summary_df = _load_prd_summary()
    if "prd_updated" not in prd_summary_df.columns:
        prd_files_to_update = []
    else:
        prd_files_to_update = (
            prd_summary_df.loc[prd_summary_df["prd_updated"] == "Y", "prd_id"]
            .unique()
            .tolist()
        )

    os.makedirs(os.path.dirname(PRD_LIST_PATH), exist_ok=True)
    with open(PRD_LIST_PATH, "w") as file:
        for item in prd_files_to_update:
            file.write(item + "\n")


def write_prdcc_list():
    prd_summary_df = _load_prd_summary()
    if "prdcc_updated" not in prd_summary_df.columns:
        prd_files_to_update = []
    else:
        prd_files_to_update = (
            prd_summary_df.loc[prd_summary_df["prdcc_updated"] == "Y", "prd_id"]
            .unique()
            .tolist()
        )

    os.makedirs(os.path.dirname(PRDCC_LIST_PATH), exist_ok=True)
    with open(PRDCC_LIST_PATH, "w") as file:
        for item in prd_files_to_update:
            file.write(item + "\n")


def run():
    write_ccd_list()
    write_prd_list()
    write_prdcc_list()


if __name__ == "__main__":
    run()

"""Creates the lists of peptide CCDs, all CCDs and PRD/PRDCC files affected"""

import pandas as pd
from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi


def write_ccd_list():
    na_values = [""]

    # Read unified dataset
    annotation_df = pd.read_csv(
        "data/atom_mapping.csv",
        na_values=na_values,
        keep_default_na=False,
    )

    # List all peptide CCD IDs to commit
    peptide_ccd_ids = annotation_df["chem_comp_id"].dropna().unique().tolist()

    with open("data/cvs_to_commit_file_lists/ccd_files.txt", "w") as file:
        for item in peptide_ccd_ids:
            file.write(item + "\n")


def write_prd_list():

    prd_summary_df = pd.read_csv(
        "data/output_summaries/atom_rename_prd_summary.csv",
    )
    prd_files_to_update_df = prd_summary_df[prd_summary_df["prd_updated"] == "Y"]
    prd_files_to_update = prd_files_to_update_df["prd_id"].unique().tolist()

    with open("data/cvs_to_commit_file_lists/prd_files.txt", "w") as file:
        for item in prd_files_to_update:
            file.write(item + "\n")


def write_prdcc_list():

    prd_summary_df = pd.read_csv(
        "data/output_summaries/atom_rename_prd_summary.csv",
    )
    prd_files_to_update_df = prd_summary_df[prd_summary_df["prdcc_updated"] == "Y"]
    prd_files_to_update = prd_files_to_update_df["prd_id"].unique().tolist()

    with open("data/cvs_to_commit_file_lists/prdcc_files.txt", "w") as file:
        for item in prd_files_to_update:
            file.write(item + "\n")


def run():
    write_ccd_list()
    write_prd_list()
    write_prdcc_list()


if __name__ == "__main__":
    run()

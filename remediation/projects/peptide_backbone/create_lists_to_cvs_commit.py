"""Creates the lists of peptide CCDs, all CCDs and PRD/PRDCC files affected"""

import pandas as pd
from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi


def write_peptide_ccd_list():
    na_values = [""]

    # Read unified dataset
    annotation_df = pd.read_csv(
        "data/fully_annotated_dataset.csv",
        na_values=na_values,
        keep_default_na=False,
    )

    # List all peptide CCD IDs to commit
    peptide_ccd_ids = annotation_df["chem_comp_id"].dropna().unique().tolist()

    with open("data/cvs_to_commit_file_lists/peptide_ccd_files.txt", "w") as file:
        for item in peptide_ccd_ids:
            file.write(item + "\n")


def write_all_ccd_list():

    query_get_all_ccd = """
        SELECT cc.Component_ID
        FROM compv4.chem_comp cc
    """

    # List of all non-peptide CCD IDs
    sql_results = WfDbApi().runSelectSQL(query_get_all_ccd)
    all_ccd_ids = [item for sublist in sql_results for item in sublist]
    all_ccd_ids = sorted(list(set(all_ccd_ids)))

    ccds_to_exclude = ["UNL", "UVL", "UVR"]
    all_ccd_ids = [item for item in all_ccd_ids if item not in ccds_to_exclude]

    with open("data/cvs_to_commit_file_lists/all_ccd_files.txt", "w") as file:
        for item in all_ccd_ids:
            file.write(item + "\n")


def write_prd_list():

    prd_summary_df = pd.read_csv(
        "data/output_summaries/backbone_atom_rename_prd_summary.csv",
    )
    prd_files_to_update_df = prd_summary_df[prd_summary_df["prd_updated"] == "Y"]
    prd_files_to_update = prd_files_to_update_df["prd_id"].unique().tolist()

    with open("data/cvs_to_commit_file_lists/prd_files.txt", "w") as file:
        for item in prd_files_to_update:
            file.write(item + "\n")


def write_prdcc_list():

    prd_summary_df = pd.read_csv(
        "data/output_summaries/backbone_atom_rename_prd_summary.csv",
    )
    prd_files_to_update_df = prd_summary_df[prd_summary_df["prdcc_updated"] == "Y"]
    prd_files_to_update = prd_files_to_update_df["prd_id"].unique().tolist()

    with open("data/cvs_to_commit_file_lists/prdcc_files.txt", "w") as file:
        for item in prd_files_to_update:
            file.write(item + "\n")


def run():
    write_peptide_ccd_list()
    write_all_ccd_list()
    write_prd_list()
    write_prdcc_list()


if __name__ == "__main__":
    run()

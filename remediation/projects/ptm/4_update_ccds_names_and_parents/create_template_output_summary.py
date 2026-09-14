"""Create template of output summary dataset"""

import os

import pandas as pd

MISMATCH_LOG = "data/output_summaries/parent_update_mismatches.csv"


def run():
    list_file = "data/cvs_to_commit_file_lists/ccd_list_to_commit.txt"

    # Read list of CCDs to commit
    summary_2d_list = []
    with open(list_file, "r") as file:
        for line in file:
            summary_2d_list.append([line.strip(), "N", "N", "N", "N"])

    df_summary = pd.DataFrame(
        summary_2d_list,
        columns=[
            "ccd_id",
            "name_updated",
            "synonym_updated",
            "parent_one_letter_code_updated",
            "parent_three_letter_code_updated",
        ],
    )
    os.makedirs("data/output_summaries", exist_ok=True)
    df_summary.to_csv("data/output_summaries/update_ccd_summary.csv", index=False)
    if os.path.isfile(MISMATCH_LOG):
        os.remove(MISMATCH_LOG)


if __name__ == "__main__":
    run()

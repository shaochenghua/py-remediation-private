import pandas as pd


def filter_df_by_ccds_and_entries(df, pdb_id, ccds_affected, ccd_col):
    """Filter split dataset by if

    Rows are kept if the row runs on all entries containing the CCD or if the row
    specifically names an entry to run the process on

    Args:
        df (pd.DataFrame): DF containing CCDs to split
        pdb_id (str): PDB ID
        ccds_affected (list): List of CCDs to perform process on in entry
        ccd_col (str): Column in DF to filter based on CCDs affected in entry

    Returns:
        pd.DataFrame: filtered split_df

    """

    df = df[df[ccd_col].isin(ccds_affected)]

    # Handle entry specific rows
    entry_specific_split_df = df[df["entries_affected"] != "all"].copy()
    entry_specific_split_df["entries_affected"] = (
        entry_specific_split_df["entries_affected"].str.strip("[]").str.split(",")
    )
    entry_specific_split_df = entry_specific_split_df[
        entry_specific_split_df["entries_affected"].apply(lambda lst: pdb_id in lst)
    ]

    # Handle generic rows
    df = df[df["entries_affected"] == "all"]

    # Join entry-specific and generic rows
    df = pd.concat([df, entry_specific_split_df], ignore_index=True)

    return df

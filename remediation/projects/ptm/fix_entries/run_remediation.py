"""Master script to coordinate remediation process

Plan
####

---------------------------------
- = incomplete                  |
X = complete and tested         |
O = complete but needs checking |
---------------------------------

X Have arg flags for each process to be done
    X If a process is not to be done you dont add the arg

X Read full list of REL entries to remediate
X Drop the batch and week columns
X Drop all rows where the status is not 'TODO'
X Keep only rows where the site is the same as the site it is run at
X Get full list of non-REL entries for site

X Add all REL cols to the non-REL entries
- Try to find what needs doing to each non-REL entry
    - If the row is not 'all' then it can be listed more accurately
    - If the row is marked as 'all' then I'm not yet sure what to do
    - For all the struct_conns, do it on all entries

X Add the non-REL entries to the DF of REL entries

X Once the dataset of entries is fully annotated, drop all entries where a process
  is done that is not in the list being done this week,

X Do a for loop through each entry row
    X Copy the file to a local folder
    X Identify the processes that should be run on that row
    X Run the processes in order using separate functions
    X Write the output file to the same file in the local folder
    X Write log for what has worked and what hasn't to a 'log' file

- For each process it needs to do the following:
    - Call the function that runs the process
    - As input provide:
        - NOT SURE YET, POSSIBLY JUST DEP_ID


TODO:

- Uncomment out the mapping file checks when the mappings are ready

- Not all of the columns are populated correctly:
    NOT SURE - split - 56 Y, 9948 N
    NOT SURE - merge - 648 Y, 9356 N
    NOT FINE - NEED TO ACCOUNT FOR CCD CONTEXT - CONSIDER SKIPPING AS IT'S SO EASY TO FIX MANUALLY replace - 121 Y, 9884 N
    NOT FINE - NEEDS TO BE NON-POLYMER add polymer - 333 Y, 9667 N
    FINE - rm polymer - 71 Y, 9929 N
    FINE - struct_conn ~ 2700 Y
    FINE - reparent - 65 Y, 9933 N
    FINE - one letter - 31 Y, 9959 N
    FINE - PRD - 18 Y, 9983 N
    FINE - NMR - 51 Y, 9950 N

- Not sure how to handle reparenting columns
    - Does the reparenting script get triggered from one letter code, 3 letter code cols
      or if either is set to 'Y'

- Move all the basic scripts to utils, they might be used in other situations

- Maybe we should be deleting any of the files where no changes were made
  (entry/MR/CS/STR)


- Rename logs to summaries and change all file names
"""

import argparse
import os
import sys
from ast import literal_eval

import pandas as pd
from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

# Local import
sys.path.append("../../../../")
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.fixes import (
    remove_struct_conns,
    split_ccds_in_entry,
    replace_ccds_in_entry,
    reparent_ccds_in_entry,
)
from find_unrel_entry_data import populate_unrel_rows

query_all_site_entries = """
SELECT
    structure_id,
    UPPER(status_code) as status_code
FROM
    da_internal.rcsb_status
"""


def check_input_dict_format(list_dict_keys, input_dict):
    """Checks if input dict in correct format and raises error if it is not

    Args:
        list_dict_keys (list): List containing dict keys of input dict
        input_dict (dict): Input dict containing PCM fix processes

    Returns:
        None

    """

    if (len(input_dict) != 8) | (set(input_dict.keys()) != set(list_dict_keys)):
        raise ValueError("Process dictionary has incorrect format")

    return None


def read_handling_data(input_dir):
    """Read all datasets that describe how to handle CCDs

    Stores the data as a dictionary that contains all the handling data as pandas DFs

    Args:
        input_dir (str): Path to directory containing input datasets

    Returns:
        dict: Dict containing pandas DFs of input handling data

    """

    output_dict = {}

    df_link_review = pd.read_csv(
        f"{input_dir}/completed_link_review_data.csv", keep_default_na=False
    )

    output_dict["links_to_remove_data"] = link_review_df_to_df_links_to_remove(
        df_link_review
    )
    output_dict["reparent_data"] = pd.read_csv(
        f"{input_dir}/ccds_with_parents_to_update.csv", keep_default_na=False
    )
    output_dict["one_letter_code_data"] = pd.read_csv(
        f"{input_dir}/ccds_with_one_letter_codes_to_update.csv", keep_default_na=False
    )
    df_add_remove_polypeptide_data = pd.read_csv(
        f"{input_dir}/ccds_to_add_or_remove_from_polypeptide_sequence.csv",
        keep_default_na=False,
    )
    output_dict["polypeptide_add_data"] = df_add_remove_polypeptide_data[
        df_add_remove_polypeptide_data["add_or_remove"] == "add"
    ]
    output_dict["polypeptide_rm_data"] = df_add_remove_polypeptide_data[
        df_add_remove_polypeptide_data["add_or_remove"] == "remove"
    ]
    output_dict["split_data"] = pd.read_csv(
        f"{input_dir}/ccds_to_split.csv", keep_default_na=False
    )
    output_dict["split_atom_mappings"] = pd.read_csv(
        f"{input_dir}/split_mapping.csv", keep_default_na=False
    )
    output_dict["merge_data"] = pd.read_csv(
        f"{input_dir}/ccds_to_merge.csv", keep_default_na=False
    )
    output_dict["merge_atom_mappings"] = pd.read_csv(
        f"{input_dir}/merge_mapping.csv", keep_default_na=False
    )
    output_dict["replace_data"] = pd.read_csv(
        f"{input_dir}/ccds_to_replace.csv", keep_default_na=False
    )
    output_dict["replace_atom_mappings"] = pd.read_csv(
        f"{input_dir}/replace_mapping.csv", keep_default_na=False
    )

    return output_dict


def check_all_required_atom_mappings_exist(handling_data_dict, processes_dict):
    """For processes being run, check that the required atom mappings exist

    This is done just for the processes being run

    Args:
        handling_data_dict (dict): Dictionary of pandas DFs containing all the data
                                   required for processing entries
        processes_dict (dict): Dict detailing which processes to run check on

    Returns:
        None

    """

    error = False
    error_message = f"Error: Missing atom mappings required for processes:\n"

    missing_split_ids = []
    missing_merge_ids = []
    missing_replace_ids = []

    if processes_dict["split"]:
        split_df = handling_data_dict["split_data"].copy()

        expected_ids = set(
            (
                (split_df.index + 1).astype(str)
                + "_"
                + split_df["ccd_id_to_split"]
                + "_to_"
                + split_df["ccd_id_split_1"]
                + "_"
                + split_df["ccd_id_split_2"]
            ).tolist()
        )

        existing_ids = set(
            handling_data_dict["split_atom_mappings"]["mapping_id"].tolist()
        )

        missing_split_ids = list(expected_ids - existing_ids)
        missing_split_ids = sorted(
            missing_split_ids, key=lambda f: int(f.split("_")[0])
        )

    if processes_dict["merge"]:
        merge_df = handling_data_dict["merge_data"].copy()

        expected_ids = set(
            (
                (merge_df.index + 1).astype(str)
                + "_"
                + merge_df["ccd_id_merged"]
                + "_to_"
                + merge_df["ccd_id_to_merge_with"]
                + "_"
                + merge_df["ccd_id_to_merge"]
                + "_atoms_"
                + merge_df["link_atom_1"]
                + "_and_"
                + merge_df["link_atom_2"]
            ).tolist()
        )

        # Find existing mapping IDs and remove atom link info
        existing_ids = handling_data_dict["merge_atom_mappings"][
            "mapping_id"
        ].tolist()
        existing_ids = set(existing_ids)

        missing_merge_ids = list(expected_ids - existing_ids)
        missing_merge_ids = sorted(
            missing_merge_ids, key=lambda f: int(f.split("_")[0])
        )

    if processes_dict["replace"]:
        replace_df = handling_data_dict["replace_data"].copy()

        expected_ids = set(
            (
                (replace_df.index + 1).astype(str)
                + "_"
                + replace_df["ccd_id_to_replace"]
                + "_to_"
                + replace_df["ccd_id_new"]
            ).tolist()
        )

        existing_ids = set(
            handling_data_dict["replace_atom_mappings"]["mapping_id"].tolist()
        )

        missing_replace_ids = list(expected_ids - existing_ids)
        missing_replace_ids = sorted(
            missing_replace_ids, key=lambda f: int(f.split("_")[0])
        )

    if missing_split_ids:
        error = True
        error_message += f"Missing split atom mappings: {missing_split_ids}\n"
    if missing_merge_ids:
        error = True
        error_message += f"Missing merge atom mappings: {missing_merge_ids}\n"
    if missing_replace_ids:
        error = True
        error_message += f"Missing replace atom mappings: {missing_replace_ids}\n"

    if error:
        print(error_message)
        sys.exit(1)


def link_review_df_to_df_links_to_remove(input_df):
    """Convert link review DF to DF of links to remove from entries

    Args:
        input_df (pd.DataFrame): Input DF as link review CSV dataset as pandas DF

    Returns:
        pd.DataFrame: Output DF of links to remove from entries

    """

    cols_to_keep = ["mod_ccd_id", "mod_atom_id", "res_ccd_id", "res_atom_id"]

    output_df = input_df[input_df["keep"] == "NO"]
    output_df = output_df[cols_to_keep]
    output_df = output_df.rename(
        columns={
            "mod_ccd_id": "ccd_id_1",
            "mod_atom_id": "atom_id_1",
            "res_ccd_id": "ccd_id_2",
            "res_atom_id": "atom_id_2",
        }
    )

    return output_df


def run(processes_dict, fix_nmr_and_prd_entries=False):
    """Run master script to coordinate protein modification entry fixes

    Args:
        processes_dict (dict): Dict detailing which processes to run
        fix_nmr_and_prd_entries (bool): If False then skip NMR and PRD affected entries

    Returns:
        None
    """

    # Change to output directory
    output_dir = "data/updated_mmcif_files"
    os.chdir(output_dir)

    # Input paths
    mapping_path = "../mappings"
    log_dir = "../logs"

    # Output log files
    summary_log_file = f"{log_dir}/summary_log.csv"
    rm_struct_conns_log_path = f"{log_dir}/rm_struct_conns_log.csv"
    split_log_path = f"{log_dir}/split_log.csv"
    merge_log_path = f"{log_dir}/merge_log.csv"
    replace_log_path = f"{log_dir}/replace_log.csv"

    # un-rel statuses to include
    unrel_status_to_handle = [
        "AUCO",
        "AUTH",
        "HOLD",
        "HPUB",
        "PROC",
        "REFI",
        "REPL",
        "WAIT",
    ]

    # Map input process names with entry csv columns
    map_arg_keys_with_csv_cols = {
        "rm_struct_conns": "has_struct_conns_likely_to_remove",
        "reparent": "has_ccds_to_reparent",
        "update_one_letter_code": "has_ccds_with_one_letter_code_change",
        "add_to_polymer": "has_ccds_to_add_to_polypeptide",
        "rm_from_polymer": "has_ccds_to_remove_from_polypeptide",
        "split": "has_ccds_to_split",
        "merge": "has_ccds_to_merge",
        "replace": "has_ccds_to_replace",
    }

    # Check processes_dict in correct format
    check_input_dict_format(list(map_arg_keys_with_csv_cols.keys()), processes_dict)

    # Read and parse input datasets
    input_dir = "../input_datasets"

    df_entries = pd.read_csv(
        f"{input_dir}/ptm_remediation_list_of_affected_entries.csv",
        keep_default_na=False,
        dtype=str,
    )

    # Load all input handling data into dict of DFs
    handling_data_dict = read_handling_data(input_dir)

    # Check the atom mappings are complete for the process being run
    check_all_required_atom_mappings_exist(handling_data_dict, processes_dict)

    # Get full list of entries held at site using SQL along with their REL status
    print("\nObtaining site entries\n######################")
    sql_entries = WfDbApi().runSelectSQL(query_all_site_entries)
    df_site_entries = pd.DataFrame(
        sql_entries,
        columns=["dep_id", "status_code"],
    )

    # Create df of unrel entries that might be affected
    df_unrel_entries = df_site_entries[
        df_site_entries["status_code"].isin(unrel_status_to_handle)
    ]

    # Filter entry data by re-rel status and site
    df_entries = df_entries[df_entries["re_release_status"] == "TODO"]
    df_entries = df_entries[df_entries["dep_id"].isin(df_site_entries["dep_id"])]

    # Reformat entry DFs
    cols_to_keep = [
        "dep_id",
        "status_code",
        "has_ccds_to_split",
        "ccds_to_split",
        "has_ccds_to_merge",
        "ccds_to_merge",
        "has_ccds_to_replace",
        "ccds_to_replace",
        "has_ccds_to_add_to_polypeptide",
        "ccds_to_add_to_polypeptide",
        "has_ccds_to_remove_from_polypeptide",
        "ccds_to_remove_from_polypeptide",
        "has_ccds_to_reparent",
        "ccds_to_reparent",
        "has_ccds_with_one_letter_code_change",
        "ccds_with_one_letter_codes_to_change",
        "has_prd_likely_affected",
        "prds_likely_affected",
        "has_struct_conns_likely_to_remove",
        "nmr_files_to_update",
    ]
    df_entries = df_entries[cols_to_keep]

    df_unrel_entries = df_unrel_entries.reindex(
        columns=df_entries.columns, fill_value="?"
    )

    # Populate unrel DF rows
    df_unrel_entries = populate_unrel_rows(
        df_unrel_entries, handling_data_dict, unrel_status_to_handle
    )

    # Join rel and unrel DFs
    df_entries = pd.concat([df_entries, df_unrel_entries], ignore_index=True)
    df_entries = df_entries.reset_index(drop=True)

    # Drop rows with processes not run this week
    processes_to_run = [k for k, v in processes_dict.items() if v]
    cols_to_filter_by = [map_arg_keys_with_csv_cols[key] for key in processes_to_run]
    df_entries = df_entries[df_entries[cols_to_filter_by].eq("Y").any(axis=1)]

    # Drop any NMR or PRD rows unless marked to fix
    if not fix_nmr_and_prd_entries:
        cols_to_filter_by = ["has_prd_likely_affected", "nmr_files_to_update"]
        df_entries = df_entries[~df_entries[cols_to_filter_by].eq("Y").any(axis=1)]

    # Print number of entries affected
    print("\nRunning entry fixes\n###################\n")
    print(f"{len(df_entries)} entries being fixed by the script\n")

    for _, row in df_entries.iterrows():
        print(f"Running fixes for {row['dep_id']}")

        # Set variables
        dep_id = row["dep_id"]
        mmcif_file_name = f"{dep_id}_MMCIF.cif.NEW"

        # Write mmCIF to local folder
        cif = mmcifHandling(depID=dep_id)
        latest_model_path = cif.get_latest_model()
        cif.set_input_mmcif(latest_model_path)
        cif.set_output_mmcif(mmcif_file_name)
        cif.parse_mmcif()
        cif.write_mmcif()

        # Create template summary log row for entry
        log_row = pd.DataFrame(
            {
                "dep_id": [dep_id],
                "struct_conns_removed": ["N"],
                "ccds_split": ["N"],
                "ccds_merged": ["N"],
                "ccds_replaced": ["N"],
                "ccds_added_to_polymer": ["N"],
                "ccds_removed_from_polymer": ["N"],
                "ccds_reparented": ["N"],
                "ccds_one_letter_code_updated": ["N"],
                "mmcif_updated": ["N"],
                "prds_updated": ["N"],
                "nmr_files_updated": ["N"],
                "str_updated": ["N"],
                "cs_updated": ["N"],
                "mr_updated": ["N"],
            }
        )

        if ("rm_struct_conns" in processes_to_run) and (
            row["has_struct_conns_likely_to_remove"] == "Y"
        ):
            link_removed = remove_struct_conns.run(
                handling_data_dict["links_to_remove_data"],
                dep_id,
                mmcif_file_name,
                mmcif_file_name,
                rm_struct_conns_log_path,
            )

            log_row.loc[log_row["dep_id"] == dep_id, "struct_conns_removed"] = (
                "Y" if link_removed else "N"
            )

        if ("reparent" in processes_to_run) and (row["has_ccds_to_reparent"] == "Y"):
            ccds_reparented = reparent_ccds_in_entry.run(
                mmcif_file_name,
                mmcif_file_name,
            )

            log_row.loc[log_row["dep_id"] == dep_id, "ccds_reparented"] = (
                "Y" if ccds_reparented else "N"
            )

        if ("update_one_letter_code" in processes_to_run) and (
            row["has_ccds_with_one_letter_code_change"] == "Y"
        ):
            ccds_one_letter_code_updated = reparent_ccds_in_entry.run(
                mmcif_file_name,
                mmcif_file_name,
            )

            log_row.loc[log_row["dep_id"] == dep_id, "ccds_one_letter_code_updated"] = (
                "Y" if ccds_one_letter_code_updated else "N"
            )

        # if "add_to_polymer" in processes_to_run:
        #     pass
        #
        # if "rm_from_polymer" in processes_to_run:
        #     pass
        #

        if ("split" in processes_to_run) and (row["has_ccds_to_split"] == "Y"):
            ccds_to_split = literal_eval(row["ccds_to_split"])

            ccds_split = split_ccds_in_entry.run(
                handling_data_dict["split_data"],
                dep_id,
                ccds_to_split,
                mapping_path,
                mmcif_file_name,
                mmcif_file_name,
                split_log_path,
            )

            log_row.loc[log_row["dep_id"] == dep_id, "ccds_split"] = (
                "Y" if ccds_split else "N"
            )

        # if ("merge" in processes_to_run) and (row["has_ccds_to_merge"] == "Y"):
        #     pass

        if ("replace" in processes_to_run) and (row["has_ccds_to_replace"] == "Y"):
            ccds_to_replace = literal_eval(row["ccds_to_replace"])

            ccds_replaced = replace_ccds_in_entry.run(
                handling_data_dict["replace_data"],
                dep_id,
                ccds_to_replace,
                handling_data_dict["replace_atom_mappings"],
                mmcif_file_name,
                mmcif_file_name,
                replace_log_path,
            )

            log_row.loc[log_row["dep_id"] == dep_id, "ccds_replaced"] = (
                "Y" if ccds_replaced else "N"
            )

        # If entry has NMR files
        #     pass
        #     In the log it needs to note which files have been updated (CS/STR/MR etc)

        # If entry has PRD files
        #     In the log it needs to note if the PRD files have been updated and what
        #     Their IDs are

        # Log if mmCIF file updated
        if (log_row.iloc[:, 1:9] == "Y").values.any():
            log_row.loc[:, "mmcif_updated"] = "Y"

        # Write log row to disk
        log_row.to_csv(summary_log_file, mode="a", index=False, header=False)


if __name__ == "__main__":
    cmd_parser = argparse.ArgumentParser()

    arg_names = [
        "rm_struct_conns",
        "reparent",
        "update_one_letter_code",
        "add_to_polymer",
        "rm_from_polymer",
        "split",
        "merge",
        "replace",
    ]
    for arg_name in arg_names:
        cmd_parser.add_argument(
            f"--{arg_name}",
            default=False,
            help=f"Runs '{arg_name}' processes from all affected entries",
            action="store_true",
        )

    cmd_parser.add_argument(
        f"--fix_nmr_and_prd_entries",
        default=False,
        help=f"If set, NMR and PRD affected entries are also fixed",
        action="store_true",
    )

    cmd_args = cmd_parser.parse_args()
    procs_dict = vars(cmd_args).copy()
    del procs_dict["fix_nmr_and_prd_entries"]

    # At least 1 process must be run
    if not any(procs_dict.values()):
        cmd_parser.error("At least one process must be specified in the arguments")

    run(
        processes_dict=procs_dict,
        fix_nmr_and_prd_entries=cmd_args.fix_nmr_and_prd_entries,
    )

"""Master script to coordinate remediation process"""

import argparse
import os
import sys
from ast import literal_eval

import pandas as pd
from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi

# Local import
sys.path.append("../../../../")
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.ann_pack import (
    run_struct_conn_and_pcm_gen,
    run_geometry_update,
    run_solvent_update,
    run_distant_solvent_update,
    run_secondary_structure_update,
    run_base_pair_info,
)
from remediation.utils.fixes import (
    remove_struct_conns,
    reparent_ccds_in_entry,
    add_ccds_to_polymer_in_entry,
    remove_ccds_from_polymer_in_entry,
    split_ccds_in_entry,
    merge_ccds_in_entry,
    replace_ccds_in_entry,
)
from remediation.utils.fixes.split_ccds_in_entry import write_split_mapping_cifs
from remediation.utils.fixes.data_handling import check_all_atom_mappings_exist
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
        f"{input_dir}/ccds_with_parents_to_update.csv", keep_default_na=False, dtype=str
    )
    output_dict["one_letter_code_data"] = pd.read_csv(
        f"{input_dir}/ccds_with_one_letter_codes_to_update.csv",
        keep_default_na=False,
        dtype=str,
    )
    df_add_remove_polypeptide_data = pd.read_csv(
        f"{input_dir}/ccds_to_add_or_remove_from_polypeptide_sequence.csv",
        keep_default_na=False,
        dtype=str,
    )
    output_dict["polypeptide_add_data"] = df_add_remove_polypeptide_data[
        df_add_remove_polypeptide_data["add_or_remove"] == "add"
    ]
    output_dict["polypeptide_rm_data"] = df_add_remove_polypeptide_data[
        df_add_remove_polypeptide_data["add_or_remove"] == "remove"
    ]
    output_dict["split_data"] = pd.read_csv(
        f"{input_dir}/ccds_to_split.csv", keep_default_na=False, dtype=str
    )
    output_dict["split_atom_mappings"] = pd.read_csv(
        f"{input_dir}/split_mapping.csv", keep_default_na=False, dtype=str
    )
    output_dict["merge_data"] = pd.read_csv(
        f"{input_dir}/ccds_to_merge.csv", keep_default_na=False, dtype=str
    )
    output_dict["merge_atom_mappings"] = pd.read_csv(
        f"{input_dir}/merge_mapping.csv", keep_default_na=False, dtype=str
    )
    output_dict["replace_data"] = pd.read_csv(
        f"{input_dir}/ccds_to_replace.csv", keep_default_na=False, dtype=str
    )
    output_dict["replace_atom_mappings"] = pd.read_csv(
        f"{input_dir}/replace_mapping.csv", keep_default_na=False, dtype=str
    )

    return output_dict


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
    log_dir = "../output_summaries"

    # Output log files
    summary_log_file = f"{log_dir}/summary_log.csv"
    rm_struct_conns_log_path = f"{log_dir}/rm_struct_conns_log.csv"
    add_to_polypeptide_log = f"{log_dir}/add_ccds_to_polypeptide_log.csv"
    rm_from_polypeptide_log = f"{log_dir}/rm_ccds_from_polypeptide_log.csv"
    split_log_path = f"{log_dir}/split_log.csv"
    merge_log_path = f"{log_dir}/merge_log.csv"
    replace_log_path = f"{log_dir}/replace_log.csv"

    # List processes to run
    processes_to_run = [k for k, v in processes_dict.items() if v]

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

    # Check atom mappings complete and make atom mapping CIF files for merge/split
    if "split" in processes_to_run:
        check_all_atom_mappings_exist(
            "split",
            handling_data_dict["split_data"],
            handling_data_dict["split_atom_mappings"],
        )

        write_split_mapping_cifs(
            handling_data_dict["split_data"],
            handling_data_dict["split_atom_mappings"],
            mapping_path,
        )

    if "merge" in processes_to_run:
        check_all_atom_mappings_exist(
            "merge",
            handling_data_dict["merge_data"],
            handling_data_dict["merge_atom_mappings"],
        )

    if "replace" in processes_to_run:
        check_all_atom_mappings_exist(
            "replace",
            handling_data_dict["replace_data"],
            handling_data_dict["replace_atom_mappings"],
        )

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

        if ("add_to_polymer" in processes_to_run) and (
            row["has_ccds_to_add_to_polypeptide"] == "Y"
        ):
            ccds_to_add_to_polymer = literal_eval(row["ccds_to_add_to_polypeptide"])

            ccds_added_to_polymer = add_ccds_to_polymer_in_entry.run(
                handling_data_dict["polypeptide_add_data"],
                ccds_to_add_to_polymer,
                mmcif_file_name,
                mmcif_file_name,
                add_to_polypeptide_log,
            )

            log_row.loc[log_row["dep_id"] == dep_id, "ccds_added_to_polymer"] = (
                "Y" if ccds_added_to_polymer else "N"
            )

        if ("rm_from_polymer" in processes_to_run) and (
            row["has_ccds_to_remove_from_polypeptide"] == "Y"
        ):
            ccds_to_remove_from_polymer = literal_eval(
                row["ccds_to_remove_from_polypeptide"]
            )

            ccds_removed_from_polymer = remove_ccds_from_polymer_in_entry.run(
                ccds_to_remove_from_polymer,
                mmcif_file_name,
                mmcif_file_name,
                rm_from_polypeptide_log,
            )

            log_row.loc[log_row["dep_id"] == dep_id, "ccds_removed_from_polymer"] = (
                "Y" if ccds_removed_from_polymer else "N"
            )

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

        if ("merge" in processes_to_run) and (row["has_ccds_to_merge"] == "Y"):
            ccds_to_merge = literal_eval(row["ccds_to_merge"])

            ccds_merged = merge_ccds_in_entry.run(
                handling_data_dict["merge_data"],
                dep_id,
                ccds_to_merge,
                handling_data_dict["merge_atom_mappings"],
                mmcif_file_name,
                mmcif_file_name,
                merge_log_path,
            )

            log_row.loc[log_row["dep_id"] == dep_id, "ccds_merged"] = (
                "Y" if ccds_merged else "N"
            )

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

        # Update other annotation categories in mmCIF
        if log_row["mmcif_updated"][0] == "Y":
            run_struct_conn_and_pcm_gen(mmcif_file_name, mmcif_file_name)
            run_geometry_update(mmcif_file_name, mmcif_file_name)
            run_solvent_update(mmcif_file_name, mmcif_file_name)
            run_distant_solvent_update(mmcif_file_name, mmcif_file_name)
            run_secondary_structure_update(mmcif_file_name, mmcif_file_name)
            run_base_pair_info(mmcif_file_name, mmcif_file_name)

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

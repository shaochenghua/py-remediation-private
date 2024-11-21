"""Util to remove struct_conn records from a single mmCIF model file

This takes a DF of struct_conns and removes all of these from a given mmCIF model file

To run this utility use the 'run' function. It runs on a single entry

It has the following input args:
        - links_df (pd.DataFrame): DF containing links that need removing.
            - With the columns: ["ccd_id_1", "atom_id_1", "ccd_id_2", "atom_id_2"]
        - dep_id (str): Dep_ID of entry to remove struct_conns from.
        - input_path (str): Path to input CIF file.
        - output_path (str): Path to output CIF file.
        - log_path (str): Path where log output will be written (as CSV rows)

"""
import csv
import os

import pandas as pd
import sys

# Local import
sys.path.append("../../../")
from remediation.utils.mmcif import mmcifHandling


def find_struct_conn_rows(cif, link_list):
    """Find rows that match link in struct_conn category.

    Args:
        cif (mmcifHandling instance): mmCif file where link will be search.
        link_list (Tuple): List of links as sets:
            [{(CCD1, CCD1_atom), (CCD2, CCD2_atom)},....]

    Returns:
        rows (List): List of row indices where the link was found.
    """

    # List of row indices
    rows = []

    # struct_conn category
    cat = cif.get_category_list_of_dictionaries("struct_conn")

    # Scan each row in struct_conn to find atom pair
    for index, row in enumerate(cat):
        # Check if covelent bond
        if row["conn_type_id"] == "covale":
            # Create atom pair set
            link = {
                (row["ptnr1_label_comp_id"], row["ptnr1_label_atom_id"]),
                (row["ptnr2_label_comp_id"], row["ptnr2_label_atom_id"]),
            }

            # check if atom_pair is the same as the found one.
            if link in link_list:
                rows.append(index)

    return rows


def remove_rows(cif, category, row_indices):
    """Removes rows in category based on row indices.

    Args:
        cif (mmcifHandling): mmCif file where atom pair will be searched.
        category (str): Category name.
        row_indices (list): Sorted list of row indices to be removed (from low to high).

    Returns:
        None
    """

    for index, row in enumerate(row_indices):
        # Updates row index to match target row after removing more than one row.
        row_updated = row - index
        cif.remove_row(category, row=row_updated)


def convert_links_df_to_tuples(links_df):
    """Convert df of links to remove into a tuple format

    The output is a tuple of sets, one for each link to be removed

    Args:
        links_df (pd.DataFrame):  DF with links that need removing.

    Returns:
        data (tuple): Tuple with links to be removed as atom pairs in a set
        ({(CCD1, CCD1_atom), (CCD2, CCD2_atom)}...).

    """

    data = []

    for _, row in links_df.iterrows():
        link = {
            (row["ccd_id_1"], row["atom_id_1"]),
            (row["ccd_id_2"], row["atom_id_2"]),
        }
        data.append(link)

    return tuple(data)


def add_skip_loop(cif, log_dict):
    """Add skip loop for link task name.

    Args:
        cif (mmcifHandling): mmCif file where skip loop will be added.
        log_dict (dict): Log dict summarising changes to the model file.

    Returns:
        log_dict (dict): Updated log dict.
    """

    # Skip loop info
    skip_loop_dict = {"items": ["task_name", "status"], "values": [["link", "skip"]]}

    # get data processing status category
    cat = cif.get_category_list_of_dictionaries("pdbx_data_processing_status")

    # If empty, add new category
    if not cat:
        cif.add_new_category("pdbx_data_processing_status", skip_loop_dict)
        log_dict["skip_link_already_existed"] = "N"
        log_dict["skip_link_added"] = "Y"

    # Check if link task name exist, add data to category if not present
    else:
        tasks_list = cif.get_cat_item_values("pdbx_data_processing_status", "task_name")

        if "link" not in tasks_list:
            cif.add_data_to_category({"pdbx_data_processing_status": skip_loop_dict})
            log_dict["skip_link_already_existed"] = "N"
            log_dict["skip_link_added"] = "Y"

        else:
            log_dict["skip_link_already_existed"] = "Y"
            log_dict["skip_link_added"] = "N"

    return log_dict


def update_entry(cif, link_list, output_path):
    """Remove links from entry and updates Cif file.

    Method that looks for links to be removed in the CIF file.
    It will remove the whole struct_conn category if all links
    are removed. CIF file will be update to include a skip loop
    for links if not present. Modified file will be written.

    Args:
        cif (mmcifHandling): mmCif file that need links to be removed.
        link_list (tuple): Tuple with links to be removed as atom pairs in a set
            ({(CCD1, CCD1_atom), (CCD2, CCD2_atom)}...)
        output_path (str): Path where new CIF file will be written.

    Returns:
        log_dict (dict): Log dict summarising changes to the file.
    """

    log_dict = {
        "dep_id": cif.get_cat_item_value("struct", "entry_id"),
        "links_removed": "?",
        "struct_conn_category_removed": "?",
        "skip_link_added": "?",
        "skip_link_already_existed": "?",
        "number_link_rows_removed": "?",
    }

    # Get row indices where link is found
    rows = find_struct_conn_rows(cif, link_list)

    # get struct_conn category row dictionaries
    cat = cif.get_category_list_of_dictionaries("struct_conn")

    # check how many links need to be removed from total in struct_conn
    if len(rows) == 0:
        log_dict["links_removed"] = "N"
        log_dict["struct_conn_category_removed"] = "N"
        log_dict["skip_link_added"] = "N"
        log_dict["skip_link_already_existed"] = "N/A"
        log_dict["number_link_rows_removed"] = 0
        return log_dict

    # remove whole category if all links need removing
    elif len(rows) == len(cat):
        log_dict["links_removed"] = "Y"
        log_dict["struct_conn_category_removed"] = "Y"
        log_dict["number_link_rows_removed"] = len(cat)
        cif.remove_category("struct_conn")
        links_removed = True

    else:
        # remove only partial number of links
        remove_rows(cif, "struct_conn", rows)
        log_dict["links_removed"] = "Y"
        log_dict["struct_conn_category_removed"] = "N"
        log_dict["number_link_rows_removed"] = len(rows)
        links_removed = True

    # Add skip loop if needed
    if links_removed:
        log_dict = add_skip_loop(cif, log_dict)

    cif.set_output_mmcif(output_path)
    cif.write_mmcif()

    return log_dict


def run(links_df, dep_id, input_path, output_path, log_path):
    """Process PDB entries to remove links.

    Method that will process all entry files that need links removed.

    Args:
        links_df (pd.DataFrame): DF containing links that need removing.
        dep_id (str): Dep_ID of entry to remove struct_conns from.
        input_path (str): Path to input CIF file.
        output_path (str): Path to output CIF file.
        log_path (str): Path where log output will be written (as CSV rows)

    Returns:
        bool: True if the entry modified, False if entry not modified
    """

    # Get links to be removed
    links_list = convert_links_df_to_tuples(links_df)

    # Create cif object
    cif = mmcifHandling(depID=dep_id)
    cif.set_input_mmcif(input_path)
    cif.parse_mmcif()

    # Perform entry update
    log_dict = update_entry(cif, links_list, output_path)

    # Write log to CSV
    log_exists = os.path.exists(log_path)
    with open(log_path, "a", newline="") as file:
        log_cols = [
            "dep_id",
            "links_removed",
            "struct_conn_category_removed",
            "skip_link_added",
            "skip_link_already_existed",
            "number_link_rows_removed",
        ]
        writer = csv.DictWriter(file, fieldnames=log_cols, lineterminator="\n")

        # Make new file if log doesn't exist
        if not log_exists:
            writer.writeheader()

        writer.writerow(log_dict)

    if log_dict["links_removed"] == "N":
        return False

    else:
        return True


"""Runs all the CCD replace processes for one entry

Implementation details:

This script is specific to replacing polypeptide-associated CCDs. When it replaces
'linked' CCDs only these refer to CCDs linked to polypeptide sequences only.

When 'standalone' CCDs are replaced, this refers to CCDs that have no struct_conn
records.

TODO:

CRITICAL in the line that defines the inst_id format:
inst_id_rows = atom_site_rows.apply(
            lambda r: f"1_"
            f"{r['auth_asym_id']}_"
            f"{r['label_comp_id']}_"
            f"{r['auth_seq_id']}_"
            f"{r['pdbx_PDB_ins_code']}",
            axis=1,
        )
THE 1_ AT THE START ABSOLUTELY MUST BE CHANGED SO THAT IT IS THE TRUE VALUE AND NOT JUST
1 ALWAYS. THIS VALUE MUST BE TAKEN FROM _atom_site.pdbx_PDB_model_num. ALSO IT IS
ESSENTIAL THAT IT REPLACES FOR ALL PDB MODELS THE CCD IS FOUND IN, NOT JUST THE FIRST.


Instead of running the replace for all rows of the summary file, it needs to be changed
to go through only the rows where the entry ID is mentioned.
    - This will be done by reading the spreadsheet of all entries affected and for the
    entry looking at the list of CCDs to replace
    - Then filtering df_to_replace by what is in the row in this spreadsheet

- Change all the file paths to make it read/write to more separated folders

- It is essential to know what the 1st value of both the inst_id is. What does 1 mean?
    - Changing it doesn't seem to affect the results but I'm sure it does something
    - It can't be blank but it can be anything, including 1, 2, X etc.

- At the end of the replacing, maybe we need to run other annotation pack tools including:
    - struct_conn generation
    - solvent update
    - distant solvent update
    - na features calculation (likely not needed as it's not affecting nucleic acids)
    - secondary structure calculation
- Information for how to run all of these can be found here:
    -https://rcsbpdb.atlassian.net/wiki/spaces/wwpdbproject/pages/2322628643/Running+Annotation+Processes+From+Command+Line


- Not sure if the log path argument is needed, this depends on if logging for the
manually handled categories is needed. If it is not then remove this as a function a
argument
"""

import os
import pandas as pd
import shutil
import sys

from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId
from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../../")
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.parse import (
    mmcif_category_to_df,
    get_polypeptide_asym_ids,
    get_nonpoly_asym_ids,
    replace_mmcif_category_with_df,
)
from remediation.utils.ann_pack import run_replace


def filter_atom_site_rows(
        option,
        atom_site_rows,
        nonpoly_asym_ids,
        polypep_asym_ids,
        df_covale_links,

):
    """Filter atom_site rows to keep only those that are non-poly or linked to polypep

    If option = 'standalone' keep only instances that form no struct_conns
    If option = 'linked_to_polypep' keep only instances that form no struct_conns to
                a polypeptide entity

    Args:
        option (str): either 'linked_to_polypep' or 'standalone'
        atom_site_rows (pd.DataFrame): DF of atom_site rows to filter
        nonpoly_asym_ids (list): list of non-polymer asym IDs
        polypep_asym_ids (list): list of polypeptide asym IDs
        df_covale_links (pd.DataFrame): DF of covale struct_conns

    Returns:
        pd.DataFrame: DF containing filtered atom_site rows

    """

    # Filter to keep only non-polymer asyms
    atom_site_rows = atom_site_rows[
        atom_site_rows["label_asym_id"].isin(nonpoly_asym_ids)
    ]

    # Get atom_site insts to replace as a set
    atom_site_inst = atom_site_rows.apply(
        lambda r: f"{r['auth_asym_id']}_"
                  f"{r['label_comp_id']}_"
                  f"{r['auth_seq_id']}_"
                  f"{r['pdbx_PDB_ins_code']}",
        axis=1,
    )
    atom_site_inst_set = set(atom_site_inst.to_list())

    # If standalone keep all struct_conn rows
    if option == 'standalone':
        df_covale_links_filt_ptnr1_polypep = df_covale_links.copy()
        df_covale_links_filt_ptnr2_polypep = df_covale_links.copy()

    # If linked, filter struct_conn to keep only rows linked to polypeptide
    elif option == 'linked_to_polypep':
        df_covale_links_filt_ptnr1_polypep = df_covale_links[df_covale_links[
            "ptnr1_label_asym_id"].isin(polypep_asym_ids)
        ]
        df_covale_links_filt_ptnr2_polypep = df_covale_links[df_covale_links[
            "ptnr2_label_asym_id"].isin(polypep_asym_ids)
        ]

    # Get struct_conn insts as set
    covale_ptnr1_inst = df_covale_links_filt_ptnr2_polypep.apply(
        lambda r: f"{r['ptnr1_auth_asym_id']}_"
                  f"{r['ptnr1_label_comp_id']}_"
                  f"{r['ptnr1_auth_seq_id']}_"
                  f"{r['pdbx_ptnr1_PDB_ins_code']}",
        axis=1,
    )
    covale_ptnr1_inst_set = set(covale_ptnr1_inst.to_list())

    covale_ptnr2_inst = df_covale_links_filt_ptnr1_polypep.apply(
        lambda r: f"{r['ptnr2_auth_asym_id']}_"
                  f"{r['ptnr2_label_comp_id']}_"
                  f"{r['ptnr2_auth_seq_id']}_"
                  f"{r['pdbx_ptnr2_PDB_ins_code']}",
        axis=1,
    )
    covale_ptnr2_inst_set = set(covale_ptnr2_inst.to_list())

    covale_inst_set = covale_ptnr1_inst_set.union(covale_ptnr2_inst_set)

    # Remove insts in struct_conn set
    if option == 'standalone':
        insts_set_to_keep = atom_site_inst_set.difference(covale_inst_set)

    # Keep insts that are linked to polypep in struct_conn set
    elif option == 'linked_to_polypep':
        insts_set_to_keep = atom_site_inst_set.intersection(covale_inst_set)

    # Convert insts set to keep into df
    insts_to_keep_2d_list = []
    for inst in insts_set_to_keep:
        inst_as_list = inst.split("_")
        insts_to_keep_2d_list.append([str(x) for x in inst_as_list])

    inst_columns = [
        "auth_asym_id",
        "label_comp_id",
        "auth_seq_id",
        "pdbx_PDB_ins_code",
    ]
    insts_to_keep_df = pd.DataFrame(
        insts_to_keep_2d_list,
        columns=inst_columns,
    )

    # Filter atom_site to keep only ones where insts are set to keep
    atom_site_rows = pd.merge(
        atom_site_rows, insts_to_keep_df, on=inst_columns, how="inner"
    )

    return atom_site_rows


def gen_replace_mapping_file(mmcif_obj):
    """Generate replace map file by finding all instances of CCDs to replace in entry

    Args:
        mmcif_obj (mmcif.mmcifHandling): Entry mmCIF object
    """

    # Read replace datasets into DF
    df_to_replace = pd.read_csv(f"ccds_to_replace.csv", dtype=str, na_filter=False)
    df_atom_mappings = pd.read_csv(f"replace_mapping.csv", dtype=str, na_filter=False)

    # Get sorted asym IDs and mmCIF categories
    polypep_asym_ids = get_polypeptide_asym_ids(mmcif_obj)
    nonpoly_asym_ids = get_nonpoly_asym_ids(mmcif_obj)
    dep_id = mmcif_obj.get_cat_item_value("struct", "entry_id")
    df_atom_site = mmcif_category_to_df(mmcif_obj, "atom_site")
    df_covale_links = mmcif_category_to_df(mmcif_obj, "struct_conn")
    df_covale_links = df_covale_links[df_covale_links["conn_type_id"] == "covale"]

    # Create empty DF for mapping CIF categories
    df_inst_assign = pd.DataFrame()
    df_atom_map = pd.DataFrame()

    # Using these files and info from the mmCIF entry file, make the mapping file
    for index, row in df_to_replace.iterrows():
        df_row_mappings = df_atom_mappings[
            df_atom_mappings["original_ccd_id"] == row["ccd_id_to_replace"]
        ]

        # Find all rows with the CCD ID to replace
        atom_site_rows = df_atom_site[
            df_atom_site["label_comp_id"] == row["ccd_id_to_replace"]
        ]

        # Find all rows where CCD in polypeptide
        if row["ccd_type"] == "residue":
            atom_site_rows = atom_site_rows[
                atom_site_rows["label_asym_id"].isin(polypep_asym_ids)
            ]

        # Find all rows where CCD linked to polypeptide
        elif row["ccd_type"] == "linked":
            atom_site_rows = filter_atom_site_rows(
                "linked_to_polypep",
                atom_site_rows,
                nonpoly_asym_ids,
                polypep_asym_ids,
                df_covale_links,
            )

        # Find all rows where CCD does not form any struct_conns
        elif row["ccd_type"] == "standalone":
            atom_site_rows = filter_atom_site_rows(
                "standalone",
                atom_site_rows,
                nonpoly_asym_ids,
                polypep_asym_ids,
                df_covale_links,
            )

        # Reformat data into inst_id format
        inst_id_rows = atom_site_rows.apply(
            lambda r: f"1_"
            f"{r['auth_asym_id']}_"
            f"{r['label_comp_id']}_"
            f"{r['auth_seq_id']}_"
            f"{r['pdbx_PDB_ins_code']}",
            axis=1,
        )

        inst_id_list = sorted(list(set(inst_id_rows.to_list())))
        inst_id_list = [s.replace("?", "") for s in inst_id_list]

        # If no instances to split skip
        if len(inst_id_list) == 0:
            continue

        # From inst_ids generate the CIF categories
        df_inst_assign_chunk = pd.DataFrame(
            {"inst_id": inst_id_list, "het_id": row["ccd_id_new"]}
        )

        df_atom_map_chunk = pd.merge(df_inst_assign_chunk, df_row_mappings, how="cross")
        df_atom_map_chunk = df_atom_map_chunk[
            ["inst_id", "original_atom_id", "new_ccd_id", "new_atom_id"]
        ]
        df_atom_map_chunk = df_atom_map_chunk.rename(
            columns={
                "original_atom_id": "inst_atom_name",
                "new_ccd_id": "reference_id",
                "new_atom_id": "reference_atom_name",
            }
        )

        df_inst_assign = pd.concat([df_inst_assign, df_inst_assign_chunk])
        df_atom_map = pd.concat([df_atom_map, df_atom_map_chunk])

    # Create the mapping file
    output_map_path = f"{dep_id}_replace_mapping.cif"
    with open(output_map_path, "w") as file:
        file.write(f"data_{dep_id}\n")

    # Populate the mapping file
    mmcif_map_obj = mmcifHandling("")
    mmcif_map_obj.set_input_mmcif(output_map_path)
    mmcif_map_obj.parse_mmcif()

    replace_mmcif_category_with_df(
        mmcif_map_obj, "pdbx_instance_assignment", df_inst_assign
    )
    replace_mmcif_category_with_df(mmcif_map_obj, "pdbx_atom_mapping", df_atom_map)

    # Write output
    mmcif_map_obj.set_output_mmcif(output_map_path)
    mmcif_map_obj.write_mmcif()


def run():
    """Run replace on input entries hardcoded for now"""

    cI = ConfigInfo(getSiteId())
    cICommon = ConfigInfoAppCommon(getSiteId())

    input_dir_path = "data/test_datasets"
    os.chdir(input_dir_path)

    # Load annotation pack and other env variables
    annot_pack_path = cI.get("SITE_ANNOT_TOOLS_PATH")
    site_pack_path = cI.get("SITE_PACKAGES_PATH")
    pdb2glycan_path = f"{site_pack_path}/pdb2glycan/bin/PDB2Glycan"
    cc_path = cICommon.get_site_cc_cvs_path()
    prd_path = cICommon.get_site_prd_cvs_path()

    # Set env variables
    os.environ["RCSBROOT"] = annot_pack_path
    os.environ["COMP_PATH"] = cc_path
    os.environ["PRD_PATH"] = prd_path
    os.environ["PDB2GLYCAN"] = pdb2glycan_path

    # Copy entry to output path
    mmcif_path = "D_1000209044_model_P1.cif.V25"   # 4OO to 4II residue
    # mmcif_path = "D_1290012633_model_P1.cif.V12"   # HEC to HEM standalone
    # mmcif_path = "D_1292115687_model_P1.cif.V41"   # HEM to HEC linked
    # mmcif_path = "D_1292132189_model_P1.cif.V15"   # HEC to HEM linked (NO CHANGE)
    # mmcif_path = "D_1292135360_model_P1.cif.V13"   # HEM to HEC standalone (NO CHANGE)
    output_path = f"{mmcif_path}.new"
    shutil.copy2(mmcif_path, output_path)

    # Read mmCIF
    mmcif_obj = mmcifHandling("")
    mmcif_obj.set_input_mmcif(output_path)
    mmcif_obj.parse_mmcif()

    dep_id = mmcif_obj.get_cat_item_value("struct", "entry_id")

    # Gen mapping file
    gen_replace_mapping_file(mmcif_obj)
    mapping_file = f"{dep_id}_replace_mapping.cif"

    # Run replace command
    run_replace(
        annot_pack_path,
        dep_id,
        output_path,
        output_path,
        mapping_file,
    )


if __name__ == "__main__":
    run()

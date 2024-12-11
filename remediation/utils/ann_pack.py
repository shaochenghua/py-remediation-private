"""Functions to run annotation pack tools"""

import os
import subprocess
import sys

from wwpdb.utils.dp.RcsbDpUtility import RcsbDpUtility
from wwpdb.utils.config.ConfigInfo import getSiteId


def run_ann_pack_tool(tool_name, input_model_path, output_model_path, log_path=""):
    """Run annotation pack tool using RCSBDpUtility

    If the process fails then the script stops and an error is printed

    Args:
        tool_name (str): Tool name in RCSBDpUtility
        input_model_path (str): Relative path to input model
        output_model_path (str): Output model path
        log_path (str): Path to output log location (if empty don't create log file)

    Returns:
        None

    """

    dp = RcsbDpUtility(tmpPath=".", siteId=getSiteId(), verbose=True, log=sys.stderr)
    dp.imp(input_model_path)
    result = dp.op(tool_name)

    if result != 0:
        print(f"Error: {tool_name} failed running on {input_model_path}")
        sys.exit(1)

    if log_path:
        dp.expLog(log_path)

    dp.exp(output_model_path)
    dp.cleanup()


def run_struct_conn_gen(input_model_path, output_model_path, log_path=""):
    """Regenerate struct_conn for model file

    Args:
        input_model_path (str): Relative path to input model
        output_model_path (str): Output model path
        log_path (str): Path to output log location (if empty don't create log file)

    Returns:
        None
    """

    run_ann_pack_tool(
        "annot-link-ssbond", input_model_path, output_model_path, log_path
    )


def run_struct_conn_and_pcm_gen(input_model_path, output_model_path, log_path=""):
    """Regenerate struct_conn and PCM data for model file

    Args:
        input_model_path (str): Relative path to input model
        output_model_path (str): Output model path
        log_path (str): Path to output log location (if empty don't create log file)

    Returns:
        None
    """

    run_ann_pack_tool(
        "annot-link-ssbond-with-ptm", input_model_path, output_model_path, log_path
    )


def run_geometry_update(input_model_path, output_model_path, log_path=""):
    """Update geometry for model file

    Args:
        input_model_path (str): Relative path to input model
        output_model_path (str): Output model path
        log_path (str): Path to output log location (if empty don't create log file)

    Returns:
        None

    """

    run_ann_pack_tool(
        "annot-validate-geometry", input_model_path, output_model_path, log_path
    )


def run_solvent_update(input_model_path, output_model_path, log_path=""):
    """Update solvent data for model file

    Args:
        input_model_path (str): Relative path to input model
        output_model_path (str): Output model path
        log_path (str): Path to output log location (if empty don't create log file)

    Returns:
        None

    """

    run_ann_pack_tool(
        "annot-reposition-solvent", input_model_path, output_model_path, log_path
    )


def run_distant_solvent_update(input_model_path, output_model_path, log_path=""):
    """Update distant solvent data for model file

    Args:
        input_model_path (str): Relative path to input model
        output_model_path (str): Output model path
        log_path (str): Path to output log location (if empty don't create log file)

    Returns:
        None

    """

    run_ann_pack_tool(
        "annot-distant-solvent", input_model_path, output_model_path, log_path
    )


def run_secondary_structure_update(input_model_path, output_model_path, log_path=""):
    """Update secondary structure data for model file

    Args:
        input_model_path (str): Relative path to input model
        output_model_path (str): Output model path
        log_path (str): Path to output log location (if empty don't create log file)

    Returns:
        None

    """

    run_ann_pack_tool(
        "annot-secondary-structure", input_model_path, output_model_path, log_path
    )


def run_base_pair_info(input_model_path, output_model_path, log_path=""):
    """Update nucleic acid base pair data for model file

    Args:
        input_model_path (str): Relative path to input model
        output_model_path (str): Output model path
        log_path (str): Path to output log location (if empty don't create log file)

    Returns:
        None

    """

    run_ann_pack_tool(
        "annot-base-pair-info", input_model_path, output_model_path, log_path
    )


def run_maxit_cif2cif(input_model_path, output_model_path):
    """Update cif model file using Maxit

    This can be used to update categories such as entity_poly

    Args:
        input_model_path (str): Relative path to input model
        output_model_path (str): Output model path

    Returns:
        None

    """

    run_ann_pack_tool("cif2cif", input_model_path, output_model_path)


def run_merge_polymer(
    annot_pack_path, input_model_path, output_model_path, group_arg_list
):
    """Run the MergePolymer annotation pack tool

    This tool Merges either 2 polymer sequences or 1 non-polymer and 1 polymer sequence.

    Args:
        annot_pack_path (str): Annotation pack absolute path
        input_model_path (str): Relative path to input model
        output_model_path (str): Output model path
        group_arg_list (list): List of values that should be added as group arguments
                             e.g. ["1_ACE_132_,1", "2_ACE_432_,2"]

    Returns:
        None

    """

    cmd = [
        f"{annot_pack_path}/bin/MergePolymer",
        "-input",
        input_model_path,
        "-output",
        output_model_path,
    ]

    for group_value in group_arg_list:
        cmd.extend(["-group", group_value])

    cmd_result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )

    # Raise error if the command results in error return code
    if cmd_result.returncode != 0:
        print(f"Error: Fault detected in command: \n" f"{' '.join(cmd)}")
        sys.exit(1)


def run_split_polymer(
    annot_pack_path, input_model_path, output_model_path, split_arg_list
):
    """Run the SplitPolymer annotation pack tool

    This tool splits a polymer sequence

    Args:
        annot_pack_path (str): Annotation pack absolute path
        input_model_path (str): Relative path to input model
        output_model_path (str): Output model path
        split_arg_list (list): List of values that should be added as split arguments
                             e.g. ["A:MYR_1_GLY_2", "B:MYR_1_GLY_2"]

    Returns:
        None

    """

    cmd = [
        f"{annot_pack_path}/bin/SplitPolymer",
        "-input",
        input_model_path,
        "-output",
        output_model_path,
    ]

    for group_value in split_arg_list:
        cmd.extend(["-split", group_value])

    cmd_result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )

    # Raise error if the command results in error return code
    if cmd_result.returncode != 0:
        print(f"Error: Fault detected in command: \n" f"{' '.join(cmd)}")
        sys.exit(1)


def run_split(
    annot_pack_path,
    input_model_path,
    output_model_path,
    resid_details,
    mapping_template,
):
    """Within a PDB entry split 1 polymer CCD instance into two CCDs

    Where there are multiple instances this must be run multiple times
    Writes output entry file to disk.

    Args:
        annot_pack_path (str): Annotation pack absolute path
        input_model_path (str): Relative path to input model to remediate
        output_model_path (str): Output model path
        resid_details (str): Details of residue to remediate
            - Format is {auth_asym_id}_{ccd_id}_{auth_seq_id}_{empty or PDB ins code}
            - e.g. B_MYK_9_
        mapping_template (str): Path for mapping template in .cif format

    Returns:
        None
    """

    # Temp files
    orig_cif = f"{resid_details}.orig.cif"
    merge_cif = f"{resid_details}.merge.cif"
    comp_cif = f"{resid_details}.comp.cif"
    mapping_cif = f"{resid_details}.mapping.cif"
    temp_log = "temp.log"
    temp_files = [
        orig_cif,
        merge_cif,
        comp_cif,
        mapping_cif,
        temp_log,
        "GetCombineCoord.log",
        "GenMappingFile.log",
        "UpdateEntry.log",
    ]

    # Commands to prepare files for update script
    get_combine_coord_cmd = (
        f"{annot_pack_path}/bin/GetCombineCoord",
        "-input",
        input_model_path,
        "-output_orig",
        orig_cif,
        "-output_merge",
        merge_cif,
        "-output_comp",
        comp_cif,
        "-group",
        resid_details,
        "-log",
        temp_log,
    )

    gen_mapping_cmd = (
        f"{annot_pack_path}/bin/GenMappingFile",
        "-orig_cif",
        orig_cif,
        "-merge_cif",
        merge_cif,
        "-comp_cif",
        comp_cif,
        "-chopper_cif",
        mapping_template,
        "-output",
        mapping_cif,
        "-option",
        "split",
        "-log",
        temp_log,
    )

    # Command to run update and save output to disk
    update_entry_cmd = (
        f"{annot_pack_path}/bin/UpdateEntry",
        "-input",
        input_model_path,
        "-output",
        output_model_path,
        "-mapping",
        f"{resid_details}.mapping.cif",
        "-split_polymer_residue",
        "-log",
        temp_log,
    )

    # Run commands and return errors
    cmds = [get_combine_coord_cmd, gen_mapping_cmd, update_entry_cmd]
    for cmd in cmds:
        cmd_result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )

        # Raise error if the command results in error return code
        if cmd_result.returncode != 0:
            print(
                f"Error: Check mapping files - "
                f"Fault detected in command: \n"
                f"{' '.join(cmd)}"
            )
            sys.exit(1)

    # Here update struct_ref categories

    # Remove temp files
    for file in temp_files:
        try:
            os.remove(file)
        except FileNotFoundError:
            pass


def run_merge(
    annot_pack_path,
    input_model_path,
    output_model_path,
    list_map_cif_files,
):
    """Within a PDB entry merge 2 CCDs into 1 polymer CCD

    Writes output entry file to disk

    Args:
        annot_pack_path (str): Annotation pack absolute path
        input_model_path (str): PDB entry to remediate relative path
        output_model_path (str): Output path for PDB entry
        list_map_cif_files (list): List of map cif files required for merge command
        mapping_template (str): Path for mapping template in .cif format

    Returns:
        None
    """

    # Create list of temp files
    temp_log = "temp.log"
    temp_files = list_map_cif_files + [temp_log]

    # Create command to run update and save output to disk
    update_entry_cmd = [
        f"{annot_pack_path}/bin/UpdateEntry",
        "-input",
        input_model_path,
        "-output",
        output_model_path,
    ]

    for map_cif in list_map_cif_files:
        update_entry_cmd.extend(["-mapping", map_cif])

    update_entry_cmd.extend(["-merge_polymer_residue", "-log", temp_log])

    # Run command and return errors
    cmd_result = subprocess.run(
        update_entry_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )

    # Raise error if the command results in error return code
    if cmd_result.returncode != 0:
        print(
            f"Error: Check mapping files - "
            f"Fault detected in command: \n"
            f"{' '.join(update_entry_cmd)}"
        )
        sys.exit(1)

    # Here update struct_ref categories

    # Remove temp files
    for file in temp_files:
        try:
            os.remove(file)
        except FileNotFoundError:
            pass


def run_replace(
    annot_pack_path, input_model_path, output_model_path, mappings_template
):
    """Within a PDB entry all instances of 1 CCD with another CCD

    Writes output entry file to disk

    Args:
        annot_pack_path (str): Annotation pack absolute path
        input_model_path (str): PDB entry to remediate relative path
        output_model_path (str): Output path for PDB entry
        mapping_template (str): Path for mapping template in .cif format

    Returns:
        None

    """

    # Create list of temp files
    temp_log = "temp.log"
    temp_files = [temp_log, mappings_template, "updateInstance.log"]

    update_instance_cmd = (
        f"{annot_pack_path}/bin/updateInstance",
        "-i",
        input_model_path,
        "-o",
        output_model_path,
        "-assign",
        mappings_template,
        "-log",
        temp_log,
    )

    # Run command and return errors
    cmd_result = subprocess.run(
        update_instance_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )

    # Raise error if the command results in error return code
    if cmd_result.returncode != 0:
        print(
            f"Error: Check mapping files - "
            f"Fault detected in command: \n"
            f"{' '.join(update_instance_cmd)}"
        )
        sys.exit(1)

    # Here update struct_ref categories

    # Remove temp files
    for file in temp_files:
        try:
            os.remove(file)
        except FileNotFoundError:
            pass

##
# File:  update_ccd_type.py
# Date:  Created for updating CCD type fields
# Updates:
##
"""
Script to update CCD files with new chem_comp.type and chem_comp.pdbx_type values
based on information from a CSV file.

Usage:
    # Local output (for testing)
    python update_ccd_type.py --csv_file ccds_with_ccd_type_to_update.csv --annotator YOUR_NAME --output_dir ./output --output_mode local

    # Production output (when ready)
    python update_ccd_type.py --csv_file ccds_with_ccd_type_to_update.csv --annotator YOUR_NAME --output_dir /path/to/production --output_mode production
"""

import argparse
import csv
import logging
import os
import sys
from datetime import date, datetime

from wwpdb.io.file.mmCIFUtil import mmCIFUtil
from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId

logger = logging.getLogger()


def get_config_info_variable(variable):
    """
    gets variables from OneDep's site-config
    Your environment is presumed to be set with the correct OneDep siteID - e.g. PDBE_PROD
    """
    cI = ConfigInfo(getSiteId())
    return cI.get(variable.upper())


def load_csv_data(csv_file):
    """
    Loads the CSV file and returns a dictionary mapping Component_ID to update data.
    
    Returns:
        dict: {component_id: {'new_type': value, 'new_pdbx_type': value, 
                              'old_type': value, 'old_pdbx_type': value}}
    """
    update_data = {}
    
    if not os.path.exists(csv_file):
        logger.error("CSV file not found: {}".format(csv_file))
        return update_data
    
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            component_id = row['Component_ID'].strip().upper()
            if component_id:
                update_data[component_id] = {
                    'old_type': row.get('old_chem_comp.type', '').strip(),
                    'new_type': row.get('new_chem_comp.type', '').strip(),
                    'old_pdbx_type': row.get('old_chem_comp.pdbx_type', '').strip(),
                    'new_pdbx_type': row.get('new_chem_comp.pdbx_type', '').strip(),
                }
    
    logger.info("Loaded {} CCDs from CSV file".format(len(update_data)))
    return update_data


def update_ccd(input_file, output_file, annotator, siteID, new_type, new_pdbx_type, 
               old_type=None, old_pdbx_type=None, validate=True):
    """
    Updates a CCD file with new type values.
    
    Args:
        input_file: Path to input CCD file
        output_file: Path to output CCD file
        annotator: Name of annotator doing the update
        siteID: Site ID (e.g., 'PDBE')
        new_type: New value for chem_comp.type
        new_pdbx_type: New value for chem_comp.pdbx_type
        old_type: Expected old value for chem_comp.type (for validation)
        old_pdbx_type: Expected old value for chem_comp.pdbx_type (for validation)
        validate: Whether to validate old values match expected values
    """
    logging.debug('input file: {}'.format(input_file))
    logging.debug('output file: {}'.format(output_file))
    
    if not os.path.exists(input_file):
        logger.error("Input file not found: {}".format(input_file))
        return False
    
    cifObj = mmCIFUtil(filePath=input_file)
    
    comp_id = cifObj.GetSingleValue("chem_comp", "id")
    
    # Validate old values if provided
    if validate:
        current_type = cifObj.GetSingleValue("chem_comp", "type")
        current_pdbx_type = cifObj.GetSingleValue("chem_comp", "pdbx_type")
        
        if old_type and current_type != old_type:
            logger.warning("Type mismatch for {}: expected '{}', found '{}'".format(
                comp_id, old_type, current_type))
            # Continue anyway, but log the warning
        
        if old_pdbx_type and current_pdbx_type != old_pdbx_type:
            logger.warning("Pdbx_type mismatch for {}: expected '{}', found '{}'".format(
                comp_id, old_pdbx_type, current_pdbx_type))
            # Continue anyway, but log the warning
    
    # Check for empty new values and skip with warning
    if not new_type and not new_pdbx_type:
        logger.warning("Skipping {}: both new_type and new_pdbx_type are empty".format(comp_id))
        return False
    
    if not new_type:
        logger.warning("Skipping chem_comp.type update for {}: new_type is empty".format(comp_id))
    
    if not new_pdbx_type:
        logger.warning("Skipping chem_comp.pdbx_type update for {}: new_pdbx_type is empty".format(comp_id))
    
    # Update chem_comp.pdbx_modified_date to today's date YYYY-MM-DD format
    cifObj.UpdateSingleRowValue("chem_comp", "pdbx_modified_date", 0, str(date.today()))
    
    # Update chem_comp.type if new value provided
    if new_type:
        cifObj.UpdateSingleRowValue("chem_comp", "type", 0, new_type)
        logger.info("Updated chem_comp.type to '{}' for {}".format(new_type, comp_id))
    
    # Update chem_comp.pdbx_type if new value provided
    if new_pdbx_type:
        cifObj.UpdateSingleRowValue("chem_comp", "pdbx_type", 0, new_pdbx_type)
        logger.info("Updated chem_comp.pdbx_type to '{}' for {}".format(new_pdbx_type, comp_id))
    
    # Add an audit record
    new_audit_data = ['pdbx_chem_comp_audit', [{'comp_id': comp_id,
                                                'date': str(date.today()),
                                                'processing_site': siteID,
                                                'action_type': "Modify linking type",
                                                'annotator': annotator,
                                                'details': "DATAQUALITY-1962"}]
                      ]
    
    if new_audit_data[0] not in cifObj.GetCategories():
        cifObj.AddCategory(new_audit_data[0], new_audit_data[1][0].keys())
    cifObj.InsertData(new_audit_data[0], new_audit_data[1])
    
    # Ensure output directory exists
    output_dir = os.path.dirname(output_file)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    # Write the output file
    cifObj.WriteCif(output_file)
    logger.info("Successfully updated and wrote {}".format(output_file))
    return True


def get_input_ccd_file(ccd, ccd_root_path=None):
    """
    Gets the full path to a CCD file within OneDep. 
    This uses site-config which stores the variables - 
    the variable SITE_CC_CVS_PATH is top level of the CCD path 
    e.g. /nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3
    
    Path structure:
    - 3 characters: use first letter (e.g., A1G -> /A/A1G/A1G.cif)
    - 5 characters: use last two letters (e.g., A1H2D -> /2D/A1H2D/A1H2D.cif)
    
    Args:
        ccd: Component ID
        ccd_root_path: Optional root path to CCD directory. If not provided, tries to get from config.
    """
    ccd = ccd.upper()
    
    # Use provided path or try to get from config
    if not ccd_root_path:
        try:
            ccd_root_path = get_config_info_variable('SITE_CC_CVS_PATH')
        except Exception as e:
            logger.debug("Could not get SITE_CC_CVS_PATH from config: {}".format(e))
    
    if not ccd_root_path:
        logger.error("CCD root path not provided and SITE_CC_CVS_PATH not found in config.")
        logger.error("Please provide --ccd_root_path argument or set up environment configuration.")
        return None
    
    # Determine subdirectory based on CCD ID length
    if len(ccd) == 3:
        # 3 characters: use first letter
        subdir = ccd[0]
    elif len(ccd) == 5:
        # 5 characters: use last two letters
        subdir = ccd[-2:]
    else:
        logger.warning("Unexpected CCD ID length for {}: {}. Using first letter as fallback.".format(ccd, len(ccd)))
        subdir = ccd[0]
    
    ccd_file = os.path.join(ccd_root_path, subdir, ccd, '{}.cif'.format(ccd))
    logger.debug("Input file path for {}: {}".format(ccd, ccd_file))
    return ccd_file


def get_output_file(ccd, output_dir, output_mode='local', ccd_root_path=None):
    """
    Sets the output filename for the updated CCD file.
    
    Path structure:
    - 3 characters: use first letter (e.g., A1G -> /A/A1G/A1G.cif)
    - 5 characters: use last two letters (e.g., A1H2D -> /2D/A1H2D/A1H2D.cif)
    
    Args:
        ccd: Component ID
        output_dir: Output directory
        output_mode: 'local' or 'production'
        ccd_root_path: Optional root path to CCD directory (for production mode)
    """
    ccd = ccd.upper()
    
    if output_mode == 'production':
        # For production, use the same directory structure as input
        if not ccd_root_path:
            try:
                ccd_root_path = get_config_info_variable('SITE_CC_CVS_PATH')
            except Exception as e:
                logger.debug("Could not get SITE_CC_CVS_PATH from config: {}".format(e))
        
        if ccd_root_path:
            # Determine subdirectory based on CCD ID length
            if len(ccd) == 3:
                # 3 characters: use first letter
                subdir = ccd[0]
            elif len(ccd) == 5:
                # 5 characters: use last two letters
                subdir = ccd[-2:]
            else:
                logger.warning("Unexpected CCD ID length for {}: {}. Using first letter as fallback.".format(ccd, len(ccd)))
                subdir = ccd[0]
            
            ccd_file = os.path.join(ccd_root_path, subdir, ccd, '{}.cif'.format(ccd))
            return ccd_file
        else:
            logger.error("Could not get production output path for {}: CCD root path not available".format(ccd))
            # Fall back to local output
            return os.path.join(output_dir, '{}.cif'.format(ccd))
    else:
        # For local output, just use the output directory
        return os.path.join(output_dir, '{}.cif'.format(ccd))


def run_process(ccd, update_info, output_dir, annotator, siteID, output_mode='local', ccd_root_path=None):
    """
    Runs the update process for a single CCD.
    
    Args:
        ccd: Component ID
        update_info: Dictionary with update information from CSV
        output_dir: Output directory
        annotator: Annotator name
        siteID: Site ID
        output_mode: 'local' or 'production'
        ccd_root_path: Optional root path to CCD directory
    """
    if not ccd:
        return False
    
    # Get input file - always read from production (since script can only run in production)
    input_file = get_input_ccd_file(ccd, ccd_root_path=ccd_root_path)
    
    if not input_file:
        logger.error("Could not get production input path for {}. Skipping.".format(ccd))
        return False
    
    if not os.path.exists(input_file):
        logger.error("Input file does not exist: {}. Skipping.".format(input_file))
        return False
    
    # Get output file
    output_file = get_output_file(ccd=ccd, output_dir=output_dir, output_mode=output_mode, ccd_root_path=ccd_root_path)
    
    # Run the update
    return update_ccd(
        input_file=input_file,
        output_file=output_file,
        annotator=annotator,
        siteID=siteID,
        new_type=update_info.get('new_type'),
        new_pdbx_type=update_info.get('new_pdbx_type'),
        old_type=update_info.get('old_type'),
        old_pdbx_type=update_info.get('old_pdbx_type'),
        validate=True
    )


def main():
    parser = argparse.ArgumentParser(
        description='Update CCD files with new type values from CSV file'
    )
    parser.add_argument('-d', '--debug', help='debugging', action='store_const', 
                       dest='loglevel', const=logging.DEBUG, default=logging.INFO)
    parser.add_argument('--ccd_list', help='list of chem comp IDs in comma separated list (optional, overrides CSV)', 
                       type=str, default='')
    parser.add_argument('--ccd_list_file', help='list of chem comp IDs in a file - one per line (optional, overrides CSV)', 
                       type=str)
    parser.add_argument('--csv_file', help='CSV file with Component_ID and update values', 
                       type=str, required=True)
    parser.add_argument('--annotator', help='annotator doing the task', type=str, required=True)
    parser.add_argument('--siteID', help='site doing the update', type=str, default='PDBE')
    parser.add_argument('--output_dir', help='output directory (for local mode)', type=str, required=True)
    parser.add_argument('--output_mode', help='output mode: local (for testing) or production (for actual updates)', 
                       type=str, choices=['local', 'production'], default='local')
    parser.add_argument('--ccd_root_path', help='Root path to CCD directory (e.g., /nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3). If not provided, tries to get from config.', 
                       type=str, default=None)

    args = parser.parse_args()

    if not sys.argv[1:]:
        parser.print_help()
        exit()

    # Set up logging to both console and file
    # Create output directory if it doesn't exist
    if not os.path.exists(args.output_dir):
        os.makedirs(args.output_dir)
    
    # Set up log file in output directory
    log_filename = os.path.join(args.output_dir, 'update_ccd_type_{}.log'.format(
        datetime.now().strftime('%Y%m%d_%H%M%S')))
    
    # Configure logging with both console and file handlers
    logger.setLevel(args.loglevel)
    
    # Remove any existing handlers
    logger.handlers = []
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(args.loglevel)
    console_formatter = logging.Formatter('%(levelname)s:%(name)s:%(message)s')
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    # File handler
    file_handler = logging.FileHandler(log_filename)
    file_handler.setLevel(args.loglevel)
    file_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)
    
    logger.info("Log file: {}".format(log_filename))
    logger.info("=" * 60)
    logger.info("Starting CCD type update process")
    logger.info("=" * 60)

    # Determine CCD root path
    ccd_root_path = args.ccd_root_path
    if ccd_root_path:
        logger.info("Using provided CCD root path: {}".format(ccd_root_path))
        if not os.path.exists(ccd_root_path):
            logger.warning("Provided CCD root path does not exist: {}".format(ccd_root_path))
    else:
        # Try to get from config
        try:
            ccd_root_path = get_config_info_variable('SITE_CC_CVS_PATH')
            if ccd_root_path:
                logger.info("Using CCD root path from config: {}".format(ccd_root_path))
            else:
                logger.warning("SITE_CC_CVS_PATH is not set in config.")
                logger.warning("Please provide --ccd_root_path argument or set up environment configuration.")
        except Exception as e:
            logger.warning("Could not access production config: {}. This may cause issues.".format(e))
            logger.warning("Please provide --ccd_root_path argument.")

    # Load CSV data
    csv_data = load_csv_data(args.csv_file)
    if not csv_data:
        logger.error("No data loaded from CSV file. Exiting.")
        sys.exit(1)

    # Determine which CCDs to process
    ccd_list = []
    
    # If CCD list is provided via command line or file, use that (subset of CSV)
    if args.ccd_list:
        ccd_list.extend([ccd.strip().upper() for ccd in args.ccd_list.split(',') if ccd.strip()])
    
    if args.ccd_list_file:
        if os.path.exists(args.ccd_list_file):
            with open(args.ccd_list_file) as in_file:
                for l in in_file:
                    if l.strip():
                        ccd_list.append(l.strip().upper())
    
    # If no specific list provided, process all CCDs from CSV
    if not ccd_list:
        ccd_list = list(csv_data.keys())
        logger.info("Processing all {} CCDs from CSV file".format(len(ccd_list)))
    else:
        logger.info("Processing {} CCDs from provided list".format(len(ccd_list)))
        # Filter to only include CCDs that are in the CSV
        ccd_list = [ccd for ccd in ccd_list if ccd in csv_data]

    # Process each CCD
    success_count = 0
    error_count = 0
    
    for ccd in ccd_list:
        if ccd not in csv_data:
            logger.warning("CCD {} not found in CSV data. Skipping.".format(ccd))
            error_count += 1
            continue
        
        update_info = csv_data[ccd]
        logger.info("Processing CCD: {}".format(ccd))
        
        if run_process(ccd=ccd, update_info=update_info, output_dir=args.output_dir, 
                     annotator=args.annotator, siteID=args.siteID, output_mode=args.output_mode,
                     ccd_root_path=ccd_root_path):
            success_count += 1
        else:
            error_count += 1
    
    logger.info("=" * 60)
    logger.info("Processing complete:")
    logger.info("  Success: {}".format(success_count))
    logger.info("  Errors:  {}".format(error_count))
    logger.info("  Total:   {}".format(success_count + error_count))
    logger.info("=" * 60)
    logger.info("Log file saved to: {}".format(log_filename))


if __name__ == '__main__':
    main()


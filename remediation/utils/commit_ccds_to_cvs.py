##
# File:  commit_ccds_to_cvs.py
# Date:  Created for committing updated CCD files to CVS
# Description: Script to commit CCD files to CVS repository with comprehensive logging
##
"""
Script to commit CCD files to CVS (Central Versioning System) repository.

This script can be used after update_ccd_type.py to commit the updated CCD files to CVS.
It supports multiple input methods and generates a summary CSV report.

Usage:
    # Commit CCDs from a list
    python commit_ccds_to_cvs.py --ccd_list "BJF,TUK,DBU" --commit_message "Update CCD type fields"

    # Commit CCDs from a file (one CCD ID per line)
    python commit_ccds_to_cvs.py --ccd_list_file ccds_to_commit.txt --commit_message "Update CCD type fields"

    # Commit CCDs from a folder (finds all .cif files)
    python commit_ccds_to_cvs.py --ccd_folder ./output --commit_message "Update CCD type fields"

    # Dry run (test without actually committing)
    python commit_ccds_to_cvs.py --ccd_list "BJF,TUK" --commit_message "Update CCD type fields" --dry-run

    # Combine multiple input methods
    python commit_ccds_to_cvs.py --ccd_list "BJF,TUK" --ccd_list_file more_ccds.txt --commit_message "Update CCD type fields"
"""

import argparse
import csv
import logging
import os
import sys
from datetime import datetime

# Try to import from OneDep/wwPDB packages (like update_ccd_type.py)
try:
    from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
    HAS_CONFIG = True
except ImportError:
    HAS_CONFIG = False

# Try to import CVS utilities from py-remediation (if installed)
try:
    from wwpdb.remediation.utils.cvs import run_cvs_commit
    HAS_CVS_UTILS = True
except ImportError:
    HAS_CVS_UTILS = False

# If CVS utils not available, define it locally
if not HAS_CVS_UTILS:
    import subprocess

    def run_cvs_commit(file_id, file_path, message, output_log_path, suppress_errors=False):
        """Run cvs commit (local implementation if py-remediation utils not available)
        
        The CWD must be already within the CVS repo for this to work
        
        Args:
            file_id (str): CCD/PRD ID for the file
            file_path (str): file path of file to commit to CVS (relative to CVS repo root)
            message (str): commit message
            output_log_path (str): file path of the log file
            suppress_errors (bool): if True, commit errors do not terminate script
        
        Returns:
            bool: True if successful, False if error occurs
        """
        command_commit = ["cvs", "commit", "-m", message, file_path]
        
        fcommit = subprocess.run(command_commit)
        if fcommit.returncode == 0:
            with open(output_log_path, "a") as file:
                file.write(f"{file_id} successfully committed \n")
            return True
        else:
            with open(output_log_path, "a") as file:
                file.write(f"Error occurred during CVS commit of {file_id} \n")
            
            if not suppress_errors:
                raise RuntimeError(f"Error occurred during CVS commit of {file_id}")
            
            return False

logger = logging.getLogger()


def get_ccd_relative_path(ccd_id, cvs_root_path):
    """
    Get the relative path to a CCD file from the CVS repository root.
    
    Path structure:
    - 3 characters: use first letter (e.g., A1G -> A/A1G/A1G.cif)
    - 5 characters: use last two letters (e.g., A1H2D -> 2D/A1H2D/A1H2D.cif)
    
    Args:
        ccd_id: Component ID
        cvs_root_path: Root path of CVS repository
    
    Returns:
        str: Relative path from CVS root (e.g., "A/ATP/ATP.cif")
    """
    ccd_id = ccd_id.upper()
    
    # Determine subdirectory based on CCD ID length
    if len(ccd_id) == 3:
        # 3 characters: use first letter
        subdir = ccd_id[0]
    elif len(ccd_id) == 5:
        # 5 characters: use last two letters
        subdir = ccd_id[-2:]
    else:
        logger.warning("Unexpected CCD ID length for {}: {}. Using first letter as fallback.".format(
            ccd_id, len(ccd_id)))
        subdir = ccd_id[0]
    
    relative_path = os.path.join(subdir, ccd_id, '{}.cif'.format(ccd_id))
    return relative_path


def extract_ccd_id_from_filename(filename):
    """
    Extract CCD ID from a filename.
    
    Args:
        filename: Filename (e.g., "ATP.cif" or "/path/to/ATP.cif")
    
    Returns:
        str: CCD ID (uppercase) or None if not a valid CCD filename
    """
    # Get just the filename without path
    basename = os.path.basename(filename)
    
    # Remove extension
    if basename.endswith('.cif'):
        ccd_id = basename[:-4].upper()
        # Validate: should be 3 or 5 characters, alphanumeric
        if len(ccd_id) in [3, 5] and ccd_id.isalnum():
            return ccd_id
    
    return None


def collect_ccd_ids_from_args(args):
    """
    Collect CCD IDs from various input methods.
    
    Args:
        args: Parsed command line arguments
    
    Returns:
        set: Set of unique CCD IDs
    """
    ccd_ids = set()
    
    # From comma-separated list
    if args.ccd_list:
        for ccd in args.ccd_list.split(','):
            ccd = ccd.strip().upper()
            if ccd:
                ccd_ids.add(ccd)
    
    # From file
    if args.ccd_list_file:
        if os.path.exists(args.ccd_list_file):
            with open(args.ccd_list_file, 'r', encoding='utf-8') as f:
                for line in f:
                    ccd = line.strip().upper()
                    if ccd:
                        ccd_ids.add(ccd)
        else:
            logger.error("CCD list file not found: {}".format(args.ccd_list_file))
    
    # From folder
    if args.ccd_folder:
        if os.path.exists(args.ccd_folder):
            for root, dirs, files in os.walk(args.ccd_folder):
                for file in files:
                    if file.endswith('.cif'):
                        file_path = os.path.join(root, file)
                        ccd_id = extract_ccd_id_from_filename(file_path)
                        if ccd_id:
                            ccd_ids.add(ccd_id)
                        else:
                            logger.warning("Could not extract CCD ID from filename: {}".format(file_path))
        else:
            logger.error("CCD folder not found: {}".format(args.ccd_folder))
    
    return ccd_ids


def commit_ccd_to_cvs(ccd_id, cvs_root_path, commit_message, log_file_path, suppress_errors=True, dry_run=False):
    """
    Commit a single CCD file to CVS.
    
    Note: This function should be called when the current working directory is already
    set to the CVS repository root.
    
    Args:
        ccd_id: Component ID
        cvs_root_path: Root path of CVS repository (for reference, CWD should already be here)
        commit_message: Commit message
        log_file_path: Path to log file
        suppress_errors: Whether to suppress errors and continue
        dry_run: If True, simulate the commit without actually committing
    
    Returns:
        tuple: (success: bool, error_message: str or None)
    """
    try:
        # Get relative path
        relative_path = get_ccd_relative_path(ccd_id, cvs_root_path)
        
        # Check if file exists in CVS repo (using relative path since we're in CVS root)
        if not os.path.exists(relative_path):
            error_msg = "File not found in CVS repository: {} (relative path: {})".format(
                os.path.join(cvs_root_path, relative_path), relative_path)
            logger.error(error_msg)
            return False, error_msg
        
        if dry_run:
            # Dry run: just log what would be committed
            logger.info("[DRY RUN] Would commit CCD: {} with message: '{}'".format(ccd_id, commit_message))
            logger.info("[DRY RUN] File path: {}".format(relative_path))
            # Log to file
            with open(log_file_path, "a") as file:
                file.write(f"[DRY RUN] {ccd_id} would be committed (file exists, ready to commit) \n")
            return True, None
        
        # Actual commit using CVS utility
        result = run_cvs_commit(
            file_id=ccd_id,
            file_path=relative_path,
            message=commit_message,
            output_log_path=log_file_path,
            suppress_errors=suppress_errors
        )
        
        if result:
            logger.info("Successfully committed CCD: {}".format(ccd_id))
            return True, None
        else:
            error_msg = "CVS commit failed for {}".format(ccd_id)
            logger.error(error_msg)
            return False, error_msg
            
    except Exception as e:
        error_msg = "Error committing {}: {}".format(ccd_id, str(e))
        logger.error(error_msg)
        return False, error_msg


def main():
    parser = argparse.ArgumentParser(
        description='Commit CCD files to CVS repository',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument('-d', '--debug', help='Enable debug logging', 
                       action='store_const', dest='loglevel', 
                       const=logging.DEBUG, default=logging.INFO)
    parser.add_argument('--ccd_list', 
                       help='Comma-separated list of CCD IDs (e.g., "BJF,TUK,DBU")', 
                       type=str, default='')
    parser.add_argument('--ccd_list_file', 
                       help='File containing CCD IDs, one per line', 
                       type=str)
    parser.add_argument('--ccd_folder', 
                       help='Folder containing CCD .cif files (will find all .cif files)', 
                       type=str)
    parser.add_argument('--commit_message', 
                       help='Commit message for CVS', 
                       type=str, required=True)
    parser.add_argument('--cvs_path', 
                       help='Path to CVS repository root (e.g., /nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3). If not provided, tries to get from config.', 
                       type=str, default=None)
    parser.add_argument('--output_dir', 
                       help='Output directory for logs and summary CSV (default: current directory)', 
                       type=str, default='.')
    parser.add_argument('--summary_csv', 
                       help='Filename for summary CSV (default: cvs_commit_summary_YYYYMMDD_HHMMSS.csv)', 
                       type=str, default=None)
    parser.add_argument('--dry-run', 
                       help='Dry run mode: simulate commits without actually committing to CVS', 
                       action='store_true', dest='dry_run')

    args = parser.parse_args()

    if not sys.argv[1:]:
        parser.print_help()
        exit()

    # Set up output directory
    if not os.path.exists(args.output_dir):
        os.makedirs(args.output_dir)
    
    # Convert output_dir to absolute path (before we change directory)
    args.output_dir = os.path.abspath(args.output_dir)
    
    # Set up logging
    log_filename = os.path.join(args.output_dir, 'cvs_commit_{}.log'.format(
        datetime.now().strftime('%Y%m%d_%H%M%S')))
    log_filename = os.path.abspath(log_filename)  # Ensure absolute path
    
    logger.setLevel(args.loglevel)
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
    if args.dry_run:
        logger.info("Starting CVS commit process (DRY RUN MODE - no actual commits will be made)")
    else:
        logger.info("Starting CVS commit process")
    logger.info("=" * 60)
    
    # Get CVS root path
    cvs_root_path = args.cvs_path
    if not cvs_root_path:
        if HAS_CONFIG:
            try:
                cICommon = ConfigInfoAppCommon()
                cvs_root_path = cICommon.get_site_cc_cvs_path()
                logger.info("Using CVS path from config: {}".format(cvs_root_path))
            except Exception as e:
                logger.error("Could not get CVS path from config: {}".format(e))
                logger.error("Please provide --cvs_path argument.")
                sys.exit(1)
        else:
            logger.error("ConfigInfoAppCommon not available and --cvs_path not provided.")
            logger.error("Please provide --cvs_path argument.")
            sys.exit(1)
    
    if not os.path.exists(cvs_root_path):
        logger.error("CVS repository path does not exist: {}".format(cvs_root_path))
        sys.exit(1)
    
    # Collect CCD IDs from various input methods
    ccd_ids = collect_ccd_ids_from_args(args)
    
    if not ccd_ids:
        logger.error("No CCD IDs found. Please provide --ccd_list, --ccd_list_file, or --ccd_folder")
        sys.exit(1)
    
    logger.info("Found {} unique CCD IDs to commit".format(len(ccd_ids)))
    
    # Change to CVS repository directory (required for CVS operations)
    original_cwd = os.getcwd()
    try:
        os.chdir(cvs_root_path)
        logger.info("Changed working directory to CVS repository: {}".format(cvs_root_path))
        
        # Process each CCD
        results = []
        success_count = 0
        error_count = 0
        
        for ccd_id in sorted(ccd_ids):
            logger.info("Processing CCD: {}".format(ccd_id))
            success, error_msg = commit_ccd_to_cvs(
                ccd_id=ccd_id,
                cvs_root_path=cvs_root_path,
                commit_message=args.commit_message,
                log_file_path=log_filename,
                suppress_errors=True,
                dry_run=args.dry_run
            )
            
            status = 'Success' if success else 'Failed'
            if args.dry_run and success:
                status = 'Would commit (dry-run)'
            
            results.append({
                'ccd_id': ccd_id,
                'status': status,
                'error_message': error_msg if error_msg else ''
            })
            
            if success:
                success_count += 1
            else:
                error_count += 1
        
        # Write summary CSV (use absolute path since we're in CVS directory)
        if args.summary_csv:
            summary_csv_path = os.path.join(args.output_dir, args.summary_csv)
        else:
            summary_csv_path = os.path.join(args.output_dir, 'cvs_commit_summary_{}.csv'.format(
                datetime.now().strftime('%Y%m%d_%H%M%S')))
        summary_csv_path = os.path.abspath(summary_csv_path)  # Ensure absolute path
        
        with open(summary_csv_path, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['ccd_id', 'status', 'error_message']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(results)
        
        logger.info("=" * 60)
        if args.dry_run:
            logger.info("Processing complete (DRY RUN):")
            logger.info("  Would commit: {}".format(success_count))
            logger.info("  Would fail:  {}".format(error_count))
        else:
            logger.info("Processing complete:")
            logger.info("  Success: {}".format(success_count))
            logger.info("  Failed:  {}".format(error_count))
        logger.info("  Total:   {}".format(len(ccd_ids)))
        logger.info("=" * 60)
        logger.info("Summary CSV saved to: {}".format(summary_csv_path))
        logger.info("Log file saved to: {}".format(log_filename))
        
    finally:
        # Restore original working directory
        os.chdir(original_cwd)


if __name__ == '__main__':
    main()


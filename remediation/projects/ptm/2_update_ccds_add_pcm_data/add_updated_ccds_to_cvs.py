"""Copy all updated CCD files to local CVS"""

import sys

# Local import
sys.path.append("../../../../")
from remediation.utils.cvs import copy_ccd_files_to_cvs_local


def run():

    # Input list of CCDs to copy
    ccd_list_file = "data/cvs_to_commit_file_lists/ccd_list_to_commit.txt"
    ccd_path = "data/updated_ccd_files"
    copy_ccd_files_to_cvs_local(ccd_list_file, ccd_path)


if __name__ == "__main__":
    run()

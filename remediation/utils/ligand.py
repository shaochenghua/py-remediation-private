"""Utils related to ligand definitions and file paths"""

import os

# All the amino acids CCD IDs that occur naturally in polypeptides (incl. D-amino acids)
std_amino_acids = [
        "ALA",
        "ARG",
        "ASN",
        "ASP",
        "CYS",
        "GLN",
        "GLU",
        "GLY",
        "HIS",
        "ILE",
        "LEU",
        "LYS",
        "MET",
        "PHE",
        "PRO",
        "PYL",
        "SEC",
        "SER",
        "THR",
        "TRP",
        "TYR",
        "VAL",
        "DAL",
        "DAR",
        "DSG",
        "DAS",
        "DCY",
        "DGN",
        "DGL",
        "DHI",
        "DIL",
        "DLE",
        "DLY",
        "MED",
        "DPN",
        "DPR",
        "DSN",
        "DTH",
        "DTR",
        "DTY",
        "DVA",
    ]

# All amino acids CCD IDs + ACE/NH2 that occur naturally in polypeptides
# (incl. D-amino acids)
std_amino_acids_ACE_NH2 = [
        "ACE",
        "ALA",
        "ARG",
        "ASN",
        "ASP",
        "CYS",
        "GLN",
        "GLU",
        "GLY",
        "HIS",
        "ILE",
        "LEU",
        "LYS",
        "MET",
        "NH2",
        "PHE",
        "PRO",
        "PYL",
        "SEC",
        "SER",
        "THR",
        "TRP",
        "TYR",
        "VAL",
        "DAL",
        "DAR",
        "DSG",
        "DAS",
        "DCY",
        "DGN",
        "DGL",
        "DHI",
        "DIL",
        "DLE",
        "DLY",
        "MED",
        "DPN",
        "DPR",
        "DSN",
        "DTH",
        "DTR",
        "DTY",
        "DVA",
    ]

# By default it is assumed that the 3 letter code is L- not D- chirality
std_amino_acids_one_to_three_letter_dict = {
        "A": "ALA",
        "R": "ARG",
        "N": "ASN",
        "D": "ASP",
        "C": "CYS",
        "Q": "GLN",
        "E": "GLU",
        "G": "GLY",
        "H": "HIS",
        "I": "ILE",
        "L": "LEU",
        "K": "LYS",
        "M": "MET",
        "F": "PHE",
        "P": "PRO",
        "O": "PYL",
        "U": "SEC",
        "S": "SER",
        "T": "THR",
        "W": "TRP",
        "Y": "TYR",
        "V": "VAL",
    }


std_amino_acids_three_to_one_letter_dict = {
        "ALA": "A",
        "ARG": "R",
        "ASN": "N",
        "ASP": "D",
        "CYS": "C",
        "GLN": "Q",
        "GLU": "E",
        "GLY": "G",
        "HIS": "H",
        "ILE": "I",
        "LEU": "L",
        "LYS": "K",
        "MET": "M",
        "PHE": "F",
        "PRO": "P",
        "PYL": "O",
        "SEC": "U",
        "SER": "S",
        "THR": "T",
        "TRP": "W",
        "TYR": "Y",
        "VAL": "V",
        "DAL": "A",
        "DAR": "R",
        "DSG": "N",
        "DAS": "D",
        "DCY": "C",
        "DGN": "Q",
        "DGL": "E",
        "DHI": "H",
        "DIL": "I",
        "DLE": "L",
        "DLY": "K",
        "MED": "M",
        "DPN": "F",
        "DPR": "P",
        "DSN": "S",
        "DTH": "T",
        "DTR": "W",
        "DTY": "Y",
        "DVA": "V",
}

def get_ccd_path(ccd_id, cICommon, relative_path=False):
    """Get the full path to a CCD file within OneDep

    This uses site-config, which holds the CCD CVS path.

    OneDep ligand-dict-v3 layout:
      - 3-character codes: {first_char}/{ccd_id}/{ccd_id}.cif  (e.g. 4/4DU/4DU.cif)
      - 5-character codes: {last_two_chars}/{ccd_id}/{ccd_id}.cif  (e.g. 9V/A1I9V/A1I9V.cif)

    Args:
        ccd_id (str): CCD ID
        cICommon (obj): Object containing the sites common OneDep config info
        relative_path (bool): If True, return relative path from ligand-dict-v3 root dir

    Returns:
        str: Full path where the CCD file is located in OneDep

    """

    ccd_id = ccd_id.upper()

    if relative_path:
        ccd_root_path = ""
    else:
        ccd_root_path = cICommon.get_site_cc_cvs_path()

    if len(ccd_id) == 5:
        dir_key = ccd_id[-2:]
    else:
        dir_key = ccd_id[0]
    ccd_file = os.path.join(ccd_root_path, dir_key, ccd_id, f"{ccd_id}.cif")

    return ccd_file


def get_prd_path(prd_id, cICommon):
    """Get the full path to a PRD file within OneDep

    This uses site-config, which holds the PRD CVS path

    Args:
        prd_id (str): PRD ID
        cICommon (obj): Object containing the sites common OneDep config info

    Returns:
        str: Full path where the PRD file is located in OneDep

    """

    prd_id = prd_id.upper()
    prd_root_path = cICommon.get_site_prd_cvs_path()
    prd_file = os.path.join(prd_root_path, prd_id[-1], f"{prd_id}.cif")

    return prd_file


def get_prdcc_path(prd_id, cICommon):
    """Get the full path to a PRDCC file within OneDep

    This uses site-config, which holds the PRDCC CVS path

    Args:
        prd_id (str): PRD ID
        cICommon (obj): Object containing the sites common OneDep config info

    Returns:
        str: Full path where the PRDCC file is located in OneDep

    """

    prd_id = prd_id.upper()
    prdcc_root_path = cICommon.get_site_prdcc_cvs_path()
    prdcc_file = os.path.join(prdcc_root_path, prd_id[-1], f"PRDCC_{prd_id[4:]}.cif")

    return prdcc_file


def add_audit_row(ccd_obj, action_type, date, site, annotator_initials, details):
    """Adds row to pdbx_chem_comp_audit

    Adds pdbx_chem_comp_audit record to ccd object.

    Args:
        ccd_obj (mmCIF_handling.mmcifHandling): CCD CIF object to be updated
        action_type (str): Action type string
        date (str): Date of audit row in string format "%Y-%m-%d"
        site (str): wwPDB site audit written at
        annotator_initials (str): Annotator initials
        details (str): Details of changes

    Returns:
        None

    """

    # Get CCD ID
    ccd_id = ccd_obj.get_cat_item_value("chem_comp", "id", row=0)

    # Dictionary used to add data to category
    audit_dict = {
        "items": [
            "comp_id",
            "action_type",
            "date",
            "processing_site",
            "annotator",
            "details",
        ],
        "values": [[ccd_id, action_type, date, site, annotator_initials, details]],
    }

    # Add record to pdbx_chem_comp_audit
    ccd_obj.add_data_to_category({"pdbx_chem_comp_audit": audit_dict})


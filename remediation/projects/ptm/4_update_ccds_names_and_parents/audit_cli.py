"""Shared CLI flags for pdbx_chem_comp_audit rows on CCD updates."""

import argparse


def add_audit_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--annotator",
        default="MGB",
        help="pdbx_chem_comp_audit.annotator initials (default: MGB)",
    )
    parser.add_argument(
        "--processing-site",
        default="PDBE",
        dest="processing_site",
        help="pdbx_chem_comp_audit.processing_site (default: PDBE)",
    )
    parser.add_argument(
        "--details",
        default="PTM remediation",
        help="pdbx_chem_comp_audit.details (default: PTM remediation)",
    )

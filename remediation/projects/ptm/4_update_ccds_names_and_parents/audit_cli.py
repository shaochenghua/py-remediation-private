"""Shared CLI flags for pdbx_chem_comp_audit rows on CCD updates."""

import argparse


def add_ccd_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--ccd",
        default=None,
        help="Comma-separated CCD IDs to process (default: all rows in the input CSVs)",
    )


def parse_ccd_ids(raw):
    if not raw:
        return None
    ccd_ids = [part.strip().upper() for part in str(raw).split(",") if part.strip()]
    return ccd_ids or None


def filter_df_to_ccds(df, ccd_ids, id_col="ccd_id"):
    """Keep CSV rows for --ccd. Missing IDs are skipped with a message."""
    if not ccd_ids:
        return df
    ids_in_csv = set(df[id_col].astype(str).str.upper())
    missing = [ccd_id for ccd_id in ccd_ids if ccd_id not in ids_in_csv]
    if missing:
        print(f"--ccd not in this CSV (skipped): {', '.join(missing)}")
    filtered = df[df[id_col].astype(str).str.upper().isin(ccd_ids)].copy()
    if filtered.empty:
        print("No matching CCD rows; nothing to update.")
    else:
        print(f"Restricted to {len(filtered)} CCD row(s): {', '.join(filtered[id_col])}")
    return filtered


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

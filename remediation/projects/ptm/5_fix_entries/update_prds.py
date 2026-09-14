"""Standalone PTM PRD / PRDCC dictionary remap.

Independent of the stage-5 entry loop and NMR. Only split / merge / replace
change Comp_IDs. Rows with prd_prdcc_id_remap=N are left alone.

Default is dry-run. --write reads prd-v3 / prdcc-v3 (OneDep site-config) and
writes data/updated_prd_files/. For a laptop test, pass local --prd / --prdcc.

Examples:
  python update_prds.py
  python update_prds.py --prd-id PRD_002234
  python update_prds.py --prd-id PRD_002234 --write
  python update_prds.py --prd-id PRD_002234 --prd path/PRD_002234.cif \\
    --prdcc path/PRDCC_002234.cif --out-dir out --write
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from typing import Dict, List, Optional, Sequence

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "../../../.."))
if SCRIPT_DIR not in sys.path:
    sys.path.append(SCRIPT_DIR)
if REPO_ROOT not in sys.path:
    sys.path.append(REPO_ROOT)

from remediation.utils.fixes.update_prd_files import (  # noqa: E402
    build_maps_for_prd,
    prdcc_filename,
    run_for_prd,
    run_on_local_file,
)
from run_remediation_2026 import load_rel_entries, read_handling_data  # noqa: E402

PRD_INVENTORY = os.path.join(
    SCRIPT_DIR, "data", "input_datasets", "ptm_remediation_list_of_affected_prds.csv"
)
DEFAULT_OUT_DIR = os.path.join(SCRIPT_DIR, "data", "updated_prd_files")
DEFAULT_SUMMARY = os.path.join(
    SCRIPT_DIR, "data", "output_summaries", "prd_summary_log.csv"
)
IDENTITY_PROCESSES = ("split", "merge", "replace")


def _parse_id_list(raw: Optional[str]) -> Optional[List[str]]:
    if not raw:
        return None
    ids = [part.strip().upper() for part in str(raw).split(",") if part.strip()]
    return ids or None


def _parse_entries(value) -> List[str]:
    text = str(value).strip().strip('"')
    if not text or text in {"?", "N"}:
        return []
    return [part.strip().upper() for part in text.split(",") if part.strip()]


def _parse_processes(value) -> List[str]:
    text = str(value).strip()
    if not text or text in {"?", "N"}:
        return list(IDENTITY_PROCESSES)
    parts = [part.strip() for part in text.replace(";", ",").split(",") if part.strip()]
    allowed = set(IDENTITY_PROCESSES)
    parsed = [part for part in parts if part in allowed]
    return parsed or list(IDENTITY_PROCESSES)


def load_prd_inventory() -> pd.DataFrame:
    return pd.read_csv(PRD_INVENTORY, dtype=str, keep_default_na=False)


def select_prd_rows(prd_df: pd.DataFrame, prd_ids: Optional[Sequence[str]]) -> pd.DataFrame:
    remap = prd_df[prd_df["prd_prdcc_id_remap"].astype(str).str.upper() == "Y"].copy()
    if not prd_ids:
        return remap.reset_index(drop=True)
    wanted = {prd_id.upper() for prd_id in prd_ids}
    available = set(prd_df["prd_id"].astype(str).str.upper())
    unknown = sorted(wanted - available)
    if unknown:
        raise SystemExit("Unknown --prd-id (not in PRD inventory): " + ", ".join(unknown))
    selected = remap[remap["prd_id"].astype(str).str.upper().isin(wanted)].copy()
    skipped = sorted(
        wanted
        - set(selected["prd_id"].astype(str).str.upper())
    )
    if skipped:
        print(
            "Skipping --prd-id with prd_prdcc_id_remap=N (no Comp_ID change): "
            + ", ".join(skipped)
        )
    return selected.reset_index(drop=True)


def _seq_map_text(seq_map: dict) -> str:
    if not seq_map:
        return "(no Comp_ID maps)"
    return ", ".join(f"{old}->{new}" for old, new in sorted(seq_map.items()))


def _append_summary(path: str, rows: Sequence[Dict[str, str]]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    frame = pd.DataFrame(rows)
    write_header = not os.path.isfile(path) or os.path.getsize(path) == 0
    frame.to_csv(path, mode="a", index=False, header=write_header)


def _update_one_prd(
    prd_id: str,
    atom_map,
    seq_map,
    out_dir: str,
    annotator: str,
    processing_site: str,
    details: str,
    input_prd: Optional[str],
    input_prdcc: Optional[str],
) -> Dict[str, str]:
    if input_prd or input_prdcc:
        result = {"prd_updated": "N/A", "prdcc_updated": "N/A"}
        os.makedirs(out_dir, exist_ok=True)
        if input_prd:
            dest = os.path.join(out_dir, os.path.basename(input_prd))
            updated = run_on_local_file(
                input_prd,
                dest,
                annotator=annotator,
                processing_site=processing_site,
                details=details,
                file_type="PRD",
                atom_map=atom_map,
                seq_map=seq_map,
            )
            result["prd_updated"] = "Y" if updated else "N"
        if input_prdcc:
            dest = os.path.join(out_dir, os.path.basename(input_prdcc))
            updated = run_on_local_file(
                input_prdcc,
                dest,
                annotator=annotator,
                processing_site=processing_site,
                details=details,
                file_type="PRDCC",
                atom_map=atom_map,
                seq_map=seq_map,
            )
            result["prdcc_updated"] = "Y" if updated else "N"
        return result
    return run_for_prd(
        prd_id,
        out_dir,
        atom_map,
        seq_map,
        annotator=annotator,
        processing_site=processing_site,
        details=details,
    )


def run(
    prd_ids: Optional[Sequence[str]] = None,
    write: bool = False,
    out_dir: str = DEFAULT_OUT_DIR,
    summary_path: str = DEFAULT_SUMMARY,
    annotator: str = "DH",
    processing_site: str = "PDBE",
    details: str = "PTM remediation",
    input_prd: Optional[str] = None,
    input_prdcc: Optional[str] = None,
) -> List[Dict[str, str]]:
    prd_df = select_prd_rows(load_prd_inventory(), prd_ids)
    if prd_df.empty:
        print("No PRDs with prd_prdcc_id_remap=Y to process")
        return []

    input_dir = os.path.join(SCRIPT_DIR, "data", "input_datasets")
    handling = read_handling_data(input_dir)
    inventory = load_rel_entries(input_dir)

    print(
        f"{'Writing' if write else 'Dry-run for'} {len(prd_df)} PRD(s); "
        f"{'files will be written to ' + out_dir if write else 'no files will be written'}"
    )
    summary_rows: List[Dict[str, str]] = []
    for _, row in prd_df.iterrows():
        prd_id = str(row["prd_id"]).strip().upper()
        processes = _parse_processes(row.get("identity_processes", ""))
        entry_ids = _parse_entries(row.get("entries", ""))
        atom_map, seq_map = build_maps_for_prd(
            prd_id,
            inventory,
            handling,
            processes=processes,
            entry_ids=entry_ids or None,
        )
        map_text = _seq_map_text(seq_map)
        print(
            f"{prd_id}  processes={','.join(processes) or '-'}  "
            f"entries={','.join(entry_ids) or '-'}  maps={map_text}"
        )
        if not write:
            summary_rows.append(
                {
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "prd_id": prd_id,
                    "prd_updated": "N",
                    "prdcc_updated": "N",
                    "status": "would_update" if (atom_map or seq_map) else "no_maps",
                    "identity_processes": ",".join(processes),
                    "entries": ",".join(entry_ids),
                    "maps": map_text,
                }
            )
            continue
        if not atom_map and not seq_map:
            print(f"  skip {prd_id}: no split/merge/replace maps")
            summary_rows.append(
                {
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "prd_id": prd_id,
                    "prd_updated": "N",
                    "prdcc_updated": "N",
                    "status": "no_maps",
                    "identity_processes": ",".join(processes),
                    "entries": ",".join(entry_ids),
                    "maps": map_text,
                }
            )
            continue
        status = _update_one_prd(
            prd_id,
            atom_map,
            seq_map,
            out_dir,
            annotator,
            processing_site,
            details,
            input_prd,
            input_prdcc,
        )
        print(
            f"  PRD={status.get('prd_updated')}  "
            f"PRDCC={status.get('prdcc_updated')}"
            f"{' -> ' + os.path.join(out_dir, prd_id + '.cif') if status.get('prd_updated') == 'Y' else ''}"
            f"{' ; ' + os.path.join(out_dir, prdcc_filename(prd_id)) if status.get('prdcc_updated') == 'Y' else ''}"
        )
        summary_rows.append(
            {
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "prd_id": prd_id,
                "prd_updated": status.get("prd_updated", "N"),
                "prdcc_updated": status.get("prdcc_updated", "N"),
                "status": "updated"
                if status.get("prd_updated") == "Y" or status.get("prdcc_updated") == "Y"
                else "unchanged",
                "identity_processes": ",".join(processes),
                "entries": ",".join(entry_ids),
                "maps": map_text,
            }
        )

    if write and summary_rows:
        _append_summary(summary_path, summary_rows)
        print(f"Wrote summary: {summary_path}")
    would = sum(1 for row in summary_rows if row["status"] == "would_update")
    updated = sum(1 for row in summary_rows if row["status"] == "updated")
    if write:
        print(f"Updated {updated} PRD(s)")
    else:
        print(f"{would} PRD(s) would be remapped")
    return summary_rows


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "PTM PRD/PRDCC dictionary remap. Independent of NMR and entry mmCIF. "
            "Default is dry-run. Pass --write to write local staging files."
        )
    )
    parser.add_argument(
        "--prd-id",
        dest="prd_id",
        help="Comma-separated PRD IDs (default: all prd_prdcc_id_remap=Y rows)",
    )
    parser.add_argument(
        "--prd",
        help="Local PRD CIF (laptop test; do not use OneDep paths)",
    )
    parser.add_argument(
        "--prdcc",
        help="Local PRDCC CIF (laptop test; do not use OneDep paths)",
    )
    parser.add_argument(
        "--out-dir",
        default=DEFAULT_OUT_DIR,
        help="Staging directory for remapped files (default: data/updated_prd_files)",
    )
    parser.add_argument("--annotator", default="DH")
    parser.add_argument(
        "--processing-site",
        default="PDBE",
        dest="processing_site",
    )
    parser.add_argument("--details", default="PTM remediation")
    parser.add_argument(
        "--summary-csv",
        default=DEFAULT_SUMMARY,
        help="Append write results here (default: data/output_summaries/prd_summary_log.csv)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        dest="write",
        action="store_false",
        help="report what would be remapped without writing (default)",
    )
    mode.add_argument(
        "--write",
        dest="write",
        action="store_true",
        help="write remapped PRD/PRDCC files (does not copy into CVS)",
    )
    parser.set_defaults(write=False)
    args = parser.parse_args()

    prd_ids = _parse_id_list(args.prd_id)
    if (args.prd or args.prdcc) and (not prd_ids or len(prd_ids) != 1):
        parser.error("Local --prd / --prdcc requires exactly one --prd-id")

    try:
        run(
            prd_ids=prd_ids,
            write=args.write,
            out_dir=args.out_dir,
            summary_path=args.summary_csv,
            annotator=args.annotator,
            processing_site=args.processing_site,
            details=args.details,
            input_prd=args.prd,
            input_prdcc=args.prdcc,
        )
    except ImportError as exc:
        print(exc)
        print("Activate the OneDep environment before --write, or pass local --prd/--prdcc")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

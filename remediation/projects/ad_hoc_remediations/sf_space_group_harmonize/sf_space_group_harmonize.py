#!/usr/bin/env python3
"""
File:    sf_space_group_harmonize.py
Author:  Deborah Harrus
Summary:
  Harmonize _symmetry.space_group_name_H-M (and Int_Tables_number when present)
  in the archive structure-factor file to match the archive model file.

Requires OneDep environment (wwpdb / PathInfo / archive access).

Example usage:
  # Dry-run (default): report mismatches, do not write
  python sf_space_group_harmonize.py --depids "D_1290036435, D_1290054982"

  # Write next SF archive version when values differ
  python sf_space_group_harmonize.py --depids "D_1290036435,D_1290054982" --write
"""

from __future__ import annotations

import argparse
import csv
import logging
import os
import shutil
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

SG_ATTR = "space_group_name_H-M"
INT_TABLES_ATTR = "Int_Tables_number"
SYMMETRY_CAT = "symmetry"

CSV_COLUMNS = [
    "depid",
    "status",
    "model_file",
    "sf_file",
    "model_space_group",
    "sf_space_group_old",
    "sf_space_group_new",
    "model_int_tables_number",
    "sf_int_tables_number_old",
    "sf_int_tables_number_new",
    "space_group_updated",
    "int_tables_updated",
    "written",
    "output_path",
    "reason",
]


def _import_onedep():
    """Import OneDep / mmcif dependencies (required for archive access)."""
    try:
        from mmcif.io.IoAdapterCore import IoAdapterCore
    except ImportError as exc:
        raise ImportError(
            "mmcif package not available. Activate the OneDep environment first."
        ) from exc

    try:
        from wwpdb.scripts import mmCIF_handling as mmCIF_handling
    except ImportError:
        utils_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "..", "utils")
        )
        if utils_dir not in sys.path:
            sys.path.insert(0, utils_dir)
        try:
            import mmcif as mmCIF_handling  # type: ignore
        except ImportError as exc:
            raise ImportError(
                "mmCIF_handling not available. Activate the OneDep environment first."
            ) from exc

    return IoAdapterCore, mmCIF_handling


def parse_depids(depids_arg: str) -> List[str]:
    """Parse comma or comma-space separated deposition IDs."""
    parts = [p.strip() for p in depids_arg.split(",")]
    depids = [p for p in parts if p]
    if not depids:
        raise ValueError("No deposition IDs found in --depids argument")
    return depids


def _empty_result(depid: str, **overrides: Any) -> Dict[str, str]:
    row = {col: "" for col in CSV_COLUMNS}
    row["depid"] = depid
    row["status"] = "failed"
    row["space_group_updated"] = "N"
    row["int_tables_updated"] = "N"
    row["written"] = "N"
    row.update({k: str(v) for k, v in overrides.items()})
    return row


def _get_attr(symmetry, attr: str, row: int = 0) -> Optional[str]:
    if symmetry is None:
        return None
    if attr not in symmetry.getAttributeList():
        return None
    return symmetry.getValue(attr, row)


def compare_and_update_symmetry(
    symmetry_sf, symmetry_model
) -> Tuple[bool, bool, str, Dict[str, Optional[str]]]:
    """
    Compare model vs SF symmetry and update SF in memory when values differ.

    Returns:
        (sg_updated, int_tables_updated, reason, value_snapshot)
    """
    values: Dict[str, Optional[str]] = {
        "model_space_group": None,
        "sf_space_group_old": None,
        "sf_space_group_new": None,
        "model_int_tables_number": None,
        "sf_int_tables_number_old": None,
        "sf_int_tables_number_new": None,
    }

    if symmetry_model is None:
        return False, False, "No symmetry category in model file", values
    if symmetry_sf is None:
        return False, False, "No symmetry category in SF file", values
    if symmetry_model.getRowCount() > 1:
        return False, False, "Model file has >1 rows in symmetry category", values
    if symmetry_sf.getRowCount() > 1:
        return False, False, "SF file has >1 rows in symmetry category", values

    sg_model = _get_attr(symmetry_model, SG_ATTR)
    sg_sf = _get_attr(symmetry_sf, SG_ATTR)
    values["model_space_group"] = sg_model
    values["sf_space_group_old"] = sg_sf
    values["sf_space_group_new"] = sg_sf

    if sg_model is None:
        return False, False, f"Missing _{SYMMETRY_CAT}.{SG_ATTR} in model file", values
    if sg_sf is None:
        return False, False, f"Missing _{SYMMETRY_CAT}.{SG_ATTR} in SF file", values

    sg_updated = False
    if sg_sf != sg_model:
        symmetry_sf.setValue(sg_model, SG_ATTR, 0)
        values["sf_space_group_new"] = sg_model
        sg_updated = True
        logger.info("Would/will update %s: %r -> %r", SG_ATTR, sg_sf, sg_model)
    else:
        logger.info("Space group already matches: %r", sg_model)

    int_tables_updated = False
    int_in_sf = INT_TABLES_ATTR in symmetry_sf.getAttributeList()
    int_in_model = INT_TABLES_ATTR in symmetry_model.getAttributeList()

    if int_in_sf and int_in_model:
        int_model = _get_attr(symmetry_model, INT_TABLES_ATTR)
        int_sf = _get_attr(symmetry_sf, INT_TABLES_ATTR)
        values["model_int_tables_number"] = int_model
        values["sf_int_tables_number_old"] = int_sf
        values["sf_int_tables_number_new"] = int_sf
        if int_model is not None and int_sf != int_model:
            symmetry_sf.setValue(int_model, INT_TABLES_ATTR, 0)
            values["sf_int_tables_number_new"] = int_model
            int_tables_updated = True
            logger.info(
                "Would/will update %s: %r -> %r", INT_TABLES_ATTR, int_sf, int_model
            )
    elif int_in_sf and not int_in_model:
        values["sf_int_tables_number_old"] = _get_attr(symmetry_sf, INT_TABLES_ATTR)
        logger.warning(
            "Int_Tables_number present in SF but missing in model; leaving SF value unchanged"
        )
    elif int_in_model and not int_in_sf:
        values["model_int_tables_number"] = _get_attr(symmetry_model, INT_TABLES_ATTR)
        logger.info(
            "Int_Tables_number present in model but not in SF; not adding attribute"
        )

    if not sg_updated and not int_tables_updated:
        return False, False, "Space group already matches; no update needed", values

    changed = []
    if sg_updated:
        changed.append(SG_ATTR)
    if int_tables_updated:
        changed.append(INT_TABLES_ATTR)
    return sg_updated, int_tables_updated, f"Updated {', '.join(changed)}", values


def _is_edge_case_failure(reason: str) -> bool:
    return (
        reason.startswith("No ")
        or reason.startswith("Missing ")
        or "rows in symmetry" in reason
    )


def process_entry(
    depid: str, write: bool, IoAdapterCore, mmCIF_handling
) -> Dict[str, str]:
    """Process one deposition ID: compare model/SF symmetry and optionally write."""
    result = _empty_result(depid)
    ch = None
    try:
        ch = mmCIF_handling.mmcifHandling(depID=depid)

        model_path = ch.get_latest_model()
        sf_path = ch.get_latest_sf()
        result["model_file"] = model_path or ""
        result["sf_file"] = sf_path or ""

        if not model_path or not os.path.isfile(model_path):
            result["reason"] = "Model file not found or not accessible"
            logger.warning("%s: %s", depid, result["reason"])
            return result

        if not sf_path or not os.path.isfile(sf_path):
            result["reason"] = "SF file not found or not accessible"
            logger.warning("%s: %s", depid, result["reason"])
            return result

        # Work on a local copy of the SF so the archive original is never rewritten in place
        working_sf = ch.copy_latest_sf_to_working()
        if not working_sf:
            result["reason"] = "Could not copy SF file to working directory"
            logger.warning("%s: %s", depid, result["reason"])
            return result

        io = IoAdapterCore()
        model_containers = io.readFile(model_path)
        sf_containers = io.readFile(working_sf)

        if not model_containers:
            result["reason"] = "Failed to parse model file"
            logger.warning("%s: %s", depid, result["reason"])
            return result
        if not sf_containers:
            result["reason"] = "Failed to parse SF file"
            logger.warning("%s: %s", depid, result["reason"])
            return result

        symmetry_model = model_containers[0].getObj(SYMMETRY_CAT)
        symmetry_sf = sf_containers[0].getObj(SYMMETRY_CAT)

        sg_updated, int_updated, reason, values = compare_and_update_symmetry(
            symmetry_sf, symmetry_model
        )

        for key, value in values.items():
            result[key] = "" if value is None else str(value)
        result["space_group_updated"] = "Y" if sg_updated else "N"
        result["int_tables_updated"] = "Y" if int_updated else "N"
        result["reason"] = reason

        if _is_edge_case_failure(reason):
            result["status"] = "failed"
            logger.warning("%s: %s", depid, reason)
            return result

        if not sg_updated and not int_updated:
            result["status"] = "skipped"
            result["written"] = "N"
            logger.info("%s: %s", depid, reason)
            return result

        if not write:
            result["status"] = "updated"
            result["written"] = "dry-run"
            result["output_path"] = ""
            result["reason"] = f"Dry-run: would update ({reason})"
            logger.info("%s: %s", depid, result["reason"])
            return result

        io.writeFile(working_sf, sf_containers)
        next_sf = ch.get_next_sf()
        if not next_sf:
            result["status"] = "failed"
            result["reason"] = "Could not resolve next SF archive path"
            logger.warning("%s: %s", depid, result["reason"])
            return result

        shutil.copy(working_sf, next_sf)
        ch.set_output_mmcif(output_path=working_sf)

        result["status"] = "updated"
        result["written"] = "Y"
        result["output_path"] = next_sf
        result["reason"] = f"Wrote next SF version ({reason})"
        logger.info("%s: wrote %s", depid, next_sf)
        return result

    except Exception as exc:
        result["status"] = "failed"
        result["reason"] = f"Error processing entry: {exc}"
        logger.exception("%s: %s", depid, result["reason"])
        return result
    finally:
        if ch is not None:
            try:
                if getattr(ch, "working_path", None) and os.path.isdir(ch.working_path):
                    ch.remove_working_path()
            except Exception as cleanup_exc:
                logger.warning("%s: failed to remove working path: %s", depid, cleanup_exc)


def write_results_csv(results: List[Dict[str, str]], csv_path: str) -> None:
    with open(csv_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in results:
            writer.writerow({col: row.get(col, "") for col in CSV_COLUMNS})
    logger.info("Results CSV written to %s (%d rows)", csv_path, len(results))


def write_summary_lists(
    results: List[Dict[str, str]], worked_path: str, failed_path: str
) -> None:
    worked = [r for r in results if r["status"] == "updated" and r["written"] == "Y"]
    dry_worked = [
        r for r in results if r["status"] == "updated" and r["written"] == "dry-run"
    ]
    failed = [r for r in results if r["status"] == "failed"]

    with open(worked_path, "w", encoding="utf-8") as handle:
        for row in worked + dry_worked:
            handle.write(f"{row['depid']}\t{row['reason']}\n")

    with open(failed_path, "w", encoding="utf-8") as handle:
        for row in failed:
            handle.write(f"{row['depid']}\t{row['reason']}\n")

    logger.info("Worked list written to %s", worked_path)
    logger.info("Failed list written to %s", failed_path)


def report_summary(results: List[Dict[str, str]]) -> None:
    updated_written = [
        r for r in results if r["status"] == "updated" and r["written"] == "Y"
    ]
    updated_dry = [
        r for r in results if r["status"] == "updated" and r["written"] == "dry-run"
    ]
    skipped = [r for r in results if r["status"] == "skipped"]
    failed = [r for r in results if r["status"] == "failed"]

    lines = [
        "=" * 60,
        "SF Space Group Harmonize Summary",
        "=" * 60,
        f"Total processed: {len(results)}",
        f"Updated (written): {len(updated_written)}",
        f"Updated (dry-run): {len(updated_dry)}",
        f"Skipped (already matches): {len(skipped)}",
        f"Failed: {len(failed)}",
        "",
        "Worked entries:",
    ]
    if updated_written or updated_dry:
        for row in updated_written + updated_dry:
            lines.append(f"  {row['depid']} - {row['reason']}")
    else:
        lines.append("  (none)")

    lines.append("")
    lines.append("Failed entries:")
    if failed:
        for row in failed:
            lines.append(f"  {row['depid']} - {row['reason']}")
    else:
        lines.append("  (none)")
    lines.append("=" * 60)

    for line in lines:
        print(line)
        logger.info(line)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Harmonize SF _symmetry.space_group_name_H-M (and Int_Tables_number "
            "when present) to match the model file."
        )
    )
    parser.add_argument(
        "--depids",
        required=True,
        help='Comma or comma-space separated deposition IDs, e.g. "D_1, D_2"',
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Report changes without writing (default if --write is not set)",
    )
    mode.add_argument(
        "--write",
        action="store_true",
        default=False,
        help="Write updated SF as the next archive version",
    )
    parser.add_argument(
        "--output-dir",
        default=".",
        help="Directory for CSV and summary output files (default: current directory)",
    )
    args = parser.parse_args()

    write = bool(args.write)

    os.makedirs(args.output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(
        args.output_dir, f"sf_space_group_harmonize_{timestamp}.log"
    )
    csv_path = os.path.join(
        args.output_dir, f"sf_space_group_harmonize_results_{timestamp}.csv"
    )
    worked_path = os.path.join(
        args.output_dir, f"sf_space_group_harmonize_worked_{timestamp}.txt"
    )
    failed_path = os.path.join(
        args.output_dir, f"sf_space_group_harmonize_failed_{timestamp}.txt"
    )

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler(log_path),
            logging.StreamHandler(),
        ],
    )

    try:
        IoAdapterCore, mmCIF_handling = _import_onedep()
    except ImportError as exc:
        logger.error("%s", exc)
        return 2

    depids = parse_depids(args.depids)
    logger.info(
        "Starting SF space-group harmonize: %d depids, mode=%s",
        len(depids),
        "write" if write else "dry-run",
    )

    results = [
        process_entry(
            depid,
            write=write,
            IoAdapterCore=IoAdapterCore,
            mmCIF_handling=mmCIF_handling,
        )
        for depid in depids
    ]
    write_results_csv(results, csv_path)
    write_summary_lists(results, worked_path, failed_path)
    report_summary(results)

    logger.info("Log file: %s", log_path)
    logger.info("Results CSV: %s", csv_path)

    if any(r["status"] == "failed" for r in results):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
File:    clear_sf_status_unrecoverable.py
Author:  Deborah Harrus
Summary:
  DATAQUALITY-2273 — for entries whose archive SF is present but unrecoverable
  (truncated / empty), treat SF as absent: set status_code_sf to '?' and clear
  date_of_sf_release when present.

  Unlike fix_status_code_sf.py, this script does NOT check whether an SF file
  exists in the archive; it always updates the model status fields.

  Default entry list: unrecoverable_sf.txt (1e5i, 1e9l, 1gy1).

Requires OneDep environment (wwpdb / PathInfo / archive access).

Example usage:
  python clear_sf_status_unrecoverable.py --entry_file unrecoverable_sf.txt
  python clear_sf_status_unrecoverable.py --entry_file unrecoverable_sf.txt --write
"""

from __future__ import annotations

import argparse
import csv
import logging
import os
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

STATUS_CAT = "pdbx_database_status"
STATUS_CODE_SF = "status_code_sf"
DATE_OF_SF_RELEASE = "date_of_sf_release"
NULL_VALUE = "?"

CSV_COLUMNS = [
    "entry_id",
    "depid",
    "status",
    "model_file",
    "status_code_sf_old",
    "status_code_sf_new",
    "date_of_sf_release_old",
    "date_of_sf_release_new",
    "fields_updated",
    "written",
    "output_path",
    "reason",
]


def _import_onedep():
    try:
        from wwpdb.scripts.database_handling import database_handling
    except ImportError as exc:
        raise ImportError(
            "database_handling not available. Activate the OneDep environment first."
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
        except ImportError as err:
            raise ImportError(
                "mmCIF_handling not available. Activate the OneDep environment first."
            ) from err

    return database_handling, mmCIF_handling


def _empty_result(entry_id: str = "", depid: str = "", **overrides: Any) -> Dict[str, str]:
    row = {col: "" for col in CSV_COLUMNS}
    row["entry_id"] = entry_id
    row["depid"] = depid
    row["status"] = "failed"
    row["written"] = "N"
    row.update({k: str(v) for k, v in overrides.items()})
    return row


def read_entry_ids(entry_file: Optional[str], entry_list: Optional[str]) -> List[str]:
    entries: List[str] = []
    if entry_list:
        entries.extend(p.strip() for p in entry_list.split(",") if p.strip())
    if entry_file:
        if not os.path.isfile(entry_file):
            raise FileNotFoundError(f"Entry file not found: {entry_file}")
        with open(entry_file, encoding="utf-8") as handle:
            for line in handle:
                value = line.strip()
                if value and not value.startswith("#"):
                    entries.append(value.split()[0])
    seen = set()
    unique: List[str] = []
    for entry in entries:
        key = entry.lower()
        if key not in seen:
            seen.add(key)
            unique.append(entry)
    if not unique:
        raise ValueError("No entries found. Provide --entry_file and/or --entry_list.")
    return unique


def resolve_depid(entry: str, database_handling) -> Tuple[str, str]:
    if entry.startswith("D_"):
        return "", entry
    depid = database_handling().get_depID(pdbid=entry)
    if not depid:
        raise ValueError(f"Could not resolve depID for entry {entry}")
    return entry.lower(), depid


def _is_nullish(value: Optional[str]) -> bool:
    return value is None or value in ("", "?", ".")


def clear_sf_status_fields(ch) -> Tuple[bool, Dict[str, Optional[str]], List[str]]:
    values: Dict[str, Optional[str]] = {
        "status_code_sf_old": None,
        "status_code_sf_new": None,
        "date_of_sf_release_old": None,
        "date_of_sf_release_new": None,
    }
    fields_updated: List[str] = []

    cat = ch.get_category(STATUS_CAT)
    if cat is None:
        return False, values, fields_updated

    attr_list = cat.getAttributeList()

    old_status = ch.get_cat_item_value(STATUS_CAT, STATUS_CODE_SF, row=0)
    values["status_code_sf_old"] = old_status if old_status != "" else None
    if old_status != NULL_VALUE:
        ch.set_item(STATUS_CAT, STATUS_CODE_SF, NULL_VALUE, row_index=0)
        values["status_code_sf_new"] = NULL_VALUE
        fields_updated.append(STATUS_CODE_SF)
        logger.info(
            "Would/will set %s.%s: %r -> %r",
            STATUS_CAT,
            STATUS_CODE_SF,
            old_status,
            NULL_VALUE,
        )
    else:
        values["status_code_sf_new"] = NULL_VALUE
        logger.info("%s.%s already %r", STATUS_CAT, STATUS_CODE_SF, NULL_VALUE)

    if DATE_OF_SF_RELEASE in attr_list:
        old_date = ch.get_cat_item_value(STATUS_CAT, DATE_OF_SF_RELEASE, row=0)
        values["date_of_sf_release_old"] = old_date if old_date != "" else None
        if not _is_nullish(old_date):
            ch.set_item(STATUS_CAT, DATE_OF_SF_RELEASE, NULL_VALUE, row_index=0)
            values["date_of_sf_release_new"] = NULL_VALUE
            fields_updated.append(DATE_OF_SF_RELEASE)
            logger.info(
                "Would/will set %s.%s: %r -> %r",
                STATUS_CAT,
                DATE_OF_SF_RELEASE,
                old_date,
                NULL_VALUE,
            )
        else:
            values["date_of_sf_release_new"] = old_date or NULL_VALUE

    return bool(fields_updated), values, fields_updated


def process_entry(
    entry: str,
    write: bool,
    database_handling,
    mmCIF_handling,
) -> Dict[str, str]:
    """Always clear SF status fields on the latest model (ignore SF presence)."""
    result = _empty_result(entry_id=entry)
    ch = None
    try:
        entry_id, depid = resolve_depid(entry, database_handling)
        result["entry_id"] = entry_id or entry
        result["depid"] = depid

        ch = mmCIF_handling.mmcifHandling(depID=depid)
        model_path = ch.get_latest_model()
        result["model_file"] = model_path or ""
        if not model_path or not os.path.isfile(model_path):
            result["reason"] = "Model file not found or not accessible"
            logger.warning("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        working_cif = ch.copy_latest_model_to_working()
        if not working_cif:
            result["reason"] = "Could not copy model file to working directory"
            logger.warning("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        ch.mmcif = working_cif
        mmcif = ch.parse_mmcif()
        if not mmcif:
            result["reason"] = "Failed to parse model file"
            logger.warning("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        changed, values, fields_updated = clear_sf_status_fields(ch)
        for key, value in values.items():
            result[key] = "" if value is None else str(value)
        result["fields_updated"] = ",".join(fields_updated)

        if not changed:
            result["status"] = "skipped"
            result["reason"] = "Status fields already cleared (no update needed)"
            logger.info("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        if not write:
            result["status"] = "updated"
            result["written"] = "dry-run"
            result["reason"] = (
                f"Dry-run: unrecoverable SF; would clear {', '.join(fields_updated)}"
            )
            logger.info("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        ch.write_mmcif()
        next_model = ch.get_next_model()
        if not next_model:
            result["status"] = "failed"
            result["reason"] = "Could not resolve next model archive path"
            logger.warning("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result
        if not ch.copy_output_to_next_model():
            result["status"] = "failed"
            result["reason"] = "Failed to copy updated model to next archive version"
            logger.warning("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        result["status"] = "updated"
        result["written"] = "Y"
        result["output_path"] = next_model
        result["reason"] = (
            f"Unrecoverable SF; cleared {', '.join(fields_updated)}"
        )
        logger.info(
            "%s (%s): wrote %s — %s",
            result["entry_id"],
            depid,
            next_model,
            result["reason"],
        )
        return result

    except Exception as exc:
        result["status"] = "failed"
        result["reason"] = f"Error processing entry: {exc}"
        logger.exception("%s: %s", entry, result["reason"])
        return result
    finally:
        if ch is not None:
            try:
                if getattr(ch, "working_path", None) and os.path.isdir(ch.working_path):
                    ch.remove_working_path()
            except Exception as cleanup_exc:
                logger.warning(
                    "%s: failed to remove working path: %s", entry, cleanup_exc
                )


def write_results_csv(results: List[Dict[str, str]], csv_path: str) -> None:
    with open(csv_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in results:
            writer.writerow({col: row.get(col, "") for col in CSV_COLUMNS})
    logger.info("Results CSV written to %s (%d rows)", csv_path, len(results))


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
        "DATAQUALITY-2273 clear_sf_status_unrecoverable Summary",
        "=" * 60,
        f"Total processed: {len(results)}",
        f"Updated (written): {len(updated_written)}",
        f"Updated (dry-run): {len(updated_dry)}",
        f"Skipped: {len(skipped)}",
        f"Failed: {len(failed)}",
        "",
        "Updated:",
    ]
    if updated_written or updated_dry:
        for row in updated_written + updated_dry:
            lines.append(f"  {row['entry_id']} ({row['depid']}) - {row['reason']}")
    else:
        lines.append("  (none)")
    lines.append("")
    lines.append("Failed:")
    if failed:
        for row in failed:
            lines.append(f"  {row['entry_id']} ({row['depid']}) - {row['reason']}")
    else:
        lines.append("  (none)")
    lines.append("=" * 60)

    for line in lines:
        print(line)
        logger.info(line)


def main() -> int:
    default_list = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "unrecoverable_sf.txt"
    )

    parser = argparse.ArgumentParser(
        description=(
            "Clear pdbx_database_status SF fields for entries with unrecoverable "
            "archive SF (treat as absent)."
        )
    )
    parser.add_argument(
        "--entry_file",
        default=None,
        help=f"Entry list (default: {default_list} if present)",
    )
    parser.add_argument("--entry_list", default=None, help="Comma-separated PDB IDs")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", default=False)
    mode.add_argument(
        "--write",
        action="store_true",
        default=False,
        help="Write next model archive version",
    )
    parser.add_argument("--output-dir", default=".", help="Output directory for logs/CSV")
    args = parser.parse_args()
    write = bool(args.write)

    entry_file = args.entry_file
    if entry_file is None and args.entry_list is None:
        if os.path.isfile(default_list):
            entry_file = default_list
        else:
            parser.error("Provide --entry_file and/or --entry_list")

    os.makedirs(args.output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(
        args.output_dir, f"clear_sf_status_unrecoverable_{timestamp}.log"
    )
    csv_path = os.path.join(
        args.output_dir, f"clear_sf_status_unrecoverable_results_{timestamp}.csv"
    )

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[logging.FileHandler(log_path), logging.StreamHandler()],
    )

    try:
        database_handling, mmCIF_handling = _import_onedep()
    except ImportError as exc:
        logger.error("%s", exc)
        return 2

    try:
        entries = read_entry_ids(entry_file, args.entry_list)
    except (FileNotFoundError, ValueError) as exc:
        logger.error("%s", exc)
        return 2

    logger.info(
        "Starting clear_sf_status_unrecoverable: %d entries, mode=%s",
        len(entries),
        "write" if write else "dry-run",
    )

    results = [
        process_entry(
            entry,
            write=write,
            database_handling=database_handling,
            mmCIF_handling=mmCIF_handling,
        )
        for entry in entries
    ]
    write_results_csv(results, csv_path)
    report_summary(results)
    logger.info("Log file: %s", log_path)
    logger.info("Results CSV: %s", csv_path)

    if any(r["status"] == "failed" for r in results):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

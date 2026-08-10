#!/usr/bin/env python3
"""
File:    fix_sf_split_categories.py
Author:  Deborah Harrus
Summary:
  DATAQUALITY-2273 follow-up — RelMod SF re-release blocked with
  "Duplicate category name reflns".

  That warning is usually a CIF formatting issue: `_reflns.*` (or other)
  key-value items are interleaved with other categories instead of being
  written as one contiguous block. Example: example/D_1290035089_sf_P1.cif.V1
  (broken) vs .V4 (fixed).

  Fix: read the SF with gemmi (which merges split categories), rebuild the
  block category-by-category, and write the next archive SF version so all
  items of each category are contiguous.

Requires OneDep environment for archive I/O, plus gemmi.

Example usage:
  # Dry-run (default)
  python fix_sf_split_categories.py --entry_file blocked_split_reflns.txt

  # Write next SF archive version
  python fix_sf_split_categories.py --entry_file blocked_split_reflns.txt --write

  # Local file test (no archive)
  python fix_sf_split_categories.py --input-file example/D_1290035089_sf_P1.cif.V1 \\
      --output-file /tmp/fixed.cif
"""

from __future__ import annotations

import argparse
import csv
import logging
import os
import re
import shutil
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

CSV_COLUMNS = [
    "entry_id",
    "depid",
    "status",
    "sf_file",
    "split_categories",
    "written",
    "output_path",
    "reason",
]

# Pair-item line: _category.item value...
PAIR_RE = re.compile(r"^_([A-Za-z0-9_]+)\.")


def _import_gemmi():
    try:
        import gemmi
    except ImportError as exc:
        raise ImportError(
            "gemmi is required. Install gemmi or activate an environment that provides it."
        ) from exc
    return gemmi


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
                if not value or value.startswith("#"):
                    continue
                # Allow "pdb\tdepid\tissue" lines from blocked_entries.txt
                token = value.split("\t")[0].split()[0]
                if token.lower() in {"pdb_id", "entry_id"}:
                    continue
                entries.append(token)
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


def find_split_pair_categories(cif_path: str) -> List[str]:
    """
    Scan a CIF text for non-loop key-value categories whose items are
    interrupted by another category (RelMod 'Duplicate category name' case).
    """
    split: List[str] = []
    seen_finished: set = set()
    current: Optional[str] = None
    in_loop_header = False
    in_loop_data = False
    loop_category: Optional[str] = None

    with open(cif_path, encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("data_"):
                current = None
                in_loop_header = False
                in_loop_data = False
                loop_category = None
                continue
            if line == "loop_":
                if current is not None:
                    seen_finished.add(current)
                current = None
                in_loop_header = True
                in_loop_data = False
                loop_category = None
                continue

            if in_loop_header:
                m = PAIR_RE.match(line)
                if m:
                    loop_category = m.group(1)
                    continue
                # First data row after loop tags
                in_loop_header = False
                in_loop_data = True

            if in_loop_data:
                if line.startswith("_"):
                    # New category/item after loop — end loop
                    in_loop_data = False
                    if loop_category is not None:
                        seen_finished.add(loop_category)
                    loop_category = None
                else:
                    continue

            if line.startswith("_"):
                m = PAIR_RE.match(line)
                if not m:
                    continue
                cat = m.group(1)
                if current is None:
                    current = cat
                elif cat != current:
                    seen_finished.add(current)
                    current = cat
                if cat in seen_finished and cat not in split:
                    split.append(cat)
    return split


def rebuild_cif_contiguous(gemmi, input_path: str, output_path: str) -> None:
    """Read CIF, rebuild block from mmCIF categories, write contiguous pairs/loops."""
    doc = gemmi.cif.read(input_path)
    if len(doc) == 0:
        raise ValueError(f"No CIF blocks in {input_path}")

    old = doc[0]
    new_doc = gemmi.cif.Document()
    new_block = new_doc.add_new_block(old.name)

    for name in old.get_mmcif_category_names():
        cat = old.get_mmcif_category(name)
        new_block.set_mmcif_category(name, cat)

    write_cif(gemmi, new_doc, output_path)


def write_cif(gemmi, doc, output_path: str) -> None:
    """Write CIF preferring key-value pairs for single-row categories."""
    try:
        opts = gemmi.cif.WriteOptions()
        if hasattr(opts, "prefer_pairs"):
            opts.prefer_pairs = True
        doc.write_file(output_path, opts)
    except TypeError:
        # Older gemmi API
        style = getattr(gemmi.cif.Style, "Pdbx", None) or gemmi.cif.Style.Simple
        doc.write_file(output_path, style)


def process_local_file(
    input_file: str, output_file: Optional[str], write: bool, gemmi
) -> Dict[str, str]:
    result = _empty_result(entry_id=os.path.basename(input_file))
    result["sf_file"] = input_file
    try:
        if not os.path.isfile(input_file):
            result["reason"] = f"Input file not found: {input_file}"
            return result

        split = find_split_pair_categories(input_file)
        result["split_categories"] = ",".join(split)

        if not split:
            result["status"] = "skipped"
            result["reason"] = "No split pair-categories detected"
            logger.info("%s: %s", input_file, result["reason"])
            return result

        if not write and not output_file:
            result["status"] = "updated"
            result["written"] = "dry-run"
            result["reason"] = (
                f"Dry-run: would rebuild contiguous categories ({result['split_categories']})"
            )
            logger.info("%s: %s", input_file, result["reason"])
            return result

        out_path = output_file or input_file
        if not write and output_file:
            # Explicit output path implies write even in dry-run naming — still write local out
            pass

        rebuild_cif_contiguous(gemmi, input_file, out_path)
        # Verify
        remaining = find_split_pair_categories(out_path)
        if remaining:
            result["status"] = "failed"
            result["reason"] = f"Rewrite still has split categories: {','.join(remaining)}"
            logger.error("%s: %s", input_file, result["reason"])
            return result

        result["status"] = "updated"
        result["written"] = "Y"
        result["output_path"] = out_path
        result["reason"] = f"Rebuilt contiguous categories ({result['split_categories']})"
        logger.info("%s: wrote %s", input_file, out_path)
        return result
    except Exception as exc:
        result["status"] = "failed"
        result["reason"] = f"Error: {exc}"
        logger.exception("%s: %s", input_file, result["reason"])
        return result


def process_entry(
    entry: str,
    write: bool,
    database_handling,
    mmCIF_handling,
    gemmi,
) -> Dict[str, str]:
    result = _empty_result(entry_id=entry)
    ch = None
    try:
        entry_id, depid = resolve_depid(entry, database_handling)
        result["entry_id"] = entry_id or entry
        result["depid"] = depid

        ch = mmCIF_handling.mmcifHandling(depID=depid)
        sf_path = ch.get_latest_sf()
        result["sf_file"] = sf_path or ""

        if not sf_path or not os.path.isfile(sf_path):
            result["reason"] = "SF file not found or not accessible"
            logger.warning("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        split = find_split_pair_categories(sf_path)
        result["split_categories"] = ",".join(split)

        if not split:
            result["status"] = "skipped"
            result["reason"] = "No split pair-categories detected in latest SF"
            logger.info("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        if not write:
            result["status"] = "updated"
            result["written"] = "dry-run"
            result["reason"] = (
                f"Dry-run: would rebuild SF ({result['split_categories']})"
            )
            logger.info("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        working_sf = ch.copy_latest_sf_to_working()
        if not working_sf:
            result["reason"] = "Could not copy SF file to working directory"
            logger.warning("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        # Rebuild in place in the working copy
        rebuild_cif_contiguous(gemmi, working_sf, working_sf)
        remaining = find_split_pair_categories(working_sf)
        if remaining:
            result["status"] = "failed"
            result["reason"] = (
                f"Rewrite still has split categories: {','.join(remaining)}"
            )
            logger.error("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        next_sf = ch.get_next_sf()
        if not next_sf:
            result["status"] = "failed"
            result["reason"] = "Could not resolve next SF archive path"
            logger.warning("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        shutil.copy(working_sf, next_sf)
        ch.set_output_mmcif(output_path=working_sf)

        result["status"] = "updated"
        result["written"] = "Y"
        result["output_path"] = next_sf
        result["reason"] = f"Wrote next SF version ({result['split_categories']})"
        logger.info("%s (%s): wrote %s", result["entry_id"], depid, next_sf)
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


def write_results_csv(results: Sequence[Dict[str, str]], csv_path: str) -> None:
    with open(csv_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in results:
            writer.writerow({col: row.get(col, "") for col in CSV_COLUMNS})
    logger.info("Results CSV written to %s (%d rows)", csv_path, len(results))


def write_list_file(path: str, rows: Sequence[Dict[str, str]]) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        for row in rows:
            label = row.get("entry_id") or row.get("depid") or ""
            handle.write(
                f"{label}\t{row.get('depid', '')}\t{row.get('split_categories', '')}\t{row.get('reason', '')}\n"
            )
    logger.info("List written to %s (%d rows)", path, len(rows))


def report_summary(results: Sequence[Dict[str, str]]) -> None:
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
        "DATAQUALITY-2273 fix_sf_split_categories Summary",
        "=" * 60,
        f"Total processed: {len(results)}",
        f"Updated (written): {len(updated_written)}",
        f"Updated (dry-run): {len(updated_dry)}",
        f"Skipped (already contiguous): {len(skipped)}",
        f"Failed: {len(failed)}",
        "",
        "Updated:",
    ]
    if updated_written or updated_dry:
        for row in updated_written + updated_dry:
            lines.append(
                f"  {row['entry_id']} ({row['depid']}) [{row['split_categories']}] - {row['reason']}"
            )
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
        os.path.dirname(os.path.abspath(__file__)), "blocked_split_reflns.txt"
    )

    parser = argparse.ArgumentParser(
        description=(
            "Rebuild SF mmCIF files so pair-categories (e.g. reflns) are contiguous, "
            "fixing RelMod 'Duplicate category name reflns' blocks."
        )
    )
    parser.add_argument(
        "--entry_file",
        default=None,
        help=f"PDB IDs / depIDs file (default: {default_list} if present)",
    )
    parser.add_argument(
        "--entry_list",
        default=None,
        help="Comma-separated PDB IDs / depIDs",
    )
    parser.add_argument(
        "--input-file",
        default=None,
        help="Local SF CIF to fix (skips archive); use with --output-file",
    )
    parser.add_argument(
        "--output-file",
        default=None,
        help="Output path for --input-file local rewrite",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Report without writing (default if --write is not set)",
    )
    mode.add_argument(
        "--write",
        action="store_true",
        default=False,
        help="Write next SF archive version (or local --output-file)",
    )
    parser.add_argument(
        "--output-dir",
        default=".",
        help="Directory for CSV / list / log output (default: current directory)",
    )
    args = parser.parse_args()
    write = bool(args.write)

    os.makedirs(args.output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(
        args.output_dir, f"fix_sf_split_categories_{timestamp}.log"
    )
    csv_path = os.path.join(
        args.output_dir, f"fix_sf_split_categories_results_{timestamp}.csv"
    )
    worked_path = os.path.join(
        args.output_dir, f"fix_sf_split_categories_worked_{timestamp}.txt"
    )
    failed_path = os.path.join(
        args.output_dir, f"fix_sf_split_categories_failed_{timestamp}.txt"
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
        gemmi = _import_gemmi()
    except ImportError as exc:
        logger.error("%s", exc)
        return 2

    # Local single-file mode
    if args.input_file:
        result = process_local_file(
            args.input_file,
            output_file=args.output_file,
            write=write or bool(args.output_file),
            gemmi=gemmi,
        )
        write_results_csv([result], csv_path)
        report_summary([result])
        logger.info("Log file: %s", log_path)
        return 0 if result["status"] != "failed" else 1

    entry_file = args.entry_file
    if entry_file is None and args.entry_list is None:
        if os.path.isfile(default_list):
            entry_file = default_list
        else:
            parser.error(
                "Provide --entry_file / --entry_list, or --input-file "
                "(blocked_split_reflns.txt not found)"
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
        "Starting fix_sf_split_categories: %d entries, mode=%s",
        len(entries),
        "write" if write else "dry-run",
    )

    results = [
        process_entry(
            entry,
            write=write,
            database_handling=database_handling,
            mmCIF_handling=mmCIF_handling,
            gemmi=gemmi,
        )
        for entry in entries
    ]

    write_results_csv(results, csv_path)
    write_list_file(
        worked_path,
        [r for r in results if r["status"] == "updated"],
    )
    write_list_file(
        failed_path,
        [r for r in results if r["status"] == "failed"],
    )
    report_summary(results)

    logger.info("Log file: %s", log_path)
    logger.info("Results CSV: %s", csv_path)

    if any(r["status"] == "failed" for r in results):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

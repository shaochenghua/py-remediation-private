#!/usr/bin/env python3
"""
File:    fix_taxonomy_integer.py
Author:  Deborah Harrus
Summary:
  DAOTHER-5175 — NCBI taxonomy IDs must be a single integer. Some archive
  models store two IDs in one field (comma-separated, with or without a
  space). Split those into separate source rows and renumber pdbx_src_id
  per entity from 1.

  Categories (when present):
    entity_src_gen.pdbx_gene_src_ncbi_taxonomy_id
    entity_src_gen.pdbx_host_org_ncbi_taxonomy_id
    entity_src_nat.pdbx_ncbi_taxonomy_id
    pdbx_entity_src_syn.ncbi_taxonomy_id

  Matching organism-name fields (scientific name, common name, genus,
  species, strain) are split with the tax IDs. Other fields are copied.
  A lone ',' is replaced with '?'.

Requires gemmi. Archive I/O requires the OneDep environment.

Example usage:
  # Dry-run (default)
  python fix_taxonomy_integer.py --entry_file affected_entries.txt

  # Write next model archive version
  python fix_taxonomy_integer.py --entry_file affected_entries.txt --write

  # Only this site's entries
  python fix_taxonomy_integer.py --entry_file affected_entries.txt --process-site PDBE

  # Local file test
  python fix_taxonomy_integer.py --input-file tests/fixtures/1ak6_current.cif \\
      --output-file /tmp/1ak6_fixed.cif
"""

from __future__ import annotations

import argparse
import csv
import logging
import os
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

CATEGORY_SPECS: List[Dict[str, Any]] = [
    {
        "category": "entity_src_gen",
        "entity_id": "entity_id",
        "src_id": "pdbx_src_id",
        "tax_groups": [
            {
                "tax_id": "pdbx_gene_src_ncbi_taxonomy_id",
                "companions": [
                    "pdbx_gene_src_scientific_name",
                    "gene_src_common_name",
                    "gene_src_genus",
                    "gene_src_species",
                    "gene_src_strain",
                ],
            },
            {
                "tax_id": "pdbx_host_org_ncbi_taxonomy_id",
                "companions": [
                    "pdbx_host_org_scientific_name",
                    "host_org_common_name",
                    "host_org_genus",
                    "host_org_species",
                    "pdbx_host_org_strain",
                ],
            },
        ],
    },
    {
        "category": "entity_src_nat",
        "entity_id": "entity_id",
        "src_id": "pdbx_src_id",
        "tax_groups": [
            {
                "tax_id": "pdbx_ncbi_taxonomy_id",
                "companions": [
                    "pdbx_organism_scientific",
                    "common_name",
                    "genus",
                    "species",
                    "strain",
                    "pdbx_common_name",
                ],
            },
        ],
    },
    {
        "category": "pdbx_entity_src_syn",
        "entity_id": "entity_id",
        "src_id": "pdbx_src_id",
        "tax_groups": [
            {
                "tax_id": "ncbi_taxonomy_id",
                "companions": [
                    "organism_scientific",
                    "ncbi_taxonomy_name",
                ],
            },
        ],
    },
]

CSV_COLUMNS = [
    "entry_id",
    "depid",
    "status",
    "model_file",
    "categories_changed",
    "rows_split",
    "taxid_1",
    "scientific_name1",
    "taxid_2",
    "scientific_name2",
    "non_numeric",
    "written",
    "output_path",
    "reason",
]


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


def is_null(value: Optional[str]) -> bool:
    if value is None:
        return True
    return str(value).strip() in {"", "?", "."}


def comma_separated_integers(value: Optional[str]) -> Optional[List[str]]:
    """Return integer parts if value is two-or-more comma-separated integers."""
    if is_null(value):
        return None
    text = str(value).strip()
    if "," not in text:
        return None
    parts = [p.strip() for p in text.split(",") if p.strip()]
    if len(parts) < 2:
        return None
    if all(p.isdigit() for p in parts):
        return parts
    return None


def is_non_numeric_tax_id(value: Optional[str]) -> bool:
    """True if a present tax ID is neither a single integer nor comma-separated integers."""
    if is_null(value):
        return False
    text = str(value).strip()
    if text.isdigit():
        return False
    if comma_separated_integers(text) is not None:
        return False
    return True


def split_companion_value(value: Optional[str], num_parts: int) -> List[str]:
    """Split an organism-name field to match a tax-ID split."""
    if num_parts < 1:
        return []
    if is_null(value):
        return ["?"] * num_parts

    text = str(value).strip()
    if text == ",":
        return ["?"] * num_parts

    if "," not in text:
        return [text] * num_parts

    raw_parts = [p.strip() for p in text.split(",")]
    parts = [p if p else "?" for p in raw_parts]

    if len(parts) == num_parts:
        return parts
    if len(parts) > num_parts:
        return parts[:num_parts]

    if raw_parts and raw_parts[0] == "":
        while len(parts) < num_parts:
            parts.insert(0, "?")
        return parts[:num_parts]

    while len(parts) < num_parts:
        parts.append(parts[-1] if parts else "?")
    return parts


def _cell(row: Dict[str, str], key: str) -> str:
    value = row.get(key)
    if value is None:
        return "?"
    return str(value)


def _category_to_rows(cat: Dict[str, List[str]]) -> List[Dict[str, str]]:
    keys = list(cat.keys())
    if not keys:
        return []
    n_rows = len(cat[keys[0]])
    rows: List[Dict[str, str]] = []
    for i in range(n_rows):
        rows.append({key: cat[key][i] for key in keys})
    return rows


def _rows_to_category(rows: List[Dict[str, str]], keys: List[str]) -> Dict[str, List[str]]:
    cat: Dict[str, List[str]] = {key: [] for key in keys}
    for row in rows:
        for key in keys:
            value = row.get(key)
            cat[key].append("?" if value is None or value == "" else str(value))
    return cat


def _renumber_src_ids(
    rows: List[Dict[str, str]], entity_key: str, src_key: str
) -> None:
    counts: Dict[str, int] = {}
    for row in rows:
        entity = _cell(row, entity_key)
        counts[entity] = counts.get(entity, 0) + 1
        row[src_key] = str(counts[entity])


def _expand_row(
    row: Dict[str, str], spec: Dict[str, Any]
) -> Tuple[List[Dict[str, str]], Optional[Dict[str, str]], List[str]]:
    """
    Expand one source row if any tax-ID field has comma-separated integers.

    Returns (new_rows, first_split_summary_or_None, non_numeric_values).
    """
    non_numeric: List[str] = []
    split_counts: List[int] = []
    group_parts: List[Optional[List[str]]] = []

    for group in spec["tax_groups"]:
        tax_key = group["tax_id"]
        if tax_key not in row:
            group_parts.append(None)
            continue
        raw = _cell(row, tax_key)
        if is_non_numeric_tax_id(raw):
            non_numeric.append(f"{spec['category']}.{tax_key}={raw}")
        parts = comma_separated_integers(raw)
        group_parts.append(parts)
        if parts:
            split_counts.append(len(parts))

    if not split_counts:
        return [dict(row)], None, non_numeric

    n_splits = max(split_counts)
    new_rows: List[Dict[str, str]] = []
    first_summary: Optional[Dict[str, str]] = None

    for idx in range(n_splits):
        new_row = dict(row)
        for group, parts in zip(spec["tax_groups"], group_parts):
            tax_key = group["tax_id"]
            if not parts or tax_key not in new_row:
                continue
            new_row[tax_key] = parts[idx] if idx < len(parts) else "?"
            for companion in group["companions"]:
                if companion in new_row:
                    split_vals = split_companion_value(
                        _cell(row, companion), len(parts)
                    )
                    new_row[companion] = (
                        split_vals[idx] if idx < len(split_vals) else "?"
                    )
        new_rows.append(new_row)

    for group, parts in zip(spec["tax_groups"], group_parts):
        if parts and len(parts) >= 2:
            companions = group["companions"]
            sci_name = companions[0] if companions else ""
            first_summary = {
                "taxid_1": parts[0],
                "taxid_2": parts[1],
                "scientific_name1": (
                    split_companion_value(_cell(row, sci_name), len(parts))[0]
                    if sci_name in row
                    else ""
                ),
                "scientific_name2": (
                    split_companion_value(_cell(row, sci_name), len(parts))[1]
                    if sci_name in row
                    else ""
                ),
            }
            break

    return new_rows, first_summary, non_numeric


def fix_category(
    cat: Dict[str, List[str]], spec: Dict[str, Any]
) -> Tuple[Dict[str, List[str]], int, Optional[Dict[str, str]], List[str]]:
    """Return (new_category, rows_split, summary, non_numeric)."""
    keys = list(cat.keys())
    rows = _category_to_rows(cat)
    src_key = spec["src_id"]
    entity_key = spec["entity_id"]
    if src_key not in keys and entity_key in keys:
        keys.append(src_key)
        for row in rows:
            row.setdefault(src_key, "1")

    new_rows: List[Dict[str, str]] = []
    rows_split = 0
    summary: Optional[Dict[str, str]] = None
    non_numeric: List[str] = []

    for row in rows:
        expanded, row_summary, row_non_numeric = _expand_row(row, spec)
        non_numeric.extend(row_non_numeric)
        if len(expanded) > 1:
            rows_split += 1
            if summary is None and row_summary:
                summary = row_summary
        new_rows.extend(expanded)

    if entity_key in keys and src_key in keys:
        _renumber_src_ids(new_rows, entity_key, src_key)

    return _rows_to_category(new_rows, keys), rows_split, summary, non_numeric


def write_cif(gemmi, doc, output_path: str) -> None:
    try:
        opts = gemmi.cif.WriteOptions()
        if hasattr(opts, "prefer_pairs"):
            opts.prefer_pairs = True
        doc.write_file(output_path, opts)
    except TypeError:
        style = getattr(gemmi.cif.Style, "Pdbx", None) or gemmi.cif.Style.Simple
        doc.write_file(output_path, style)


def fix_document(doc) -> Tuple[bool, Dict[str, Any]]:
    """Apply taxonomy splits to the first block of a gemmi Document."""
    if len(doc) == 0:
        raise ValueError("No CIF blocks in document")
    block = doc[0]
    details: Dict[str, Any] = {
        "categories_changed": [],
        "rows_split": 0,
        "taxid_1": "",
        "taxid_2": "",
        "scientific_name1": "",
        "scientific_name2": "",
        "non_numeric": [],
    }
    changed = False

    for spec in CATEGORY_SPECS:
        cat_name = spec["category"]
        mmcif_name = f"_{cat_name}."
        try:
            cat = block.get_mmcif_category(mmcif_name)
        except (KeyError, RuntimeError, ValueError):
            cat = {}
        if not cat:
            continue

        new_cat, rows_split, summary, non_numeric = fix_category(cat, spec)
        details["non_numeric"].extend(non_numeric)
        if rows_split == 0:
            continue

        block.set_mmcif_category(mmcif_name, new_cat)
        changed = True
        details["categories_changed"].append(cat_name)
        details["rows_split"] += rows_split
        if summary and not details["taxid_1"]:
            details.update(summary)

    return changed, details


def fix_cif_file(gemmi, input_path: str, output_path: Optional[str] = None) -> Tuple[bool, Dict[str, Any]]:
    """Read, fix, and optionally write a CIF file. Returns (changed, details)."""
    doc = gemmi.cif.read(input_path)
    changed, details = fix_document(doc)
    if output_path:
        write_cif(gemmi, doc, output_path)
    details["changed"] = changed
    return changed, details


def details_to_result_fields(details: Dict[str, Any]) -> Dict[str, str]:
    non_numeric = details.get("non_numeric") or []
    return {
        "categories_changed": ",".join(details.get("categories_changed") or []),
        "rows_split": str(details.get("rows_split") or 0),
        "taxid_1": details.get("taxid_1") or "",
        "taxid_2": details.get("taxid_2") or "",
        "scientific_name1": details.get("scientific_name1") or "",
        "scientific_name2": details.get("scientific_name2") or "",
        "non_numeric": "; ".join(non_numeric),
    }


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


def get_process_site(depid: str, WfDbApi) -> Optional[str]:
    sql = (
        "SELECT process_site FROM da_internal_combine.rcsb_status "
        f"WHERE Structure_ID = '{depid}'"
    )
    result = WfDbApi().runSelectSQL(sql)
    if not result:
        return None
    return result[0][0]


def process_local_file(
    input_file: str, output_file: Optional[str], write: bool, gemmi
) -> Dict[str, str]:
    result = _empty_result(entry_id=os.path.basename(input_file))
    result["model_file"] = input_file
    try:
        if not os.path.isfile(input_file):
            result["reason"] = f"Input file not found: {input_file}"
            return result

        changed, details = fix_cif_file(gemmi, input_file, output_path=None)
        result.update(details_to_result_fields(details))

        if not changed:
            result["status"] = "skipped"
            result["reason"] = "No comma-separated taxonomy IDs found"
            logger.info("%s: %s", input_file, result["reason"])
            return result

        if not write and not output_file:
            result["status"] = "updated"
            result["written"] = "dry-run"
            result["reason"] = (
                f"Dry-run: would split {result['rows_split']} row(s) in "
                f"{result['categories_changed']}"
            )
            logger.info("%s: %s", input_file, result["reason"])
            return result

        out_path = output_file or input_file
        changed, details = fix_cif_file(gemmi, input_file, output_path=out_path)
        result.update(details_to_result_fields(details))
        result["status"] = "updated"
        result["written"] = "Y"
        result["output_path"] = out_path
        result["reason"] = (
            f"Split {result['rows_split']} row(s) in {result['categories_changed']}"
        )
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
    process_site: Optional[str] = None,
    WfDbApi=None,
) -> Dict[str, str]:
    result = _empty_result(entry_id=entry)
    ch = None
    try:
        entry_id, depid = resolve_depid(entry, database_handling)
        result["entry_id"] = entry_id or entry
        result["depid"] = depid

        if process_site:
            if WfDbApi is None:
                result["reason"] = "WfDbApi required for --process-site"
                return result
            site = get_process_site(depid, WfDbApi)
            if site != process_site:
                result["status"] = "skipped"
                result["reason"] = f"process_site is {site!r}, not {process_site!r}"
                logger.info("%s (%s): %s", result["entry_id"], depid, result["reason"])
                return result

        ch = mmCIF_handling.mmcifHandling(depID=depid)
        model_path = ch.get_latest_model()
        result["model_file"] = model_path or ""

        if not model_path or not os.path.isfile(model_path):
            result["reason"] = "Model file not found or not accessible"
            logger.warning("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        changed, details = fix_cif_file(gemmi, model_path, output_path=None)
        result.update(details_to_result_fields(details))

        if not changed:
            result["status"] = "skipped"
            result["reason"] = "No comma-separated taxonomy IDs found"
            logger.info("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        if not write:
            result["status"] = "updated"
            result["written"] = "dry-run"
            result["reason"] = (
                f"Dry-run: would split {result['rows_split']} row(s) in "
                f"{result['categories_changed']}"
            )
            logger.info("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        working_cif = ch.copy_latest_model_to_working()
        if not working_cif:
            result["reason"] = "Could not copy model file to working directory"
            logger.warning("%s (%s): %s", result["entry_id"], depid, result["reason"])
            return result

        fix_cif_file(gemmi, working_cif, output_path=working_cif)
        ch.set_output_mmcif(output_path=working_cif)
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
            f"Split {result['rows_split']} row(s) in {result['categories_changed']}"
        )
        logger.info("%s (%s): wrote %s", result["entry_id"], depid, next_model)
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
                f"{label}\t{row.get('depid', '')}\t{row.get('categories_changed', '')}\t"
                f"{row.get('reason', '')}\n"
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
        "DAOTHER-5175 fix_taxonomy_integer Summary",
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
            lines.append(
                f"  {row['entry_id']} ({row['depid']}) [{row['categories_changed']}] "
                f"{row.get('taxid_1','')}/{row.get('taxid_2','')} - {row['reason']}"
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
        os.path.dirname(os.path.abspath(__file__)), "affected_entries.txt"
    )

    parser = argparse.ArgumentParser(
        description=(
            "DAOTHER-5175: split comma-separated NCBI taxonomy IDs into "
            "separate source rows with integer tax IDs."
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
        help="Local model CIF to fix (skips archive); use with --output-file",
    )
    parser.add_argument(
        "--output-file",
        default=None,
        help="Output path for --input-file local rewrite",
    )
    parser.add_argument(
        "--process-site",
        default=None,
        help="Only process entries whose da_internal process_site matches (e.g. PDBE)",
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
        help="Write next model archive version (or local --output-file)",
    )
    parser.add_argument(
        "--output-dir",
        default=".",
        help="Directory for CSV / list / log output (default: current directory)",
    )
    parser.add_argument(
        "-d",
        "--debug",
        action="store_true",
        help="Enable debug logging",
    )
    args = parser.parse_args()
    write = bool(args.write)

    os.makedirs(args.output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(args.output_dir, f"fix_taxonomy_integer_{timestamp}.log")
    csv_path = os.path.join(
        args.output_dir, f"fix_taxonomy_integer_results_{timestamp}.csv"
    )
    worked_path = os.path.join(
        args.output_dir, f"fix_taxonomy_integer_worked_{timestamp}.txt"
    )
    failed_path = os.path.join(
        args.output_dir, f"fix_taxonomy_integer_failed_{timestamp}.txt"
    )

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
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
                "(affected_entries.txt not found)"
            )

    try:
        database_handling, mmCIF_handling = _import_onedep()
    except ImportError as exc:
        logger.error("%s", exc)
        return 2

    WfDbApi = None
    if args.process_site:
        try:
            from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi as WfDbApiCls
        except ImportError as exc:
            logger.error("WfDbApi not available for --process-site: %s", exc)
            return 2
        WfDbApi = WfDbApiCls

    try:
        entries = read_entry_ids(entry_file, args.entry_list)
    except (FileNotFoundError, ValueError) as exc:
        logger.error("%s", exc)
        return 2

    logger.info(
        "Starting DAOTHER-5175 fix_taxonomy_integer: %d entries, mode=%s, site=%s",
        len(entries),
        "write" if write else "dry-run",
        args.process_site or "all",
    )

    results = [
        process_entry(
            entry,
            write=write,
            database_handling=database_handling,
            mmCIF_handling=mmCIF_handling,
            gemmi=gemmi,
            process_site=args.process_site,
            WfDbApi=WfDbApi,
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

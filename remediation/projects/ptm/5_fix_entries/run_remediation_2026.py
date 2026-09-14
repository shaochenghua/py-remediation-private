#!/usr/bin/env python3
"""
File:    run_remediation_2026.py
Summary:
  Master script to coordinate PTM entry fixes (split, merge, replace, NMR, etc.).

  Successor to run_remediation.py for remaining split/merge work. The original
  script is kept unchanged as a historical record.

  Default is dry-run: report what would be done and do not write files.
  Pass --write to copy archive models locally and run annotation-pack tools.

  Dry-run reads the input CSVs only and does not need OneDep. --write requires
  a OneDep production environment.

  If no --split/--merge/--replace/--nmr/... flag is given, every process is
  enabled and each entry only runs the ones its inventory columns call for.
  NMR is one of those processes (nmr_files_to_update=Y). PRD dictionary
  updates are a separate script (update_prds.py) and do not skip entries.

Example usage:
  # Dry-run one entry (no OneDep); all applicable processes, including NMR
  python run_remediation_2026.py --entry-list 2YII

  # Dry-run one entry, merge only
  python run_remediation_2026.py --merge --entry-list 139L

  # Dry-run against a list file
  python run_remediation_2026.py --merge --split --entry-file subset.txt

  # Inspect merge links in a local mmCIF as well
  python run_remediation_2026.py --merge --entry-list 139L --input-file 139l.cif

  # Apply locally (OneDep; does not copy back to archive)
  python run_remediation_2026.py --entry-list 2YII --write
  python run_remediation_2026.py --split --nmr --entry-list 8QRX --write

  With --entry-list/--entry-file, mapping checks only require recipes for those
  entries. A full run (no ID list) still checks the whole catalog.
"""

from __future__ import annotations

import argparse
import csv
import logging
import os
import sys
from ast import literal_eval
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "../../../.."))
if REPO_ROOT not in sys.path:
    sys.path.append(REPO_ROOT)

from remediation.utils.fixes.data_handling import check_all_atom_mappings_exist

logger = logging.getLogger(__name__)

PROCESS_FLAGS = [
    "reparent",
    "update_one_letter_code",
    "add_to_polymer",
    "rm_from_polymer",
    "split",
    "merge",
    "replace",
    "rm_struct_conns",
    "nmr",
]

MAP_ARG_KEYS_WITH_CSV_COLS = {
    "rm_struct_conns": "has_struct_conns_likely_to_remove",
    "reparent": "has_ccds_to_reparent",
    "update_one_letter_code": "has_ccds_with_one_letter_code_change",
    "add_to_polymer": "has_ccds_to_add_to_polypeptide",
    "rm_from_polymer": "has_ccds_to_remove_from_polypeptide",
    "split": "has_ccds_to_split",
    "merge": "has_ccds_to_merge",
    "replace": "has_ccds_to_replace",
    "nmr": "nmr_files_to_update",
}

CCD_LIST_COLS = {
    "split": "ccds_to_split",
    "merge": "ccds_to_merge",
    "replace": "ccds_to_replace",
    "add_to_polymer": "ccds_to_add_to_polypeptide",
    "rm_from_polymer": "ccds_to_remove_from_polypeptide",
    "reparent": "ccds_to_reparent",
    "update_one_letter_code": "ccds_with_one_letter_codes_to_change",
}

RESULT_COLUMNS = [
    "timestamp",
    "entry_id",
    "dep_id",
    "re_release_status",
    "batch_number",
    "process_site",
    "status",
    "processes_would_run",
    "ccds",
    "recipes",
    "nmr_or_prd",
    "written",
    "reason",
]

query_all_site_entries = """
SELECT
    structure_id,
    UPPER(status_code) as status_code
FROM
    da_internal.rcsb_status
"""


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _empty_result(**overrides: Any) -> Dict[str, str]:
    row = {col: "" for col in RESULT_COLUMNS}
    row["timestamp"] = _now()
    row["status"] = "failed"
    row["written"] = "N"
    row.update({k: str(v) for k, v in overrides.items()})
    return row


def _configure_logging(log_path: str, loglevel: int) -> None:
    os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
    logging.basicConfig(
        level=loglevel,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def _iter_entry_progress(df_entries: pd.DataFrame, desc: str):
    """Yield (1-based index, row, progress bar or None)."""
    total = len(df_entries)
    try:
        from tqdm import tqdm
    except ImportError:
        logger.info(
            "%s: %s entries (pip install tqdm for a progress bar)", desc, total
        )
        for index, (_, row) in enumerate(df_entries.iterrows(), start=1):
            yield index, row, None
        return

    bar = tqdm(
        df_entries.iterrows(),
        total=total,
        desc=desc,
        unit="entry",
        dynamic_ncols=True,
        mininterval=0.2,
    )
    for index, (_, row) in enumerate(bar, start=1):
        bar.set_postfix_str(
            f"{row.get('entry_id', '')} {row.get('dep_id', '')}".strip(),
            refresh=False,
        )
        yield index, row, bar


def _progress_print(message: str, progress=None) -> None:
    if progress is not None:
        progress.write(message)
    else:
        print(message)


def read_entry_ids(
    entry_file: Optional[str] = None, entry_list: Optional[str] = None
) -> List[str]:
    """
    Read PDB IDs or deposition IDs from a file and/or comma-separated list.

    File format matches the OpenBind script: one ID per line, optional comments,
    or a headered CSV with a depid / entry / pdb column.
    """
    entries: List[str] = []
    if entry_list:
        entries.extend(item.strip() for item in entry_list.split(",") if item.strip())
    if entry_file:
        if not os.path.isfile(entry_file):
            raise FileNotFoundError(f"ID list file not found: {entry_file}")
        with open(entry_file, encoding="utf-8-sig", newline="") as handle:
            sample = handle.read(4096)
            handle.seek(0)
            first_line = sample.splitlines()[0] if sample else ""
            has_header = bool(first_line) and any(
                token in first_line.lower()
                for token in ("dep", "entry", "pdb")
            ) and not first_line.strip().upper().startswith("D_")
            if has_header:
                reader = csv.DictReader(handle)
                fieldmap = {
                    name.lower().strip(): name for name in (reader.fieldnames or [])
                }

                def _col(*candidates: str) -> Optional[str]:
                    for candidate in candidates:
                        if candidate in fieldmap:
                            return fieldmap[candidate]
                    return None

                id_col = _col(
                    "depid",
                    "dep_id",
                    "dep_set_id",
                    "deposition_id",
                    "entry_id",
                    "pdb_id",
                )
                if not id_col:
                    raise ValueError(
                        f"Could not identify a deposition/entry ID column in {entry_file}. "
                        f"Found: {reader.fieldnames}"
                    )
                for row in reader:
                    value = (row.get(id_col) or "").strip()
                    if value:
                        entries.append(value)
            else:
                for raw in handle:
                    line = raw.strip()
                    if not line or line.startswith("#"):
                        continue
                    value = line.replace("\t", ",").split(",")[0].split()[0].strip()
                    if value:
                        entries.append(value)
    seen = set()
    unique: List[str] = []
    for entry in entries:
        key = entry.lower()
        if key not in seen:
            seen.add(key)
            unique.append(entry)
    if not unique:
        raise ValueError("No entries found. Provide --entry-file and/or --entry-list.")
    return unique


def parse_list_cell(value: Any) -> List[str]:
    if value is None:
        return []
    text = str(value).strip()
    if not text or text in ("?", "N"):
        return []
    try:
        parsed = literal_eval(text)
    except (ValueError, SyntaxError):
        return [text]
    if isinstance(parsed, (list, tuple)):
        return [str(item) for item in parsed]
    return [str(parsed)]


def check_input_dict_format(list_dict_keys, input_dict):
    """Checks if input dict in correct format and raises error if it is not"""
    if set(input_dict.keys()) != set(list_dict_keys):
        raise ValueError("Process dictionary has incorrect format")
    return None


def read_handling_data(input_dir):
    """Read all datasets that describe how to handle CCDs"""
    output_dict = {}

    df_link_review = pd.read_csv(
        f"{input_dir}/completed_link_review_data.csv", keep_default_na=False
    )

    output_dict["links_to_remove_data"] = link_review_df_to_df_links_to_remove(
        df_link_review
    )
    output_dict["reparent_data"] = pd.read_csv(
        f"{input_dir}/ccds_with_parents_to_update.csv", keep_default_na=False, dtype=str
    )
    output_dict["one_letter_code_data"] = pd.read_csv(
        f"{input_dir}/ccds_with_one_letter_codes_to_update.csv",
        keep_default_na=False,
        dtype=str,
    )
    df_add_remove_polypeptide_data = pd.read_csv(
        f"{input_dir}/ccds_to_add_or_remove_from_polypeptide_sequence.csv",
        keep_default_na=False,
        dtype=str,
    )
    output_dict["polypeptide_add_data"] = df_add_remove_polypeptide_data[
        df_add_remove_polypeptide_data["add_or_remove"] == "add"
    ]
    output_dict["polypeptide_rm_data"] = df_add_remove_polypeptide_data[
        df_add_remove_polypeptide_data["add_or_remove"] == "remove"
    ]
    output_dict["split_data"] = pd.read_csv(
        f"{input_dir}/ccds_to_split.csv", keep_default_na=False, dtype=str
    )
    output_dict["split_atom_mappings"] = pd.read_csv(
        f"{input_dir}/split_mapping.csv", keep_default_na=False, dtype=str
    )
    output_dict["merge_data"] = pd.read_csv(
        f"{input_dir}/ccds_to_merge.csv", keep_default_na=False, dtype=str
    )
    output_dict["merge_atom_mappings"] = pd.read_csv(
        f"{input_dir}/merge_mapping.csv", keep_default_na=False, dtype=str
    )
    output_dict["replace_data"] = pd.read_csv(
        f"{input_dir}/ccds_to_replace.csv", keep_default_na=False, dtype=str
    )
    output_dict["replace_atom_mappings"] = pd.read_csv(
        f"{input_dir}/replace_mapping.csv", keep_default_na=False, dtype=str
    )

    return output_dict


def link_review_df_to_df_links_to_remove(input_df):
    """Convert link review DF to DF of links to remove from entries"""
    cols_to_keep = ["mod_ccd_id", "mod_atom_id", "res_ccd_id", "res_atom_id"]

    output_df = input_df[input_df["keep"] == "NO"]
    output_df = output_df[cols_to_keep]
    output_df = output_df.rename(
        columns={
            "mod_ccd_id": "ccd_id_1",
            "mod_atom_id": "atom_id_1",
            "res_ccd_id": "ccd_id_2",
            "res_atom_id": "atom_id_2",
        }
    )

    return output_df


def processes_for_row(row: pd.Series, processes_to_run: Sequence[str]) -> List[str]:
    return [
        process
        for process in processes_to_run
        if str(row.get(MAP_ARG_KEYS_WITH_CSV_COLS[process], "N")) == "Y"
    ]


def filter_df_to_requested(
    df_entries: pd.DataFrame, requested: Sequence[str]
) -> Tuple[pd.DataFrame, List[str]]:
    """Keep rows whose PDB ID or depID is in the requested list."""
    pdb_ids = set()
    dep_ids = set()
    for token in requested:
        upper = token.strip().upper()
        if upper.startswith("D_"):
            dep_ids.add(upper)
        else:
            pdb_ids.add(upper)

    entry_ids = df_entries["entry_id"].astype(str).str.upper()
    dep_col = df_entries["dep_id"].astype(str).str.upper()
    matched = df_entries[entry_ids.isin(pdb_ids) | dep_col.isin(dep_ids)].copy()

    matched_pdb = set(matched["entry_id"].astype(str).str.upper())
    matched_dep = set(matched["dep_id"].astype(str).str.upper())
    unmatched = []
    for token in requested:
        upper = token.strip().upper()
        if upper.startswith("D_"):
            if upper not in matched_dep:
                unmatched.append(token)
        elif upper not in matched_pdb:
            unmatched.append(token)
    return matched, unmatched


def _merge_recipe_lines(
    ccds: Sequence[str], merge_df: pd.DataFrame, map_df: pd.DataFrame
) -> List[str]:
    lines = []
    recipe_df = merge_df[
        merge_df["ccd_id_to_merge"].isin(ccds)
        | merge_df["ccd_id_to_merge_with"].isin(ccds)
    ]
    suffixes = map_df["mapping_id"].astype(str).str.split("_", n=1).str[1]
    for _, row in recipe_df.iterrows():
        mapping_suffix = (
            f"{row['ccd_id_merged']}_to_{row['ccd_id_to_merge_with']}_"
            f"{row['ccd_id_to_merge']}_atoms_{row['link_atom_1']}_and_{row['link_atom_2']}"
        )
        n_atoms = int((suffixes == mapping_suffix).sum())
        comment = f"  [{row['comments']}]" if str(row.get("comments", "")).strip() else ""
        lines.append(
            f"{row['ccd_id_to_merge']} + {row['ccd_id_to_merge_with']} -> "
            f"{row['ccd_id_merged']}  {row['link_atom_1']}-{row['link_atom_2']}  "
            f"entries={row['entries_affected']}  mapping={mapping_suffix} "
            f"({n_atoms} atoms){comment}"
        )
    return lines


def _split_recipe_lines(
    ccds: Sequence[str], split_df: pd.DataFrame, map_df: pd.DataFrame
) -> List[str]:
    lines = []
    recipe_df = split_df[split_df["ccd_id_to_split"].isin(ccds)]
    suffixes = map_df["mapping_id"].astype(str).str.split("_", n=1).str[1]
    for _, row in recipe_df.iterrows():
        mapping_suffix = (
            f"{row['ccd_id_to_split']}_to_"
            f"{row['ccd_id_split_1']}_{row['ccd_id_split_2']}"
        )
        n_atoms = int((suffixes == mapping_suffix).sum())
        in_seq = (
            f"in_seq {row['ccd_id_split_1']}={row['in_seq_1']} "
            f"{row['ccd_id_split_2']}={row['in_seq_2']}"
        )
        comment = f"  [{row['comments']}]" if str(row.get("comments", "")).strip() else ""
        lines.append(
            f"{row['ccd_id_to_split']} -> {row['ccd_id_split_1']} + "
            f"{row['ccd_id_split_2']}  {in_seq}  entries={row['entries_affected']}  "
            f"mapping={mapping_suffix} ({n_atoms} atoms){comment}"
        )
    return lines


def _replace_recipe_lines(ccds: Sequence[str], replace_df: pd.DataFrame) -> List[str]:
    lines = []
    recipe_df = replace_df[replace_df["ccd_id_to_replace"].isin(ccds)]
    for _, row in recipe_df.iterrows():
        comment = f"  [{row['comments']}]" if str(row.get("comments", "")).strip() else ""
        lines.append(
            f"{row['ccd_id_to_replace']} -> {row['ccd_id_new']}  "
            f"type={row['ccd_type']}  entries={row['entries_affected']}{comment}"
        )
    return lines


def inspect_merge_links_in_mmcif(
    mmcif_path: str, recipe_df: pd.DataFrame
) -> Tuple[List[str], Optional[str]]:
    """Return matching covale struct_conn lines from a local mmCIF, if gemmi is available."""
    try:
        import gemmi
    except ImportError:
        return [], "gemmi is not installed; skipped local mmCIF link inspection"

    if not os.path.isfile(mmcif_path):
        return [], f"input file not found: {mmcif_path}"

    try:
        doc = gemmi.cif.read(mmcif_path)
        block = doc[0]
        data = block.get_mmcif_category("_struct_conn")
    except Exception as exc:
        return [], f"failed to read mmCIF: {exc}"

    if not data:
        return [], "no _struct_conn category in mmCIF"

    n_rows = len(next(iter(data.values())))
    matches: List[str] = []
    for i in range(n_rows):
        conn_type = str(data.get("conn_type_id", [""] * n_rows)[i] or "")
        if conn_type != "covale":
            continue
        c1 = str(data.get("ptnr1_label_comp_id", [""] * n_rows)[i] or "")
        a1 = str(data.get("ptnr1_label_atom_id", [""] * n_rows)[i] or "")
        c2 = str(data.get("ptnr2_label_comp_id", [""] * n_rows)[i] or "")
        a2 = str(data.get("ptnr2_label_atom_id", [""] * n_rows)[i] or "")
        conn_id = str(data.get("id", [""] * n_rows)[i] or f"row{i}")
        for _, rec in recipe_df.iterrows():
            forward = (
                c1 == rec["ccd_id_to_merge"]
                and a1 == rec["link_atom_1"]
                and c2 == rec["ccd_id_to_merge_with"]
                and a2 == rec["link_atom_2"]
            )
            reverse = (
                c1 == rec["ccd_id_to_merge_with"]
                and a1 == rec["link_atom_2"]
                and c2 == rec["ccd_id_to_merge"]
                and a2 == rec["link_atom_1"]
            )
            if forward or reverse:
                matches.append(
                    f"{conn_id}  {c1}.{a1} - {c2}.{a2}  -> {rec['ccd_id_merged']}"
                )
                break
    return matches, None


def plan_row(
    row: pd.Series,
    processes_to_run: Sequence[str],
    handling_data_dict: Dict[str, pd.DataFrame],
    input_file: Optional[str] = None,
) -> Dict[str, str]:
    would_run = processes_for_row(row, processes_to_run)
    nmr = str(row.get("nmr_files_to_update", "N"))
    prd = str(row.get("has_prd_likely_affected", "N"))

    ccds_by_process = []
    recipe_lines: List[str] = []
    for process in would_run:
        ccd_col = CCD_LIST_COLS.get(process)
        ccds = parse_list_cell(row[ccd_col]) if ccd_col else []
        if ccds:
            ccds_by_process.append(f"{process}:{','.join(ccds)}")
        if process == "merge":
            recipe_lines.extend(
                _merge_recipe_lines(
                    ccds,
                    handling_data_dict["merge_data"],
                    handling_data_dict["merge_atom_mappings"],
                )
            )
        elif process == "split":
            recipe_lines.extend(
                _split_recipe_lines(
                    ccds,
                    handling_data_dict["split_data"],
                    handling_data_dict["split_atom_mappings"],
                )
            )
        elif process == "replace":
            recipe_lines.extend(
                _replace_recipe_lines(ccds, handling_data_dict["replace_data"])
            )

    reasons: List[str] = []
    status = "would_update"
    if not would_run:
        status = "skipped"
        reasons.append("no selected processes apply")
    elif str(row.get("re_release_status", "")) != "TODO":
        reasons.append(
            f"re_release_status={row.get('re_release_status')} (not TODO)"
        )
    if "nmr" in would_run:
        reasons.append("NMR remap (STR if present, else CS and/or MR)")

    if input_file and "merge" in processes_for_row(row, processes_to_run):
        merge_ccds = parse_list_cell(row.get("ccds_to_merge", ""))
        recipe_df = handling_data_dict["merge_data"][
            handling_data_dict["merge_data"]["ccd_id_to_merge"].isin(merge_ccds)
            | handling_data_dict["merge_data"]["ccd_id_to_merge_with"].isin(merge_ccds)
        ]
        matches, error = inspect_merge_links_in_mmcif(input_file, recipe_df)
        if error:
            reasons.append(error)
        elif matches:
            recipe_lines.append("local mmCIF matching covale links:")
            recipe_lines.extend(f"  {line}" for line in matches)
        else:
            recipe_lines.append("local mmCIF: no matching covale links found")

    if status == "would_update" and not reasons:
        reasons.append("dry-run: would run selected processes")

    return _empty_result(
        entry_id=row.get("entry_id", ""),
        dep_id=row.get("dep_id", ""),
        re_release_status=row.get("re_release_status", ""),
        batch_number=row.get("batch_number", ""),
        process_site=row.get("process_site", ""),
        status=status,
        processes_would_run=",".join(would_run),
        ccds="; ".join(ccds_by_process),
        recipes=" | ".join(recipe_lines),
        nmr_or_prd=f"nmr={nmr};prd={prd}",
        reason="; ".join(reasons),
    )


def log_plan_result(index: int, total: int, result: Dict[str, str]) -> None:
    logger.info(
        "[%s/%s] %s %s: %s (%s)",
        index,
        total,
        result.get("entry_id", ""),
        result.get("dep_id", ""),
        result.get("status", ""),
        result.get("reason", ""),
    )
    if result.get("processes_would_run"):
        logger.info("    processes: %s", result["processes_would_run"])
    if result.get("ccds"):
        logger.info("    ccds: %s", result["ccds"])
    if result.get("recipes"):
        for line in result["recipes"].split(" | "):
            logger.info("    %s", line)


def write_results_csv(path: str, rows: Sequence[Dict[str, str]]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RESULT_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def _summarize(rows: Sequence[Dict[str, str]], write: bool) -> None:
    counts: Dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    written = sum(1 for row in rows if row["written"] == "Y")
    would = sum(1 for row in rows if row["status"] == "would_update")
    logger.info("Processed %s entry(ies): %s", len(rows), counts)
    if write:
        logger.info("Wrote %s local mmCIF file(s)", written)
    else:
        logger.info("%s entry(ies) would be updated (dry-run)", would)


def data_paths() -> Dict[str, str]:
    data_dir = os.path.join(SCRIPT_DIR, "data")
    return {
        "data_dir": data_dir,
        "input_dir": os.path.join(data_dir, "input_datasets"),
        "output_dir": os.path.join(data_dir, "updated_mmcif_files"),
        "nmr_dir": os.path.join(data_dir, "updated_nmr_files"),
        "prd_dir": os.path.join(data_dir, "updated_prd_files"),
        "mapping_dir": os.path.join(data_dir, "mappings"),
        "log_dir": os.path.join(data_dir, "output_summaries"),
    }


def load_rel_entries(input_dir: str) -> pd.DataFrame:
    return pd.read_csv(
        f"{input_dir}/ptm_remediation_list_of_affected_entries.csv",
        keep_default_na=False,
        dtype=str,
    )


def apply_process_filters(
    df_entries: pd.DataFrame,
    processes_to_run: Sequence[str],
) -> pd.DataFrame:
    cols_to_filter_by = [MAP_ARG_KEYS_WITH_CSV_COLS[key] for key in processes_to_run]
    df_entries = df_entries[df_entries[cols_to_filter_by].eq("Y").any(axis=1)]
    return df_entries.reset_index(drop=True)


def collect_process_ccds(df_entries: pd.DataFrame, process: str) -> List[str]:
    """CCD IDs listed for a process on the given entry rows."""
    flag_col = MAP_ARG_KEYS_WITH_CSV_COLS[process]
    ccd_col = CCD_LIST_COLS[process]
    ccds: List[str] = []
    seen = set()
    for _, row in df_entries.iterrows():
        if str(row.get(flag_col, "N")) != "Y":
            continue
        for ccd in parse_list_cell(row.get(ccd_col, "")):
            if ccd not in seen:
                seen.add(ccd)
                ccds.append(ccd)
    return ccds


def filter_recipes_for_entries(
    map_type: str,
    recipe_df: pd.DataFrame,
    df_entries: Optional[pd.DataFrame],
) -> pd.DataFrame:
    """Keep recipes that selected entries would actually run.

    If df_entries is None, the full recipe catalog is used. Merge recipes are
    matched on ccd_id_to_merge, which is what merge_ccds_in_entry.run() uses.
    """
    if df_entries is None:
        return recipe_df
    if map_type == "merge":
        ccd_col = "ccd_id_to_merge"
    elif map_type == "split":
        ccd_col = "ccd_id_to_split"
    elif map_type == "replace":
        ccd_col = "ccd_id_to_replace"
    else:
        raise ValueError(f"Unknown mapping type: {map_type}")

    if df_entries.empty:
        return recipe_df.iloc[0:0].copy()

    ccds = collect_process_ccds(df_entries, map_type)
    if not ccds:
        return recipe_df.iloc[0:0].copy()
    return recipe_df[recipe_df[ccd_col].isin(ccds)].copy()


def check_mappings_for_processes(
    processes_to_run: Sequence[str],
    handling_data_dict: Dict[str, pd.DataFrame],
    fatal: bool = True,
    df_entries: Optional[pd.DataFrame] = None,
) -> None:
    checks = (
        ("split", "split_data", "split_atom_mappings"),
        ("merge", "merge_data", "merge_atom_mappings"),
        ("replace", "replace_data", "replace_atom_mappings"),
    )
    for map_type, recipe_key, map_key in checks:
        if map_type not in processes_to_run:
            continue
        recipe_df = filter_recipes_for_entries(
            map_type, handling_data_dict[recipe_key], df_entries
        )
        if df_entries is not None:
            logger.info(
                "Checking %s mappings for %s recipe(s) used by selected entries "
                "(%s of %s in the catalog)",
                map_type,
                len(recipe_df),
                len(recipe_df),
                len(handling_data_dict[recipe_key]),
            )
        check_all_atom_mappings_exist(
            map_type,
            recipe_df,
            handling_data_dict[map_key],
            fatal=fatal,
        )


def run_dry(
    processes_to_run: Sequence[str],
    handling_data_dict: Dict[str, pd.DataFrame],
    df_entries: pd.DataFrame,
    input_file: Optional[str],
) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    total = len(df_entries)
    logger.info("Dry-run for %s entry(ies); no files will be written", total)
    for index, row, progress in _iter_entry_progress(df_entries, "dry-run"):
        result = plan_row(
            row,
            processes_to_run,
            handling_data_dict,
            input_file=input_file,
        )
        rows.append(result)
        log_plan_result(index, total, result)
        if progress is not None:
            progress.set_postfix_str(
                f"{result.get('entry_id', '')} {result.get('status', '')}".strip(),
                refresh=False,
            )
    return rows


def _import_onedep_runtime():
    from wwpdb.utils.wf.dbapi.WfDbApi import WfDbApi
    from remediation.utils.mmcif import mmcifHandling
    from remediation.utils.ann_pack import (
        run_struct_conn_and_pcm_gen,
        run_geometry_update,
        run_solvent_update,
        run_distant_solvent_update,
        run_secondary_structure_update,
        run_base_pair_info,
    )
    from remediation.utils.fixes import (
        remove_struct_conns,
        reparent_ccds_in_entry,
        add_ccds_to_polymer_in_entry,
        remove_ccds_from_polymer_in_entry,
        split_ccds_in_entry,
        merge_ccds_in_entry,
        replace_ccds_in_entry,
        update_nmr_files,
    )
    from remediation.utils.fixes.split_ccds_in_entry import write_split_mapping_cifs
    from find_unrel_entry_data import populate_unrel_rows

    return {
        "WfDbApi": WfDbApi,
        "mmcifHandling": mmcifHandling,
        "run_struct_conn_and_pcm_gen": run_struct_conn_and_pcm_gen,
        "run_geometry_update": run_geometry_update,
        "run_solvent_update": run_solvent_update,
        "run_distant_solvent_update": run_distant_solvent_update,
        "run_secondary_structure_update": run_secondary_structure_update,
        "run_base_pair_info": run_base_pair_info,
        "remove_struct_conns": remove_struct_conns,
        "reparent_ccds_in_entry": reparent_ccds_in_entry,
        "add_ccds_to_polymer_in_entry": add_ccds_to_polymer_in_entry,
        "remove_ccds_from_polymer_in_entry": remove_ccds_from_polymer_in_entry,
        "split_ccds_in_entry": split_ccds_in_entry,
        "merge_ccds_in_entry": merge_ccds_in_entry,
        "replace_ccds_in_entry": replace_ccds_in_entry,
        "update_nmr_files": update_nmr_files,
        "write_split_mapping_cifs": write_split_mapping_cifs,
        "populate_unrel_rows": populate_unrel_rows,
    }


def run_write(
    processes_to_run: Sequence[str],
    handling_data_dict: Dict[str, pd.DataFrame],
    df_rel_entries: pd.DataFrame,
    requested_ids: Optional[Sequence[str]],
    paths: Dict[str, str],
    limit: int = 0,
) -> List[Dict[str, str]]:
    runtime = _import_onedep_runtime()

    output_dir = paths["output_dir"]
    mapping_path = paths["mapping_dir"]
    log_dir = paths["log_dir"]
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(paths["nmr_dir"], exist_ok=True)
    os.makedirs(mapping_path, exist_ok=True)
    os.makedirs(log_dir, exist_ok=True)

    if "split" in processes_to_run:
        runtime["write_split_mapping_cifs"](
            handling_data_dict["split_data"],
            handling_data_dict["split_atom_mappings"],
            mapping_path,
        )

    unrel_status_to_handle = ["AUTH", "HOLD", "HPUB", "REFI", "WAIT"]

    logger.info("Obtaining site entries")
    sql_entries = runtime["WfDbApi"]().runSelectSQL(query_all_site_entries)
    df_site_entries = pd.DataFrame(sql_entries, columns=["dep_id", "status_code"])

    df_unrel_entries = df_site_entries[
        df_site_entries["status_code"].isin(unrel_status_to_handle)
    ]

    df_entries = df_rel_entries.copy()
    if not requested_ids:
        df_entries = df_entries[df_entries["re_release_status"] == "TODO"]
    df_entries = df_entries[df_entries["dep_id"].isin(df_site_entries["dep_id"])]

    cols_to_keep = [
        "entry_id",
        "dep_id",
        "re_release_status",
        "batch_number",
        "process_site",
        "status_code",
        "has_ccds_to_split",
        "ccds_to_split",
        "has_ccds_to_merge",
        "ccds_to_merge",
        "has_ccds_to_replace",
        "ccds_to_replace",
        "has_ccds_to_add_to_polypeptide",
        "ccds_to_add_to_polypeptide",
        "has_ccds_to_remove_from_polypeptide",
        "ccds_to_remove_from_polypeptide",
        "has_ccds_to_reparent",
        "ccds_to_reparent",
        "has_ccds_with_one_letter_code_change",
        "ccds_with_one_letter_codes_to_change",
        "has_prd_likely_affected",
        "prds_likely_affected",
        "has_struct_conns_likely_to_remove",
        "nmr_files_to_update",
    ]
    present_cols = [col for col in cols_to_keep if col in df_entries.columns]
    df_entries = df_entries[present_cols]

    if not requested_ids:
        df_unrel_entries = df_unrel_entries.reindex(
            columns=df_entries.columns, fill_value="?"
        )
        df_unrel_entries = runtime["populate_unrel_rows"](
            df_unrel_entries, handling_data_dict, unrel_status_to_handle
        )
        df_entries = pd.concat([df_entries, df_unrel_entries], ignore_index=True)

    df_entries = apply_process_filters(df_entries, processes_to_run)
    if requested_ids:
        df_entries, still_unmatched = filter_df_to_requested(df_entries, requested_ids)
        for token in still_unmatched:
            logger.warning(
                "Requested ID not in the site-filtered write set: %s", token
            )
    if limit and limit > 0:
        df_entries = df_entries.head(limit).reset_index(drop=True)

    previous_cwd = os.getcwd()
    os.chdir(output_dir)
    try:
        results = _run_write_loop(
            runtime=runtime,
            processes_to_run=processes_to_run,
            handling_data_dict=handling_data_dict,
            df_entries=df_entries,
            mapping_path=mapping_path,
            log_dir=log_dir,
            nmr_dir=paths["nmr_dir"],
        )
    finally:
        os.chdir(previous_cwd)
    return results


def _write_one_entry(
    runtime,
    processes_to_run,
    handling_data_dict,
    row,
    mapping_path,
    summary_log_file,
    rm_struct_conns_log_path,
    add_to_polypeptide_log,
    rm_from_polypeptide_log,
    nmr_dir,
) -> Dict[str, str]:
    dep_id = row["dep_id"]
    mmcif_file_name = f"{dep_id}_MMCIF.cif.NEW"

    cif = runtime["mmcifHandling"](depID=dep_id)
    latest_model_path = cif.get_latest_model()
    cif.set_input_mmcif(latest_model_path)
    cif.set_output_mmcif(mmcif_file_name)
    cif.parse_mmcif()
    cif.write_mmcif()

    log_row = pd.DataFrame(
        {
            "dep_id": [dep_id],
            "struct_conns_removed": ["N"],
            "ccds_split": ["N"],
            "ccds_merged": ["N"],
            "ccds_replaced": ["N"],
            "ccds_added_to_polymer": ["N"],
            "ccds_removed_from_polymer": ["N"],
            "ccds_reparented": ["N"],
            "ccds_one_letter_code_updated": ["N"],
            "mmcif_updated": ["N"],
            "prds_updated": ["N"],
            "prdcc_updated": ["N"],
            "nmr_files_updated": ["N"],
            "str_updated": ["N"],
            "cs_updated": ["N"],
            "mr_updated": ["N"],
        }
    )

    if ("reparent" in processes_to_run) and (row["has_ccds_to_reparent"] == "Y"):
        ccds_reparented = runtime["reparent_ccds_in_entry"].run(
            mmcif_file_name,
            mmcif_file_name,
        )
        log_row.loc[log_row["dep_id"] == dep_id, "ccds_reparented"] = (
            "Y" if ccds_reparented else "N"
        )

    if ("update_one_letter_code" in processes_to_run) and (
        row["has_ccds_with_one_letter_code_change"] == "Y"
    ):
        ccds_one_letter_code_updated = runtime["reparent_ccds_in_entry"].run(
            mmcif_file_name,
            mmcif_file_name,
        )
        log_row.loc[log_row["dep_id"] == dep_id, "ccds_one_letter_code_updated"] = (
            "Y" if ccds_one_letter_code_updated else "N"
        )

    if ("add_to_polymer" in processes_to_run) and (
        row["has_ccds_to_add_to_polypeptide"] == "Y"
    ):
        ccds_to_add_to_polymer = literal_eval(row["ccds_to_add_to_polypeptide"])
        ccds_added_to_polymer = runtime["add_ccds_to_polymer_in_entry"].run(
            handling_data_dict["polypeptide_add_data"],
            ccds_to_add_to_polymer,
            mmcif_file_name,
            mmcif_file_name,
            add_to_polypeptide_log,
        )
        log_row.loc[log_row["dep_id"] == dep_id, "ccds_added_to_polymer"] = (
            "Y" if ccds_added_to_polymer else "N"
        )

    if ("rm_from_polymer" in processes_to_run) and (
        row["has_ccds_to_remove_from_polypeptide"] == "Y"
    ):
        ccds_to_remove_from_polymer = literal_eval(
            row["ccds_to_remove_from_polypeptide"]
        )
        ccds_removed_from_polymer = runtime["remove_ccds_from_polymer_in_entry"].run(
            ccds_to_remove_from_polymer,
            mmcif_file_name,
            mmcif_file_name,
            rm_from_polypeptide_log,
        )
        log_row.loc[log_row["dep_id"] == dep_id, "ccds_removed_from_polymer"] = (
            "Y" if ccds_removed_from_polymer else "N"
        )

    if ("split" in processes_to_run) and (row["has_ccds_to_split"] == "Y"):
        ccds_to_split = literal_eval(row["ccds_to_split"])
        ccds_split = runtime["split_ccds_in_entry"].run(
            handling_data_dict["split_data"],
            ccds_to_split,
            mapping_path,
            mmcif_file_name,
            mmcif_file_name,
        )
        log_row.loc[log_row["dep_id"] == dep_id, "ccds_split"] = (
            "Y" if ccds_split else "N"
        )

    if ("merge" in processes_to_run) and (row["has_ccds_to_merge"] == "Y"):
        ccds_to_merge = literal_eval(row["ccds_to_merge"])
        ccds_merged = runtime["merge_ccds_in_entry"].run(
            handling_data_dict["merge_data"],
            ccds_to_merge,
            handling_data_dict["merge_atom_mappings"],
            mmcif_file_name,
            mmcif_file_name,
        )
        log_row.loc[log_row["dep_id"] == dep_id, "ccds_merged"] = (
            "Y" if ccds_merged else "N"
        )

    if ("replace" in processes_to_run) and (row["has_ccds_to_replace"] == "Y"):
        ccds_to_replace = literal_eval(row["ccds_to_replace"])
        ccds_replaced = runtime["replace_ccds_in_entry"].run(
            handling_data_dict["replace_data"],
            ccds_to_replace,
            handling_data_dict["replace_atom_mappings"],
            mmcif_file_name,
            mmcif_file_name,
        )
        log_row.loc[log_row["dep_id"] == dep_id, "ccds_replaced"] = (
            "Y" if ccds_replaced else "N"
        )

    # After split/merge/replace (annot-pack rewrites the mmCIF). The skip loop
    # must still be present when GetLinkAndSSBond runs, or removed covales return.
    if ("rm_struct_conns" in processes_to_run) and (
        row["has_struct_conns_likely_to_remove"] == "Y"
    ):
        link_removed = runtime["remove_struct_conns"].run(
            handling_data_dict["links_to_remove_data"],
            dep_id,
            mmcif_file_name,
            mmcif_file_name,
            rm_struct_conns_log_path,
        )
        log_row.loc[log_row["dep_id"] == dep_id, "struct_conns_removed"] = (
            "Y" if link_removed else "N"
        )

    if (log_row.iloc[:, 1:9] == "Y").values.any():
        log_row.loc[:, "mmcif_updated"] = "Y"

    if log_row["mmcif_updated"][0] == "Y":
        runtime["run_struct_conn_and_pcm_gen"](mmcif_file_name, mmcif_file_name)
        runtime["run_geometry_update"](mmcif_file_name, mmcif_file_name)
        runtime["run_solvent_update"](mmcif_file_name, mmcif_file_name)
        runtime["run_distant_solvent_update"](mmcif_file_name, mmcif_file_name)
        runtime["run_secondary_structure_update"](mmcif_file_name, mmcif_file_name)
        runtime["run_base_pair_info"](mmcif_file_name, mmcif_file_name)

    pdb_id = str(row.get("entry_id", ""))
    if "nmr" in processes_to_run and str(row.get("nmr_files_to_update", "N")) == "Y":
        nmr_status = runtime["update_nmr_files"].run_for_entry(
            dep_id,
            pdb_id,
            row,
            handling_data_dict,
            nmr_dir,
            processes=("split", "merge", "replace"),
        )
        for col, value in nmr_status.items():
            log_row.loc[log_row["dep_id"] == dep_id, col] = value
        if any(value == "Y" for value in nmr_status.values()):
            log_row.loc[:, "nmr_files_updated"] = "Y"

    write_header = (
        not os.path.isfile(summary_log_file) or os.path.getsize(summary_log_file) == 0
    )
    log_row.to_csv(summary_log_file, mode="a", index=False, header=write_header)

    written = "N"
    if log_row["mmcif_updated"][0] == "Y" or log_row["nmr_files_updated"][0] == "Y":
        written = "Y"
    return _empty_result(
        entry_id=row.get("entry_id", ""),
        dep_id=dep_id,
        re_release_status=row.get("re_release_status", ""),
        batch_number=row.get("batch_number", ""),
        process_site=row.get("process_site", ""),
        status="updated" if written == "Y" else "unchanged",
        processes_would_run=",".join(processes_for_row(row, processes_to_run)),
        written=written,
        reason="local mmCIF/NMR written" if written == "Y" else "no mmCIF/NMR change",
    )


def _run_write_loop(
    runtime,
    processes_to_run,
    handling_data_dict,
    df_entries,
    mapping_path,
    log_dir,
    nmr_dir,
) -> List[Dict[str, str]]:
    summary_log_file = f"{log_dir}/summary_log.csv"
    rm_struct_conns_log_path = f"{log_dir}/rm_struct_conns_log.csv"
    add_to_polypeptide_log = f"{log_dir}/add_ccds_to_polypeptide_log.csv"
    rm_from_polypeptide_log = f"{log_dir}/rm_ccds_from_polypeptide_log.csv"

    logger.info("%s entries being fixed by the script", len(df_entries))
    results: List[Dict[str, str]] = []

    for _, row, progress in _iter_entry_progress(df_entries, "write"):
        dep_id = row["dep_id"]
        logger.info("Running fixes for %s", dep_id)
        _progress_print(f"Running fixes for {dep_id}", progress)
        try:
            result = _write_one_entry(
                runtime=runtime,
                processes_to_run=processes_to_run,
                handling_data_dict=handling_data_dict,
                row=row,
                mapping_path=mapping_path,
                summary_log_file=summary_log_file,
                rm_struct_conns_log_path=rm_struct_conns_log_path,
                add_to_polypeptide_log=add_to_polypeptide_log,
                rm_from_polypeptide_log=rm_from_polypeptide_log,
                nmr_dir=nmr_dir,
            )
        except Exception as exc:
            logger.exception("Failed on %s", dep_id)
            _progress_print(f"FAILED {dep_id}: {exc}", progress)
            result = _empty_result(
                entry_id=row.get("entry_id", ""),
                dep_id=dep_id,
                re_release_status=row.get("re_release_status", ""),
                batch_number=row.get("batch_number", ""),
                process_site=row.get("process_site", ""),
                status="failed",
                processes_would_run=",".join(processes_for_row(row, processes_to_run)),
                written="N",
                reason=f"{type(exc).__name__}: {exc}",
            )
        results.append(result)
        if progress is not None:
            progress.set_postfix_str(
                f"{result.get('entry_id', '')} {dep_id} {result.get('status', '')}".strip(),
                refresh=False,
            )

    return results


def run(
    processes_dict,
    requested_ids=None,
    write=False,
    limit=0,
    input_file=None,
):
    """Run master script to coordinate protein modification entry fixes."""
    paths = data_paths()
    processes_to_run = [key for key, value in processes_dict.items() if value]
    check_input_dict_format(list(MAP_ARG_KEYS_WITH_CSV_COLS.keys()), processes_dict)

    df_entries = load_rel_entries(paths["input_dir"])
    handling_data_dict = read_handling_data(paths["input_dir"])

    unmatched: List[str] = []
    if requested_ids:
        df_entries, unmatched = filter_df_to_requested(df_entries, requested_ids)
        for token in unmatched:
            logger.warning("Requested ID not in affected-entries CSV: %s", token)
    elif not write:
        df_entries = df_entries[df_entries["re_release_status"] == "TODO"]
        df_entries = apply_process_filters(df_entries, processes_to_run)

    check_mappings_for_processes(
        processes_to_run,
        handling_data_dict,
        fatal=write,
        df_entries=df_entries if requested_ids else None,
    )

    if requested_ids and not write:
        df_entries = df_entries.reset_index(drop=True)

    if write:
        if unmatched:
            logger.warning(
                "%s requested ID(s) were not in the affected-entries CSV",
                len(unmatched),
            )
        return run_write(
            processes_to_run=processes_to_run,
            handling_data_dict=handling_data_dict,
            df_rel_entries=df_entries if requested_ids else load_rel_entries(paths["input_dir"]),
            requested_ids=requested_ids,
            paths=paths,
            limit=limit,
        )

    if limit and limit > 0:
        df_entries = df_entries.head(limit).reset_index(drop=True)

    return run_dry(
        processes_to_run,
        handling_data_dict,
        df_entries,
        input_file,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "PTM entry remediation. Default is dry-run (no files written). "
            "Pass --write to apply changes to local mmCIF copies."
        )
    )
    for arg_name in PROCESS_FLAGS:
        help_text = (
            f"Include '{arg_name}' processes. "
            "If no process flags are given, all are enabled."
        )
        if arg_name == "nmr":
            help_text = (
                "Remap NMR STR/CS/MR when nmr_files_to_update=Y. "
                "If STR exists, only STR is updated; otherwise CS and/or MR. "
                "If no process flags are given, all are enabled."
            )
        parser.add_argument(
            f"--{arg_name}",
            default=False,
            help=help_text,
            action="store_true",
        )
    parser.add_argument(
        "--csv",
        "--entry-file",
        "--entry_file",
        dest="entry_file",
        help="text/CSV file of PDB IDs or deposition IDs (one per line, or a depid/entry column)",
    )
    parser.add_argument(
        "--entry-list",
        "--entry_list",
        dest="entry_list",
        help="comma-separated PDB IDs or deposition IDs",
    )
    parser.add_argument(
        "--input-file",
        help="local mmCIF to inspect during dry-run (merge link matching; no archive)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="process at most N IDs (0 = all)",
    )
    parser.add_argument(
        "--results-csv",
        help="path for the results CSV (default: timestamped file under data/output_summaries)",
    )
    parser.add_argument(
        "--log-file",
        help="path for the log file (default: timestamped file under data/output_summaries)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        dest="write",
        action="store_false",
        help="report what would be done without writing (default)",
    )
    mode.add_argument(
        "--write",
        dest="write",
        action="store_true",
        help="write updated local mmCIF files (OneDep required; does not copy to archive)",
    )
    parser.set_defaults(write=False)
    parser.add_argument(
        "-d",
        "--debug",
        action="store_const",
        dest="loglevel",
        const=logging.DEBUG,
        default=logging.INFO,
        help="debug logging",
    )
    args = parser.parse_args()

    user_specified_processes = any(getattr(args, name) for name in PROCESS_FLAGS)
    processes_dict = {name: getattr(args, name) for name in PROCESS_FLAGS}
    if not user_specified_processes:
        processes_dict = {name: True for name in PROCESS_FLAGS}
    if args.write and args.input_file:
        parser.error("--input-file is for dry-run inspection; --write reads the OneDep archive")
    if args.limit < 0:
        parser.error("--limit must be >= 0")

    requested_ids = None
    if args.entry_file or args.entry_list:
        try:
            requested_ids = read_entry_ids(args.entry_file, args.entry_list)
        except (FileNotFoundError, ValueError) as exc:
            parser.error(str(exc))

    paths = data_paths()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = args.log_file or os.path.join(
        paths["log_dir"], f"run_remediation_2026_{stamp}.log"
    )
    results_path = args.results_csv or os.path.join(
        paths["log_dir"], f"run_remediation_2026_results_{stamp}.csv"
    )
    _configure_logging(log_path, args.loglevel)

    logger.info(
        "Starting PTM run_remediation_2026: processes=%s mode=%s entries=%s",
        ",".join(name for name, enabled in processes_dict.items() if enabled),
        "write" if args.write else "dry-run",
        ",".join(requested_ids) if requested_ids else "all matching",
    )
    if not user_specified_processes:
        logger.info(
            "No process flags given; enabling all processes. "
            "Each entry still only runs tasks flagged Y in the inventory."
        )

    try:
        rows = run(
            processes_dict=processes_dict,
            requested_ids=requested_ids,
            write=args.write,
            limit=args.limit,
            input_file=args.input_file,
        )
    except ImportError as exc:
        logger.error("%s", exc)
        logger.error("Activate the OneDep environment before using --write")
        return 2

    write_results_csv(results_path, rows)
    logger.info("Wrote results CSV: %s", os.path.abspath(results_path))
    logger.info("Log file: %s", os.path.abspath(log_path))
    _summarize(rows, write=args.write)

    failed = [row for row in rows if row["status"] == "failed"]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

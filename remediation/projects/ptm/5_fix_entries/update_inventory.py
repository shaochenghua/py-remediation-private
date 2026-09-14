#!/usr/bin/env python3
"""Update PTM inventories from logs.

Run only on the inventory copy, not at partner sites. Default is dry-run.

Entries (`ptm_remediation_list_of_affected_entries.csv`):
  re_release_status never goes backwards: OK > ARCHIVED > WRITTEN > TODO
    summary_log.csv / results CSV written=Y -> WRITTEN
    processed with no mmCIF/NMR change -> OK (does not replace WRITTEN/ARCHIVED)
    archive_copy_log.csv status=ok -> ARCHIVED
    OneDep release_details.txt -> OK

PRDs: read-only `ptm_remediation_list_of_affected_prds.csv`. Dictionary status is
  written to a separate file (`ptm_prd_dict_status.csv`), never to the PRD list.
  dict_status: COMMITTED > WRITTEN > TODO  (N/A if prd_prdcc_id_remap=N)
    prd_summary_log.csv prd/prdcc updated=Y -> WRITTEN
    CVS commit log "{id} successfully committed" -> COMMITTED

CCDs (`4_update_ccds_names_and_parents/.../ptm_remediation_list_of_affected_ccds.csv`):
  dict_status: COMMITTED > WRITTEN > TODO
    update_ccd_summary.csv any *_updated=Y -> WRITTEN
    CVS commit log -> COMMITTED

BLOCKED entry rows are left alone unless --include-blocked.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
STAGE4_DIR = os.path.abspath(
    os.path.join(SCRIPT_DIR, "..", "4_update_ccds_names_and_parents")
)
DEFAULT_ENTRY_INVENTORY = os.path.join(
    SCRIPT_DIR, "data", "input_datasets", "ptm_remediation_list_of_affected_entries.csv"
)
DEFAULT_PRD_INVENTORY = os.path.join(
    SCRIPT_DIR, "data", "input_datasets", "ptm_remediation_list_of_affected_prds.csv"
)
DEFAULT_PRD_DICT_STATUS = os.path.join(
    SCRIPT_DIR, "data", "input_datasets", "ptm_prd_dict_status.csv"
)
DEFAULT_CCD_INVENTORY = os.path.join(
    STAGE4_DIR, "data", "input_datasets", "ptm_remediation_list_of_affected_ccds.csv"
)
DEFAULT_CHANGELOG_DIR = os.path.join(SCRIPT_DIR, "data", "output_summaries")
STAGE4_CCD_SOURCES = (
    os.path.join(STAGE4_DIR, "data", "input_datasets", "ccds_with_names_to_update.csv"),
    os.path.join(
        STAGE4_DIR, "data", "input_datasets", "ccds_with_one_letter_codes_to_update.csv"
    ),
    os.path.join(STAGE4_DIR, "data", "input_datasets", "ccds_with_parents_to_update.csv"),
)

STATUS_RANK = {
    "TODO": 0,
    "WRITTEN": 1,
    "ARCHIVED": 2,
    "OK": 3,
}
DICT_STATUS_RANK = {
    "TODO": 0,
    "WRITTEN": 1,
    "COMMITTED": 2,
}

RELEASE_ENTRY_RE = re.compile(
    r"Entry\s+(D_\d+)\s+pdb_0*([0-9a-z]+)/[^:]*:\s*OK\b",
    re.IGNORECASE,
)
COMMIT_LOG_RE = re.compile(
    r"^([A-Za-z0-9_]+)\s+successfully committed\b",
    re.IGNORECASE | re.MULTILINE,
)
COMMIT_PRINT_RE = re.compile(
    r"Successfully committed (?:CCD|PRD|PRDCC):\s*([A-Za-z0-9_]+)",
    re.IGNORECASE,
)


def _norm_id(value: str) -> str:
    return str(value).strip().upper()


def _better(new_status: str, old_status: str, ranks: Dict[str, int]) -> bool:
    return ranks.get(new_status, -1) > ranks.get(old_status, -1)


def parse_summary_log(path: str) -> Dict[str, str]:
    df = pd.read_csv(path, keep_default_na=False, dtype=str)
    if "dep_id" not in df.columns:
        raise ValueError(f"{path} has no dep_id column")
    flags = [
        c
        for c in ("mmcif_updated", "str_updated", "cs_updated", "mr_updated")
        if c in df.columns
    ]
    if not flags:
        raise ValueError(
            f"{path} has no mmcif_updated/str_updated/cs_updated/mr_updated columns"
        )
    written: set = set()
    seen: set = set()
    for _, row in df.iterrows():
        dep = _norm_id(row["dep_id"])
        if not dep.startswith("D_"):
            continue
        seen.add(dep)
        if any(str(row.get(col, "N")) == "Y" for col in flags):
            written.add(dep)
    return {dep: ("WRITTEN" if dep in written else "OK") for dep in seen}


def parse_results_csv(path: str) -> Dict[str, str]:
    df = pd.read_csv(path, keep_default_na=False, dtype=str)
    if "dep_id" not in df.columns:
        raise ValueError(f"{path} is not a step-5 results CSV")
    out: Dict[str, str] = {}
    for _, row in df.iterrows():
        dep = _norm_id(row.get("dep_id", ""))
        if not dep.startswith("D_"):
            continue
        written = str(row.get("written", "")).strip().upper()
        status = str(row.get("status", "")).strip().lower()
        if written == "Y" or status == "updated":
            out[dep] = "WRITTEN"
        elif status == "unchanged" and out.get(dep) != "WRITTEN":
            out[dep] = "OK"
    return out


def parse_archive_copy_log(path: str) -> Dict[str, str]:
    df = pd.read_csv(path, keep_default_na=False, dtype=str)
    if "dep_id" not in df.columns or "status" not in df.columns:
        raise ValueError(f"{path} is not an archive_copy_log.csv")
    out: Dict[str, str] = {}
    ok = df[df["status"].astype(str).str.lower() == "ok"]
    for _, row in ok.iterrows():
        out[_norm_id(row["dep_id"])] = "ARCHIVED"
    return out


def parse_release_log(path: str) -> Dict[str, str]:
    text = open(path, encoding="utf-8", errors="replace").read()
    out: Dict[str, str] = {}
    for match in RELEASE_ENTRY_RE.finditer(text):
        out[_norm_id(match.group(1))] = "OK"
    return out


def parse_prd_summary_log(path: str) -> Dict[str, str]:
    df = pd.read_csv(path, keep_default_na=False, dtype=str)
    if "prd_id" not in df.columns:
        raise ValueError(f"{path} is not a prd_summary_log.csv")
    out: Dict[str, str] = {}
    for _, row in df.iterrows():
        prd_id = _norm_id(row.get("prd_id", ""))
        if not prd_id.startswith("PRD_"):
            continue
        if str(row.get("prd_updated", "N")) == "Y" or str(
            row.get("prdcc_updated", "N")
        ) == "Y":
            out[prd_id] = "WRITTEN"
    return out


def parse_ccd_summary(path: str) -> Dict[str, str]:
    df = pd.read_csv(path, keep_default_na=False, dtype=str)
    if "ccd_id" not in df.columns:
        raise ValueError(f"{path} is not an update_ccd_summary.csv")
    flag_cols = [c for c in df.columns if c.endswith("_updated")]
    if not flag_cols:
        raise ValueError(f"{path} has no *_updated columns")
    out: Dict[str, str] = {}
    for _, row in df.iterrows():
        ccd_id = _norm_id(row.get("ccd_id", ""))
        if not ccd_id:
            continue
        if any(str(row.get(col, "N")) == "Y" for col in flag_cols):
            out[ccd_id] = "WRITTEN"
    return out


def parse_commit_log(path: str) -> Dict[str, str]:
    text = open(path, encoding="utf-8", errors="replace").read()
    out: Dict[str, str] = {}
    for match in COMMIT_LOG_RE.finditer(text):
        out[_norm_id(match.group(1))] = "COMMITTED"
    for match in COMMIT_PRINT_RE.finditer(text):
        out[_norm_id(match.group(1))] = "COMMITTED"
    if not out:
        raise ValueError(f"No CVS commit success lines in {path}")
    return out


def _detect_and_parse(path: str) -> Tuple[str, Dict[str, str]]:
    name = os.path.basename(path).lower()
    if name == "summary_log.csv":
        return "summary_log", parse_summary_log(path)
    if name == "archive_copy_log.csv":
        return "archive_copy_log", parse_archive_copy_log(path)
    if name == "prd_summary_log.csv":
        return "prd_summary_log", parse_prd_summary_log(path)
    if name == "update_ccd_summary.csv":
        return "ccd_summary", parse_ccd_summary(path)
    if name.startswith("run_remediation_2026_results_") and name.endswith(".csv"):
        return "results_csv", parse_results_csv(path)
    if name.endswith(".txt"):
        parsed = parse_release_log(path)
        if parsed:
            return "release_log", parsed
        raise ValueError(f"No 'Entry D_... pdb_...: OK' lines in {path}")
    if name.endswith(".log"):
        parsed = parse_commit_log(path)
        return "commit_log", parsed
    raise ValueError(f"Unrecognised log file: {path}")


def _as_prd_id(record_id: str) -> Optional[str]:
    if record_id.startswith("PRDCC_"):
        return "PRD_" + record_id[6:]
    if record_id.startswith("PRD_"):
        return record_id
    return None


def _apply_proposed(
    proposed: Dict[str, str],
    record_id: str,
    status: str,
    kind: str,
    ranks: Dict[str, int],
) -> None:
    current = proposed.get(record_id, "TODO")
    if (
        status == "OK"
        and kind != "release_log"
        and ranks.get(current, 0) >= ranks.get("WRITTEN", 1)
    ):
        return
    if _better(status, current, ranks):
        proposed[record_id] = status


def collect_from_paths(
    paths: Sequence[str],
) -> Tuple[Dict[str, str], Dict[str, str], Dict[str, str], List[str]]:
    """Merge proposed statuses. Returns entry, prd-dict, ccd-dict maps plus source lines."""
    entries: Dict[str, str] = {}
    prds: Dict[str, str] = {}
    ccds: Dict[str, str] = {}
    used: List[str] = []
    for path in paths:
        kind, parsed = _detect_and_parse(path)
        used.append(f"{kind}:{path} ({len(parsed)} id(s))")
        if kind == "prd_summary_log":
            target, ranks = prds, DICT_STATUS_RANK
        elif kind in ("ccd_summary", "commit_log"):
            # Commit logs can name CCDs or PRDs; split by id prefix.
            if kind == "commit_log":
                for record_id, status in parsed.items():
                    prd_id = _as_prd_id(record_id)
                    if prd_id:
                        _apply_proposed(prds, prd_id, status, kind, DICT_STATUS_RANK)
                    else:
                        _apply_proposed(ccds, record_id, status, kind, DICT_STATUS_RANK)
                continue
            target, ranks = ccds, DICT_STATUS_RANK
        else:
            target, ranks = entries, STATUS_RANK
        for record_id, status in parsed.items():
            _apply_proposed(target, record_id, status, kind, ranks)
    return entries, prds, ccds, used


def expand_log_args(
    summary_logs: Sequence[str],
    results_csvs: Sequence[str],
    archive_logs: Sequence[str],
    release_logs: Sequence[str],
    prd_summaries: Sequence[str],
    ccd_summaries: Sequence[str],
    commit_logs: Sequence[str],
    log_dirs: Sequence[str],
) -> List[str]:
    paths: List[str] = []
    paths.extend(summary_logs)
    paths.extend(results_csvs)
    paths.extend(archive_logs)
    paths.extend(release_logs)
    paths.extend(prd_summaries)
    paths.extend(ccd_summaries)
    paths.extend(commit_logs)
    for directory in log_dirs:
        if not os.path.isdir(directory):
            raise FileNotFoundError(f"Not a directory: {directory}")
        for name in sorted(os.listdir(directory)):
            full = os.path.join(directory, name)
            if not os.path.isfile(full):
                continue
            lower = name.lower()
            if lower.endswith(".txt"):
                if parse_release_log(full):
                    paths.append(full)
            elif lower in (
                "summary_log.csv",
                "archive_copy_log.csv",
                "prd_summary_log.csv",
                "update_ccd_summary.csv",
            ) or (
                lower.startswith("run_remediation_2026_results_")
                and lower.endswith(".csv")
            ):
                paths.append(full)
            elif lower.endswith(".log"):
                try:
                    parse_commit_log(full)
                except ValueError:
                    continue
                paths.append(full)
    missing = [p for p in paths if not os.path.isfile(p)]
    if missing:
        raise FileNotFoundError("Log file(s) not found: " + ", ".join(missing))
    return paths


def _changelog_row(
    kind: str,
    record_id: str,
    field: str,
    old: str,
    new: str,
    action: str,
    extra_id: str = "",
) -> Dict[str, str]:
    return {
        "kind": kind,
        "id": record_id,
        "extra_id": extra_id,
        "field": field,
        "old_status": old,
        "new_status": new,
        "action": action,
    }


def apply_entry_updates(
    inventory: pd.DataFrame,
    proposed: Dict[str, str],
    include_blocked: bool,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    dep_col = inventory["dep_id"].astype(str).str.upper()
    changes: List[Dict[str, str]] = []
    unmatched: List[str] = []

    for dep_id, new_status in proposed.items():
        mask = dep_col == dep_id
        if not mask.any():
            unmatched.append(dep_id)
            continue
        idxs = inventory.index[mask]
        for idx in idxs:
            old = str(inventory.at[idx, "re_release_status"])
            pdb_id = str(inventory.at[idx, "entry_id"])
            if old.upper().startswith("BLOCKED") and not include_blocked:
                changes.append(
                    _changelog_row(
                        "entry", pdb_id, "re_release_status", old, old,
                        "skipped_blocked", dep_id,
                    )
                )
                continue
            if old == new_status or not _better(new_status, old, STATUS_RANK):
                changes.append(
                    _changelog_row(
                        "entry", pdb_id, "re_release_status", old, old,
                        "unchanged", dep_id,
                    )
                )
                continue
            inventory.at[idx, "re_release_status"] = new_status
            changes.append(
                _changelog_row(
                    "entry", pdb_id, "re_release_status", old, new_status,
                    "updated", dep_id,
                )
            )

    for dep_id in unmatched:
        changes.append(
            _changelog_row(
                "entry", "", "re_release_status", "", proposed[dep_id],
                "not_in_inventory", dep_id,
            )
        )

    return inventory, pd.DataFrame(changes)


def apply_dict_status(
    inventory: pd.DataFrame,
    id_col: str,
    kind: str,
    proposed: Dict[str, str],
    skip_na: bool = True,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    if "dict_status" not in inventory.columns:
        inventory["dict_status"] = "TODO"
    id_series = inventory[id_col].astype(str).str.upper()
    changes: List[Dict[str, str]] = []
    unmatched: List[str] = []

    for record_id, new_status in proposed.items():
        mask = id_series == record_id
        if not mask.any():
            unmatched.append(record_id)
            continue
        for idx in inventory.index[mask]:
            old = str(inventory.at[idx, "dict_status"])
            if skip_na and old.upper() == "N/A":
                changes.append(
                    _changelog_row(
                        kind, record_id, "dict_status", old, old, "skipped_na"
                    )
                )
                continue
            if old == new_status or not _better(new_status, old, DICT_STATUS_RANK):
                changes.append(
                    _changelog_row(
                        kind, record_id, "dict_status", old, old, "unchanged"
                    )
                )
                continue
            inventory.at[idx, "dict_status"] = new_status
            changes.append(
                _changelog_row(
                    kind, record_id, "dict_status", old, new_status, "updated"
                )
            )

    for record_id in unmatched:
        changes.append(
            _changelog_row(
                kind, record_id, "dict_status", "", proposed[record_id],
                "not_in_inventory",
            )
        )
    return inventory, pd.DataFrame(changes)


def load_prd_dict_status(prd_list_path: str, status_path: str) -> pd.DataFrame:
    """Read the PRD list (never written) and optional sidecar status file."""
    prd_df = pd.read_csv(prd_list_path, keep_default_na=False, dtype=str)
    if "prd_id" not in prd_df.columns:
        raise ValueError(f"{prd_list_path} has no prd_id column")
    remap = prd_df["prd_prdcc_id_remap"].astype(str).str.upper() if "prd_prdcc_id_remap" in prd_df.columns else None
    out = pd.DataFrame({"prd_id": prd_df["prd_id"].astype(str)})
    if remap is not None:
        out["dict_status"] = remap.map({"Y": "TODO", "N": "N/A"}).fillna("N/A")
    else:
        out["dict_status"] = "TODO"
    if os.path.isfile(status_path):
        saved = pd.read_csv(status_path, keep_default_na=False, dtype=str)
        if "prd_id" in saved.columns and "dict_status" in saved.columns:
            saved_map = {
                _norm_id(row["prd_id"]): str(row["dict_status"])
                for _, row in saved.iterrows()
            }
            out["dict_status"] = [
                saved_map.get(_norm_id(prd_id), status)
                for prd_id, status in zip(out["prd_id"], out["dict_status"])
            ]
    return out


def write_prd_dict_status(prd_df: pd.DataFrame, status_path: str) -> None:
    os.makedirs(os.path.dirname(status_path) or ".", exist_ok=True)
    prd_df[["prd_id", "dict_status"]].to_csv(status_path, index=False)


def build_ccd_inventory() -> pd.DataFrame:
    names = pd.read_csv(STAGE4_CCD_SOURCES[0], dtype=str, keep_default_na=False)
    one = pd.read_csv(STAGE4_CCD_SOURCES[1], dtype=str, keep_default_na=False)
    parents = pd.read_csv(STAGE4_CCD_SOURCES[2], dtype=str, keep_default_na=False)
    name_ids = set(names["ccd_id"].astype(str).str.upper())
    one_ids = set(one["ccd_id"].astype(str).str.upper())
    parent_ids = set(parents["ccd_id"].astype(str).str.upper())
    rows = []
    for ccd_id in sorted(name_ids | one_ids | parent_ids):
        rows.append(
            {
                "ccd_id": ccd_id,
                "update_name": "Y" if ccd_id in name_ids else "N",
                "update_one_letter": "Y" if ccd_id in one_ids else "N",
                "update_parent": "Y" if ccd_id in parent_ids else "N",
                "dict_status": "TODO",
            }
        )
    return pd.DataFrame(rows)


def load_ccd_inventory(path: str) -> pd.DataFrame:
    if os.path.isfile(path):
        df = pd.read_csv(path, keep_default_na=False, dtype=str)
        if "dict_status" not in df.columns:
            df["dict_status"] = "TODO"
        return df
    return build_ccd_inventory()


def write_changelog(changelog: pd.DataFrame, path: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    changelog.to_csv(path, index=False)


def _print_status_counts(label: str, proposed: Dict[str, str]) -> None:
    print(f"{label}: {len(proposed)}")
    if not proposed:
        return
    counts = pd.Series(list(proposed.values())).value_counts()
    for status, count in counts.items():
        print(f"  {status}: {count}")


def _print_changelog_summary(label: str, changelog: pd.DataFrame, write: bool) -> None:
    if changelog is None or changelog.empty:
        print(f"{label}: no changes")
        return
    n_updated = int((changelog["action"] == "updated").sum())
    n_unmatched = int((changelog["action"] == "not_in_inventory").sum())
    n_blocked = int((changelog["action"] == "skipped_blocked").sum())
    n_na = int((changelog["action"] == "skipped_na").sum())
    print(f"{label} {'updated' if write else 'would update'}: {n_updated}")
    if n_blocked:
        print(f"  skipped BLOCKED: {n_blocked}")
    if n_na:
        print(f"  skipped N/A: {n_na}")
    if n_unmatched:
        print(f"  not in inventory: {n_unmatched}")
    if n_updated:
        print(changelog[changelog["action"] == "updated"].to_string(index=False))


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Update PTM entry / PRD / CCD inventories from logs. Default is dry-run."
        )
    )
    parser.add_argument(
        "--inventory",
        default=DEFAULT_ENTRY_INVENTORY,
        help="path to the affected-entries inventory CSV",
    )
    parser.add_argument(
        "--prd-inventory",
        default=DEFAULT_PRD_INVENTORY,
        help="read-only PRD list (never overwritten)",
    )
    parser.add_argument(
        "--prd-dict-status",
        default=DEFAULT_PRD_DICT_STATUS,
        help="sidecar CSV for PRD dict_status (default: data/input_datasets/ptm_prd_dict_status.csv)",
    )
    parser.add_argument(
        "--ccd-inventory",
        default=DEFAULT_CCD_INVENTORY,
        help="path to ptm_remediation_list_of_affected_ccds.csv",
    )
    parser.add_argument(
        "--summary-log",
        action="append",
        default=[],
        help="summary_log.csv from --write (updated=Y -> WRITTEN, no change -> OK)",
    )
    parser.add_argument(
        "--results-csv",
        action="append",
        default=[],
        help="run_remediation_2026_results_*.csv (written=Y -> WRITTEN, unchanged -> OK)",
    )
    parser.add_argument(
        "--archive-copy-log",
        action="append",
        default=[],
        help="archive_copy_log.csv from --copy_to_archive (repeatable)",
    )
    parser.add_argument(
        "--release-log",
        action="append",
        default=[],
        help="OneDep release_details.txt (repeatable)",
    )
    parser.add_argument(
        "--prd-summary-log",
        action="append",
        default=[],
        help="prd_summary_log.csv from update_prds.py --write -> dict_status WRITTEN",
    )
    parser.add_argument(
        "--ccd-summary",
        action="append",
        default=[],
        help="update_ccd_summary.csv from stage 4 -> dict_status WRITTEN",
    )
    parser.add_argument(
        "--commit-log",
        action="append",
        default=[],
        help="CVS commit log (CCD or PRD) -> dict_status COMMITTED",
    )
    parser.add_argument(
        "--logs-dir",
        action="append",
        default=[],
        help="directory of partner logs to auto-detect (repeatable)",
    )
    parser.add_argument(
        "--include-blocked",
        action="store_true",
        help="allow updates to rows whose status starts with BLOCKED",
    )
    parser.add_argument(
        "--changelog",
        help="path for the changelog CSV (default: timestamped file under data/output_summaries)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        dest="write",
        action="store_false",
        help="report proposed inventory updates without saving (default)",
    )
    mode.add_argument(
        "--write",
        dest="write",
        action="store_true",
        help="write updates to the inventory CSV(s)",
    )
    parser.set_defaults(write=False)
    args = parser.parse_args()

    try:
        log_paths = expand_log_args(
            args.summary_log,
            args.results_csv,
            args.archive_copy_log,
            args.release_log,
            args.prd_summary_log,
            args.ccd_summary,
            args.commit_log,
            args.logs_dir,
        )
    except (FileNotFoundError, ValueError) as exc:
        parser.error(str(exc))

    if not log_paths:
        parser.error(
            "Provide at least one --summary-log, --results-csv, --archive-copy-log, "
            "--release-log, --prd-summary-log, --ccd-summary, --commit-log, or --logs-dir"
        )

    try:
        entry_proposed, prd_proposed, ccd_proposed, used = collect_from_paths(log_paths)
    except ValueError as exc:
        parser.error(str(exc))

    print("Sources:")
    for line in used:
        print(f"  {line}")
    _print_status_counts("Proposed entry dep_ids", entry_proposed)
    _print_status_counts("Proposed PRD dict_status", prd_proposed)
    _print_status_counts("Proposed CCD dict_status", ccd_proposed)

    changelogs: List[pd.DataFrame] = []
    entry_df: Optional[pd.DataFrame] = None
    prd_df = None
    ccd_df = None

    if entry_proposed:
        entry_df = pd.read_csv(args.inventory, keep_default_na=False, dtype=str)
        if "dep_id" not in entry_df.columns or "re_release_status" not in entry_df.columns:
            parser.error(f"{args.inventory} is not the affected-entries inventory")
        entry_df, entry_log = apply_entry_updates(
            entry_df, entry_proposed, args.include_blocked
        )
        changelogs.append(entry_log)
        _print_changelog_summary("Entries", entry_log, args.write)

    if prd_proposed:
        if not os.path.isfile(args.prd_inventory):
            parser.error(f"Missing PRD inventory: {args.prd_inventory}")
        prd_df = load_prd_dict_status(args.prd_inventory, args.prd_dict_status)
        prd_df, prd_log = apply_dict_status(
            prd_df, "prd_id", "prd", prd_proposed, skip_na=True
        )
        changelogs.append(prd_log)
        _print_changelog_summary("PRD dict_status", prd_log, args.write)

    if ccd_proposed:
        ccd_df = load_ccd_inventory(args.ccd_inventory)
        if "ccd_id" not in ccd_df.columns:
            parser.error(f"{args.ccd_inventory} is not the CCD inventory")
        ccd_df, ccd_log = apply_dict_status(
            ccd_df, "ccd_id", "ccd", ccd_proposed, skip_na=False
        )
        changelogs.append(ccd_log)
        _print_changelog_summary("CCD dict_status", ccd_log, args.write)

    changelog = (
        pd.concat(changelogs, ignore_index=True)
        if changelogs
        else pd.DataFrame(
            columns=["kind", "id", "extra_id", "field", "old_status", "new_status", "action"]
        )
    )
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    changelog_path = args.changelog or os.path.join(
        DEFAULT_CHANGELOG_DIR, f"inventory_update_{stamp}.csv"
    )
    write_changelog(changelog, changelog_path)
    print(f"Changelog: {changelog_path}")

    if args.write:
        if entry_df is not None:
            entry_df.to_csv(args.inventory, index=False)
            print(f"Wrote inventory: {args.inventory}")
        if prd_df is not None:
            write_prd_dict_status(prd_df, args.prd_dict_status)
            print(f"Wrote PRD dict_status: {args.prd_dict_status}")
        if ccd_df is not None:
            os.makedirs(os.path.dirname(args.ccd_inventory) or ".", exist_ok=True)
            ccd_df.to_csv(args.ccd_inventory, index=False)
            print(f"Wrote CCD inventory: {args.ccd_inventory}")
    else:
        print("Dry-run: inventories not saved. Pass --write to apply.")

    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Update the PTM affected-entries inventory from partner logs.

Partners run step 5 at their site and send logs. This script is meant to be
run only on the inventory copy, not at every site.

Sources (any combination):
  - summary_log.csv from run_remediation_2026.py --write
      mmcif/str/cs/mr updated=Y -> WRITTEN
      processed with no mmCIF/NMR change -> OK (nothing to do)
  - run_remediation_2026_results_*.csv
      written=Y / status=updated -> WRITTEN
      status=unchanged -> OK
      dry-run (would_update) and failed rows are ignored
  - archive_copy_log.csv with status=ok                   -> ARCHIVED
  - OneDep release_details.txt ("Entry D_... pdb_...: OK") -> OK

Status is never downgraded (OK > ARCHIVED > WRITTEN > TODO).
A no-op OK from step-5 logs does not replace WRITTEN or ARCHIVED.
BLOCKED rows are left alone unless --include-blocked.

Default is dry-run. Pass --write to save the inventory.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import datetime
from typing import Dict, List, Sequence, Tuple

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_INVENTORY = os.path.join(
    SCRIPT_DIR, "data", "input_datasets", "ptm_remediation_list_of_affected_entries.csv"
)
DEFAULT_CHANGELOG_DIR = os.path.join(SCRIPT_DIR, "data", "output_summaries")

STATUS_RANK = {
    "TODO": 0,
    "WRITTEN": 1,
    "ARCHIVED": 2,
    "OK": 3,
}

RELEASE_ENTRY_RE = re.compile(
    r"Entry\s+(D_\d+)\s+pdb_0*([0-9a-z]+)/[^:]*:\s*OK\b",
    re.IGNORECASE,
)


def _norm_dep(value: str) -> str:
    return str(value).strip().upper()


def _better(new_status: str, old_status: str) -> bool:
    return STATUS_RANK.get(new_status, -1) > STATUS_RANK.get(old_status, -1)


def parse_summary_log(path: str) -> Dict[str, str]:
    df = pd.read_csv(path, keep_default_na=False, dtype=str)
    if "dep_id" not in df.columns:
        raise ValueError(f"{path} has no dep_id column")
    flags = [c for c in ("mmcif_updated", "str_updated", "cs_updated", "mr_updated") if c in df.columns]
    if not flags:
        raise ValueError(f"{path} has no mmcif_updated/str_updated/cs_updated/mr_updated columns")
    written: set = set()
    seen: set = set()
    for _, row in df.iterrows():
        dep = _norm_dep(row["dep_id"])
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
        dep = _norm_dep(row.get("dep_id", ""))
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
        out[_norm_dep(row["dep_id"])] = "ARCHIVED"
    return out


def parse_release_log(path: str) -> Dict[str, str]:
    text = open(path, encoding="utf-8", errors="replace").read()
    out: Dict[str, str] = {}
    for match in RELEASE_ENTRY_RE.finditer(text):
        out[_norm_dep(match.group(1))] = "OK"
    return out


def _detect_and_parse(path: str) -> Tuple[str, Dict[str, str]]:
    name = os.path.basename(path).lower()
    if name == "summary_log.csv":
        return "summary_log", parse_summary_log(path)
    if name == "archive_copy_log.csv":
        return "archive_copy_log", parse_archive_copy_log(path)
    if name.startswith("run_remediation_2026_results_") and name.endswith(".csv"):
        return "results_csv", parse_results_csv(path)
    if name.endswith(".txt"):
        parsed = parse_release_log(path)
        if parsed:
            return "release_log", parsed
        raise ValueError(f"No 'Entry D_... pdb_...: OK' lines in {path}")
    raise ValueError(f"Unrecognised log file: {path}")


def _apply_proposed(proposed: Dict[str, str], dep_id: str, status: str, kind: str) -> None:
    current = proposed.get(dep_id, "TODO")
    if (
        status == "OK"
        and kind != "release_log"
        and STATUS_RANK.get(current, 0) >= STATUS_RANK["WRITTEN"]
    ):
        return
    if _better(status, current):
        proposed[dep_id] = status


def collect_from_paths(paths: Sequence[str]) -> Tuple[Dict[str, str], List[str]]:
    """Merge proposed statuses from log files. Higher rank wins."""
    proposed: Dict[str, str] = {}
    used: List[str] = []
    for path in paths:
        kind, parsed = _detect_and_parse(path)
        used.append(f"{kind}:{path} ({len(parsed)} id(s))")
        for dep_id, status in parsed.items():
            _apply_proposed(proposed, dep_id, status, kind)
    return proposed, used


def expand_log_args(
    summary_logs: Sequence[str],
    results_csvs: Sequence[str],
    archive_logs: Sequence[str],
    release_logs: Sequence[str],
    log_dirs: Sequence[str],
) -> List[str]:
    paths: List[str] = []
    paths.extend(summary_logs)
    paths.extend(results_csvs)
    paths.extend(archive_logs)
    paths.extend(release_logs)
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
            elif lower in ("summary_log.csv", "archive_copy_log.csv") or (
                lower.startswith("run_remediation_2026_results_")
                and lower.endswith(".csv")
            ):
                paths.append(full)
    missing = [p for p in paths if not os.path.isfile(p)]
    if missing:
        raise FileNotFoundError("Log file(s) not found: " + ", ".join(missing))
    return paths


def apply_updates(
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
                    {
                        "entry_id": pdb_id,
                        "dep_id": dep_id,
                        "old_status": old,
                        "new_status": old,
                        "action": "skipped_blocked",
                    }
                )
                continue
            if old == new_status or not _better(new_status, old):
                changes.append(
                    {
                        "entry_id": pdb_id,
                        "dep_id": dep_id,
                        "old_status": old,
                        "new_status": old,
                        "action": "unchanged",
                    }
                )
                continue
            inventory.at[idx, "re_release_status"] = new_status
            changes.append(
                {
                    "entry_id": pdb_id,
                    "dep_id": dep_id,
                    "old_status": old,
                    "new_status": new_status,
                    "action": "updated",
                }
            )

    for dep_id in unmatched:
        changes.append(
            {
                "entry_id": "",
                "dep_id": dep_id,
                "old_status": "",
                "new_status": proposed[dep_id],
                "action": "not_in_inventory",
            }
        )

    changelog = pd.DataFrame(changes)
    return inventory, changelog


def write_changelog(changelog: pd.DataFrame, path: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    changelog.to_csv(path, index=False)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Update ptm_remediation_list_of_affected_entries.csv from partner "
            "step-5 logs and/or OneDep release_details.txt. Default is dry-run."
        )
    )
    parser.add_argument(
        "--inventory",
        default=DEFAULT_INVENTORY,
        help="path to the affected-entries inventory CSV",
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
        help="write updates to the inventory CSV",
    )
    parser.set_defaults(write=False)
    args = parser.parse_args()

    try:
        log_paths = expand_log_args(
            args.summary_log,
            args.results_csv,
            args.archive_copy_log,
            args.release_log,
            args.logs_dir,
        )
    except (FileNotFoundError, ValueError) as exc:
        parser.error(str(exc))

    if not log_paths:
        parser.error("Provide at least one --summary-log, --results-csv, --archive-copy-log, --release-log, or --logs-dir")

    try:
        proposed, used = collect_from_paths(log_paths)
    except ValueError as exc:
        parser.error(str(exc))

    inventory = pd.read_csv(args.inventory, keep_default_na=False, dtype=str)
    if "dep_id" not in inventory.columns or "re_release_status" not in inventory.columns:
        parser.error(f"{args.inventory} is not the affected-entries inventory")

    inventory, changelog = apply_updates(inventory, proposed, args.include_blocked)
    n_updated = int((changelog["action"] == "updated").sum()) if not changelog.empty else 0
    n_unmatched = int((changelog["action"] == "not_in_inventory").sum()) if not changelog.empty else 0
    n_blocked = int((changelog["action"] == "skipped_blocked").sum()) if not changelog.empty else 0

    print("Sources:")
    for line in used:
        print(f"  {line}")
    print(f"Proposed unique dep_ids: {len(proposed)}")
    if proposed:
        counts = pd.Series(list(proposed.values())).value_counts()
        print("Proposed statuses:")
        for status, count in counts.items():
            print(f"  {status}: {count}")
    print(f"Would update: {n_updated}" if not args.write else f"Updated: {n_updated}")
    if n_blocked:
        print(f"Skipped BLOCKED: {n_blocked}")
    if n_unmatched:
        print(f"Not in inventory: {n_unmatched}")
    if n_updated:
        print(changelog[changelog["action"] == "updated"].to_string(index=False))

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    changelog_path = args.changelog or os.path.join(
        DEFAULT_CHANGELOG_DIR, f"inventory_update_{stamp}.csv"
    )
    write_changelog(changelog, changelog_path)
    print(f"Changelog: {changelog_path}")

    if args.write:
        inventory.to_csv(args.inventory, index=False)
        print(f"Wrote inventory: {args.inventory}")
    else:
        print("Dry-run: inventory not saved. Pass --write to apply.")

    return 0


if __name__ == "__main__":
    sys.exit(main())

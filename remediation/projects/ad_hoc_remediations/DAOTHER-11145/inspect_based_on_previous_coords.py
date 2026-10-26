#!/usr/bin/env python3
"""
File:    inspect_based_on_previous_coords.py
Author:  Deborah Harrus
Summary:
  DAOTHER-11145 — decide whether a based-on-previous coordinate re-upload
  still has the original/V1 coordinates instead of the latest convert.

  Fingerprint hashes fail after annotation (cif2cif / refinement rewrite
  Cartn_*). This script compares _atom_site identity sets and coordinates
  across three files:

    current  = latest archive model (fallback: latest tempdep model)
    convert  = latest model-upload-convert (fallback: latest model-upload)
    old      = model-upload V1 (fallback: model V1)

  Read-only. Does not write archive files.

Example usage:
  python inspect_based_on_previous_coords.py --entry_list D_1292147278
  python inspect_based_on_previous_coords.py --entry_file skipped_ids.txt
  python inspect_based_on_previous_coords.py \\
      --convert-file convert.cif --archive-file archive.cif --old-file old.cif
"""

from __future__ import annotations

import argparse
import csv
import logging
import math
import os
import sys
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import recover_based_on_previous_coords as recover

logger = logging.getLogger(__name__)

AtomKey = Tuple[str, str, str, str, str, str]
XYZ = Tuple[float, float, float]
AtomMap = Dict[AtomKey, List[XYZ]]

HYDROGEN = frozenset({"H", "D"})
WATER = frozenset({"HOH", "DOD", "WAT", "H2O"})

# Same deposited coordinates (rounding).
COORD_SAME_A = 0.05
# Old vs convert disagree enough to vote.
COORD_DISCRIMINATE_A = 0.5
# Vote only if one side is this much closer.
VOTE_MARGIN_A = 0.2
EXACT_XYZ_FRAC = 0.95
SET_FRAC = 0.8
SET_OTHER_MAX = 0.2
MIN_SET = 3
MIN_VOTES = 10
MIN_RMSD_ATOMS = 20
RMSD_RATIO = 2.0
XYZ_ROUND = 3

CSV_COLUMNS = [
    "timestamp",
    "depid",
    "verdict",
    "action",
    "current_source",
    "archive_file",
    "convert_file",
    "old_file",
    "n_atoms_old",
    "n_atoms_convert",
    "n_atoms_current",
    "n_convert_only",
    "n_old_only",
    "n_convert_only_in_current",
    "n_old_only_in_current",
    "n_discriminating",
    "votes_convert",
    "votes_old",
    "rmsd_current_convert",
    "rmsd_current_old",
    "frac_convert_xyz_in_current",
    "frac_old_xyz_in_current",
    "reason",
]


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _norm(value: Any) -> str:
    text = "" if value is None else str(value).strip()
    if text in ("", ".", "?"):
        return ""
    return text


def _as_float(value: Any) -> Optional[float]:
    text = _norm(value)
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _dist(a: XYZ, b: XYZ) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def _min_dist(left: Sequence[XYZ], right: Sequence[XYZ]) -> float:
    best = float("inf")
    for a in left:
        for b in right:
            best = min(best, _dist(a, b))
    return best


def _xyz_key(xyz: XYZ) -> Tuple[float, float, float]:
    return (round(xyz[0], XYZ_ROUND), round(xyz[1], XYZ_ROUND), round(xyz[2], XYZ_ROUND))


def _col(cat: Dict[str, List[Any]], index: int, *names: str) -> str:
    for name in names:
        values = cat.get(name)
        if values and index < len(values):
            return values[index]
    return ""


def atom_key(cat: Dict[str, List[Any]], index: int) -> AtomKey:
    return (
        _norm(_col(cat, index, "auth_asym_id", "label_asym_id")),
        _norm(_col(cat, index, "auth_seq_id", "label_seq_id")),
        _norm(_col(cat, index, "pdbx_PDB_ins_code")),
        _norm(_col(cat, index, "auth_comp_id", "label_comp_id")),
        _norm(_col(cat, index, "auth_atom_id", "label_atom_id")),
        _norm(_col(cat, index, "label_alt_id")),
    )


def _is_hydrogen(cat: Dict[str, List[Any]], index: int) -> bool:
    return _norm(_col(cat, index, "type_symbol")).upper() in HYDROGEN


def _is_water(cat: Dict[str, List[Any]], index: int) -> bool:
    return _norm(_col(cat, index, "auth_comp_id", "label_comp_id")).upper() in WATER


def load_atom_map(
    path: str,
    skip_hydrogen: bool = True,
    skip_water: bool = False,
) -> Tuple[AtomMap, List[XYZ]]:
    """Return (identity->xyz list, all xyz including skipped rows)."""
    doc = recover._require_gemmi().cif.read(path)
    if len(doc) == 0:
        return {}, []
    cat = recover._get_category(doc[0], "_atom_site")
    n_rows = recover._n_rows(cat)
    indexed: AtomMap = {}
    all_xyz: List[XYZ] = []
    for index in range(n_rows):
        x = _as_float(_col(cat, index, "Cartn_x"))
        y = _as_float(_col(cat, index, "Cartn_y"))
        z = _as_float(_col(cat, index, "Cartn_z"))
        if x is None or y is None or z is None:
            continue
        xyz = (x, y, z)
        all_xyz.append(xyz)
        if skip_hydrogen and _is_hydrogen(cat, index):
            continue
        if skip_water and _is_water(cat, index):
            continue
        indexed.setdefault(atom_key(cat, index), []).append(xyz)
    return indexed, all_xyz


def _rmsd(pairs: Sequence[Tuple[XYZ, XYZ]]) -> Optional[float]:
    if not pairs:
        return None
    total = 0.0
    for left, right in pairs:
        total += (left[0] - right[0]) ** 2 + (left[1] - right[1]) ** 2 + (left[2] - right[2]) ** 2
    return math.sqrt(total / len(pairs))


def _frac_xyz_present(source: Sequence[XYZ], target: Sequence[XYZ]) -> Optional[float]:
    if not source:
        return None
    target_set = {_xyz_key(xyz) for xyz in target}
    hits = sum(1 for xyz in source if _xyz_key(xyz) in target_set)
    return hits / float(len(source))


def compare_atom_maps(
    old_map: AtomMap,
    convert_map: AtomMap,
    current_map: AtomMap,
    old_xyz: Sequence[XYZ],
    convert_xyz: Sequence[XYZ],
    current_xyz: Sequence[XYZ],
) -> Dict[str, Any]:
    old_keys = set(old_map)
    convert_keys = set(convert_map)
    current_keys = set(current_map)
    convert_only = convert_keys - old_keys
    old_only = old_keys - convert_keys
    shared = old_keys & convert_keys
    shared_in_current = shared & current_keys

    votes_convert = 0
    votes_old = 0
    n_discriminating = 0
    rmsd_convert_pairs: List[Tuple[XYZ, XYZ]] = []
    rmsd_old_pairs: List[Tuple[XYZ, XYZ]] = []
    for key in shared_in_current:
        current_pts = current_map[key]
        convert_pts = convert_map[key]
        old_pts = old_map[key]
        d_convert = _min_dist(current_pts, convert_pts)
        d_old = _min_dist(current_pts, old_pts)
        rmsd_convert_pairs.append((current_pts[0], convert_pts[0]))
        rmsd_old_pairs.append((current_pts[0], old_pts[0]))
        if _min_dist(old_pts, convert_pts) < COORD_DISCRIMINATE_A:
            continue
        n_discriminating += 1
        if d_convert + VOTE_MARGIN_A < d_old:
            votes_convert += 1
        elif d_old + VOTE_MARGIN_A < d_convert:
            votes_old += 1

    return {
        "n_atoms_old": len(old_xyz),
        "n_atoms_convert": len(convert_xyz),
        "n_atoms_current": len(current_xyz),
        "n_keys_old": len(old_keys),
        "n_keys_convert": len(convert_keys),
        "n_keys_current": len(current_keys),
        "n_convert_only": len(convert_only),
        "n_old_only": len(old_only),
        "n_convert_only_in_current": len(convert_only & current_keys),
        "n_old_only_in_current": len(old_only & current_keys),
        "n_shared_in_current": len(shared_in_current),
        "n_discriminating": n_discriminating,
        "votes_convert": votes_convert,
        "votes_old": votes_old,
        "rmsd_current_convert": _rmsd(rmsd_convert_pairs),
        "rmsd_current_old": _rmsd(rmsd_old_pairs),
        "frac_convert_xyz_in_current": _frac_xyz_present(convert_xyz, current_xyz),
        "frac_old_xyz_in_current": _frac_xyz_present(old_xyz, current_xyz),
        "missing_convert_only_examples": sorted(convert_only - current_keys)[:8],
        "present_old_only_examples": sorted(old_only & current_keys)[:8],
    }


def _set_signal(stats: Dict[str, Any]) -> Optional[str]:
    convert_only = stats["n_convert_only"]
    old_only = stats["n_old_only"]
    if convert_only + old_only < MIN_SET:
        return None
    frac_convert = (
        stats["n_convert_only_in_current"] / float(convert_only) if convert_only else 0.0
    )
    frac_old = stats["n_old_only_in_current"] / float(old_only) if old_only else 0.0
    convert_ok = convert_only == 0 or frac_convert >= SET_FRAC
    old_ok = old_only == 0 or frac_old >= SET_FRAC
    convert_absent = convert_only == 0 or frac_convert <= SET_OTHER_MAX
    old_absent = old_only == 0 or frac_old <= SET_OTHER_MAX
    if convert_ok and old_absent and convert_only >= MIN_SET:
        return "convert"
    if old_ok and convert_absent and old_only >= MIN_SET:
        return "old"
    if convert_only >= MIN_SET and old_only >= MIN_SET:
        if frac_convert >= SET_FRAC and frac_old >= SET_FRAC:
            return "mixed"
        if frac_convert >= frac_old + 0.5:
            return "convert"
        if frac_old >= frac_convert + 0.5:
            return "old"
    return None


def _vote_signal(stats: Dict[str, Any]) -> Optional[str]:
    total = stats["votes_convert"] + stats["votes_old"]
    needed = min(MIN_VOTES, max(MIN_SET, int(stats["n_discriminating"])))
    if total < needed or needed == 0:
        return None
    if stats["votes_convert"] / float(total) >= SET_FRAC:
        return "convert"
    if stats["votes_old"] / float(total) >= SET_FRAC:
        return "old"
    return None


def _rmsd_signal(stats: Dict[str, Any]) -> Optional[str]:
    rmsd_convert = stats["rmsd_current_convert"]
    rmsd_old = stats["rmsd_current_old"]
    if rmsd_convert is None or rmsd_old is None:
        return None
    if stats["n_shared_in_current"] < MIN_SET:
        return None
    if rmsd_convert <= COORD_SAME_A and rmsd_old > COORD_DISCRIMINATE_A:
        return "convert"
    if rmsd_old <= COORD_SAME_A and rmsd_convert > COORD_DISCRIMINATE_A:
        return "old"
    if stats["n_shared_in_current"] < MIN_RMSD_ATOMS and max(rmsd_convert, rmsd_old) < COORD_DISCRIMINATE_A:
        return None
    if rmsd_convert * RMSD_RATIO <= rmsd_old and rmsd_convert < 5.0:
        return "convert"
    if rmsd_old * RMSD_RATIO <= rmsd_convert and rmsd_old < 5.0:
        return "old"
    return None


def decide_verdict(stats: Dict[str, Any]) -> Tuple[str, str]:
    frac_convert = stats["frac_convert_xyz_in_current"]
    frac_old = stats["frac_old_xyz_in_current"]
    if frac_convert is not None and frac_old is not None:
        if frac_convert >= EXACT_XYZ_FRAC and frac_old >= EXACT_XYZ_FRAC:
            return "NOT_AFFECTED", "current xyz match both convert and V1 (same coordinates)"
        if frac_convert >= EXACT_XYZ_FRAC:
            return "NOT_AFFECTED", ">=95% of convert xyz are present in the current model"
        if frac_old >= EXACT_XYZ_FRAC:
            return "AFFECTED", ">=95% of original/V1 xyz are present in the current model"

    set_signal = _set_signal(stats)
    vote_signal = _vote_signal(stats)
    rmsd_signal = _rmsd_signal(stats)
    signals = [
        ("atom-set", set_signal),
        ("coord-vote", vote_signal),
        ("rmsd", rmsd_signal),
    ]
    present = [(name, value) for name, value in signals if value]
    convert_hits = [name for name, value in present if value == "convert"]
    old_hits = [name for name, value in present if value == "old"]
    mixed = [name for name, value in present if value == "mixed"]
    if old_hits and not convert_hits:
        return "AFFECTED", "current model follows original/V1 (%s)" % ", ".join(old_hits)
    if convert_hits and not old_hits:
        return "NOT_AFFECTED", "current model follows convert (%s)" % ", ".join(convert_hits)
    if old_hits and convert_hits:
        return "INCONCLUSIVE", "conflicting signals: convert=%s old=%s" % (
            ",".join(convert_hits),
            ",".join(old_hits),
        )
    if mixed:
        return "INCONCLUSIVE", "current model has both convert-only and V1-only atoms"
    return "INCONCLUSIVE", "no strong atom-set or coordinate signal (likely annotated; sets too similar)"


def inspect_files(
    convert_path: str,
    current_path: str,
    old_path: str,
    skip_water: bool = False,
) -> Dict[str, Any]:
    old_map, old_xyz = load_atom_map(old_path, skip_water=skip_water)
    convert_map, convert_xyz = load_atom_map(convert_path, skip_water=skip_water)
    current_map, current_xyz = load_atom_map(current_path, skip_water=skip_water)
    stats = compare_atom_maps(old_map, convert_map, current_map, old_xyz, convert_xyz, current_xyz)
    verdict, reason = decide_verdict(stats)
    stats["verdict"] = verdict
    stats["reason"] = reason
    return stats


def _fmt(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return "%.4f" % value
    return str(value)


def _empty_row(depid: str, **overrides: Any) -> Dict[str, str]:
    row = {col: "" for col in CSV_COLUMNS}
    row["timestamp"] = _now()
    row["depid"] = depid
    row["verdict"] = "FAILED"
    row["action"] = "inspect"
    row.update({key: _fmt(value) for key, value in overrides.items()})
    return row


def _action_for(verdict: str, current_source: str) -> str:
    if verdict == "NOT_AFFECTED":
        return "skip"
    if verdict == "AFFECTED":
        if current_source == "archive":
            return "recover"
        return "depositor_reupload"
    if current_source in ("", "missing"):
        return "depositor_reupload"
    return "inspect"


def _resolve_tempdep_dir(dep_id: str, ui_dir: Optional[str], path_info, c_info) -> Optional[str]:
    candidates: List[str] = []
    if ui_dir:
        candidates.append(os.path.join(os.path.dirname(ui_dir), "tempdep", dep_id))
    getters = (
        "getTemporaryPath",
        "getTempDirPath",
        "getDepositPath",
    )
    for name in getters:
        getter = getattr(path_info, name, None)
        if getter is None:
            continue
        try:
            path = getter(dataSetId=dep_id) if name != "getDepositPath" else getter(
                dataSetId=dep_id, fileSource="tempdep"
            )
        except TypeError:
            try:
                path = getter(dep_id)
            except Exception:
                continue
        except Exception:
            continue
        if path:
            candidates.append(path)
    for key in ("SITE_TEMPDEP_STORAGE_PATH", "SITE_ARCHIVE_STORAGE_PATH"):
        root = c_info.get(key) if c_info is not None else None
        if root:
            candidates.append(os.path.join(root, "tempdep", dep_id))
    seen = []
    for path in candidates:
        if path and path not in seen:
            seen.append(path)
            if os.path.isdir(path):
                return path
    return None


def resolve_inspect_files(dep_id: str, path_info, c_info) -> Dict[str, Optional[str]]:
    sources = recover.resolve_source_files(dep_id, path_info, c_info)
    archive = sources.get("archive")
    current = archive if archive and os.path.isfile(archive) else None
    current_source = "archive" if current else ""
    if current is None:
        temp_dir = _resolve_tempdep_dir(dep_id, sources.get("deposit_ui_dir"), path_info, c_info)
        temp_models = recover.collect_model_files(dep_id, [temp_dir]).get("model") or {}
        temp_model = recover._latest_path(temp_models)
        if temp_model and os.path.isfile(temp_model):
            current = temp_model
            current_source = "tempdep"
            sources["tempdep_dir"] = temp_dir
    sources["current"] = current
    sources["current_source"] = current_source or "missing"
    return sources


def inspect_entry(
    depid: str,
    skip_water: bool = False,
    path_info=None,
    c_info=None,
) -> Dict[str, str]:
    sources = resolve_inspect_files(depid, path_info, c_info)
    convert_path = sources.get("convert")
    old_path = sources.get("old")
    current_path = sources.get("current")
    current_source = sources.get("current_source") or "missing"
    row = _empty_row(
        depid,
        current_source=current_source,
        archive_file=current_path or sources.get("archive") or "",
        convert_file=convert_path or "",
        old_file=old_path or "",
    )
    if not current_path:
        row["reason"] = "no archive or tempdep model file found"
        row["action"] = "depositor_reupload"
        return row
    if not convert_path or not os.path.isfile(convert_path):
        row["reason"] = "no model-upload-convert / model-upload file found"
        return row
    if not old_path or not os.path.isfile(old_path):
        row["reason"] = "no original/V1 model-upload file found"
        return row
    try:
        stats = inspect_files(convert_path, current_path, old_path, skip_water=skip_water)
    except Exception as exc:
        logger.exception("%s: inspect failed", depid)
        row["reason"] = str(exc)
        return row
    row["verdict"] = stats["verdict"]
    row["action"] = _action_for(stats["verdict"], current_source)
    row["reason"] = stats["reason"]
    for key in (
        "n_atoms_old",
        "n_atoms_convert",
        "n_convert_only",
        "n_old_only",
        "n_convert_only_in_current",
        "n_old_only_in_current",
        "n_discriminating",
        "votes_convert",
        "votes_old",
        "rmsd_current_convert",
        "rmsd_current_old",
        "frac_convert_xyz_in_current",
        "frac_old_xyz_in_current",
    ):
        row[key] = _fmt(stats[key])
    row["n_atoms_current"] = _fmt(stats["n_atoms_current"])
    if stats["verdict"] == "INCONCLUSIVE" and stats.get("missing_convert_only_examples"):
        logger.info(
            "%s missing convert-only atoms (first): %s",
            depid,
            stats["missing_convert_only_examples"],
        )
    if stats["verdict"] == "INCONCLUSIVE" and stats.get("present_old_only_examples"):
        logger.info(
            "%s V1-only atoms still in current (first): %s",
            depid,
            stats["present_old_only_examples"],
        )
    return row


def inspect_local_files(
    convert_file: str,
    archive_file: str,
    old_file: str,
    skip_water: bool = False,
    depid: str = "",
) -> Dict[str, str]:
    row = _empty_row(
        depid or os.path.basename(archive_file),
        current_source="local",
        archive_file=archive_file,
        convert_file=convert_file,
        old_file=old_file,
    )
    stats = inspect_files(convert_file, archive_file, old_file, skip_water=skip_water)
    row["verdict"] = stats["verdict"]
    row["action"] = _action_for(stats["verdict"], "archive")
    row["reason"] = stats["reason"]
    for key in (
        "n_atoms_old",
        "n_atoms_convert",
        "n_convert_only",
        "n_old_only",
        "n_convert_only_in_current",
        "n_old_only_in_current",
        "n_discriminating",
        "votes_convert",
        "votes_old",
        "rmsd_current_convert",
        "rmsd_current_old",
        "frac_convert_xyz_in_current",
        "frac_old_xyz_in_current",
    ):
        row[key] = _fmt(stats[key])
    row["n_atoms_current"] = _fmt(stats["n_atoms_current"])
    return row


def _progress(iterable: Iterable, total: int, desc: str) -> Iterable:
    return recover._progress(iterable, total, desc)


def write_results_csv(path: str, rows: Sequence[Dict[str, str]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def _summarize(rows: Sequence[Dict[str, str]]) -> None:
    counts: Dict[str, int] = {}
    actions: Dict[str, int] = {}
    for row in rows:
        counts[row["verdict"]] = counts.get(row["verdict"], 0) + 1
        actions[row["action"]] = actions.get(row["action"], 0) + 1
    logger.info("Processed %s deposition(s): %s", len(rows), counts)
    logger.info("Actions: %s", actions)
    recover_ids = [row["depid"] for row in rows if row["action"] == "recover"]
    if recover_ids:
        logger.info("Run recovery --write for: %s", ",".join(recover_ids))


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "DAOTHER-11145: confirm whether current _atom_site still follows "
            "original/V1 or the latest convert. Read-only."
        )
    )
    parser.add_argument("--entry_file", help="deposition IDs, one D_xxx per line (or scan/recover CSV)")
    parser.add_argument("--entry_list", help="comma-separated deposition IDs")
    parser.add_argument("--convert-file", help="local convert/upload mmCIF")
    parser.add_argument("--archive-file", help="local current archive/tempdep mmCIF")
    parser.add_argument("--old-file", help="local original/V1 mmCIF")
    parser.add_argument(
        "--ignore-water",
        action="store_true",
        help="exclude HOH/DOD/WAT from identity comparison (hydrogens are always skipped)",
    )
    parser.add_argument("--limit", type=int, default=0, help="process at most N IDs (0 = all)")
    parser.add_argument("--results-csv", help="results CSV path")
    parser.add_argument("--log-file", help="log file path")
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

    local_mode = bool(args.convert_file or args.archive_file or args.old_file)
    if local_mode and not (args.convert_file and args.archive_file and args.old_file):
        parser.error("local mode requires --convert-file, --archive-file, and --old-file")

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = args.log_file or f"inspect_based_on_previous_coords_{stamp}.log"
    results_path = args.results_csv or f"inspect_based_on_previous_coords_results_{stamp}.csv"
    recover._configure_logging(log_path, args.loglevel)

    try:
        recover._require_gemmi()
    except ImportError as exc:
        logger.error("%s", exc)
        return 2

    rows: List[Dict[str, str]] = []
    if local_mode:
        result = inspect_local_files(
            convert_file=args.convert_file,
            archive_file=args.archive_file,
            old_file=args.old_file,
            skip_water=args.ignore_water,
        )
        rows.append(result)
        logger.info("%s: %s (%s)", result["verdict"], result["action"], result["reason"])
    else:
        if args.entry_file is None and args.entry_list is None:
            parser.error("Provide --entry_file / --entry_list, or local files")
        depids = recover.read_entry_ids(args.entry_file, args.entry_list)
        if args.limit and args.limit > 0:
            depids = depids[: args.limit]
        logger.info("Loaded %s deposition ID(s)", len(depids))
        mmCIF_handling, PathInfo, ConfigInfo, getSiteId = recover._import_onedep()
        path_info = PathInfo(siteId=getSiteId(), sessionPath=".", verbose=False, log=sys.stderr)
        c_info = ConfigInfo(getSiteId())
        iterator = _progress(enumerate(depids, start=1), total=len(depids), desc="Inspecting entries")
        for index, depid in iterator:
            result = inspect_entry(
                depid,
                skip_water=args.ignore_water,
                path_info=path_info,
                c_info=c_info,
            )
            rows.append(result)
            logger.info(
                "[%s/%s] %s: %s action=%s (%s)",
                index,
                len(depids),
                depid,
                result["verdict"],
                result["action"],
                result["reason"],
            )

    write_results_csv(results_path, rows)
    logger.info("Wrote results CSV: %s", os.path.abspath(results_path))
    logger.info("Log file: %s", os.path.abspath(log_path))
    _summarize(rows)
    failed = [row for row in rows if row["verdict"] == "FAILED"]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

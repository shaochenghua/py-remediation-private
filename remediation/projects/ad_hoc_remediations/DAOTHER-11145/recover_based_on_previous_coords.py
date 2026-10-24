#!/usr/bin/env python3
"""
File:    recover_based_on_previous_coords.py
Author:  Deborah Harrus
Summary:
  DAOTHER-11145 / DAOTHER-11144 — based-on-previous on a coordinate re-upload
  merged metadata into the previous model (tempdep V1) and deposited those
  old coordinates. The new upload was converted, then discarded.

  For each deposition:
    1. Confirm the latest archive model still matches the original/V1
       coordinates, not the latest model-upload-convert (or model-upload).
    2. Build a recovered mmCIF from the rolled-back archive model:
       always take _atom_site from convert; keep _entity from V1; take
       _struct_asym / _entity_poly / _entity_poly_seq / _pdbx_poly_seq_scheme
       from convert only when they differ and entity numbering still matches.
       If chain→entity numbering was remapped, rewrite atom_site.label_entity_id
       onto the archive mapping instead of swapping entity tables.
    3. With --write, copy that file to the next archive model version.

  Annotators then reprocess from the start of the annotation pipeline.

Requires gemmi. Archive I/O requires the OneDep environment.

Example usage:
  python recover_based_on_previous_coords.py --entry_file affected_entries.txt
  python recover_based_on_previous_coords.py --entry_list D_1292161768 --write
  python recover_based_on_previous_coords.py \\
      --convert-file convert.cif --archive-file archive.cif \\
      --output-file recovered.cif --write
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import logging
import os
import re
import sys
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

try:
    import gemmi
except ImportError:  # pragma: no cover
    gemmi = None  # type: ignore[assignment]

try:
    from tqdm import tqdm
except ImportError:  # pragma: no cover
    tqdm = None  # type: ignore[assignment]

MODEL_FILE_RX = re.compile(
    r"^(D_\d+)_(model(?:-upload(?:-convert)?|-deposit)?)_P1\.cif\.V(\d+)$",
    re.IGNORECASE,
)

# Always taken from convert. _entity stays on archive V1 (names, formula_weight).
ALWAYS_FROM_CONVERT = ("_atom_site",)

# Taken from convert only when entity numbering still matches archive V1 and
# the convert table actually differs (or archive is missing it).
POLYMER_FROM_CONVERT_IF_CHANGED = (
    "_struct_asym",
    "_entity_poly",
    "_entity_poly_seq",
)
SCHEME_FROM_CONVERT = ("_pdbx_poly_seq_scheme",)

# Secondary structure / unobs atoms follow the new coordinates. Annotation
# rebuilds them; copying convert avoids leaving V1 ranges on new numbering.
COORD_DERIVED_FROM_CONVERT = (
    "_struct_conf",
    "_struct_sheet",
    "_struct_sheet_range",
    "_struct_sheet_order",
    "_pdbx_struct_sheet_hbond",
    "_pdbx_unobs_or_zero_occ_atoms",
)

NA_TOKEN_RX = re.compile(r"\((D?[ACGTU])\)", re.IGNORECASE)

# Categories that may be copied from convert. _entity and _struct_conn are never copied.
STRUCTURE_FROM_CONVERT = (
    ALWAYS_FROM_CONVERT
    + POLYMER_FROM_CONVERT_IF_CHANGED
    + SCHEME_FROM_CONVERT
    + COORD_DERIVED_FROM_CONVERT
)

CSV_COLUMNS = [
    "timestamp",
    "depid",
    "status",
    "archive_file",
    "convert_file",
    "old_file",
    "n_atoms_old",
    "n_atoms_convert",
    "n_atoms_archive",
    "coord_sig_old",
    "coord_sig_convert",
    "coord_sig_archive",
    "categories_copied",
    "written",
    "output_path",
    "reason",
]


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _stamp(row: Dict[str, str]) -> Dict[str, str]:
    row["timestamp"] = _now()
    return row


def _empty_result(depid: str = "", **overrides: Any) -> Dict[str, str]:
    row = {col: "" for col in CSV_COLUMNS}
    row["timestamp"] = _now()
    row["depid"] = depid
    row["status"] = "failed"
    row["written"] = "N"
    row.update({k: str(v) if v is not None else "" for k, v in overrides.items()})
    return row


def _progress(iterable: Iterable, total: int, desc: str) -> Iterable:
    if tqdm is not None:
        return tqdm(iterable, total=total, desc=desc, unit="entry")
    return iterable


def _require_gemmi():
    if gemmi is None:
        raise ImportError("gemmi is required. pip install gemmi")
    return gemmi


def should_replace_from_convert(category: str) -> bool:
    return category in STRUCTURE_FROM_CONVERT


def _mmcif_cat_name(category: str) -> str:
    name = category if category.startswith("_") else f"_{category}"
    return name if name.endswith(".") else f"{name}."


def _get_category(block: Any, category: str) -> Dict[str, List[Any]]:
    try:
        data = block.get_mmcif_category(_mmcif_cat_name(category))
    except (KeyError, RuntimeError, ValueError, AttributeError, TypeError):
        data = None
    if not data:
        return {}
    return {key: list(values) for key, values in data.items()}


def _n_rows(data: Dict[str, List[Any]]) -> int:
    if not data:
        return 0
    first = next(iter(data.values()))
    return len(first) if first is not None else 0


def _set_category(block: Any, category: str, data: Dict[str, List[Any]]) -> None:
    block.set_mmcif_category(_mmcif_cat_name(category), data)


def _copy_category(archive_block: Any, convert_block: Any, category: str) -> bool:
    data = _get_category(convert_block, category)
    if _n_rows(data) == 0:
        return False
    _set_category(archive_block, category, data)
    return True


def _cell(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if text in {".", "?"}:
        return ""
    return "".join(text.split())


def _one_letter(seq: Any) -> str:
    text = _cell(seq)
    if "(" in text:
        tokens = NA_TOKEN_RX.findall(text)
        if tokens:
            return "".join(token.upper().lstrip("D") for token in tokens)
    return text


def chain_entity_map(block: Any) -> Dict[str, str]:
    data = _get_category(block, "_struct_asym")
    mapping: Dict[str, str] = {}
    for asym_id, entity_id in zip(data.get("id") or [], data.get("entity_id") or []):
        if asym_id is None or entity_id is None:
            continue
        mapping[str(asym_id)] = str(entity_id)
    return mapping


def entity_numbering_incompatible(archive_block: Any, convert_block: Any) -> bool:
    """True when convert chain→entity numbering does not match archive V1."""
    archive_map = chain_entity_map(archive_block)
    convert_map = chain_entity_map(convert_block)
    return bool(archive_map and convert_map and archive_map != convert_map)


def _entity_poly_signature(block: Any) -> Tuple[Tuple[str, str, str], ...]:
    data = _get_category(block, "_entity_poly")
    entity_ids = data.get("entity_id") or []
    types = data.get("type") or []
    can = data.get("pdbx_seq_one_letter_code_can") or []
    code = data.get("pdbx_seq_one_letter_code") or []
    rows = []
    for index, entity_id in enumerate(entity_ids):
        seq_can = can[index] if index < len(can) else ""
        seq_code = code[index] if index < len(code) else ""
        seq = _one_letter(seq_can) or _one_letter(seq_code)
        poly_type = _cell(types[index] if index < len(types) else "")
        rows.append((_cell(entity_id), poly_type, seq))
    return tuple(rows)


def _entity_poly_seq_signature(block: Any) -> Tuple[Tuple[str, str, str], ...]:
    data = _get_category(block, "_entity_poly_seq")
    if _n_rows(data) == 0:
        return tuple()
    rows = zip(
        data.get("entity_id") or [],
        data.get("num") or [],
        data.get("mon_id") or [],
    )
    return tuple((_cell(entity_id), _cell(num), _cell(mon_id)) for entity_id, num, mon_id in rows)


def _remap_atom_site_entity_ids(
    atom_site: Dict[str, List[Any]], archive_map: Dict[str, str]
) -> Tuple[Dict[str, List[Any]], int]:
    if not archive_map or "label_entity_id" not in atom_site:
        return atom_site, 0
    chains = atom_site.get("label_asym_id") or atom_site.get("auth_asym_id")
    if not chains:
        return atom_site, 0
    updated = 0
    unknown = set()
    entity_ids = atom_site["label_entity_id"]
    for index, chain in enumerate(chains):
        key = "" if chain is None else str(chain)
        mapped = archive_map.get(key)
        if mapped is None:
            unknown.add(key)
            continue
        if index >= len(entity_ids):
            continue
        if str(entity_ids[index] or "") != mapped:
            entity_ids[index] = mapped
            updated += 1
    if unknown:
        logger.warning(
            "atom_site chains not present in archive _struct_asym: %s",
            ", ".join(sorted(unknown)),
        )
    return atom_site, updated


def apply_convert_structure(archive_block: Any, convert_block: Any) -> List[str]:
    """Overlay convert coordinates onto archive V1 metadata.

    _entity is never taken from convert. Polymer/asym tables are copied only
    when chain→entity numbering still matches. If numbering was remapped,
    atom_site.label_entity_id is rewritten to the archive mapping.
    """
    replaced: List[str] = []
    incompatible = entity_numbering_incompatible(archive_block, convert_block)
    if incompatible:
        logger.info(
            "convert chain→entity mapping differs from archive; keeping archive "
            "_entity / _struct_asym / _entity_poly* and remapping atom_site entity ids"
        )

    atom_site = _get_category(convert_block, "_atom_site")
    if _n_rows(atom_site) == 0:
        raise ValueError("convert file has no _atom_site")
    remapped = 0
    if incompatible:
        atom_site, remapped = _remap_atom_site_entity_ids(
            atom_site, chain_entity_map(archive_block)
        )
        if remapped:
            logger.info("rewrote %s atom_site.label_entity_id value(s) to archive struct_asym", remapped)
    _set_category(archive_block, "_atom_site", atom_site)
    replaced.append("_atom_site")

    if not incompatible:
        archive_asym = chain_entity_map(archive_block)
        convert_asym = chain_entity_map(convert_block)
        if convert_asym and convert_asym != archive_asym:
            if _copy_category(archive_block, convert_block, "_struct_asym"):
                replaced.append("_struct_asym")

        copied_polymer = False
        if _entity_poly_signature(convert_block) != _entity_poly_signature(archive_block):
            if _copy_category(archive_block, convert_block, "_entity_poly"):
                replaced.append("_entity_poly")
                copied_polymer = True
        if _entity_poly_seq_signature(convert_block) != _entity_poly_seq_signature(archive_block):
            if _copy_category(archive_block, convert_block, "_entity_poly_seq"):
                replaced.append("_entity_poly_seq")
                copied_polymer = True
        if copied_polymer:
            if _copy_category(archive_block, convert_block, "_pdbx_poly_seq_scheme"):
                replaced.append("_pdbx_poly_seq_scheme")

    for category in COORD_DERIVED_FROM_CONVERT:
        if _copy_category(archive_block, convert_block, category):
            replaced.append(category)
    return replaced


def replace_structure_categories(archive_block: Any, convert_block: Any) -> List[str]:
    return apply_convert_structure(archive_block, convert_block)


def fingerprint_block(block: Any) -> Optional[Dict[str, Any]]:
    xs = block.find_values("_atom_site.Cartn_x")
    if not xs:
        return None
    ys = block.find_values("_atom_site.Cartn_y")
    zs = block.find_values("_atom_site.Cartn_z")
    chains = block.find_values("_atom_site.auth_asym_id")
    seqs = block.find_values("_atom_site.auth_seq_id")
    n_atoms = len(xs)
    hasher = hashlib.sha1()
    ranges: Dict[str, Tuple[int, int]] = {}
    for index in range(n_atoms):
        x = (xs[index] if index < len(xs) else "") or ""
        y = (ys[index] if index < len(ys) else "") or ""
        z = (zs[index] if index < len(zs) else "") or ""
        hasher.update(("%s,%s,%s;" % (x, y, z)).encode("utf-8"))
        chain = (chains[index] if index < len(chains) else "") or "?"
        try:
            seq = int(str(seqs[index] if index < len(seqs) else "").split(".")[0])
        except (TypeError, ValueError):
            continue
        lo, hi = ranges.get(chain, (seq, seq))
        ranges[chain] = (min(lo, seq), max(hi, seq))
    res_span = ",".join(
        "%s:%s-%s" % (chain, lo, hi) for chain, (lo, hi) in sorted(ranges.items())
    )
    return {
        "n_atoms": n_atoms,
        "coord_sig": hasher.hexdigest()[:12],
        "res_span": res_span,
    }


def fingerprint_file(path: str) -> Optional[Dict[str, Any]]:
    if not path or not os.path.isfile(path):
        return None
    doc = _require_gemmi().cif.read(path)
    if len(doc) == 0:
        return None
    return fingerprint_block(doc[0])


def still_affected(
    archive_fp: Optional[Dict[str, Any]],
    convert_fp: Optional[Dict[str, Any]],
    old_fp: Optional[Dict[str, Any]],
) -> Tuple[bool, str]:
    if not archive_fp:
        return False, "could not fingerprint archive model"
    if not convert_fp:
        return False, "could not fingerprint convert/upload model"
    if archive_fp["coord_sig"] == convert_fp["coord_sig"]:
        return False, "archive already matches the latest convert coordinates"
    if old_fp and archive_fp["coord_sig"] == old_fp["coord_sig"]:
        return True, "archive matches original/V1 coordinates, not the latest convert"
    if old_fp and archive_fp["n_atoms"] == old_fp["n_atoms"] and archive_fp["n_atoms"] != convert_fp["n_atoms"]:
        return True, "archive atom count matches original/V1, not the latest convert"
    return (
        False,
        "archive coordinates match neither original/V1 nor convert; inspect manually",
    )


def build_recovered_document(convert_path: str, archive_path: str):
    lib = _require_gemmi()
    convert_doc = lib.cif.read(convert_path)
    archive_doc = lib.cif.read(archive_path)
    if len(convert_doc) == 0:
        raise ValueError(f"no data block in convert file: {convert_path}")
    if len(archive_doc) == 0:
        raise ValueError(f"no data block in archive file: {archive_path}")
    replaced = replace_structure_categories(archive_doc[0], convert_doc[0])
    return archive_doc, replaced


def write_cif(doc: Any, path: str, require_onedep_format: bool = True) -> None:
    lib = _require_gemmi()
    style = getattr(lib.cif, "Style", None)
    if style is not None and hasattr(style, "Aligned"):
        doc.write_file(path, style.Aligned)
    else:
        doc.write_file(path)

    try:
        from wwpdb.io.file.mmCIFUtil import mmCIFUtil
    except ImportError:
        if require_onedep_format:
            raise ImportError(
                "mmCIFUtil not available. Activate the OneDep environment so the "
                "gemmi output can be reformatted into archive mmCIF style."
            )
        logger.warning("mmCIFUtil not available; wrote gemmi mmCIF without OneDep reformat")
        return

    cif_obj = mmCIFUtil(filePath=path)
    cif_obj.WriteCif(outputFilePath=path)


def _list_files(directory: str) -> List[str]:
    if not directory or not os.path.isdir(directory):
        return []
    try:
        return os.listdir(directory)
    except OSError:
        return []


def _resolve_dir(path_info, c_info, dep_id: str, kind: str) -> Optional[str]:
    getters = []
    if kind == "deposit-ui":
        getters.append(lambda: getattr(path_info, "getDepositUIPath", lambda **_k: None)(dataSetId=dep_id))
        getters.append(
            lambda: os.path.dirname(
                path_info.getModelPdbxFilePath(
                    dataSetId=dep_id, fileSource="deposit-ui", versionId="latest"
                )
                or ""
            )
        )
        for key in ("SITE_ARCHIVE_UI_STORAGE_PATH", "SITE_ARCHIVE_STORAGE_PATH"):
            root = c_info.get(key)
            if root:
                getters.append(lambda root=root: os.path.join(root, "deposit-ui", dep_id))
    else:
        getters.append(lambda: path_info.getArchivePath(dataSetId=dep_id))
        root = c_info.get("SITE_ARCHIVE_STORAGE_PATH")
        if root:
            getters.append(lambda: os.path.join(root, "archive", dep_id))

    seen: List[str] = []
    for getter in getters:
        try:
            path = getter()
        except Exception:
            continue
        if path and path not in seen:
            seen.append(path)
            if os.path.isdir(path):
                return path
    return seen[0] if seen else None


def collect_model_files(dep_id: str, directories: Sequence[str]) -> Dict[str, Dict[int, str]]:
    models: Dict[str, Dict[int, str]] = {
        "model-upload": {},
        "model-upload-convert": {},
        "model-deposit": {},
        "model": {},
    }
    for directory in directories:
        if not directory:
            continue
        for name in _list_files(directory):
            match = MODEL_FILE_RX.match(name)
            if not match or match.group(1) != dep_id:
                continue
            kind = match.group(2)
            version = int(match.group(3))
            current = models.setdefault(kind, {})
            if version not in current:
                current[version] = os.path.join(directory, name)
    return models


def _latest_path(version_map: Dict[int, str]) -> Optional[str]:
    if not version_map:
        return None
    return version_map[max(version_map)]


def resolve_source_files(dep_id: str, path_info, c_info) -> Dict[str, Optional[str]]:
    ui_dir = _resolve_dir(path_info, c_info, dep_id, "deposit-ui")
    ar_dir = _resolve_dir(path_info, c_info, dep_id, "archive")
    models = collect_model_files(dep_id, [ui_dir, ar_dir])
    convert = _latest_path(models.get("model-upload-convert") or {})
    upload_latest = _latest_path(models.get("model-upload") or {})
    upload_v1 = (models.get("model-upload") or {}).get(1)
    model_v1 = (models.get("model") or {}).get(1)
    archive_models = {}
    if ar_dir:
        archive_models = collect_model_files(dep_id, [ar_dir]).get("model") or {}
    archive = _latest_path(archive_models)
    return {
        "deposit_ui_dir": ui_dir,
        "archive_dir": ar_dir,
        "archive": archive,
        "convert": convert or upload_latest,
        "old": upload_v1 or model_v1,
    }


def recover_files(
    convert_path: str,
    archive_path: str,
    old_path: Optional[str] = None,
    force: bool = False,
) -> Dict[str, Any]:
    convert_fp = fingerprint_file(convert_path)
    archive_fp = fingerprint_file(archive_path)
    old_fp = fingerprint_file(old_path) if old_path else None
    if old_fp is None:
        old_fp = archive_fp
    ok, reason = still_affected(archive_fp, convert_fp, old_fp)
    if not ok and not force:
        return {
            "affected": False,
            "reason": reason,
            "convert_fp": convert_fp,
            "archive_fp": archive_fp,
            "old_fp": old_fp,
            "copied": [],
            "doc": None,
        }
    if not ok and force:
        reason = f"forced: {reason}"
    doc, copied = build_recovered_document(convert_path, archive_path)
    recovered_fp = fingerprint_block(doc[0])
    if convert_fp and recovered_fp and recovered_fp["coord_sig"] != convert_fp["coord_sig"]:
        raise RuntimeError(
            "recovered file coordinate hash does not match convert; refusing to write"
        )
    return {
        "affected": True,
        "reason": reason,
        "convert_fp": convert_fp,
        "archive_fp": archive_fp,
        "old_fp": old_fp,
        "recovered_fp": recovered_fp,
        "copied": copied,
        "doc": doc,
    }


def _fp_fields(prefix: str, fp: Optional[Dict[str, Any]]) -> Dict[str, str]:
    if not fp:
        return {f"n_atoms_{prefix}": "", f"coord_sig_{prefix}": ""}
    return {
        f"n_atoms_{prefix}": str(fp["n_atoms"]),
        f"coord_sig_{prefix}": fp["coord_sig"],
    }


def process_local_file(
    convert_file: str,
    archive_file: str,
    output_file: Optional[str],
    write: bool,
    force: bool = False,
    depid: str = "",
) -> Dict[str, str]:
    result = _empty_result(
        depid=depid or os.path.basename(convert_file),
        convert_file=convert_file,
        archive_file=archive_file,
        old_file=archive_file,
    )
    try:
        recovered = recover_files(convert_file, archive_file, archive_file, force=force)
        result.update(_fp_fields("old", recovered["old_fp"]))
        result.update(_fp_fields("convert", recovered["convert_fp"]))
        result.update(_fp_fields("archive", recovered["archive_fp"]))
        result["categories_copied"] = ",".join(recovered["copied"])
        if not recovered["affected"]:
            result["status"] = "skipped"
            result["reason"] = recovered["reason"]
            return _stamp(result)

        result["status"] = "updated"
        result["reason"] = recovered["reason"]
        if not write:
            result["reason"] = f"dry-run: {recovered['reason']}"
            return _stamp(result)
        if not output_file:
            result["status"] = "failed"
            result["reason"] = "local --write requires --output-file"
            return _stamp(result)
        write_cif(recovered["doc"], output_file, require_onedep_format=False)
        result["written"] = "Y"
        result["output_path"] = os.path.abspath(output_file)
        return _stamp(result)
    except Exception as exc:
        logger.exception("local recover failed")
        result["status"] = "failed"
        result["reason"] = str(exc)
        return _stamp(result)


def _import_onedep():
    try:
        from wwpdb.scripts import mmCIF_handling as mmCIF_handling
        from wwpdb.io.locator.PathInfo import PathInfo
        from wwpdb.utils.config.ConfigInfo import ConfigInfo, getSiteId
    except ImportError as exc:
        raise ImportError(
            "OneDep modules not available. Activate the OneDep environment first."
        ) from exc
    return mmCIF_handling, PathInfo, ConfigInfo, getSiteId


def process_archive_entry(
    depid: str,
    write: bool = False,
    force: bool = False,
    mmCIF_handling=None,
    path_info=None,
    c_info=None,
) -> Dict[str, str]:
    if mmCIF_handling is None:
        mmCIF_handling, PathInfo, ConfigInfo, getSiteId = _import_onedep()
        path_info = PathInfo(siteId=getSiteId(), sessionPath=".", verbose=False, log=sys.stderr)
        c_info = ConfigInfo(getSiteId())

    result = _empty_result(depid=depid)
    ch = mmCIF_handling.mmcifHandling(depID=depid)
    try:
        sources = resolve_source_files(depid, path_info, c_info)
        archive_path = sources["archive"] or ch.get_latest_model()
        convert_path = sources["convert"]
        old_path = sources["old"]
        result["archive_file"] = archive_path or ""
        result["convert_file"] = convert_path or ""
        result["old_file"] = old_path or ""

        if not archive_path or not os.path.isfile(archive_path):
            result["reason"] = "no latest archive model file found"
            return _stamp(result)
        if not convert_path or not os.path.isfile(convert_path):
            result["reason"] = "no model-upload-convert / model-upload file found"
            return _stamp(result)

        recovered = recover_files(convert_path, archive_path, old_path, force=force)
        result.update(_fp_fields("old", recovered["old_fp"]))
        result.update(_fp_fields("convert", recovered["convert_fp"]))
        result.update(_fp_fields("archive", recovered["archive_fp"]))
        result["categories_copied"] = ",".join(recovered["copied"])
        if not recovered["affected"]:
            result["status"] = "skipped"
            result["reason"] = recovered["reason"]
            return _stamp(result)

        result["status"] = "updated"
        result["reason"] = recovered["reason"]
        if not write:
            result["reason"] = f"dry-run: {recovered['reason']}"
            return _stamp(result)

        next_model = ch.get_next_model()
        working_cif = os.path.join(
            ch.working_path, os.path.basename(next_model or f"{depid}_model_P1.cif.recovered")
        )
        write_cif(recovered["doc"], working_cif, require_onedep_format=True)
        ch.set_output_mmcif(output_path=working_cif)
        ch.copy_output_to_next_model()
        result["written"] = "Y"
        result["output_path"] = next_model or ""
        logger.info("%s: wrote next model %s", depid, next_model)
        return _stamp(result)
    except Exception as exc:
        logger.exception("%s: failed to recover archive model", depid)
        result["status"] = "failed"
        result["reason"] = str(exc)
        return _stamp(result)
    finally:
        try:
            ch.remove_working_path()
        except Exception:
            logger.warning("%s: failed to remove working path", depid)


def process_archive_entries(
    depids: Sequence[str],
    write: bool,
    force: bool,
    mmCIF_handling,
    path_info,
    c_info,
) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    total = len(depids)
    iterator = _progress(enumerate(depids, start=1), total=total, desc="Recovering entries")
    for index, depid in iterator:
        result = process_archive_entry(
            depid=depid,
            write=write,
            force=force,
            mmCIF_handling=mmCIF_handling,
            path_info=path_info,
            c_info=c_info,
        )
        rows.append(result)
        logger.info(
            "[%s/%s] %s: %s (%s)",
            index,
            total,
            depid,
            result.get("status", ""),
            result.get("reason", ""),
        )
    return rows


def read_entry_ids(entry_file: Optional[str], entry_list: Optional[str]) -> List[str]:
    entries: List[str] = []
    if entry_list:
        entries.extend(item.strip() for item in entry_list.split(",") if item.strip())
    if entry_file:
        if not os.path.isfile(entry_file):
            raise FileNotFoundError(f"Entry file not found: {entry_file}")
        with open(entry_file, encoding="utf-8-sig", newline="") as handle:
            sample = handle.read(4096)
            handle.seek(0)
            first_line = sample.splitlines()[0] if sample else ""
            has_header = bool(first_line) and not first_line.strip().lstrip("#").upper().startswith("D_")
            if has_header and "dep" in first_line.lower():
                reader = csv.DictReader(handle)
                for row in reader:
                    for key in ("dep_set_id", "depid", "dep_id", "deposition_id"):
                        value = (row.get(key) or "").strip()
                        if value.startswith("D_"):
                            entries.append(value)
                            break
            else:
                for line in handle:
                    value = line.strip()
                    if not value or value.startswith("#"):
                        continue
                    token = value.split(",")[0].split()[0]
                    if token.startswith("D_"):
                        entries.append(token)
    seen = set()
    unique: List[str] = []
    for entry in entries:
        if entry not in seen:
            seen.add(entry)
            unique.append(entry)
    if not unique:
        raise ValueError("No deposition IDs found")
    return unique


def write_results_csv(path: str, rows: Sequence[Dict[str, str]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def _summarize(rows: Sequence[Dict[str, str]], write: bool) -> None:
    counts: Dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    written = sum(1 for row in rows if row["written"] == "Y")
    would = sum(1 for row in rows if row["status"] == "updated" and row["written"] != "Y")
    logger.info("Processed %s deposition(s): %s", len(rows), counts)
    if write:
        logger.info("Wrote %s next archive model file(s)", written)
    else:
        logger.info("%s deposition(s) would be updated (dry-run)", would)


def _configure_logging(log_path: str, loglevel: int) -> None:
    logging.basicConfig(
        level=loglevel,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def main() -> int:
    default_list = os.path.join(os.path.dirname(os.path.abspath(__file__)), "affected_entries.txt")
    parser = argparse.ArgumentParser(
        description=(
            "DAOTHER-11145: recover rolled-back coordinates after based-on-previous "
            "on a coordinate re-upload. Writes archive Vnext from archive V1 with "
            "convert _atom_site (and polymer tables only when they differ and "
            "entity numbering still matches)."
        )
    )
    parser.add_argument("--entry_file", help="deposition IDs, one D_xxx per line (or scan CSV)")
    parser.add_argument("--entry_list", help="comma-separated deposition IDs")
    parser.add_argument("--convert-file", help="local convert/upload mmCIF (skips archive lookup)")
    parser.add_argument("--archive-file", help="local rolled-back archive/deposit mmCIF")
    parser.add_argument("--output-file", help="output path for local --convert-file/--archive-file")
    parser.add_argument(
        "--write",
        action="store_true",
        help="write the next archive model version (or local --output-file)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="write even if the fingerprint does not confirm a V1 rollback",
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

    local_mode = bool(args.convert_file or args.archive_file)
    if local_mode and not (args.convert_file and args.archive_file):
        parser.error("local mode requires both --convert-file and --archive-file")

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = args.log_file or f"recover_based_on_previous_coords_{stamp}.log"
    results_path = args.results_csv or f"recover_based_on_previous_coords_results_{stamp}.csv"
    _configure_logging(log_path, args.loglevel)

    try:
        _require_gemmi()
    except ImportError as exc:
        logger.error("%s", exc)
        return 2

    rows: List[Dict[str, str]] = []
    if local_mode:
        result = process_local_file(
            convert_file=args.convert_file,
            archive_file=args.archive_file,
            output_file=args.output_file,
            write=args.write,
            force=args.force,
        )
        rows.append(result)
        logger.info("%s", result["reason"])
    else:
        entry_file = args.entry_file
        if entry_file is None and args.entry_list is None:
            if os.path.isfile(default_list):
                entry_file = default_list
            else:
                parser.error("Provide --entry_file / --entry_list, or local --convert-file/--archive-file")
        depids = read_entry_ids(entry_file, args.entry_list)
        if args.limit and args.limit > 0:
            depids = depids[: args.limit]
        logger.info("Loaded %s deposition ID(s)", len(depids))
        mmCIF_handling, PathInfo, ConfigInfo, getSiteId = _import_onedep()
        path_info = PathInfo(siteId=getSiteId(), sessionPath=".", verbose=False, log=sys.stderr)
        c_info = ConfigInfo(getSiteId())
        rows = process_archive_entries(
            depids=depids,
            write=args.write,
            force=args.force,
            mmCIF_handling=mmCIF_handling,
            path_info=path_info,
            c_info=c_info,
        )

    write_results_csv(results_path, rows)
    logger.info("Wrote results CSV: %s", os.path.abspath(results_path))
    logger.info("Log file: %s", os.path.abspath(log_path))
    _summarize(rows, write=args.write)
    failed = [row for row in rows if row["status"] == "failed"]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

"""Remap CCD and atom IDs in NMR STR / CS / MR files for PTM entry remediation.

NMR-STAR files are multi-block; Gemmi is used here for that reason (same as
peptide_backbone / atom_renaming). Sequence slots keep one residue: the in-seq
split product or the replace/merge product. Out-of-seq split atoms keep the
same seq id with the new Comp_ID (no new NMR entity).
"""

from __future__ import annotations

import glob
import logging
import os
import re
from ast import literal_eval
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

logger = logging.getLogger(__name__)

AtomMap = Dict[Tuple[str, str], Tuple[str, str]]
SeqMap = Dict[str, str]

COMP_ATOM_PAIRS = (
    ("Comp_ID", "Atom_ID"),
    ("Comp_ID_1", "Atom_ID_1"),
    ("Comp_ID_2", "Atom_ID_2"),
    ("Comp_ID_3", "Atom_ID_3"),
    ("Comp_ID_4", "Atom_ID_4"),
    ("Comp_ID_5", "Atom_ID_5"),
    ("Auth_comp_ID", "Auth_atom_ID"),
    ("Auth_comp_ID_1", "Auth_atom_ID_1"),
    ("Auth_comp_ID_2", "Auth_atom_ID_2"),
    ("Auth_comp_ID_3", "Auth_atom_ID_3"),
    ("Auth_comp_ID_4", "Auth_atom_ID_4"),
    ("Auth_comp_ID_5", "Auth_atom_ID_5"),
    ("label_comp_id", "label_atom_id"),
    ("auth_comp_id", "auth_atom_id"),
    ("Label_comp_ID", "Label_atom_ID"),
    ("pdbx_component_comp_id", "pdbx_component_atom_id"),
)

COMP_ONLY_COLUMNS = (
    "Comp_ID",
    "Comp_ID_1",
    "Comp_ID_2",
    "Comp_ID_3",
    "Comp_ID_4",
    "Comp_ID_5",
    "Auth_comp_ID",
    "Auth_comp_ID_1",
    "Auth_comp_ID_2",
    "Mon_ID",
    "parent_comp_id",
    "pdbx_component_comp_id",
    "label_comp_id",
    "auth_comp_id",
    "Label_comp_ID",
)

SKIP_COLUMN_PREFIXES = ("Original_PDB", "original_pdb")


def _parse_list_cell(value) -> List[str]:
    if value is None:
        return []
    text = str(value).strip()
    if not text or text in ("?", "N", "[]"):
        return []
    try:
        parsed = literal_eval(text)
    except (ValueError, SyntaxError):
        return [text]
    if isinstance(parsed, (list, tuple)):
        return [str(item) for item in parsed]
    return [str(parsed)]


def _filter_recipe(df: pd.DataFrame, pdb_id: str, ccds: Sequence[str], ccd_col: str) -> pd.DataFrame:
    from remediation.utils.fixes.data_handling import filter_df_by_ccds_and_entries

    if df is None or df.empty or not ccds:
        return pd.DataFrame()
    return filter_df_by_ccds_and_entries(df, pdb_id, list(ccds), ccd_col)


def build_maps_for_entry(
    pdb_id: str,
    row: pd.Series,
    handling_data: dict,
    processes: Optional[Sequence[str]] = None,
) -> Tuple[AtomMap, SeqMap]:
    """Atom map (old_comp, old_atom) -> (new_comp, new_atom) and sequence Comp_ID map."""
    processes = set(processes or [])
    atom_map: AtomMap = {}
    seq_map: SeqMap = {}

    want_all = not processes

    if want_all or "replace" in processes:
        ccds = _parse_list_cell(row.get("ccds_to_replace", ""))
        recipes = _filter_recipe(
            handling_data.get("replace_data"), pdb_id, ccds, "ccd_id_to_replace"
        )
        maps = handling_data.get("replace_atom_mappings", pd.DataFrame())
        for _, rec in recipes.iterrows():
            old_ccd = str(rec["ccd_id_to_replace"])
            new_ccd = str(rec["ccd_id_new"])
            seq_map[old_ccd] = new_ccd
            if maps is None or maps.empty:
                continue
            subset = maps[maps["original_ccd_id"] == old_ccd]
            for _, atom in subset.iterrows():
                atom_map[(old_ccd, str(atom["original_atom_id"]))] = (
                    str(atom["new_ccd_id"]),
                    str(atom["new_atom_id"]),
                )

    if want_all or "split" in processes:
        ccds = _parse_list_cell(row.get("ccds_to_split", ""))
        recipes = _filter_recipe(
            handling_data.get("split_data"), pdb_id, ccds, "ccd_id_to_split"
        )
        maps = handling_data.get("split_atom_mappings", pd.DataFrame())
        for _, rec in recipes.iterrows():
            old_ccd = str(rec["ccd_id_to_split"])
            in_seq_1 = str(rec.get("in_seq_1", "Y")) == "Y"
            in_seq_2 = str(rec.get("in_seq_2", "N")) == "Y"
            split_1 = str(rec["ccd_id_split_1"])
            split_2 = str(rec["ccd_id_split_2"])
            seq_map[old_ccd] = split_1 if in_seq_1 else (split_2 if in_seq_2 else split_1)
            if maps is None or maps.empty:
                continue
            subset = maps[maps["merged_ccd_id"] == old_ccd]
            for _, atom in subset.iterrows():
                atom_map[(old_ccd, str(atom["merged_atom_id"]))] = (
                    str(atom["split_ccd_id"]),
                    str(atom["split_atom_id"]),
                )

    if want_all or "merge" in processes:
        ccds = _parse_list_cell(row.get("ccds_to_merge", ""))
        recipes = handling_data.get("merge_data", pd.DataFrame())
        if recipes is not None and not recipes.empty and ccds:
            recipes = recipes[
                recipes["ccd_id_to_merge"].isin(ccds)
                | recipes["ccd_id_to_merge_with"].isin(ccds)
            ]
            maps = handling_data.get("merge_atom_mappings", pd.DataFrame())
            for _, rec in recipes.iterrows():
                merged = str(rec["ccd_id_merged"])
                left = str(rec["ccd_id_to_merge"])
                right = str(rec["ccd_id_to_merge_with"])
                seq_map[left] = merged
                seq_map[right] = merged
                if maps is None or maps.empty:
                    continue
                subset = maps[maps["merged_ccd_id"] == merged]
                for _, atom in subset.iterrows():
                    atom_map[
                        (str(atom["split_ccd_id"]), str(atom["split_atom_id"]))
                    ] = (merged, str(atom["merged_atom_id"]))

    return atom_map, seq_map


def apply_seq_tokens(text: str, seq_map: SeqMap) -> str:
    if not text or not seq_map:
        return text
    out = text
    for old, new in seq_map.items():
        out = out.replace(f"({old})", f"({new})")
        out = out.replace(f"$chem_comp_{old}", f"$chem_comp_{new}")
        out = out.replace(f"chem_comp_{old}", f"chem_comp_{new}")
    return out


def _skip_column(name: str) -> bool:
    return any(name.startswith(prefix) for prefix in SKIP_COLUMN_PREFIXES)


def _actual_column(columns: Sequence[str], wanted: str) -> Optional[str]:
    """Match NMR-STAR Comp_ID and PDBx mon_id / comp_id_1 spellings."""
    wanted_n = wanted.lstrip("_.").lower()
    for col in columns:
        if col.lstrip("_.").lower() == wanted_n:
            return col
    return None


def remap_dataframe(df: pd.DataFrame, atom_map: AtomMap, seq_map: SeqMap) -> bool:
    if df is None or df.empty:
        return False
    changed = False
    columns = [col for col in df.columns if not _skip_column(col)]

    for wanted_comp, wanted_atom in COMP_ATOM_PAIRS:
        comp_col = _actual_column(columns, wanted_comp)
        atom_col = _actual_column(columns, wanted_atom)
        if not comp_col or not atom_col:
            continue
        for idx in df.index:
            old_comp = str(df.at[idx, comp_col])
            old_atom = str(df.at[idx, atom_col])
            mapped = atom_map.get((old_comp, old_atom))
            if mapped:
                new_comp, new_atom = mapped
                if new_comp != old_comp or new_atom != old_atom:
                    df.at[idx, comp_col] = new_comp
                    df.at[idx, atom_col] = new_atom
                    changed = True
            elif old_comp in seq_map and seq_map[old_comp] != old_comp:
                df.at[idx, comp_col] = seq_map[old_comp]
                changed = True

    for wanted_comp in COMP_ONLY_COLUMNS:
        comp_col = _actual_column(columns, wanted_comp)
        if not comp_col:
            continue
        for idx in df.index:
            old_comp = str(df.at[idx, comp_col])
            if old_comp in seq_map and seq_map[old_comp] != old_comp:
                df.at[idx, comp_col] = seq_map[old_comp]
                changed = True

    for col in columns:
        for idx in df.index:
            val = df.at[idx, col]
            if val is None or (isinstance(val, float) and pd.isna(val)):
                continue
            new_val = apply_seq_tokens(str(val), seq_map)
            if new_val != str(val):
                df.at[idx, col] = new_val
                changed = True

    return changed


def remap_gemmi_block(block, atom_map: AtomMap, seq_map: SeqMap) -> bool:
    changed = False
    for item in block:
        if item.pair:
            tag, value = item.pair
            new_val = apply_seq_tokens(value, seq_map)
            if new_val != value:
                block.set_pair(tag, new_val)
                changed = True

    for category_name in list(block.get_mmcif_category_names()):
        table = block.find_mmcif_category(category_name)
        if table is None:
            continue
        from remediation.utils.parse import gemmi_mmcif_category_to_df

        df = gemmi_mmcif_category_to_df(block, category_name)
        if df.empty:
            continue
        if remap_dataframe(df, atom_map, seq_map):
            block.set_mmcif_category(
                category_name, df.to_dict(orient="list"), raw=True
            )
            changed = True
    return changed


def remap_nmr_star_file(input_path: str, output_path: str, atom_map: AtomMap, seq_map: SeqMap) -> bool:
    import gemmi

    doc = gemmi.cif.read(input_path)
    changed = False
    for block in doc:
        if remap_gemmi_block(block, atom_map, seq_map):
            changed = True
    if changed:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        doc.write_file(output_path, gemmi.cif.Style.Aligned)
        try:
            from wwpdb.io.file.mmCIFUtil import mmCIFUtil

            cif_obj = mmCIFUtil(filePath=output_path)
            cif_obj.WriteCif(outputFilePath=output_path)
        except Exception:
            logger.debug("mmCIFUtil reformat skipped for %s", output_path)
    return changed


def _fit_token(old: str, new: str, following_ws: str) -> str:
    """Replace old with new without shifting later columns.

    Shorter names are right-padded. Longer names steal following spaces,
    leaving at least one space if any were present.
    """
    if len(new) == len(old):
        return new + following_ws
    if len(new) < len(old):
        return new + (" " * (len(old) - len(new))) + following_ws
    extra = len(new) - len(old)
    keep = 1 if following_ws else 0
    steal = min(extra, max(0, len(following_ws) - keep))
    return new + following_ws[steal:]


def _sub_pair_keep_width(text: str, left: str, right: str, new_left: str, new_right: str) -> str:
    pattern = re.compile(
        rf"\b{re.escape(left)}\b(?P<mid>\s+)\b{re.escape(right)}\b"
    )

    def repl(match: re.Match) -> str:
        mid = match.group("mid")
        old_span = len(left) + len(mid) + len(right)
        if mid:
            spaces = old_span - len(new_left) - len(new_right)
            if spaces >= 1:
                return new_left + (" " * spaces) + new_right
            return new_left + " " + new_right
        return new_left + new_right

    return pattern.sub(repl, text)


def _sub_token_keep_width(text: str, old: str, new: str) -> str:
    if old == new:
        return text
    pattern = re.compile(rf"\b{re.escape(old)}\b(?P<post> *)")

    def repl(match: re.Match) -> str:
        return _fit_token(old, new, match.group("post"))

    return pattern.sub(repl, text)


def remap_mr_file(input_path: str, output_path: str, atom_map: AtomMap, seq_map: SeqMap) -> bool:
    """Best-effort token replace in free-text MR restraints."""
    with open(input_path, encoding="utf-8", errors="replace", newline="") as handle:
        text = handle.read()
    original = text

    # Atom+CCD pairs first so atom names are not rewritten globally.
    for (old_comp, old_atom), (new_comp, new_atom) in sorted(
        atom_map.items(), key=lambda item: len(item[0][1]), reverse=True
    ):
        if old_atom == new_atom and old_comp == new_comp:
            continue
        text = _sub_pair_keep_width(text, old_atom, old_comp, new_atom, new_comp)
        text = _sub_pair_keep_width(text, old_comp, old_atom, new_comp, new_atom)

    for old_comp, new_comp in seq_map.items():
        if old_comp != new_comp:
            text = _sub_token_keep_width(text, old_comp, new_comp)

    if text == original:
        return False
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    return True


def _copy_latest(file_type: str, dep_id: str) -> Optional[str]:
    from remediation.utils.mmcif import mmcifHandling

    handler = mmcifHandling(depID=dep_id)
    archive_path = handler.get_archive_path()
    globs = {
        "STR": f"{dep_id}_nmr-data-str_P*.cif.V*",
        "CS": f"{dep_id}_cs_P*.cif.V*",
        "MR": f"{dep_id}_mr_P*.mr.V*",
    }
    matches = glob.glob(os.path.join(archive_path, globs[file_type]))
    if not matches:
        handler.remove_working_path()
        return None
    copiers = {
        "STR": handler.copy_latest_str_to_working,
        "CS": handler.copy_latest_cs_to_working,
        "MR": handler.copy_latest_mr_to_working,
    }
    path = copiers[file_type]()
    return path


def run_for_entry(
    dep_id: str,
    pdb_id: str,
    row: pd.Series,
    handling_data: dict,
    output_dir: str,
    processes: Optional[Sequence[str]] = None,
) -> Dict[str, str]:
    """Update STR/CS/MR for one entry. Returns Y/N/NA per file type."""
    atom_map, seq_map = build_maps_for_entry(pdb_id, row, handling_data, processes)
    result = {"str_updated": "N/A", "cs_updated": "N/A", "mr_updated": "N/A"}
    if not atom_map and not seq_map:
        logger.info("%s: no NMR CCD maps for selected processes", dep_id)
        return result

    os.makedirs(output_dir, exist_ok=True)
    str_src = _copy_latest("STR", dep_id)
    if str_src:
        dest = os.path.join(output_dir, f"{dep_id}_STR.cif.NEW")
        updated = remap_nmr_star_file(str_src, dest, atom_map, seq_map)
        result["str_updated"] = "Y" if updated else "N"
        if not updated and os.path.isfile(dest):
            os.remove(dest)
        result["cs_updated"] = "N/A"
        result["mr_updated"] = "N/A"
        logger.info(
            "%s STR present; CS and MR left unchanged. STR updated=%s",
            dep_id,
            result["str_updated"],
        )
        return result

    jobs = (
        ("CS", remap_nmr_star_file, os.path.join(output_dir, f"{dep_id}_CS.cif.NEW")),
        ("MR", remap_mr_file, os.path.join(output_dir, f"{dep_id}_MR.mr.NEW")),
    )
    for file_type, writer, dest in jobs:
        src = _copy_latest(file_type, dep_id)
        if not src:
            result[f"{file_type.lower()}_updated"] = "N/A"
            continue
        updated = writer(src, dest, atom_map, seq_map)
        result[f"{file_type.lower()}_updated"] = "Y" if updated else "N"
        if not updated and os.path.isfile(dest):
            os.remove(dest)
        logger.info("%s %s updated=%s", dep_id, file_type, result[f"{file_type.lower()}_updated"])
    return result


def run_on_local_file(
    input_path: str,
    output_path: str,
    pdb_id: str,
    row: pd.Series,
    handling_data: dict,
    processes: Optional[Sequence[str]] = None,
    file_type: str = "STR",
) -> bool:
    atom_map, seq_map = build_maps_for_entry(pdb_id, row, handling_data, processes)
    if file_type == "MR":
        return remap_mr_file(input_path, output_path, atom_map, seq_map)
    return remap_nmr_star_file(input_path, output_path, atom_map, seq_map)

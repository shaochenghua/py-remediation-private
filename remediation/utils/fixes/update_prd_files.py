"""Update PRD and PRDCC dictionary files for PTM CCD identity changes.

Nothing in the entry mmCIF is a PRD file. PRDCC remaps
pdbx_component_comp_id / pdbx_component_atom_id (not the unique PRDCC atom_id).
"""

from __future__ import annotations

import logging
import os
from ast import literal_eval
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

from remediation.utils.fixes.update_nmr_files import (
    AtomMap,
    SeqMap,
    build_maps_for_entry,
    remap_dataframe,
)

logger = logging.getLogger(__name__)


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


def prdcc_filename(prd_id: str) -> str:
    return f"PRDCC_{prd_id[4:]}.cif"


def inventory_rows_for_prd(
    prd_id: str,
    inventory: pd.DataFrame,
    entry_ids: Optional[Sequence[str]] = None,
) -> pd.DataFrame:
    """Inventory rows used to build split/merge/replace maps for one PRD."""
    prd_id_u = str(prd_id).strip().upper()
    if entry_ids:
        wanted = {str(item).strip().upper() for item in entry_ids if str(item).strip()}
        return inventory[
            inventory["entry_id"].astype(str).str.upper().isin(wanted)
        ].copy()

    def _has_prd(cell) -> bool:
        return prd_id_u in [item.upper() for item in _parse_list_cell(cell)]

    if "prds_likely_affected" not in inventory.columns:
        return inventory.iloc[0:0].copy()
    return inventory[inventory["prds_likely_affected"].map(_has_prd)].copy()


def build_maps_for_prd(
    prd_id: str,
    inventory: pd.DataFrame,
    handling_data: dict,
    processes: Optional[Sequence[str]] = None,
    entry_ids: Optional[Sequence[str]] = None,
) -> Tuple[AtomMap, SeqMap]:
    """Union CCD identity maps from all inventory entries that use this PRD."""
    processes = processes or ("split", "merge", "replace")
    rows = inventory_rows_for_prd(prd_id, inventory, entry_ids=entry_ids)
    atom_map: AtomMap = {}
    seq_map: SeqMap = {}
    if rows.empty:
        logger.warning("No inventory rows to build maps for %s", prd_id)
        return atom_map, seq_map
    rows = rows.drop_duplicates(subset=["entry_id"])
    for _, row in rows.iterrows():
        entry_atom, entry_seq = build_maps_for_entry(
            str(row["entry_id"]), row, handling_data, processes
        )
        atom_map.update(entry_atom)
        seq_map.update(entry_seq)
    return atom_map, seq_map


def add_prd_audit_row(prd_obj, date, site, annotator, details, action_type="Other modification"):
    prd_id = prd_obj.get_cat_item_value("pdbx_reference_molecule", "prd_id", row=0)
    audit_dict = {
        "items": [
            "prd_id",
            "date",
            "processing_site",
            "action_type",
            "annotator",
            "details",
        ],
        "values": [[prd_id, date, site, action_type, annotator, details]],
    }
    prd_obj.add_data_to_category({"pdbx_prd_audit": audit_dict})


def add_prdcc_audit_row(
    prdcc_obj, date, site, annotator, details, action_type="Other modification"
):
    comp_id = prdcc_obj.get_cat_item_value("chem_comp", "id", row=0)
    audit_dict = {
        "items": [
            "comp_id",
            "action_type",
            "date",
            "processing_site",
            "annotator",
            "details",
        ],
        "values": [[comp_id, action_type, date, site, annotator, details]],
    }
    prdcc_obj.add_data_to_category({"pdbx_chem_comp_audit": audit_dict})
    try:
        prdcc_obj.update_cat_item_value("chem_comp", "pdbx_modified_date", date, row=0)
    except Exception:
        pass


def _cif_token(value) -> str:
    """Quote mmCIF values that contain whitespace (required in loops)."""
    if value is None:
        return "?"
    text = str(value)
    if not text:
        return "."
    if text[0] in "\"'" and len(text) >= 2 and text[-1] == text[0]:
        return text
    if any(ch.isspace() for ch in text) or text[0] in "_[;$":
        if '"' not in text:
            return f'"{text}"'
        return f"'{text}'"
    return text


def _append_gemmi_audit_loop(
    cif_path: str,
    category: str,
    id_item: str,
    id_value: str,
    annotator: str,
    processing_site: str,
    details: str,
    action_type: str,
    extra_pair: Optional[tuple] = None,
) -> None:
    import gemmi
    from remediation.utils.parse import gemmi_mmcif_category_to_df

    doc = gemmi.cif.read(cif_path)
    block = doc[0]
    date = datetime.today().strftime("%Y-%m-%d")
    cat_name = None
    needle = category.rstrip(".").lower()
    for name in block.get_mmcif_category_names():
        if name.rstrip(".").lower().endswith(needle):
            cat_name = name
            break
    values = {
        id_item: id_value,
        "date": date,
        "processing_site": processing_site,
        "action_type": action_type,
        "annotator": annotator,
        "details": details,
        "comp_id": id_value if id_item == "comp_id" else None,
        "prd_id": id_value if id_item == "prd_id" else None,
    }
    values = {key: _cif_token(val) for key, val in values.items() if val is not None}
    if cat_name:
        df = gemmi_mmcif_category_to_df(block, cat_name)
        row = {col: "?" for col in df.columns}
        lookup = {col.lstrip("_.").lower(): col for col in df.columns}
        for key, val in values.items():
            if key in lookup:
                row[lookup[key]] = val
        df.loc[len(df)] = row
        block.set_mmcif_category(cat_name, df.to_dict(orient="list"), raw=True)
    else:
        columns = [id_item, "date", "processing_site", "action_type", "annotator", "details"]
        if id_item == "comp_id":
            columns = [
                "comp_id",
                "action_type",
                "date",
                "processing_site",
                "annotator",
                "details",
            ]
        block.set_mmcif_category(
            f"_{category.rstrip('.')}.",
            {col: [values.get(col, "?")] for col in columns},
            raw=True,
        )
    if extra_pair:
        tag, _ = extra_pair
        if block.find_value(tag) is not None:
            block.set_pair(tag, date)
    doc.write_file(cif_path, gemmi.cif.Style.Aligned)


def add_prd_audit_gemmi(
    cif_path: str,
    annotator: str,
    processing_site: str,
    details: str,
    action_type: str = "Other modification",
) -> None:
    import gemmi

    doc = gemmi.cif.read(cif_path)
    prd_id = doc[0].find_value("_pdbx_reference_molecule.prd_id") or os.path.splitext(
        os.path.basename(cif_path)
    )[0]
    _append_gemmi_audit_loop(
        cif_path,
        "pdbx_prd_audit",
        "prd_id",
        prd_id,
        annotator,
        processing_site,
        details,
        action_type,
    )


def add_prdcc_audit_gemmi(
    cif_path: str,
    annotator: str,
    processing_site: str,
    details: str,
    action_type: str = "Other modification",
) -> None:
    import gemmi

    doc = gemmi.cif.read(cif_path)
    comp_id = doc[0].find_value("_chem_comp.id") or os.path.splitext(
        os.path.basename(cif_path)
    )[0]
    _append_gemmi_audit_loop(
        cif_path,
        "pdbx_chem_comp_audit",
        "comp_id",
        comp_id,
        annotator,
        processing_site,
        details,
        action_type,
        extra_pair=("_chem_comp.pdbx_modified_date", None),
    )


def remap_prd_object(prd_obj, atom_map: AtomMap, seq_map: SeqMap, file_type: str = "PRD") -> bool:
    from remediation.utils.parse import mmcif_category_to_df, replace_mmcif_category_with_df

    changed = False
    categories = []
    if getattr(prd_obj, "mmcif_data", None) is not None:
        try:
            categories = list(prd_obj.mmcif_data.getObjNameList())
        except Exception:
            categories = []
    if not categories:
        if file_type == "PRDCC":
            categories = ["chem_comp_atom", "chem_comp"]
        else:
            categories = [
                "pdbx_reference_entity_poly_link",
                "pdbx_reference_entity_poly_seq",
                "pdbx_reference_entity_poly",
                "pdbx_reference_entity_sequence",
            ]

    for category in categories:
        try:
            df = mmcif_category_to_df(prd_obj, category)
        except Exception:
            continue
        if df is None or df.empty:
            continue
        rename = {}
        for col in list(df.columns):
            lower = col.lower()
            if lower == "mon_id":
                rename[col] = "Mon_ID"
            elif lower == "comp_id":
                rename[col] = "Comp_ID"
            elif lower == "comp_id_1":
                rename[col] = "Comp_ID_1"
            elif lower == "comp_id_2":
                rename[col] = "Comp_ID_2"
            elif lower == "atom_id_1":
                rename[col] = "Atom_ID_1"
            elif lower == "atom_id_2":
                rename[col] = "Atom_ID_2"
        if rename:
            df = df.rename(columns=rename)
        inverse = {new: old for old, new in rename.items()}
        if remap_dataframe(df, atom_map, seq_map):
            if inverse:
                df = df.rename(columns=inverse)
            replace_mmcif_category_with_df(prd_obj, category, df)
            changed = True
    return changed


def run_on_local_file(
    input_path: str,
    output_path: str,
    pdb_id: str = "",
    row: Optional[pd.Series] = None,
    handling_data: Optional[dict] = None,
    annotator: str = "DH",
    processing_site: str = "PDBE",
    details: str = "PTM remediation",
    processes: Optional[Sequence[str]] = None,
    file_type: str = "PRD",
    atom_map: Optional[AtomMap] = None,
    seq_map: Optional[SeqMap] = None,
) -> bool:
    file_type = file_type.upper()
    if atom_map is None or seq_map is None:
        if row is None or handling_data is None:
            raise ValueError("PRD remap needs maps, or pdb_id/row/handling_data")
        atom_map, seq_map = build_maps_for_entry(pdb_id, row, handling_data, processes)
    if not atom_map and not seq_map:
        logger.info("No PRD CCD maps for %s", pdb_id or input_path)
        return False

    os.makedirs(os.path.dirname(os.path.abspath(output_path)) or ".", exist_ok=True)
    try:
        from remediation.utils.mmcif import mmcifHandling

        prd_obj = mmcifHandling.read_cif(input_path)
        prd_obj.set_output_mmcif(output_path)
        changed = remap_prd_object(prd_obj, atom_map, seq_map, file_type=file_type)
        if changed:
            date = datetime.today().strftime("%Y-%m-%d")
            if file_type == "PRDCC":
                add_prdcc_audit_row(
                    prd_obj, date, processing_site, annotator, details
                )
            else:
                add_prd_audit_row(
                    prd_obj, date, processing_site, annotator, details
                )
            prd_obj.write_mmcif()
        return changed
    except Exception as exc:
        logger.info("%s OneDep parser unavailable (%s); using Gemmi", file_type, exc)
        from remediation.utils.fixes.update_nmr_files import remap_nmr_star_file

        changed = remap_nmr_star_file(input_path, output_path, atom_map, seq_map)
        if changed:
            if file_type == "PRDCC":
                add_prdcc_audit_gemmi(
                    output_path,
                    annotator=annotator,
                    processing_site=processing_site,
                    details=details,
                )
            else:
                add_prd_audit_gemmi(
                    output_path,
                    annotator=annotator,
                    processing_site=processing_site,
                    details=details,
                )
        return changed


def run_for_prd(
    prd_id: str,
    output_dir: str,
    atom_map: AtomMap,
    seq_map: SeqMap,
    annotator: str = "DH",
    processing_site: str = "PDBE",
    details: str = "PTM remediation",
    input_path: Optional[str] = None,
    input_prdcc_path: Optional[str] = None,
) -> Dict[str, str]:
    """Update PRD and PRDCC. Returns prd_updated / prdcc_updated as Y/N/NA."""
    from remediation.utils.ligand import get_prd_path, get_prdcc_path
    from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

    os.makedirs(output_dir, exist_ok=True)
    result = {"prd_updated": "N/A", "prdcc_updated": "N/A"}
    cICommon = ConfigInfoAppCommon() if input_path is None or input_prdcc_path is None else None

    if input_path is None:
        input_path = get_prd_path(prd_id, cICommon)
    dest = os.path.join(output_dir, f"{prd_id}.cif")
    if not os.path.isfile(input_path):
        logger.warning("PRD file not found: %s", input_path)
        result["prd_updated"] = "N/A"
    else:
        updated = run_on_local_file(
            input_path,
            dest,
            annotator=annotator,
            processing_site=processing_site,
            details=details,
            file_type="PRD",
            atom_map=atom_map,
            seq_map=seq_map,
        )
        result["prd_updated"] = "Y" if updated else "N"

    if input_prdcc_path is None:
        input_prdcc_path = get_prdcc_path(prd_id, cICommon)
    dest_cc = os.path.join(output_dir, prdcc_filename(prd_id))
    if not os.path.isfile(input_prdcc_path):
        logger.warning("PRDCC file not found: %s", input_prdcc_path)
        result["prdcc_updated"] = "N/A"
    else:
        updated = run_on_local_file(
            input_prdcc_path,
            dest_cc,
            annotator=annotator,
            processing_site=processing_site,
            details=details,
            file_type="PRDCC",
            atom_map=atom_map,
            seq_map=seq_map,
        )
        result["prdcc_updated"] = "Y" if updated else "N"
    return result

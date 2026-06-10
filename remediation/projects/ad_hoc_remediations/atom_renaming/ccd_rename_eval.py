"""CCD atom rename evaluation and gemmi-only update helpers.

This module has no OneDep/wwpdb dependencies so it can be used in local tests.
"""

from datetime import datetime

import pandas as pd

STATUS_WILL_RENAME = "will_rename"
STATUS_WILL_UPDATE_ALT = "will_update_alt"
STATUS_ALREADY_CORRECT = "already_correct"
STATUS_ALREADY_APPLIED = "already_applied"
STATUS_NO_CHANGE = "no_change"
STATUS_CONFLICT = "conflict"

CCD_UPDATED = "updated"
CCD_SKIPPED_CONFLICT = "skipped_conflict"
CCD_SKIPPED_COMPLETE = "skipped_already_complete"
CCD_SKIPPED_NO_MAPPING = "skipped_no_mapping"


def gemmi_mmcif_category_to_df(gemmi_obj, category_name):
    category_name_len = len(category_name)
    cols = list(gemmi_obj.find_mmcif_category(category_name).tags)
    cols = [col[category_name_len:] for col in cols]
    rows = [list(row) for row in gemmi_obj.find_mmcif_category(category_name)]
    return pd.DataFrame(rows, columns=cols)


def _strip_cif_quotes(value):
    if pd.isna(value):
        return value
    text = str(value)
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        return text[1:-1]
    return text


def _normalise_atom_id_columns(df, columns):
    for column in columns:
        if column in df.columns:
            df[column] = df[column].map(_strip_cif_quotes)
    return df


def get_chem_comp_atom_df(gemmi_obj):
    chem_comp_atom_df = gemmi_mmcif_category_to_df(gemmi_obj, "_chem_comp_atom.")
    return _normalise_atom_id_columns(chem_comp_atom_df, ["atom_id", "alt_atom_id"])


def normalise_mapping_df(ccd_df):
    ccd_ann = ccd_df[["atom_id", "new_atom_id", "new_alt_atom_id"]].copy()
    return _normalise_atom_id_columns(
        ccd_ann, ["atom_id", "new_atom_id", "new_alt_atom_id"]
    )


def _alt_would_conflict(
    chem_comp_atom_df, atom_id, new_alt_atom_id, atoms_being_renamed
):
    if pd.isna(new_alt_atom_id):
        return False, None

    atom_rows = chem_comp_atom_df[chem_comp_atom_df["atom_id"] == atom_id]
    if len(atom_rows) == 0:
        return False, None

    current_alt = atom_rows["alt_atom_id"].iloc[0]
    if str(new_alt_atom_id) == str(current_alt):
        return False, None

    other_rows = chem_comp_atom_df[chem_comp_atom_df["atom_id"] != atom_id]
    other_rows = other_rows[~other_rows["atom_id"].isin(atoms_being_renamed)]
    other_alt_values = other_rows["alt_atom_id"].astype(str)

    if str(new_alt_atom_id) in other_alt_values.values:
        return (
            True,
            f"new_alt_atom_id '{new_alt_atom_id}' already exists as alt_atom_id "
            f"on another atom",
        )

    return False, None


def build_effective_mapping(ccd_ann, atom_ids):
    """Map annotation rows onto atoms present in the CCD file."""

    effective_rows = []
    for _, row in ccd_ann.iterrows():
        atom_id = row["atom_id"]
        new_atom_id = row["new_atom_id"]
        if atom_id in atom_ids:
            effective_rows.append(
                {
                    "match_atom_id": atom_id,
                    "source_atom_id": atom_id,
                    "new_atom_id": new_atom_id,
                    "new_alt_atom_id": row["new_alt_atom_id"],
                }
            )
        elif new_atom_id in atom_ids:
            effective_rows.append(
                {
                    "match_atom_id": new_atom_id,
                    "source_atom_id": atom_id,
                    "new_atom_id": new_atom_id,
                    "new_alt_atom_id": row["new_alt_atom_id"],
                }
            )
    return pd.DataFrame(effective_rows)


def simulate_atom_table_after_renames(chem_comp_atom_df, ccd_ann):
    """Return atom table after applying all applicable mapping rows."""

    atom_ids = set(chem_comp_atom_df["atom_id"])
    effective = build_effective_mapping(ccd_ann, atom_ids)
    if len(effective) == 0:
        return chem_comp_atom_df.copy()

    sim_df = chem_comp_atom_df.merge(
        effective,
        left_on="atom_id",
        right_on="match_atom_id",
        how="left",
    )
    rename_mask = sim_df["new_atom_id"].notna() & (
        sim_df["atom_id"] != sim_df["new_atom_id"]
    )
    sim_df.loc[rename_mask, "atom_id"] = sim_df.loc[rename_mask, "new_atom_id"]
    sim_df.loc[rename_mask, "alt_atom_id"] = sim_df.loc[rename_mask, "new_alt_atom_id"]

    alt_only_mask = sim_df["new_atom_id"].notna() & ~rename_mask
    sim_df.loc[alt_only_mask, "alt_atom_id"] = sim_df.loc[
        alt_only_mask, "new_alt_atom_id"
    ]
    return sim_df[chem_comp_atom_df.columns]


def evaluate_ccd_renames(gemmi_obj, ccd_df, comp_id):
    """Evaluate whether mapping rows can be applied to a CCD.

    Returns a plan dict with per-atom status, blocking reasons, and whether the
    CCD file should be updated. A CCD is only updated when at least one change is
    required and no blocking conflicts remain.
    """

    chem_comp_atom_df = get_chem_comp_atom_df(gemmi_obj)
    atom_ids = set(chem_comp_atom_df["atom_id"])
    ccd_ann = normalise_mapping_df(ccd_df)

    atoms_being_renamed = set(
        ccd_ann.loc[ccd_ann["atom_id"] != ccd_ann["new_atom_id"], "atom_id"]
    )

    atom_rows = []
    blocking_reasons = []

    for _, ann_row in ccd_ann.iterrows():
        atom_id = ann_row["atom_id"]
        new_atom_id = ann_row["new_atom_id"]
        new_alt_atom_id = ann_row["new_alt_atom_id"]

        record = {
            "comp_id": comp_id,
            "atom_id": atom_id,
            "new_atom_id": new_atom_id,
            "new_alt_atom_id": new_alt_atom_id,
            "status": None,
            "reason": None,
        }

        if atom_id == new_atom_id:
            if atom_id not in atom_ids:
                record["status"] = STATUS_CONFLICT
                record["reason"] = (
                    f"atom_id '{atom_id}' not found in _chem_comp_atom"
                )
                blocking_reasons.append(record["reason"])
            else:
                current = chem_comp_atom_df.loc[
                    chem_comp_atom_df["atom_id"] == atom_id
                ].iloc[0]
                alt_conflict, alt_reason = _alt_would_conflict(
                    chem_comp_atom_df,
                    atom_id,
                    new_alt_atom_id,
                    atoms_being_renamed,
                )
                if alt_conflict:
                    record["status"] = STATUS_CONFLICT
                    record["reason"] = alt_reason
                    blocking_reasons.append(
                        f"{comp_id}: atom_id '{atom_id}': {alt_reason}"
                    )
                elif str(current["alt_atom_id"]) == str(new_alt_atom_id):
                    record["status"] = STATUS_NO_CHANGE
                    record["reason"] = (
                        "atom_id unchanged in mapping; alt_atom_id already correct"
                    )
                else:
                    record["status"] = STATUS_WILL_UPDATE_ALT
                    record["reason"] = (
                        f"atom_id unchanged; alt_atom_id will change from "
                        f"'{current['alt_atom_id']}' to '{new_alt_atom_id}'"
                    )
            atom_rows.append(record)
            continue

        if atom_id not in atom_ids:
            if new_atom_id in atom_ids:
                current = chem_comp_atom_df.loc[
                    chem_comp_atom_df["atom_id"] == new_atom_id
                ].iloc[0]
                alt_conflict, alt_reason = _alt_would_conflict(
                    chem_comp_atom_df,
                    new_atom_id,
                    new_alt_atom_id,
                    atoms_being_renamed,
                )
                if alt_conflict:
                    record["status"] = STATUS_CONFLICT
                    record["reason"] = (
                        f"source atom_id '{atom_id}' absent and target '{new_atom_id}' "
                        f"present, but {alt_reason}"
                    )
                    blocking_reasons.append(
                        f"{comp_id}: atom_id '{atom_id}': {record['reason']}"
                    )
                elif str(current["alt_atom_id"]) == str(new_alt_atom_id):
                    record["status"] = STATUS_ALREADY_APPLIED
                    record["reason"] = (
                        f"source atom_id '{atom_id}' absent; target atom_id "
                        f"'{new_atom_id}' already present with correct alt_atom_id "
                        f"(likely manual update)"
                    )
                else:
                    record["status"] = STATUS_WILL_UPDATE_ALT
                    record["reason"] = (
                        f"source atom_id '{atom_id}' absent; target atom_id "
                        f"'{new_atom_id}' already present; alt_atom_id will be updated "
                        f"from '{current['alt_atom_id']}' to '{new_alt_atom_id}'"
                    )
            else:
                record["status"] = STATUS_CONFLICT
                record["reason"] = (
                    f"source atom_id '{atom_id}' not found and target atom_id "
                    f"'{new_atom_id}' not present in CCD"
                )
                blocking_reasons.append(
                    f"{comp_id}: atom_id '{atom_id}': {record['reason']}"
                )
            atom_rows.append(record)
            continue

        current = chem_comp_atom_df.loc[chem_comp_atom_df["atom_id"] == atom_id].iloc[
            0
        ]
        if str(current["atom_id"]) == str(new_atom_id) and str(
            current["alt_atom_id"]
        ) == str(new_alt_atom_id):
            record["status"] = STATUS_ALREADY_CORRECT
            record["reason"] = "atom_id and alt_atom_id already match mapping"
        elif str(current["atom_id"]) == str(new_atom_id):
            alt_conflict, alt_reason = _alt_would_conflict(
                chem_comp_atom_df,
                atom_id,
                new_alt_atom_id,
                atoms_being_renamed,
            )
            if alt_conflict:
                record["status"] = STATUS_CONFLICT
                record["reason"] = alt_reason
                blocking_reasons.append(
                    f"{comp_id}: atom_id '{atom_id}': {alt_reason}"
                )
            else:
                record["status"] = STATUS_WILL_UPDATE_ALT
                record["reason"] = (
                    f"atom_id '{new_atom_id}' already present; alt_atom_id will "
                    f"change from '{current['alt_atom_id']}' to '{new_alt_atom_id}'"
                )
        else:
            alt_conflict, alt_reason = _alt_would_conflict(
                chem_comp_atom_df,
                atom_id,
                new_alt_atom_id,
                atoms_being_renamed,
            )
            if alt_conflict:
                record["status"] = STATUS_CONFLICT
                record["reason"] = alt_reason
                blocking_reasons.append(
                    f"{comp_id}: atom_id '{atom_id}': {alt_reason}"
                )
            else:
                record["status"] = STATUS_WILL_RENAME
                record["reason"] = (
                    f"atom_id will change from '{atom_id}' to '{new_atom_id}'"
                )

        atom_rows.append(record)

    sim_df = simulate_atom_table_after_renames(chem_comp_atom_df, ccd_ann)
    duplicated = sim_df[sim_df["atom_id"].duplicated(keep=False)]
    if len(duplicated) > 0:
        dupe_ids = sorted(duplicated["atom_id"].unique().tolist())
        reason = (
            f"simulated renames would create duplicate atom_id value(s): "
            f"{', '.join(dupe_ids)}"
        )
        blocking_reasons.append(f"{comp_id}: {reason}")
        for record in atom_rows:
            if (
                record["status"] == STATUS_WILL_RENAME
                and record["new_atom_id"] in dupe_ids
            ):
                record["status"] = STATUS_CONFLICT
                record["reason"] = reason

    needs_change = any(
        record["status"] in (STATUS_WILL_RENAME, STATUS_WILL_UPDATE_ALT)
        for record in atom_rows
    )
    has_conflict = any(record["status"] == STATUS_CONFLICT for record in atom_rows)

    can_update = needs_change and not has_conflict
    skip_complete = not needs_change and not has_conflict

    return {
        "comp_id": comp_id,
        "can_update": can_update,
        "skip_complete": skip_complete,
        "atom_rows": atom_rows,
        "blocking_reasons": blocking_reasons,
    }


def summarise_plan(plan):
    atom_rows = plan["atom_rows"]
    return {
        "comp_id": plan["comp_id"],
        "will_rename": sum(1 for r in atom_rows if r["status"] == STATUS_WILL_RENAME),
        "will_update_alt": sum(
            1 for r in atom_rows if r["status"] == STATUS_WILL_UPDATE_ALT
        ),
        "already_applied": sum(
            1 for r in atom_rows if r["status"] == STATUS_ALREADY_APPLIED
        ),
        "already_correct": sum(
            1 for r in atom_rows if r["status"] == STATUS_ALREADY_CORRECT
        ),
        "no_change": sum(1 for r in atom_rows if r["status"] == STATUS_NO_CHANGE),
        "conflicts": sum(1 for r in atom_rows if r["status"] == STATUS_CONFLICT),
    }


def update_chem_comp_atom(gemmi_obj, new_ccd_data_df):
    """Updates chem_comp_atom atom_id and alt_atom_id from annotation data."""

    chem_comp_atom_df = get_chem_comp_atom_df(gemmi_obj)
    chem_comp_atom_cols = list(chem_comp_atom_df.columns)
    ccd_ann = normalise_mapping_df(new_ccd_data_df)
    atom_ids = set(chem_comp_atom_df["atom_id"])
    effective = build_effective_mapping(ccd_ann, atom_ids)

    chem_comp_atom_df = chem_comp_atom_df.merge(
        effective,
        left_on="atom_id",
        right_on="match_atom_id",
        how="left",
    )

    rename_mask = chem_comp_atom_df["new_atom_id"].notna() & (
        chem_comp_atom_df["atom_id"] != chem_comp_atom_df["new_atom_id"]
    )
    chem_comp_atom_df.loc[rename_mask, "atom_id"] = chem_comp_atom_df.loc[
        rename_mask, "new_atom_id"
    ]
    chem_comp_atom_df.loc[rename_mask, "alt_atom_id"] = chem_comp_atom_df.loc[
        rename_mask, "new_alt_atom_id"
    ]

    alt_only_mask = chem_comp_atom_df["new_atom_id"].notna() & ~rename_mask
    chem_comp_atom_df.loc[alt_only_mask, "alt_atom_id"] = chem_comp_atom_df.loc[
        alt_only_mask, "new_alt_atom_id"
    ]

    chem_comp_atom_df = chem_comp_atom_df[chem_comp_atom_cols]

    loop = gemmi_obj.find_loop("_chem_comp_atom.comp_id").get_loop()
    gemmi_obj.init_mmcif_loop("_chem_comp_atom", chem_comp_atom_cols)
    loop.set_all_values(chem_comp_atom_df.to_numpy().transpose())


def update_chem_comp_bond(gemmi_obj, new_ccd_data_df):
    """Updates chem_comp_bond atom_id_1 and atom_id_2 for renamed atoms."""

    rename_df = new_ccd_data_df[
        new_ccd_data_df["atom_id"] != new_ccd_data_df["new_atom_id"]
    ]
    if len(rename_df) == 0:
        return

    chem_comp_bond_df = gemmi_mmcif_category_to_df(gemmi_obj, "_chem_comp_bond.")
    chem_comp_bond_cols = list(chem_comp_bond_df.columns)
    chem_comp_bond_df = _normalise_atom_id_columns(
        chem_comp_bond_df, ["atom_id_1", "atom_id_2"]
    )

    rename_df = _normalise_atom_id_columns(
        rename_df.copy(), ["atom_id", "new_atom_id"]
    )
    atom_map_dict = pd.Series(
        rename_df.new_atom_id.values, index=rename_df.atom_id
    ).to_dict()

    chem_comp_bond_df.replace({"atom_id_1": atom_map_dict}, inplace=True)
    chem_comp_bond_df.replace({"atom_id_2": atom_map_dict}, inplace=True)

    loop = gemmi_obj.find_loop("_chem_comp_bond.comp_id").get_loop()
    gemmi_obj.init_mmcif_loop("_chem_comp_bond", chem_comp_bond_cols)
    loop.set_all_values(chem_comp_bond_df.to_numpy().transpose())


def update_modified_date(gemmi_obj):
    date = str(datetime.today().strftime("%Y-%m-%d"))
    gemmi_obj.set_pair("_chem_comp.pdbx_modified_date", date)


def update_chem_comp_audit(gemmi_obj, site, action_type, annotator, details):
    chem_comp_audit_df = gemmi_mmcif_category_to_df(gemmi_obj, "_pdbx_chem_comp_audit.")
    chem_comp_audit_cols = list(chem_comp_audit_df.columns)

    comp_id = gemmi_obj.find_value("_chem_comp.id")
    date = str(datetime.today().strftime("%Y-%m-%d"))

    new_row = pd.DataFrame(
        [
            {
                "comp_id": comp_id,
                "action_type": action_type,
                "date": date,
                "processing_site": site,
                "annotator": annotator,
                "details": details,
            }
        ],
        columns=chem_comp_audit_cols,
    )

    chem_comp_audit_df = pd.concat([chem_comp_audit_df, new_row])

    table = gemmi_obj.find_mmcif_category("_pdbx_chem_comp_audit.")
    table_loc = gemmi_obj.get_index("_pdbx_chem_comp_audit.comp_id")
    table.erase()

    gemmi_obj.init_mmcif_loop("_pdbx_chem_comp_audit", chem_comp_audit_cols)
    loop = gemmi_obj.find_loop("_pdbx_chem_comp_audit.comp_id").get_loop()
    loop.set_all_values(chem_comp_audit_df.to_numpy().transpose())

    table_loc_new = gemmi_obj.get_index("_pdbx_chem_comp_audit.comp_id")
    gemmi_obj.move_item(table_loc_new, table_loc)

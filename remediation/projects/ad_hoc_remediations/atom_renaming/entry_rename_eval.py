"""Entry atom rename evaluation and gemmi-only update helpers.

Uses obsolete-atom detection so chained renames (e.g. OP2→OP1→OP3) are only
applied while legacy source names remain, making a second run on an updated
entry a no-op.
"""

import re

import pandas as pd

from ccd_rename_eval import gemmi_mmcif_category_to_df

STATUS_WILL_RENAME = "will_rename"
STATUS_ALREADY_APPLIED = "already_applied"
STATUS_ALREADY_CORRECT = "already_correct"
STATUS_NO_CHANGE = "no_change"
STATUS_NOT_IN_ENTRY = "not_in_entry"
STATUS_CONFLICT = "conflict"

ENTRY_UPDATED = "updated"
ENTRY_SKIPPED_CONFLICT = "skipped_conflict"
ENTRY_SKIPPED_COMPLETE = "skipped_already_complete"
ENTRY_SKIPPED_NO_FILE = "skipped_no_file"


def parse_update_item_list(update_items_list):
    return list(
        item.strip()
        for item in update_items_list.strip("[]").split(",")
        if item.strip()
    )


def build_rename_maps(mapping_df):
    """Return rename dict and obsolete / chain atom id sets for a comp mapping."""

    renames = mapping_df[mapping_df["atom_id"] != mapping_df["new_atom_id"]].copy()
    rename_dict = dict(zip(renames["atom_id"], renames["new_atom_id"]))
    new_atom_ids = set(mapping_df["new_atom_id"].astype(str))
    obsolete_atom_ids = {
        atom_id for atom_id in rename_dict if str(atom_id) not in new_atom_ids
    }
    chain_atom_ids = {
        atom_id for atom_id in rename_dict if str(atom_id) in new_atom_ids
    }
    return rename_dict, obsolete_atom_ids, chain_atom_ids


def build_block_context(gemmi_block, df_categories_to_update):
    """Parse all configured categories once for evaluation and updates."""

    categories = []
    occurrence_counts = {}
    comp_ids = set()

    for _, categories_row in df_categories_to_update.iterrows():
        category_name = categories_row["category"]
        comp_id_item = categories_row["comp_id_item"]
        df_category = gemmi_mmcif_category_to_df(gemmi_block, category_name)
        if comp_id_item not in df_category.columns or len(df_category) == 0:
            continue

        update_item_list = parse_update_item_list(categories_row["update_items_list"])
        update_item_list = list(set(df_category.columns).intersection(update_item_list))
        if len(update_item_list) == 0:
            continue

        categories.append(
            {
                "category_name": category_name,
                "comp_id_item": comp_id_item,
                "update_item_list": update_item_list,
                "df_category": df_category,
            }
        )

        comp_series = df_category[comp_id_item].astype(str)
        comp_ids.update(comp_series.unique().tolist())

        for comp_id, comp_rows in df_category.groupby(comp_series):
            for column in update_item_list:
                for atom_id, count in comp_rows[column].astype(str).value_counts().items():
                    key = (str(comp_id), str(atom_id))
                    occurrence_counts[key] = occurrence_counts.get(key, 0) + int(count)

    return {
        "categories": categories,
        "occurrence_counts": occurrence_counts,
        "comp_ids": comp_ids,
    }


def count_atom_in_context(context, comp_id, atom_id):
    return context["occurrence_counts"].get((str(comp_id), str(atom_id)), 0)


def obsolete_atoms_in_context(context, comp_id, obsolete_atom_ids):
    found = set()
    for atom_id in obsolete_atom_ids:
        if count_atom_in_context(context, comp_id, atom_id) > 0:
            found.add(atom_id)
    return found


def needs_remediation_for_comp_context(context, comp_id, obsolete_atom_ids):
    return len(obsolete_atoms_in_context(context, comp_id, obsolete_atom_ids)) > 0


def evaluate_entry_renames(
    gemmi_block,
    df_categories_to_update,
    mapping_df,
    entry_id,
    file_type,
):
    """Evaluate mapping rows against one gemmi block.

    Returns a plan dict with per-atom rows and whether the file should be updated.
  """

    context = build_block_context(gemmi_block, df_categories_to_update)
    comp_ids_in_entry = context["comp_ids"]
    mapping_df = mapping_df.copy()
    atom_rows = []
    blocking_reasons = []

    for comp_id in mapping_df["comp_id"].unique():
        comp_mapping = mapping_df[mapping_df["comp_id"] == comp_id]
        rename_dict, obsolete_atom_ids, chain_atom_ids = build_rename_maps(comp_mapping)
        comp_present = str(comp_id) in comp_ids_in_entry
        comp_needs_work = comp_present and needs_remediation_for_comp_context(
            context, comp_id, obsolete_atom_ids
        )

        for _, ann_row in comp_mapping.iterrows():
            atom_id = str(ann_row["atom_id"])
            new_atom_id = str(ann_row["new_atom_id"])

            record = {
                "entry_id": entry_id,
                "file_type": file_type,
                "comp_id": comp_id,
                "atom_id": atom_id,
                "new_atom_id": new_atom_id,
                "occurrences_old": 0,
                "occurrences_new": 0,
                "status": None,
                "reason": None,
            }

            if not comp_present:
                record["status"] = STATUS_NOT_IN_ENTRY
                record["reason"] = f"{comp_id} not present in {file_type} categories"
                atom_rows.append(record)
                continue

            occ_old = count_atom_in_context(context, comp_id, atom_id)
            occ_new = count_atom_in_context(context, comp_id, new_atom_id)
            record["occurrences_old"] = occ_old
            record["occurrences_new"] = occ_new

            if atom_id == new_atom_id:
                record["status"] = STATUS_NO_CHANGE
                record["reason"] = "identity mapping row"
                atom_rows.append(record)
                continue

            if occ_old > 0:
                if atom_id in obsolete_atom_ids:
                    record["status"] = STATUS_WILL_RENAME
                    record["reason"] = (
                        f"legacy atom_id '{atom_id}' found {occ_old} time(s); "
                        f"will rename to '{new_atom_id}'"
                    )
                elif comp_needs_work and atom_id in chain_atom_ids:
                    record["status"] = STATUS_WILL_RENAME
                    record["reason"] = (
                        f"chain atom_id '{atom_id}' found {occ_old} time(s) during "
                        f"initial remediation; will rename to '{new_atom_id}'"
                    )
                else:
                    record["status"] = STATUS_ALREADY_CORRECT
                    record["reason"] = (
                        f"atom_id '{atom_id}' present {occ_old} time(s) as expected "
                        f"final name; no rename needed"
                    )
            elif occ_new > 0:
                record["status"] = STATUS_ALREADY_APPLIED
                record["reason"] = (
                    f"source atom_id '{atom_id}' absent; target '{new_atom_id}' "
                    f"present {occ_new} time(s)"
                )
            else:
                if atom_id in obsolete_atom_ids and comp_needs_work:
                    record["status"] = STATUS_CONFLICT
                    record["reason"] = (
                        f"legacy atom_id '{atom_id}' expected during remediation "
                        f"but not found in {file_type}"
                    )
                    blocking_reasons.append(
                        f"{entry_id} {file_type} {comp_id} {atom_id}: {record['reason']}"
                    )
                else:
                    record["status"] = STATUS_ALREADY_CORRECT
                    record["reason"] = (
                        f"atom_id '{atom_id}' and '{new_atom_id}' not present "
                        f"(not applicable in this file)"
                    )

            atom_rows.append(record)

    needs_change = any(record["status"] == STATUS_WILL_RENAME for record in atom_rows)
    has_conflict = any(record["status"] == STATUS_CONFLICT for record in atom_rows)
    can_update = needs_change and not has_conflict
    skip_complete = not needs_change and not has_conflict

    return {
        "entry_id": entry_id,
        "file_type": file_type,
        "can_update": can_update,
        "skip_complete": skip_complete,
        "atom_rows": atom_rows,
        "blocking_reasons": blocking_reasons,
    }


def merge_entry_plans(plans):
    """Merge per-block plans for a multi-block CIF file."""

    if len(plans) == 0:
        return {
            "entry_id": None,
            "file_type": None,
            "can_update": False,
            "skip_complete": True,
            "atom_rows": [],
            "blocking_reasons": [],
        }

    atom_rows = []
    blocking_reasons = []
    for plan in plans:
        atom_rows.extend(plan["atom_rows"])
        blocking_reasons.extend(plan["blocking_reasons"])

    needs_change = any(record["status"] == STATUS_WILL_RENAME for record in atom_rows)
    has_conflict = any(record["status"] == STATUS_CONFLICT for record in atom_rows)

    return {
        "entry_id": plans[0]["entry_id"],
        "file_type": plans[0]["file_type"],
        "can_update": needs_change and not has_conflict,
        "skip_complete": not needs_change and not has_conflict,
        "atom_rows": atom_rows,
        "blocking_reasons": blocking_reasons,
    }


def summarise_entry_plan(plan):
    atom_rows = plan["atom_rows"]
    return {
        "entry_id": plan["entry_id"],
        "file_type": plan["file_type"],
        "will_rename": sum(1 for r in atom_rows if r["status"] == STATUS_WILL_RENAME),
        "already_applied": sum(
            1 for r in atom_rows if r["status"] == STATUS_ALREADY_APPLIED
        ),
        "already_correct": sum(
            1 for r in atom_rows if r["status"] == STATUS_ALREADY_CORRECT
        ),
        "no_change": sum(1 for r in atom_rows if r["status"] == STATUS_NO_CHANGE),
        "not_in_entry": sum(1 for r in atom_rows if r["status"] == STATUS_NOT_IN_ENTRY),
        "conflicts": sum(1 for r in atom_rows if r["status"] == STATUS_CONFLICT),
    }


def apply_entry_renames(gemmi_block, df_categories_to_update, mapping_df):
    """Apply simultaneous per-column renames for comps that still need remediation."""

    context = build_block_context(gemmi_block, df_categories_to_update)
    changed = False

    for comp_id in mapping_df["comp_id"].unique():
        comp_mapping = mapping_df[mapping_df["comp_id"] == comp_id]
        rename_dict, obsolete_atom_ids, _chain_atom_ids = build_rename_maps(comp_mapping)

        if not needs_remediation_for_comp_context(
            context, comp_id, obsolete_atom_ids
        ):
            continue

        for category in context["categories"]:
            df_category = category["df_category"]
            comp_id_item = category["comp_id_item"]
            update_item_list = category["update_item_list"]
            comp_mask = df_category[comp_id_item].astype(str) == str(comp_id)
            if not comp_mask.any():
                continue

            category_changed = False
            for column in update_item_list:
                before = df_category.loc[comp_mask, column].astype(str).tolist()
                df_category.loc[comp_mask, column] = (
                    df_category.loc[comp_mask, column]
                    .astype(str)
                    .replace(rename_dict)
                )
                after = df_category.loc[comp_mask, column].astype(str).tolist()
                if before != after:
                    category_changed = True

            if category_changed:
                gemmi_block.set_mmcif_category(
                    category["category_name"],
                    df_category.to_dict(orient="list"),
                    raw=True,
                )
                changed = True

    return changed


def evaluate_mr_renames(file_text, mapping_df, entry_id):
    """Evaluate atom rename rows against MR file text."""

    atom_rows = []
    blocking_reasons = []

    for comp_id in mapping_df["comp_id"].unique():
        comp_mapping = mapping_df[mapping_df["comp_id"] == comp_id]
        rename_dict, obsolete_atom_ids, chain_atom_ids = build_rename_maps(comp_mapping)

        obsolete_found = set()
        for atom_id in obsolete_atom_ids:
            pattern = r"((?<=\s){}\b)(?=\s+{})".format(re.escape(atom_id), comp_id)
            if re.search(pattern, file_text):
                obsolete_found.add(atom_id)

        comp_needs_work = len(obsolete_found) > 0

        for _, ann_row in comp_mapping.iterrows():
            atom_id = str(ann_row["atom_id"])
            new_atom_id = str(ann_row["new_atom_id"])
            pattern_old = r"((?<=\s){}\b)(?=\s+{})".format(
                re.escape(atom_id), comp_id
            )
            pattern_new = r"((?<=\s){}\b)(?=\s+{})".format(
                re.escape(new_atom_id), comp_id
            )
            occ_old = len(re.findall(pattern_old, file_text))
            occ_new = len(re.findall(pattern_new, file_text))

            record = {
                "entry_id": entry_id,
                "file_type": "MR",
                "comp_id": comp_id,
                "atom_id": atom_id,
                "new_atom_id": new_atom_id,
                "occurrences_old": occ_old,
                "occurrences_new": occ_new,
                "status": None,
                "reason": None,
            }

            if atom_id == new_atom_id:
                record["status"] = STATUS_NO_CHANGE
                record["reason"] = "identity mapping row"
            elif occ_old > 0:
                if atom_id in obsolete_atom_ids:
                    record["status"] = STATUS_WILL_RENAME
                    record["reason"] = (
                        f"legacy atom_id '{atom_id}' found {occ_old} time(s) in MR"
                    )
                elif comp_needs_work and atom_id in chain_atom_ids:
                    record["status"] = STATUS_WILL_RENAME
                    record["reason"] = (
                        f"chain atom_id '{atom_id}' found {occ_old} time(s) in MR"
                    )
                else:
                    record["status"] = STATUS_ALREADY_CORRECT
                    record["reason"] = (
                        f"atom_id '{atom_id}' present as expected final name in MR"
                    )
            elif occ_new > 0:
                record["status"] = STATUS_ALREADY_APPLIED
                record["reason"] = (
                    f"source '{atom_id}' absent; target '{new_atom_id}' in MR"
                )
            elif atom_id in obsolete_atom_ids and comp_needs_work:
                record["status"] = STATUS_CONFLICT
                record["reason"] = f"legacy atom_id '{atom_id}' expected in MR"
                blocking_reasons.append(
                    f"{entry_id} MR {comp_id} {atom_id}: {record['reason']}"
                )
            else:
                record["status"] = STATUS_ALREADY_CORRECT
                record["reason"] = "atom not referenced in MR"

            atom_rows.append(record)

    needs_change = any(record["status"] == STATUS_WILL_RENAME for record in atom_rows)
    has_conflict = any(record["status"] == STATUS_CONFLICT for record in atom_rows)

    return {
        "entry_id": entry_id,
        "file_type": "MR",
        "can_update": needs_change and not has_conflict,
        "skip_complete": not needs_change and not has_conflict,
        "atom_rows": atom_rows,
        "blocking_reasons": blocking_reasons,
        "rename_dict_by_comp": {
            comp_id: build_rename_maps(mapping_df[mapping_df["comp_id"] == comp_id])[0]
            for comp_id in mapping_df["comp_id"].unique()
        },
        "obsolete_by_comp": {
            comp_id: build_rename_maps(mapping_df[mapping_df["comp_id"] == comp_id])[1]
            for comp_id in mapping_df["comp_id"].unique()
        },
    }


def mr_needs_remediation(file_text, mapping_df):
    """True when any legacy source atom name remains in the MR file."""

    for comp_id in mapping_df["comp_id"].unique():
        comp_mapping = mapping_df[mapping_df["comp_id"] == comp_id]
        _rename_dict, obsolete_atom_ids, _chain = build_rename_maps(comp_mapping)
        for atom_id in obsolete_atom_ids:
            pattern = r"((?<=\s){}\b)(?=\s+{})".format(re.escape(atom_id), comp_id)
            if re.search(pattern, file_text):
                return True
    return False


def apply_mr_renames(file_text, mapping_df):
    """Apply MR renames using mock placeholders (existing algorithm), only if needed."""

    if not mr_needs_remediation(file_text, mapping_df):
        return file_text, False

    lines_out = []
    file_changed = False

    for line in file_text.splitlines(keepends=True):
        new_line = line
        mock_value = "XXXX"
        updated_values = []

        for _, row in mapping_df.iterrows():
            comp_id = row["comp_id"]
            atom_id = row["atom_id"]
            atom_id_new = row["new_atom_id"]
            if atom_id == atom_id_new:
                continue

            len_old_name = len(atom_id)
            len_new_name = len(atom_id_new)
            len_diff = len_new_name - len_old_name
            pattern = r"((?<=\s){}\b)(?=\s+{})".format(re.escape(atom_id), comp_id)
            pattern_found = re.search(pattern, new_line)

            if not pattern_found:
                continue

            if len_old_name == 4 and len_new_name < 4:
                space_pattern = r"((?<=\s){}\b)({})".format(
                    re.escape(atom_id), (" " * -len_diff)
                )
                new_line = re.sub(
                    space_pattern, r"\1" + (-len_diff * " "), new_line
                )
                left_buffer = " "
                right_buffer = " " * (3 - len_new_name)
                atom_id_new = left_buffer + atom_id_new + right_buffer
            elif len_old_name == 3 and len_new_name == 1:
                space_pattern = r"((?<=\s){}\b)(?=\s+{})".format(
                    re.escape(atom_id), (" " * -len_diff) + comp_id
                )
                new_line = re.sub(
                    space_pattern, r"\1" + (-len_diff * " "), new_line
                )
                atom_id_new = atom_id_new + "  "
            elif len_diff > 0 and len_new_name == 4:
                space_pattern = r"((?<=\s){})(?=\s+{})".format(
                    " " + re.escape(atom_id) + (r"\s" * (len_diff - 1)), comp_id
                )
                new_line = re.sub(space_pattern, atom_id, new_line)
            elif len_diff > 0:
                space_pattern = r"((?<=\s){})(?=\s+{})".format(
                    re.escape(atom_id) + (r"\s" * len_diff), comp_id
                )
                new_line = re.sub(space_pattern, atom_id, new_line)
            elif len_diff < 0:
                space_pattern = r"((?<=\s){}\b)(?=\s+{})".format(
                    re.escape(atom_id), (" " * -len_diff) + comp_id
                )
                new_line = re.sub(
                    space_pattern, r"\1" + (-len_diff * " "), new_line
                )

            new_line = re.sub(pattern, mock_value, new_line)
            mock_value = "YYYY"
            updated_values.append((atom_id_new, comp_id))
            file_changed = True

        if len(updated_values) > 0:
            mock_pattern = r"((?<=\s){}\b)(?=\s+{})".format(
                "XXXX", updated_values[0][1]
            )
            new_line = re.sub(mock_pattern, updated_values[0][0], new_line)
        if len(updated_values) > 1:
            mock_pattern = r"((?<=\s){}\b)(?=\s+{})".format(
                "YYYY", updated_values[1][1]
            )
            new_line = re.sub(mock_pattern, updated_values[1][0], new_line)
        if len(updated_values) > 2:
            raise ValueError(
                "MR file unexpectedly contains a row "
                "where 2 or more atom names replaced."
            )

        lines_out.append(new_line)

    return "".join(lines_out), file_changed

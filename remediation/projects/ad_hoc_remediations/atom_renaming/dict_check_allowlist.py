"""Allowlist for acceptable CifCheck dictionary errors after pt4a atom renaming.

pt4a updates atom identifiers in a fixed set of mmCIF categories (see
``data/cif_items_to_update/MMCIF_items_to_update.csv``). Other categories still
reference old atom names until the entry is re-uploaded and processed through
OneDep (validation, release). Those transient PARCHILD mismatches are expected.

This module parses CifCheck ``*-diag.log`` files and flags anything outside the
known acceptable patterns.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

# Parent-child links seen in Jun 2026 atom-renaming dict checks (439 entries).
# Format is the quoted link in ``ERROR PARCHILD "<link>"`` messages.
ACCEPTABLE_PARCHILD_LINKS = frozenset(
    {
        "chem_comp_bond:chem_comp_atom:1",
        "pdbx_struct_conn_angle:atom_site:1",
        "pdbx_validate_close_contact:atom_site:1",
        "pdbx_validate_close_contact:atom_site:2",
        "struct_conn:atom_site:1",
        "struct_mon_prot_cis:atom_site:1",
        "struct_mon_prot_cis:atom_site:2",
    }
)

# Child categories for the PARCHILD links above (for documentation / reporting).
ACCEPTABLE_PARCHILD_CATEGORIES = frozenset(
    {
        "chem_comp_bond",
        "pdbx_struct_conn_angle",
        "pdbx_validate_close_contact",
        "struct_conn",
        "struct_mon_prot_cis",
    }
)

# Child mmCIF items involved in acceptable PARCHILD errors (atom-id columns only).
ACCEPTABLE_PARCHILD_CHILD_ITEMS = frozenset(
    {
        "_chem_comp_bond.atom_id_1",
        "_chem_comp_bond.atom_id_2",
        "_chem_comp_bond.comp_id",
        "_pdbx_struct_conn_angle.ptnr1_auth_asym_id",
        "_pdbx_struct_conn_angle.ptnr1_auth_comp_id",
        "_pdbx_struct_conn_angle.ptnr1_auth_seq_id",
        "_pdbx_struct_conn_angle.ptnr1_label_asym_id",
        "_pdbx_struct_conn_angle.ptnr1_label_atom_id",
        "_pdbx_struct_conn_angle.ptnr1_label_comp_id",
        "_pdbx_struct_conn_angle.ptnr1_label_seq_id",
        "_pdbx_struct_conn_angle.ptnr2_auth_asym_id",
        "_pdbx_struct_conn_angle.ptnr2_auth_comp_id",
        "_pdbx_struct_conn_angle.ptnr2_auth_seq_id",
        "_pdbx_struct_conn_angle.ptnr2_label_asym_id",
        "_pdbx_struct_conn_angle.ptnr2_label_atom_id",
        "_pdbx_struct_conn_angle.ptnr2_label_comp_id",
        "_pdbx_struct_conn_angle.ptnr2_label_seq_id",
        "_pdbx_struct_conn_angle.ptnr3_auth_asym_id",
        "_pdbx_struct_conn_angle.ptnr3_auth_comp_id",
        "_pdbx_struct_conn_angle.ptnr3_auth_seq_id",
        "_pdbx_struct_conn_angle.ptnr3_label_asym_id",
        "_pdbx_struct_conn_angle.ptnr3_label_atom_id",
        "_pdbx_struct_conn_angle.ptnr3_label_comp_id",
        "_pdbx_struct_conn_angle.ptnr3_label_seq_id",
        "_pdbx_validate_close_contact.PDB_model_num",
        "_pdbx_validate_close_contact.auth_asym_id_1",
        "_pdbx_validate_close_contact.auth_asym_id_2",
        "_pdbx_validate_close_contact.auth_atom_id_1",
        "_pdbx_validate_close_contact.auth_atom_id_2",
        "_pdbx_validate_close_contact.auth_comp_id_1",
        "_pdbx_validate_close_contact.auth_comp_id_2",
        "_pdbx_validate_close_contact.auth_seq_id_1",
        "_pdbx_validate_close_contact.auth_seq_id_2",
        "_struct_conn.ptnr1_auth_asym_id",
        "_struct_conn.ptnr1_auth_comp_id",
        "_struct_conn.ptnr1_auth_seq_id",
        "_struct_conn.ptnr1_label_asym_id",
        "_struct_conn.ptnr1_label_atom_id",
        "_struct_conn.ptnr1_label_comp_id",
        "_struct_conn.ptnr1_label_seq_id",
        "_struct_conn.ptnr2_auth_asym_id",
        "_struct_conn.ptnr2_auth_comp_id",
        "_struct_conn.ptnr2_auth_seq_id",
        "_struct_conn.ptnr2_label_asym_id",
        "_struct_conn.ptnr2_label_atom_id",
        "_struct_conn.ptnr2_label_comp_id",
        "_struct_conn.ptnr2_label_seq_id",
        "_struct_conn.pdbx_ptnr3_auth_asym_id",
        "_struct_conn.pdbx_ptnr3_auth_comp_id",
        "_struct_conn.pdbx_ptnr3_auth_seq_id",
        "_struct_conn.pdbx_ptnr3_label_asym_id",
        "_struct_conn.pdbx_ptnr3_label_atom_id",
        "_struct_conn.pdbx_ptnr3_label_comp_id",
        "_struct_conn.pdbx_ptnr3_label_seq_id",
        "_struct_mon_prot_cis.auth_asym_id",
        "_struct_mon_prot_cis.auth_comp_id",
        "_struct_mon_prot_cis.auth_seq_id",
        "_struct_mon_prot_cis.label_asym_id",
        "_struct_mon_prot_cis.label_comp_id",
        "_struct_mon_prot_cis.label_seq_id",
        "_struct_mon_prot_cis.pdbx_PDB_model_num",
        "_struct_mon_prot_cis.pdbx_auth_asym_id_2",
        "_struct_mon_prot_cis.pdbx_auth_comp_id_2",
        "_struct_mon_prot_cis.pdbx_auth_seq_id_2",
        "_struct_mon_prot_cis.pdbx_label_asym_id_2",
        "_struct_mon_prot_cis.pdbx_label_comp_id_2",
        "_struct_mon_prot_cis.pdbx_label_seq_id_2",
    }
)

# Key-item errors on metadata placeholders refreshed by OneDep on re-upload/release.
ACCEPTABLE_KEY_ITEMS = frozenset(
    {
        "_audit_contact_author.name",
    }
)

# Key-item errors acceptable only while the entry is not yet released (status != REL).
NON_REL_ONLY_KEY_ITEMS = frozenset(
    {
        "_database_PDB_rev.num",
    }
)

# Non-PARCHILD headline patterns (regex, multiline not needed).
ACCEPTABLE_ERROR_PATTERNS = [
  re.compile(
      r'^ERROR - In block "[^"]+", in category "audit_contact_author", item ".+" '
      r"is not defined in the reference file$"
  ),
  re.compile(
      r'^ERROR - In block "[^"]+", mandatory item "_pdbx_contact_author\.email" '
      r'has invalid value "\?"'
  ),
  re.compile(
      r"^ERROR - In block \"[^\"]+\", in cateogory \"pdbx_data_processing_status\", "
      r"values for key item\(s\):$"
  ),
  re.compile(r'^  "task_name",$'),
  re.compile(r'^  "status",$'),
  re.compile(r"^in row #\d+ are repeated in row #\d+$"),
]

PARCHILD_HEADLINE_RE = re.compile(
    r'^ERROR PARCHILD "([^"]+)" - In block "[^"]+", in category "([^"]+)",'
)
KEY_ITEM_RE = re.compile(r'^ERROR - Key item "(_[^"]+)"')
DETAIL_ITEM_RE = re.compile(r'^\s+"(_[^"]+)" ->')


@dataclass
class DiagError:
    """One CifCheck error block (headline plus optional detail lines)."""

    headline: str
    detail_lines: list[str] = field(default_factory=list)

    @property
    def normalized(self) -> str:
        parts = [self.headline.strip()]
        parts.extend(line.rstrip() for line in self.detail_lines)
        return "\n".join(parts)

    @property
    def parent_link(self) -> str | None:
        match = PARCHILD_HEADLINE_RE.match(self.headline)
        return match.group(1) if match else None

    @property
    def category(self) -> str | None:
        match = PARCHILD_HEADLINE_RE.match(self.headline)
        return match.group(2) if match else None

    @property
    def child_items(self) -> set[str]:
        items = set()
        for line in self.detail_lines:
            match = DETAIL_ITEM_RE.match(line)
            if match:
                items.add(match.group(1))
        return items


@dataclass
class DiagLogValidation:
    entry_id: str
    log_path: str
    acceptable_errors: list[DiagError] = field(default_factory=list)
    unexpected_errors: list[DiagError] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.unexpected_errors


def parse_diag_log(content: str) -> list[DiagError]:
    """Split a diag log into error blocks."""

    errors: list[DiagError] = []
    current: DiagError | None = None

    for raw_line in content.splitlines():
        if raw_line.startswith("ERROR "):
            if current is not None:
                errors.append(current)
            current = DiagError(headline=raw_line)
        elif current is not None and raw_line.startswith("  "):
            current.detail_lines.append(raw_line)
        elif raw_line.strip() == "":
            continue
        elif current is not None:
            current.detail_lines.append(raw_line)

    if current is not None:
        errors.append(current)

    return _dedupe_errors(errors)


def _dedupe_errors(errors: Iterable[DiagError]) -> list[DiagError]:
    seen: set[str] = set()
    unique: list[DiagError] = []
    for error in errors:
        key = error.normalized
        if key in seen:
            continue
        seen.add(key)
        unique.append(error)
    return unique


def is_acceptable_error(error: DiagError, entry_status: str | None = None) -> bool:
    """Return True if this error is a known transient post-pt4a pattern."""

    parent_link = error.parent_link
    if parent_link is not None:
        if parent_link not in ACCEPTABLE_PARCHILD_LINKS:
            return False
        if error.category not in ACCEPTABLE_PARCHILD_CATEGORIES:
            return False
        child_items = error.child_items
        if child_items and not child_items.issubset(ACCEPTABLE_PARCHILD_CHILD_ITEMS):
            return False
        return True

    key_match = KEY_ITEM_RE.match(error.headline)
    if key_match:
        item = key_match.group(1)
        if item in ACCEPTABLE_KEY_ITEMS:
            return True
        if item in NON_REL_ONLY_KEY_ITEMS:
            return entry_status is not None and entry_status != "REL"

    for pattern in ACCEPTABLE_ERROR_PATTERNS:
        if pattern.match(error.headline):
            return True
        for line in error.detail_lines:
            if pattern.match(line):
                return True

    return False


def validate_diag_log_content(
    content: str,
    entry_id: str,
    log_path: str,
    entry_status: str | None = None,
) -> DiagLogValidation:
    result = DiagLogValidation(entry_id=entry_id, log_path=log_path)
    for error in parse_diag_log(content):
        if is_acceptable_error(error, entry_status=entry_status):
            result.acceptable_errors.append(error)
        else:
            result.unexpected_errors.append(error)
    return result

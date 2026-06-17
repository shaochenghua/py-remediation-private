# Acceptable dictionary-check errors after pt4a (atom renaming)

After **pt4a**, updated mmCIF files are written to `data/updated_entries/`. **pt4b**
runs CifCheck (`-checkFirstBlock`) and writes `*_MMCIF.cif.NEW-diag.log` files under
`data/check_output_files/`.

Many entries fail dictionary validation at this stage. That is **expected**: pt4a only
renames atom identifiers in the categories listed in
`data/cif_items_to_update/MMCIF_items_to_update.csv`. Other categories still reference
old atom names until the entry is **re-uploaded and processed through OneDep** (validation,
release). Re-release of test entry `D_1000200911` confirmed those mismatches clear in
normal processing.

Use **`validate_dict_check_output.py`** (run automatically at the end of pt4b) to confirm diag
logs contain **only** the patterns below. Anything else should be investigated before pt5.

---

## 1. Acceptable PARCHILD errors (atom cross-references)

These are parent/child link failures where the **child** category still has an old
`atom_id` (or atom-site key) after `_atom_site` / `_chem_comp_atom` were renamed in pt4a.

| Child category | Parent category | CifCheck parent link | OneDep handling |
|----------------|-----------------|----------------------|-----------------|
| `chem_comp_bond` | `chem_comp_atom` | `chem_comp_bond:chem_comp_atom:1` | Bond atom references refreshed on re-upload / annotation |
| `struct_conn` | `atom_site` | `struct_conn:atom_site:1` | Connectivity re-derived / validated |
| `pdbx_struct_conn_angle` | `atom_site` | `pdbx_struct_conn_angle:atom_site:1` | Angle records refreshed |
| `pdbx_validate_close_contact` | `atom_site` | `pdbx_validate_close_contact:atom_site:1` / `:2` | Validation category regenerated |
| `struct_mon_prot_cis` | `atom_site` | `struct_mon_prot_cis:atom_site:1` / `:2` | Validation category regenerated |

### Child items (atom-id columns only)

**`chem_comp_bond`**

- `_chem_comp_bond.comp_id`
- `_chem_comp_bond.atom_id_1`
- `_chem_comp_bond.atom_id_2`

**`struct_conn`**

- `_struct_conn.ptnr1_label_atom_id`, `_struct_conn.ptnr1_auth_atom_id` (and matching `*_comp_id`, `*_asym_id`, `*_seq_id` for ptnr1/ptnr2)
- `_struct_conn.pdbx_ptnr3_label_atom_id`, `_struct_conn.pdbx_ptnr3_auth_atom_id` (and matching ptnr3 `*_comp_id`, `*_asym_id`, `*_seq_id`)

**`pdbx_struct_conn_angle`**

- `_pdbx_struct_conn_angle.ptnr{1,2,3}_label_atom_id`, `*_auth_atom_id` (and matching `*_comp_id`, `*_asym_id`, `*_seq_id`)

**`pdbx_validate_close_contact`**

- `_pdbx_validate_close_contact.auth_atom_id_1`, `auth_atom_id_2` (and matching `auth_*_id_1/2`, `PDB_model_num`)

**`struct_mon_prot_cis`**

- `_struct_mon_prot_cis.label_*` / `auth_*` atom-site keys and `pdbx_*_2` partner keys

---

## 2. Acceptable metadata / key-item errors

Placeholder or archive-metadata values in the **first data block** that OneDep refreshes
on re-upload / release. Seen in the Jun 2026 batch:

| Item / category | Typical message | OneDep handling |
|-----------------|-----------------|-----------------|
| `_database_PDB_rev.num` | Key item has invalid value `"."` | Revision block updated on release; **acceptable only when entry status is not `REL`** |
| `_audit_contact_author.name` | Key item has invalid value `"."` | Author metadata refreshed |
| `audit_contact_author` (legacy) | Item `type` / `country` / `last_name` not defined in reference | Obsolete category in archive model; replaced on processing |
| `_pdbx_contact_author.email` | Mandatory item invalid value `"?"` | Contact author refreshed from deposition |
| `pdbx_data_processing_status` | Duplicate key rows (`task_name`, `status`) | Processing status rebuilt |

---

## 3. Categories updated in pt4a (for comparison)

pt4a **does** update atom ids in these categories (see `MMCIF_items_to_update.csv`):

- `_atom_site`
- `_chem_comp_atom`
- `_chem_comp_bond` (when present and mappable)
- `_atom_site_anisotrop`
- `_pdbx_atom_site_aniso_tls`
- `_pdbx_entity_branch_link`
- `_pdbx_remediation_atom_site_mapping`
- `_pdbx_solvent_atom_site_mapping`
- `_pdbx_struct_conn_angle`
- `_pdbx_struct_sheet_hbond`
- `_pdbx_unobs_or_zero_occ_atoms`
- `_struct_conn`
- `_struct_site_gen`

PARCHILD errors on `chem_comp_bond`, `struct_conn`, and `pdbx_struct_conn_angle` can still
appear when child rows were not rewritten in pt4a (e.g. phosphate `O1P`/`O2P`/`O3P` vs renamed
atoms) or when OneDep is expected to reconcile remaining cross-references.

---

## 4. Running the validator

pt4b runs CifCheck and validation in one step:

```bash
bash run_remediation_pt4b_dict_checks.sh
```

To re-validate an existing log directory without re-running CifCheck:

```bash
CHECK_DIR=/path/to/check_output_files python validate_dict_check_output.py
```

Outputs:

- `data/output_summaries/dict_check_validation_summary.csv` — per-entry `clean` / `acceptable_only` / `unexpected_errors`
- `data/output_summaries/dict_check_unexpected_errors.csv` — detail for anything not in this allowlist

Print the allowlist:

```bash
python validate_dict_check_output.py --list-allowlist
```

Exit code **0** = all logs clean or only acceptable errors; **1** = at least one unexpected error.

---

## 5. Jun 2026 batch summary

From 439 `*_MMCIF.cif.NEW-diag.log` files (all entries had diag output; none were empty):

| Pattern | Approx. count (deduped per log) |
|---------|----------------------------------|
| `chem_comp_bond:chem_comp_atom:1` | 1748 |
| `pdbx_struct_conn_angle:atom_site:1` | 563 |
| `pdbx_validate_close_contact:atom_site:2` | 48 |
| `pdbx_validate_close_contact:atom_site:1` | 22 |
| `struct_conn:atom_site:1` | 16 |
| `_database_PDB_rev.num` key error | 47 entries (all non-`REL`: HPUB/AUTH/WAIT/PROC/REPL) |
| `struct_mon_prot_cis:atom_site:*` | 1 entry each (two links) |
| `audit_contact_author` / `_pdbx_contact_author.email` | handful of entries |

All patterns above are in the allowlist used by `validate_dict_check_output.py`.

# DAOTHER-5175 — integer NCBI taxonomy IDs

NCBI taxonomy IDs in mmCIF must be a single integer. A set of archive models
stores two IDs in one field (`9606,9823` or `10090, 9606`). This script splits
those values into separate source rows and renumbers `pdbx_src_id` **per entity
from 1**.

## What is fixed

| Category | Tax ID item |
|----------|-------------|
| `entity_src_gen` | `pdbx_gene_src_ncbi_taxonomy_id`, `pdbx_host_org_ncbi_taxonomy_id` |
| `entity_src_nat` | `pdbx_ncbi_taxonomy_id` |
| `pdbx_entity_src_syn` | `ncbi_taxonomy_id` |

When a tax ID is split, matching organism-name items (scientific name, common
name, genus, species, strain) are split the same way. Other items are copied
onto each new row. A lone `,` becomes `?`. Unrelated comma-containing text
(plasmid names/details, vector type) is left unchanged.

`pdbx_src_id` is reassigned sequentially from 1 within each `entity_id`.

No audit record is added.

## Requirements

- `gemmi`
- OneDep environment (`wwpdb.scripts.database_handling`, `mmCIF_handling`,
  archive access) for batch archive runs
- `WfDbApi` only if `--process-site` is used

## Usage

Dry-run (default; does not write):

```bash
python fix_taxonomy_integer.py --entry_file affected_entries.txt
```

Write the next model archive version:

```bash
python fix_taxonomy_integer.py --entry_file affected_entries.txt --write
```

Restrict to one process site:

```bash
python fix_taxonomy_integer.py --entry_file affected_entries.txt --process-site PDBE
```

Local file (no archive):

```bash
python fix_taxonomy_integer.py \
  --input-file tests/fixtures/1ak6_current.cif \
  --output-file /tmp/1ak6_fixed.cif
```

## Tests

From this directory:

```bash
python -m unittest tests.test_fix_taxonomy_integer -v
```

Fixtures cover `1ak6` (non-loop), `1b2w` (two entities), `1ibx` (leading
comma / wrapped `PLASMID` vector type), `1bvl`, `2g9j` (semicolon text and
apostrophe), plus synthetic `entity_src_nat` and `pdbx_entity_src_syn` rows.

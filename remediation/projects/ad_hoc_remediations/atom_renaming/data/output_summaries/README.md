Output summaries from atom renaming runs.

**Versioned in git**

- `atom_mapping_applied.csv` — written by PDBe pt1; lists comp_ids and atom
  renames that passed CCD remediation. Required by pt4 (entries) and PRD update
  steps. Other wwPDB sites obtain this file from git after pulling the batch.

**Not versioned** (local run artefacts)

- `atom_rename_*_detail.csv`, `atom_rename_*_summary.csv`, and other CSVs
  produced by pt4/pt5 on each site.

This directory stores the data used to update the CCD names, synonyms, parents and 
one-letter codes:

`ccds_with_names_to_update.csv` - contains all the data to update the names and synonyms
`ccds_with_parents_to_update.csv` - contains all the data to update the parents
`ccds_with_one_letter_codes_to_update.csv` - contains all the data to update the one-letter codes
`ptm_remediation_list_of_affected_ccds.csv` - union of those three lists, with `dict_status` (`TODO` / `WRITTEN` / `COMMITTED`). Updated by `5_fix_entries/update_inventory.py`, not by the recipe scripts.
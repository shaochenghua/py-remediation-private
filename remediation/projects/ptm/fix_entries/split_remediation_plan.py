"""
This is a very rough plan of the structure of the split remediation code

It should be organised similar to the add_backbone_annotation_to_all_non_ccd_files
except it should exclude PRDs, which will be handled with a separate ( but similar)
script.

It should have a run function which:
    - Reads ccds_to_split csv
    - Reads split_map csv
    - For each row in ccds_to_split csv find all entries that contain the CCDs to split
    - For each entry then run a subfunction that performs the whole remediation of
      that entry

Subfunction for entry-level remediation:
    - Read the CCDs affected and save data required for remediation
    - Perform checks on the mmCIF to determine how remediation needs to occur
        - (E.g. if CCD has any standalone ligands that need to be accounted for)
    - Have a function for the update of each category, that way we can reorder them or
      alter how they run without impacting the other categories
    - Go through pseudocode and create separate functions for each of the
      categories


"""

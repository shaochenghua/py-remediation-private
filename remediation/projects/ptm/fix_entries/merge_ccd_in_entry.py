"""
This is a placeholder script for the merge remediation code

It should be organised similar to the split remediation script.
    - The only difference is that it needs to make the merge mapping file for each
      residue to be merged

The function to run the merge is in the util pcm_remediation.py

TODO:

- First try to get the command to run in one of the PDBE OneDep production servers
    - Use the mapping file and then the following command:
    -{OneDep Tools Path}/bin/UpdateEntry -input D_1292127598_model_P1_SPLIT.cif.V19m -mapping merge_LYS_MYR_to_MYK_template.cif -merge_polymer_residue -output D_1292127598_model_P1.cif.V20

    - Do this in a script, the following env variables need setting using the
    python code:
# Obtain env variables
cI = ConfigInfo(getSiteId())
cICommon = ConfigInfoAppCommon(getSiteId())
annot_pack_path = cI.get("SITE_ANNOT_TOOLS_PATH")
site_pack_path = cI.get("SITE_PACKAGES_PATH")
pdb2glycan_path = f"{site_pack_path}/pdb2glycan/bin/PDB2Glycan"
cc_path = cICommon.get_site_cc_cvs_path()
prd_path = cICommon.get_site_prd_cvs_path()

# Set env variables
os.environ["RCSBROOT"] = annot_pack_path
os.environ["COMP_PATH"] = cc_path
os.environ["PRD_PATH"] = prd_path
os.environ["PDB2GLYCAN"] = pdb2glycan_path

- Change the util run_merge so that it inputs the merge mapping file and only runs
  the UpdateEntry command using the merge  mapping file

- Write the script so it is in the same format as the split remediation script, the
  main difference being:
    - It needs to generate a temporary mapping file before running the run_merge command
    - This temp mapping file needs to be in the format of the example using:
        - merge_LYS_MYR_to_MYK_template.cif
    - Once the merge is complete delete the template file
    - None of the section to generate the resid_details info is needed for the merge

    - The process of generating the mapping file should be done just before running the
      merge command, this is similar to how it is done for the replace_ccd_in_entry.py
    - The structure of the merge mapping file needs to be carefully replicated for all
      possible cases (try multiple examples in the merge dataset)
      - Try an example where it is one residue in a peptide and the other a standalone
        ligand (e.g. LYS + MYR -> MYK)
      - Try an example where it is two residues in a peptide sequence (e.g. BOC + ALA)

    - For the mapping CIF item, _pdbx_match_header.comp_file
        - use cICommon.get_site_cc_cvs_path() or the util get_ccd_path
          to get the correct path that will vary for each site
        - The correct path for PDBe is e.g.:
            /nfs/public/services/onedep_gpfs/data/production/reference/components/ligand-dict-v3M/MYK/MYK.cif
        - The correct path for RCSB is e.g.:
            /wwpdb_da/da_top/reference/components/ligand-dict-v3/M/MYK/MYK.cif
        - The correct path for PDBj is:
            - Not sure



"""
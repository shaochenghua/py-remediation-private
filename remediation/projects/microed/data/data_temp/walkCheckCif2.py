import os
from pathlib import Path


root = Path(".")

for file in root.rglob("*.cif.V*"):
    if file.is_file():
        CifCheck = "/net/software/wwpdb/tools-centos-6-v220-a/packages/dict/bin/CifCheck"
        CifDict = "/net/wwpdb_da/da_top/reference/dict-v4.0/mmcif_pdbx_v5_next.sdb"
        command = f"{CifCheck} -f {file} -dictSdb {CifDict}"
        os.system(command)
        
        

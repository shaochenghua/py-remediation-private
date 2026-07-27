#!/bin/bash
#
if [ "$#" -lt 1 ]
then
    echo "Please run the script as following:"
    echo "${BASH_SOURCE[0]} idListFile"
    exit
fi
full_id_file_path="$( /usr/bin/realpath "${1}" )"

. /wwpdb_da/site-config/init/env.sh --host `/bin/hostname`

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

export TOP_DIRPATH="$( cd "${DIR}"/.. && pwd )"

cd "${TOP_DIRPATH}/source"

python MetalCoordinationRemediation.py ${full_id_file_path}


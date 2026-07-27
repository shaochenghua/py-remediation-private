#!/bin/tcsh -f
#
if (${#argv} < 1) then
    echo "Please run the script as following:"
    echo "${0} idListFile"
    exit()
endif

set full_id_file_path = `/usr/bin/realpath ${1}`

source /wwpdb_da/site-config/init/env.csh --host `/bin/hostname`

set DIR=`dirname ${0}`
set DIR=`cd ${DIR} && pwd`

setenv TOP_DIRPATH `cd ${DIR}/..  && pwd`

cd "${TOP_DIRPATH}/source"

python MetalCoordinationRemediation.py ${full_id_file_path}

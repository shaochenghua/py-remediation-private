"""Add PCM data to an mmCIF file

Takes as an argument an depid path and the output path

Logic
#####

1. Read mmCIF at input path

2. Run pcm.py and assign output to missing_pcm_data

3. Run generate_has_protein_modification.py

4. Writes mmCIF to the output path

5. Return missing_pcm_data

"""

import os
import sys

from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon

# Local import
sys.path.append("../../../../")
from remediation.utils.mmcif import mmcifHandling
from remediation.utils.pcm import (
    gen_pdbx_modification_feature,
    gen_has_protein_modification,
)


class ProteinModificationUtility:
    """Wrapper class for data processing mmCIF protein modifications."""

    def __init__(self, depid):
        self._depid = depid
        self._mmcif_path = None
        self._mmcif_obj = mmcifHandling(depID=self._depid)
        self.missing_pcm_data = None
        self._cICommon = ConfigInfoAppCommon()

    def set_mmcif_path(self, mmcif_path):
        """Set mmCIF location as relative path"""

        self._mmcif_path = mmcif_path

    def check_latest_model_exists(self):
        """Set mmCIF location as latest mmCIF file path"""

        path = self._mmcif_obj.get_latest_model()

        if os.path.exists(path):
            return True

        else:
            return False

    def set_mmcif_path_to_latest_model(self):
        """Set mmCIF location as latest mmCIF file path"""

        self._mmcif_path = self._mmcif_obj.get_latest_model()

    def set_output_path(self, output_path):
        """Set output mmCIF location as relative path"""

        self._mmcif_obj.set_output_mmcif(output_path)

    def read_mmcif(self):
        """Read mmCIF into mmcif_obj"""

        self._mmcif_obj.set_input_mmcif(self._mmcif_path)
        self._mmcif_obj.parse_mmcif()

    def update_pdbx_modification_feature(self):
        """Run update pdbx_modification_feature"""

        self.missing_pcm_data = gen_pdbx_modification_feature(
            self._cICommon, self._mmcif_obj
        )

    def update_has_protein_modification(self):
        """Run update has_protein_modification"""

        gen_has_protein_modification(self._mmcif_obj)

    def write_mmcif(self):
        """Write mmCIF to file and return any missing annotation rows"""

        self._mmcif_obj.write_mmcif()

    def get_missing_pcm_data(self):
        """Return all pdbx_modification_feature rows which could not be completed"""

        if self.missing_pcm_data:
            return self.missing_pcm_data

        return None

    def run(self):
        """For a mmCIF file, run annotation and write data

        Before this is run, all input and output paths must be set
        """

        self.read_mmcif()
        self.update_pdbx_modification_feature()
        self.update_has_protein_modification()
        self.write_mmcif()
        missing_pcm_data = self.get_missing_pcm_data()
        return missing_pcm_data

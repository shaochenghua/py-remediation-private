import unittest
import os
import sys

DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(DIR)
TEST_DATA_DIR = os.path.join(PARENT_DIR, "test_data")
DATA_TEMP_DIR = os.path.join(PARENT_DIR, "data_temp")
if not os.path.isdir(DATA_TEMP_DIR):
    os.makedirs(DATA_TEMP_DIR)

ROOT_DIR = os.path.dirname(PARENT_DIR)
SRC_DIR = os.path.join(ROOT_DIR, "source")
UTIL_DIR = os.path.join(SRC_DIR, "util")

sys.path.append(SRC_DIR)
sys.path.append(UTIL_DIR)
print(SRC_DIR)
from update_entry.update_one.updateBase import UpdateOne

import logging
log_format = logging.Formatter('%(asctime)s - %(levelname)s - %(module)s - %(funcName)s:%(lineno)d - %(message)s')
c_handler = logging.StreamHandler()
c_handler.setFormatter(log_format)
logger = logging.getLogger()
logger.setLevel(logging.INFO)
logger.addHandler(c_handler)

class TestUpdateOne(unittest.TestCase):
    def setUp(self):
        filename = "D_1000206525_model_P1.cif.V26"
        self.filepath_in = os.path.join(TEST_DATA_DIR, filename)
        self.filepath_out = os.path.join(DATA_TEMP_DIR, "test_out.cif")

    def tearDown(self):
        pass

    def testUpdateSimple(self, b_clean=False):
        up = UpdateOne()
        up.read(self.filepath_in)

        d_value_by_item_index = {"_struct.title":{'1': "Test Title"}, "_audit_author.name":{'1': "TestLast, F.M."}}
        self.assertTrue(up.replaceValueByItemIndex(d_value_by_item_index))
        
        up.write(self.filepath_out)
        self.assertTrue(os.path.isfile(self.filepath_out))
        if b_clean:
            try:
                os.remove(self.filepath_out)
            except FileNotFoundError:
                pass
        
        
if __name__ == "__main__":
    unittest.main()

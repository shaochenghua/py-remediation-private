import os
import sys
import unittest

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(os.path.dirname(THIS_DIR))
SRC_DIR = os.path.join(PROJECT_DIR, "source")
sys.path.insert(0, SRC_DIR)
from updateEntriesUpdateContact import updateOneContact

class TestUpdate(unittest.TestCase):
    def test1(self):
        filepath_in = "../test_data/D_1000038924_test_model_with_contact.cif"
        filepath_add_cat = "../test_data/D_1000038924_test_add_cat_same_email.cif"
        filepath_out = "../test_data/D_1000038924_test_model_with_contact.cif-1"
        dep_id = "D_1000038924"
        b_first = True
        b_killWF = False
        
        rt = updateOneContact(filepath_add_cat, filepath_in, filepath_out, dep_id, b_first, b_killWF)
        print(rt)
        
    def test2(self):
        filepath_in = "../test_data/D_1000038924_test_model_without_contact.cif"
        filepath_add_cat = "../test_data/D_1000038924_test_add_cat_same_email.cif"
        filepath_out = "../test_data/D_1000038924_test_model_with_contact.cif-2"
        dep_id = "D_1000038924"
        b_first = True
        b_killWF = False
        
        rt = updateOneContact(filepath_add_cat, filepath_in, filepath_out, dep_id, b_first, b_killWF)
        print(rt)

    def test3(self):
        filepath_in = "../test_data/D_1000038924_test_model_with_contact.cif"
        filepath_add_cat = "../test_data/D_1000038924_test_add_cat_same_email_more_items.cif"
        filepath_out = "../test_data/D_1000038924_test_model_with_contact.cif-3"
        dep_id = "D_1000038924"
        b_first = True
        b_killWF = False
        
        rt = updateOneContact(filepath_add_cat, filepath_in, filepath_out, dep_id, b_first, b_killWF)
        print(rt)
        
    def test4(self):
        filepath_in = "../test_data/D_1000038924_test_model_with_contact.cif"
        filepath_add_cat = "../test_data/D_1000038924_test_add_cat_diff_email.cif"
        filepath_out = "../test_data/D_1000038924_test_model_with_contact.cif-4"
        dep_id = "D_1000038924"
        b_first = True
        b_killWF = False
        
        rt = updateOneContact(filepath_add_cat, filepath_in, filepath_out, dep_id, b_first, b_killWF)
        print(rt)

if __name__ == "__main__":
    unittest.main()
    

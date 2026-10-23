#!/usr/bin/env python3
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import recover_based_on_previous_coords as recover  # noqa: E402

FIXTURES = os.path.join(HERE, "fixtures")
OLD = os.path.join(FIXTURES, "old.cif")
CONVERT = os.path.join(FIXTURES, "convert.cif")
REAL_DIR = r"C:\Users\dharrus\Documents\TESTING\DAOTHER-11145\D_1292161768"


class RecoverMetadataTests(unittest.TestCase):
    def test_should_copy_authors_not_entity(self):
        self.assertTrue(recover.should_copy_category("_audit_author"))
        self.assertTrue(recover.should_copy_category("_pdbx_database_status"))
        self.assertTrue(recover.should_copy_category("_em_imaging"))
        self.assertFalse(recover.should_copy_category("_atom_site"))
        self.assertFalse(recover.should_copy_category("_entity"))
        self.assertFalse(recover.should_copy_category("_em_entity_assembly"))

    def test_fingerprint_differs(self):
        old_fp = recover.fingerprint_file(OLD)
        new_fp = recover.fingerprint_file(CONVERT)
        self.assertEqual(old_fp["n_atoms"], 2)
        self.assertEqual(new_fp["n_atoms"], 3)
        self.assertNotEqual(old_fp["coord_sig"], new_fp["coord_sig"])

    def test_still_affected(self):
        old_fp = recover.fingerprint_file(OLD)
        new_fp = recover.fingerprint_file(CONVERT)
        ok, reason = recover.still_affected(old_fp, new_fp, old_fp)
        self.assertTrue(ok)
        self.assertIn("original/V1", reason)
        ok, _ = recover.still_affected(new_fp, new_fp, old_fp)
        self.assertFalse(ok)

    def test_recover_keeps_new_coords_and_old_metadata(self):
        recovered = recover.recover_files(CONVERT, OLD, OLD)
        self.assertTrue(recovered["affected"])
        block = recovered["doc"][0]
        fp = recover.fingerprint_block(block)
        self.assertEqual(fp["n_atoms"], 3)
        self.assertEqual(fp["coord_sig"], recovered["convert_fp"]["coord_sig"])
        self.assertEqual(block.find_value("_pdbx_database_status.status_code"), "PROC")
        authors = [value.strip().strip("'\"") for value in block.find_values("_audit_author.name")]
        self.assertEqual(authors, ["Imported, A."])
        self.assertIn("_audit_author", recovered["copied"])
        self.assertIn("_pdbx_database_status", recovered["copied"])

    def test_local_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "recovered.cif")
            result = recover.process_local_file(
                convert_file=CONVERT,
                archive_file=OLD,
                output_file=out,
                write=True,
            )
            self.assertEqual(result["status"], "updated")
            self.assertEqual(result["written"], "Y")
            self.assertTrue(os.path.isfile(out))
            fp = recover.fingerprint_file(out)
            self.assertEqual(fp["n_atoms"], 3)

    def test_skip_when_already_new_coords(self):
        result = recover.process_local_file(
            convert_file=CONVERT,
            archive_file=CONVERT,
            output_file=None,
            write=False,
        )
        self.assertEqual(result["status"], "skipped")


@unittest.skipUnless(
    os.path.isfile(os.path.join(REAL_DIR, "D_1292161768_model-upload-convert_P1.cif.V3")),
    "D_1292161768 local package not present",
)
class RecoverD1292161768Tests(unittest.TestCase):
    def test_real_rollback_package(self):
        convert = os.path.join(REAL_DIR, "D_1292161768_model-upload-convert_P1.cif.V3")
        archive = os.path.join(REAL_DIR, "D_1292161768_model-deposit_P1.cif.V1")
        old = os.path.join(REAL_DIR, "D_1292161768_model-upload_P1.cif.V1")
        recovered = recover.recover_files(convert, archive, old)
        self.assertTrue(recovered["affected"])
        self.assertEqual(recovered["old_fp"]["n_atoms"], 14363)
        self.assertEqual(recovered["convert_fp"]["n_atoms"], 16040)
        self.assertEqual(recovered["recovered_fp"]["n_atoms"], 16040)
        self.assertEqual(
            recovered["recovered_fp"]["coord_sig"],
            recovered["convert_fp"]["coord_sig"],
        )


if __name__ == "__main__":
    unittest.main()

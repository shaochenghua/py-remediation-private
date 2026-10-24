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
REAL_1757 = r"C:\Users\dharrus\Documents\TESTING\DAOTHER-11145\D_1292161757"
REAL_1998 = r"C:\Users\dharrus\Documents\TESTING\DAOTHER-11145\D_1292161998"


def _cif(text: str):
    return recover._require_gemmi().cif.read_string(text)


def _desc(block, entity_id: str) -> str:
    ids = list(block.find_values("_entity.id"))
    names = list(block.find_values("_entity.pdbx_description"))
    for eid, name in zip(ids, names):
        if str(eid) == entity_id:
            return (name or "").strip().strip("'\"")
    return ""


class RecoverMetadataTests(unittest.TestCase):
    def test_replace_only_structure_tables(self):
        self.assertTrue(recover.should_replace_from_convert("_atom_site"))
        self.assertTrue(recover.should_replace_from_convert("_struct_asym"))
        self.assertTrue(recover.should_replace_from_convert("_entity_poly"))
        self.assertTrue(recover.should_replace_from_convert("_entity_poly_seq"))
        self.assertTrue(recover.should_replace_from_convert("_pdbx_poly_seq_scheme"))
        self.assertTrue(recover.should_replace_from_convert("_struct_conf"))
        self.assertTrue(recover.should_replace_from_convert("_pdbx_unobs_or_zero_occ_atoms"))
        self.assertFalse(recover.should_replace_from_convert("_entity"))
        self.assertFalse(recover.should_replace_from_convert("_struct_conn"))
        self.assertFalse(recover.should_replace_from_convert("_audit_author"))
        self.assertFalse(recover.should_replace_from_convert("_entity_src_gen"))
        self.assertFalse(recover.should_replace_from_convert("_em_entity_assembly"))
        self.assertFalse(recover.should_replace_from_convert("_pdbx_depui_status_flags"))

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
        self.assertEqual(block.find_value("_entity.pdbx_description").strip().strip("'\""), "Imported name")
        self.assertEqual(
            block.find_value("_entity_src_gen.pdbx_gene_src_scientific_name").strip().strip("'\""),
            "Imported organism",
        )
        self.assertIsNotNone(block.find_value("_em_entity_assembly.id"))
        self.assertEqual(block.find_value("_pdbx_depui_status_flags.status"), "deposited")
        self.assertIn("_atom_site", recovered["copied"])
        self.assertIn("_struct_asym", recovered["copied"])
        self.assertIn("_entity_poly", recovered["copied"])
        self.assertIn("_entity_poly_seq", recovered["copied"])
        self.assertNotIn("_entity", recovered["copied"])
        self.assertNotIn("_struct_conn", recovered["copied"])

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

    def test_matching_polymer_keeps_archive_entity_poly(self):
        archive = _cif(
            """
data_OLD
_entity.id 1
_entity.type polymer
_entity.pdbx_description 'Archive name'
_entity_poly.entity_id 1
_entity_poly.type 'polypeptide(L)'
_entity_poly.pdbx_seq_one_letter_code AAA
_struct_asym.id A
_struct_asym.entity_id 1
loop_
_atom_site.group_PDB
_atom_site.id
_atom_site.type_symbol
_atom_site.label_atom_id
_atom_site.label_comp_id
_atom_site.label_asym_id
_atom_site.label_entity_id
_atom_site.label_seq_id
_atom_site.auth_asym_id
_atom_site.auth_seq_id
_atom_site.Cartn_x
_atom_site.Cartn_y
_atom_site.Cartn_z
ATOM 1 C CA ALA A 1 1 A 1 1.0 2.0 3.0
"""
        )
        convert = _cif(
            """
data_NEW
_entity.id 1
_entity.type polymer
_entity.pdbx_description 'Convert name'
_entity_poly.entity_id 1
_entity_poly.type 'polypeptide(L)'
_entity_poly.pdbx_seq_one_letter_code AAA
_struct_asym.id A
_struct_asym.entity_id 1
loop_
_atom_site.group_PDB
_atom_site.id
_atom_site.type_symbol
_atom_site.label_atom_id
_atom_site.label_comp_id
_atom_site.label_asym_id
_atom_site.label_entity_id
_atom_site.label_seq_id
_atom_site.auth_asym_id
_atom_site.auth_seq_id
_atom_site.Cartn_x
_atom_site.Cartn_y
_atom_site.Cartn_z
ATOM 1 C CA ALA A 1 1 A 1 10.0 20.0 30.0
ATOM 2 C CA ALA A 1 2 A 2 11.0 21.0 31.0
"""
        )
        with tempfile.TemporaryDirectory() as tmp:
            archive_path = os.path.join(tmp, "old.cif")
            convert_path = os.path.join(tmp, "new.cif")
            archive.write_file(archive_path)
            convert.write_file(convert_path)
            recovered = recover.recover_files(convert_path, archive_path, archive_path)
        self.assertTrue(recovered["affected"])
        block = recovered["doc"][0]
        self.assertEqual(block.find_value("_entity.pdbx_description").strip().strip("'\""), "Archive name")
        self.assertEqual(set(recovered["copied"]), {"_atom_site"})
        self.assertEqual(recover.fingerprint_block(block)["n_atoms"], 2)

    def test_remapped_entity_ids_keep_archive_tables(self):
        archive = _cif(
            """
data_OLD
loop_
_entity.id
_entity.type
_entity.pdbx_description
1 polymer 'Csm3'
2 polymer 'PSF1'
loop_
_struct_asym.id
_struct_asym.entity_id
A 2
B 1
_entity_poly.entity_id 2
_entity_poly.type 'polypeptide(L)'
_entity_poly.pdbx_seq_one_letter_code MYGDLG
loop_
_atom_site.group_PDB
_atom_site.id
_atom_site.type_symbol
_atom_site.label_atom_id
_atom_site.label_comp_id
_atom_site.label_asym_id
_atom_site.label_entity_id
_atom_site.label_seq_id
_atom_site.auth_asym_id
_atom_site.auth_seq_id
_atom_site.Cartn_x
_atom_site.Cartn_y
_atom_site.Cartn_z
ATOM 1 C CA MET A 2 1 A 1 1.0 2.0 3.0
"""
        )
        convert = _cif(
            """
data_NEW
loop_
_entity.id
_entity.type
_entity.pdbx_description
1 polymer 'PSF1'
2 polymer 'Csm3'
loop_
_struct_asym.id
_struct_asym.entity_id
A 1
B 2
_entity_poly.entity_id 1
_entity_poly.type 'polypeptide(L)'
_entity_poly.pdbx_seq_one_letter_code MYGDLG
loop_
_atom_site.group_PDB
_atom_site.id
_atom_site.type_symbol
_atom_site.label_atom_id
_atom_site.label_comp_id
_atom_site.label_asym_id
_atom_site.label_entity_id
_atom_site.label_seq_id
_atom_site.auth_asym_id
_atom_site.auth_seq_id
_atom_site.Cartn_x
_atom_site.Cartn_y
_atom_site.Cartn_z
ATOM 1 C CA MET A 1 1 A 1 10.0 20.0 30.0
ATOM 2 C CA TYR A 1 2 A 2 11.0 21.0 31.0
"""
        )
        self.assertTrue(recover.entity_numbering_incompatible(archive[0], convert[0]))
        with tempfile.TemporaryDirectory() as tmp:
            archive_path = os.path.join(tmp, "old.cif")
            convert_path = os.path.join(tmp, "new.cif")
            archive.write_file(archive_path)
            convert.write_file(convert_path)
            recovered = recover.recover_files(convert_path, archive_path, archive_path)
        block = recovered["doc"][0]
        names = [
            value.strip().strip("'\"")
            for value in block.find_values("_entity.pdbx_description")
        ]
        self.assertEqual(names, ["Csm3", "PSF1"])
        self.assertEqual(list(block.find_values("_struct_asym.entity_id")), ["2", "1"])
        self.assertEqual(list(block.find_values("_atom_site.label_entity_id")), ["2", "2"])
        self.assertEqual(recover.fingerprint_block(block)["n_atoms"], 2)
        self.assertIn("_atom_site", recovered["copied"])
        self.assertNotIn("_entity", recovered["copied"])
        self.assertNotIn("_struct_asym", recovered["copied"])
        self.assertNotIn("_entity_poly", recovered["copied"])



@unittest.skipUnless(
    os.path.isfile(os.path.join(REAL_DIR, "D_1292161768_model-upload-convert_P1.cif.V3")),
    "D_1292161768 local package not present",
)
class RecoverD1292161768Tests(unittest.TestCase):
    def test_real_rollback_package(self):
        convert = os.path.join(REAL_DIR, "D_1292161768_model-upload-convert_P1.cif.V3")
        archive = os.path.join(REAL_DIR, "D_1292161768_model_P1.cif.V1")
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
        block = recovered["doc"][0]
        self.assertEqual(_desc(block, "1"), "DNA gyrase subunit B")
        self.assertTrue(block.find_values("_entity_src_gen.entity_id"))
        self.assertTrue(block.find_values("_em_entity_assembly.id"))
        self.assertIn("_atom_site", recovered["copied"])
        self.assertIn("_entity_poly", recovered["copied"])
        self.assertIn("_entity_poly_seq", recovered["copied"])
        self.assertIn("_pdbx_poly_seq_scheme", recovered["copied"])
        self.assertNotIn("_entity", recovered["copied"])
        self.assertNotIn("_struct_asym", recovered["copied"])
        self.assertFalse(recover.entity_numbering_incompatible(
            recover._require_gemmi().cif.read(archive)[0],
            recover._require_gemmi().cif.read(convert)[0],
        ))


@unittest.skipUnless(
    os.path.isfile(os.path.join(REAL_1757, "D_1292161757_model-upload-convert_P1.cif.V4")),
    "D_1292161757 local package not present",
)
class RecoverD1292161757Tests(unittest.TestCase):
    def test_remapped_entities_keep_archive_tables(self):
        convert = os.path.join(REAL_1757, "D_1292161757_model-upload-convert_P1.cif.V4")
        archive = os.path.join(REAL_1757, "D_1292161757_model_P1.cif.V1")
        recovered = recover.recover_files(convert, archive, archive)
        self.assertTrue(recovered["affected"])
        self.assertEqual(recovered["convert_fp"]["n_atoms"], 54850)
        self.assertEqual(recovered["archive_fp"]["n_atoms"], 54888)
        self.assertEqual(recovered["recovered_fp"]["n_atoms"], 54850)
        block = recovered["doc"][0]
        self.assertEqual(_desc(block, "1"), "Chromosome segregation in meiosis protein 3")
        self.assertIn("_atom_site", recovered["copied"])
        self.assertNotIn("_entity", recovered["copied"])
        self.assertNotIn("_struct_asym", recovered["copied"])
        self.assertNotIn("_entity_poly", recovered["copied"])
        archive_map = recover.chain_entity_map(recover._require_gemmi().cif.read(archive)[0])
        chain_a = list(block.find_values("_atom_site.label_asym_id"))
        entity_ids = list(block.find_values("_atom_site.label_entity_id"))
        self.assertTrue(chain_a)
        for chain, entity_id in zip(chain_a, entity_ids):
            if chain == "A":
                self.assertEqual(str(entity_id), archive_map["A"])
                break
        else:
            self.fail("no chain A in recovered atom_site")


@unittest.skipUnless(
    os.path.isfile(os.path.join(REAL_1998, "D_1292161998_model-upload-convert_P1.cif.V2")),
    "D_1292161998 local package not present",
)
class RecoverD1292161998Tests(unittest.TestCase):
    def test_matching_entities_keep_archive_names(self):
        convert = os.path.join(REAL_1998, "D_1292161998_model-upload-convert_P1.cif.V2")
        archive = os.path.join(REAL_1998, "D_1292161998_model_P1.cif.V1")
        recovered = recover.recover_files(convert, archive, archive)
        self.assertTrue(recovered["affected"])
        self.assertEqual(recovered["convert_fp"]["n_atoms"], 43060)
        self.assertEqual(recovered["archive_fp"]["n_atoms"], 43061)
        self.assertEqual(recovered["recovered_fp"]["n_atoms"], 43060)
        block = recovered["doc"][0]
        self.assertEqual(_desc(block, "3"), "DNA replication licensing factor MCM4")
        self.assertIn("_atom_site", recovered["copied"])
        self.assertNotIn("_entity", recovered["copied"])
        self.assertNotIn("_struct_asym", recovered["copied"])
        self.assertNotIn("_entity_poly", recovered["copied"])
        self.assertNotIn("_struct_conn", recovered["copied"])


if __name__ == "__main__":
    unittest.main()

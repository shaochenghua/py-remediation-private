#!/usr/bin/env python3
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import inspect_based_on_previous_coords as inspect  # noqa: E402


def _atom_cif(name, rows):
    lines = [
        "data_%s" % name,
        "loop_",
        "_atom_site.group_PDB",
        "_atom_site.id",
        "_atom_site.type_symbol",
        "_atom_site.label_atom_id",
        "_atom_site.label_comp_id",
        "_atom_site.label_asym_id",
        "_atom_site.label_seq_id",
        "_atom_site.auth_asym_id",
        "_atom_site.auth_seq_id",
        "_atom_site.Cartn_x",
        "_atom_site.Cartn_y",
        "_atom_site.Cartn_z",
    ]
    for index, (seq, x, y, z) in enumerate(rows, start=1):
        lines.append(
            "ATOM %s C CA ALA A %s A %s %s %s %s" % (index, seq, seq, x, y, z)
        )
    lines.append("#")
    return "\n".join(lines) + "\n"


def _write(tmp, name, rows):
    path = os.path.join(tmp, name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(_atom_cif(name.split(".")[0], rows))
    return path


OLD_ROWS = [(10, 1.0, 2.0, 3.0), (11, 4.0, 5.0, 6.0), (12, 7.0, 8.0, 9.0)]
CONVERT_ROWS = [(1, 10.0, 20.0, 30.0), (2, 11.0, 21.0, 31.0), (3, 12.0, 22.0, 32.0)]


class InspectAtomSiteTests(unittest.TestCase):
    def test_rollback_keeps_v1_identities(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = _write(tmp, "old.cif", OLD_ROWS)
            convert = _write(tmp, "convert.cif", CONVERT_ROWS)
            current = _write(tmp, "archive.cif", OLD_ROWS)
            result = inspect.inspect_local_files(convert, current, old)
        self.assertEqual(result["verdict"], "AFFECTED")
        self.assertEqual(result["action"], "recover")
        self.assertEqual(result["n_old_only_in_current"], "3")
        self.assertEqual(result["n_convert_only_in_current"], "0")

    def test_current_is_convert(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = _write(tmp, "old.cif", OLD_ROWS)
            convert = _write(tmp, "convert.cif", CONVERT_ROWS)
            result = inspect.inspect_local_files(convert, convert, old)
        self.assertEqual(result["verdict"], "NOT_AFFECTED")
        self.assertEqual(result["action"], "skip")

    def test_annotated_convert_still_not_affected(self):
        shifted = [(seq, x + 0.2, y + 0.2, z + 0.2) for seq, x, y, z in CONVERT_ROWS]
        with tempfile.TemporaryDirectory() as tmp:
            old = _write(tmp, "old.cif", OLD_ROWS)
            convert = _write(tmp, "convert.cif", CONVERT_ROWS)
            current = _write(tmp, "archive.cif", shifted)
            result = inspect.inspect_local_files(convert, current, old)
        self.assertEqual(result["verdict"], "NOT_AFFECTED")
        self.assertEqual(result["n_convert_only_in_current"], "3")
        self.assertEqual(result["n_old_only_in_current"], "0")

    def test_annotated_v1_still_affected(self):
        shifted = [(seq, x + 0.2, y + 0.2, z + 0.2) for seq, x, y, z in OLD_ROWS]
        with tempfile.TemporaryDirectory() as tmp:
            old = _write(tmp, "old.cif", OLD_ROWS)
            convert = _write(tmp, "convert.cif", CONVERT_ROWS)
            current = _write(tmp, "archive.cif", shifted)
            result = inspect.inspect_local_files(convert, current, old)
        self.assertEqual(result["verdict"], "AFFECTED")
        self.assertEqual(result["n_old_only_in_current"], "3")

    def test_same_identities_coords_follow_convert(self):
        old_rows = [(1, 1.0, 2.0, 3.0), (2, 4.0, 5.0, 6.0), (3, 7.0, 8.0, 9.0)]
        convert_rows = [(1, 10.0, 20.0, 30.0), (2, 11.0, 21.0, 31.0), (3, 12.0, 22.0, 32.0)]
        current_rows = [(1, 10.1, 20.1, 30.1), (2, 11.1, 21.1, 31.1), (3, 12.1, 22.1, 32.1)]
        with tempfile.TemporaryDirectory() as tmp:
            old = _write(tmp, "old.cif", old_rows)
            convert = _write(tmp, "convert.cif", convert_rows)
            current = _write(tmp, "archive.cif", current_rows)
            result = inspect.inspect_local_files(convert, current, old)
        self.assertEqual(result["verdict"], "NOT_AFFECTED")
        self.assertGreaterEqual(int(result["votes_convert"]), 3)

    def test_same_identities_coords_follow_v1(self):
        old_rows = [(1, 1.0, 2.0, 3.0), (2, 4.0, 5.0, 6.0), (3, 7.0, 8.0, 9.0)]
        convert_rows = [(1, 10.0, 20.0, 30.0), (2, 11.0, 21.0, 31.0), (3, 12.0, 22.0, 32.0)]
        current_rows = [(1, 1.1, 2.1, 3.1), (2, 4.1, 5.1, 6.1), (3, 7.1, 8.1, 9.1)]
        with tempfile.TemporaryDirectory() as tmp:
            old = _write(tmp, "old.cif", old_rows)
            convert = _write(tmp, "convert.cif", convert_rows)
            current = _write(tmp, "archive.cif", current_rows)
            result = inspect.inspect_local_files(convert, current, old)
        self.assertEqual(result["verdict"], "AFFECTED")
        self.assertGreaterEqual(int(result["votes_old"]), 3)

    def test_extra_v1_atoms_missing_from_current_is_not_affected(self):
        convert_rows = OLD_ROWS[:2]
        with tempfile.TemporaryDirectory() as tmp:
            old = _write(tmp, "old.cif", OLD_ROWS)
            convert = _write(tmp, "convert.cif", convert_rows)
            current = _write(tmp, "archive.cif", convert_rows)
            result = inspect.inspect_local_files(convert, current, old)
        self.assertEqual(result["verdict"], "NOT_AFFECTED")
        self.assertEqual(result["n_old_only"], "1")
        self.assertEqual(result["n_old_only_in_current"], "0")


if __name__ == "__main__":
    unittest.main()

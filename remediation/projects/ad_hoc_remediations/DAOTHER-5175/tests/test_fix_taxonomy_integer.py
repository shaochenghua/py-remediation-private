#!/usr/bin/env python3
"""Tests for DAOTHER-5175 taxonomy ID splitting."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

import gemmi  # noqa: E402

from fix_taxonomy_integer import (  # noqa: E402
    comma_separated_integers,
    fix_cif_file,
    fix_document,
    is_non_numeric_tax_id,
    split_companion_value,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _category_rows(block, category: str):
    cat = block.get_mmcif_category(f"_{category}.")
    if not cat:
        return []
    keys = list(cat.keys())
    n_rows = len(cat[keys[0]])
    rows = []
    for i in range(n_rows):
        rows.append({key: cat[key][i] for key in keys})
    return rows


def _read_fixed(path: Path):
    gemmi_mod = gemmi
    with tempfile.NamedTemporaryFile(suffix=".cif", delete=False) as handle:
        out = Path(handle.name)
    try:
        changed, details = fix_cif_file(gemmi_mod, str(path), output_path=str(out))
        doc = gemmi.cif.read(str(out))
        return changed, details, doc[0]
    finally:
        out.unlink(missing_ok=True)


class TestHelpers(unittest.TestCase):
    def test_comma_separated_integers(self):
        self.assertEqual(comma_separated_integers("9606,9823"), ["9606", "9823"])
        self.assertEqual(comma_separated_integers("10090, 9606"), ["10090", "9606"])
        self.assertEqual(comma_separated_integers("1306,9606"), ["1306", "9606"])
        self.assertIsNone(comma_separated_integers("9606"))
        self.assertIsNone(comma_separated_integers("?"))
        self.assertIsNone(comma_separated_integers("PLASMID"))
        self.assertIsNone(comma_separated_integers("9606, plasmid"))

    def test_non_numeric(self):
        self.assertFalse(is_non_numeric_tax_id("9606"))
        self.assertFalse(is_non_numeric_tax_id("9606,9823"))
        self.assertFalse(is_non_numeric_tax_id("?"))
        self.assertTrue(is_non_numeric_tax_id("PLASMID"))
        self.assertTrue(is_non_numeric_tax_id("Plasmid"))

    def test_split_companion_leading_comma(self):
        self.assertEqual(split_companion_value(", human", 2), ["?", "human"])
        self.assertEqual(
            split_companion_value("Streptococcus, Homo", 2),
            ["Streptococcus", "Homo"],
        )
        self.assertEqual(
            split_companion_value("Streptococcus sp., Homo sapiens", 2),
            ["Streptococcus sp.", "Homo sapiens"],
        )
        self.assertEqual(split_companion_value(",", 2), ["?", "?"])
        self.assertEqual(split_companion_value("Homo sapiens", 2), ["Homo sapiens", "Homo sapiens"])


class TestFixtures(unittest.TestCase):
    def test_1ak6_non_loop_split(self):
        changed, details, block = _read_fixed(FIXTURES / "1ak6_current.cif")
        self.assertTrue(changed)
        self.assertEqual(details["taxid_1"], "9606")
        self.assertEqual(details["taxid_2"], "9823")
        rows = _category_rows(block, "entity_src_gen")
        self.assertEqual(len(rows), 2)
        self.assertEqual([r["entity_id"] for r in rows], ["1", "1"])
        self.assertEqual([r["pdbx_src_id"] for r in rows], ["1", "2"])
        self.assertEqual(
            [r["pdbx_gene_src_ncbi_taxonomy_id"] for r in rows],
            ["9606", "9823"],
        )
        self.assertEqual(
            [r["pdbx_gene_src_scientific_name"] for r in rows],
            ["Homo sapiens", "Sus scrofa"],
        )
        self.assertEqual([r["gene_src_common_name"] for r in rows], ["human", "pig"])
        self.assertEqual([r["gene_src_genus"] for r in rows], ["Homo", "Sus"])
        self.assertEqual([r["gene_src_species"] for r in rows], ["?", "?"])
        self.assertEqual([r["gene_src_strain"] for r in rows], ["?", "?"])
        self.assertEqual(
            [r["pdbx_host_org_ncbi_taxonomy_id"] for r in rows],
            ["511693", "511693"],
        )
        self.assertEqual(
            [r["pdbx_host_org_scientific_name"] for r in rows],
            ["Escherichia coli BL21", "Escherichia coli BL21"],
        )

    def test_1b2w_two_entities(self):
        changed, details, block = _read_fixed(FIXTURES / "1b2w_current.cif")
        self.assertTrue(changed)
        rows = _category_rows(block, "entity_src_gen")
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            [(r["entity_id"], r["pdbx_src_id"]) for r in rows],
            [("1", "1"), ("1", "2"), ("2", "1"), ("2", "2")],
        )
        self.assertEqual(
            [r["pdbx_gene_src_ncbi_taxonomy_id"] for r in rows],
            ["10090", "9606", "10090", "9606"],
        )
        self.assertEqual(
            [r["pdbx_gene_src_scientific_name"] for r in rows],
            ["Mus musculus", "Homo sapiens", "Mus musculus", "Homo sapiens"],
        )

    def test_1ibx_leading_comma_and_plasmid_vector_type(self):
        changed, _details, block = _read_fixed(FIXTURES / "1ibx_current.cif")
        self.assertTrue(changed)
        rows = _category_rows(block, "entity_src_gen")
        self.assertEqual(len(rows), 3)
        self.assertEqual(
            [(r["entity_id"], r["pdbx_src_id"]) for r in rows],
            [("1", "1"), ("2", "1"), ("2", "2")],
        )
        self.assertEqual(rows[0]["pdbx_gene_src_ncbi_taxonomy_id"], "9606")
        self.assertEqual(rows[1]["pdbx_gene_src_ncbi_taxonomy_id"], "1306")
        self.assertEqual(rows[2]["pdbx_gene_src_ncbi_taxonomy_id"], "9606")
        self.assertEqual(rows[1]["pdbx_gene_src_scientific_name"], "Streptococcus sp.")
        self.assertEqual(rows[2]["pdbx_gene_src_scientific_name"], "Homo sapiens")
        self.assertEqual(rows[1]["gene_src_common_name"], "?")
        self.assertEqual(rows[2]["gene_src_common_name"], "human")
        self.assertEqual(rows[1]["gene_src_genus"], "Streptococcus")
        self.assertEqual(rows[2]["gene_src_genus"], "Homo")
        self.assertEqual(rows[1]["gene_src_species"], "?")
        self.assertEqual(rows[2]["gene_src_species"], "?")
        self.assertEqual(rows[1]["pdbx_gene_src_gene"], "DFF45")
        self.assertEqual(rows[2]["pdbx_gene_src_gene"], "DFF45")
        self.assertTrue(all(r["pdbx_host_org_vector_type"] == "PLASMID" for r in rows))
        self.assertTrue(
            all(r["pdbx_gene_src_ncbi_taxonomy_id"] != "PLASMID" for r in rows)
        )

    def test_1bvl_split_both_entities(self):
        changed, _details, block = _read_fixed(FIXTURES / "1bvl_current.cif")
        self.assertTrue(changed)
        rows = _category_rows(block, "entity_src_gen")
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            [r["pdbx_gene_src_ncbi_taxonomy_id"] for r in rows],
            ["9606", "10090", "9606", "10090"],
        )
        self.assertEqual(
            [r["pdbx_gene_src_scientific_name"] for r in rows],
            [
                "Homo sapiens",
                "Mus musculus",
                "Homo sapiens",
                "Mus musculus",
            ],
        )
        self.assertTrue(all(r["pdbx_host_org_vector_type"] == "PLASMID" for r in rows))

    def test_2g9j_semicolon_and_apostrophe(self):
        changed, _details, block = _read_fixed(FIXTURES / "2g9j_current.cif")
        self.assertTrue(changed)
        rows = _category_rows(block, "entity_src_gen")
        self.assertEqual(len(rows), 3)
        self.assertEqual(
            [(r["entity_id"], r["pdbx_src_id"]) for r in rows],
            [("1", "1"), ("2", "1"), ("2", "2")],
        )
        self.assertEqual(rows[0]["pdbx_gene_src_ncbi_taxonomy_id"], "10116")
        self.assertEqual(rows[1]["pdbx_gene_src_ncbi_taxonomy_id"], "10116")
        self.assertEqual(rows[2]["pdbx_gene_src_ncbi_taxonomy_id"], "4932")
        self.assertEqual(rows[1]["pdbx_gene_src_scientific_name"], "Rattus norvegicus")
        self.assertEqual(rows[2]["pdbx_gene_src_scientific_name"], "Saccharomyces cerevisiae")
        self.assertEqual(rows[1]["gene_src_common_name"], "Norway rat")
        self.assertEqual(rows[2]["gene_src_common_name"], "baker's yeast")
        self.assertEqual(rows[1]["gene_src_genus"], "Rattus")
        self.assertEqual(rows[2]["gene_src_genus"], "Saccharomyces")
        # Commas in plasmid_name are not a tax-ID split and must be copied as-is.
        self.assertIn("pET3a", rows[1]["plasmid_name"])
        self.assertEqual(rows[1]["plasmid_name"], rows[2]["plasmid_name"])

    def test_no_change_when_already_integer(self):
        text = """data_OK
loop_
_entity_src_gen.entity_id
_entity_src_gen.pdbx_src_id
_entity_src_gen.pdbx_gene_src_scientific_name
_entity_src_gen.pdbx_gene_src_ncbi_taxonomy_id
1 1 'Homo sapiens' 9606
#
"""
        doc = gemmi.cif.read_string(text)
        changed, details = fix_document(doc)
        self.assertFalse(changed)
        self.assertEqual(details["rows_split"], 0)


class TestOtherCategories(unittest.TestCase):
    def test_entity_src_nat(self):
        text = """data_NAT
loop_
_entity_src_nat.entity_id
_entity_src_nat.pdbx_src_id
_entity_src_nat.pdbx_organism_scientific
_entity_src_nat.pdbx_ncbi_taxonomy_id
_entity_src_nat.common_name
1 1 'Homo sapiens, Mus musculus' 9606,10090 'human, mouse'
#
"""
        doc = gemmi.cif.read_string(text)
        changed, details = fix_document(doc)
        self.assertTrue(changed)
        self.assertIn("entity_src_nat", details["categories_changed"])
        rows = _category_rows(doc[0], "entity_src_nat")
        self.assertEqual(len(rows), 2)
        self.assertEqual([r["pdbx_src_id"] for r in rows], ["1", "2"])
        self.assertEqual([r["pdbx_ncbi_taxonomy_id"] for r in rows], ["9606", "10090"])
        self.assertEqual(
            [r["pdbx_organism_scientific"] for r in rows],
            ["Homo sapiens", "Mus musculus"],
        )
        self.assertEqual([r["common_name"] for r in rows], ["human", "mouse"])

    def test_pdbx_entity_src_syn(self):
        text = """data_SYN
loop_
_pdbx_entity_src_syn.entity_id
_pdbx_entity_src_syn.pdbx_src_id
_pdbx_entity_src_syn.organism_scientific
_pdbx_entity_src_syn.ncbi_taxonomy_id
1 1 'Homo sapiens, synthetic construct' '9606, 32630'
#
"""
        doc = gemmi.cif.read_string(text)
        changed, details = fix_document(doc)
        self.assertTrue(changed)
        self.assertIn("pdbx_entity_src_syn", details["categories_changed"])
        rows = _category_rows(doc[0], "pdbx_entity_src_syn")
        self.assertEqual(len(rows), 2)
        self.assertEqual([r["ncbi_taxonomy_id"] for r in rows], ["9606", "32630"])
        self.assertEqual(
            [r["organism_scientific"] for r in rows],
            ["Homo sapiens", "synthetic construct"],
        )

    def test_host_tax_id_split(self):
        text = """data_HOST
loop_
_entity_src_gen.entity_id
_entity_src_gen.pdbx_src_id
_entity_src_gen.pdbx_gene_src_ncbi_taxonomy_id
_entity_src_gen.pdbx_host_org_scientific_name
_entity_src_gen.pdbx_host_org_ncbi_taxonomy_id
1 1 9606 'Escherichia coli, Homo sapiens' 562,9606
#
"""
        doc = gemmi.cif.read_string(text)
        changed, _details = fix_document(doc)
        self.assertTrue(changed)
        rows = _category_rows(doc[0], "entity_src_gen")
        self.assertEqual(len(rows), 2)
        self.assertEqual([r["pdbx_gene_src_ncbi_taxonomy_id"] for r in rows], ["9606", "9606"])
        self.assertEqual(
            [r["pdbx_host_org_ncbi_taxonomy_id"] for r in rows],
            ["562", "9606"],
        )
        self.assertEqual(
            [r["pdbx_host_org_scientific_name"] for r in rows],
            ["Escherichia coli", "Homo sapiens"],
        )


if __name__ == "__main__":
    unittest.main()

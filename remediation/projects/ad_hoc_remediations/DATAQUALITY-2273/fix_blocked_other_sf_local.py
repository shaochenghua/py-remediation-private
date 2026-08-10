#!/usr/bin/env python3
"""
One-off local fixes for DATAQUALITY-2273 blocked_other SF files that are
recoverable in place (1qlb, 2izq). Writes V2 next to V1.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import gemmi

HERE = Path(__file__).resolve().parent
BLOCKED = HERE / "blocked_other"

# Patterns for 2izq: index_l=0 glued to intensity, e.g. "01020430." -> "0 1020430."
GLUED_ZERO_RE = re.compile(
    r"^(?P<prefix>1 1 1\s+\S+\s+\S+\s+)0(?P<intensity>\d+\.\S*)(?P<rest>\s+\S+\s+\S+)\s*$"
)


def write_cif(doc: gemmi.cif.Document, output_path: Path) -> None:
    try:
        opts = gemmi.cif.WriteOptions()
        if hasattr(opts, "prefer_pairs"):
            opts.prefer_pairs = True
        doc.write_file(str(output_path), opts)
    except TypeError:
        style = getattr(gemmi.cif.Style, "Pdbx", None) or gemmi.cif.Style.Simple
        doc.write_file(str(output_path), style)


def rebuild_contiguous(input_path: Path, output_path: Path) -> None:
    doc = gemmi.cif.read(str(input_path))
    old = doc[0]
    new_doc = gemmi.cif.Document()
    new_block = new_doc.add_new_block(old.name)
    for name in old.get_mmcif_category_names():
        new_block.set_mmcif_category(name, old.get_mmcif_category(name))
    write_cif(new_doc, output_path)


def fix_1qlb(v1: Path, v2: Path) -> None:
    """Restore mangled _refln loop tags; drop junk footer; rebuild contiguous."""
    lines = v1.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # After _refln.index_l, insert missing tags instead of mangled data rows
        if stripped == "_refln.index_l":
            out.append(line if line.endswith("\n") else line + "\n")
            i += 1
            # Consume the three mangled tag-as-data lines
            expected = [
                "_refln.F_meas_au",
                "_refln.F_meas_sigma_au",
                "_refln.status",
            ]
            for tag in expected:
                if i >= len(lines):
                    raise RuntimeError(f"1qlb: missing mangled line for {tag}")
                cur = lines[i].strip()
                if not cur.endswith(tag):
                    raise RuntimeError(
                        f"1qlb: expected mangled line ending with {tag}, got {cur!r}"
                    )
                out.append(tag + "\n")
                i += 1
            continue

        if "This file should contain" in stripped:
            i += 1
            continue
        if stripped == "#END OF REFLECTIONS":
            i += 1
            continue

        out.append(line if line.endswith("\n") else line + "\n")
        i += 1

    tmp = v2.with_suffix(v2.suffix + ".tmp")
    tmp.write_text("".join(out), encoding="utf-8")

    # Validate parse, then rewrite contiguous (also fixes split _reflns)
    doc = gemmi.cif.read(str(tmp))
    block = doc[0]
    refln = block.get_mmcif_category("_refln.")
    nrows = len(next(iter(refln.values())))
    print(f"1qlb: parsed OK, _refln rows={nrows}")
    rebuild_contiguous(tmp, v2)
    tmp.unlink(missing_ok=True)

    # Re-validate V2
    doc2 = gemmi.cif.read(str(v2))
    refln2 = doc2[0].get_mmcif_category("_refln.")
    nrows2 = len(next(iter(refln2.values())))
    print(f"1qlb: wrote {v2.name} ({v2.stat().st_size} bytes), _refln rows={nrows2}")


def fix_2izq(v1: Path, v2: Path) -> None:
    """Un-glue index_l=0 from intensity on three rows; rebuild contiguous."""
    lines = v1.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    fixed = 0
    out: list[str] = []
    for line in lines:
        stripped = line.rstrip("\n")
        if stripped.strip() == "#END OF REFLECTIONS":
            continue
        m = GLUED_ZERO_RE.match(stripped)
        if m:
            new_line = (
                f"{m.group('prefix')}0 {m.group('intensity')}{m.group('rest')}\n"
            )
            print(f"2izq: fix {stripped!r}")
            print(f"   -> {new_line.rstrip()!r}")
            out.append(new_line)
            fixed += 1
        else:
            out.append(line if line.endswith("\n") else line + "\n")

    if fixed != 3:
        raise RuntimeError(f"2izq: expected to fix 3 glued rows, fixed {fixed}")

    tmp = v2.with_suffix(v2.suffix + ".tmp")
    tmp.write_text("".join(out), encoding="utf-8")

    doc = gemmi.cif.read(str(tmp))
    refln = doc[0].get_mmcif_category("_refln.")
    nrows = len(next(iter(refln.values())))
    print(f"2izq: parsed OK, _refln rows={nrows}")
    rebuild_contiguous(tmp, v2)
    tmp.unlink(missing_ok=True)

    doc2 = gemmi.cif.read(str(v2))
    refln2 = doc2[0].get_mmcif_category("_refln.")
    nrows2 = len(next(iter(refln2.values())))
    print(f"2izq: wrote {v2.name} ({v2.stat().st_size} bytes), _refln rows={nrows2}")


def main() -> int:
    qlb_v1 = BLOCKED / "D_1290004041_sf_P1.cif.V1"
    qlb_v2 = BLOCKED / "D_1290004041_sf_P1.cif.V2"
    izq_v1 = BLOCKED / "D_1290029500_sf_P1.cif.V1"
    izq_v2 = BLOCKED / "D_1290029500_sf_P1.cif.V2"

    fix_1qlb(qlb_v1, qlb_v2)
    fix_2izq(izq_v1, izq_v2)
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

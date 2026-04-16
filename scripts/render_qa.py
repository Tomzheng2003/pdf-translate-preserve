#!/usr/bin/env python3
"""Render selected pages of a PDF to PNG for visual QA.

Usage:
    python3 render_qa.py file.pdf [page_index ...]

If no page indices are given, renders all pages. Writes `_qa_<stem>_pN.png`
next to the current working directory.
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    import fitz  # PyMuPDF
except ImportError:
    print("ERROR: PyMuPDF not installed. Run: pip install pymupdf", file=sys.stderr)
    sys.exit(1)


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    pdf_path = sys.argv[1]
    pages = [int(p) for p in sys.argv[2:]] if len(sys.argv) > 2 else None

    doc = fitz.open(pdf_path)
    stem = Path(pdf_path).stem
    indices = pages if pages is not None else list(range(len(doc)))
    for i in indices:
        if i < 0 or i >= len(doc):
            print(f"  skip p{i} (out of range 0..{len(doc)-1})")
            continue
        pix = doc[i].get_pixmap(dpi=110)
        out = f"_qa_{stem}_p{i}.png"
        pix.save(out)
        print(f"wrote {out}")
    doc.close()


if __name__ == "__main__":
    main()

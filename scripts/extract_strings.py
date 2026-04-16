#!/usr/bin/env python3
"""Extract text spans from one or more PDFs for translation.

Usage:
    python3 extract_strings.py input1.pdf [input2.pdf ...]

Outputs (written to the current working directory):
    strings.txt  — tab-separated `index <TAB> text`, deduped, one per line.
    spans.json   — per-span metadata consumed by apply_translation.py.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    import fitz  # PyMuPDF
except ImportError:
    print("ERROR: PyMuPDF not installed. Run: pip install pymupdf", file=sys.stderr)
    sys.exit(1)


def extract(pdf_paths: list[str]) -> tuple[dict, list[str]]:
    all_spans: dict[str, list[dict]] = {}
    seen: dict[str, None] = {}
    order: list[str] = []

    for pdf_path in pdf_paths:
        if not Path(pdf_path).exists():
            print(f"ERROR: {pdf_path} not found", file=sys.stderr)
            sys.exit(1)
        doc = fitz.open(pdf_path)
        pages = []
        for page in doc:
            page_spans = []
            raw = page.get_text("dict")
            for block in raw["blocks"]:
                if block["type"] != 0:
                    continue
                for line in block["lines"]:
                    for span in line["spans"]:
                        text = span["text"]
                        stripped = text.strip()
                        if not stripped:
                            continue
                        page_spans.append({
                            "bbox": span["bbox"],
                            "size": span["size"],
                            "font": span["font"],
                            "color": span["color"],
                            "text": text,
                        })
                        if stripped not in seen:
                            seen[stripped] = None
                            order.append(stripped)
            pages.append({
                "width": page.rect.width,
                "height": page.rect.height,
                "spans": page_spans,
            })
        all_spans[pdf_path] = pages
        doc.close()

    return all_spans, order


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    pdfs = sys.argv[1:]
    spans, order = extract(pdfs)

    with open("spans.json", "w", encoding="utf-8") as f:
        json.dump(spans, f, ensure_ascii=False, indent=2)

    with open("strings.txt", "w", encoding="utf-8") as f:
        for i, text in enumerate(order):
            f.write(f"{i}\t{text}\n")

    total_spans = sum(len(p["spans"]) for pages in spans.values() for p in pages)
    total_chars = sum(len(t) for t in order)
    print(f"Extracted {total_spans} spans across {len(pdfs)} PDF(s)")
    print(f"Unique strings: {len(order)}  ({total_chars} chars)")
    print("Wrote: spans.json, strings.txt")


if __name__ == "__main__":
    main()

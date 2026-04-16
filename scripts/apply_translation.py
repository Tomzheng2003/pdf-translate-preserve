#!/usr/bin/env python3
"""Apply translations back onto PDF(s), preserving layout.

Reads `translations.json` (a flat dict {source: target}) from the current
working directory and overlays translated text at the exact bbox of each
matched span. Also produces a side-by-side bilingual PDF for cross-checking.

Usage:
    python3 apply_translation.py input1.pdf [input2.pdf ...] [--suffix _CN]

Outputs (next to each input):
    <name>_CN.pdf          — translated-only
    <name>_bilingual.pdf   — original (left) + translated (right)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

try:
    import fitz  # PyMuPDF
except ImportError:
    print("ERROR: PyMuPDF not installed. Run: pip install pymupdf", file=sys.stderr)
    sys.exit(1)

CJK_FONT_CANDIDATES = [
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
]
CJK_FONTNAME = "zhfont"


def find_cjk_font() -> str | None:
    for p in CJK_FONT_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


def rgb_from_int(c: int) -> tuple[float, float, float]:
    return (((c >> 16) & 255) / 255.0,
            ((c >> 8) & 255) / 255.0,
            (c & 255) / 255.0)


def is_light_color(c: int) -> bool:
    r = (c >> 16) & 255
    g = (c >> 8) & 255
    b = c & 255
    return 0.299 * r + 0.587 * g + 0.114 * b > 180


def insert_translated(page, bbox, text: str, size: float, color_rgb,
                      font_file: str | None) -> bool:
    """Try to fit translated text in bbox; expand & shrink progressively."""
    w = bbox.width
    attempts = [
        (fitz.Rect(bbox.x0, bbox.y0 - 1, bbox.x1 + 1, bbox.y1 + 2), size),
        (fitz.Rect(bbox.x0, bbox.y0 - 1, bbox.x1 + w * 0.3, bbox.y1 + 3), size),
        (fitz.Rect(bbox.x0, bbox.y0 - 1, bbox.x1 + w * 0.5, bbox.y1 + 4), size),
        (fitz.Rect(bbox.x0, bbox.y0 - 1, bbox.x1 + w * 0.5, bbox.y1 + 5), size * 0.88),
        (fitz.Rect(bbox.x0, bbox.y0 - 2, bbox.x1 + w * 0.7, bbox.y1 + 6), size * 0.78),
        (fitz.Rect(bbox.x0, bbox.y0 - 2, bbox.x1 + w * 0.9, bbox.y1 + 8), size * 0.68),
        (fitz.Rect(bbox.x0, bbox.y0 - 2, bbox.x1 + w * 1.2, bbox.y1 + 10), size * 0.58),
    ]
    kwargs: dict = dict(color=color_rgb, align=0)
    if font_file:
        kwargs["fontname"] = CJK_FONTNAME
        kwargs["fontfile"] = font_file
    else:
        kwargs["fontname"] = "china-s"
    for rect, s in attempts:
        try:
            rc = page.insert_textbox(rect, text, fontsize=s, **kwargs)
        except Exception as e:
            print(f"  insert_textbox error: {e}", file=sys.stderr)
            return False
        if rc >= 0:
            return True
    big = fitz.Rect(bbox.x0, bbox.y0 - 2, bbox.x1 + w * 2, bbox.y1 + 15)
    page.insert_textbox(big, text, fontsize=max(4, size * 0.5), **kwargs)
    return True


def translate_pdf(src_path: str, dst_path: str, translations: dict,
                  font_file: str | None) -> dict:
    doc = fitz.open(src_path)
    stats = {"replaced": 0, "missed": 0, "missing_keys": set()}
    for page in doc:
        edits = []
        raw = page.get_text("dict")
        for block in raw["blocks"]:
            if block["type"] != 0:
                continue
            for line in block["lines"]:
                for span in line["spans"]:
                    key = span["text"].strip()
                    if not key:
                        continue
                    if key in translations:
                        edits.append({
                            "bbox": fitz.Rect(span["bbox"]),
                            "size": span["size"],
                            "color": span["color"],
                            "text": translations[key],
                        })
                        stats["replaced"] += 1
                    else:
                        stats["missed"] += 1
                        if any(ch.isalpha() for ch in key):
                            stats["missing_keys"].add(key)
        for e in edits:
            fill = (0, 0, 0) if is_light_color(e["color"]) else (1, 1, 1)
            page.add_redact_annot(e["bbox"], fill=fill)
        page.apply_redactions()
        for e in edits:
            insert_translated(page, e["bbox"], e["text"], e["size"],
                              rgb_from_int(e["color"]), font_file)
    doc.save(dst_path, garbage=4, deflate=True)
    doc.close()
    return stats


def make_bilingual(src_path: str, translated_path: str, out_path: str) -> None:
    src = fitz.open(src_path)
    tr = fitz.open(translated_path)
    out = fitz.open()
    gap = 20
    for i in range(len(src)):
        sp = src[i]
        w = sp.rect.width
        h = sp.rect.height
        page = out.new_page(width=w * 2 + gap, height=h)
        page.show_pdf_page(fitz.Rect(0, 0, w, h), src, i)
        page.show_pdf_page(fitz.Rect(w + gap, 0, w * 2 + gap, h), tr, i)
    out.save(out_path, garbage=4, deflate=True)
    out.close()
    src.close()
    tr.close()


def main() -> None:
    args = sys.argv[1:]
    suffix = "_CN"
    if "--suffix" in args:
        i = args.index("--suffix")
        suffix = args[i + 1]
        args = args[:i] + args[i + 2:]
    if not args:
        print(__doc__)
        sys.exit(1)
    if not Path("translations.json").exists():
        print("ERROR: translations.json not found in current directory", file=sys.stderr)
        sys.exit(1)
    with open("translations.json", "r", encoding="utf-8") as f:
        translations = json.load(f)

    font_file = find_cjk_font()
    print(f"CJK font: {font_file or '(fallback: china-s built-in)'}")
    print(f"Loaded {len(translations)} translation entries")

    for src in args:
        if not Path(src).exists():
            print(f"ERROR: {src} not found", file=sys.stderr)
            continue
        base = Path(src).with_suffix("").as_posix()
        zh_path = f"{base}{suffix}.pdf"
        bi_path = f"{base}_bilingual.pdf"

        stats = translate_pdf(src, zh_path, translations, font_file)
        print(f"{src}: replaced={stats['replaced']} missed={stats['missed']}")
        if stats["missing_keys"]:
            print("  Untranslated alphabetic spans (passed through):")
            for k in sorted(stats["missing_keys"]):
                print(f"    · {k!r}")

        make_bilingual(src, zh_path, bi_path)
        print(f"  wrote: {zh_path}")
        print(f"  wrote: {bi_path}")


if __name__ == "__main__":
    main()

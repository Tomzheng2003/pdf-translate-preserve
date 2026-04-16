---
name: pdf-translate-preserve
description: Translate text-layer PDFs while preserving the original layout — images, technical drawings, tables, highlights, colored headers, and callout labels all stay in place. Claude performs the translation inline (no external API, no key required), which lets domain terminology be tuned directly in conversation. Produces both a translated-only PDF and a side-by-side bilingual PDF (original on the left, translation on the right) so downstream readers can cross-check. Use when the user has a tech-pack, spec sheet, BOM, pattern sheet, catalog, user manual, technical drawing, form, or other layout-critical PDF that must be translated without breaking its visual structure, or when commercial PDF translators (Google/DeepL web upload) mangle tables/drawings. Do NOT use for scanned-image PDFs (no text layer) — those need OCR first.
---

# PDF Translate (Preserve Layout)

Translate text-layer PDFs while keeping the original layout intact. Claude is the translator — strings are extracted, presented in conversation for inline translation, and overlaid back onto the original pages.

## When this skill applies

- Source PDF must have a **real text layer** (selectable text). Confirm quickly with `python3 -c "import fitz; d=fitz.open('file.pdf'); print(sum(len(p.get_text()) for p in d))"` — if that prints ~0 the PDF is a scan and this skill will not work.
- Layout-critical documents: garment tech-packs, engineering drawings, spec sheets, BOMs, catalogs, medical/legal forms with tables.
- Any source language → any target. Default path is → Simplified Chinese (built-in CJK font handling).

## Workflow (four steps)

### Step 1 — Extract strings

Run the extract script on the input PDF(s). It emits `strings.txt` (flat numbered unique strings) plus `spans.json` (full per-span metadata used by the apply step).

```bash
python3 scripts/extract_strings.py "input1.pdf" "input2.pdf"
```

Output:
- `strings.txt` — tab-separated `index \t text`, one unique string per line
- `spans.json` — every span with bbox / font size / color (do not edit by hand)

### Step 2 — Translate (Claude does this inline)

**Read `strings.txt` and produce `translations.json`** — a flat JSON dict mapping each source string to its target-language translation.

Translation rules:

1. **Do not include a key for strings that should pass through unchanged.** The apply step only touches keys present in the dict. Pass-through candidates: pure numbers (`40,5`, `19,8`), size codes (`XS`, `S`, `XL`), row labels (`A`, `B`, `K1`), style codes (`WSS26A011007`), dates, units-only strings (`cm`, `mm`, `13mm`), currency amounts.
2. **Translate broken lines independently.** Extraction yields one span per visual line, so a wrapped English sentence becomes 3–5 separate entries. Translate each fragment to a coherent piece in the target language; the reader re-assembles visually because the translated fragments stack at the same positions.
3. **Use domain-appropriate terminology.** For garment/textile: `elastic band → 松紧带`, `neckline → 领口`, `armhole → 袖窿`, `lining → 里料`, `seam allowance → 缝份`, `bra cups → 罩杯垫`, `overlock → 包缝`, `zigzag seam → Z 字缝(人字缝)`. When uncertain, ask the user for factory-preferred terminology before starting.
4. **Keep units in the translated fragment** when they appeared in the original (`0.3 cm wide → 0.3cm 宽`, not `0.3 cm → 0.3 厘米`). Factories expect cm/mm.
5. **Russian and English duplicates**: tech-packs often show the same column header in Russian and English as adjacent spans. Translate both — the output will show two target-language columns, which is harmless.
6. Dedup is **case-sensitive**: `"front"`, `"Front"`, `"FRONT"` are three separate keys.

Write the final JSON to `translations.json` using UTF-8. Example:

```json
{
  "STYLE DESCRIPTION": "款式说明",
  "Fabric: mash": "面料: 网布",
  "elastic band": "松紧带"
}
```

### Step 3 — Apply translations

```bash
python3 scripts/apply_translation.py "input1.pdf" "input2.pdf"
```

For each input PDF the script produces two outputs next to it:
- `<name>_CN.pdf` — translated-only version (same page count as original)
- `<name>_bilingual.pdf` — side-by-side (original left, translated right)

The script does **color-aware redaction**: for each matched span it computes text brightness, fills the redaction rectangle with white for dark text (default) or black for light text (so white-on-dark title bars stay legible). It then overlays the translated text with a system CJK TTF (macOS: STHeiti → PingFang → Hiragino fallbacks; Linux: Noto Sans CJK) or PyMuPDF's built-in `china-s` as last resort. If the translated text overflows the original bbox, it progressively expands the rectangle and shrinks the font size until it fits.

The `_CN` suffix defaults to Simplified Chinese. If the target language is different, pass `--suffix` (e.g. `--suffix _EN`).

### Step 4 — Verify visually

Always render a sample of pages to PNG and inspect them. Translation artifacts (misaligned text, missing labels, white-on-white bugs) are only visible on the rendered page.

```bash
python3 scripts/render_qa.py "input1_CN.pdf" 0 1 2
```

Check:
- Images / technical drawings are intact
- Tables not shifted
- No empty white/black rectangles where translated text should be (→ font-fit failure or color-aware redaction bug)
- Highlighted / colored backgrounds preserved
- Numbers and codes untouched

## Known limitations

- **Embedded raster/vector text** (labels rendered as images or drawing paths, not text spans) cannot be replaced. These appear with zero matches in their area. Point them out to the user when detected.
- **Column headers broken across 2–3 spans** produce choppy translations; fragments stack but may read awkwardly. Acceptable in factory/reference contexts where visual correspondence matters more than grammar.
- **Heavily justified paragraphs** may still overflow after font shrinking. The apply script expands bbox up to ~2× and shrinks font to ~50%; anything beyond that falls back to tiny text.
- **Scanned PDFs** (no text layer) — unsupported; this skill extracts nothing from them.

See [references/troubleshooting.md](references/troubleshooting.md) for specific fix recipes when a page looks wrong.

## Iteration loop

Translation quality often needs a second pass after the user sees the output:

1. User reviews `_CN.pdf`, flags wrong/awkward terms
2. Edit `translations.json` directly (flat dict, easy to grep/replace)
3. Re-run `apply_translation.py` — same command, overwrites outputs
4. Re-render QA pages

Never re-extract after editing `translations.json`. Extraction is idempotent but `spans.json` is only used by the apply step; the translation dict is the single source of truth once populated.

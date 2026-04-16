# Troubleshooting

Fix recipes for specific symptoms you see when rendering the QA page.

## White/black rectangles where text should be

**Symptom**: Translated page shows an empty white (or black) rectangle at the span position, no Chinese visible.

**Cause**: Font-fit failure — the translated text could not fit even at minimum size, OR color-aware redaction picked the wrong fill color.

**Fix A — Font fit**: The translation is too long. Shorten the target text in `translations.json` (pick a terser synonym), then re-run `apply_translation.py`.

**Fix B — Wrong fill color**: If the original was white text on dark background and the bar is now white, the brightness threshold in `is_light_color()` may be wrong for this specific color. Open `apply_translation.py`, lower the threshold from `180` to `150` and re-run.

## Chinese characters render as hollow boxes (tofu)

**Cause**: The chosen font does not cover the characters, or `china-s` fallback hit a char outside Adobe GB1.

**Fix**: Install a Noto CJK font or ensure PingFang/STHeiti is present:
```bash
ls /System/Library/Fonts/*.ttc   # macOS
ls /usr/share/fonts/**/Noto*CJK* # Linux
```
If no CJK TTF exists, install one and it will be auto-detected on next run.

## Translated text overlaps adjacent cells

**Cause**: Progressive bbox expansion pushed into a neighbouring column because the original bbox was tight.

**Fix**: In `apply_translation.py`, reduce the expansion multipliers in `insert_translated()` — change `x1 + w * 0.5` to `x1 + w * 0.2` etc. Trade-off: more font shrinking, less overflow.

## Original text shows through the translation

**Cause**: `add_redact_annot` was not followed by `apply_redactions()`, OR the fill color matched the text color.

**Fix**: Verify the apply script calls `page.apply_redactions()` after adding all redact annots for a page. Check that the fill color for the span's brightness is the inverse of the text color.

## Labels on photographs / drawings do not get replaced

**Cause**: Those labels are not in the PDF text layer — they are either raster (part of an embedded JPEG) or vector paths (drawn as lines, not text). The extractor returns zero spans for them.

**Fix**: Not fixable with this skill. Options:
1. Note the untranslated labels in the delivery message so the user knows.
2. Ask the user to request a new source PDF from the client with text layers.
3. Use Illustrator / Inkscape to manually edit these if critical.

## `replaced=0` or very low count

**Cause**: Dict key mismatch. Usually whitespace or case differs between the dict and the spans.

**Fix**: Re-generate `strings.txt` with `extract_strings.py`, diff it against the keys in `translations.json`:
```bash
python3 -c "import json; d=json.load(open('translations.json')); [print(repr(k)) for k in d]" > keys.txt
cut -f2 strings.txt > sources.txt
diff keys.txt sources.txt
```

Keys must match the **stripped** span text exactly, including punctuation and internal whitespace.

## Extraction finds zero spans

**Cause**: The PDF is a scanned image, not a text-layer PDF.

**Check**:
```bash
python3 -c "import fitz; d=fitz.open('file.pdf'); print(sum(len(p.get_text()) for p in d))"
```
If this prints `0` or near-zero, the PDF is a scan. This skill cannot handle it. Suggest OCR with `ocrmypdf file.pdf file_ocr.pdf` first, then retry.

## Side-by-side bilingual page is cut off

**Cause**: The source page is wider than US letter and the bilingual page (2× width + gap) exceeds viewer limits.

**Fix**: Either view at reduced zoom, or switch to a top/bottom stacked layout by editing `make_bilingual()` in `apply_translation.py`: new_page height = `h * 2 + gap`, and place the translated page at `(0, h + gap, w, h * 2 + gap)`.

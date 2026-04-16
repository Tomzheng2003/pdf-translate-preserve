# pdf-translate-preserve

A [Claude Code](https://claude.com/claude-code) Skill for translating text-layer PDFs while preserving layout — images, technical drawings, tables, highlights, colored headers, and callout labels all stay in place.

Built originally for translating garment tech-packs (English/Russian → Simplified Chinese) for Chinese factories, but works for any layout-critical PDF: spec sheets, BOMs, engineering drawings, product catalogs, user manuals, forms.

Claude does the translation inline (no external API, no key) — so domain terminology can be tuned directly in conversation.

## What it produces

For each input PDF, two outputs:

- `<name>_CN.pdf` — translated version with identical page layout
- `<name>_bilingual.pdf` — side-by-side (original left / translated right) for cross-checking

## Installation

Clone into your Claude Code skills directory:

```bash
git clone https://github.com/Tomzheng2003/pdf-translate-preserve.git \
  ~/.claude/skills/pdf-translate-preserve
```

Install PyMuPDF:

```bash
pip install pymupdf
```

Claude Code will auto-discover the skill on next launch.

## How it works

Four steps, all driven by Claude:

1. **Extract** — `extract_strings.py` pulls every text span from the PDF (with bbox, font size, color) into `spans.json` and a deduped `strings.txt`.
2. **Translate** — Claude reads `strings.txt` in conversation and writes `translations.json`, a flat dict `{source: target}`. Domain terminology (garment, medical, legal, etc.) is handled directly by the model.
3. **Apply** — `apply_translation.py` redacts each matched span (color-aware fill so white-on-dark title bars stay legible), overlays translated text using a system CJK font, and auto-shrinks/expands to fit the original bbox.
4. **QA** — `render_qa.py` rasterizes pages to PNG for visual review.

Iteration is cheap: edit `translations.json`, re-run `apply_translation.py`, re-render.

## Usage

Just ask Claude Code: *"translate this PDF to Chinese, keep the layout"* — pointing at a `.pdf` file. The skill auto-triggers on keywords related to PDF translation with layout preservation.

## Limitations

- **Scanned PDFs** (no text layer) are not supported — OCR with `ocrmypdf` first.
- **Raster/vector labels** embedded in images or drawings are not part of the text layer and cannot be replaced.
- **Heavily justified paragraphs** may overflow after font shrinking (falls back to tiny text).

See [`references/troubleshooting.md`](references/troubleshooting.md) for specific fix recipes.

## Example `translations.json`

```json
{
  "STYLE DESCRIPTION": "款式说明",
  "Fabric: mash": "面料: 网布",
  "elastic band": "松紧带",
  "neckline": "领口",
  "armhole": "袖窿"
}
```

Keys must match the stripped span text **exactly** (case-sensitive, including internal whitespace and punctuation). Strings not present in the dict pass through unchanged — useful for numbers, size codes, style numbers, and dates.

## License

MIT

# Freexima

**Freexima** is a geometric-humanist thin sans-serif typeface (`Weight 250`, `1000 UPM`) built with a zero-dependency pure-Python TrueType/WOFF/SVG font compiler.

![Freexima Specimen](freexima_specimen.png)

## Typographic Metrics

- **Units per Em (`UPM`)**: `1000`
- **Cap Height / Ascender**: `700`
- **x-Height**: `504` (`+10` optical overshoot on round bowls)
- **Descender**: `-196`
- **Stroke Weight**: `40` vertical stem, `37` horizontal bar (`OS/2.usWeightClass = 250`)
- **Character Set**: Extended Latin & symbols (303 glyphs: 302 Unicode characters + `.notdef`, including Basic Latin `0x20`–`0x7E`, full Latin-1 Supplement `0xA0`–`0xFF`, essential Latin Extended-A, spacing modifiers, typographic quotes/dashes, currencies `$ € £ ¥ ¢ ¤ ₱ ₹ ₩`, superscripts & fractions `¹ ² ³ ª º ¼ ½ ¾`, math/Greek constants `± × ÷ − √ ∞ ≈ ≠ ≤ ≥ ∆ ∑ ∏ π Ω`, arrows `← ↑ → ↓ ↔ ↗ ↘`, and `ﬁ ﬂ` ligatures) with Format 0 kerning pairs

## Included Files

- `Freexima.ttf` / `Freexima-Regular.ttf` — TrueType desktop & app fonts
- `Freexima.woff` — WOFF 1.0 web font
- `Freexima.svg` — SVG 1.1 font
- `build_freexima.py` — Pure-Python font compiler (standard library only)
- `extended_glyphs.py` — Extended Latin, diacritics, currency, math, and symbol glyph definitions
- `verify_and_render.py` — macOS CoreText/CoreGraphics font verification and specimen renderer
- `specimen.html` — Web `@font-face` preview page
- `freexima_specimen.png`, `freexima_pangram.png`, `freexima_comparison.png` — Rendered previews

## Installation & Usage

### macOS
Double-click `Freexima.ttf` and click **Install Font** in Font Book, or copy it to your user Fonts directory:
```bash
cp Freexima.ttf ~/Library/Fonts/
```

### Windows
Right-click `Freexima.ttf` in File Explorer and select **Install** (or **Install for all users**), or drag and drop it into **Settings → Personalization → Fonts**.

### Web (`@font-face`)
```css
@font-face {
  font-family: 'Freexima';
  src: url('./Freexima.woff') format('woff'),
       url('./Freexima.ttf') format('truetype');
  font-weight: 100 400;
  font-style: normal;
  font-display: swap;
}

body {
  font-family: 'Freexima', sans-serif;
}
```

## Regenerating & Verifying

Rebuild all font formats (`Freexima.ttf`, `Freexima-Regular.ttf`, `Freexima.woff`, `Freexima.svg`):
```bash
python3 build_freexima.py
```

Verify via macOS CoreText and render specimens (optionally set `FREEXIMA_REF_PNG` to also generate `freexima_comparison.png`):
```bash
python3 verify_and_render.py
```

## License

Released under the [MIT License](LICENSE).

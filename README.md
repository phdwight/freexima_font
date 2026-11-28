# Freexima

**Freexima** is a 4-style geometric-humanist sans-serif font family (**Regular**, **Italic**, **Bold**, and **Bold Italic**) built with a zero-dependency pure-Python TrueType/WOFF/SVG compiler.

![Freexima Family](freexima_family.png)

![Freexima Specimen](freexima_specimen.png)

## Family Styles & Metrics

- **Styles**:
  - `Freexima.ttf` / `Freexima-Regular.ttf` (`Weight 250`, stem `40` / `37`)
  - `Freexima-Italic.ttf` (`Weight 250`, `-11°` slant)
  - `Freexima-Bold.ttf` (`Weight 700`, stem `86` / `76`)
  - `Freexima-BoldItalic.ttf` (`Weight 700`, `-11°` slant)
- **Units per Em (`UPM`)**: `1000`
- **Cap Height / Ascender**: `700`
- **x-Height**: `504` (`+10` optical overshoot on round bowls)
- **Descender**: `-196`
- **Character Set**: `303` glyphs per style (`302` Unicode characters + `.notdef`, including Basic Latin `0x20`–`0x7E`, full Latin-1 Supplement `0xA0`–`0xFF`, essential Latin Extended-A, spacing modifiers, typographic quotes/dashes, currencies `$ € £ ¥ ¢ ¤ ₱ ₹ ₩`, superscripts & fractions `¹ ² ³ ª º ¼ ½ ¾`, math/Greek constants `± × ÷ − √ ∞ ≈ ≠ ≤ ≥ ∆ ∑ ∏ π Ω`, arrows `← ↑ → ↓ ↔ ↗ ↘`, and `ﬁ ﬂ` ligatures) with Format 0 kerning pairs

## Included Files

- `Freexima.ttf`, `Freexima-Regular.ttf`, `Freexima-Italic.ttf`, `Freexima-Bold.ttf`, `Freexima-BoldItalic.ttf` — TrueType desktop & app fonts
- `Freexima.woff`, `Freexima-Italic.woff`, `Freexima-Bold.woff`, `Freexima-BoldItalic.woff` — WOFF 1.0 web fonts
- `Freexima.svg`, `Freexima-Italic.svg`, `Freexima-Bold.svg`, `Freexima-BoldItalic.svg` — SVG 1.1 fonts
- `build_freexima.py` — Pure-Python multi-style font compiler (standard library only)
- `extended_glyphs.py` — Extended Latin, diacritics, currency, math, and symbol glyph definitions
- `verify_and_render.py` — macOS CoreText/CoreGraphics font verification and specimen renderer
- `specimen.html` — Web `@font-face` preview page
- `freexima_family.png`, `freexima_specimen.png`, `freexima_pangram.png`, `freexima_comparison.png` — Rendered previews

## Installation & Usage

### macOS
Install all 4 styles (`Freexima-Regular.ttf`, `Freexima-Italic.ttf`, `Freexima-Bold.ttf`, `Freexima-BoldItalic.ttf`) via Font Book or copy them to `~/Library/Fonts/`:
```bash
cp Freexima-Regular.ttf Freexima-Italic.ttf Freexima-Bold.ttf Freexima-BoldItalic.ttf ~/Library/Fonts/
```

### Windows
Select `Freexima-Regular.ttf`, `Freexima-Italic.ttf`, `Freexima-Bold.ttf`, and `Freexima-BoldItalic.ttf` in File Explorer, right-click, and choose **Install** (or drag them into **Settings → Personalization → Fonts**).

### Web (`@font-face`)
```css
@font-face {
  font-family: 'Freexima';
  src: url('./Freexima.woff') format('woff'),
       url('./Freexima.ttf') format('truetype');
  font-weight: 250;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Freexima';
  src: url('./Freexima-Italic.woff') format('woff'),
       url('./Freexima-Italic.ttf') format('truetype');
  font-weight: 250;
  font-style: italic;
  font-display: swap;
}
@font-face {
  font-family: 'Freexima';
  src: url('./Freexima-Bold.woff') format('woff'),
       url('./Freexima-Bold.ttf') format('truetype');
  font-weight: 700;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Freexima';
  src: url('./Freexima-BoldItalic.woff') format('woff'),
       url('./Freexima-BoldItalic.ttf') format('truetype');
  font-weight: 700;
  font-style: italic;
  font-display: swap;
}

body {
  font-family: 'Freexima', sans-serif;
  font-weight: 250;
}
```

## Regenerating & Verifying

Rebuild all 4 styles (`.ttf`, `.woff`, `.svg`):
```bash
python3 build_freexima.py
```

Verify all 4 styles via macOS CoreText and render specimens:
```bash
python3 verify_and_render.py
```

## License

Released under the [MIT License](LICENSE).

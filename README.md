# Freexima

**Freexima** is an 8-style geometric-humanist sans-serif font family (**Thin**, **Thin Italic**, **Light**, **Light Italic**, **Regular**, **Italic**, **Bold**, and **Bold Italic**) built with a zero-dependency pure-Python TrueType/WOFF/SVG compiler.

![Freexima Family](freexima_family.png)

![Freexima Specimen](freexima_specimen.png)

## Family Styles & Metrics

- **Styles**:
  - `Freexima-Thin.ttf` (`Weight 250`, stem `40` / `37`)
  - `Freexima-ThinItalic.ttf` (`Weight 250`, `-11°` slant)
  - `Freexima-Light.ttf` (`Weight 300`, stem `64` / `58`)
  - `Freexima-LightItalic.ttf` (`Weight 300`, `-11°` slant)
  - `Freexima.ttf` / `Freexima-Regular.ttf` (`Weight 400`, stem `88` / `78`)
  - `Freexima-Italic.ttf` (`Weight 400`, `-11°` slant)
  - `Freexima-Bold.ttf` (`Weight 700`, stem `132` / `114`)
  - `Freexima-BoldItalic.ttf` (`Weight 700`, `-11°` slant)
- **Units per Em (`UPM`)**: `1000`
- **Cap Height / Ascender**: `700`
- **x-Height**: `504` (`+10` optical overshoot on round bowls)
- **Descender**: `-196`
- **Character Set**: `303` glyphs per style (`302` Unicode characters + `.notdef`, including Basic Latin `0x20`–`0x7E`, full Latin-1 Supplement `0xA0`–`0xFF`, essential Latin Extended-A, spacing modifiers, typographic quotes/dashes, currencies `$ € £ ¥ ¢ ¤ ₱ ₹ ₩`, superscripts & fractions `¹ ² ³ ª º ¼ ½ ¾`, math/Greek constants `± × ÷ − √ ∞ ≈ ≠ ≤ ≥ ∆ ∑ ∏ π Ω`, arrows `← ↑ → ↓ ↔ ↗ ↘`, and `ﬁ ﬂ` ligatures) with Format 0 kerning pairs

## Included Files

- `Freexima-Thin.ttf`, `Freexima-ThinItalic.ttf`, `Freexima-Light.ttf`, `Freexima-LightItalic.ttf`, `Freexima.ttf`, `Freexima-Regular.ttf`, `Freexima-Italic.ttf`, `Freexima-Bold.ttf`, `Freexima-BoldItalic.ttf` — TrueType desktop & app fonts
- `Freexima-Thin.woff`, `Freexima-ThinItalic.woff`, `Freexima-Light.woff`, `Freexima-LightItalic.woff`, `Freexima.woff`, `Freexima-Italic.woff`, `Freexima-Bold.woff`, `Freexima-BoldItalic.woff` — WOFF 1.0 web fonts
- `Freexima-Thin.svg`, `Freexima-ThinItalic.svg`, `Freexima-Light.svg`, `Freexima-LightItalic.svg`, `Freexima.svg`, `Freexima-Italic.svg`, `Freexima-Bold.svg`, `Freexima-BoldItalic.svg` — SVG 1.1 fonts
- `build_freexima.py` — Pure-Python multi-style font compiler (standard library only)
- `extended_glyphs.py` — Extended Latin, diacritics, currency, math, and symbol glyph definitions
- `verify_and_render.py` — macOS CoreText/CoreGraphics font verification and specimen renderer
- `specimen.html` — Web `@font-face` preview page
- `freexima_family.png`, `freexima_specimen.png`, `freexima_pangram.png`, `freexima_comparison.png` — Rendered previews

## Installation & Usage

### macOS
Install all 8 styles (`Freexima-Thin.ttf`, `Freexima-ThinItalic.ttf`, `Freexima-Light.ttf`, `Freexima-LightItalic.ttf`, `Freexima-Regular.ttf`, `Freexima-Italic.ttf`, `Freexima-Bold.ttf`, `Freexima-BoldItalic.ttf`) via Font Book or copy them to `~/Library/Fonts/`:
```bash
cp Freexima-Thin.ttf Freexima-ThinItalic.ttf Freexima-Light.ttf Freexima-LightItalic.ttf Freexima-Regular.ttf Freexima-Italic.ttf Freexima-Bold.ttf Freexima-BoldItalic.ttf ~/Library/Fonts/
```

### Windows
Select `Freexima-Thin.ttf`, `Freexima-ThinItalic.ttf`, `Freexima-Light.ttf`, `Freexima-LightItalic.ttf`, `Freexima-Regular.ttf`, `Freexima-Italic.ttf`, `Freexima-Bold.ttf`, and `Freexima-BoldItalic.ttf` in File Explorer, right-click, and choose **Install** (or drag them into **Settings → Personalization → Fonts**).

### Web (`@font-face`)
```css
@font-face {
  font-family: 'Freexima';
  src: url('./Freexima-Thin.woff') format('woff'),
       url('./Freexima-Thin.ttf') format('truetype');
  font-weight: 200;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Freexima';
  src: url('./Freexima-ThinItalic.woff') format('woff'),
       url('./Freexima-ThinItalic.ttf') format('truetype');
  font-weight: 200;
  font-style: italic;
  font-display: swap;
}
@font-face {
  font-family: 'Freexima';
  src: url('./Freexima-Light.woff') format('woff'),
       url('./Freexima-Light.ttf') format('truetype');
  font-weight: 300;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Freexima';
  src: url('./Freexima-LightItalic.woff') format('woff'),
       url('./Freexima-LightItalic.ttf') format('truetype');
  font-weight: 300;
  font-style: italic;
  font-display: swap;
}
@font-face {
  font-family: 'Freexima';
  src: url('./Freexima.woff') format('woff'),
       url('./Freexima.ttf') format('truetype');
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Freexima';
  src: url('./Freexima-Italic.woff') format('woff'),
       url('./Freexima-Italic.ttf') format('truetype');
  font-weight: 400;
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
  font-weight: 400;
}
```

## Regenerating & Verifying

Rebuild all 8 styles (`.ttf`, `.woff`, `.svg`):
```bash
python3 build_freexima.py
```

Verify all 8 styles via macOS CoreText and render specimens:
```bash
python3 verify_and_render.py
```

## License

Released under the [MIT License](LICENSE).

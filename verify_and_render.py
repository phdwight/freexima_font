#!/usr/bin/env python3
"""
Freexima Font Verification & Specimen Renderer
Loads Freexima.ttf via native macOS CoreGraphics + CoreText,
renders comparison images against the reference PNG, computes quantitative
metrics, and generates an HTML @font-face specimen.
"""

import ctypes
import ctypes.util
import os
import struct
import zlib

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TTF_PATH = os.path.join(BASE_DIR, "Freexima.ttf")
REF_PNG = os.environ.get("FREEXIMA_REF_PNG", "")
PANGRAM = "The quick brown fox jumps over the lazy dog 1 2 3 4 5 6 7 8 9 0"


# ==============================================================================
# Minimal Pure-Python PNG Reader / Writer (RGBA 8-bit)
# ==============================================================================
def read_png_rgba(path):
    with open(path, "rb") as f:
        data = f.read()
    pos, idat = 8, b""
    w = h = 0
    while pos < len(data):
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + length]
        if ctype == b"IHDR":
            w, h, bd, ct, comp, filt, inter = struct.unpack(">IIBBBBB", chunk)
            assert bd == 8 and ct == 6, f"Expected 8-bit RGBA PNG, got bd={bd}, ct={ct}"
        elif ctype == b"IDAT":
            idat += chunk
        pos += 12 + length
    raw = zlib.decompress(idat)
    stride = w * 4
    out = bytearray(w * h * 4)
    prev = bytearray(stride)
    i = 0
    for y in range(h):
        ftype = raw[i]
        i += 1
        row = bytearray(raw[i:i + stride])
        i += stride
        if ftype == 1:
            for x in range(4, stride):
                row[x] = (row[x] + row[x - 4]) & 0xFF
        elif ftype == 2:
            for x in range(stride):
                row[x] = (row[x] + prev[x]) & 0xFF
        elif ftype == 3:
            for x in range(stride):
                a = row[x - 4] if x >= 4 else 0
                row[x] = (row[x] + ((a + prev[x]) >> 1)) & 0xFF
        elif ftype == 4:
            for x in range(stride):
                a = row[x - 4] if x >= 4 else 0
                b = prev[x]
                c = prev[x - 4] if x >= 4 else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                row[x] = (row[x] + pr) & 0xFF
        prev = row
        out[y * stride:(y + 1) * stride] = row
    return w, h, bytes(out)


def write_png_rgba(path, w, h, rgba_bytes):
    def chunk(ctype, payload):
        c = ctype + payload
        return struct.pack(">I", len(payload)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    raw_rows = bytearray()
    stride = w * 4
    for y in range(h):
        raw_rows.append(0)
        raw_rows.extend(rgba_bytes[y * stride:(y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), level=6)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def composite_on_white(w, h, rgba):
    """Flatten RGBA buffer onto solid white background (returns new RGBA buffer with alpha=255)."""
    out = bytearray(len(rgba))
    for i in range(0, len(rgba), 4):
        r, g, b, a = rgba[i], rgba[i + 1], rgba[i + 2], rgba[i + 3]
        if a == 255:
            out[i], out[i + 1], out[i + 2], out[i + 3] = r, g, b, 255
        elif a == 0:
            out[i] = out[i + 1] = out[i + 2] = out[i + 3] = 255
        else:
            af = a / 255.0
            out[i] = int(round(255 * (1 - af) + r * af))
            out[i + 1] = int(round(255 * (1 - af) + g * af))
            out[i + 2] = int(round(255 * (1 - af) + b * af))
            out[i + 3] = 255
    return bytes(out)


# ==============================================================================
# macOS CoreFoundation / CoreGraphics / CoreText Bindings
# ==============================================================================
class CGPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


class CGSize(ctypes.Structure):
    _fields_ = [("width", ctypes.c_double), ("height", ctypes.c_double)]


class CGRect(ctypes.Structure):
    _fields_ = [("origin", CGPoint), ("size", CGSize)]


cf = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
cg = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
ct = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/CoreText.framework/CoreText")

kCFStringEncodingUTF8 = 0x08000100
kCGImageAlphaPremultipliedLast = 1

cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
cf.CFStringCreateWithCString.restype = ctypes.c_void_p
cf.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]
cf.CFStringGetCString.restype = ctypes.c_bool
cf.CFURLCreateFromFileSystemRepresentation.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_bool]
cf.CFURLCreateFromFileSystemRepresentation.restype = ctypes.c_void_p
cf.CFDictionaryCreate.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
    ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p
]
cf.CFDictionaryCreate.restype = ctypes.c_void_p
cf.CFAttributedStringCreate.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
cf.CFAttributedStringCreate.restype = ctypes.c_void_p
cf.CFRelease.argtypes = [ctypes.c_void_p]
cf.CFRelease.restype = None

kCFTypeDictionaryKeyCallBacks = ctypes.c_void_p.in_dll(cf, "kCFTypeDictionaryKeyCallBacks")
kCFTypeDictionaryValueCallBacks = ctypes.c_void_p.in_dll(cf, "kCFTypeDictionaryValueCallBacks")

cg.CGDataProviderCreateWithFilename.argtypes = [ctypes.c_char_p]
cg.CGDataProviderCreateWithFilename.restype = ctypes.c_void_p
cg.CGFontCreateWithDataProvider.argtypes = [ctypes.c_void_p]
cg.CGFontCreateWithDataProvider.restype = ctypes.c_void_p
cg.CGColorSpaceCreateDeviceRGB.argtypes = []
cg.CGColorSpaceCreateDeviceRGB.restype = ctypes.c_void_p
cg.CGBitmapContextCreate.argtypes = [
    ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t,
    ctypes.c_size_t, ctypes.c_void_p, ctypes.c_uint32
]
cg.CGBitmapContextCreate.restype = ctypes.c_void_p
cg.CGContextSetRGBFillColor.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double]
cg.CGContextFillRect.argtypes = [ctypes.c_void_p, CGRect]
cg.CGContextSetTextPosition.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_double]
cg.CGContextSetShouldAntialias.argtypes = [ctypes.c_void_p, ctypes.c_bool]
cg.CGContextSetAllowsAntialiasing.argtypes = [ctypes.c_void_p, ctypes.c_bool]
cg.CGContextSetShouldSmoothFonts.argtypes = [ctypes.c_void_p, ctypes.c_bool]
cg.CGContextRelease.argtypes = [ctypes.c_void_p]
cg.CGColorSpaceRelease.argtypes = [ctypes.c_void_p]
cg.CGDataProviderRelease.argtypes = [ctypes.c_void_p]
cg.CGFontRelease.argtypes = [ctypes.c_void_p]

ct.CTFontCreateWithGraphicsFont.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_void_p, ctypes.c_void_p]
ct.CTFontCreateWithGraphicsFont.restype = ctypes.c_void_p
ct.CTFontCreateWithName.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_void_p]
ct.CTFontCreateWithName.restype = ctypes.c_void_p
ct.CTFontCopyPostScriptName.argtypes = [ctypes.c_void_p]
ct.CTFontCopyPostScriptName.restype = ctypes.c_void_p
ct.CTFontCopyFullName.argtypes = [ctypes.c_void_p]
ct.CTFontCopyFullName.restype = ctypes.c_void_p
ct.CTFontCopyFamilyName.argtypes = [ctypes.c_void_p]
ct.CTFontCopyFamilyName.restype = ctypes.c_void_p
ct.CTFontManagerRegisterFontsForURL.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
ct.CTFontManagerRegisterFontsForURL.restype = ctypes.c_bool
ct.CTFontManagerUnregisterFontsForURL.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
ct.CTFontManagerUnregisterFontsForURL.restype = ctypes.c_bool
ct.CTFontGetAscent.argtypes = [ctypes.c_void_p]
ct.CTFontGetAscent.restype = ctypes.c_double
ct.CTFontGetDescent.argtypes = [ctypes.c_void_p]
ct.CTFontGetDescent.restype = ctypes.c_double
ct.CTFontGetCapHeight.argtypes = [ctypes.c_void_p]
ct.CTFontGetCapHeight.restype = ctypes.c_double
ct.CTFontGetXHeight.argtypes = [ctypes.c_void_p]
ct.CTFontGetXHeight.restype = ctypes.c_double
ct.CTFontGetSymbolicTraits.argtypes = [ctypes.c_void_p]
ct.CTFontGetSymbolicTraits.restype = ctypes.c_uint32
ct.CTFontGetSlantAngle.argtypes = [ctypes.c_void_p]
ct.CTFontGetSlantAngle.restype = ctypes.c_double
ct.CTFontGetGlyphCount.argtypes = [ctypes.c_void_p]
ct.CTFontGetGlyphCount.restype = ctypes.c_long
ct.CTFontGetGlyphsForCharacters.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint16), ctypes.POINTER(ctypes.c_uint16), ctypes.c_long
]
ct.CTFontGetGlyphsForCharacters.restype = ctypes.c_bool
ct.CTLineCreateWithAttributedString.argtypes = [ctypes.c_void_p]
ct.CTLineCreateWithAttributedString.restype = ctypes.c_void_p
ct.CTLineDraw.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

kCTFontAttributeName = ctypes.c_void_p.in_dll(ct, "kCTFontAttributeName")
kCTForegroundColorFromContextAttributeName = ctypes.c_void_p.in_dll(ct, "kCTForegroundColorFromContextAttributeName")
kCFBooleanTrue = ctypes.c_void_p.in_dll(cf, "kCFBooleanTrue")


def cfstr_to_py(cf_s):
    buf = ctypes.create_string_buffer(256)
    ok = cf.CFStringGetCString(cf_s, buf, 256, kCFStringEncodingUTF8)
    return buf.value.decode("utf-8") if ok else ""


def render_lines_rgba(cg_font, width, height, items):
    """
    items: list of (text, font_size, x, baseline_y_from_top, (r, g, b))
    Returns RGBA bytes (top-down row order).
    """
    return render_multi_font_rgba(width, height, [(cg_font, t, s, x, y, c) for t, s, x, y, c in items])


def render_multi_font_rgba(width, height, items):
    """
    items: list of (cg_font, text, font_size, x, baseline_y_from_top, (r, g, b))
    Returns RGBA bytes (top-down row order).
    """
    stride = width * 4
    buf = (ctypes.c_uint8 * (height * stride))()
    ctypes.memset(buf, 255, height * stride)

    cs = cg.CGColorSpaceCreateDeviceRGB()
    ctx = cg.CGBitmapContextCreate(buf, width, height, 8, stride, cs, kCGImageAlphaPremultipliedLast)
    assert ctx, "CGBitmapContextCreate failed"

    cg.CGContextSetAllowsAntialiasing(ctx, True)
    cg.CGContextSetShouldAntialias(ctx, True)
    cg.CGContextSetShouldSmoothFonts(ctx, False)

    for cg_font, text, size, x, y_top, (r, g, b) in items:
        ct_font = ct.CTFontCreateWithGraphicsFont(cg_font, float(size), None, None)
        assert ct_font, "CTFontCreateWithGraphicsFont failed"

        keys = (ctypes.c_void_p * 2)(kCTFontAttributeName, kCTForegroundColorFromContextAttributeName)
        vals = (ctypes.c_void_p * 2)(ct_font, kCFBooleanTrue)
        attrs = cf.CFDictionaryCreate(
            None, keys, vals, 2,
            ctypes.byref(kCFTypeDictionaryKeyCallBacks),
            ctypes.byref(kCFTypeDictionaryValueCallBacks),
        )
        cf_text = cf.CFStringCreateWithCString(None, text.encode("utf-8"), kCFStringEncodingUTF8)
        astr = cf.CFAttributedStringCreate(None, cf_text, attrs)
        line = ct.CTLineCreateWithAttributedString(astr)

        cg.CGContextSetRGBFillColor(ctx, r, g, b, 1.0)
        cg.CGContextSetTextPosition(ctx, float(x), float(height - y_top))
        ct.CTLineDraw(line, ctx)

        cf.CFRelease(line)
        cf.CFRelease(astr)
        cf.CFRelease(cf_text)
        cf.CFRelease(attrs)
        cf.CFRelease(ct_font)

    cg.CGContextRelease(ctx)
    cg.CGColorSpaceRelease(cs)
    return bytes(buf)


def measure_image(w, h, rgba, ref_mode=False):
    """Measure rendered pangram bounding metrics from RGBA buffer."""
    dark_rows = []
    for y in range(h):
        row = []
        off = y * w * 4
        for x in range(w):
            r, g, b, a = rgba[off + 4 * x], rgba[off + 4 * x + 1], rgba[off + 4 * x + 2], rgba[off + 4 * x + 3]
            lum = (r + g + b) / 3.0
            eff = 255.0 - (255.0 - lum) * (a / 255.0)
            row.append(255.0 - eff)
        dark_rows.append(row)

    col_max = [max(dark_rows[y][x] for y in range(h)) for x in range(w)]
    xs = [x for x in range(w) if col_max[x] > 25]
    x_min, x_max = min(xs), max(xs)

    ys = [y for y in range(h) if max(dark_rows[y]) > 25]
    y_min, y_max = min(ys), max(ys)

    # Cap top / baseline / descender from T, e/o, g/y
    # Find spans at threshold 45
    in_c, spans, st = False, [], 0
    for x in range(w):
        if col_max[x] > 45 and not in_c:
            in_c, st = True, x
        elif col_max[x] <= 45 and in_c:
            in_c = False
            spans.append((st, x - 1))
    if in_c:
        spans.append((st, w - 1))

    # Row ink histogram to identify baseline, x-height top, cap top, descender bottom
    row_sum = [sum(dark_rows[y]) / 255.0 for y in range(h)]
    # Cap height: topmost ink row (T) to baseline (largest bottom row ink around y~39)
    baseline_y = max(range(h // 2, h - 4), key=lambda y: row_sum[y])
    cap_top_y = y_min
    desc_bot_y = y_max

    # x-height top: look between cap_top_y + 3 and baseline_y - 5 for sharp jump in row_sum
    xh_top_y = min(range(cap_top_y + 4, baseline_y - 5), key=lambda y: -(row_sum[y + 1] - row_sum[y])) + 1
    # Check stem weight on 'h' or 'l' or 'n' by finding thin vertical stroke mass
    # Find narrowest tall span ('i' or 'l') or stem column in first 50px
    return {
        "x_span": (x_min, x_max, x_max - x_min + 1),
        "y_span": (y_min, y_max),
        "cap_top": cap_top_y,
        "xheight_top": xh_top_y,
        "baseline": baseline_y,
        "desc_bottom": desc_bot_y,
        "cap_height_px": baseline_y - cap_top_y + 1,
        "x_height_px": baseline_y - xh_top_y + 1,
        "descender_px": desc_bot_y - baseline_y,
        "spans": len(spans),
    }


def make_comparison_png(ref_w, ref_h, ref_rgba, new_rgba, out_path):
    """Stack original (top) and Freexima (bottom), plus 2x zoomed comparison below."""
    ref_flat = composite_on_white(ref_w, ref_h, ref_rgba)
    new_flat = composite_on_white(ref_w, ref_h, new_rgba)

    gap = 12
    # 1x comparison + 2x zoomed comparison
    w_out = ref_w
    h_1x = ref_h * 2 + gap
    # 2x crop of first 512px -> 1024px wide x 108px high each
    h_out = h_1x + 16 + ref_h * 2 + gap + ref_h * 2

    out = bytearray([255] * (w_out * h_out * 4))
    stride = w_out * 4

    # Copy 1x top (ref)
    for y in range(ref_h):
        out[y * stride:(y + 1) * stride] = ref_flat[y * stride:(y + 1) * stride]

    # Thin gray divider line
    div_y = ref_h + gap // 2
    for x in range(w_out):
        off = div_y * stride + 4 * x
        out[off] = out[off + 1] = out[off + 2] = 220

    # Copy 1x bottom (Freexima)
    y_off = ref_h + gap
    for y in range(ref_h):
        out[(y_off + y) * stride:(y_off + y + 1) * stride] = new_flat[y * stride:(y + 1) * stride]

    # Divider before 2x zoom ("The quick brown fox" + digits? Let's show left half 2x + right half 2x? Even better: 2x left half!)
    y_2x_ref = h_1x + 16
    for x in range(w_out):
        off = (h_1x + 8) * stride + 4 * x
        out[off] = out[off + 1] = out[off + 2] = 200

    for y in range(ref_h * 2):
        sy = y // 2
        for x in range(w_out):
            sx = x // 2
            src_off = sy * stride + 4 * sx
            dst_off = (y_2x_ref + y) * stride + 4 * x
            out[dst_off:dst_off + 4] = ref_flat[src_off:src_off + 4]

    y_2x_new = y_2x_ref + ref_h * 2 + gap
    for y in range(ref_h * 2):
        sy = y // 2
        for x in range(w_out):
            sx = x // 2
            src_off = sy * stride + 4 * sx
            dst_off = (y_2x_new + y) * stride + 4 * x
            out[dst_off:dst_off + 4] = new_flat[src_off:src_off + 4]

    write_png_rgba(out_path, w_out, h_out, bytes(out))


def make_specimen_png(cg_font, out_path):
    w, h = 1220, 940
    items = [
        ("Freexima — Geometric-Humanist Sans (Extended Latin & Symbols)", 26, 36, 48, (0.12, 0.12, 0.12)),
        ("ABCDEFGHIJKLMNOPQRSTUVWXYZ", 32, 36, 108, (0.0, 0.0, 0.0)),
        ("abcdefghijklmnopqrstuvwxyz", 32, 36, 158, (0.0, 0.0, 0.0)),
        ("0123456789  !@#$%&*()-+=[]{}<>?/:;.,", 30, 36, 212, (0.0, 0.0, 0.0)),
        (PANGRAM, 36, 36, 276, (0.0, 0.0, 0.0)),
        ("ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖØÙÚÛÜÝÞß", 28, 36, 344, (0.0, 0.0, 0.0)),
        ("àáâãäåæçèéêëìíîïðñòóôõöøùúûüýþÿ", 28, 36, 396, (0.0, 0.0, 0.0)),
        ("ĀĂĄĆČĎĐĒĘĚĞĪİıŁŃŇŌŒŔŘŚŞŠŤŪŮŸŹŻŽƒ  ﬁ ﬂ  ˆˇ˘˙˚˛˜˝", 25, 36, 452, (0.0, 0.0, 0.0)),
        ("$ € £ ¥ ¢ ¤ ₱ ₹ ₩   “Freexima” ‘Regular’ — – … «» ‹› ¡¿ § ¶ © ® ™ № † ‡ • ‰", 24, 36, 510, (0.0, 0.0, 0.0)),
        ("¹ ² ³ ª º   ¼ ½ ¾   ± × ÷ − ≠ ≤ ≥ ≈ ∞ √ ∑ ∏ ∆ π Ω   ← ↑ → ↓ ↔ ↗ ↘", 25, 36, 570, (0.0, 0.0, 0.0)),
        ("Voix ambiguë d’un cœur qui, au zéphyr, préfère les jattes de kiwis.", 22, 36, 636, (0.1, 0.1, 0.1)),
        ("El veloz murciélago hindú comía feliz cardillo y kiwi. ¡Qué alegría!", 22, 36, 682, (0.1, 0.1, 0.1)),
        ("Zwölf Boxkämpfer jagen Viktor quer über den großen Sylter Deich — €199,50.", 22, 36, 728, (0.1, 0.1, 0.1)),
        ("Pchnąć w tę łódź jeża lub ośm skrzyń fig · Příliš žluťoučký kůň úpěl.", 22, 36, 774, (0.1, 0.1, 0.1)),
        ("1000 UPM | Cap 700 | x-Height 504 | Descender -196 | Stem 88 | Weight 400", 18, 36, 836, (0.35, 0.35, 0.35)),
        ("The quick brown fox jumps over the lazy dog 1234567890", 16, 36, 886, (0.1, 0.1, 0.1)),
    ]
    rgba = render_lines_rgba(cg_font, w, h, items)
    write_png_rgba(out_path, w, h, rgba)


def make_family_png(fonts, out_path):
    """Render Thin, Light, Regular, Bold, and their Italics in one sheet."""
    w, h = 1260, 1290
    thin = fonts["Thin"]
    tita = fonts["Thin Italic"]
    lgt = fonts["Light"]
    lita = fonts["Light Italic"]
    reg = fonts["Regular"]
    ita = fonts["Italic"]
    bld = fonts["Bold"]
    bita = fonts["Bold Italic"]
    items = [
        (reg, "Freexima Family — Thin, Thin Italic, Light, Light Italic, Regular, Italic, Bold, Bold Italic", 25, 36, 48, (0.12, 0.12, 0.12)),
        (thin, "Thin (Weight 250)", 14, 36, 84, (0.4, 0.4, 0.4)),
        (thin, PANGRAM, 28, 36, 118, (0.0, 0.0, 0.0)),
        (tita, "Thin Italic (Weight 250, -11°)", 14, 36, 158, (0.4, 0.4, 0.4)),
        (tita, PANGRAM, 28, 36, 192, (0.0, 0.0, 0.0)),
        (lgt, "Light (Weight 300)", 14, 36, 236, (0.4, 0.4, 0.4)),
        (lgt, PANGRAM, 28, 36, 270, (0.0, 0.0, 0.0)),
        (lita, "Light Italic (Weight 300, -11°)", 14, 36, 310, (0.4, 0.4, 0.4)),
        (lita, PANGRAM, 28, 36, 344, (0.0, 0.0, 0.0)),
        (reg, "Regular (Weight 400)", 14, 36, 392, (0.4, 0.4, 0.4)),
        (reg, PANGRAM, 28, 36, 426, (0.0, 0.0, 0.0)),
        (reg, "ABCDEFGHIJKLMNOPQRSTUVWXYZ  abcdefghijklmnopqrstuvwxyz  0123456789", 21, 36, 464, (0.15, 0.15, 0.15)),
        (ita, "Italic (Weight 400, -11°)", 14, 36, 512, (0.4, 0.4, 0.4)),
        (ita, PANGRAM, 28, 36, 546, (0.0, 0.0, 0.0)),
        (ita, "ABCDEFGHIJKLMNOPQRSTUVWXYZ  abcdefghijklmnopqrstuvwxyz  0123456789", 21, 36, 584, (0.15, 0.15, 0.15)),
        (bld, "Bold (Weight 700)", 14, 36, 632, (0.4, 0.4, 0.4)),
        (bld, PANGRAM, 28, 36, 666, (0.0, 0.0, 0.0)),
        (bld, "ABCDEFGHIJKLMNOPQRSTUVWXYZ  abcdefghijklmnopqrstuvwxyz  0123456789", 21, 36, 704, (0.15, 0.15, 0.15)),
        (bita, "Bold Italic (Weight 700, -11°)", 14, 36, 752, (0.4, 0.4, 0.4)),
        (bita, PANGRAM, 28, 36, 786, (0.0, 0.0, 0.0)),
        (bita, "ABCDEFGHIJKLMNOPQRSTUVWXYZ  abcdefghijklmnopqrstuvwxyz  0123456789", 21, 36, 824, (0.15, 0.15, 0.15)),
        (reg, "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖØÙÚÛÜÝÞß  àáâãäåæçèéêëìíîïðñòóôõöøùúûüýþÿ", 21, 36, 886, (0.0, 0.0, 0.0)),
        (bld, "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖØÙÚÛÜÝÞß  àáâãäåæçèéêëìíîïðñòóôõöøùúûüýþÿ", 21, 36, 926, (0.0, 0.0, 0.0)),
        (bld, "$ € £ ¥ ¢ ¤ ₱ ₹ ₩  “Freexima” ‘Bold’ — – … «» ¡¿ § ¶ © ® ™ №  ¼ ½ ¾  ± × ÷ ≠ ≤ ≥ ∞ √ ∑ ∆ π Ω  ← → ↔", 19, 36, 974, (0.0, 0.0, 0.0)),
        (bita, "Voix ambiguë d’un cœur qui, au zéphyr, préfère les jattes de kiwis. €199,50", 21, 36, 1028, (0.1, 0.1, 0.1)),
        (thin, "16pt Thin", 16, 36, 1092, (0.15, 0.15, 0.15)),
        (lgt, "20pt Light Quick Fox", 20, 145, 1092, (0.0, 0.0, 0.0)),
        (reg, "20pt Regular Fox", 20, 390, 1092, (0.0, 0.0, 0.0)),
        (ita, "20pt Italic Dog", 20, 610, 1092, (0.0, 0.0, 0.0)),
        (bld, "20pt Bold Fox", 20, 800, 1092, (0.0, 0.0, 0.0)),
        (bita, "22pt Bold Italic 123", 22, 980, 1092, (0.0, 0.0, 0.0)),
        (lgt, "The quick brown fox jumps over the lazy dog 1 2 3 4 5 6 7 8 9 0", 20, 36, 1156, (0.0, 0.0, 0.0)),
        (reg, "303 glyphs per style (Thin, Light, Regular, Bold + Italics) — 1000 UPM | Cap 700 | x-Height 504 | Descender -196", 15, 36, 1226, (0.35, 0.35, 0.35)),
    ]
    rgba = render_multi_font_rgba(w, h, items)
    write_png_rgba(out_path, w, h, rgba)


def write_specimen_html(out_path):
    html = rf"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Freexima Font Specimen</title>
  <style>
    @font-face {{
      font-family: 'Freexima';
      src: url('Freexima-Thin.woff') format('woff'),
           url('Freexima-Thin.ttf') format('truetype');
      font-weight: 200;
      font-style: normal;
    }}
    @font-face {{
      font-family: 'Freexima';
      src: url('Freexima-ThinItalic.woff') format('woff'),
           url('Freexima-ThinItalic.ttf') format('truetype');
      font-weight: 200;
      font-style: italic;
    }}
    @font-face {{
      font-family: 'Freexima';
      src: url('Freexima-Light.woff') format('woff'),
           url('Freexima-Light.ttf') format('truetype');
      font-weight: 300;
      font-style: normal;
    }}
    @font-face {{
      font-family: 'Freexima';
      src: url('Freexima-LightItalic.woff') format('woff'),
           url('Freexima-LightItalic.ttf') format('truetype');
      font-weight: 300;
      font-style: italic;
    }}
    @font-face {{
      font-family: 'Freexima';
      src: url('Freexima.woff') format('woff'),
           url('Freexima.ttf') format('truetype');
      font-weight: 400;
      font-style: normal;
    }}
    @font-face {{
      font-family: 'Freexima';
      src: url('Freexima-Italic.woff') format('woff'),
           url('Freexima-Italic.ttf') format('truetype');
      font-weight: 400;
      font-style: italic;
    }}
    @font-face {{
      font-family: 'Freexima';
      src: url('Freexima-Bold.woff') format('woff'),
           url('Freexima-Bold.ttf') format('truetype');
      font-weight: 700;
      font-style: normal;
    }}
    @font-face {{
      font-family: 'Freexima';
      src: url('Freexima-BoldItalic.woff') format('woff'),
           url('Freexima-BoldItalic.ttf') format('truetype');
      font-weight: 700;
      font-style: italic;
    }}
    body {{
      font-family: 'Freexima', sans-serif;
      font-weight: 400;
      background: #ffffff;
      color: #111111;
      margin: 48px auto;
      max-width: 1120px;
      padding: 0 24px;
      line-height: 1.45;
    }}
    h1 {{ font-weight: 700; font-size: 48px; margin-bottom: 8px; }}
    .meta {{ font-size: 16px; color: #666; margin-bottom: 36px; }}
    .sample-36 {{ font-size: 36px; margin: 18px 0; white-space: nowrap; }}
    .sample-24 {{ font-size: 24px; margin: 14px 0; }}
    .sample-20 {{ font-size: 20px; margin: 14px 0; }}
    .sample-18 {{ font-size: 18px; margin: 14px 0; }}
    .charset {{ font-size: 26px; letter-spacing: 0.04em; margin: 20px 0; line-height: 1.6; }}
    .thin {{ font-weight: 200; }}
    .light {{ font-weight: 300; }}
    .bold {{ font-weight: 700; }}
    .italic {{ font-style: italic; }}
  </style>
</head>
<body>
  <h1>Freexima</h1>
  <div class="meta">Thin (250), Thin Italic, Light (300), Light Italic, Regular (400), Italic, Bold (700), Bold Italic &middot; 1000 UPM &middot; Cap 700 &middot; x-Height 504 &middot; Descender -196</div>
  <div class="sample-36 thin">{PANGRAM}</div>
  <div class="sample-36 thin italic">{PANGRAM}</div>
  <div class="sample-36 light">{PANGRAM}</div>
  <div class="sample-36 light italic">{PANGRAM}</div>
  <div class="sample-36">{PANGRAM}</div>
  <div class="sample-36 italic">{PANGRAM}</div>
  <div class="sample-36 bold">{PANGRAM}</div>
  <div class="sample-36 bold italic">{PANGRAM}</div>
  <div class="sample-20 light">{PANGRAM}</div>
  <div class="sample-20">{PANGRAM}</div>
  <div class="charset">
    ABCDEFGHIJKLMNOPQRSTUVWXYZ<br/>
    abcdefghijklmnopqrstuvwxyz<br/>
    0123456789 !&quot;#$%&amp;&apos;()*+,-./:;&lt;=&gt;?@[\]^_`{{|}}~<br/>
    ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖØÙÚÛÜÝÞß àáâãäåæçèéêëìíîïðñòóôõöøùúûüýþÿ<br/>
    ĀĂĄĆČĎĐĒĘĚĞĪİıŁŃŇŌŒŔŘŚŞŠŤŪŮŸŹŻŽƒ ﬁﬂ<br/>
    $€£¥¢¤₱₹₩ &ldquo;Freexima&rdquo; &lsquo;Regular&rsquo; &mdash; &ndash; &hellip; &laquo;&raquo; &lsaquo;&rsaquo; &iexcl;&iquest; &sect; &para; &copy; &reg; &trade; № &dagger; &ddagger; &bull; &permil;<br/>
    ¹²³ªº ¼½¾ ±×÷−≠≤≥≈∞√∑∏∆πΩ ←↑→↓↔↗↘
  </div>
  <div class="sample-24 thin">Thin size accent test: Voix ambiguë d’un cœur qui, au zéphyr, préfère les jattes de kiwis.</div>
  <div class="sample-24">Voix ambiguë d’un cœur qui, au zéphyr, préfère les jattes de kiwis.</div>
  <div class="sample-24 bold italic">Zwölf Boxkämpfer jagen Viktor quer über den großen Sylter Deich — €199,50.</div>
  <div class="sample-18">Regular body text with <span class="thin">light thin aside</span>, <strong>inline bold emphasis</strong>, <em>italic emphasis</em>, and <strong><em>bold italic emphasis</em></strong>.</div>
</body>
</html>
"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)


def verify_all_codepoints(ct_font, label):
    import build_freexima as bf
    bf.set_stroke_metrics(40, 37)
    glyphs = bf.build_glyphs()
    cps = sorted(cp for cp in glyphs if cp != 0)
    arr_chars = (ctypes.c_uint16 * len(cps))(*cps)
    arr_glyphs = (ctypes.c_uint16 * len(cps))()
    ok = ct.CTFontGetGlyphsForCharacters(ct_font, arr_chars, arr_glyphs, len(cps))
    missing = [hex(cps[i]) for i in range(len(cps)) if arr_glyphs[i] == 0]
    glyph_count = ct.CTFontGetGlyphCount(ct_font)
    traits = ct.CTFontGetSymbolicTraits(ct_font)
    slant = ct.CTFontGetSlantAngle(ct_font)
    print(f"[{label}] glyph_count={glyph_count}, mapped={len(cps)}, ok={ok}, missing={missing}, traits=0x{traits:x}, slant={slant:.1f}°")
    assert not missing, f"[{label}] Missing glyphs in CoreText cmap: {missing}"


def verify_family_resolution(style_files):
    urls = []
    for _, path in style_files:
        b = path.encode("utf-8")
        url = cf.CFURLCreateFromFileSystemRepresentation(None, b, len(b), False)
        assert url, f"CFURLCreateFromFileSystemRepresentation failed for {path}"
        ct.CTFontManagerRegisterFontsForURL(url, 1, None)
        urls.append(url)
    try:
        q_cf = cf.CFStringCreateWithCString(None, b"Freexima", kCFStringEncodingUTF8)
        f = ct.CTFontCreateWithName(q_cf, 20.0, None)
        ps_cf = ct.CTFontCopyPostScriptName(f)
        fn_cf = ct.CTFontCopyFullName(f)
        ps = cfstr_to_py(ps_cf)
        fn = cfstr_to_py(fn_cf)
        print(f"In-process CTFontCreateWithName('Freexima') -> ps={ps!r}, full={fn!r}")
        assert ps == "Freexima-Regular", f"Expected 'Freexima-Regular', got {ps!r}"
        cf.CFRelease(fn_cf)
        cf.CFRelease(ps_cf)
        cf.CFRelease(f)
        cf.CFRelease(q_cf)
    finally:
        for url in urls:
            ct.CTFontManagerUnregisterFontsForURL(url, 1, None)
            cf.CFRelease(url)


def load_cg_font(path):
    provider = cg.CGDataProviderCreateWithFilename(path.encode("utf-8"))
    assert provider, f"CGDataProviderCreateWithFilename failed for {path}"
    cg_font = cg.CGFontCreateWithDataProvider(provider)
    assert cg_font, f"CGFontCreateWithDataProvider returned NULL for {path}"
    return provider, cg_font


def main():
    style_files = [
        ("Thin", os.path.join(BASE_DIR, "Freexima-Thin.ttf")),
        ("Thin Italic", os.path.join(BASE_DIR, "Freexima-ThinItalic.ttf")),
        ("Light", os.path.join(BASE_DIR, "Freexima-Light.ttf")),
        ("Light Italic", os.path.join(BASE_DIR, "Freexima-LightItalic.ttf")),
        ("Regular", os.path.join(BASE_DIR, "Freexima-Regular.ttf")),
        ("Italic", os.path.join(BASE_DIR, "Freexima-Italic.ttf")),
        ("Bold", os.path.join(BASE_DIR, "Freexima-Bold.ttf")),
        ("Bold Italic", os.path.join(BASE_DIR, "Freexima-BoldItalic.ttf")),
    ]

    loaded = {}
    providers = []
    for label, path in style_files:
        prov, cg_font = load_cg_font(path)
        providers.append((prov, cg_font))
        loaded[label] = cg_font
        ct_font_36 = ct.CTFontCreateWithGraphicsFont(cg_font, 36.0, None, None)
        assert ct_font_36, f"CTFontCreateWithGraphicsFont failed for {label}"
        ps_cf = ct.CTFontCopyPostScriptName(ct_font_36)
        fam_cf = ct.CTFontCopyFamilyName(ct_font_36)
        ps_name = cfstr_to_py(ps_cf)
        fam_name = cfstr_to_py(fam_cf)
        print(
            f"[{label}] Family={fam_name!r}, PostScript={ps_name!r}, "
            f"ascent={ct.CTFontGetAscent(ct_font_36):.2f}, descent={ct.CTFontGetDescent(ct_font_36):.2f}, "
            f"cap={ct.CTFontGetCapHeight(ct_font_36):.2f}, xH={ct.CTFontGetXHeight(ct_font_36):.2f}"
        )
        verify_all_codepoints(ct_font_36, label)
        cf.CFRelease(ps_cf)
        cf.CFRelease(fam_cf)
        cf.CFRelease(ct_font_36)

    verify_family_resolution(style_files)

    has_ref = bool(REF_PNG and os.path.exists(REF_PNG))
    if has_ref:
        ref_w, ref_h, ref_rgba = read_png_rgba(REF_PNG)
    else:
        ref_w, ref_h = 1024, 54

    thin_rgba = render_lines_rgba(loaded["Thin"], ref_w, ref_h, [(PANGRAM, 36.0, 12.0, 39.0, (0.0, 0.0, 0.0))])
    reg_rgba = render_lines_rgba(loaded["Regular"], ref_w, ref_h, [(PANGRAM, 33.4, 14.0, 38.0, (0.0, 0.0, 0.0))])
    pangram_path = os.path.join(BASE_DIR, "freexima_pangram.png")
    write_png_rgba(pangram_path, ref_w, ref_h, reg_rgba)

    if has_ref:
        comp_path = os.path.join(BASE_DIR, "freexima_comparison.png")
        make_comparison_png(ref_w, ref_h, ref_rgba, thin_rgba, comp_path)

    spec_path = os.path.join(BASE_DIR, "freexima_specimen.png")
    make_specimen_png(loaded["Regular"], spec_path)

    fam_path = os.path.join(BASE_DIR, "freexima_family.png")
    make_family_png(loaded, fam_path)

    html_path = os.path.join(BASE_DIR, "specimen.html")
    write_specimen_html(html_path)

    if has_ref:
        ref_m = measure_image(ref_w, ref_h, ref_rgba)
        print("Reference metrics:", ref_m)
    print("Freexima Thin metrics:   ", measure_image(ref_w, ref_h, thin_rgba))
    print("Freexima Regular metrics:", measure_image(ref_w, ref_h, reg_rgba))

    for prov, cgf in providers:
        cg.CGFontRelease(cgf)
        cg.CGDataProviderRelease(prov)


if __name__ == "__main__":
    main()

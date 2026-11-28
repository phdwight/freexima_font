#!/usr/bin/env python3
"""
Extended Glyph Definitions for Freexima
Adds Latin-1 Supplement, Latin Extended-A, spacing modifiers, typographic
punctuation, currencies, fractions/superscripts, math operators, Greek
constants, arrows, and standard ligatures. Parametric for Regular & Bold.
"""

import math


# ==============================================================================
# Contour Geometry Utilities
# ==============================================================================
def translate_contours(contours, dx, dy):
    return [[(int(round(x + dx)), int(round(y + dy)), on) for x, y, on in c] for c in contours]


def _pt_clean(contour):
    rounded = [(int(round(x)), int(round(y)), bool(on)) for x, y, on in contour]
    out = []
    for pt in rounded:
        if not out:
            out.append(pt)
        else:
            px, py, pon = out[-1]
            if pt[0] == px and pt[1] == py:
                if pt[2] and not pon:
                    out[-1] = pt
                continue
            out.append(pt)
    if len(out) > 1 and out[0][0] == out[-1][0] and out[0][1] == out[-1][1]:
        if out[-1][2] and not out[0][2]:
            out[0] = out[-1]
        out.pop()
    return out


def scale_contours(contours, sx, sy, cx=0.0, cy=0.0):
    out = []
    flip = (sx * sy) < 0
    for c in contours:
        scaled = [(cx + (x - cx) * sx, cy + (y - cy) * sy, on) for x, y, on in c]
        if flip:
            scaled.reverse()
        out.append(_pt_clean(scaled))
    return out


def contours_bbox(contours):
    xs = [p[0] for c in contours for p in c]
    ys = [p[1] for c in contours for p in c]
    if not xs:
        return (0, 0, 0, 0)
    return (min(xs), min(ys), max(xs), max(ys))


def contours_center_x(contours, adv):
    if not contours:
        return adv * 0.5
    xmin, _, xmax, _ = contours_bbox(contours)
    return 0.5 * (xmin + xmax)


# ==============================================================================
# Diacritic Accent Shapes (centered at x=0, bottom at y=0 for top accents)
# ==============================================================================
def build_accents(bf):
    SW, SH = bf.SW, bf.SH
    dW = SW - 40
    dH = SH - 37
    hw_acc = 17.5 + dW * 0.35
    dot_w = int(44 + dW * 0.65)
    dot_h = int(46 + dH * 0.65)

    def acute():
        w_b = 36 + int(dW * 0.55)
        w_t = 50 + int(dW * 0.6)
        return [bf.poly_contour([(-62, 0), (-62 + w_b, 0), (88 + int(dW * 0.25), 128), (88 + int(dW * 0.25) - w_t, 128)])]

    def grave():
        w_b = 36 + int(dW * 0.55)
        w_t = 50 + int(dW * 0.6)
        return [bf.poly_contour([(62 - w_b, 0), (62, 0), (-88 - int(dW * 0.25) + w_t, 128), (-88 - int(dW * 0.25), 128)])]

    def circumflex():
        return [bf.stroke_polyline_open([(-105, 0), (0, 118), (105, 0)], hw=hw_acc)]

    def caron():
        return [bf.stroke_polyline_open([(-105, 118), (0, 0), (105, 118)], hw=hw_acc)]

    def tilde():
        return [bf.stroke_cubic_chain([
            ((-128, 12), (-72, 92), (-32, 92), (0, 44)),
            ((0, 44), (32, -4), (72, -4), (128, 76)),
        ], hwx=hw_acc, hwy=hw_acc, samples_per_seg=5)]

    def dieresis():
        dx = 66 + int(dW * 0.45)
        return [
            bf.rect_contour(-dx - dot_w * 0.5, 0, -dx + dot_w * 0.5, dot_h),
            bf.rect_contour(dx - dot_w * 0.5, 0, dx + dot_w * 0.5, dot_h),
        ]

    def macron():
        return [bf.rect_contour(-112 - int(dW * 0.2), 0, 112 + int(dW * 0.2), int(35 + dH * 0.72))]

    def breve():
        return [bf.stroke_cubic_chain([
            ((-102, 94), (-78, 12), (78, 12), (102, 94)),
        ], hwx=hw_acc, hwy=hw_acc, samples_per_seg=6)]

    def ring():
        r_out = 68 + int(dW * 0.35)
        r_in = 34
        cy = r_out
        return [
            bf.ellipse_contour(0, cy, r_out, r_out, is_hole=False),
            bf.ellipse_contour(0, cy, r_in, r_in, is_hole=True),
        ]

    def dotaccent():
        return [bf.rect_contour(-dot_w * 0.5, 0, dot_w * 0.5, dot_h)]

    def hungarumlaut():
        w_b = 34 + int(dW * 0.45)
        w_t = 48 + int(dW * 0.5)
        return [
            bf.poly_contour([(-116, 0), (-116 + w_b, 0), (26, 128), (26 - w_t, 128)]),
            bf.poly_contour([(8 + int(dW * 0.25), 0), (8 + int(dW * 0.25) + w_b, 0), (150 + int(dW * 0.25), 128), (150 + int(dW * 0.25) - w_t, 128)]),
        ]

    def cedilla():
        hw_c = 16.5 + dW * 0.32
        return [bf.stroke_cubic_chain([
            ((6, 4), (-14, -42), (-20, -68), (-18, -74)),
            ((-18, -74), (38, -72), (62, -98), (62, -132)),
            ((62, -132), (62, -172), (24, -190), (-42, -174)),
        ], hwx=hw_c, hwy=hw_c, samples_per_seg=5)]

    def ogonek():
        hw_o = 16.5 + dW * 0.32
        return [bf.stroke_cubic_chain([
            ((12, 6), (-36, -48), (-56, -112), (-32, -158)),
            ((-32, -158), (-10, -192), (34, -186), (62, -158)),
        ], hwx=hw_o, hwy=hw_o, samples_per_seg=5)]

    return {
        "acute": acute(),
        "grave": grave(),
        "circumflex": circumflex(),
        "caron": caron(),
        "tilde": tilde(),
        "dieresis": dieresis(),
        "macron": macron(),
        "breve": breve(),
        "ring": ring(),
        "dotaccent": dotaccent(),
        "hungarumlaut": hungarumlaut(),
        "cedilla": cedilla(),
        "ogonek": ogonek(),
    }


def add_extended_glyphs(glyphs, bf=None):
    if bf is None:
        import build_freexima as bf

    UPM, CAP, ASC, T_ASC, XH, DESC, OV = bf.UPM, bf.CAP, bf.ASC, bf.T_ASC, bf.XH, bf.DESC, bf.OV
    SW, SH, HSW, HSH = bf.SW, bf.SH, bf.HSW, bf.HSH
    dW = SW - 40
    dH = SH - 37

    dot_w = int(44 + dW * 0.72)
    dot_h = int(46 + dH * 0.72)
    thin_st = int(36 + dW * 0.76)

    accents = build_accents(bf)

    def add(cp, name, adv, contours):
        glyphs[cp] = (name, int(round(adv)), contours)

    def compose(cp, name, base_cp, acc_name, is_upper=False, dx=0, dy=0):
        _, adv, base_cs = glyphs[base_cp]
        cx = contours_center_x(base_cs, adv) + dx
        if acc_name in ("cedilla", "ogonek"):
            if acc_name == "ogonek":
                xmin, ymin, xmax, ymax = contours_bbox(base_cs)
                ch = chr(base_cp)
                if ch in ("A", "a"):
                    ax = xmax - 22 - int(dW * 0.25) + dx
                elif ch in ("E", "e"):
                    ax = xmax - 48 + dx
                elif ch in ("U", "u", "I", "i", "ı"):
                    ax = cx + dx
                else:
                    ax = xmax - 30 + dx
                ay = ymin + dy
            else:
                ax = cx
                ay = 0 + dy
        else:
            _, _, _, ymax = contours_bbox(base_cs)
            base_top = max(CAP, ymax) if is_upper else max(XH, ymax)
            ay = base_top + (46 if is_upper else 54) + dy
            ax = cx
        acc_cs = translate_contours(accents[acc_name], ax, ay)
        add(cp, name, adv, [list(c) for c in base_cs] + acc_cs)

    # --------------------------------------------------------------------------
    # Special Latin Letters
    # --------------------------------------------------------------------------
    # 0x0131 dotless i
    add(0x0131, "dotlessi", 192 + int(dW * 0.65), [bf.rect_contour(76, 0, 76 + SW, XH)])
    # 0x0130 Idotaccent
    compose(0x0130, "Idotaccent", ord("I"), "dotaccent", is_upper=True)

    # 0x00C6 AE
    def glyph_AE():
        sx0 = 420 + int(dW * 0.75)
        sx1 = sx0 + SW
        x0 = 22
        bar_y_bot, bar_y_top = 200, 200 + SH
        mid_b, mid_t = 342, 342 + SH
        r_top = 855 + int(dW * 1.45)
        r_mid = 825 + int(dW * 1.45)
        r_bot = 865 + int(dW * 1.45)
        t_l = bf.v_norm(sx0 - x0, CAP)
        hs = SW / abs(t_l[1])
        s_top = (sx0 - (x0 + hs)) / t_l[0]
        tri_top = (sx0, s_top * t_l[1])
        s_bl = bar_y_top / t_l[1]
        tri_bl = (x0 + hs + s_bl * t_l[0], bar_y_top)
        s_bot = bar_y_bot / t_l[1]
        bot_in_l = (x0 + hs + s_bot * t_l[0], bar_y_bot)

        outer = bf.poly_contour([
            (x0, 0), (sx0 - 4, CAP), (r_top, CAP), (r_top, CAP - SH),
            (sx1, CAP - SH), (sx1, mid_t), (r_mid, mid_t), (r_mid, mid_b),
            (sx1, mid_b), (sx1, SH), (r_bot, SH), (r_bot, 0),
            (sx0, 0), (sx0, bar_y_bot), bot_in_l, (x0 + hs, 0),
        ], is_hole=False)
        inner = bf.poly_contour([
            tri_top, (sx0, bar_y_top), tri_bl,
        ], is_hole=True)
        return [outer, inner]

    add(0x00C6, "AE", 915 + int(dW * 1.55), glyph_AE())

    # 0x00E6 ae
    def glyph_ae():
        x0, x1 = 52, 420 + int(dW * 0.85)
        sx0, sx1 = x1 - SW, x1
        bar_y_top = 294 + int(dH * 0.55)
        bar_y_bot = bar_y_top - SH
        cx_b = 0.5 * (x0 + sx0)
        arch_top_cx = 0.5 * (x0 + x1) + 12

        ex0, ex1 = sx0, 816 + int(dW * 1.65)
        ecx = 0.5 * (ex0 + ex1)
        ecy = 0.5 * XH
        erx_out, ery_out = 0.5 * (ex1 - ex0), 0.5 * XH + OV
        erx_in, ery_in = erx_out - SW, ery_out - SH
        eb_top = 278 + int(dH * 0.35)
        eb_bot = eb_top - SH

        a_out = []
        a_out.extend(bf.cubic_to_tt_pts((x0 + 28, 412), (x0 + 82, XH + OV), (sx1 - 110 - int(dW * 0.3), XH + OV), (arch_top_cx, XH + OV), steps=4))
        a_out.extend(bf.cubic_to_tt_pts((arch_top_cx, XH + OV), (sx1 - 35 - int(dW * 0.2), XH + OV), (sx1, 455), (sx1, 345), steps=4))
        a_out.extend([(sx1, 0, True), (sx0, 0, True), (sx0, 58, True)])
        a_out.extend(bf.cubic_to_tt_pts((sx0, 58), (sx0 - 40, -OV), (cx_b + 28, -OV), (cx_b - 8, -OV), steps=4))
        a_out.extend(bf.cubic_to_tt_pts((cx_b - 8, -OV), (x0 + 24, -OV), (x0, 50), (x0, 140), steps=4))
        a_out.extend(bf.cubic_to_tt_pts((x0, 140), (x0, 245), (x0 + 46 + int(dW * 0.2), bar_y_top), (sx0, bar_y_top), steps=4))
        a_out.append((sx0, 345, True))
        a_out.extend(bf.cubic_to_tt_pts((sx0, 345), (sx0, 428 - int(dH * 0.35)), (sx0 - 36, XH + OV - SH), (arch_top_cx - 4, XH + OV - SH), steps=4))
        a_out.extend(bf.cubic_to_tt_pts((arch_top_cx - 4, XH + OV - SH), (sx0 - 100, XH + OV - SH), (x0 + 50 + SW, 435), (x0 + 14 + SW, 385), steps=4))
        a_out = bf.enforce_winding(bf.pt_clean(a_out), is_hole=False)

        ix0 = x0 + SW
        a_in = []
        a_in.extend(bf.cubic_to_tt_pts((sx0, bar_y_bot), (ix0 + 38, bar_y_bot), (ix0, 225), (ix0, 140), steps=4))
        a_in.extend(bf.cubic_to_tt_pts((ix0, 140), (ix0, 68), (ix0 + 32, SH - OV), (cx_b - 4, SH - OV), steps=4))
        a_in.extend(bf.cubic_to_tt_pts((cx_b - 4, SH - OV), (cx_b + 36, SH - OV), (sx0 - 30, 32), (sx0, 92), steps=4))
        a_in = bf.enforce_winding(bf.pt_clean(a_in), is_hole=True)

        s_in_top = max(-0.98, min(0.98, (eb_top - ecy) / ery_in))
        ang_in_top = math.degrees(math.asin(s_in_top))
        s_out_bot = max(-0.98, min(0.98, (eb_bot - ecy) / ery_out))
        ang_out_bot = math.degrees(math.asin(s_out_bot))
        s_in_bot = max(-0.98, min(0.98, (eb_bot - ecy) / ery_in))
        ang_in_bot = 180.0 - math.degrees(math.asin(s_in_bot))

        e_out = []
        e_out.extend(bf.ellipse_arc_tt_pts(ecx, ecy, erx_out, ery_out, 322.0, ang_out_bot, 38.0))
        e_out.append((ecx + erx_out * math.cos(math.radians(ang_out_bot)), eb_bot, True))
        e_out.append((ecx + erx_in * math.cos(math.radians(ang_in_bot)), eb_bot, True))
        e_out.extend(bf.ellipse_arc_tt_pts(ecx, ecy, erx_in, ery_in, ang_in_bot, 318.0, 38.0))
        e_out.append((ecx + erx_in * math.cos(math.radians(318.0)), ecy + ery_in * math.sin(math.radians(318.0)), True))
        e_out.append((ecx + erx_out * math.cos(math.radians(322.0)), ecy + ery_out * math.sin(math.radians(322.0)), True))
        e_out = bf.enforce_winding(bf.pt_clean(e_out), is_hole=False)

        ang_in_left = 180.0 - ang_in_top
        e_in = bf.ellipse_arc_tt_pts(ecx, ecy, erx_in, ery_in, ang_in_top, ang_in_left, 38.0)
        e_in.append((ecx + erx_in * math.cos(math.radians(ang_in_left)), eb_top, True))
        e_in = bf.enforce_winding(bf.pt_clean(e_in), is_hole=True)

        return [a_out, a_in, e_out, e_in]

    add(0x00E6, "ae", 866 + int(dW * 1.7), glyph_ae())

    # 0x0152 OE
    def glyph_OE():
        cx, cy = 345 + int(dW * 0.42), 0.5 * CAP
        rx_out, ry_out = 295 + int(dW * 0.42), 0.5 * CAP + OV
        o_out = bf.ellipse_contour(cx, cy, rx_out, ry_out, is_hole=False)
        o_in = bf.ellipse_contour(cx, cy, rx_out - SW, ry_out - SH, is_hole=True)
        sx0 = 568 + int(dW * 0.85)
        sx1 = sx0 + SW
        mid_b, mid_t = 342, 342 + SH
        r_t = 1005 + int(dW * 1.55)
        r_m = 975 + int(dW * 1.55)
        r_b = 1015 + int(dW * 1.55)
        e_bar = bf.poly_contour([
            (sx0, 0), (sx0, CAP), (r_t, CAP), (r_t, CAP - SH),
            (sx1, CAP - SH), (sx1, mid_t), (r_m, mid_t), (r_m, mid_b),
            (sx1, mid_b), (sx1, SH), (r_b, SH), (r_b, 0),
        ], is_hole=False)
        return [o_out, o_in, e_bar]

    add(0x0152, "OE", 1065 + int(dW * 1.6), glyph_OE())

    # 0x0153 oe
    def glyph_oe():
        cx, cy = 276 + int(dW * 0.42), 0.5 * XH
        rx_out, ry_out = 226 + int(dW * 0.42), 0.5 * XH + OV
        o_out = bf.ellipse_contour(cx, cy, rx_out, ry_out, is_hole=False)
        o_in = bf.ellipse_contour(cx, cy, rx_out - SW, ry_out - SH, is_hole=True)

        ex0, ex1 = 462 + int(dW * 0.85), 898 + int(dW * 1.65)
        ecx = 0.5 * (ex0 + ex1)
        erx_out, ery_out = 0.5 * (ex1 - ex0), 0.5 * XH + OV
        erx_in, ery_in = erx_out - SW, ery_out - SH
        eb_top = 278 + int(dH * 0.35)
        eb_bot = eb_top - SH
        s_in_top = max(-0.98, min(0.98, (eb_top - cy) / ery_in))
        ang_in_top = math.degrees(math.asin(s_in_top))
        s_out_bot = max(-0.98, min(0.98, (eb_bot - cy) / ery_out))
        ang_out_bot = math.degrees(math.asin(s_out_bot))
        s_in_bot = max(-0.98, min(0.98, (eb_bot - cy) / ery_in))
        ang_in_bot = 180.0 - math.degrees(math.asin(s_in_bot))

        e_out = []
        e_out.extend(bf.ellipse_arc_tt_pts(ecx, cy, erx_out, ery_out, 322.0, ang_out_bot, 38.0))
        e_out.append((ecx + erx_out * math.cos(math.radians(ang_out_bot)), eb_bot, True))
        e_out.append((ecx + erx_in * math.cos(math.radians(ang_in_bot)), eb_bot, True))
        e_out.extend(bf.ellipse_arc_tt_pts(ecx, cy, erx_in, ery_in, ang_in_bot, 318.0, 38.0))
        e_out.append((ecx + erx_in * math.cos(math.radians(318.0)), cy + ery_in * math.sin(math.radians(318.0)), True))
        e_out.append((ecx + erx_out * math.cos(math.radians(322.0)), cy + ery_out * math.sin(math.radians(322.0)), True))
        e_out = bf.enforce_winding(bf.pt_clean(e_out), is_hole=False)

        ang_in_left = 180.0 - ang_in_top
        e_in = bf.ellipse_arc_tt_pts(ecx, cy, erx_in, ery_in, ang_in_top, ang_in_left, 38.0)
        e_in.append((ecx + erx_in * math.cos(math.radians(ang_in_left)), eb_top, True))
        e_in = bf.enforce_winding(bf.pt_clean(e_in), is_hole=True)

        return [o_out, o_in, e_out, e_in]

    add(0x0153, "oe", 948 + int(dW * 1.7), glyph_oe())

    # 0x00DF germandbls (ß)
    def glyph_germandbls():
        sx0, sx1 = 68, 68 + SW
        rx_u = 435 + int(dW * 0.85)
        rx_l = 472 + int(dW * 0.85)
        cx_t = 258 + int(dW * 0.45)
        x_w = 275 + int(dW * 0.45)
        x_w_in = 222 + int(dW * 0.45)
        outer = [
            (sx0, 0, True),
            (sx0, 520, True),
        ]
        outer.extend(bf.cubic_to_tt_pts((sx0, 520), (sx0, CAP + OV), (125 + int(dW * 0.35), CAP + OV), (cx_t, CAP + OV), steps=4))
        outer.extend(bf.cubic_to_tt_pts((cx_t, CAP + OV), (380 + int(dW * 0.65), CAP + OV), (rx_u, 645), (rx_u, 545), steps=4))
        outer.extend(bf.cubic_to_tt_pts((rx_u, 545), (rx_u, 445), (365 + int(dW * 0.6), 405), (x_w, 385), steps=4))
        outer.extend(bf.cubic_to_tt_pts((x_w, 385), (415 + int(dW * 0.7), 365), (rx_l, 295), (rx_l, 185), steps=4))
        outer.extend(bf.cubic_to_tt_pts((rx_l, 185), (rx_l, 55), (410 + int(dW * 0.7), -OV), (295 + int(dW * 0.45), -OV), steps=4))
        outer.extend(bf.cubic_to_tt_pts((295 + int(dW * 0.45), -OV), (242 + int(dW * 0.4), -OV), (205 + int(dW * 0.4), 8), (185 + int(dW * 0.4), 32), steps=3))
        outer.append((205 + int(dW * 0.4), 62 + int(dH * 0.4), True))
        outer.extend(bf.cubic_to_tt_pts((205 + int(dW * 0.4), 62 + int(dH * 0.4)), (228 + int(dW * 0.4), 38 + int(dH * 0.3)), (258 + int(dW * 0.4), SH - OV), (295 + int(dW * 0.45), SH - OV), steps=3))
        outer.extend(bf.cubic_to_tt_pts((295 + int(dW * 0.45), SH - OV), (382 + int(dW * 0.5), SH - OV), (rx_l - SW, 75), (rx_l - SW, 185), steps=4))
        outer.extend(bf.cubic_to_tt_pts((rx_l - SW, 185), (rx_l - SW, 285), (385 + int(dW * 0.5), 355), (x_w_in, 362 - int(dH * 0.3)), steps=4))
        outer.append((x_w_in, 398 + int(dH * 0.3), True))
        outer.extend(bf.cubic_to_tt_pts((x_w_in, 398 + int(dH * 0.3)), (332 + int(dW * 0.45), 412), (rx_u - SW, 455), (rx_u - SW, 545), steps=4))
        outer.extend(bf.cubic_to_tt_pts((rx_u - SW, 545), (rx_u - SW, 622), (355 + int(dW * 0.45), CAP + OV - SH), (cx_t, CAP + OV - SH), steps=4))
        outer.extend(bf.cubic_to_tt_pts((cx_t, CAP + OV - SH), (145 + int(dW * 0.4), CAP + OV - SH), (sx1, 635), (sx1, 520), steps=4))
        outer.append((sx1, 0, True))
        return [bf.enforce_winding(bf.pt_clean(outer), is_hole=False)]

    add(0x00DF, "germandbls", 535 + int(dW * 0.9), glyph_germandbls())

    # 0x00D0 Eth (Ð) & 0x0110 Dcroat (Đ)
    def glyph_Eth():
        _, adv, d_cs = glyphs[ord("D")]
        bar = bf.rect_contour(-8, 342, 290 + int(dW * 0.7), 342 + SH)
        return [list(c) for c in d_cs] + [bar]

    add(0x00D0, "Eth", 680 + int(dW * 0.9), glyph_Eth())
    add(0x0110, "Dcroat", 680 + int(dW * 0.9), glyph_Eth())

    # 0x00F0 eth (ð)
    def glyph_eth():
        x0, x1 = 50, 524 + int(dW * 0.85)
        cx, cy = 0.5 * (x0 + x1), 0.5 * XH
        rx_out, ry_out = 0.5 * (x1 - x0), 0.5 * XH + OV
        rx_in, ry_in = rx_out - SW, ry_out - SH
        bowl_out = bf.ellipse_contour(cx, cy, rx_out, ry_out, is_hole=False)
        bowl_in = bf.ellipse_contour(cx, cy, rx_in, ry_in, is_hole=True)
        stem = bf.stroke_cubic_chain([
            ((x1 - 38, 330), (x1 - 54, 545), (365 + int(dW * 0.5), 650), (165 + int(dW * 0.2), CAP - 12)),
        ], hwx=HSW, hwy=HSH, samples_per_seg=6)
        hw_s = 17 + dW * 0.35
        slash = bf.stroke_line((195 + int(dW * 0.2), 535), (455 + int(dW * 0.6), 685), hwx=hw_s, hwy=hw_s)
        return [bowl_out, bowl_in, stem, slash]

    add(0x00F0, "eth", 574 + int(dW * 0.9), glyph_eth())

    # 0x00DE Thorn (Þ)
    def glyph_Thorn():
        x0, sx1 = 76, 76 + SW
        bar_b, bar_t = 165 - int(dH * 0.2), 535 + int(dH * 0.2)
        rx_max = 535 + int(dW * 0.85)
        sh_x = 295 + int(dW * 0.4)
        pts = [(x0, 0, True), (x0, CAP, True), (sx1, CAP, True), (sx1, bar_t, True), (sh_x, bar_t, True)]
        pts.extend(bf.cubic_to_tt_pts((sh_x, bar_t), (465 + int(dW * 0.6), bar_t), (rx_max, 470), (rx_max, 350), steps=4))
        pts.extend(bf.cubic_to_tt_pts((rx_max, 350), (rx_max, 230), (465 + int(dW * 0.6), bar_b), (sh_x, bar_b), steps=4))
        pts.extend([(sx1, bar_b, True), (sx1, 0, True)])
        outer_c = bf.enforce_winding(bf.pt_clean(pts), is_hole=False)

        in_pts = [(sx1, bar_b + SH, True), (sx1, bar_t - SH, True), (sh_x, bar_t - SH, True)]
        in_pts.extend(bf.cubic_to_tt_pts((sh_x, bar_t - SH), (440 + int(dW * 0.5), bar_t - SH), (rx_max - SW, 448), (rx_max - SW, 350), steps=4))
        in_pts.extend(bf.cubic_to_tt_pts((rx_max - SW, 350), (rx_max - SW, 252), (440 + int(dW * 0.5), bar_b + SH), (sh_x, bar_b + SH), steps=4))
        inner_c = bf.enforce_winding(bf.pt_clean(in_pts), is_hole=True)
        return [outer_c, inner_c]

    add(0x00DE, "Thorn", 575 + int(dW * 0.9), glyph_Thorn())

    # 0x00FE thorn (þ)
    add(0x00FE, "thorn", 574 + int(dW * 0.9), bf.make_round_bowl_with_stem(62, 524 + int(dW * 0.85), DESC, ASC, 0, XH, "left"))

    # 0x00D8 Oslash (Ø) & 0x00F8 oslash (ø)
    def glyph_Oslash():
        _, adv, o_cs = glyphs[ord("O")]
        hw_s = 18 + dW * 0.35
        slash = bf.stroke_line((105, -55), (643 + int(dW * 0.9), CAP + 55), hwx=hw_s, hwy=hw_s)
        return [list(c) for c in o_cs] + [slash]

    def glyph_oslash():
        _, adv, o_cs = glyphs[ord("o")]
        hw_s = 17 + dW * 0.35
        slash = bf.stroke_line((85, -45), (513 + int(dW * 0.9), XH + 45), hwx=hw_s, hwy=hw_s)
        return [list(c) for c in o_cs] + [slash]

    add(0x00D8, "Oslash", 748 + int(dW * 0.9), glyph_Oslash())
    add(0x00F8, "oslash", 598 + int(dW * 0.9), glyph_oslash())

    # 0x0141 Lslash (Ł) & 0x0142 lslash (ł)
    def glyph_Lslash():
        _, adv, l_cs = glyphs[ord("L")]
        hw_s = 17 + dW * 0.32
        slash = bf.stroke_line((14, 245), (228 + int(dW * 0.7), 395), hwx=hw_s, hwy=hw_s)
        return [list(c) for c in l_cs] + [slash]

    def glyph_lslash():
        _, adv, l_cs = glyphs[ord("l")]
        hw_s = 16.5 + dW * 0.32
        slash = bf.stroke_line((12, 275), (186 + int(dW * 0.7), 405), hwx=hw_s, hwy=hw_s)
        return [list(c) for c in l_cs] + [slash]

    add(0x0141, "Lslash", 495 + int(dW * 0.7), glyph_Lslash())
    add(0x0142, "lslash", 210 + int(dW * 0.95), translate_contours(glyph_lslash(), 9 + int(dW * 0.1), 0))

    # 0x0111 dcroat (đ)
    def glyph_dcroat():
        _, adv, d_cs = glyphs[ord("d")]
        bar = bf.rect_contour(335 + int(dW * 0.55), 582, 555 + int(dW * 0.9), 582 + int(34 + dH * 0.75))
        return [list(c) for c in d_cs] + [bar]

    add(0x0111, "dcroat", 574 + int(dW * 0.9), glyph_dcroat())

    # 0x0192 florin (ƒ)
    def glyph_florin():
        dx = int(dW * 0.75)
        stem = bf.stroke_cubic_chain([
            ((65, -145), (105, -196), (175, -192), (198 + dx * 0.3, -75)),
            ((198 + dx * 0.3, -75), (228 + dx * 0.4, 85), (262 + dx * 0.5, 425), (292 + dx * 0.6, 585)),
            ((292 + dx * 0.6, 585), (312 + dx * 0.7, 688), (372 + dx * 0.8, CAP + OV - HSH), (432 + dx, 658)),
        ], hwx=HSW, hwy=HSH, samples_per_seg=5)
        bar = bf.rect_contour(118, XH - SH, 392 + dx, XH)
        return [stem, bar]

    add(0x0192, "florin", 460 + int(dW * 0.75), glyph_florin())

    # 0xFB01 fi & 0xFB02 fl
    def glyph_fi():
        _, _, f_cs = glyphs[ord("f")]
        ix0 = 318 + int(dW * 0.85)
        bridge = bf.rect_contour(260 + int(dW * 0.5), XH - SH, ix0 + SW, XH)
        i_stem = bf.rect_contour(ix0, 0, ix0 + SW, XH)
        dot_pad = 2 if dW == 0 else 0
        i_dot = bf.rect_contour(ix0 - dot_pad, T_ASC - dot_h, ix0 + SW + dot_pad, T_ASC)
        return [list(c) for c in f_cs] + [bridge, i_stem, i_dot]

    def glyph_fl():
        _, _, f_cs = glyphs[ord("f")]
        lx0 = 318 + int(dW * 0.85)
        bridge = bf.rect_contour(260 + int(dW * 0.5), XH - SH, lx0 + SW, XH)
        l_stem = bf.rect_contour(lx0, 0, lx0 + SW, ASC)
        return [list(c) for c in f_cs] + [bridge, l_stem]

    add(0xFB01, "fi", 435 + int(dW * 1.45), glyph_fi())
    add(0xFB02, "fl", 435 + int(dW * 1.45), glyph_fl())

    # --------------------------------------------------------------------------
    # Latin-1 Supplement Accented Letters (0x00C0..0x00FF)
    # --------------------------------------------------------------------------
    compose(0x00C0, "Agrave", ord("A"), "grave", is_upper=True)
    compose(0x00C1, "Aacute", ord("A"), "acute", is_upper=True)
    compose(0x00C2, "Acircumflex", ord("A"), "circumflex", is_upper=True)
    compose(0x00C3, "Atilde", ord("A"), "tilde", is_upper=True)
    compose(0x00C4, "Adieresis", ord("A"), "dieresis", is_upper=True)
    compose(0x00C5, "Aring", ord("A"), "ring", is_upper=True, dy=-12)
    compose(0x00C7, "Ccedilla", ord("C"), "cedilla", is_upper=True, dx=20)
    compose(0x00C8, "Egrave", ord("E"), "grave", is_upper=True)
    compose(0x00C9, "Eacute", ord("E"), "acute", is_upper=True)
    compose(0x00CA, "Ecircumflex", ord("E"), "circumflex", is_upper=True)
    compose(0x00CB, "Edieresis", ord("E"), "dieresis", is_upper=True)
    compose(0x00CC, "Igrave", ord("I"), "grave", is_upper=True)
    compose(0x00CD, "Iacute", ord("I"), "acute", is_upper=True)
    compose(0x00CE, "Icircumflex", ord("I"), "circumflex", is_upper=True)
    compose(0x00CF, "Idieresis", ord("I"), "dieresis", is_upper=True)
    compose(0x00D1, "Ntilde", ord("N"), "tilde", is_upper=True)
    compose(0x00D2, "Ograve", ord("O"), "grave", is_upper=True)
    compose(0x00D3, "Oacute", ord("O"), "acute", is_upper=True)
    compose(0x00D4, "Ocircumflex", ord("O"), "circumflex", is_upper=True)
    compose(0x00D5, "Otilde", ord("O"), "tilde", is_upper=True)
    compose(0x00D6, "Odieresis", ord("O"), "dieresis", is_upper=True)
    compose(0x00D9, "Ugrave", ord("U"), "grave", is_upper=True)
    compose(0x00DA, "Uacute", ord("U"), "acute", is_upper=True)
    compose(0x00DB, "Ucircumflex", ord("U"), "circumflex", is_upper=True)
    compose(0x00DC, "Udieresis", ord("U"), "dieresis", is_upper=True)
    compose(0x00DD, "Yacute", ord("Y"), "acute", is_upper=True)

    compose(0x00E0, "agrave", ord("a"), "grave")
    compose(0x00E1, "aacute", ord("a"), "acute")
    compose(0x00E2, "acircumflex", ord("a"), "circumflex")
    compose(0x00E3, "atilde", ord("a"), "tilde")
    compose(0x00E4, "adieresis", ord("a"), "dieresis")
    compose(0x00E5, "aring", ord("a"), "ring", dy=-10)
    compose(0x00E7, "ccedilla", ord("c"), "cedilla", dx=12)
    compose(0x00E8, "egrave", ord("e"), "grave")
    compose(0x00E9, "eacute", ord("e"), "acute")
    compose(0x00EA, "ecircumflex", ord("e"), "circumflex")
    compose(0x00EB, "edieresis", ord("e"), "dieresis")
    compose(0x00EC, "igrave", 0x0131, "grave")
    compose(0x00ED, "iacute", 0x0131, "acute")
    compose(0x00EE, "icircumflex", 0x0131, "circumflex")
    compose(0x00EF, "idieresis", 0x0131, "dieresis")
    compose(0x00F1, "ntilde", ord("n"), "tilde")
    compose(0x00F2, "ograve", ord("o"), "grave")
    compose(0x00F3, "oacute", ord("o"), "acute")
    compose(0x00F4, "ocircumflex", ord("o"), "circumflex")
    compose(0x00F5, "otilde", ord("o"), "tilde")
    compose(0x00F6, "odieresis", ord("o"), "dieresis")
    compose(0x00F9, "ugrave", ord("u"), "grave")
    compose(0x00FA, "uacute", ord("u"), "acute")
    compose(0x00FB, "ucircumflex", ord("u"), "circumflex")
    compose(0x00FC, "udieresis", ord("u"), "dieresis")
    compose(0x00FD, "yacute", ord("y"), "acute")
    compose(0x00FF, "ydieresis", ord("y"), "dieresis")

    # --------------------------------------------------------------------------
    # Latin Extended-A Accented Letters
    # --------------------------------------------------------------------------
    compose(0x0100, "Amacron", ord("A"), "macron", is_upper=True)
    compose(0x0101, "amacron", ord("a"), "macron")
    compose(0x0102, "Abreve", ord("A"), "breve", is_upper=True)
    compose(0x0103, "abreve", ord("a"), "breve")
    compose(0x0104, "Aogonek", ord("A"), "ogonek", is_upper=True)
    compose(0x0105, "aogonek", ord("a"), "ogonek")
    compose(0x0106, "Cacute", ord("C"), "acute", is_upper=True, dx=18)
    compose(0x0107, "cacute", ord("c"), "acute", dx=10)
    compose(0x010C, "Ccaron", ord("C"), "caron", is_upper=True, dx=18)
    compose(0x010D, "ccaron", ord("c"), "caron", dx=10)
    compose(0x010E, "Dcaron", ord("D"), "caron", is_upper=True)
    _, d_adv, d_cs = glyphs[ord("d")]
    dc_x = 548 + int(dW * 0.85)
    add(0x010F, "dcaron", d_adv + 80 + int(dW * 0.2),
        [list(c) for c in d_cs] + [bf.poly_contour([(dc_x, 520), (dc_x + int(34 + dW * 0.5), 520), (dc_x + 72 + int(dW * 0.55), 700), (dc_x + 28, 700)])])
    compose(0x0112, "Emacron", ord("E"), "macron", is_upper=True)
    compose(0x0113, "emacron", ord("e"), "macron")
    compose(0x0118, "Eogonek", ord("E"), "ogonek", is_upper=True)
    compose(0x0119, "eogonek", ord("e"), "ogonek")
    compose(0x011A, "Ecaron", ord("E"), "caron", is_upper=True)
    compose(0x011B, "ecaron", ord("e"), "caron")
    compose(0x011E, "Gbreve", ord("G"), "breve", is_upper=True)
    compose(0x011F, "gbreve", ord("g"), "breve")
    compose(0x012A, "Imacron", ord("I"), "macron", is_upper=True)
    compose(0x012B, "imacron", 0x0131, "macron")
    compose(0x0143, "Nacute", ord("N"), "acute", is_upper=True)
    compose(0x0144, "nacute", ord("n"), "acute")
    compose(0x0147, "Ncaron", ord("N"), "caron", is_upper=True)
    compose(0x0148, "ncaron", ord("n"), "caron")
    compose(0x014C, "Omacron", ord("O"), "macron", is_upper=True)
    compose(0x014D, "omacron", ord("o"), "macron")
    compose(0x0154, "Racute", ord("R"), "acute", is_upper=True)
    compose(0x0155, "racute", ord("r"), "acute")
    compose(0x0158, "Rcaron", ord("R"), "caron", is_upper=True)
    compose(0x0159, "rcaron", ord("r"), "caron")
    compose(0x015A, "Sacute", ord("S"), "acute", is_upper=True)
    compose(0x015B, "sacute", ord("s"), "acute")
    compose(0x015E, "Scedilla", ord("S"), "cedilla", is_upper=True)
    compose(0x015F, "scedilla", ord("s"), "cedilla")
    compose(0x0160, "Scaron", ord("S"), "caron", is_upper=True)
    compose(0x0161, "scaron", ord("s"), "caron")
    compose(0x0164, "Tcaron", ord("T"), "caron", is_upper=True)
    _, t_adv, t_cs = glyphs[ord("t")]
    tc_x = 276 + int(dW * 0.65)
    add(0x0165, "tcaron", t_adv + 50 + int(dW * 0.2),
        [list(c) for c in t_cs] + [bf.poly_contour([(tc_x, 515), (tc_x + int(32 + dW * 0.5), 515), (tc_x + 68 + int(dW * 0.55), 680), (tc_x + 26, 680)])])
    compose(0x016A, "Umacron", ord("U"), "macron", is_upper=True)
    compose(0x016B, "umacron", ord("u"), "macron")
    compose(0x016E, "Uring", ord("U"), "ring", is_upper=True, dy=-12)
    compose(0x016F, "uring", ord("u"), "ring", dy=-10)
    compose(0x0178, "Ydieresis", ord("Y"), "dieresis", is_upper=True)
    compose(0x0179, "Zacute", ord("Z"), "acute", is_upper=True)
    compose(0x017A, "zacute", ord("z"), "acute")
    compose(0x017B, "Zdotaccent", ord("Z"), "dotaccent", is_upper=True)
    compose(0x017C, "zdotaccent", ord("z"), "dotaccent")
    compose(0x017D, "Zcaron", ord("Z"), "caron", is_upper=True)
    compose(0x017E, "zcaron", ord("z"), "caron")

    # Spacing Modifiers (0x02C6..0x02DD)
    add(0x02C6, "circumflex", 340 + int(dW * 0.5), translate_contours(accents["circumflex"], 170 + int(dW * 0.25), 565))
    add(0x02C7, "caron", 340 + int(dW * 0.5), translate_contours(accents["caron"], 170 + int(dW * 0.25), 565))
    add(0x02D8, "breve", 340 + int(dW * 0.5), translate_contours(accents["breve"], 170 + int(dW * 0.25), 565))
    add(0x02D9, "dotaccent", 240 + int(dW * 0.5), translate_contours(accents["dotaccent"], 120 + int(dW * 0.25), 580))
    add(0x02DA, "ring", 300 + int(dW * 0.5), translate_contours(accents["ring"], 150 + int(dW * 0.25), 560))
    add(0x02DB, "ogonek", 280 + int(dW * 0.5), translate_contours(accents["ogonek"], 140 + int(dW * 0.25), 0))
    add(0x02DC, "tilde", 360 + int(dW * 0.5), translate_contours(accents["tilde"], 180 + int(dW * 0.25), 565))
    add(0x02DD, "hungarumlaut", 360 + int(dW * 0.5), translate_contours(accents["hungarumlaut"], 180 + int(dW * 0.25), 565))

    # --------------------------------------------------------------------------
    # Latin-1 Supplement Symbols, Punctuation, Currencies & Fractions
    # --------------------------------------------------------------------------
    add(0x00A0, "uni00A0", 260 + int(dW * 0.35), [])
    add(0x00AD, "uni00AD", 310 + int(dW * 0.55), [bf.rect_contour(55, 255, 255 + int(dW * 0.55), 255 + SH)])

    _, excl_adv, excl_cs = glyphs[0x21]
    add(0x00A1, "exclamdown", excl_adv, scale_contours(excl_cs, -1, -1, 0.5 * excl_adv, 0.5 * XH))
    _, ques_adv, ques_cs = glyphs[0x3F]
    add(0x00BF, "questiondown", ques_adv, scale_contours(ques_cs, -1, -1, 0.5 * ques_adv, 0.5 * XH))

    # ¢ (0x00A2)
    def glyph_cent():
        _, c_adv, c_cs = glyphs[ord("c")]
        bx = 260 + int(dW * 0.42)
        bar = bf.rect_contour(bx, -95, bx + thin_st, XH + 105)
        return [list(c) for c in c_cs] + [bar]

    add(0x00A2, "cent", 520 + int(dW * 0.85), glyph_cent())

    # £ (0x00A3)
    def glyph_sterling():
        dx = int(dW * 0.75)
        hook = bf.stroke_cubic_chain([
            ((480 + dx, 568), (455 + dx, 658), (392 + dx * 0.6, CAP + OV - HSH), (312 + dx * 0.4, CAP + OV - HSH)),
            ((312 + dx * 0.4, CAP + OV - HSH), (195 + dx * 0.2, CAP + OV - HSH), (145, 622), (145, 515)),
            ((145, 515), (145, 365), (168, 225), (142, 108)),
            ((142, 108), (125, 45), (92, 18), (42, 18)),
        ], hwx=HSW, hwy=HSH, samples_per_seg=5)
        base = bf.rect_contour(42, 0, 502 + dx, SH)
        mid = bf.rect_contour(48, 325, 395 + dx * 0.65, 325 + SH)
        return [hook, base, mid]

    add(0x00A3, "sterling", 550 + int(dW * 0.8), glyph_sterling())

    # ¤ (0x00A4) currency
    def glyph_currency():
        cx = 285 + int(dW * 0.4)
        cy = 350
        st = min(36 + int(dW * 0.65), 62)
        r_out = 148 + int(dW * 0.35)
        r_in = r_out - st
        ring_out = bf.ellipse_contour(cx, cy, r_out, r_out, is_hole=False)
        ring_in = bf.ellipse_contour(cx, cy, r_in, r_in, is_hole=True)
        rays = []
        hw_r = 17 + dW * 0.32
        for ang_deg in (45, 135, 225, 315):
            ang = math.radians(ang_deg)
            p0 = (cx + (r_out - 20) * math.cos(ang), cy + (r_out - 20) * math.sin(ang))
            p1 = (cx + (r_out + 78) * math.cos(ang), cy + (r_out + 78) * math.sin(ang))
            rays.append(bf.stroke_line(p0, p1, hwx=hw_r, hwy=hw_r))
        return [ring_out, ring_in] + rays

    add(0x00A4, "currency", 570 + int(dW * 0.8), glyph_currency())

    # ¥ (0x00A5) yen
    def glyph_yen():
        _, y_adv, y_cs = glyphs[ord("Y")]
        bh = int(34 + dH * 0.7)
        b1 = bf.rect_contour(95, 225, y_adv - 95, 225 + bh)
        b2 = bf.rect_contour(95, 115, y_adv - 95, 115 + bh)
        return [list(c) for c in y_cs] + [b1, b2]

    add(0x00A5, "yen", 600 + int(dW * 0.8), glyph_yen())

    # ¦ (0x00A6) brokenbar
    add(0x00A6, "brokenbar", 220 + int(dW * 0.65), [
        bf.rect_contour(92, 310, 92 + thin_st, CAP + 40),
        bf.rect_contour(92, -160, 92 + thin_st, 210),
    ])

    # § (0x00A7) section
    def glyph_section():
        dx = int(dW * 0.7)
        hw_s = 17.5 + dW * 0.3
        cx_s = 260 + dx * 0.5
        top = bf.stroke_cubic_chain([
            ((415 + dx, 625), (378 + dx, 695), (305 + dx * 0.6, CAP + OV - HSH), (242 + dx * 0.4, CAP + OV - HSH)),
            ((242 + dx * 0.4, CAP + OV - HSH), (145, CAP + OV - HSH), (95, 650), (95, 575)),
            ((95, 575), (95, 495), (175, 455), (275 + dx * 0.4, 412)),
            ((275 + dx * 0.4, 412), (382 + dx * 0.8, 368), (435 + dx, 318), (435 + dx, 232)),
            ((435 + dx, 232), (435 + dx, 165), (375 + dx * 0.7, 125), (310 + dx * 0.5, 108)),
        ], hwx=hw_s, hwy=hw_s, samples_per_seg=5)
        bot = bf.stroke_cubic_chain([
            ((105, 15), (142, -55), (215, -78), (278 + dx * 0.4, -78)),
            ((278 + dx * 0.4, -78), (375 + dx * 0.8, -78), (425 + dx, -22), (425 + dx, 52)),
            ((425 + dx, 52), (425 + dx, 132), (345 + dx * 0.6, 172), (245 + dx * 0.4, 215)),
            ((245 + dx * 0.4, 215), (138, 258), (85, 308), (85, 395)),
            ((85, 395), (85, 462), (145, 502), (210, 518)),
        ], hwx=hw_s, hwy=hw_s, samples_per_seg=5)
        return [top, bot]

    add(0x00A7, "section", 520 + int(dW * 0.75), glyph_section())

    # ¨ (0x00A8) dieresis
    add(0x00A8, "dieresis", 320 + int(dW * 0.7), translate_contours(accents["dieresis"], 160 + int(dW * 0.35), 580))

    # © (0x00A9) copyright
    def glyph_copyright():
        cx = 385 + int(dW * 0.45)
        cy = 350
        ring_st = 33 + int(dW * 0.55)
        r_out = 335 + int(dW * 0.4)
        r_in = r_out - ring_st
        ring_out = bf.ellipse_contour(cx, cy, r_out, r_out, is_hole=False)
        ring_in = bf.ellipse_contour(cx, cy, r_in, r_in, is_hole=True)
        c_hw = 16 + dW * 0.3
        c_mini = bf.stroke_cubic_chain([
            ((cx + 110, 445), (cx + 83, 495), (cx + 43, 515), (cx, 515)),
            ((cx, 515), (cx - 90, 515), (cx - 143, 445), (cx - 143, 350)),
            ((cx - 143, 350), (cx - 143, 255), (cx - 90, 185), (cx, 185)),
            ((cx, 185), (cx + 43, 185), (cx + 83, 205), (cx + 110, 255)),
        ], hwx=c_hw, hwy=c_hw, samples_per_seg=5)
        return [ring_out, ring_in, c_mini]

    add(0x00A9, "copyright", 770 + int(dW * 0.9), glyph_copyright())

    # ® (0x00AE) registered
    def glyph_registered():
        cx = 385 + int(dW * 0.45)
        cy = 350
        ring_st = 33 + int(dW * 0.48)
        r_out = 335 + int(dW * 0.4)
        r_in = r_out - ring_st
        ring_out = bf.ellipse_contour(cx, cy, r_out, r_out, is_hole=False)
        ring_in = bf.ellipse_contour(cx, cy, r_in, r_in, is_hole=True)
        st = 30 + int(dW * 0.32)
        x0 = cx - 97 - int(dW * 0.2)
        sx1 = x0 + st
        bar_y = 352 - int(dH * 0.25)
        rx_m = cx + 103 + int(dW * 0.25)
        sh_r = cx + 7 + int(dW * 0.1)
        r_out = [(x0, 195, True), (x0, 505, True), (sh_r, 505, True)]
        r_out.extend(bf.cubic_to_tt_pts((sh_r, 505), (rx_m - 33, 505), (rx_m, 472), (rx_m, 428), steps=3))
        r_out.extend(bf.cubic_to_tt_pts((rx_m, 428), (rx_m, 384), (rx_m - 33, bar_y), (sh_r + 10, bar_y), steps=3))
        r_out.extend([(rx_m + 7, 195, True), (rx_m + 7 - st * 1.15, 195, True), (sh_r - 20, bar_y, True), (sx1, bar_y, True), (sx1, 195, True)])
        r_out_c = bf.enforce_winding(bf.pt_clean(r_out), is_hole=False)

        r_in = [(sx1, bar_y + st, True), (sx1, 505 - st, True), (sh_r, 505 - st, True)]
        r_in.extend(bf.cubic_to_tt_pts((sh_r, 505 - st), (rx_m - 50, 505 - st), (rx_m - st, 456), (rx_m - st, 428), steps=3))
        r_in.extend(bf.cubic_to_tt_pts((rx_m - st, 428), (rx_m - st, 400), (rx_m - 50, bar_y + st), (sh_r, bar_y + st), steps=3))
        r_in_c = bf.enforce_winding(bf.pt_clean(r_in), is_hole=True)
        return [ring_out, ring_in, r_out_c, r_in_c]

    add(0x00AE, "registered", 770 + int(dW * 0.9), glyph_registered())

    # « (0x00AB) » (0x00BB) ‹ (0x2039) › (0x203A)
    hw_g = 17.5 + dW * 0.35
    g_sep = 160 + int(dW * 0.55)

    def guillemet_left(x_off=0):
        return bf.stroke_polyline_open([(210 + int(dW * 0.35) + x_off, 420), (65 + x_off, 255), (210 + int(dW * 0.35) + x_off, 90)], hw=hw_g)

    def guillemet_right(x_off=0):
        return bf.stroke_polyline_open([(65 + x_off, 420), (210 + int(dW * 0.35) + x_off, 255), (65 + x_off, 90)], hw=hw_g)

    add(0x00AB, "guillemotleft", 475 + int(dW * 1.0), [guillemet_left(0), guillemet_left(g_sep)])
    add(0x00BB, "guillemotright", 475 + int(dW * 1.0), [guillemet_right(0), guillemet_right(g_sep)])
    add(0x2039, "guilsinglleft", 285 + int(dW * 0.5), [guillemet_left(0)])
    add(0x203A, "guilsinglright", 285 + int(dW * 0.5), [guillemet_right(0)])

    # ¬ (0x00AC) logicalnot
    add(0x00AC, "logicalnot", 520 + int(dW * 0.7), [bf.poly_contour([
        (65, 365), (455 + int(dW * 0.7), 365), (455 + int(dW * 0.7), 195),
        (455 + int(dW * 0.7) - SW, 195), (455 + int(dW * 0.7) - SW, 365 - SH), (65, 365 - SH)
    ])])

    # ¯ (0x00AF) macron
    add(0x00AF, "macron", 340 + int(dW * 0.5), translate_contours(accents["macron"], 170 + int(dW * 0.25), 585))

    # ° (0x00B0) degree
    deg_r_out = 118 + int(dW * 0.4)
    deg_r_in = deg_r_out - int(34 + dW * 0.55)
    add(0x00B0, "degree", 360 + int(dW * 0.7), [
        bf.ellipse_contour(180 + int(dW * 0.35), 575, deg_r_out, deg_r_out, is_hole=False),
        bf.ellipse_contour(180 + int(dW * 0.35), 575, deg_r_in, deg_r_in, is_hole=True),
    ])

    # ± (0x00B1) plusminus
    pm_cx = 255 + int(dW * 0.35)
    pm_rx = 435 + int(dW * 0.7)
    add(0x00B1, "plusminus", 510 + int(dW * 0.7), [
        bf.poly_contour([
            (pm_cx - HSW, 190), (pm_cx - HSW, 355 - HSH), (75, 355 - HSH), (75, 355 + HSH),
            (pm_cx - HSW, 355 + HSH), (pm_cx - HSW, 520), (pm_cx + HSW, 520), (pm_cx + HSW, 355 + HSH),
            (pm_rx, 355 + HSH), (pm_rx, 355 - HSH), (pm_cx + HSW, 355 - HSH), (pm_cx + HSW, 190),
        ]),
        bf.rect_contour(75, 65, pm_rx, 65 + SH),
    ])

    def mini_digit(d_ch, scale_x=0.60, scale_y=0.60):
        _, d_adv, d_cs = glyphs[ord(d_ch)]
        return scale_contours(d_cs, scale_x, scale_y, 0.0, 0.0), d_adv * scale_x

    # ² (0x00B2), ³ (0x00B3), ¹ (0x00B9)
    for cp, name, ch in [(0x00B9, "onesuperior", "1"), (0x00B2, "twosuperior", "2"), (0x00B3, "threesuperior", "3")]:
        cs, adv = mini_digit(ch, 0.62, 0.62)
        add(cp, name, adv + 20, translate_contours(cs, 10, 295))

    # ª (0x00AA) & º (0x00BA)
    _, a_adv, a_cs = glyphs[ord("a")]
    add(0x00AA, "ordfeminine", a_adv * 0.65 + 20,
        translate_contours(scale_contours(a_cs, 0.65, 0.65), 10, 365) + [bf.rect_contour(42, 300, a_adv * 0.65 - 24, 300 + int(28 + dH * 0.45))])
    _, o_adv, o_cs = glyphs[ord("o")]
    add(0x00BA, "ordmasculine", o_adv * 0.65 + 20,
        translate_contours(scale_contours(o_cs, 0.65, 0.65), 10, 365) + [bf.rect_contour(42, 300, o_adv * 0.65 - 24, 300 + int(28 + dH * 0.45))])

    # ´ (0x00B4) acute
    add(0x00B4, "acute", 300 + int(dW * 0.5), translate_contours(accents["acute"], 150 + int(dW * 0.25), 565))

    # µ (0x00B5) mu
    def glyph_mu():
        u_cs = bf.make_u(72, 464 + int(dW * 0.85), 0, XH)
        tail = bf.rect_contour(72, DESC, 72 + SW, 120)
        return u_cs + [tail]

    add(0x00B5, "mu", 532 + int(dW * 0.9), glyph_mu())

    # ¶ (0x00B6) paragraph
    def glyph_pilcrow():
        dx = int(dW * 0.75)
        st1 = bf.rect_contour(285 + dx * 0.6, 0, 285 + dx * 0.6 + SW, CAP)
        st2 = bf.rect_contour(395 + dx * 0.9, 0, 395 + dx * 0.9 + SW, CAP)
        top_b = bf.rect_contour(205 + dx * 0.3, CAP - SH, 465 + dx, CAP)
        bowl = [
            (285 + dx * 0.6, CAP, True),
            (205 + dx * 0.3, CAP, True),
        ]
        bowl.extend(bf.cubic_to_tt_pts((205 + dx * 0.3, CAP), (95, CAP), (52, 600), (52, 505), steps=4))
        bowl.extend(bf.cubic_to_tt_pts((52, 505), (52, 410), (95, 320), (205 + dx * 0.3, 320), steps=4))
        bowl.append((285 + dx * 0.6, 320, True))
        return [st1, st2, top_b, bf.enforce_winding(bf.pt_clean(bowl), is_hole=False)]

    add(0x00B6, "paragraph", 510 + int(dW * 1.05), glyph_pilcrow())

    # · (0x00B7) periodcentered
    add(0x00B7, "periodcentered", 220 + int(dW * 0.65), [bf.rect_contour(88, 250, 88 + dot_w, 250 + dot_h)])

    # ¸ (0x00B8) cedilla
    add(0x00B8, "cedilla", 280 + int(dW * 0.5), translate_contours(accents["cedilla"], 140 + int(dW * 0.25), 0))

    # ¼ (0x00BC), ½ (0x00BD), ¾ (0x00BE)
    def build_fraction(num_ch, den_ch):
        n_cs, n_adv = mini_digit(num_ch, 0.58, 0.58)
        d_cs, d_adv = mini_digit(den_ch, 0.58, 0.58)
        hw_f = 17 + dW * 0.35
        slash = bf.stroke_line((195 + int(dW * 0.3), -20), (505 + int(dW * 0.7), CAP + 20), hwx=hw_f, hwy=hw_f)
        num_placed = translate_contours(n_cs, 24, 294)
        den_placed = translate_contours(d_cs, 385 + int(dW * 0.6), 0)
        return num_placed + [slash] + den_placed

    add(0x00BC, "onequarter", 740 + int(dW * 1.15), build_fraction("1", "4"))
    add(0x00BD, "onehalf", 740 + int(dW * 1.15), build_fraction("1", "2"))
    add(0x00BE, "threequarters", 760 + int(dW * 1.15), build_fraction("3", "4"))

    # × (0x00D7) multiply & ÷ (0x00F7) divide
    hw_op = 18 + dW * 0.42
    add(0x00D7, "multiply", 510 + int(dW * 0.7), [
        bf.stroke_line((105, 145), (405 + int(dW * 0.6), 445), hwx=hw_op, hwy=hw_op),
        bf.stroke_line((105, 445), (405 + int(dW * 0.6), 145), hwx=hw_op, hwy=hw_op),
    ])
    div_cx = 255 + int(dW * 0.35)
    add(0x00F7, "divide", 510 + int(dW * 0.7), [
        bf.rect_contour(75, 276, 435 + int(dW * 0.7), 276 + SH),
        bf.rect_contour(div_cx - dot_w * 0.5, 412, div_cx + dot_w * 0.5, 412 + dot_h),
        bf.rect_contour(div_cx - dot_w * 0.5, 132, div_cx + dot_w * 0.5, 132 + dot_h),
    ])

    # --------------------------------------------------------------------------
    # Typographic Punctuation, Quotes, Dashes & Extra Currencies
    # --------------------------------------------------------------------------
    add(0x2013, "endash", 520 + int(dW * 0.7), [bf.rect_contour(50, 255, 470 + int(dW * 0.7), 255 + SH)])
    add(0x2014, "emdash", 900 + int(dW * 0.9), [bf.rect_contour(40, 255, 860 + int(dW * 0.9), 255 + SH)])

    hw_q = 17 + dW * 0.38
    q_sep = 122 + int(dW * 0.55)

    def q_right_single(x_off=0, y_off=0):
        return bf.stroke_cubic_chain([
            ((68 + x_off, 690 + y_off), (84 + x_off, 625 + y_off), (72 + x_off, 540 + y_off), (44 + x_off, 488 + y_off)),
        ], hwx=hw_q, hwy=hw_q, samples_per_seg=4)

    def q_left_single(x_off=0, y_off=0):
        return bf.stroke_cubic_chain([
            ((74 + x_off, 488 + y_off), (58 + x_off, 555 + y_off), (70 + x_off, 640 + y_off), (98 + x_off, 690 + y_off)),
        ], hwx=hw_q, hwy=hw_q, samples_per_seg=4)

    add(0x2018, "quoteleft", 180 + int(dW * 0.55), [q_left_single(16, 0)])
    add(0x2019, "quoteright", 180 + int(dW * 0.55), [q_right_single(22, 0)])
    add(0x201A, "quotesinglbase", 180 + int(dW * 0.55), [q_right_single(22, -595)])
    add(0x201C, "quotedblleft", 310 + int(dW * 1.1), [q_left_single(12, 0), q_left_single(12 + q_sep, 0)])
    add(0x201D, "quotedblright", 310 + int(dW * 1.1), [q_right_single(18, 0), q_right_single(18 + q_sep, 0)])
    add(0x201E, "quotedblbase", 310 + int(dW * 1.1), [q_right_single(18, -595), q_right_single(18 + q_sep, -595)])

    # † (0x2020) & ‡ (0x2021)
    dag_cx = 230 + int(dW * 0.35)
    dag_rx = 375 + int(dW * 0.7)
    add(0x2020, "dagger", 460 + int(dW * 0.7), [
        bf.rect_contour(dag_cx - HSW, -110, dag_cx + HSW, CAP),
        bf.rect_contour(85, 480, dag_rx, 480 + SH),
    ])
    add(0x2021, "daggerdbl", 460 + int(dW * 0.7), [
        bf.rect_contour(dag_cx - HSW, -110, dag_cx + HSW, CAP),
        bf.rect_contour(85, 485, dag_rx, 485 + SH),
        bf.rect_contour(85, 115, dag_rx, 115 + SH),
    ])

    # • (0x2022) bullet
    bul_r = 92 + int(dW * 0.45)
    add(0x2022, "bullet", 380 + int(dW * 0.7), [bf.ellipse_contour(190 + int(dW * 0.35), 320, bul_r, bul_r, is_hole=False)])

    # … (0x2026) ellipsis
    ell_step = 210 + int(dW * 0.6)
    add(0x2026, "ellipsis", 180 + 2 * ell_step + dot_w, [
        bf.rect_contour(68, 0, 68 + dot_w, dot_h),
        bf.rect_contour(68 + ell_step, 0, 68 + ell_step + dot_w, dot_h),
        bf.rect_contour(68 + 2 * ell_step, 0, 68 + 2 * ell_step + dot_w, dot_h),
    ])

    # ‰ (0x2030) perthousand
    def glyph_perthousand():
        st_x = min(35 + int(dW * 0.42), 52)
        st_y = min(35 + int(dH * 0.42), 50)
        rx = 95 + int(dW * 0.25)
        ry = 124 + int(dH * 0.2)
        c1x = 155 + int(dW * 0.15)
        c2x = 465 + int(dW * 0.6)
        c3x = 715 + int(dW * 1.1)
        r1 = bf.ellipse_contour(c1x, 565, rx, ry, is_hole=False)
        r1_h = bf.ellipse_contour(c1x, 565, rx - st_x, ry - st_y, is_hole=True)
        r2 = bf.ellipse_contour(c2x, 135, rx, ry, is_hole=False)
        r2_h = bf.ellipse_contour(c2x, 135, rx - st_x, ry - st_y, is_hole=True)
        r3 = bf.ellipse_contour(c3x, 135, rx, ry, is_hole=False)
        r3_h = bf.ellipse_contour(c3x, 135, rx - st_x, ry - st_y, is_hole=True)
        slash = bf.stroke_line((c1x, 0), (505 + int(dW * 0.65), CAP), hwx=HSW * 0.85, hwy=HSH * 0.85)
        return [r1, r1_h, r2, r2_h, r3, r3_h, slash]

    add(0x2030, "perthousand", 885 + int(dW * 1.3), glyph_perthousand())

    # ⁄ (0x2044) fraction slash
    add(0x2044, "fraction", 260 + int(dW * 0.6), [bf.stroke_line((-40, -60), (300 + int(dW * 0.4), CAP + 25), hwx=HSW * 0.9, hwy=HSH * 0.9)])

    # € (0x20AC) Euro
    def glyph_euro():
        _, _, c_cs = glyphs[ord("C")]
        c_shifted = translate_contours(c_cs, 42, 0)
        bh = int(34 + dH * 0.72)
        b1 = bf.rect_contour(18, 408, 495 + int(dW * 0.75), 408 + bh)
        b2 = bf.rect_contour(18, 272, 465 + int(dW * 0.75), 272 + bh)
        return c_shifted + [b1, b2]

    add(0x20AC, "Euro", 695 + int(dW * 0.85), glyph_euro())

    # ₱ (0x20B1) Peso
    def glyph_peso():
        _, p_adv, p_cs = glyphs[ord("P")]
        bh = int(32 + dH * 0.7)
        b1 = bf.rect_contour(16, 558, p_adv - 15, 558 + bh)
        b2 = bf.rect_contour(16, 468, p_adv - 15, 468 + bh)
        return [list(c) for c in p_cs] + [b1, b2]

    add(0x20B1, "uni20B1", 590 + int(dW * 0.9), glyph_peso())

    # ₹ (0x20B9) Indian Rupee
    def glyph_rupee():
        dx = int(dW * 0.8)
        top = bf.rect_contour(70, CAP - SH, 505 + dx, CAP)
        mid = bf.rect_contour(70, 502, 505 + dx, 502 + SH)
        curve = bf.stroke_cubic_chain([
            ((195 + dx * 0.3, CAP - HSH), (345 + dx * 0.6, CAP - HSH), (395 + dx * 0.8, 595), (395 + dx * 0.8, 505)),
            ((395 + dx * 0.8, 505), (395 + dx * 0.8, 385), (275 + dx * 0.5, 338), (95, 338)),
        ], hwx=HSW, hwy=HSH, samples_per_seg=4)
        leg = bf.stroke_line((95, 338), (415 + dx * 0.85, 0), hwx=HSW, hwy=HSH)
        return [top, mid, curve, leg]

    add(0x20B9, "uni20B9", 560 + int(dW * 0.85), glyph_rupee())

    # ₩ (0x20A9) Won
    def glyph_won():
        _, w_adv, w_cs = glyphs[ord("W")]
        bh = int(32 + dH * 0.7)
        b1 = bf.rect_contour(6, 412, w_adv - 6, 412 + bh)
        b2 = bf.rect_contour(6, 282, w_adv - 6, 282 + bh)
        return [list(c) for c in w_cs] + [b1, b2]

    add(0x20A9, "uni20A9", 894 + int(dW * 1.6), glyph_won())

    # ™ (0x2122) trademark
    def glyph_trademark():
        _, t_adv, t_cs = glyphs[ord("T")]
        _, m_adv, m_cs = glyphs[ord("M")]
        t_mini = translate_contours(scale_contours(t_cs, 0.50, 0.50), 20, 350)
        m_mini = translate_contours(scale_contours(m_cs, 0.50, 0.50), 20 + t_adv * 0.50 + 18, 350)
        return t_mini + m_mini

    add(0x2122, "trademark", 760 + int(dW * 1.15), glyph_trademark())

    # № (0x2116) numero
    def glyph_numero():
        _, n_adv, n_cs = glyphs[ord("N")]
        o_cx = n_adv + 65 + int(dW * 0.35)
        st_x = min(34 + int(dW * 0.45), 55)
        rx = 115 + int(dW * 0.28)
        ry = 130 + int(dH * 0.2)
        o_out = bf.ellipse_contour(o_cx, 485, rx, ry, is_hole=False)
        o_in = bf.ellipse_contour(o_cx, 485, rx - st_x, ry - st_x, is_hole=True)
        bar = bf.rect_contour(o_cx - 98 - int(dW * 0.25), 255, o_cx + 98 + int(dW * 0.25), 255 + int(32 + dH * 0.65))
        return [list(c) for c in n_cs] + [o_out, o_in, bar]

    add(0x2116, "uni2116", 865 + int(dW * 1.95), glyph_numero())

    # --------------------------------------------------------------------------
    # Math Operators, Greek Constants & Arrows
    # --------------------------------------------------------------------------
    add(0x2212, "minus", 510 + int(dW * 0.7), [bf.rect_contour(75, 295, 435 + int(dW * 0.7), 295 + SH)])

    add(0x221A, "radical", 720 + int(dW * 0.9), [bf.stroke_polyline_open([
        (38, 325), (125, 325), (262 + int(dW * 0.3), -25), (475 + int(dW * 0.6), 760), (705 + int(dW * 0.9), 760)
    ], hw=HSH)])

    def glyph_infinity():
        cx = 360 + int(dW * 0.5)
        cy = 295
        rx_l = 295 + int(dW * 0.45)
        hw_i = 18 + dW * 0.36
        loop = bf.stroke_cubic_chain([
            ((cx, cy), (cx + 85, cy + 165), (cx + rx_l, cy + 165), (cx + rx_l, cy)),
            ((cx + rx_l, cy), (cx + rx_l, cy - 165), (cx + 85, cy - 165), (cx, cy)),
            ((cx, cy), (cx - 85, cy + 165), (cx - rx_l, cy + 165), (cx - rx_l, cy)),
            ((cx - rx_l, cy), (cx - rx_l, cy - 165), (cx - 85, cy - 165), (cx, cy)),
        ], hwx=hw_i, hwy=hw_i, samples_per_seg=6)
        return [loop]

    add(0x221E, "infinity", 720 + int(dW * 1.0), glyph_infinity())

    def wave_at(y_mid):
        dx = int(dW * 0.7)
        cx_w = 255 + dx * 0.5
        return bf.stroke_cubic_chain([
            ((75, y_mid - 20), (145, y_mid + 68), (205, y_mid + 68), (cx_w, y_mid)),
            ((cx_w, y_mid), (305 + dx * 0.5, y_mid - 68), (365 + dx * 0.7, y_mid - 68), (435 + dx, y_mid + 20)),
        ], hwx=HSW * 0.88, hwy=HSH * 0.88, samples_per_seg=5)

    add(0x2248, "approxequal", 510 + int(dW * 0.7), [wave_at(388), wave_at(222)])

    add(0x2260, "notequal", 510 + int(dW * 0.7), [
        bf.rect_contour(75, 385, 435 + int(dW * 0.7), 385 + SH),
        bf.rect_contour(75, 225, 435 + int(dW * 0.7), 225 + SH),
        bf.stroke_line((145, 75), (365 + int(dW * 0.5), 565), hwx=HSW * 0.9, hwy=HSH * 0.9),
    ])

    add(0x2264, "lessequal", 510 + int(dW * 0.7), [
        bf.stroke_polyline_open([(425 + int(dW * 0.6), 555), (85, 385), (425 + int(dW * 0.6), 215)], hw=HSH),
        bf.rect_contour(85, 105, 425 + int(dW * 0.6), 105 + SH),
    ])
    add(0x2265, "greaterequal", 510 + int(dW * 1.35), [
        bf.stroke_polyline_open([(85, 555), (425 + int(dW * 0.6), 385), (85, 215)], hw=HSH),
        bf.rect_contour(85, 105, 425 + int(dW * 0.6), 105 + SH),
    ])

    def glyph_delta():
        x0, x1 = 42, 578 + int(dW * 0.85)
        cx = 0.5 * (x0 + x1)
        vw = SW * 0.45
        t_l = bf.v_norm(cx - vw - x0, CAP)
        hs = SW / abs(t_l[1])
        s_b = SH / t_l[1]
        in_l = (x0 + hs + s_b * t_l[0], SH)
        in_r = (2 * cx - in_l[0], SH)
        apex_in = bf.line_intersect((x0 + hs, 0), t_l, (x1 - hs, 0), (-t_l[0], t_l[1]))[0]
        outer = bf.poly_contour([(x0, 0), (cx - vw, CAP), (cx + vw, CAP), (x1, 0)], is_hole=False)
        inner = bf.poly_contour([apex_in, in_r, in_l], is_hole=True)
        return [outer, inner]

    add(0x2206, "Delta", 620 + int(dW * 0.85), glyph_delta())

    # ∑ (0x2211)
    sum_r = 558 + int(dW * 0.85)
    add(0x2211, "summation", 610 + int(dW * 0.85), [bf.poly_contour([
        (48, 0), (48, SH), (308 + int(dW * 0.35), 350), (48, CAP - SH), (48, CAP), (sum_r, CAP), (sum_r, CAP - SH),
        (106 + int(dW * 0.6), CAP - SH), (358 + int(dW * 0.75), 350), (106 + int(dW * 0.6), SH), (sum_r + 4, SH), (sum_r + 4, 0),
    ])])

    # ∏ (0x220F)
    prod_r = 592 + int(dW * 0.85)
    add(0x220F, "product", 660 + int(dW * 0.9), [bf.poly_contour([
        (68, 0), (68, CAP), (prod_r, CAP), (prod_r, 0), (prod_r - SW, 0), (prod_r - SW, CAP - SH),
        (68 + SW, CAP - SH), (68 + SW, 0),
    ])])

    # π (0x03C0)
    def glyph_pi():
        dx = int(dW * 0.85)
        bar = bf.rect_contour(32, XH - SH, 508 + dx, XH)
        leg1 = bf.rect_contour(132, 0, 132 + SW, XH)
        leg2 = bf.stroke_cubic_chain([
            ((368 + dx * 0.7, XH), (368 + dx * 0.7, 120), (372 + dx * 0.7, 22), (455 + dx, 16)),
        ], hwx=HSW, hwy=HSH, samples_per_seg=4)
        return [bar, leg1, leg2]

    add(0x03C0, "pi", 545 + int(dW * 0.85), glyph_pi())

    # Ω (0x03A9)
    def glyph_omega():
        dx = int(dW * 0.85)
        cx = 374 + dx * 0.5
        rx_r = 690 + dx
        arc = bf.stroke_cubic_chain([
            ((248 + dx * 0.3, 22), (105, 95), (58, 232), (58, 382)),
            ((58, 382), (58, 578), (185, CAP + OV - HSH), (cx, CAP + OV - HSH)),
            ((cx, CAP + OV - HSH), (563 + dx * 0.8, CAP + OV - HSH), (rx_r, 578), (rx_r, 382)),
            ((rx_r, 382), (rx_r, 232), (643 + dx, 95), (500 + dx * 0.7, 22)),
        ], hwx=HSW, hwy=HSH, samples_per_seg=5)
        f1 = bf.rect_contour(52, 0, 268 + dx * 0.3, SH)
        f2 = bf.rect_contour(480 + dx * 0.7, 0, 696 + dx, SH)
        return [arc, f1, f2]

    add(0x03A9, "Omega", 748 + int(dW * 1.15), translate_contours(glyph_omega(), int(dW * 0.15), 0))

    # Arrows
    hw_ar = HSH * 0.95
    ar_dx = int(dW * 0.7)

    def arrow_right():
        shaft = bf.rect_contour(65, 330 - hw_ar, 742 + ar_dx, 330 + hw_ar)
        head = bf.stroke_polyline_open([(562 + ar_dx, 515), (745 + ar_dx, 330), (562 + ar_dx, 145)], hw=hw_ar)
        return [shaft, head]

    def arrow_left():
        return scale_contours(arrow_right(), -1, 1, 410 + int(dW * 0.52), 330)

    def arrow_up():
        cx_u = 280 + int(dW * 0.35)
        shaft = bf.rect_contour(cx_u - hw_ar, 25, cx_u + hw_ar, 652)
        head = bf.stroke_polyline_open([(95, 472), (cx_u, 655), (465 + int(dW * 0.7), 472)], hw=hw_ar)
        return [shaft, head]

    def arrow_down():
        return scale_contours(arrow_up(), 1, -1, 280 + int(dW * 0.35), 340)

    def arrow_leftright():
        shaft = bf.rect_contour(78, 330 - hw_ar, 782 + ar_dx, 330 + hw_ar)
        h_l = bf.stroke_polyline_open([(252, 505), (75, 330), (252, 155)], hw=hw_ar)
        h_r = bf.stroke_polyline_open([(608 + ar_dx, 505), (785 + ar_dx, 330), (608 + ar_dx, 155)], hw=hw_ar)
        return [shaft, h_l, h_r]

    def arrow_ne():
        shaft = bf.stroke_line((95, 95), (615 + ar_dx, 615 + ar_dx), hwx=hw_ar, hwy=hw_ar)
        head = bf.stroke_polyline_open([(375 + ar_dx, 618 + ar_dx), (618 + ar_dx, 618 + ar_dx), (618 + ar_dx, 375 + ar_dx)], hw=hw_ar)
        return [shaft, head]

    def arrow_se():
        return scale_contours(arrow_ne(), 1, -1, 355 + ar_dx * 0.5, 355 + ar_dx * 0.5)

    add(0x2190, "arrowleft", 820 + int(dW * 1.05), arrow_left())
    add(0x2191, "arrowup", 560 + int(dW * 0.7), arrow_up())
    add(0x2192, "arrowright", 820 + int(dW * 1.05), arrow_right())
    add(0x2193, "arrowdown", 560 + int(dW * 0.7), arrow_down())
    add(0x2194, "arrowboth", 860 + int(dW * 1.15), translate_contours(arrow_leftright(), int(dW * 0.15), 0))
    add(0x2197, "uni2197", 710 + ar_dx, arrow_ne())
    add(0x2198, "uni2198", 710 + ar_dx, arrow_se())


# Extended Kerning Pairs
EXTENDED_KERN_PAIRS = {
    ("T", "á"): -50, ("T", "à"): -50, ("T", "â"): -45, ("T", "ä"): -45, ("T", "ã"): -45,
    ("T", "é"): -55, ("T", "è"): -55, ("T", "ê"): -50, ("T", "ë"): -50,
    ("T", "ó"): -55, ("T", "ò"): -55, ("T", "ô"): -50, ("T", "ö"): -50, ("T", "õ"): -50,
    ("T", "ú"): -35, ("T", "ù"): -35, ("T", "û"): -35, ("T", "ü"): -35,
    ("f", "ó"): -58, ("f", "ò"): -58, ("f", "ö"): -45, ("f", "é"): -55, ("f", "á"): -52,
    ("V", "á"): -40, ("V", "é"): -40, ("V", "ó"): -40,
    ("W", "á"): -35, ("W", "é"): -35, ("W", "ó"): -35,
    ("Y", "á"): -55, ("Y", "é"): -55, ("Y", "ó"): -55,
    ("“", "T"): -20, ("“", "A"): -35, ("T", "”"): -20, ("A", "”"): -35,
    ("’", "s"): -15, ("’", "t"): -15, ("l", "’"): -10, ("d", "’"): -10,
}

#!/usr/bin/env python3
"""
Extended Glyph Definitions for Freexima
Adds Latin-1 Supplement, Latin Extended-A, spacing modifiers, typographic
punctuation, currencies, fractions/superscripts, math operators, Greek
constants, arrows, and standard ligatures.
"""

import math


# ==============================================================================
# Contour Geometry Utilities
# ==============================================================================
def translate_contours(contours, dx, dy):
    return [[(int(round(x + dx)), int(round(y + dy)), on) for x, y, on in c] for c in contours]


def scale_contours(contours, sx, sy, cx=0.0, cy=0.0):
    from build_freexima import signed_area, pt_clean
    out = []
    flip = (sx * sy) < 0
    for c in contours:
        scaled = [(cx + (x - cx) * sx, cy + (y - cy) * sy, on) for x, y, on in c]
        if flip:
            scaled.reverse()
        out.append(pt_clean(scaled))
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
    HSW, HSH = bf.HSW, bf.HSH

    def acute():
        return [bf.poly_contour([(-62, 0), (-26, 0), (88, 128), (38, 128)])]

    def grave():
        return [bf.poly_contour([(26, 0), (62, 0), (-38, 128), (-88, 128)])]

    def circumflex():
        return [bf.stroke_polyline_open([(-105, 0), (0, 118), (105, 0)], hw=17.5)]

    def caron():
        return [bf.stroke_polyline_open([(-105, 118), (0, 0), (105, 118)], hw=17.5)]

    def tilde():
        return [bf.stroke_cubic_chain([
            ((-128, 12), (-72, 92), (-32, 92), (0, 44)),
            ((0, 44), (32, -4), (72, -4), (128, 76)),
        ], hwx=17.5, hwy=17.5, samples_per_seg=5)]

    def dieresis():
        return [
            bf.rect_contour(-88, 0, -44, 46),
            bf.rect_contour(44, 0, 88, 46),
        ]

    def macron():
        return [bf.rect_contour(-112, 0, 112, 35)]

    def breve():
        return [bf.stroke_cubic_chain([
            ((-102, 94), (-78, 12), (78, 12), (102, 94)),
        ], hwx=17.5, hwy=17.5, samples_per_seg=6)]

    def ring():
        cy = 68
        return [
            bf.ellipse_contour(0, cy, 68, 68, is_hole=False),
            bf.ellipse_contour(0, cy, 34, 34, is_hole=True),
        ]

    def dotaccent():
        return [bf.rect_contour(-23, 0, 23, 46)]

    def hungarumlaut():
        return [
            bf.poly_contour([(-116, 0), (-82, 0), (26, 128), (-22, 128)]),
            bf.poly_contour([(8, 0), (42, 0), (150, 128), (102, 128)]),
        ]

    def cedilla():
        # Attaches at y=0, curves downward to y=-185
        return [bf.stroke_cubic_chain([
            ((6, 4), (-14, -42), (-20, -68), (-18, -74)),
            ((-18, -74), (38, -72), (62, -98), (62, -132)),
            ((62, -132), (62, -172), (24, -190), (-42, -174)),
        ], hwx=16.5, hwy=16.5, samples_per_seg=5)]

    def ogonek():
        # Attaches near baseline right edge, curves down-right
        return [bf.stroke_cubic_chain([
            ((12, 6), (-36, -48), (-56, -112), (-32, -158)),
            ((-32, -158), (-10, -192), (34, -186), (62, -158)),
        ], hwx=16.5, hwy=16.5, samples_per_seg=5)]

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


def add_extended_glyphs(glyphs):
    import build_freexima as bf

    UPM, CAP, ASC, T_ASC, XH, DESC, OV = bf.UPM, bf.CAP, bf.ASC, bf.T_ASC, bf.XH, bf.DESC, bf.OV
    SW, SH, HSW, HSH = bf.SW, bf.SH, bf.HSW, bf.HSH

    accents = build_accents(bf)

    def add(cp, name, adv, contours):
        glyphs[cp] = (name, int(round(adv)), contours)

    def compose(cp, name, base_cp, acc_name, is_upper=False, dx=0, dy=0):
        _, adv, base_cs = glyphs[base_cp]
        cx = contours_center_x(base_cs, adv) + dx
        if acc_name in ("cedilla", "ogonek"):
            if acc_name == "ogonek":
                xmin, ymin, xmax, ymax = contours_bbox(base_cs)
                # Anchor ogonek near bottom-right foot of A/a/E/e/U/u/I/i
                ch = chr(base_cp)
                if ch in ("A", "a"):
                    ax = xmax - 22 + dx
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
            # Align top accent consistently above x-height or cap-height
            base_top = max(CAP, ymax) if is_upper else max(XH, ymax)
            ay = base_top + (46 if is_upper else 54) + dy
            ax = cx
        acc_cs = translate_contours(accents[acc_name], ax, ay)
        add(cp, name, adv, [list(c) for c in base_cs] + acc_cs)

    # --------------------------------------------------------------------------
    # Special Latin Letters (Dotless i, Dotted I, Ligatures, Nordic, Polish, etc.)
    # --------------------------------------------------------------------------
    # 0x0131 dotless i
    add(0x0131, "dotlessi", 192, [bf.rect_contour(76, 0, 76 + SW, XH)])
    # 0x0130 Idotaccent
    compose(0x0130, "Idotaccent", ord("I"), "dotaccent", is_upper=True)

    # 0x00C6 AE
    def glyph_AE():
        # Left slanted leg (22 -> 420, CAP) + middle spine (420..460, 0..CAP) + E bars to 860
        sx0, sx1 = 420, 420 + SW
        x0 = 22
        bar_y_bot, bar_y_top = 200, 200 + SH
        mid_b, mid_t = 342, 342 + SH
        r_top, r_mid, r_bot = 855, 825, 865
        t_l = bf.v_norm(sx0 - x0, CAP)
        hs = SW / abs(t_l[1])
        apex_in = (sx0, CAP - (hs / abs(t_l[0])) * t_l[1] if False else 585)
        # Compute exact intersection of inner slant (x0+hs, 0) -> (sx0, CAP) with x=sx0 and y=bar_y_top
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

    add(0x00C6, "AE", 915, glyph_AE())

    # 0x00E6 ae
    def glyph_ae():
        # Double-story 'a' fused into 'e' sharing the right stem of 'a' / left wall of 'e'
        x0, x1 = 52, 420
        sx0, sx1 = x1 - SW, x1
        bar_y_top = 294
        bar_y_bot = bar_y_top - SH
        cx_b = 0.5 * (x0 + sx0)

        # Build 'a' outer + 'e' fused on the right (x from 380 to 820)
        ex0, ex1 = sx0, 816
        ecx = 0.5 * (ex0 + ex1)
        ecy = 0.5 * XH
        erx_out, ery_out = 0.5 * (ex1 - ex0), 0.5 * XH + OV
        erx_in, ery_in = erx_out - SW, ery_out - SH
        eb_top, eb_bot = 278, 278 - SH

        # Left 'a' contour (0..sx1)
        a_out = []
        a_out.extend(bf.cubic_to_tt_pts((x0 + 28, 412), (x0 + 82, XH + OV), (sx1 - 110, XH + OV), (0.5 * (x0 + x1) + 12, XH + OV), steps=4))
        a_out.extend(bf.cubic_to_tt_pts((0.5 * (x0 + x1) + 12, XH + OV), (sx1 - 35, XH + OV), (sx1, 455), (sx1, 345), steps=4))
        a_out.extend([(sx1, 0, True), (sx0, 0, True), (sx0, 58, True)])
        a_out.extend(bf.cubic_to_tt_pts((sx0, 58), (sx0 - 40, -OV), (cx_b + 28, -OV), (cx_b - 8, -OV), steps=4))
        a_out.extend(bf.cubic_to_tt_pts((cx_b - 8, -OV), (x0 + 24, -OV), (x0, 50), (x0, 140), steps=4))
        a_out.extend(bf.cubic_to_tt_pts((x0, 140), (x0, 245), (x0 + 46, bar_y_top), (sx0, bar_y_top), steps=4))
        a_out.append((sx0, 345, True))
        a_out.extend(bf.cubic_to_tt_pts((sx0, 345), (sx0, 428), (sx0 - 36, XH + OV - SH), (0.5 * (x0 + x1) + 8, XH + OV - SH), steps=4))
        a_out.extend(bf.cubic_to_tt_pts((0.5 * (x0 + x1) + 8, XH + OV - SH), (sx0 - 100, XH + OV - SH), (x0 + 90, 435), (x0 + 54, 385), steps=4))
        a_out = bf.enforce_winding(bf.pt_clean(a_out), is_hole=False)

        ix0 = x0 + SW
        a_in = []
        a_in.extend(bf.cubic_to_tt_pts((sx0, bar_y_bot), (ix0 + 38, bar_y_bot), (ix0, 225), (ix0, 140), steps=4))
        a_in.extend(bf.cubic_to_tt_pts((ix0, 140), (ix0, 68), (ix0 + 32, SH - OV), (cx_b - 4, SH - OV), steps=4))
        a_in.extend(bf.cubic_to_tt_pts((cx_b - 4, SH - OV), (cx_b + 36, SH - OV), (sx0 - 30, 32), (sx0, 92), steps=4))
        a_in = bf.enforce_winding(bf.pt_clean(a_in), is_hole=True)

        # Right 'e' part (CW outer + CCW eye) sharing vertical stem ex0..ex0+SW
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

    add(0x00E6, "ae", 866, glyph_ae())

    # 0x0152 OE
    def glyph_OE():
        # 'O' oval (x=50..640) fused with 'E' spine at x=600..640 and bars out to 1015
        cx, cy = 345, 0.5 * CAP
        rx_out, ry_out = 295, 0.5 * CAP + OV
        o_out = bf.ellipse_contour(cx, cy, rx_out, ry_out, is_hole=False)
        o_in = bf.ellipse_contour(cx, cy, rx_out - SW, ry_out - SH, is_hole=True)
        # E spine sits inside right side of O? Even cleaner: E spine at x=600..640? No, at cy O's wall is at 600..640!
        # Let's place E spine at x=560..600 and O right edge at 600 so they share a crisp straight spine!
        # Wait: simpler and cleaner to shift E so E's left stem is at x=560..600 and O's right wall touches x=600 at y=350 (overlapping CW+CW is solid in non-zero!).
        sx0, sx1 = 568, 568 + SW
        mid_b, mid_t = 342, 342 + SH
        e_bar = bf.poly_contour([
            (sx0, 0), (sx0, CAP), (1005, CAP), (1005, CAP - SH),
            (sx1, CAP - SH), (sx1, mid_t), (975, mid_t), (975, mid_b),
            (sx1, mid_b), (sx1, SH), (1015, SH), (1015, 0),
        ], is_hole=False)
        return [o_out, o_in, e_bar]

    add(0x0152, "OE", 1065, glyph_OE())

    # 0x0153 oe
    def glyph_oe():
        cx, cy = 276, 0.5 * XH
        rx_out, ry_out = 226, 0.5 * XH + OV
        o_out = bf.ellipse_contour(cx, cy, rx_out, ry_out, is_hole=False)
        o_in = bf.ellipse_contour(cx, cy, rx_out - SW, ry_out - SH, is_hole=True)

        ex0, ex1 = 462, 898
        ecx = 0.5 * (ex0 + ex1)
        erx_out, ery_out = 0.5 * (ex1 - ex0), 0.5 * XH + OV
        erx_in, ery_in = erx_out - SW, ery_out - SH
        eb_top, eb_bot = 278, 278 - SH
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

    add(0x0153, "oe", 948, glyph_oe())

    # 0x00DF germandbls (ß)
    def glyph_germandbls():
        sx0, sx1 = 68, 68 + SW
        rx_u = 435
        rx_l = 472
        cx_t = 258
        outer = [
            (sx0, 0, True),
            (sx0, 520, True),
        ]
        # Top arch from left stem up over CAP+OV down to waist (285, 392)
        outer.extend(bf.cubic_to_tt_pts((sx0, 520), (sx0, CAP + OV), (125, CAP + OV), (cx_t, CAP + OV), steps=4))
        outer.extend(bf.cubic_to_tt_pts((cx_t, CAP + OV), (380, CAP + OV), (rx_u, 645), (rx_u, 545), steps=4))
        outer.extend(bf.cubic_to_tt_pts((rx_u, 545), (rx_u, 445), (365, 405), (275, 385), steps=4))
        # Lower bowl
        outer.extend(bf.cubic_to_tt_pts((275, 385), (415, 365), (rx_l, 295), (rx_l, 185), steps=4))
        outer.extend(bf.cubic_to_tt_pts((rx_l, 185), (rx_l, 55), (410, -OV), (295, -OV), steps=4))
        outer.extend(bf.cubic_to_tt_pts((295, -OV), (242, -OV), (205, 8), (185, 32), steps=3))
        outer.append((205, 62, True))
        outer.extend(bf.cubic_to_tt_pts((205, 62), (228, 38), (258, SH - OV), (295, SH - OV), steps=3))
        outer.extend(bf.cubic_to_tt_pts((295, SH - OV), (382, SH - OV), (rx_l - SW, 75), (rx_l - SW, 185), steps=4))
        outer.extend(bf.cubic_to_tt_pts((rx_l - SW, 185), (rx_l - SW, 285), (385, 355), (222, 362), steps=4))
        outer.append((222, 398, True))
        outer.extend(bf.cubic_to_tt_pts((222, 398), (332, 412), (rx_u - SW, 455), (rx_u - SW, 545), steps=4))
        outer.extend(bf.cubic_to_tt_pts((rx_u - SW, 545), (rx_u - SW, 622), (355, CAP + OV - SH), (cx_t, CAP + OV - SH), steps=4))
        outer.extend(bf.cubic_to_tt_pts((cx_t, CAP + OV - SH), (145, CAP + OV - SH), (sx1, 635), (sx1, 520), steps=4))
        outer.append((sx1, 0, True))
        return [bf.enforce_winding(bf.pt_clean(outer), is_hole=False)]

    add(0x00DF, "germandbls", 535, glyph_germandbls())

    # 0x00D0 Eth (Ð) & 0x0110 Dcroat (Đ)
    def glyph_Eth():
        _, adv, d_cs = glyphs[ord("D")]
        bar = bf.rect_contour(-8, 342, 290, 342 + SH)
        return [list(c) for c in d_cs] + [bar]

    add(0x00D0, "Eth", 680, glyph_Eth())
    add(0x0110, "Dcroat", 680, glyph_Eth())

    # 0x00F0 eth (ð)
    def glyph_eth():
        x0, x1 = 50, 524
        cx, cy = 0.5 * (x0 + x1), 0.5 * XH
        rx_out, ry_out = 0.5 * (x1 - x0), 0.5 * XH + OV
        rx_in, ry_in = rx_out - SW, ry_out - SH
        bowl_out = bf.ellipse_contour(cx, cy, rx_out, ry_out, is_hole=False)
        bowl_in = bf.ellipse_contour(cx, cy, rx_in, ry_in, is_hole=True)
        # Sweeping stem rising from top-right of bowl up-left to (175, CAP)
        stem = bf.stroke_cubic_chain([
            ((486, 330), (470, 545), (365, 650), (165, CAP - 12)),
        ], hwx=HSW, hwy=HSH, samples_per_seg=6)
        slash = bf.stroke_line((195, 535), (455, 685), hwx=17, hwy=17)
        return [bowl_out, bowl_in, stem, slash]

    add(0x00F0, "eth", 574, glyph_eth())

    # 0x00DE Thorn (Þ)
    def glyph_Thorn():
        x0, sx1 = 76, 76 + SW
        bar_b, bar_t = 165, 535
        rx_max = 535
        pts = [(x0, 0, True), (x0, CAP, True), (sx1, CAP, True), (sx1, bar_t, True), (295, bar_t, True)]
        pts.extend(bf.cubic_to_tt_pts((295, bar_t), (465, bar_t), (rx_max, 470), (rx_max, 350), steps=4))
        pts.extend(bf.cubic_to_tt_pts((rx_max, 350), (rx_max, 230), (465, bar_b), (295, bar_b), steps=4))
        pts.extend([(sx1, bar_b, True), (sx1, 0, True)])
        outer_c = bf.enforce_winding(bf.pt_clean(pts), is_hole=False)

        in_pts = [(sx1, bar_b + SH, True), (sx1, bar_t - SH, True), (295, bar_t - SH, True)]
        in_pts.extend(bf.cubic_to_tt_pts((295, bar_t - SH), (440, bar_t - SH), (rx_max - SW, 448), (rx_max - SW, 350), steps=4))
        in_pts.extend(bf.cubic_to_tt_pts((rx_max - SW, 350), (rx_max - SW, 252), (440, bar_b + SH), (295, bar_b + SH), steps=4))
        inner_c = bf.enforce_winding(bf.pt_clean(in_pts), is_hole=True)
        return [outer_c, inner_c]

    add(0x00DE, "Thorn", 575, glyph_Thorn())

    # 0x00FE thorn (þ)
    add(0x00FE, "thorn", 574, bf.make_round_bowl_with_stem(62, 524, DESC, ASC, 0, XH, "left"))

    # 0x00D8 Oslash (Ø) & 0x00F8 oslash (ø)
    def glyph_Oslash():
        _, adv, o_cs = glyphs[ord("O")]
        slash = bf.stroke_line((105, -55), (643, CAP + 55), hwx=18, hwy=18)
        return [list(c) for c in o_cs] + [slash]

    def glyph_oslash():
        _, adv, o_cs = glyphs[ord("o")]
        slash = bf.stroke_line((85, -45), (513, XH + 45), hwx=17, hwy=17)
        return [list(c) for c in o_cs] + [slash]

    add(0x00D8, "Oslash", 748, glyph_Oslash())
    add(0x00F8, "oslash", 598, glyph_oslash())

    # 0x0141 Lslash (Ł) & 0x0142 lslash (ł)
    def glyph_Lslash():
        _, adv, l_cs = glyphs[ord("L")]
        slash = bf.stroke_line((14, 245), (228, 395), hwx=17, hwy=17)
        return [list(c) for c in l_cs] + [slash]

    def glyph_lslash():
        _, adv, l_cs = glyphs[ord("l")]
        slash = bf.stroke_line((12, 275), (186, 405), hwx=16.5, hwy=16.5)
        return [list(c) for c in l_cs] + [slash]

    add(0x0141, "Lslash", 495, glyph_Lslash())
    add(0x0142, "lslash", 210, translate_contours(glyph_lslash(), 9, 0))

    # 0x0111 dcroat (đ)
    def glyph_dcroat():
        _, adv, d_cs = glyphs[ord("d")]
        bar = bf.rect_contour(335, 582, 555, 582 + 34)
        return [list(c) for c in d_cs] + [bar]

    add(0x0111, "dcroat", 574, glyph_dcroat())

    # 0x0192 florin (ƒ)
    def glyph_florin():
        # Sweeping 'f' with descender hook
        stem = bf.stroke_cubic_chain([
            ((65, -145), (105, -196), (175, -192), (198, -75)),
            ((198, -75), (228, 85), (262, 425), (292, 585)),
            ((292, 585), (312, 688), (372, CAP + OV - HSH), (432, 658)),
        ], hwx=HSW, hwy=HSH, samples_per_seg=5)
        bar = bf.rect_contour(118, XH - SH, 392, XH)
        return [stem, bar]

    add(0x0192, "florin", 460, glyph_florin())

    # 0xFB01 fi & 0xFB02 fl
    def glyph_fi():
        _, _, f_cs = glyphs[ord("f")]
        # Connect f crossbar into i stem at x=318..358 and place dot cleanly above i stem
        bridge = bf.rect_contour(260, XH - SH, 358, XH)
        i_stem = bf.rect_contour(318, 0, 318 + SW, XH)
        i_dot = bf.rect_contour(316, T_ASC - 44, 320 + SW, T_ASC)
        return [list(c) for c in f_cs] + [bridge, i_stem, i_dot]

    def glyph_fl():
        _, _, f_cs = glyphs[ord("f")]
        bridge = bf.rect_contour(260, XH - SH, 358, XH)
        l_stem = bf.rect_contour(318, 0, 318 + SW, ASC)
        return [list(c) for c in f_cs] + [bridge, l_stem]

    add(0xFB01, "fi", 435, glyph_fi())
    add(0xFB02, "fl", 435, glyph_fl())

    # --------------------------------------------------------------------------
    # Latin-1 Supplement Accented Letters (0x00C0..0x00FF)
    # --------------------------------------------------------------------------
    # Uppercase A-Y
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

    # Lowercase a-y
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
    # 0x010F dcaron: d + apostrophe-like caron at top right
    _, d_adv, d_cs = glyphs[ord("d")]
    add(0x010F, "dcaron", d_adv + 80, [list(c) for c in d_cs] + [bf.poly_contour([(548, 520), (582, 520), (620, 700), (576, 700)])])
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
    add(0x0165, "tcaron", t_adv + 50, [list(c) for c in t_cs] + [bf.poly_contour([(276, 515), (308, 515), (344, 680), (302, 680)])])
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
    add(0x02C6, "circumflex", 340, translate_contours(accents["circumflex"], 170, 565))
    add(0x02C7, "caron", 340, translate_contours(accents["caron"], 170, 565))
    add(0x02D8, "breve", 340, translate_contours(accents["breve"], 170, 565))
    add(0x02D9, "dotaccent", 240, translate_contours(accents["dotaccent"], 120, 580))
    add(0x02DA, "ring", 300, translate_contours(accents["ring"], 150, 560))
    add(0x02DB, "ogonek", 280, translate_contours(accents["ogonek"], 140, 0))
    add(0x02DC, "tilde", 360, translate_contours(accents["tilde"], 180, 565))
    add(0x02DD, "hungarumlaut", 360, translate_contours(accents["hungarumlaut"], 180, 565))

    # --------------------------------------------------------------------------
    # Latin-1 Supplement Symbols, Punctuation, Currencies & Fractions
    # --------------------------------------------------------------------------
    add(0x00A0, "uni00A0", 260, [])  # Non-breaking space
    add(0x00AD, "uni00AD", 310, [bf.rect_contour(55, 255, 255, 255 + SH)])  # Soft hyphen

    # ¡ (0x00A1) & ¿ (0x00BF): 180-deg flipped ! and ? shifted down slightly
    _, excl_adv, excl_cs = glyphs[0x21]
    add(0x00A1, "exclamdown", excl_adv, scale_contours(excl_cs, -1, -1, 0.5 * excl_adv, 0.5 * XH))
    _, ques_adv, ques_cs = glyphs[0x3F]
    add(0x00BF, "questiondown", ques_adv, scale_contours(ques_cs, -1, -1, 0.5 * ques_adv, 0.5 * XH))

    # ¢ (0x00A2)
    def glyph_cent():
        _, _, c_cs = glyphs[ord("c")]
        bar = bf.rect_contour(260, -95, 260 + 36, XH + 105)
        return [list(c) for c in c_cs] + [bar]

    add(0x00A2, "cent", 520, glyph_cent())

    # £ (0x00A3)
    def glyph_sterling():
        hook = bf.stroke_cubic_chain([
            ((480, 568), (455, 658), (392, CAP + OV - HSH), (312, CAP + OV - HSH)),
            ((312, CAP + OV - HSH), (195, CAP + OV - HSH), (145, 622), (145, 515)),
            ((145, 515), (145, 365), (168, 225), (142, 108)),
            ((142, 108), (125, 45), (92, 18), (42, 18)),
        ], hwx=HSW, hwy=HSH, samples_per_seg=5)
        base = bf.rect_contour(42, 0, 502, SH)
        mid = bf.rect_contour(48, 325, 395, 325 + SH)
        return [hook, base, mid]

    add(0x00A3, "sterling", 550, glyph_sterling())

    # ¤ (0x00A4) currency
    def glyph_currency():
        cx, cy = 285, 350
        r_out, r_in = 148, 112
        ring_out = bf.ellipse_contour(cx, cy, r_out, r_out, is_hole=False)
        ring_in = bf.ellipse_contour(cx, cy, r_in, r_in, is_hole=True)
        rays = []
        for ang_deg in (45, 135, 225, 315):
            ang = math.radians(ang_deg)
            p0 = (cx + 128 * math.cos(ang), cy + 128 * math.sin(ang))
            p1 = (cx + 225 * math.cos(ang), cy + 225 * math.sin(ang))
            rays.append(bf.stroke_line(p0, p1, hwx=17, hwy=17))
        return [ring_out, ring_in] + rays

    add(0x00A4, "currency", 570, glyph_currency())

    # ¥ (0x00A5) yen
    def glyph_yen():
        _, y_adv, y_cs = glyphs[ord("Y")]
        b1 = bf.rect_contour(95, 225, y_adv - 95, 225 + 34)
        b2 = bf.rect_contour(95, 115, y_adv - 95, 115 + 34)
        return [list(c) for c in y_cs] + [b1, b2]

    add(0x00A5, "yen", 600, glyph_yen())

    # ¦ (0x00A6) brokenbar
    add(0x00A6, "brokenbar", 220, [
        bf.rect_contour(92, 310, 92 + 36, CAP + 40),
        bf.rect_contour(92, -160, 92 + 36, 210),
    ])

    # § (0x00A7) section
    def glyph_section():
        cx = 260
        top = bf.stroke_cubic_chain([
            ((415, 625), (378, 695), (305, CAP + OV - HSH), (242, CAP + OV - HSH)),
            ((242, CAP + OV - HSH), (145, CAP + OV - HSH), (95, 650), (95, 575)),
            ((95, 575), (95, 495), (175, 455), (275, 412)),
            ((275, 412), (382, 368), (435, 318), (435, 232)),
            ((435, 232), (435, 165), (375, 125), (310, 108)),
        ], hwx=17.5, hwy=17.5, samples_per_seg=5)
        bot = bf.stroke_cubic_chain([
            ((105, 15), (142, -55), (215, -78), (278, -78)),
            ((278, -78), (375, -78), (425, -22), (425, 52)),
            ((425, 52), (425, 132), (345, 172), (245, 215)),
            ((245, 215), (138, 258), (85, 308), (85, 395)),
            ((85, 395), (85, 462), (145, 502), (210, 518)),
        ], hwx=17.5, hwy=17.5, samples_per_seg=5)
        return [top, bot]

    add(0x00A7, "section", 520, glyph_section())

    # ¨ (0x00A8) dieresis
    add(0x00A8, "dieresis", 320, translate_contours(accents["dieresis"], 160, 580))

    # © (0x00A9) copyright
    def glyph_copyright():
        cx, cy = 385, 350
        r_out, r_in = 335, 302
        ring_out = bf.ellipse_contour(cx, cy, r_out, r_out, is_hole=False)
        ring_in = bf.ellipse_contour(cx, cy, r_in, r_in, is_hole=True)
        # Mini 'C' inside
        c_mini = bf.stroke_cubic_chain([
            ((495, 445), (468, 495), (428, 515), (385, 515)),
            ((385, 515), (295, 515), (242, 445), (242, 350)),
            ((242, 350), (242, 255), (295, 185), (385, 185)),
            ((385, 185), (428, 185), (468, 205), (495, 255)),
        ], hwx=16, hwy=16, samples_per_seg=5)
        return [ring_out, ring_in, c_mini]

    add(0x00A9, "copyright", 770, glyph_copyright())

    # ® (0x00AE) registered
    def glyph_registered():
        cx, cy = 385, 350
        ring_out = bf.ellipse_contour(cx, cy, 335, 335, is_hole=False)
        ring_in = bf.ellipse_contour(cx, cy, 302, 302, is_hole=True)
        # Mini 'R' inside: x=282..502, y=195..505, stroke ~30
        st = 30
        x0, sx1 = 288, 288 + st
        bar_y = 352
        rx_m = 488
        r_out = [(x0, 195, True), (x0, 505, True), (392, 505, True)]
        r_out.extend(bf.cubic_to_tt_pts((392, 505), (455, 505), (rx_m, 472), (rx_m, 428), steps=3))
        r_out.extend(bf.cubic_to_tt_pts((rx_m, 428), (rx_m, 384), (455, bar_y), (402, bar_y), steps=3))
        r_out.extend([(495, 195, True), (460, 195, True), (372, bar_y, True), (sx1, bar_y, True), (sx1, 195, True)])
        r_out_c = bf.enforce_winding(bf.pt_clean(r_out), is_hole=False)

        r_in = [(sx1, bar_y + st, True), (sx1, 505 - st, True), (392, 505 - st, True)]
        r_in.extend(bf.cubic_to_tt_pts((392, 505 - st), (438, 505 - st), (rx_m - st, 456), (rx_m - st, 428), steps=3))
        r_in.extend(bf.cubic_to_tt_pts((rx_m - st, 428), (rx_m - st, 400), (438, bar_y + st), (392, bar_y + st), steps=3))
        r_in_c = bf.enforce_winding(bf.pt_clean(r_in), is_hole=True)
        return [ring_out, ring_in, r_out_c, r_in_c]

    add(0x00AE, "registered", 770, glyph_registered())

    # « (0x00AB) » (0x00BB) ‹ (0x2039) › (0x203A)
    def guillemet_left(x_off=0):
        return bf.stroke_polyline_open([(210 + x_off, 420), (65 + x_off, 255), (210 + x_off, 90)], hw=17.5)

    def guillemet_right(x_off=0):
        return bf.stroke_polyline_open([(65 + x_off, 420), (210 + x_off, 255), (65 + x_off, 90)], hw=17.5)

    add(0x00AB, "guillemotleft", 475, [guillemet_left(0), guillemet_left(160)])
    add(0x00BB, "guillemotright", 475, [guillemet_right(0), guillemet_right(160)])
    add(0x2039, "guilsinglleft", 285, [guillemet_left(0)])
    add(0x203A, "guilsinglright", 285, [guillemet_right(0)])

    # ¬ (0x00AC) logicalnot
    add(0x00AC, "logicalnot", 520, [bf.poly_contour([
        (65, 365), (455, 365), (455, 195), (418, 195), (418, 328), (65, 328)
    ])])

    # ¯ (0x00AF) macron
    add(0x00AF, "macron", 340, translate_contours(accents["macron"], 170, 585))

    # ° (0x00B0) degree
    add(0x00B0, "degree", 360, [
        bf.ellipse_contour(180, 575, 118, 118, is_hole=False),
        bf.ellipse_contour(180, 575, 84, 84, is_hole=True),
    ])

    # ± (0x00B1) plusminus
    add(0x00B1, "plusminus", 510, [
        bf.poly_contour([
            (255 - HSW, 190), (255 - HSW, 355 - HSH), (75, 355 - HSH), (75, 355 + HSH),
            (255 - HSW, 355 + HSH), (255 - HSW, 520), (255 + HSW, 520), (255 + HSW, 355 + HSH),
            (435, 355 + HSH), (435, 355 - HSH), (255 + HSW, 355 - HSH), (255 + HSW, 190),
        ]),
        bf.rect_contour(75, 65, 435, 65 + SH),
    ])

    # Helper for crisp mini-numerals (0..9) at height 420, stroke ~30 for superscripts & fractions
    def mini_digit(d_ch, scale_x=0.60, scale_y=0.60):
        _, d_adv, d_cs = glyphs[ord(d_ch)]
        # Keep strokes slightly bolder than pure linear 0.6x by scaling around center?
        # At 0.60x, SW=40 -> 24, which at 24-36pt is crisp and matches light weight! Let's use 0.62x!
        return scale_contours(d_cs, scale_x, scale_y, 0.0, 0.0), d_adv * scale_x

    # ² (0x00B2), ³ (0x00B3), ¹ (0x00B9)
    for cp, name, ch in [(0x00B9, "onesuperior", "1"), (0x00B2, "twosuperior", "2"), (0x00B3, "threesuperior", "3")]:
        cs, adv = mini_digit(ch, 0.62, 0.62)
        add(cp, name, adv + 20, translate_contours(cs, 10, 295))

    # ª (0x00AA) ordfeminine & º (0x00BA) ordmasculine
    _, a_adv, a_cs = glyphs[ord("a")]
    add(0x00AA, "ordfeminine", a_adv * 0.65 + 20,
        translate_contours(scale_contours(a_cs, 0.65, 0.65), 10, 365) + [bf.rect_contour(42, 300, a_adv * 0.65 - 24, 328)])
    _, o_adv, o_cs = glyphs[ord("o")]
    add(0x00BA, "ordmasculine", o_adv * 0.65 + 20,
        translate_contours(scale_contours(o_cs, 0.65, 0.65), 10, 365) + [bf.rect_contour(42, 300, o_adv * 0.65 - 24, 328)])

    # ´ (0x00B4) acute
    add(0x00B4, "acute", 300, translate_contours(accents["acute"], 150, 565))

    # µ (0x00B5) mu
    def glyph_mu():
        u_cs = bf.make_u(72, 464, 0, XH)
        tail = bf.rect_contour(72, DESC, 72 + SW, 120)
        return u_cs + [tail]

    add(0x00B5, "mu", 532, glyph_mu())

    # ¶ (0x00B6) paragraph (pilcrow)
    def glyph_pilcrow():
        st1 = bf.rect_contour(285, 0, 285 + SW, CAP)
        st2 = bf.rect_contour(395, 0, 395 + SW, CAP)
        top_b = bf.rect_contour(205, CAP - SH, 465, CAP)
        bowl = [
            (285, CAP, True),
            (205, CAP, True),
        ]
        bowl.extend(bf.cubic_to_tt_pts((205, CAP), (95, CAP), (52, 600), (52, 505), steps=4))
        bowl.extend(bf.cubic_to_tt_pts((52, 505), (52, 410), (95, 320), (205, 320), steps=4))
        bowl.append((285, 320, True))
        return [st1, st2, top_b, bf.enforce_winding(bf.pt_clean(bowl), is_hole=False)]

    add(0x00B6, "paragraph", 510, glyph_pilcrow())

    # · (0x00B7) periodcentered
    add(0x00B7, "periodcentered", 220, [bf.rect_contour(88, 250, 88 + 44, 296)])

    # ¸ (0x00B8) cedilla
    add(0x00B8, "cedilla", 280, translate_contours(accents["cedilla"], 140, 0))

    # ¼ (0x00BC), ½ (0x00BD), ¾ (0x00BE)
    def build_fraction(num_ch, den_ch):
        n_cs, n_adv = mini_digit(num_ch, 0.58, 0.58)
        d_cs, d_adv = mini_digit(den_ch, 0.58, 0.58)
        slash = bf.stroke_line((195, -20), (505, CAP + 20), hwx=17, hwy=17)
        num_placed = translate_contours(n_cs, 24, 294)
        den_placed = translate_contours(d_cs, 385, 0)
        return num_placed + [slash] + den_placed

    add(0x00BC, "onequarter", 740, build_fraction("1", "4"))
    add(0x00BD, "onehalf", 740, build_fraction("1", "2"))
    add(0x00BE, "threequarters", 760, build_fraction("3", "4"))

    # × (0x00D7) multiply & ÷ (0x00F7) divide
    add(0x00D7, "multiply", 510, [
        bf.stroke_line((105, 145), (405, 445), hwx=18, hwy=18),
        bf.stroke_line((105, 445), (405, 145), hwx=18, hwy=18),
    ])
    add(0x00F7, "divide", 510, [
        bf.rect_contour(75, 276, 435, 276 + SH),
        bf.rect_contour(233, 412, 277, 456),
        bf.rect_contour(233, 132, 277, 176),
    ])

    # --------------------------------------------------------------------------
    # Typographic Punctuation, Quotes, Dashes & Extra Currencies
    # --------------------------------------------------------------------------
    # – (0x2013) endash & — (0x2014) emdash
    add(0x2013, "endash", 520, [bf.rect_contour(50, 255, 470, 255 + SH)])
    add(0x2014, "emdash", 900, [bf.rect_contour(40, 255, 860, 255 + SH)])

    # Curly quotes: ‘ ’ ‚ “ ” „
    def q_right_single(x_off=0, y_off=0):
        return bf.stroke_cubic_chain([
            ((68 + x_off, 690 + y_off), (84 + x_off, 625 + y_off), (72 + x_off, 540 + y_off), (44 + x_off, 488 + y_off)),
        ], hwx=17, hwy=17, samples_per_seg=4)

    def q_left_single(x_off=0, y_off=0):
        return bf.stroke_cubic_chain([
            ((74 + x_off, 488 + y_off), (58 + x_off, 555 + y_off), (70 + x_off, 640 + y_off), (98 + x_off, 690 + y_off)),
        ], hwx=17, hwy=17, samples_per_seg=4)

    add(0x2018, "quoteleft", 180, [q_left_single(16, 0)])
    add(0x2019, "quoteright", 180, [q_right_single(22, 0)])
    add(0x201A, "quotesinglbase", 180, [q_right_single(22, -595)])
    add(0x201C, "quotedblleft", 310, [q_left_single(12, 0), q_left_single(134, 0)])
    add(0x201D, "quotedblright", 310, [q_right_single(18, 0), q_right_single(140, 0)])
    add(0x201E, "quotedblbase", 310, [q_right_single(18, -595), q_right_single(140, -595)])

    # † (0x2020) dagger & ‡ (0x2021) daggerdbl
    add(0x2020, "dagger", 460, [
        bf.rect_contour(211, -110, 211 + 38, CAP),
        bf.rect_contour(85, 480, 375, 480 + 36),
    ])
    add(0x2021, "daggerdbl", 460, [
        bf.rect_contour(211, -110, 211 + 38, CAP),
        bf.rect_contour(85, 485, 375, 485 + 36),
        bf.rect_contour(85, 115, 375, 115 + 36),
    ])

    # • (0x2022) bullet
    add(0x2022, "bullet", 380, [bf.ellipse_contour(190, 320, 92, 92, is_hole=False)])

    # … (0x2026) ellipsis
    add(0x2026, "ellipsis", 600, [
        bf.rect_contour(68, 0, 112, 46),
        bf.rect_contour(278, 0, 322, 46),
        bf.rect_contour(488, 0, 532, 46),
    ])

    # ‰ (0x2030) perthousand
    def glyph_perthousand():
        r1 = bf.ellipse_contour(155, 565, 95, 124, is_hole=False)
        r1_h = bf.ellipse_contour(155, 565, 60, 89, is_hole=True)
        r2 = bf.ellipse_contour(465, 135, 95, 124, is_hole=False)
        r2_h = bf.ellipse_contour(465, 135, 60, 89, is_hole=True)
        r3 = bf.ellipse_contour(715, 135, 95, 124, is_hole=False)
        r3_h = bf.ellipse_contour(715, 135, 60, 89, is_hole=True)
        slash = bf.stroke_line((155, 0), (505, CAP), hwx=17.5, hwy=17.5)
        return [r1, r1_h, r2, r2_h, r3, r3_h, slash]

    add(0x2030, "perthousand", 885, glyph_perthousand())

    # ⁄ (0x2044) fraction slash
    add(0x2044, "fraction", 260, [bf.stroke_line((-40, -60), (300, CAP + 25), hwx=18, hwy=18)])

    # € (0x20AC) Euro
    def glyph_euro():
        _, _, c_cs = glyphs[ord("C")]
        c_shifted = translate_contours(c_cs, 42, 0)
        b1 = bf.rect_contour(18, 408, 495, 408 + 34)
        b2 = bf.rect_contour(18, 272, 465, 272 + 34)
        return c_shifted + [b1, b2]

    add(0x20AC, "Euro", 695, glyph_euro())

    # ₱ (0x20B1) Peso
    def glyph_peso():
        _, p_adv, p_cs = glyphs[ord("P")]
        b1 = bf.rect_contour(16, 558, p_adv - 15, 558 + 32)
        b2 = bf.rect_contour(16, 468, p_adv - 15, 468 + 32)
        return [list(c) for c in p_cs] + [b1, b2]

    add(0x20B1, "uni20B1", 590, glyph_peso())

    # ₹ (0x20B9) Indian Rupee
    def glyph_rupee():
        top = bf.rect_contour(70, CAP - SH, 505, CAP)
        mid = bf.rect_contour(70, 502, 505, 502 + SH)
        curve = bf.stroke_cubic_chain([
            ((195, CAP - 18), (345, CAP - 18), (395, 595), (395, 505)),
            ((395, 505), (395, 385), (275, 338), (95, 338)),
        ], hwx=HSW, hwy=HSH, samples_per_seg=4)
        leg = bf.stroke_line((95, 338), (415, 0), hwx=HSW, hwy=HSH)
        return [top, mid, curve, leg]

    add(0x20B9, "uni20B9", 560, glyph_rupee())

    # ₩ (0x20A9) Won
    def glyph_won():
        _, w_adv, w_cs = glyphs[ord("W")]
        b1 = bf.rect_contour(6, 412, w_adv - 6, 412 + 32)
        b2 = bf.rect_contour(6, 282, w_adv - 6, 282 + 32)
        return [list(c) for c in w_cs] + [b1, b2]

    add(0x20A9, "uni20A9", 894, glyph_won())

    # ™ (0x2122) trademark
    def glyph_trademark():
        _, t_adv, t_cs = glyphs[ord("T")]
        _, m_adv, m_cs = glyphs[ord("M")]
        t_mini = translate_contours(scale_contours(t_cs, 0.50, 0.50), 20, 350)
        m_mini = translate_contours(scale_contours(m_cs, 0.50, 0.50), 20 + t_adv * 0.50 + 18, 350)
        return t_mini + m_mini

    add(0x2122, "trademark", 760, glyph_trademark())

    # № (0x2116) numero
    def glyph_numero():
        _, n_adv, n_cs = glyphs[ord("N")]
        o_cx = n_adv + 65
        o_out = bf.ellipse_contour(o_cx, 485, 115, 130, is_hole=False)
        o_in = bf.ellipse_contour(o_cx, 485, 81, 96, is_hole=True)
        bar = bf.rect_contour(o_cx - 98, 255, o_cx + 98, 255 + 32)
        return [list(c) for c in n_cs] + [o_out, o_in, bar]

    add(0x2116, "uni2116", 865, glyph_numero())

    # --------------------------------------------------------------------------
    # Math Operators, Greek Constants & Arrows
    # --------------------------------------------------------------------------
    # − (0x2212) minus
    add(0x2212, "minus", 510, [bf.rect_contour(75, 295, 435, 295 + SH)])

    # √ (0x221A) radical
    add(0x221A, "radical", 720, [bf.stroke_polyline_open([
        (38, 325), (125, 325), (262, -25), (475, 760), (705, 760)
    ], hw=18.5)])

    # ∞ (0x221E) infinity
    def glyph_infinity():
        # Horizontal figure-8 centered at (360, 295)
        cx, cy = 360, 295
        rx, ry = 165, 155
        # Two smooth figure-8 loops
        loop = bf.stroke_cubic_chain([
            ((cx, cy), (cx + 85, cy + 165), (cx + 295, cy + 165), (cx + 295, cy)),
            ((cx + 295, cy), (cx + 295, cy - 165), (cx + 85, cy - 165), (cx, cy)),
            ((cx, cy), (cx - 85, cy + 165), (cx - 295, cy + 165), (cx - 295, cy)),
            ((cx - 295, cy), (cx - 295, cy - 165), (cx - 85, cy - 165), (cx, cy)),
        ], hwx=18, hwy=18, samples_per_seg=6)
        return [loop]

    add(0x221E, "infinity", 720, glyph_infinity())

    # ≈ (0x2248) approxequal
    def wave_at(y_mid):
        return bf.stroke_cubic_chain([
            ((75, y_mid - 20), (145, y_mid + 68), (205, y_mid + 68), (255, y_mid)),
            ((255, y_mid), (305, y_mid - 68), (365, y_mid - 68), (435, y_mid + 20)),
        ], hwx=17.5, hwy=17.5, samples_per_seg=5)

    add(0x2248, "approxequal", 510, [wave_at(388), wave_at(222)])

    # ≠ (0x2260) notequal
    add(0x2260, "notequal", 510, [
        bf.rect_contour(75, 385, 435, 385 + SH),
        bf.rect_contour(75, 225, 435, 225 + SH),
        bf.stroke_line((145, 75), (365, 565), hwx=18, hwy=18),
    ])

    # ≤ (0x2264) lessequal & ≥ (0x2265) greaterequal
    add(0x2264, "lessequal", 510, [
        bf.stroke_polyline_open([(425, 555), (85, 385), (425, 215)], hw=HSH),
        bf.rect_contour(85, 105, 425, 105 + SH),
    ])
    add(0x2265, "greaterequal", 510, [
        bf.stroke_polyline_open([(85, 555), (425, 385), (85, 215)], hw=HSH),
        bf.rect_contour(85, 105, 425, 105 + SH),
    ])

    # ∆ (0x2206) increment
    def glyph_delta():
        x0, x1 = 42, 578
        cx = 0.5 * (x0 + x1)
        t_l = bf.v_norm(cx - x0, CAP)
        hs = SW / abs(t_l[1])
        s_b = SH / t_l[1]
        in_l = (x0 + hs + s_b * t_l[0], SH)
        in_r = (2 * cx - in_l[0], SH)
        apex_in = bf.line_intersect((x0 + hs, 0), t_l, (x1 - hs, 0), (-t_l[0], t_l[1]))[0]
        outer = bf.poly_contour([(x0, 0), (cx - 18, CAP), (cx + 18, CAP), (x1, 0)], is_hole=False)
        inner = bf.poly_contour([apex_in, in_r, in_l], is_hole=True)
        return [outer, inner]

    add(0x2206, "Delta", 620, glyph_delta())

    # ∑ (0x2211) summation
    add(0x2211, "summation", 610, [bf.poly_contour([
        (48, 0), (48, 38), (308, 350), (48, 662), (48, CAP), (558, CAP), (558, CAP - SH),
        (106, CAP - SH), (358, 350), (106, SH), (562, SH), (562, 0),
    ])])

    # ∏ (0x220F) product
    add(0x220F, "product", 660, [bf.poly_contour([
        (68, 0), (68, CAP), (592, CAP), (592, 0), (552, 0), (552, CAP - SH),
        (108, CAP - SH), (108, 0),
    ])])

    # π (0x03C0) pi
    def glyph_pi():
        bar = bf.rect_contour(32, XH - SH, 508, XH)
        leg1 = bf.rect_contour(132, 0, 132 + SW, XH)
        leg2 = bf.stroke_cubic_chain([
            ((368, XH), (368, 120), (372, 22), (455, 16)),
        ], hwx=HSW, hwy=HSH, samples_per_seg=4)
        return [bar, leg1, leg2]

    add(0x03C0, "pi", 545, glyph_pi())

    # Ω (0x03A9) Omega
    def glyph_omega():
        cx, cy = 374, 388
        rx, ry = 316, 312 + OV
        arc = bf.stroke_cubic_chain([
            ((248, 22), (105, 95), (58, 232), (58, 382)),
            ((58, 382), (58, 578), (185, CAP + OV - HSH), (cx, CAP + OV - HSH)),
            ((cx, CAP + OV - HSH), (563, CAP + OV - HSH), (690, 578), (690, 382)),
            ((690, 382), (690, 232), (643, 95), (500, 22)),
        ], hwx=HSW, hwy=HSH, samples_per_seg=5)
        f1 = bf.rect_contour(52, 0, 268, SH)
        f2 = bf.rect_contour(480, 0, 696, SH)
        return [arc, f1, f2]

    add(0x03A9, "Omega", 748, glyph_omega())

    # Arrows: ← ↑ → ↓ ↔ ↗ ↘
    def arrow_right():
        shaft = bf.rect_contour(65, 312, 742, 312 + 36)
        head = bf.stroke_polyline_open([(562, 515), (745, 330), (562, 145)], hw=18)
        return [shaft, head]

    def arrow_left():
        return scale_contours(arrow_right(), -1, 1, 410, 330)

    def arrow_up():
        shaft = bf.rect_contour(262, 25, 262 + 36, 652)
        head = bf.stroke_polyline_open([(95, 472), (280, 655), (465, 472)], hw=18)
        return [shaft, head]

    def arrow_down():
        return scale_contours(arrow_up(), 1, -1, 280, 340)

    def arrow_leftright():
        shaft = bf.rect_contour(78, 312, 782, 312 + 36)
        h_l = bf.stroke_polyline_open([(252, 505), (75, 330), (252, 155)], hw=18)
        h_r = bf.stroke_polyline_open([(608, 505), (785, 330), (608, 155)], hw=18)
        return [shaft, h_l, h_r]

    def arrow_ne():
        shaft = bf.stroke_line((95, 95), (615, 615), hwx=18, hwy=18)
        head = bf.stroke_polyline_open([(375, 618), (618, 618), (618, 375)], hw=18)
        return [shaft, head]

    def arrow_se():
        return scale_contours(arrow_ne(), 1, -1, 355, 355)

    add(0x2190, "arrowleft", 820, arrow_left())
    add(0x2191, "arrowup", 560, arrow_up())
    add(0x2192, "arrowright", 820, arrow_right())
    add(0x2193, "arrowdown", 560, arrow_down())
    add(0x2194, "arrowboth", 860, arrow_leftright())
    add(0x2197, "uni2197", 710, arrow_ne())
    add(0x2198, "uni2198", 710, arrow_se())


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

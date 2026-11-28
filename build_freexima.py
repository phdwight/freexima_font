#!/usr/bin/env python3
"""
Freexima Font Compiler
Generates Freexima-Thin, Freexima-ThinItalic, Freexima-Light, Freexima-LightItalic,
Freexima-Regular, Freexima-Italic, Freexima-Bold, and Freexima-BoldItalic (.ttf, .woff, .svg)
with geometric-humanist sans-serif proportions derived from the reference specimens.
Zero external dependencies (Python 3 standard library only).
"""

import math
import os
import struct
import time
import zlib

# ==============================================================================
# Global Typographic Metrics (1000 UPM, scaled ~27.78 UPM/px from 36px reference)
# ==============================================================================
UPM = 1000
CAP = 700          # Cap height & ascender height (25 px @ 36px ref)
ASC = 700          # Ascender height (b, d, f, h, k, l)
T_ASC = 644        # Lowercase 't' top and 'i'/'j' tittle top (23 px @ 36px ref)
XH = 504           # x-height (18 px @ 36px ref)
DESC = -196        # Descender depth (g, j, p, q, y: -7 px @ 36px ref)
OV = 10            # Optical overshoot for round arches/bowls
SW = 40            # Vertical stem stroke width (~1.44 px @ 36px ref)
SH = 37            # Horizontal bar/arch stroke thickness (~1.33 px @ 36px ref)
HSW = SW / 2.0
HSH = SH / 2.0


# ==============================================================================
# Curve & Contour Geometry Helpers
# ==============================================================================
def signed_area(pts):
    """Shoelace signed area using on-curve/control polygon."""
    n = len(pts)
    if n < 3:
        return 0.0
    area = 0.0
    for i in range(n):
        x1, y1 = pts[i][0], pts[i][1]
        x2, y2 = pts[(i + 1) % n][0], pts[(i + 1) % n][1]
        area += x1 * y2 - x2 * y1
    return 0.5 * area


def enforce_winding(contour, is_hole=False):
    """
    TrueType convention:
      outer contour -> clockwise -> negative signed area (y-up)
      inner hole    -> counter-clockwise -> positive signed area (y-up)
    contour is list of (x, y, on_curve_bool).
    """
    area = signed_area(contour)
    if not is_hole and area > 0:
        return list(reversed(contour))
    if is_hole and area < 0:
        return list(reversed(contour))
    return contour


def pt_clean(contour):
    """Round coordinates to int and collapse duplicate consecutive on-curve points."""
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


def line_intersect(p1, d1, p2, d2):
    """Intersect ray p1 + s*d1 with p2 + u*d2. Returns (pt, s, u) or None."""
    det = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(det) < 1e-6:
        return None
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    s = (dx * d2[1] - dy * d2[0]) / det
    u = (dx * d1[1] - dy * d1[0]) / det
    return (p1[0] + s * d1[0], p1[1] + s * d1[1]), s, u


def v_norm(vx, vy):
    m = math.hypot(vx, vy)
    if m < 1e-9:
        return (1.0, 0.0)
    return (vx / m, vy / m)


def eval_cubic(p0, p1, p2, p3, t):
    mt = 1.0 - t
    x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
    y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
    dx = 3 * mt**2 * (p1[0] - p0[0]) + 6 * mt * t * (p2[0] - p1[0]) + 3 * t**2 * (p3[0] - p2[0])
    dy = 3 * mt**2 * (p1[1] - p0[1]) + 6 * mt * t * (p2[1] - p1[1]) + 3 * t**2 * (p3[1] - p2[1])
    if math.hypot(dx, dy) < 1e-6:
        # fallback tangent near degenerate control point
        eps = 1e-3
        t2 = min(1.0, t + eps) if t < 0.5 else max(0.0, t - eps)
        mt2 = 1.0 - t2
        x2 = mt2**3 * p0[0] + 3 * mt2**2 * t2 * p1[0] + 3 * mt2 * t2**2 * p2[0] + t2**3 * p3[0]
        y2 = mt2**3 * p0[1] + 3 * mt2**2 * t2 * p1[1] + 3 * mt2 * t2**2 * p2[1] + t2**3 * p3[1]
        s = 1.0 if t < 0.5 else -1.0
        dx, dy = s * (x2 - x), s * (y2 - y)
    return (x, y), v_norm(dx, dy)


def cubic_to_tt_pts(p0, p1, p2, p3, steps=6):
    """
    Sample a cubic Bezier into G1 TrueType (x, y, on_curve) segments,
    including the final endpoint p3 (pt_clean deduplicates chained endpoints).
    """
    samples = [eval_cubic(p0, p1, p2, p3, i / steps) for i in range(steps + 1)]
    pts = []
    for i in range(steps):
        a, ta = samples[i]
        b, tb = samples[i + 1]
        pts.append((a[0], a[1], True))
        chord = math.hypot(b[0] - a[0], b[1] - a[1])
        if chord > 4.0:
            res = line_intersect(a, ta, b, (-tb[0], -tb[1]))
            if res is not None:
                c, s, u = res
                if 0.0 < s < 1.15 * chord and 0.0 < u < 1.15 * chord:
                    pts.append((c[0], c[1], False))
    pts.append((p3[0], p3[1], True))
    return pts


def ellipse_arc_tt_pts(cx, cy, rx, ry, deg_start, deg_end, max_step_deg=45.0):
    """
    Return TrueType (x, y, on_curve) list for an elliptical arc from deg_start to deg_end,
    excluding the final endpoint so arcs chain cleanly.
    """
    span = deg_end - deg_start
    n = max(1, int(math.ceil(abs(span) / max_step_deg)))
    dt = math.radians(span / n)
    t0 = math.radians(deg_start)
    pts = []
    sec = 1.0 / math.cos(dt / 2.0)
    for i in range(n):
        a0 = t0 + i * dt
        amid = a0 + 0.5 * dt
        pts.append((cx + rx * math.cos(a0), cy + ry * math.sin(a0), True))
        pts.append((cx + rx * sec * math.cos(amid), cy + ry * sec * math.sin(amid), False))
    return pts


def ellipse_contour(cx, cy, rx, ry, is_hole=False, n_segs=8):
    """Create a complete closed elliptical contour."""
    if is_hole:
        # CCW: 0 -> 360
        pts = ellipse_arc_tt_pts(cx, cy, rx, ry, 0.0, 360.0, 360.0 / n_segs)
    else:
        # CW: 360 -> 0
        pts = ellipse_arc_tt_pts(cx, cy, rx, ry, 360.0, 0.0, 360.0 / n_segs)
    return enforce_winding(pt_clean(pts), is_hole=is_hole)


def rect_contour(x0, y0, x1, y1, is_hole=False):
    pts = [(x0, y0, True), (x0, y1, True), (x1, y1, True), (x1, y0, True)]
    return enforce_winding(pt_clean(pts), is_hole=is_hole)


def poly_contour(coords, is_hole=False):
    pts = [(x, y, True) for x, y in coords]
    return enforce_winding(pt_clean(pts), is_hole=is_hole)


def stroke_cubic_chain(cubics, hwx=None, hwy=None, cap_start='butt', cap_end='butt',
                       samples_per_seg=8, is_hole=False):
    """
    Offset a smooth chain of cubic Bezier segments [(p0, p1, p2, p3), ...]
    using elliptical stroke radius (hwx, hwy) so vertical stems are 2*hwx
    and horizontal curves are 2*hwy. Returns one closed TrueType contour.
    """
    if hwx is None:
        hwx = HSW
    if hwy is None:
        hwy = HSH
    sampled = []
    for seg_idx, (p0, p1, p2, p3) in enumerate(cubics):
        start_i = 0 if seg_idx == 0 else 1
        for i in range(start_i, samples_per_seg + 1):
            t = i / samples_per_seg
            pt, tang = eval_cubic(p0, p1, p2, p3, t)
            sampled.append((pt, tang))

    left_side = []
    right_side = []
    for pt, (tx, ty) in sampled:
        # Left normal (-ty, tx), right normal (ty, -tx)
        nx_l, ny_l = -ty, tx
        lp = (pt[0] + hwx * nx_l, pt[1] + hwy * ny_l)
        rp = (pt[0] - hwx * nx_l, pt[1] - hwy * ny_l)
        left_side.append((lp, (tx, ty)))
        right_side.append((rp, (-tx, -ty)))

    def side_to_tt(side_list):
        out = []
        for i in range(len(side_list) - 1):
            a, ta = side_list[i]
            b, tb = side_list[i + 1]
            out.append((a[0], a[1], True))
            chord = math.hypot(b[0] - a[0], b[1] - a[1])
            if chord > 4.0:
                res = line_intersect(a, ta, b, (-tb[0], -tb[1]))
                if res is not None:
                    c, s, u = res
                    if 0.0 < s < 1.15 * chord and 0.0 < u < 1.15 * chord:
                        out.append((c[0], c[1], False))
        last_pt, _ = side_list[-1]
        out.append((last_pt[0], last_pt[1], True))
        return out

    l_pts = side_to_tt(left_side)
    r_pts = side_to_tt(list(reversed(right_side)))

    pts = []
    # Optional caps
    if cap_end == 'round':
        p_end, t_end = sampled[-1]
        ang = math.degrees(math.atan2(-t_end[0], t_end[1]))  # normal angle at left
        # Wait: simpler to use tangent angle
        tang_ang = math.degrees(math.atan2(t_end[1], t_end[0]))
        # From left (+90) clockwise through 0 to right (-90)
        cap_pts = ellipse_arc_tt_pts(p_end[0], p_end[1], hwx, hwy,
                                     tang_ang + 90, tang_ang - 90, 45.0)
        pts.extend(l_pts[:-1])
        pts.extend(cap_pts)
    else:
        pts.extend(l_pts)

    if cap_start == 'round':
        p_st, t_st = sampled[0]
        tang_ang = math.degrees(math.atan2(t_st[1], t_st[0]))
        cap_pts = ellipse_arc_tt_pts(p_st[0], p_st[1], hwx, hwy,
                                     tang_ang - 90, tang_ang - 270, 45.0)
        pts.extend(r_pts[:-1])
        pts.extend(cap_pts)
    else:
        pts.extend(r_pts)

    return enforce_winding(pt_clean(pts), is_hole=is_hole)


def stroke_line(p0, p1, hwx=None, hwy=None, cap='butt'):
    """Stroke a straight line segment cleanly with directional stroke width."""
    if hwx is None:
        hwx = HSW
    if hwy is None:
        hwy = HSH
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    tx, ty = v_norm(dx, dy)
    nx, ny = -ty, tx
    ox, oy = hwx * nx, hwy * ny
    if cap == 'round':
        ang = math.degrees(math.atan2(ty, tx))
        pts = []
        pts.extend(ellipse_arc_tt_pts(p1[0], p1[1], hwx, hwy, ang + 90, ang - 90, 45.0))
        pts.extend(ellipse_arc_tt_pts(p0[0], p0[1], hwx, hwy, ang - 90, ang - 270, 45.0))
        return enforce_winding(pt_clean(pts), is_hole=False)
    coords = [
        (p0[0] + ox, p0[1] + oy),
        (p1[0] + ox, p1[1] + oy),
        (p1[0] - ox, p1[1] - oy),
        (p0[0] - ox, p0[1] - oy),
    ]
    return poly_contour(coords, is_hole=False)


def stroke_polyline_open(pts, hw=None, cap='butt'):
    """
    Stroke an open polyline with clean miter joins (clamped miter limit).
    Returns a single closed clockwise contour.
    """
    if hw is None:
        hw = HSW
    n = len(pts)
    assert n >= 2
    left = []
    right = []
    for i in range(n):
        if i == 0:
            tx, ty = v_norm(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])
            left.append((pts[0][0] - hw * ty, pts[0][1] + hw * tx))
            right.append((pts[0][0] + hw * ty, pts[0][1] - hw * tx))
        elif i == n - 1:
            tx, ty = v_norm(pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1])
            left.append((pts[-1][0] - hw * ty, pts[-1][1] + hw * tx))
            right.append((pts[-1][0] + hw * ty, pts[-1][1] - hw * tx))
        else:
            t1 = v_norm(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
            t2 = v_norm(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
            n1 = (-t1[1], t1[0])
            n2 = (-t2[1], t2[0])
            l_res = line_intersect((pts[i][0] + hw * n1[0], pts[i][1] + hw * n1[1]), t1,
                                   (pts[i][0] + hw * n2[0], pts[i][1] + hw * n2[1]), t2)
            r_res = line_intersect((pts[i][0] - hw * n1[0], pts[i][1] - hw * n1[1]), t1,
                                   (pts[i][0] - hw * n2[0], pts[i][1] - hw * n2[1]), t2)
            if l_res and math.hypot(l_res[0][0] - pts[i][0], l_res[0][1] - pts[i][1]) < 3.5 * hw:
                left.append(l_res[0])
            else:
                left.append((pts[i][0] + hw * n1[0], pts[i][1] + hw * n1[1]))
                left.append((pts[i][0] + hw * n2[0], pts[i][1] + hw * n2[1]))
            if r_res and math.hypot(r_res[0][0] - pts[i][0], r_res[0][1] - pts[i][1]) < 3.5 * hw:
                right.append(r_res[0])
            else:
                right.append((pts[i][0] - hw * n1[0], pts[i][1] - hw * n1[1]))
                right.append((pts[i][0] - hw * n2[0], pts[i][1] - hw * n2[1]))
    all_pts = left + list(reversed(right))
    return poly_contour(all_pts, is_hole=False)


# ==============================================================================
# Reusable Typographic Shape Builders
# ==============================================================================
def make_round_bowl_with_stem(x_left, x_right, y_stem_bot, y_stem_top,
                              y_bowl_bot, y_bowl_top, stem_side='left'):
    """
    Construct a clean non-overlapping stem + bowl glyph (b, d, p, q) using
    1 outer clockwise contour and 1 inner counter-clockwise counter.
    """
    if stem_side == 'left':
        sx0, sx1 = x_left, x_left + SW
        # Bowl spans x from sx1 (or slightly inside stem edge) to x_right
        # Center of outer oval horizontally is placed so curve cleanly meets stem
        cx_out = sx0 + (x_right - sx0) * 0.50
        # Actually use ellipse from x_stem_join to x_right:
        # Outer curve starts/ends at x = sx1, curving out to x_right
        # Let's define outer bowl as smooth ellipse with center (cx, cy_mid)
        cy = 0.5 * (y_bowl_bot + y_bowl_top)
        ry_out = 0.5 * (y_bowl_top - y_bowl_bot) + OV
        ry_in = ry_out - SH
        rx_out = (x_right - sx0) * 0.54
        cx = x_right - rx_out
        rx_in = rx_out - SW

        # Intersection x = sx1 with outer ellipse:
        dx_join = (sx1 - cx) / rx_out
        dx_join = max(-0.98, min(0.98, dx_join))
        ang_top = math.degrees(math.acos(dx_join))       # in (0..180)
        ang_bot = 360.0 - ang_top

        # Inner counter: joins x = sx1 at inner ellipse
        dx_in = (sx1 - cx) / rx_in
        dx_in = max(-0.98, min(0.98, dx_in))
        ang_in_top = math.degrees(math.acos(dx_in))
        ang_in_bot = 360.0 - ang_in_top

        outer = [
            (sx0, y_stem_bot, True),
            (sx0, y_stem_top, True),
            (sx1, y_stem_top, True),
        ]
        outer.extend(ellipse_arc_tt_pts(cx, cy, rx_out, ry_out, ang_top, -ang_top, 40.0))
        # Close smoothly down stem
        y_join_bot = cy + ry_out * math.sin(math.radians(-ang_top))
        outer.append((sx1, y_join_bot, True))
        if y_join_bot > y_stem_bot + 1:
            outer.append((sx1, y_stem_bot, True))
        outer = enforce_winding(pt_clean(outer), is_hole=False)

        inner = []
        inner.extend(ellipse_arc_tt_pts(cx, cy, rx_in, ry_in, -ang_in_top, ang_in_top, 40.0))
        y_in_top = cy + ry_in * math.sin(math.radians(ang_in_top))
        inner.append((sx1, y_in_top, True))
        inner = enforce_winding(pt_clean(inner), is_hole=True)
        return [outer, inner]

    else:
        # stem_side == 'right' (d, q)
        sx0, sx1 = x_right - SW, x_right
        cy = 0.5 * (y_bowl_bot + y_bowl_top)
        ry_out = 0.5 * (y_bowl_top - y_bowl_bot) + OV
        ry_in = ry_out - SH
        rx_out = (sx1 - x_left) * 0.54
        cx = x_left + rx_out
        rx_in = rx_out - SW

        dx_join = (sx0 - cx) / rx_out
        dx_join = max(-0.98, min(0.98, dx_join))
        ang_top = math.degrees(math.acos(dx_join))  # between 0 and 90

        dx_in = (sx0 - cx) / rx_in
        dx_in = max(-0.98, min(0.98, dx_in))
        ang_in_top = math.degrees(math.acos(dx_in))

        outer = [
            (sx1, y_stem_bot, True),
        ]
        if y_stem_bot < cy - ry_out * math.sin(math.radians(ang_top)) - 1:
            outer.append((sx0, y_stem_bot, True))
        outer.extend(ellipse_arc_tt_pts(cx, cy, rx_out, ry_out, 360.0 - ang_top, ang_top, 40.0))
        y_join_top = cy + ry_out * math.sin(math.radians(ang_top))
        outer.append((sx0, y_join_top, True))
        outer.append((sx0, y_stem_top, True))
        outer.append((sx1, y_stem_top, True))
        outer = enforce_winding(pt_clean(outer), is_hole=False)

        inner = []
        inner.extend(ellipse_arc_tt_pts(cx, cy, rx_in, ry_in, ang_in_top, 360.0 - ang_in_top, 40.0))
        y_in_bot = cy - ry_in * math.sin(math.radians(ang_in_top))
        inner.append((sx0, y_in_bot, True))
        inner = enforce_winding(pt_clean(inner), is_hole=True)
        return [outer, inner]


def make_arch_stem(x_left, x_right, y_bot, y_top, has_ascender=False, y_asc=ASC):
    """
    Construct 'h' or 'n': vertical left stem + smooth curved shoulder arch down to right leg.
    Returns 1 single non-overlapping clockwise contour.
    """
    sx0, sx1 = x_left, x_left + SW
    rx0, rx1 = x_right - SW, x_right
    top_y = y_asc if has_ascender else y_top

    # Arch peak
    cx = 0.5 * (sx1 + rx1) - 10
    arch_top = y_top + OV
    arch_in_top = y_top + OV - SH
    # Where inner arch meets left stem (around y = 375) and right leg (around y = 330)
    y_crotch = y_top * 0.72
    y_outer_join = y_top * 0.85

    outer = [
        (sx0, y_bot, True),
        (sx0, top_y, True),
        (sx1, top_y, True),
        (sx1, y_outer_join, True),
    ]
    # Outer arch cubic from (sx1, y_outer_join) -> (cx, arch_top) -> (rx1, y_crotch)
    outer.extend(cubic_to_tt_pts(
        (sx1, y_outer_join),
        (sx1 + 42, arch_top),
        (cx - 55, arch_top),
        (cx + 10, arch_top),
        steps=4
    ))
    outer.extend(cubic_to_tt_pts(
        (cx + 10, arch_top),
        (rx1 - 45, arch_top),
        (rx1, y_top - 45),
        (rx1, y_crotch),
        steps=4
    ))
    outer.extend([
        (rx1, y_bot, True),
        (rx0, y_bot, True),
        (rx0, y_crotch, True),
    ])
    # Inner arch cubic from (rx0, y_crotch) -> (cx + 10, arch_in_top) -> (sx1, y_crotch - 25)
    outer.extend(cubic_to_tt_pts(
        (rx0, y_crotch),
        (rx0, y_top - 60),
        (rx0 - 35, arch_in_top),
        (cx + 10, arch_in_top),
        steps=4
    ))
    outer.extend(cubic_to_tt_pts(
        (cx + 10, arch_in_top),
        (sx1 + 22, arch_in_top),
        (sx1, y_crotch + 20),
        (sx1, y_crotch - 35),
        steps=4
    ))
    outer.append((sx1, y_bot, True))
    return [enforce_winding(pt_clean(outer), is_hole=False)]


def make_double_arch_m(x_left, x_right, y_bot=0, y_top=XH):
    """
    Construct lowercase 'm': left stem + two equal arches in one clean CW contour.
    """
    w = x_right - x_left
    sx0, sx1 = x_left, x_left + SW
    # Mid stem centered nicely
    mx0 = x_left + 0.5 * (w - SW)
    mx1 = mx0 + SW
    rx0, rx1 = x_right - SW, x_right

    arch_top = y_top + OV
    arch_in_top = y_top + OV - SH
    y_crotch = y_top * 0.72
    y_outer_join = y_top * 0.85

    cx1 = 0.5 * (sx1 + mx1) - 8
    cx2 = 0.5 * (mx1 + rx1) - 8

    outer = [
        (sx0, y_bot, True),
        (sx0, y_top, True),
        (sx1, y_top, True),
        (sx1, y_outer_join, True),
    ]
    # First outer arch
    outer.extend(cubic_to_tt_pts(
        (sx1, y_outer_join),
        (sx1 + 36, arch_top),
        (cx1 - 45, arch_top),
        (cx1 + 8, arch_top),
        steps=4
    ))
    outer.extend(cubic_to_tt_pts(
        (cx1 + 8, arch_top),
        (mx1 - 36, arch_top),
        (mx1, y_top - 42),
        (mx1, y_crotch + 30),
        steps=4
    ))
    # Transition across middle stem to second outer arch
    outer.extend(cubic_to_tt_pts(
        (mx1, y_crotch + 30),
        (mx1 + 36, arch_top),
        (cx2 - 45, arch_top),
        (cx2 + 8, arch_top),
        steps=4
    ))
    outer.extend(cubic_to_tt_pts(
        (cx2 + 8, arch_top),
        (rx1 - 36, arch_top),
        (rx1, y_top - 42),
        (rx1, y_crotch),
        steps=4
    ))
    outer.extend([
        (rx1, y_bot, True),
        (rx0, y_bot, True),
        (rx0, y_crotch, True),
    ])
    # Second inner arch
    outer.extend(cubic_to_tt_pts(
        (rx0, y_crotch),
        (rx0, y_top - 58),
        (rx0 - 30, arch_in_top),
        (cx2 + 8, arch_in_top),
        steps=4
    ))
    outer.extend(cubic_to_tt_pts(
        (cx2 + 8, arch_in_top),
        (mx1 + 18, arch_in_top),
        (mx1, y_crotch + 10),
        (mx1, y_crotch - 40),
        steps=4
    ))
    outer.extend([
        (mx1, y_bot, True),
        (mx0, y_bot, True),
        (mx0, y_crotch, True),
    ])
    # First inner arch
    outer.extend(cubic_to_tt_pts(
        (mx0, y_crotch),
        (mx0, y_top - 58),
        (mx0 - 30, arch_in_top),
        (cx1 + 8, arch_in_top),
        steps=4
    ))
    outer.extend(cubic_to_tt_pts(
        (cx1 + 8, arch_in_top),
        (sx1 + 18, arch_in_top),
        (sx1, y_crotch + 10),
        (sx1, y_crotch - 40),
        steps=4
    ))
    outer.append((sx1, y_bot, True))
    return [enforce_winding(pt_clean(outer), is_hole=False)]


def make_u(x_left, x_right, y_bot=0, y_top=XH):
    """Construct 'u': rotated 'n' with crisp right stem foot."""
    # Simply rotate make_arch_stem(has_ascender=False) by 180 degrees around midpoint!
    contours = make_arch_stem(x_left, x_right, y_bot, y_top, has_ascender=False)
    cx = 0.5 * (x_left + x_right)
    cy = 0.5 * (y_bot + y_top)
    out = []
    for c in contours:
        rotated = [(2 * cx - x, 2 * cy - y, on) for x, y, on in c]
        out.append(enforce_winding(pt_clean(rotated), is_hole=False))
    return out


# ==============================================================================
# Glyph Definitions (ASCII 0x20 .. 0x7E)
# Returns dict: codepoint -> (name, advance_width, [contours])
# ==============================================================================
def build_glyphs():
    glyphs = {}

    def add(cp, name, adv, contours):
        glyphs[cp] = (name, int(round(adv)), contours)

    dW = SW - 40
    dH = SH - 37

    # .notdef (glyph 0): hollow box
    nd_r = 440 + int(dW * 0.8)
    notdef_outer = rect_contour(60, 0, nd_r, CAP, is_hole=False)
    notdef_inner = rect_contour(60 + SW, SH, nd_r - SW, CAP - SH, is_hole=True)
    glyphs[0] = (".notdef", 500 + int(dW * 0.8), [notdef_outer, notdef_inner])

    # 0x20 space
    add(0x20, "space", 260 + int(dW * 0.35), [])

    # --------------------------------------------------------------------------
    # Lowercase a-z (exact metrics matched to reference image at SW=40, SH=37)
    # --------------------------------------------------------------------------
    # 'a'
    def glyph_a():
        x0, x1 = 56, 448 + int(dW * 0.85)
        sx0, sx1 = x1 - SW, x1
        bar_y_top = 294 + int(dH * 0.55)
        bar_y_bot = bar_y_top - SH
        arch_top_cx = 0.5 * (x0 + x1) + 12
        outer = []
        outer.extend(cubic_to_tt_pts(
            (x0 + 28, 412),
            (x0 + 82, XH + OV),
            (sx1 - 125 - int(dW * 0.3), XH + OV),
            (arch_top_cx, XH + OV),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (arch_top_cx, XH + OV),
            (sx1 - 45 - int(dW * 0.2), XH + OV),
            (sx1, 455),
            (sx1, 345),
            steps=4
        ))
        outer.extend([
            (sx1, 0, True),
            (sx0, 0, True),
            (sx0, 58, True),
        ])
        cx_b = 0.5 * (x0 + sx0)
        outer.extend(cubic_to_tt_pts(
            (sx0, 58),
            (sx0 - 45, -OV),
            (cx_b + 30, -OV),
            (cx_b - 10, -OV),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx_b - 10, -OV),
            (x0 + 25, -OV),
            (x0, 50),
            (x0, 140),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (x0, 140),
            (x0, 245),
            (x0 + 48 + int(dW * 0.25), bar_y_top),
            (sx0, bar_y_top),
            steps=4
        ))
        outer.append((sx0, 345, True))
        outer.extend(cubic_to_tt_pts(
            (sx0, 345),
            (sx0, 428 - int(dH * 0.35)),
            (sx0 - 38, XH + OV - SH),
            (arch_top_cx - 4, XH + OV - SH),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (arch_top_cx - 4, XH + OV - SH),
            (sx0 - 115, XH + OV - SH),
            (x0 + 52 + SW, 435),
            (x0 + 14 + SW, 385),
            steps=4
        ))
        outer = enforce_winding(pt_clean(outer), is_hole=False)

        ix0 = x0 + SW
        inner = []
        inner.extend(cubic_to_tt_pts(
            (sx0, bar_y_bot),
            (ix0 + 40, bar_y_bot),
            (ix0, 225),
            (ix0, 140),
            steps=4
        ))
        inner.extend(cubic_to_tt_pts(
            (ix0, 140),
            (ix0, 68),
            (ix0 + 35, SH - OV),
            (cx_b - 5, SH - OV),
            steps=4
        ))
        inner.extend(cubic_to_tt_pts(
            (cx_b - 5, SH - OV),
            (cx_b + 38, SH - OV),
            (sx0 - 32, 32),
            (sx0, 92),
            steps=4
        ))
        inner = enforce_winding(pt_clean(inner), is_hole=True)
        return [outer, inner]

    add(ord('a'), "a", 510 + int(dW * 0.9), glyph_a())

    # 'b'
    add(ord('b'), "b", 574 + int(dW * 0.9), make_round_bowl_with_stem(62, 524 + int(dW * 0.85), 0, ASC, 0, XH, 'left'))

    # 'c'
    def glyph_c():
        cx, cy = 285 + int(dW * 0.42), 0.5 * XH
        rx_out, ry_out = 235 + int(dW * 0.42), 0.5 * XH + OV
        rx_in, ry_in = rx_out - SW, ry_out - SH
        outer = ellipse_arc_tt_pts(cx, cy, rx_out, ry_out, 38.0, 322.0, 36.0)
        outer.append((cx + rx_out * math.cos(math.radians(322.0)),
                      cy + ry_out * math.sin(math.radians(322.0)), True))
        outer.append((cx + rx_in * math.cos(math.radians(318.0)),
                      cy + ry_in * math.sin(math.radians(318.0)), True))
        outer.extend(ellipse_arc_tt_pts(cx, cy, rx_in, ry_in, 318.0, 42.0, 36.0))
        outer.append((cx + rx_in * math.cos(math.radians(42.0)),
                      cy + ry_in * math.sin(math.radians(42.0)), True))
        outer.append((cx + rx_out * math.cos(math.radians(38.0)),
                      cy + ry_out * math.sin(math.radians(38.0)), True))
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('c'), "c", 520 + int(dW * 0.85), glyph_c())

    # 'd'
    add(ord('d'), "d", 574 + int(dW * 0.9), make_round_bowl_with_stem(50, 512 + int(dW * 0.85), 0, ASC, 0, XH, 'right'))

    # 'e'
    def glyph_e():
        x0, x1 = 50, 554 + int(dW * 0.85)
        cx = 0.5 * (x0 + x1)
        cy = 0.5 * XH
        rx_out, ry_out = 0.5 * (x1 - x0), 0.5 * XH + OV
        rx_in, ry_in = rx_out - SW, ry_out - SH
        bar_top = 278 + int(dH * 0.35)
        bar_bot = bar_top - SH

        s_in_top = max(-0.98, min(0.98, (bar_top - cy) / ry_in))
        ang_in_top = math.degrees(math.asin(s_in_top))
        s_out_bot = max(-0.98, min(0.98, (bar_bot - cy) / ry_out))
        ang_out_bot = math.degrees(math.asin(s_out_bot))

        s_in_bot = max(-0.98, min(0.98, (bar_bot - cy) / ry_in))
        ang_in_bot = 180.0 - math.degrees(math.asin(s_in_bot))

        outer = []
        outer.extend(ellipse_arc_tt_pts(cx, cy, rx_out, ry_out, 322.0, ang_out_bot, 38.0))
        outer.append((cx + rx_out * math.cos(math.radians(ang_out_bot)), bar_bot, True))
        outer.append((cx + rx_in * math.cos(math.radians(ang_in_bot)), bar_bot, True))
        outer.extend(ellipse_arc_tt_pts(cx, cy, rx_in, ry_in, ang_in_bot, 318.0, 38.0))
        outer.append((cx + rx_in * math.cos(math.radians(318.0)),
                      cy + ry_in * math.sin(math.radians(318.0)), True))
        outer.append((cx + rx_out * math.cos(math.radians(322.0)),
                      cy + ry_out * math.sin(math.radians(322.0)), True))
        outer = enforce_winding(pt_clean(outer), is_hole=False)

        ang_in_left = 180.0 - ang_in_top
        inner = ellipse_arc_tt_pts(cx, cy, rx_in, ry_in, ang_in_top, ang_in_left, 38.0)
        inner.append((cx + rx_in * math.cos(math.radians(ang_in_left)), bar_top, True))
        inner = enforce_winding(pt_clean(inner), is_hole=True)
        return [outer, inner]

    add(ord('e'), "e", 604 + int(dW * 0.9), glyph_e())

    # 'f'
    def glyph_f():
        sx0 = 98 + int(dW * 0.15)
        sx1 = sx0 + SW
        bar_top, bar_bot = XH, XH - SH
        hook_mid = 228 + int(dW * 0.65)
        hook_r = 292 + int(dW * 0.7)
        bar_r = 280 + int(dW * 0.65)
        y_in_join = min(650, ASC + OV - SH - 20)
        outer = [
            (sx0, 0, True),
            (sx0, bar_bot, True),
            (22, bar_bot, True),
            (22, bar_top, True),
            (sx0, bar_top, True),
            (sx0, 595, True),
        ]
        outer.extend(cubic_to_tt_pts(
            (sx0, 595),
            (sx0, ASC + OV),
            (sx0 + 50, ASC + OV),
            (hook_mid, ASC + OV),
            steps=4
        ))
        outer.extend([
            (hook_r, ASC + OV - 6, True),
            (hook_r - 6, ASC + OV - SH - 4, True),
            (hook_mid + 2, ASC + OV - SH, True),
        ])
        outer.extend(cubic_to_tt_pts(
            (hook_mid + 2, ASC + OV - SH),
            (sx1 + 18, ASC + OV - SH),
            (sx1, y_in_join + 20),
            (sx1, min(595, y_in_join)),
            steps=4
        ))
        outer.extend([
            (sx1, bar_top, True),
            (bar_r, bar_top, True),
            (bar_r, bar_bot, True),
            (sx1, bar_bot, True),
            (sx1, 0, True),
        ])
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('f'), "f", 325 + int(dW * 0.7), glyph_f())

    # 'g'
    def glyph_g():
        x0, x1 = 50, 512 + int(dW * 0.85)
        sx0, sx1 = x1 - SW, x1
        cy = 0.5 * XH
        ry_out = 0.5 * XH + OV
        ry_in = ry_out - SH
        rx_out = (sx1 - x0) * 0.54
        cx = x0 + rx_out
        rx_in = rx_out - SW

        dx_join = max(-0.98, min(0.98, (sx0 - cx) / rx_out))
        ang_top = math.degrees(math.acos(dx_join))
        dx_in = max(-0.98, min(0.98, (sx0 - cx) / rx_in))
        ang_in_top = math.degrees(math.acos(dx_in))
        cx_tail = 285 + int(dW * 0.45)

        outer = []
        outer.extend(cubic_to_tt_pts(
            (x0 + 42, -135),
            (x0 + 100, DESC - OV),
            (cx + 15, DESC - OV),
            (cx_tail, DESC - OV),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx_tail, DESC - OV),
            (sx1 - 35, DESC - OV),
            (sx1, -135),
            (sx1, -45),
            steps=4
        ))
        outer.extend([
            (sx1, XH, True),
            (sx0, XH, True),
        ])
        y_join_top = cy + ry_out * math.sin(math.radians(ang_top))
        outer.append((sx0, y_join_top, True))
        outer.extend(ellipse_arc_tt_pts(cx, cy, rx_out, ry_out, ang_top, 360.0 - ang_top, 40.0))
        y_join_bot = cy - ry_out * math.sin(math.radians(ang_top))
        outer.append((sx0, y_join_bot, True))
        outer.append((sx0, -45, True))
        outer.extend(cubic_to_tt_pts(
            (sx0, -45),
            (sx0, -115),
            (sx0 - 30, DESC - OV + SH),
            (cx_tail, DESC - OV + SH),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx_tail, DESC - OV + SH),
            (cx + 10, DESC - OV + SH),
            (x0 + 115, DESC - OV + SH),
            (x0 + 68, -108),
            steps=4
        ))
        outer = enforce_winding(pt_clean(outer), is_hole=False)

        inner = ellipse_arc_tt_pts(cx, cy, rx_in, ry_in, ang_in_top, 360.0 - ang_in_top, 40.0)
        y_in_bot = cy - ry_in * math.sin(math.radians(ang_in_top))
        inner.append((sx0, y_in_bot, True))
        inner = enforce_winding(pt_clean(inner), is_hole=True)
        return [outer, inner]

    add(ord('g'), "g", 574 + int(dW * 0.9), glyph_g())

    # 'h'
    add(ord('h'), "h", 528 + int(dW * 0.9), make_arch_stem(68, 460 + int(dW * 0.85), 0, XH, has_ascender=True, y_asc=ASC))

    # 'i'
    def glyph_i():
        x0, x1 = 76, 76 + SW
        stem = rect_contour(x0, 0, x1, XH)
        dot_h = int(44 + dW * 0.72)
        dot_pad = 2 if dW == 0 else 0
        dot = rect_contour(x0 - dot_pad, T_ASC - dot_h, x1 + dot_pad, T_ASC)
        return [stem, dot]

    add(ord('i'), "i", 192 + int(dW * 0.65), glyph_i())

    # 'j'
    def glyph_j():
        sx0 = 140 + int(dW * 0.55)
        sx1 = sx0 + SW
        dot_h = int(44 + dW * 0.72)
        dot_pad = 2 if dW == 0 else 0
        dot = rect_contour(sx0 - dot_pad, T_ASC - dot_h, sx1 + dot_pad, T_ASC)
        hook = [
            (sx1, XH, True),
            (sx0, XH, True),
            (sx0, -85, True),
        ]
        hook.extend(cubic_to_tt_pts(
            (sx0, -85),
            (sx0, -145),
            (sx0 - 25, DESC - OV + SH),
            (25, DESC - OV + SH),
            steps=4
        ))
        hook.extend([
            (18, DESC - OV + 4, True),
            (40, DESC - OV, True),
        ])
        hook.extend(cubic_to_tt_pts(
            (40, DESC - OV),
            (sx1 - 22, DESC - OV),
            (sx1, -140),
            (sx1, -85),
            steps=4
        ))
        return [enforce_winding(pt_clean(hook), is_hole=False), dot]

    add(ord('j'), "j", 255 + int(dW * 0.9), glyph_j())

    # 'k'
    def glyph_k():
        sx0, sx1 = 62, 62 + SW
        x_top_r = 458 + int(dW * 0.9)
        x_bot_r = 472 + int(dW * 0.9)
        arm_w_x = int(SW * 1.3)
        arm_top_a = (x_top_r - arm_w_x, XH)
        y_arm_j = 252 + int(dH * 0.45)
        t_arm = v_norm(arm_top_a[0] - sx1, arm_top_a[1] - y_arm_j)
        arm_n = (t_arm[1], -t_arm[0])
        arm_bot_p = (sx1 + SW * arm_n[0], y_arm_j + SW * arm_n[1])
        s_top = (XH - arm_bot_p[1]) / t_arm[1]
        arm_bot_top = (arm_bot_p[0] + s_top * t_arm[0], XH)

        crotch_x = 225 + int(dW * 1.05)
        s_crotch = (crotch_x - arm_bot_p[0]) / t_arm[0]
        crotch_pt = (crotch_x, arm_bot_p[1] + s_crotch * t_arm[1])
        t_leg = v_norm(x_bot_r - crotch_pt[0], 0 - crotch_pt[1])
        leg_n = (-t_leg[1], t_leg[0])
        leg_bot_p = (crotch_pt[0] - SW * leg_n[0], crotch_pt[1] - SW * leg_n[1])
        u_bot_r = (0 - crotch_pt[1]) / t_leg[1]
        leg_r_bot = (crotch_pt[0] + u_bot_r * t_leg[0], 0)
        u_bot_l = (0 - leg_bot_p[1]) / t_leg[1]
        leg_l_bot = (leg_bot_p[0] + u_bot_l * t_leg[0], 0)
        arm_leg_join = line_intersect(arm_bot_p, t_arm, leg_bot_p, t_leg)[0]
        s_arm_stem = (sx1 - arm_bot_p[0]) / t_arm[0]
        arm_stem_pt = (sx1, arm_bot_p[1] + s_arm_stem * t_arm[1])

        outer = [
            (sx0, 0, True),
            (sx0, ASC, True),
            (sx1, ASC, True),
            (sx1, y_arm_j, True),
            arm_top_a + (True,),
            arm_bot_top + (True,),
            crotch_pt + (True,),
            leg_r_bot + (True,),
            leg_l_bot + (True,),
            arm_leg_join + (True,),
            arm_stem_pt + (True,),
            (sx1, 0, True),
        ]
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('k'), "k", 516 + int(dW * 0.9), glyph_k())

    # 'l'
    add(ord('l'), "l", 192 + int(dW * 0.65), [rect_contour(76, 0, 76 + SW, ASC)])

    # 'm'
    add(ord('m'), "m", 780 + int(dW * 1.75), make_double_arch_m(68, 712 + int(dW * 1.65), 0, XH))

    # 'n'
    add(ord('n'), "n", 528 + int(dW * 0.9), make_arch_stem(68, 460 + int(dW * 0.85), 0, XH, has_ascender=False))

    # 'o'
    def glyph_o():
        cx, cy = 299 + int(dW * 0.45), 0.5 * XH
        rx_out, ry_out = 246 + int(dW * 0.45), 0.5 * XH + OV
        return [
            ellipse_contour(cx, cy, rx_out, ry_out, is_hole=False),
            ellipse_contour(cx, cy, rx_out - SW, ry_out - SH, is_hole=True),
        ]

    add(ord('o'), "o", 598 + int(dW * 0.9), glyph_o())

    # 'p'
    add(ord('p'), "p", 574 + int(dW * 0.9), make_round_bowl_with_stem(62, 524 + int(dW * 0.85), DESC, XH, 0, XH, 'left'))

    # 'q'
    add(ord('q'), "q", 574 + int(dW * 0.9), make_round_bowl_with_stem(50, 512 + int(dW * 0.85), DESC, XH, 0, XH, 'right'))

    # 'r'
    def glyph_r():
        sx0, sx1 = 68, 68 + SW
        rx1 = 292 + int(dW * 0.7)
        outer = [
            (sx0, 0, True),
            (sx0, XH, True),
            (sx1, XH, True),
            (sx1, 418, True),
        ]
        outer.extend(cubic_to_tt_pts(
            (sx1, 418),
            (sx1 + 35, XH + OV),
            (rx1 - 55, XH + OV),
            (rx1, XH + OV - 8),
            steps=4
        ))
        outer.extend([
            (rx1 - 12, XH + OV - SH - 8, True),
        ])
        outer.extend(cubic_to_tt_pts(
            (rx1 - 12, XH + OV - SH - 8),
            (rx1 - 55, XH + OV - SH),
            (sx1 + 20, XH + OV - SH),
            (sx1, 360),
            steps=4
        ))
        outer.append((sx1, 0, True))
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('r'), "r", 305 + int(dW * 0.7), glyph_r())

    # 's'
    def glyph_s():
        x0, x1 = 50, 442 + int(dW * 0.85)
        cx = 0.5 * (x0 + x1)
        x_l = x0 + HSW + 6
        x_r = x1 - HSW - 2
        c1 = ((x1 - HSW - 4, 428), (x1 - HSW - 45, XH + OV - HSH), (cx + 45, XH + OV - HSH), (cx - 5, XH + OV - HSH))
        c2 = ((cx - 5, XH + OV - HSH), (x_l + 22, XH + OV - HSH), (x_l, 440), (x_l, 378))
        c3 = ((x_l, 378), (x_l, 295), (cx - 35, 278), (cx + 8, 256))
        c4 = ((cx + 8, 256), (cx + 62, 232), (x_r, 212), (x_r, 125))
        c5 = ((x_r, 125), (x_r, 42), (x1 - HSW - 45, -OV + HSH), (cx + 4, -OV + HSH))
        c6 = ((cx + 4, -OV + HSH), (x0 + HSW + 42, -OV + HSH), (x0 + HSW + 6, 25), (x0 + HSW - 4, 66))
        return [stroke_cubic_chain([c1, c2, c3, c4, c5, c6], hwx=HSW, hwy=HSH, samples_per_seg=6)]

    add(ord('s'), "s", 492 + int(dW * 0.85), glyph_s())

    # 't'
    def glyph_t():
        sx0 = 92 + int(dW * 0.15)
        sx1 = sx0 + SW
        bar_top, bar_bot = XH, XH - SH
        bar_r = 286 + int(dW * 0.65)
        rx_tip = 298 + int(dW * 0.65)
        hook_mid = 235 + int(dW * 0.55)
        outer = [
            (sx0, bar_top, True),
            (sx0, T_ASC, True),
            (sx1, T_ASC, True),
            (sx1, bar_top, True),
            (bar_r, bar_top, True),
            (bar_r, bar_bot, True),
            (sx1, bar_bot, True),
            (sx1, 92, True),
        ]
        outer.extend(cubic_to_tt_pts(
            (sx1, 92),
            (sx1, 25),
            (sx1 + 25, -OV + SH),
            (hook_mid, -OV + SH),
            steps=4
        ))
        outer.extend([
            (rx_tip, -OV + SH + 4, True),
            (rx_tip, -OV + 6, True),
            (hook_mid, -OV, True),
        ])
        outer.extend(cubic_to_tt_pts(
            (hook_mid, -OV),
            (sx0 + 25, -OV),
            (sx0, 28),
            (sx0, 92),
            steps=4
        ))
        outer.extend([
            (sx0, bar_bot, True),
            (18, bar_bot, True),
            (18, bar_top, True),
        ])
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('t'), "t", 338 + int(dW * 0.7), glyph_t())

    # 'u'
    add(ord('u'), "u", 528 + int(dW * 0.9), make_u(68, 460 + int(dW * 0.85), 0, XH))

    # 'v'
    def glyph_v():
        x0, x1 = 24, 500 + int(dW * 0.85)
        cx = 0.5 * (x0 + x1)
        vw = SW * 0.50
        tx, ty = v_norm(cx - vw - x0, -XH)
        h_slice = SW / abs(ty)
        outer = [
            (x0, XH, True),
            (x0 + h_slice, XH, True),
            (cx, h_slice * 0.65, True),
            (x1 - h_slice, XH, True),
            (x1, XH, True),
            (cx + vw, 0, True),
            (cx - vw, 0, True),
        ]
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('v'), "v", 524 + int(dW * 0.85), glyph_v())

    # 'w'
    def glyph_w():
        x0, x1 = 26, 698 + int(dW * 1.55)
        cx = 0.5 * (x0 + x1)
        vx1 = x0 + 0.25 * (x1 - x0)
        vx2 = x0 + 0.75 * (x1 - x0)
        vw = SW * 0.475
        t1 = v_norm(vx1 - vw - x0, -XH)
        hs = SW / abs(t1[1])
        outer = [
            (x0, XH, True),
            (x0 + hs, XH, True),
            (vx1, hs * 0.68, True),
            (cx - vw, XH, True),
            (cx + vw, XH, True),
            (vx2, hs * 0.68, True),
            (x1 - hs, XH, True),
            (x1, XH, True),
            (vx2 + vw, 0, True),
            (vx2 - vw, 0, True),
            (cx, XH - hs * 0.68, True),
            (vx1 + vw, 0, True),
            (vx1 - vw, 0, True),
        ]
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('w'), "w", 724 + int(dW * 1.6), glyph_w())

    # 'x'
    def glyph_x():
        x0, x1 = 31, 479 + int(dW * 0.85)
        tx, ty = v_norm(x1 - x0 - SW, XH)
        hs = SW / abs(ty)
        d_dr = (x1 - hs - x0, -XH)
        d_ur = (x1 - hs - x0, XH)
        top_cross = line_intersect((x0 + hs, XH), d_dr, (x0, 0), d_ur)[0]
        right_cross = line_intersect((x0 + hs, XH), d_dr, (x0 + hs, 0), d_ur)[0]
        bot_cross = line_intersect((x0, XH), d_dr, (x0 + hs, 0), d_ur)[0]
        left_cross = line_intersect((x0, XH), d_dr, (x0, 0), d_ur)[0]
        outer = [
            (x0, XH, True),
            (x0 + hs, XH, True),
            top_cross + (True,),
            (x1 - hs, XH, True),
            (x1, XH, True),
            right_cross + (True,),
            (x1, 0, True),
            (x1 - hs, 0, True),
            bot_cross + (True,),
            (x0 + hs, 0, True),
            (x0, 0, True),
            left_cross + (True,),
        ]
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('x'), "x", 510 + int(dW * 0.85), glyph_x())

    # 'y'
    def glyph_y():
        x0, x1 = 24, 500 + int(dW * 0.85)
        cx = 0.5 * (x0 + x1)
        t_r = v_norm(cx - 12 - x1, -XH)
        hs = SW / abs(t_r[1])
        crotch = line_intersect((x0 + hs, XH), (cx - SW * 0.45 - x0, -XH), (x1 - hs, XH), t_r)[0]
        s_end = (-110 - XH) / t_r[1]
        p_out_hook = (x1 + s_end * t_r[0], -110)
        s_in_end = (-95 - XH) / t_r[1]
        p_in_hook = (x1 - hs + s_in_end * t_r[0], -95)
        l_join = line_intersect((x0, XH), (cx - SW * 0.45 - x0, -XH), (x1 - hs, XH), t_r)[0]

        outer = [
            (x0, XH, True),
            (x0 + hs, XH, True),
            crotch + (True,),
            (x1 - hs, XH, True),
            (x1, XH, True),
            p_out_hook + (True,),
        ]
        outer.extend(cubic_to_tt_pts(
            p_out_hook,
            (p_out_hook[0] - 25, DESC - OV),
            (p_out_hook[0] - 58, DESC - OV),
            (85, DESC - OV),
            steps=4
        ))
        outer.extend([
            (78, DESC - OV + SH - 4, True),
            (108, DESC - OV + SH, True),
        ])
        outer.extend(cubic_to_tt_pts(
            (108, DESC - OV + SH),
            (p_in_hook[0] - 42, DESC - OV + SH),
            (p_in_hook[0] - 18, DESC - OV + SH + 30),
            p_in_hook,
            steps=4
        ))
        outer.append(l_join + (True,))
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('y'), "y", 524 + int(dW * 0.85), glyph_y())

    # 'z'
    def glyph_z():
        x0, x1 = 48, 412 + int(dW * 0.8)
        t_diag = v_norm(x0 - x1, -(XH - SH))
        hs = SW / abs(t_diag[1])
        outer = [
            (x0, XH, True),
            (x1, XH, True),
            (x1, XH - SH, True),
            (x0 + hs, SH, True),
            (x1, SH, True),
            (x1, 0, True),
            (x0, 0, True),
            (x0, SH, True),
            (x1 - hs, XH - SH, True),
            (x0, XH - SH, True),
        ]
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('z'), "z", 460 + int(dW * 0.85), glyph_z())

    # --------------------------------------------------------------------------
    # Numerals 0-9
    # --------------------------------------------------------------------------
    # '0'
    def glyph_0():
        cx, cy = 302.5 + int(dW * 0.45), 0.5 * CAP
        rx_out, ry_out = 252 + int(dW * 0.45), 0.5 * CAP + OV
        return [
            ellipse_contour(cx, cy, rx_out, ry_out, is_hole=False),
            ellipse_contour(cx, cy, rx_out - SW, ry_out - SH, is_hole=True),
        ]

    add(ord('0'), "zero", 605 + int(dW * 0.9), glyph_0())

    # '1'
    def glyph_1():
        sx0 = 198 + int(dW * 0.45)
        sx1 = sx0 + SW
        dx, dy = -152, -148
        tx, ty = v_norm(dx, dy)
        nx, ny = -ty, tx
        p_flag_end = (46, 552)
        p_flag_bot_end = (p_flag_end[0] + SH * nx, p_flag_end[1] + SH * ny)
        s_stem = (sx0 - p_flag_bot_end[0]) / tx
        p_flag_stem = (sx0, p_flag_bot_end[1] + s_stem * ty)
        outer = [
            (sx0, 0, True),
            (sx0, p_flag_stem[1], True),
            p_flag_bot_end + (True,),
            p_flag_end + (True,),
            (sx0, CAP, True),
            (sx1, CAP, True),
            (sx1, 0, True),
        ]
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('1'), "one", 355 + int(dW * 0.75), glyph_1())

    # '2'
    def glyph_2():
        x0, x1 = 61, 509 + int(dW * 0.8)
        cx = 0.5 * (x0 + x1)
        y_join = 492
        hs_exact = 53.0
        for _ in range(4):
            t_d = v_norm((x1 - hs_exact) - x0, y_join - SH)
            hs_exact = SW / abs(t_d[1])
        x_top_in = x1 - hs_exact

        outer = [
            (x0, 0, True),
            (x0, SH, True),
            (x_top_in, y_join, True),
        ]
        outer.extend(cubic_to_tt_pts(
            (x_top_in, y_join),
            (x_top_in + 18, 522),
            (x1 - SW, 535),
            (x1 - SW, 565),
            steps=3
        ))
        outer.extend(cubic_to_tt_pts(
            (x1 - SW, 565),
            (x1 - SW, 628),
            (cx + 68, CAP + OV - SH),
            (cx, CAP + OV - SH),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx, CAP + OV - SH),
            (x0 + 55 + SW, CAP + OV - SH),
            (x0 + 22 + SW, 608),
            (x0 + 18 + SW, 542),
            steps=4
        ))
        outer.append((x0 + 18, 542, True))
        outer.extend(cubic_to_tt_pts(
            (x0 + 18, 542),
            (x0 + 22, 625),
            (x0 + 60, CAP + OV),
            (cx, CAP + OV),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx, CAP + OV),
            (cx + 80, CAP + OV),
            (x1, CAP + OV),
            (x1, 565),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (x1, 565),
            (x1, 532),
            (x1 - 4, 510),
            (x1, y_join),
            steps=2
        ))
        outer.extend([
            (x0 + hs_exact, SH, True),
            (x1, SH, True),
            (x1, 0, True),
        ])
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('2'), "two", 570 + int(dW * 0.85), glyph_2())

    # '3'
    def glyph_3():
        x0, x1 = 52, 528 + int(dW * 0.85)
        cx = 0.5 * (x0 + x1)
        waist_y = 378
        x_waist_in = cx - int(58 + dW * 0.22)
        outer = [
            (x0 + 36, 565, True),
        ]
        outer.extend(cubic_to_tt_pts(
            (x0 + 36, 565),
            (x0 + 75, CAP + OV),
            (cx + 65, CAP + OV),
            (cx + 12, CAP + OV),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx + 12, CAP + OV),
            (x1 - 55, CAP + OV),
            (x1 - 12, 625),
            (x1 - 12, 535),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (x1 - 12, 535),
            (x1 - 12, 445),
            (x1 - 65, waist_y + 14),
            (cx + 42, waist_y + 6),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx + 42, waist_y + 6),
            (x1 - 45, waist_y - 12),
            (x1, 300),
            (x1, 195),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (x1, 195),
            (x1, 75),
            (x1 - 68, -OV),
            (cx, -OV),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx, -OV),
            (x0 + 62, -OV),
            (x0 + 25, 42),
            (x0 + 6, 108),
            steps=4
        ))
        outer.append((x0 + 4 + SW, 120, True))
        outer.extend(cubic_to_tt_pts(
            (x0 + 4 + SW, 120),
            (x0 + 25 + SW, 62),
            (x0 + 55 + SW, SH - OV),
            (cx, SH - OV),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx, SH - OV),
            (x1 - 52 - SW, SH - OV),
            (x1 - SW, 85),
            (x1 - SW, 195),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (x1 - SW, 195),
            (x1 - SW, 308),
            (x1 - 52 - SW, waist_y - HSH),
            (x_waist_in, waist_y - HSH),
            steps=4
        ))
        outer.extend([
            (x_waist_in, waist_y + HSH, True),
        ])
        outer.extend(cubic_to_tt_pts(
            (x_waist_in, waist_y + HSH),
            (x1 - 55 - SW, waist_y + HSH),
            (x1 - 12 - SW, 455),
            (x1 - 12 - SW, 535),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (x1 - 12 - SW, 535),
            (x1 - 12 - SW, 610),
            (x1 - 45 - SW, CAP + OV - SH),
            (cx + 12, CAP + OV - SH),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx + 12, CAP + OV - SH),
            (x0 + 60 + SW, CAP + OV - SH),
            (x0 + 42 + SW, 608),
            (x0 + 30 + SW, 550),
            steps=4
        ))
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('3'), "three", 580 + int(dW * 0.9), glyph_3())

    # '4'
    def glyph_4():
        x0, x1 = 43, 547 + int(dW * 0.85)
        sx0 = 382 + int(dW * 0.65)
        sx1 = sx0 + SW
        bar_bot = 198
        bar_top = bar_bot + SH
        p_slant_top = (sx0 - 14, CAP)
        p_slant_bot = (x0, bar_bot)
        t_s = v_norm(p_slant_bot[0] - p_slant_top[0], p_slant_bot[1] - p_slant_top[1])
        hs_s = SW / abs(t_s[1])
        s_top = (sx0 - (p_slant_top[0] + hs_s)) / t_s[0]
        tri_top = (sx0, CAP + s_top * t_s[1])
        s_bot = (bar_top - CAP) / t_s[1]
        tri_bot_l = (p_slant_top[0] + hs_s + s_bot * t_s[0], bar_top)

        outer = [
            (sx0, 0, True),
            (sx0, bar_bot, True),
            (x0, bar_bot, True),
            (x0, bar_top, True),
            p_slant_top + (True,),
            (sx1, CAP, True),
            (sx1, bar_top, True),
            (x1, bar_top, True),
            (x1, bar_bot, True),
            (sx1, bar_bot, True),
            (sx1, 0, True),
        ]
        inner = [
            tri_top + (True,),
            (sx0, bar_top, True),
            tri_bot_l + (True,),
        ]
        return [
            enforce_winding(pt_clean(outer), is_hole=False),
            enforce_winding(pt_clean(inner), is_hole=True),
        ]

    add(ord('4'), "four", 590 + int(dW * 0.9), glyph_4())

    # '5'
    def glyph_5():
        x0, x1 = 52, 528 + int(dW * 0.85)
        sx0, sx1 = 92, 92 + SW
        cx = 0.5 * (sx0 + x1)
        bowl_top = 442 + int(dH * 0.35)
        outer = [
            (sx0, CAP, True),
            (x1 - 28, CAP, True),
            (x1 - 28, CAP - SH, True),
            (sx1, CAP - SH, True),
            (sx1, 405, True),
        ]
        outer.extend(cubic_to_tt_pts(
            (sx1, 405),
            (sx1 + 48, bowl_top + OV),
            (cx + 42, bowl_top + OV),
            (cx + 12, bowl_top + OV),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx + 12, bowl_top + OV),
            (x1 - 52, bowl_top + OV),
            (x1, 355),
            (x1, 225),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (x1, 225),
            (x1, 95),
            (x1 - 58, -OV),
            (cx, -OV),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx, -OV),
            (x0 + 62, -OV),
            (x0 + 25, 42),
            (x0 + 8, 108),
            steps=4
        ))
        outer.append((x0 + 4 + SW, 122, True))
        outer.extend(cubic_to_tt_pts(
            (x0 + 4 + SW, 122),
            (x0 + 25 + SW, 62),
            (x0 + 55 + SW, SH - OV),
            (cx, SH - OV),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx, SH - OV),
            (x1 - 45 - SW, SH - OV),
            (x1 - SW, 102),
            (x1 - SW, 225),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (x1 - SW, 225),
            (x1 - SW, 342),
            (x1 - 45 - SW, bowl_top + OV - SH),
            (cx + 12, bowl_top + OV - SH),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx + 12, bowl_top + OV - SH),
            (sx1 + 42, bowl_top + OV - SH),
            (sx1 + 12, 378),
            (sx1, 345),
            steps=4
        ))
        outer.extend([
            (sx0, 345, True),
        ])
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('5'), "five", 580 + int(dW * 0.9), glyph_5())

    # '6'
    def glyph_6():
        x0, x1 = 52, 528 + int(dW * 0.85)
        cx = 0.5 * (x0 + x1)
        bowl_top = 432 + int(dH * 0.4)
        cy_b = 0.5 * bowl_top
        rx_out, ry_out = 0.5 * (x1 - x0), 0.5 * bowl_top + OV
        rx_in, ry_in = rx_out - SW, ry_out - SH

        x_tip_in = x1 - 16 - SW
        outer = [
            (x_tip_in, 565, True),
            (x1 - 18, 578, True),
        ]
        outer.extend(cubic_to_tt_pts(
            (x1 - 18, 578),
            (x1 - 55, CAP + OV),
            (cx + 45, CAP + OV),
            (cx + 5, CAP + OV),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx + 5, CAP + OV),
            (x0 + 65, CAP + OV),
            (x0, 520),
            (x0, cy_b),
            steps=5
        ))
        outer.extend(ellipse_arc_tt_pts(cx, cy_b, rx_out, ry_out, 180.0, 490.0, 38.0))
        outer.extend(cubic_to_tt_pts(
            (cx + rx_out * math.cos(math.radians(130.0)), cy_b + ry_out * math.sin(math.radians(130.0))),
            (x0 + SW + 35, 368),
            (x0 + SW, 320),
            (x0 + SW, 265),
            steps=3
        ))
        outer.extend(cubic_to_tt_pts(
            (x0 + SW, 265),
            (x0 + SW, 505),
            (x0 + SW + 55, CAP + OV - SH),
            (cx + 5, CAP + OV - SH),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx + 5, CAP + OV - SH),
            (cx + 42, CAP + OV - SH),
            (x_tip_in - 18, CAP + OV - SH),
            (x_tip_in, 565),
            steps=4
        ))
        outer = enforce_winding(pt_clean(outer), is_hole=False)

        inner = ellipse_contour(cx, cy_b, rx_in, ry_in, is_hole=True)
        return [outer, inner]

    add(ord('6'), "six", 580 + int(dW * 0.9), glyph_6())

    # '7'
    def glyph_7():
        x0, x1 = 48, 496 + int(dW * 0.8)
        x_bot = 152 + int(dW * 0.15)
        t_d = v_norm(x_bot - x1, -(CAP - SH))
        hs = SW / abs(t_d[1])
        outer = [
            (x0, CAP, True),
            (x1, CAP, True),
            (x1, CAP - SH, True),
            (x_bot + hs, 0, True),
            (x_bot, 0, True),
            (x1 - hs, CAP - SH, True),
            (x0, CAP - SH, True),
        ]
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('7'), "seven", 545 + int(dW * 0.85), glyph_7())

    # '8'
    def glyph_8():
        x0, x1 = 63, 511 + int(dW * 0.85)
        cx = 0.5 * (x0 + x1)
        waist_y = 372
        rx_u = 0.5 * (x1 - x0) - 22
        rx_l = 0.5 * (x1 - x0)
        w_out = 118 + int(dW * 0.65)
        top_cy = 536
        bot_cy = 186

        outer = []
        outer.extend(cubic_to_tt_pts(
            (cx - w_out, waist_y),
            (cx - rx_u, waist_y + 42),
            (cx - rx_u, top_cy - 68),
            (cx - rx_u, top_cy),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx - rx_u, top_cy),
            (cx - rx_u, top_cy + 95),
            (cx - rx_u * 0.55, CAP + OV),
            (cx, CAP + OV),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx, CAP + OV),
            (cx + rx_u * 0.55, CAP + OV),
            (cx + rx_u, top_cy + 95),
            (cx + rx_u, top_cy),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx + rx_u, top_cy),
            (cx + rx_u, top_cy - 68),
            (cx + rx_u, waist_y + 42),
            (cx + w_out, waist_y),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx + w_out, waist_y),
            (cx + rx_l, waist_y - 42),
            (cx + rx_l, bot_cy + 72),
            (cx + rx_l, bot_cy),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx + rx_l, bot_cy),
            (cx + rx_l, bot_cy - 108),
            (cx + rx_l * 0.55, -OV),
            (cx, -OV),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx, -OV),
            (cx - rx_l * 0.55, -OV),
            (cx - rx_l, bot_cy - 108),
            (cx - rx_l, bot_cy),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx - rx_l, bot_cy),
            (cx - rx_l, bot_cy + 72),
            (cx - rx_l, waist_y - 42),
            (cx - w_out, waist_y),
            steps=4
        ))
        outer = enforce_winding(pt_clean(outer), is_hole=False)

        top_ry = (CAP + OV - SH) - top_cy
        top_in = ellipse_contour(cx, top_cy, rx_u - SW, top_ry, is_hole=True)
        bot_ry = bot_cy - (SH - OV)
        bot_in = ellipse_contour(cx, bot_cy, rx_l - SW, bot_ry, is_hole=True)
        return [outer, top_in, bot_in]

    add(ord('8'), "eight", 575 + int(dW * 0.9), glyph_8())

    # '9' - 180-deg rotation of '6'
    def glyph_9():
        c6 = glyph_6()
        cx, cy = 290 + int(dW * 0.425), 0.5 * CAP
        out = []
        for idx, c in enumerate(c6):
            rot = [(2 * cx - x, 2 * cy - y, on) for x, y, on in c]
            out.append(enforce_winding(pt_clean(rot), is_hole=(idx > 0)))
        return out

    add(ord('9'), "nine", 580 + int(dW * 0.9), glyph_9())

    # --------------------------------------------------------------------------
    # Uppercase A-Z
    # --------------------------------------------------------------------------
    # 'A'
    def glyph_A():
        x0, x1 = 22, 598 + int(dW * 0.85)
        cx = 0.5 * (x0 + x1)
        vw = SW * 0.48
        bar_bot = 200
        bar_top = bar_bot + SH
        t_l = v_norm(cx - vw - x0, CAP)
        hs = SW / abs(t_l[1])
        apex_in = line_intersect((x0 + hs, 0), t_l, (x1 - hs, 0), (-t_l[0], t_l[1]))[0]
        s_bl = bar_top / t_l[1]
        tri_l = (x0 + hs + s_bl * t_l[0], bar_top)
        tri_r = (2 * cx - tri_l[0], bar_top)
        s_il = bar_bot / t_l[1]
        bot_in_l = (x0 + hs + s_il * t_l[0], bar_bot)
        bot_in_r = (2 * cx - bot_in_l[0], bar_bot)
        outer = [
            (x0, 0, True),
            (cx - vw, CAP, True),
            (cx + vw, CAP, True),
            (x1, 0, True),
            (x1 - hs, 0, True),
            bot_in_r + (True,),
            bot_in_l + (True,),
            (x0 + hs, 0, True),
        ]
        inner = [
            apex_in + (True,),
            tri_r + (True,),
            tri_l + (True,),
        ]
        return [
            enforce_winding(pt_clean(outer), is_hole=False),
            enforce_winding(pt_clean(inner), is_hole=True),
        ]

    add(ord('A'), "A", 620 + int(dW * 0.9), glyph_A())

    # 'B'
    def glyph_B():
        x0, sx1 = 76, 76 + SW
        mid_y = 372
        rx_u = 390 + int(dW * 0.85)
        rx_l = 425 + int(dW * 0.85)
        sh_u = 285 + int(dW * 0.4)
        sh_l = 305 + int(dW * 0.4)
        outer = [
            (x0, 0, True),
            (x0, CAP, True),
            (sh_u, CAP, True),
        ]
        outer.extend(cubic_to_tt_pts(
            (sh_u, CAP),
            (rx_u + 55, CAP),
            (rx_u + 68, mid_y + 165),
            (rx_u + 68, mid_y + 92),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (rx_u + 68, mid_y + 92),
            (rx_u + 68, mid_y + 20),
            (rx_u + 12, mid_y + 5),
            (360 + int(dW * 0.5), mid_y),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (360 + int(dW * 0.5), mid_y),
            (rx_l + 30, mid_y - 5),
            (rx_l + 85, mid_y - 55),
            (rx_l + 85, 178),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (rx_l + 85, 178),
            (rx_l + 85, 45),
            (rx_l + 35, 0),
            (sh_l, 0),
            steps=4
        ))
        outer = enforce_winding(pt_clean(outer), is_hole=False)

        top_h = [
            (sx1, mid_y + HSH, True),
            (sx1, CAP - SH, True),
            (sh_u, CAP - SH, True),
        ]
        top_h.extend(cubic_to_tt_pts(
            (sh_u, CAP - SH),
            (rx_u + 18, CAP - SH),
            (rx_u + 68 - SW, mid_y + 150),
            (rx_u + 68 - SW, mid_y + 92),
            steps=4
        ))
        top_h.extend(cubic_to_tt_pts(
            (rx_u + 68 - SW, mid_y + 92),
            (rx_u + 68 - SW, mid_y + HSH + 12),
            (rx_u, mid_y + HSH),
            (295 + int(dW * 0.4), mid_y + HSH),
            steps=4
        ))
        top_h = enforce_winding(pt_clean(top_h), is_hole=True)

        bot_h = [
            (sx1, SH, True),
            (sx1, mid_y - HSH, True),
            (sh_l, mid_y - HSH, True),
        ]
        bot_h.extend(cubic_to_tt_pts(
            (sh_l, mid_y - HSH),
            (rx_l + 10, mid_y - HSH),
            (rx_l + 85 - SW, mid_y - 68),
            (rx_l + 85 - SW, 178),
            steps=4
        ))
        bot_h.extend(cubic_to_tt_pts(
            (rx_l + 85 - SW, 178),
            (rx_l + 85 - SW, 65),
            (rx_l + 10, SH),
            (sh_l, SH),
            steps=4
        ))
        bot_h = enforce_winding(pt_clean(bot_h), is_hole=True)
        return [outer, top_h, bot_h]

    add(ord('B'), "B", 575 + int(dW * 0.9), glyph_B())

    # 'C'
    def glyph_C():
        cx, cy = 382 + int(dW * 0.42), 0.5 * CAP
        rx_out, ry_out = 332 + int(dW * 0.42), 0.5 * CAP + OV
        rx_in, ry_in = rx_out - SW, ry_out - SH
        outer = ellipse_arc_tt_pts(cx, cy, rx_out, ry_out, 36.0, 324.0, 36.0)
        outer.append((cx + rx_out * math.cos(math.radians(324.0)),
                      cy + ry_out * math.sin(math.radians(324.0)), True))
        outer.append((cx + rx_in * math.cos(math.radians(320.0)),
                      cy + ry_in * math.sin(math.radians(320.0)), True))
        outer.extend(ellipse_arc_tt_pts(cx, cy, rx_in, ry_in, 320.0, 40.0, 36.0))
        outer.append((cx + rx_in * math.cos(math.radians(40.0)),
                      cy + ry_in * math.sin(math.radians(40.0)), True))
        outer.append((cx + rx_out * math.cos(math.radians(36.0)),
                      cy + ry_out * math.sin(math.radians(36.0)), True))
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('C'), "C", 685 + int(dW * 0.85), glyph_C())

    # 'D'
    def glyph_D():
        x0, sx1 = 76, 76 + SW
        sh_x = 285 + int(dW * 0.4)
        rx_max = 620 + int(dW * 0.85)
        outer = [
            (x0, 0, True),
            (x0, CAP, True),
            (sh_x, CAP, True),
        ]
        outer.extend(cubic_to_tt_pts(
            (sh_x, CAP),
            (515 + int(dW * 0.7), CAP),
            (rx_max, 560),
            (rx_max, 0.5 * CAP),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (rx_max, 0.5 * CAP),
            (rx_max, 140),
            (515 + int(dW * 0.7), 0),
            (sh_x, 0),
            steps=4
        ))
        outer = enforce_winding(pt_clean(outer), is_hole=False)

        inner = [
            (sx1, SH, True),
            (sx1, CAP - SH, True),
            (sh_x, CAP - SH, True),
        ]
        inner.extend(cubic_to_tt_pts(
            (sh_x, CAP - SH),
            (490 + int(dW * 0.6), CAP - SH),
            (rx_max - SW, 535),
            (rx_max - SW, 0.5 * CAP),
            steps=4
        ))
        inner.extend(cubic_to_tt_pts(
            (rx_max - SW, 0.5 * CAP),
            (rx_max - SW, 165),
            (490 + int(dW * 0.6), SH),
            (sh_x, SH),
            steps=4
        ))
        inner = enforce_winding(pt_clean(inner), is_hole=True)
        return [outer, inner]

    add(ord('D'), "D", 680 + int(dW * 0.9), glyph_D())

    # 'E'
    def glyph_E():
        x0, sx1 = 76, 76 + SW
        r_top, r_mid, r_bot = 492 + int(dW * 0.75), 465 + int(dW * 0.75), 502 + int(dW * 0.75)
        mid_b, mid_t = 342, 342 + SH
        return [poly_contour([
            (x0, 0), (x0, CAP), (r_top, CAP), (r_top, CAP - SH),
            (sx1, CAP - SH), (sx1, mid_t), (r_mid, mid_t), (r_mid, mid_b),
            (sx1, mid_b), (sx1, SH), (r_bot, SH), (r_bot, 0),
        ])]

    add(ord('E'), "E", 550 + int(dW * 0.8), glyph_E())

    # 'F'
    def glyph_F():
        x0, sx1 = 76, 76 + SW
        r_top, r_mid = 482 + int(dW * 0.75), 445 + int(dW * 0.75)
        mid_b, mid_t = 342, 342 + SH
        return [poly_contour([
            (x0, 0), (x0, CAP), (r_top, CAP), (r_top, CAP - SH),
            (sx1, CAP - SH), (sx1, mid_t), (r_mid, mid_t), (r_mid, mid_b),
            (sx1, mid_b), (sx1, 0),
        ])]

    add(ord('F'), "F", 525 + int(dW * 0.8), glyph_F())

    # 'G'
    def glyph_G():
        cx, cy = 385 + int(dW * 0.42), 0.5 * CAP
        rx_out, ry_out = 335 + int(dW * 0.42), 0.5 * CAP + OV
        rx_in, ry_in = rx_out - SW, ry_out - SH
        bar_y = 335
        bar_x0 = 420 + int(dW * 0.45)
        ang_top = 34.0
        ang_in_top = 38.0
        outer = ellipse_arc_tt_pts(cx, cy, rx_out, ry_out, ang_top, 358.0, 36.0)
        outer.extend([
            (cx + rx_out, bar_y, True),
            (bar_x0, bar_y, True),
            (bar_x0, bar_y - SH, True),
            (cx + rx_in, bar_y - SH, True),
        ])
        s_bar = max(-0.98, min(0.98, ((bar_y - SH) - cy) / ry_in))
        ang_bar_in = 360.0 + math.degrees(math.asin(s_bar))
        outer.extend(ellipse_arc_tt_pts(cx, cy, rx_in, ry_in, ang_bar_in, ang_in_top, 36.0))
        outer.append((cx + rx_in * math.cos(math.radians(ang_in_top)),
                      cy + ry_in * math.sin(math.radians(ang_in_top)), True))
        outer.append((cx + rx_out * math.cos(math.radians(ang_top)),
                      cy + ry_out * math.sin(math.radians(ang_top)), True))
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('G'), "G", 745 + int(dW * 0.85), glyph_G())

    # 'H'
    def glyph_H():
        x0, x1 = 76, 616 + int(dW * 0.85)
        sx1, rx0 = x0 + SW, x1 - SW
        mid_b, mid_t = 342, 342 + SH
        return [poly_contour([
            (x0, 0), (x0, CAP), (sx1, CAP), (sx1, mid_t),
            (rx0, mid_t), (rx0, CAP), (x1, CAP), (x1, 0),
            (rx0, 0), (rx0, mid_b), (sx1, mid_b), (sx1, 0),
        ])]

    add(ord('H'), "H", 692 + int(dW * 0.9), glyph_H())

    # 'I'
    add(ord('I'), "I", 216 + int(dW * 0.65), [rect_contour(88, 0, 88 + SW, CAP)])

    # 'J'
    def glyph_J():
        rx0 = 348 + int(dW * 0.55)
        rx1 = rx0 + SW
        cx_hook = 182 + int(dW * 0.3)
        outer = [
            (rx1, CAP, True),
            (rx0, CAP, True),
            (rx0, 175, True),
        ]
        outer.extend(cubic_to_tt_pts(
            (rx0, 175),
            (rx0, 62),
            (rx0 - 38, SH - OV),
            (cx_hook, SH - OV),
            steps=4
        ))
        outer.extend(cubic_to_tt_pts(
            (cx_hook, SH - OV),
            (122, SH - OV),
            (85, 58),
            (68, 108),
            steps=3
        ))
        outer.append((30, 92, True))
        outer.extend(cubic_to_tt_pts(
            (30, 92),
            (52, 22),
            (108, -OV),
            (cx_hook, -OV),
            steps=3
        ))
        outer.extend(cubic_to_tt_pts(
            (cx_hook, -OV),
            (315 + int(dW * 0.45), -OV),
            (rx1, 68),
            (rx1, 175),
            steps=4
        ))
        return [enforce_winding(pt_clean(outer), is_hole=False)]

    add(ord('J'), "J", 464 + int(dW * 0.8), glyph_J())

    # 'K'
    def glyph_K():
        x0, sx1 = 76, 76 + SW
        x_tr, x_br = 548 + int(dW * 0.85), 568 + int(dW * 0.85)
        arm_w_x = int(SW * 1.35)
        t_arm = v_norm(x_tr - arm_w_x - sx1, CAP - 325)
        arm_n = (t_arm[1], -t_arm[0])
        arm_bot_p = (sx1 + SW * arm_n[0], 325 + SW * arm_n[1])
        s_top = (CAP - arm_bot_p[1]) / t_arm[1]
        arm_bot_top = (arm_bot_p[0] + s_top * t_arm[0], CAP)
        crotch_x = 255 + int(dW * 1.0)
        s_crotch = (crotch_x - arm_bot_p[0]) / t_arm[0]
        crotch = (crotch_x, arm_bot_p[1] + s_crotch * t_arm[1])
        t_leg = v_norm(x_br - crotch[0], -crotch[1])
        leg_n = (-t_leg[1], t_leg[0])
        leg_bot_p = (crotch[0] - SW * leg_n[0], crotch[1] - SW * leg_n[1])
        u_r = -crotch[1] / t_leg[1]
        u_l = -leg_bot_p[1] / t_leg[1]
        arm_leg_join = line_intersect(arm_bot_p, t_arm, leg_bot_p, t_leg)[0]
        s_arm_stem = (sx1 - arm_bot_p[0]) / t_arm[0]
        arm_stem_pt = (sx1, arm_bot_p[1] + s_arm_stem * t_arm[1])
        return [poly_contour([
            (x0, 0), (x0, CAP), (sx1, CAP), (sx1, 325),
            (x_tr - arm_w_x, CAP), arm_bot_top, crotch,
            (crotch[0] + u_r * t_leg[0], 0),
            (leg_bot_p[0] + u_l * t_leg[0], 0),
            arm_leg_join,
            arm_stem_pt,
            (sx1, 0),
        ])]

    add(ord('K'), "K", 605 + int(dW * 0.9), glyph_K())

    # 'L'
    def glyph_L():
        x0, sx1 = 76, 76 + SW
        return [poly_contour([
            (x0, 0), (x0, CAP), (sx1, CAP), (sx1, SH), (465 + int(dW * 0.65), SH), (465 + int(dW * 0.65), 0)
        ])]

    add(ord('L'), "L", 495 + int(dW * 0.7), glyph_L())

    # 'M'
    def glyph_M():
        x0, x1 = 76, 744 + int(dW * 1.5)
        cx = 0.5 * (x0 + x1)
        sx1, rx0 = x0 + SW, x1 - SW
        diag_w = int(SW * 1.2)
        vw = int(SW * 0.55)
        y_mid_in = 615 - int(dW * 1.35)
        return [poly_contour([
            (x0, 0), (x0, CAP), (x0 + diag_w, CAP),
            (cx, 62),
            (x1 - diag_w, CAP), (x1, CAP), (x1, 0),
            (rx0, 0), (rx0, y_mid_in),
            (cx + vw, 0), (cx - vw, 0),
            (sx1, y_mid_in), (sx1, 0),
        ])]

    add(ord('M'), "M", 820 + int(dW * 1.55), glyph_M())

    # 'N'
    def glyph_N():
        x0, x1 = 76, 620 + int(dW * 1.0)
        sx1, rx0 = x0 + SW, x1 - SW
        diag_w = int(SW * 1.2)
        return [poly_contour([
            (x0, 0), (x0, CAP), (x0 + diag_w, CAP),
            (rx0, 72 + int(dW * 1.1)), (rx0, CAP), (x1, CAP), (x1, 0),
            (x1 - diag_w, 0), (sx1, 628 - int(dW * 1.1)), (sx1, 0),
        ])]

    add(ord('N'), "N", 696 + int(dW * 1.05), glyph_N())

    # 'O'
    def glyph_O():
        cx, cy = 374 + int(dW * 0.45), 0.5 * CAP
        rx_out, ry_out = 324 + int(dW * 0.45), 0.5 * CAP + OV
        return [
            ellipse_contour(cx, cy, rx_out, ry_out, is_hole=False),
            ellipse_contour(cx, cy, rx_out - SW, ry_out - SH, is_hole=True),
        ]

    add(ord('O'), "O", 748 + int(dW * 0.9), glyph_O())

    # 'P'
    def glyph_P():
        x0, sx1 = 76, 76 + SW
        bar_y = 322 - int(dH * 0.3)
        rx_max = 535 + int(dW * 0.85)
        sh_x = 295 + int(dW * 0.4)
        pts = [(x0, 0, True), (x0, CAP, True), (sh_x, CAP, True)]
        pts.extend(cubic_to_tt_pts((sh_x, CAP), (465 + int(dW * 0.65), CAP), (rx_max, 625), (rx_max, 511), steps=4))
        pts.extend(cubic_to_tt_pts((rx_max, 511), (rx_max, 395), (465 + int(dW * 0.65), bar_y), (sh_x, bar_y), steps=4))
        pts.extend([(sx1, bar_y, True), (sx1, 0, True)])
        outer_c = enforce_winding(pt_clean(pts), is_hole=False)

        in_pts = [(sx1, bar_y + SH, True), (sx1, CAP - SH, True), (sh_x, CAP - SH, True)]
        in_pts.extend(cubic_to_tt_pts((sh_x, CAP - SH), (440 + int(dW * 0.5), CAP - SH), (rx_max - SW, 605), (rx_max - SW, 511), steps=4))
        in_pts.extend(cubic_to_tt_pts((rx_max - SW, 511), (rx_max - SW, 415), (440 + int(dW * 0.5), bar_y + SH), (sh_x, bar_y + SH), steps=4))
        inner_c = enforce_winding(pt_clean(in_pts), is_hole=True)
        return [outer_c, inner_c]

    add(ord('P'), "P", 575 + int(dW * 0.9), glyph_P())

    # 'Q'
    def glyph_Q():
        o_contours = glyph_O()
        tail = stroke_line((455 + int(dW * 0.55), 130), (685 + int(dW * 0.85), -90),
                           hwx=HSW * 0.95, hwy=HSH * 0.95)
        return o_contours + [tail]

    add(ord('Q'), "Q", 748 + int(dW * 0.9), glyph_Q())

    # 'R'
    def glyph_R():
        x0, sx1 = 76, 76 + SW
        bar_y = 336 - int(dH * 0.3)
        rx_max = 535 + int(dW * 0.85)
        sh_x = 295 + int(dW * 0.4)
        leg_x = 355 + int(dW * 0.5)
        leg_foot = 552 + int(dW * 0.9)
        t_leg = v_norm(leg_foot - 4 - leg_x, -bar_y)
        hs = SW / abs(t_leg[1])
        pts = [(x0, 0, True), (x0, CAP, True), (sh_x, CAP, True)]
        pts.extend(cubic_to_tt_pts((sh_x, CAP), (465 + int(dW * 0.65), CAP), (rx_max, 628), (rx_max, 518), steps=4))
        pts.extend(cubic_to_tt_pts((rx_max, 518), (rx_max, 412), (475 + int(dW * 0.65), bar_y + 9), (leg_x, bar_y), steps=4))
        pts.extend([
            (leg_foot, 0, True),
            (leg_foot - hs, 0, True),
            (leg_x - 50 - int(dW * 0.15), bar_y, True),
            (sx1, bar_y, True),
            (sx1, 0, True),
        ])
        outer_c = enforce_winding(pt_clean(pts), is_hole=False)

        in_pts = [(sx1, bar_y + SH, True), (sx1, CAP - SH, True), (sh_x, CAP - SH, True)]
        in_pts.extend(cubic_to_tt_pts((sh_x, CAP - SH), (440 + int(dW * 0.5), CAP - SH), (rx_max - SW, 608), (rx_max - SW, 518), steps=4))
        in_pts.extend(cubic_to_tt_pts((rx_max - SW, 518), (rx_max - SW, 425), (440 + int(dW * 0.5), bar_y + SH), (sh_x, bar_y + SH), steps=4))
        inner_c = enforce_winding(pt_clean(in_pts), is_hole=True)
        return [outer_c, inner_c]

    add(ord('R'), "R", 595 + int(dW * 0.9), glyph_R())

    # 'S'
    def glyph_S():
        x0, x1 = 46, 514 + int(dW * 0.85)
        cx = 0.5 * (x0 + x1)
        x_l = x0 + HSW + 10
        x_r = x1 - HSW - 2
        c1 = ((x1 - HSW - 10, 595), (x1 - HSW - 55, CAP + OV - HSH), (cx + 55, CAP + OV - HSH), (cx, CAP + OV - HSH))
        c2 = ((cx, CAP + OV - HSH), (x_l + 32, CAP + OV - HSH), (x_l, 610), (x_l, 530))
        c3 = ((x_l, 530), (x_l, 422), (cx - 48, 392), (cx + 12, 362))
        c4 = ((cx + 12, 362), (cx + 85, 328), (x_r, 298), (x_r, 180))
        c5 = ((x_r, 180), (x_r, 62), (x1 - HSW - 55, -OV + HSH), (cx, -OV + HSH))
        c6 = ((cx, -OV + HSH), (x0 + HSW + 50, -OV + HSH), (x0 + HSW + 15, 36), (x0 + HSW - 2, 95))
        return [stroke_cubic_chain([c1, c2, c3, c4, c5, c6], hwx=HSW, hwy=HSH, samples_per_seg=6)]

    add(ord('S'), "S", 560 + int(dW * 0.85), glyph_S())

    # 'T'
    def glyph_T():
        x0, x1 = 28, 560 + int(dW * 0.75)
        cx = 0.5 * (x0 + x1)
        return [poly_contour([
            (x0, CAP), (x1, CAP), (x1, CAP - SH),
            (cx + HSW, CAP - SH), (cx + HSW, 0),
            (cx - HSW, 0), (cx - HSW, CAP - SH),
            (x0, CAP - SH),
        ])]

    add(ord('T'), "T", 588 + int(dW * 0.75), glyph_T())

    # 'U'
    def glyph_U():
        x0, x1 = 76, 614 + int(dW * 0.85)
        sx1, rx0 = x0 + SW, x1 - SW
        cx = 0.5 * (x0 + x1)
        pts = [(x0, CAP, True), (sx1, CAP, True), (sx1, 245, True)]
        pts.extend(cubic_to_tt_pts((sx1, 245), (sx1, 95), (cx - 115, SH - OV), (cx, SH - OV), steps=4))
        pts.extend(cubic_to_tt_pts((cx, SH - OV), (cx + 115, SH - OV), (rx0, 95), (rx0, 245), steps=4))
        pts.extend([(rx0, CAP, True), (x1, CAP, True), (x1, 245, True)])
        pts.extend(cubic_to_tt_pts((x1, 245), (x1, 68), (cx + 135, -OV), (cx, -OV), steps=4))
        pts.extend(cubic_to_tt_pts((cx, -OV), (cx - 135, -OV), (x0, 68), (x0, 245), steps=4))
        return [enforce_winding(pt_clean(pts), is_hole=False)]

    add(ord('U'), "U", 690 + int(dW * 0.9), glyph_U())

    # 'V'
    def glyph_V():
        x0, x1 = 22, 608 + int(dW * 0.85)
        cx = 0.5 * (x0 + x1)
        vw = SW * 0.50
        t_l = v_norm(cx - vw - x0, -CAP)
        hs = SW / abs(t_l[1])
        return [poly_contour([
            (x0, CAP), (x0 + hs, CAP), (cx, hs * 0.65),
            (x1 - hs, CAP), (x1, CAP), (cx + vw, 0), (cx - vw, 0),
        ])]

    add(ord('V'), "V", 630 + int(dW * 0.85), glyph_V())

    # 'W'
    def glyph_W():
        x0, x1 = 26, 868 + int(dW * 1.55)
        cx = 0.5 * (x0 + x1)
        vx1 = x0 + 0.25 * (x1 - x0)
        vx2 = x0 + 0.75 * (x1 - x0)
        vw = SW * 0.48
        t1 = v_norm(vx1 - vw - x0, -CAP)
        hs = SW / abs(t1[1])
        return [poly_contour([
            (x0, CAP), (x0 + hs, CAP), (vx1, hs * 0.68),
            (cx - vw, CAP), (cx + vw, CAP), (vx2, hs * 0.68),
            (x1 - hs, CAP), (x1, CAP),
            (vx2 + vw, 0), (vx2 - vw, 0),
            (cx, CAP - hs * 0.68),
            (vx1 + vw, 0), (vx1 - vw, 0),
        ])]

    add(ord('W'), "W", 894 + int(dW * 1.6), glyph_W())

    # 'X'
    def glyph_X():
        x0, x1 = 36, 584 + int(dW * 0.85)
        diag_w = int(SW * 1.2)
        d_dr = (x1 - diag_w - x0, -CAP)
        d_ur = (x1 - diag_w - x0, CAP)
        t_c = line_intersect((x0 + diag_w, CAP), d_dr, (x0, 0), d_ur)[0]
        r_c = line_intersect((x0 + diag_w, CAP), d_dr, (x0 + diag_w, 0), d_ur)[0]
        b_c = line_intersect((x0, CAP), d_dr, (x0 + diag_w, 0), d_ur)[0]
        l_c = line_intersect((x0, CAP), d_dr, (x0, 0), d_ur)[0]
        return [poly_contour([
            (x0, CAP), (x0 + diag_w, CAP), t_c, (x1 - diag_w, CAP), (x1, CAP), r_c,
            (x1, 0), (x1 - diag_w, 0), b_c, (x0 + diag_w, 0), (x0, 0), l_c,
        ])]

    add(ord('X'), "X", 620 + int(dW * 0.85), glyph_X())

    # 'Y'
    def glyph_Y():
        x0, x1 = 22, 578 + int(dW * 0.8)
        cx = 0.5 * (x0 + x1)
        y_j = 295
        t_l = v_norm((cx - HSW) - x0, y_j - CAP)
        hs = SW / abs(t_l[1])
        return [poly_contour([
            (x0, CAP), (x0 + hs, CAP), (cx, y_j + hs * 0.3),
            (x1 - hs, CAP), (x1, CAP),
            (cx + HSW, y_j), (cx + HSW, 0),
            (cx - HSW, 0), (cx - HSW, y_j),
        ])]

    add(ord('Y'), "Y", 600 + int(dW * 0.8), glyph_Y())

    # 'Z'
    def glyph_Z():
        x0, x1 = 48, 532 + int(dW * 0.8)
        t_d = v_norm(x0 - x1, -(CAP - SH))
        hs = SW / abs(t_d[1])
        return [poly_contour([
            (x0, CAP), (x1, CAP), (x1, CAP - SH),
            (x0 + hs, SH), (x1, SH), (x1, 0),
            (x0, 0), (x0, SH), (x1 - hs, CAP - SH), (x0, CAP - SH),
        ])]

    add(ord('Z'), "Z", 580 + int(dW * 0.85), glyph_Z())

    # --------------------------------------------------------------------------
    # Punctuation & Symbols (0x21..0x2F, 0x3A..0x40, 0x5B..0x60, 0x7B..0x7E)
    # --------------------------------------------------------------------------
    dot_w = int(44 + dW * 0.72)
    dot_h = int(46 + dH * 0.72)
    thin_st = int(36 + dW * 0.76)

    # '!'
    add(0x21, "exclam", 216 + int(dW * 0.65), [
        rect_contour(88, 130 + int(dH * 0.6), 88 + SW, CAP),
        rect_contour(88 - (dot_w - SW) * 0.5, 0, 88 + SW + (dot_w - SW) * 0.5, dot_h),
    ])

    # '"'
    add(0x22, "quotedbl", 340 + int(dW * 1.1), [
        rect_contour(95, 480, 95 + thin_st, CAP),
        rect_contour(205 + int(dW * 0.75), 480, 205 + int(dW * 0.75) + thin_st, CAP),
    ])

    # '#'
    def glyph_hash():
        s = stroke_line((115, 0), (215, CAP), hwx=HSW * 0.9, hwy=HSH * 0.9)
        s2 = stroke_line((315 + int(dW * 0.55), 0), (415 + int(dW * 0.55), CAP), hwx=HSW * 0.9, hwy=HSH * 0.9)
        bh = int(34 + dH * 0.75)
        b1 = rect_contour(55, 440, 485 + int(dW * 0.65), 440 + bh)
        b2 = rect_contour(35, 220, 465 + int(dW * 0.65), 220 + bh)
        return [s, s2, b1, b2]

    add(0x23, "numbersign", 520 + int(dW * 0.75), glyph_hash())

    # '$'
    def glyph_dollar():
        c = glyph_S()
        s_cx = 280 + int(dW * 0.425)
        bh = int(34 + dW * 0.7)
        bar = rect_contour(s_cx - bh * 0.5, -60, s_cx + bh * 0.5, CAP + 60)
        return c + [bar]

    add(0x24, "dollar", 560 + int(dW * 0.85), glyph_dollar())

    # '%'
    def glyph_percent():
        st_x = min(SW * 0.92, 56)
        st_y = min(SH * 0.92, 52)
        rx = 105 + int(dW * 0.25)
        ry = 130 + int(dH * 0.2)
        cx1, cy1 = 165 + int(dW * 0.15), 565
        cx2, cy2 = 545 + int(dW * 0.7), 135
        r1 = ellipse_contour(cx1, cy1, rx, ry, is_hole=False)
        r1_h = ellipse_contour(cx1, cy1, rx - st_x, ry - st_y, is_hole=True)
        r2 = ellipse_contour(cx2, cy2, rx, ry, is_hole=False)
        r2_h = ellipse_contour(cx2, cy2, rx - st_x, ry - st_y, is_hole=True)
        slash = stroke_line((cx1, 0), (cx2, CAP), hwx=HSW * 0.85, hwy=HSH * 0.85)
        return [r1, r1_h, r2, r2_h, slash]

    add(0x25, "percent", 710 + int(dW * 0.9), glyph_percent())

    # '&'
    def glyph_amp():
        dx_a = int(dW * 0.8)
        c1 = ((495 + dx_a * 0.7, 560), (495 + dx_a * 0.7, 650), (425 + dx_a * 0.5, CAP + OV - HSH), (335 + dx_a * 0.4, CAP + OV - HSH))
        c2 = ((335 + dx_a * 0.4, CAP + OV - HSH), (235, CAP + OV - HSH), (185, 635), (185, 548))
        c3 = ((185, 548), (185, 445), (305, 360), (415 + dx_a * 0.5, 235))
        c4 = ((415 + dx_a * 0.5, 235), (505 + dx_a * 0.8, 130), (545 + dx_a, 65), (595 + dx_a, 0))
        loop = stroke_cubic_chain([c1, c2, c3, c4], hwx=HSW * 0.92, hwy=HSH * 0.92, samples_per_seg=6)
        b1 = ((495 + dx_a * 0.7, 560), (495 + dx_a * 0.7, 440), (355, 375), (255, 315))
        b2 = ((255, 315), (145, 250), (85, 195), (85, 118))
        b3 = ((85, 118), (85, 38), (165, -OV + HSH), (285 + dx_a * 0.4, -OV + HSH))
        b4 = ((285 + dx_a * 0.4, -OV + HSH), (415 + dx_a * 0.6, -OV + HSH), (495 + dx_a * 0.8, 65), (575 + dx_a, 240))
        bowl = stroke_cubic_chain([b1, b2, b3, b4], hwx=HSW * 0.92, hwy=HSH * 0.92, samples_per_seg=6)
        return [loop, bowl]

    add(0x26, "ampersand", 660 + int(dW * 0.9), glyph_amp())

    # "'"
    add(0x27, "quotesingle", 200 + int(dW * 0.65), [rect_contour(82, 480, 82 + thin_st, CAP)])

    # '(' and ')'
    def glyph_parenleft():
        c = ((245 + int(dW * 0.3), CAP + 30), (135, 560), (95, 420), (95, 275))
        c2 = ((95, 275), (95, 130), (135, -10), (245 + int(dW * 0.3), -140))
        return [stroke_cubic_chain([c, c2], hwx=HSW * 0.95, hwy=HSH * 0.95, samples_per_seg=7)]

    def glyph_parenright():
        dx = int(dW * 0.3)
        c = ((65, CAP + 30), (175 + dx, 560), (215 + dx, 420), (215 + dx, 275))
        c2 = ((215 + dx, 275), (215 + dx, 130), (175 + dx, -10), (65, -140))
        return [stroke_cubic_chain([c, c2], hwx=HSW * 0.95, hwy=HSH * 0.95, samples_per_seg=7)]

    add(0x28, "parenleft", 310 + int(dW * 0.5), glyph_parenleft())
    add(0x29, "parenright", 310 + int(dW * 0.5), glyph_parenright())

    # '*'
    def glyph_asterisk():
        cx, cy = 195 + int(dW * 0.3), 560
        r = 120 + int(dW * 0.25)
        hw_a = int(16 + dW * 0.28)
        cs = []
        for k in range(3):
            ang = math.radians(90 + k * 60)
            dx, dy = r * math.cos(ang), r * math.sin(ang)
            cs.append(stroke_line((cx - dx, cy - dy), (cx + dx, cy + dy), hwx=hw_a, hwy=hw_a))
        return cs

    add(0x2A, "asterisk", 390 + int(dW * 0.6), glyph_asterisk())

    # '+'
    def glyph_plus():
        cx = 255 + int(dW * 0.35)
        rx = 435 + int(dW * 0.7)
        return [
            poly_contour([
                (cx - HSW, 130), (cx - HSW, 350 - HSH), (75, 350 - HSH), (75, 350 + HSH),
                (cx - HSW, 350 + HSH), (cx - HSW, 530), (cx + HSW, 530), (cx + HSW, 350 + HSH),
                (rx, 350 + HSH), (rx, 350 - HSH), (cx + HSW, 350 - HSH), (cx + HSW, 130),
            ])
        ]

    add(0x2B, "plus", 510 + int(dW * 0.7), glyph_plus())

    # ','
    add(0x2C, "comma", 200 + int(dW * 0.65), [poly_contour([
        (78, dot_h), (78 + dot_w, dot_h), (78 + dot_w, 0), (84 + int(dW * 0.4), -105), (56, -105), (78, 0)
    ])])

    # '-'
    add(0x2D, "hyphen", 310 + int(dW * 0.55), [rect_contour(55, 255, 255 + int(dW * 0.55), 255 + SH)])

    # '.'
    add(0x2E, "period", 200 + int(dW * 0.65), [rect_contour(78, 0, 78 + dot_w, dot_h)])

    # '/'
    add(0x2F, "slash", 410 + int(dW * 0.7), [stroke_line((65, -75), (345 + int(dW * 0.5), CAP + 25), hwx=HSW, hwy=HSH)])

    # ':'
    add(0x3A, "colon", 220 + int(dW * 0.65), [
        rect_contour(88, 390, 88 + dot_w, 390 + dot_h),
        rect_contour(88, 0, 88 + dot_w, dot_h),
    ])

    # ';'
    add(0x3B, "semicolon", 220 + int(dW * 0.65), [
        rect_contour(88, 390, 88 + dot_w, 390 + dot_h),
        poly_contour([(88, dot_h), (88 + dot_w, dot_h), (88 + dot_w, 0), (94 + int(dW * 0.4), -105), (66, -105), (88, 0)]),
    ])

    # '<', '=', '>'
    add(0x3C, "less", 510 + int(dW * 0.7), [stroke_polyline_open([(425 + int(dW * 0.6), 505), (85, 325), (425 + int(dW * 0.6), 145)], hw=HSH)])
    add(0x3D, "equal", 510 + int(dW * 0.7), [
        rect_contour(75, 405, 435 + int(dW * 0.7), 405 + SH),
        rect_contour(75, 235, 435 + int(dW * 0.7), 235 + SH),
    ])
    add(0x3E, "greater", 510 + int(dW * 1.35), [stroke_polyline_open([(85, 505), (425 + int(dW * 0.6), 325), (85, 145)], hw=HSH)])

    # '?'
    def glyph_question():
        dx = int(dW * 0.65)
        cx_q = 240 + dx * 0.5
        c1 = ((72, 545), (88, 645), (145, CAP + OV - HSH), (cx_q, CAP + OV - HSH))
        c2 = ((cx_q, CAP + OV - HSH), (335 + dx * 0.7, CAP + OV - HSH), (402 + dx, 645), (402 + dx, 545))
        c3 = ((402 + dx, 545), (402 + dx, 435), (cx_q, 385), (cx_q, 275))
        c4 = ((cx_q, 275), (cx_q, 240), (cx_q, 215), (cx_q, 185))
        top = stroke_cubic_chain([c1, c2, c3, c4], hwx=HSW, hwy=HSH, samples_per_seg=5)
        dot = rect_contour(cx_q - dot_w * 0.5, 0, cx_q + dot_w * 0.5, dot_h)
        return [top, dot]

    add(0x3F, "question", 470 + int(dW * 0.75), glyph_question())

    # '@'
    def glyph_at():
        at_hw = 16 + int(dW * 0.28)
        dx = int(dW * 0.7)
        outer_arc = stroke_cubic_chain([
            ((655 + dx, 125), (565 + dx, 22), (435 + dx * 0.5, -30), (315 + dx * 0.3, -30)),
            ((315 + dx * 0.3, -30), (145, -30), (55, 110), (55, 305)),
            ((55, 305), (55, 515), (195, 650), (395 + dx * 0.4, 650)),
            ((395 + dx * 0.4, 650), (595 + dx, 650), (705 + dx, 515), (705 + dx, 325)),
            ((705 + dx, 325), (705 + dx, 185), (635 + dx, 130), (565 + dx, 130)),
            ((565 + dx, 130), (515 + dx * 0.7, 130), (490 + dx * 0.6, 170), (505 + dx * 0.6, 245)),
        ], hwx=at_hw, hwy=at_hw, samples_per_seg=6)
        at_st = 33 + int(dW * 0.45)
        bx = 370 + dx * 0.35
        rx_b = 135 + int(dW * 0.25)
        ry_b = 155 + int(dH * 0.2)
        inner_bowl = ellipse_contour(bx, 315, rx_b, ry_b, is_hole=False)
        inner_hole = ellipse_contour(bx, 315, rx_b - at_st, ry_b - at_st, is_hole=True)
        st_x = bx + rx_b - at_st
        stem = rect_contour(st_x, 175, st_x + at_st, 470)
        return [outer_arc, inner_bowl, inner_hole, stem]

    add(0x40, "at", 770 + int(dW * 0.8), glyph_at())

    # '[' '\' ']' '^' '_' '`'
    br_r = 235 + int(dW * 0.5)
    add(0x5B, "bracketleft", 280 + int(dW * 0.55), [poly_contour([
        (br_r, -135), (85, -135), (85, CAP + 25), (br_r, CAP + 25),
        (br_r, CAP + 25 - SH), (85 + SW, CAP + 25 - SH), (85 + SW, -135 + SH), (br_r, -135 + SH),
    ])])
    add(0x5C, "backslash", 410 + int(dW * 0.7), [stroke_line((65, CAP + 25), (345 + int(dW * 0.5), -75), hwx=HSW, hwy=HSH)])
    br2_r = 195 + int(dW * 0.5)
    add(0x5D, "bracketright", 280 + int(dW * 0.55), [poly_contour([
        (45, -135), (br2_r, -135), (br2_r, CAP + 25), (45, CAP + 25),
        (45, CAP + 25 - SH), (br2_r - SW, CAP + 25 - SH), (br2_r - SW, -135 + SH), (45, -135 + SH),
    ])])
    add(0x5E, "asciicircum", 460 + int(dW * 0.6), [stroke_polyline_open([(85, 450), (230 + int(dW * 0.3), CAP), (375 + int(dW * 0.6), 450)], hw=HSW * 0.95)])
    add(0x5F, "underscore", 480 + int(dW * 0.6), [rect_contour(0, -135, 480 + int(dW * 0.6), -135 + SH)])
    add(0x60, "grave", 260 + int(dW * 0.5), [stroke_line((75, CAP + 10), (175, 560), hwx=HSW * 0.95, hwy=HSH * 0.95)])

    # '{' '|' '}' '~'
    def glyph_braceleft():
        hw_b = int(18 + dW * 0.35)
        dx = int(dW * 0.35)
        c1 = ((245 + dx, CAP + 25), (165 + dx, CAP + 25), (145 + dx, 650), (145 + dx, 550))
        c2 = ((145 + dx, 550), (145 + dx, 385), (145 + dx, 320), (65, 285))
        c3 = ((65, 285), (145 + dx, 250), (145 + dx, 185), (145 + dx, 20))
        c4 = ((145 + dx, 20), (145 + dx, -80), (165 + dx, -135), (245 + dx, -135))
        return [stroke_cubic_chain([c1, c2, c3, c4], hwx=hw_b, hwy=hw_b, samples_per_seg=4)]

    def glyph_braceright():
        hw_b = int(18 + dW * 0.35)
        dx = int(dW * 0.35)
        c1 = ((65, CAP + 25), (145, CAP + 25), (165, 650), (165, 550))
        c2 = ((165, 550), (165, 385), (165, 320), (245 + dx, 285))
        c3 = ((245 + dx, 285), (165, 250), (165, 185), (165, 20))
        c4 = ((165, 20), (165, -80), (145, -135), (65, -135))
        return [stroke_cubic_chain([c1, c2, c3, c4], hwx=hw_b, hwy=hw_b, samples_per_seg=4)]

    add(0x7B, "braceleft", 310 + int(dW * 0.55), glyph_braceleft())
    add(0x7C, "bar", 220 + int(dW * 0.65), [rect_contour(92, -160, 92 + thin_st, CAP + 40)])
    add(0x7D, "braceright", 310 + int(dW * 0.55), glyph_braceright())
    add(0x7E, "asciitilde", 540 + int(dW * 0.7), [stroke_cubic_chain([
        ((65, 275), (135, 395), (205 + int(dW * 0.25), 395), (270 + int(dW * 0.35), 315)),
        ((270 + int(dW * 0.35), 315), (335 + int(dW * 0.45), 235), (405 + int(dW * 0.6), 235), (475 + int(dW * 0.7), 355)),
    ], hwx=HSW * 0.9, hwy=HSH * 0.9, samples_per_seg=5)])

    import sys
    from extended_glyphs import add_extended_glyphs
    add_extended_glyphs(glyphs, bf=sys.modules[__name__])

    return glyphs


# ==============================================================================
# Kerning Pairs (in FUnits, tuned to match reference spacing)
# ==============================================================================
KERN_PAIRS = {
    # Reference sentence pairs:
    ('T', 'h'): -22,
    ('T', 'o'): -55,
    ('T', 'e'): -55,
    ('T', 'a'): -50,
    ('T', 'u'): -35,
    ('T', 'r'): -35,
    ('T', 'y'): -30,
    ('f', 'o'): -58,
    ('f', 'e'): -55,
    ('f', 'a'): -52,
    ('o', 'v'): -18,
    ('v', 'e'): -18,
    ('o', 'x'): -15,
    ('r', 'o'): -18,
    ('w', 'n'): -8,
    ('z', 'y'): -15,
    ('y', ' '): -20,
    ('x', ' '): -30,
    (' ', 'j'): -25,
    ('r', ' '): -25,
    (' ', 't'): -20,
    # General uppercase / lowercase kerning
    ('A', 'V'): -55,
    ('A', 'W'): -45,
    ('A', 'Y'): -65,
    ('A', 'T'): -55,
    ('V', 'A'): -55,
    ('V', 'o'): -40,
    ('V', 'e'): -40,
    ('V', 'a'): -40,
    ('W', 'A'): -45,
    ('W', 'o'): -35,
    ('W', 'e'): -35,
    ('Y', 'A'): -65,
    ('Y', 'o'): -55,
    ('Y', 'e'): -55,
    ('Y', 'a'): -55,
    ('L', 'T'): -55,
    ('L', 'V'): -55,
    ('L', 'W'): -45,
    ('L', 'Y'): -65,
    ('P', 'A'): -45,
    ('F', 'A'): -45,
    ('F', 'o'): -35,
    ('F', 'e'): -35,
    ('K', 'o'): -20,
    ('K', 'e'): -20,
}


# ==============================================================================
# TrueType Binary Table Encoders
# ==============================================================================
def pad4(b):
    r = len(b) & 3
    return b + (b"\x00" * (4 - r) if r else b"")


def calc_checksum(b):
    b = pad4(b)
    n = len(b) // 4
    vals = struct.unpack(f">{n}I", b)
    return sum(vals) & 0xFFFFFFFF


def encode_glyf_and_loca(glyph_list):
    """
    Encode glyphs into binary 'glyf' and 32-bit 'loca' tables.
    Returns (glyf_bytes, loca_bytes, bounds_list, max_pts, max_contours).
    bounds_list[gid] = (xMin, yMin, xMax, yMax) or None if empty.
    """
    glyf_chunks = []
    offsets = []
    bounds_list = []
    max_pts = 0
    max_contours = 0

    cur_off = 0
    for gid, (name, adv, contours) in enumerate(glyph_list):
        offsets.append(cur_off)
        if not contours:
            bounds_list.append(None)
            continue

        all_pts = []
        end_pts = []
        for c in contours:
            for pt in c:
                all_pts.append(pt)
            end_pts.append(len(all_pts) - 1)

        n_contours = len(contours)
        n_pts = len(all_pts)
        max_contours = max(max_contours, n_contours)
        max_pts = max(max_pts, n_pts)

        xs = [p[0] for p in all_pts]
        ys = [p[1] for p in all_pts]
        xmin, xmax = min(xs), max(xs)
        ymin, ymax = min(ys), max(ys)
        bounds_list.append((xmin, ymin, xmax, ymax))

        # Encode flags & deltas
        flags = bytearray()
        x_bytes = bytearray()
        y_bytes = bytearray()
        prev_x, prev_y = 0, 0
        for x, y, on in all_pts:
            dx = x - prev_x
            dy = y - prev_y
            prev_x, prev_y = x, y
            f = 0x01 if on else 0x00

            if dx == 0:
                f |= 0x10
            elif -255 <= dx <= 255:
                f |= 0x02
                if dx > 0:
                    f |= 0x10
                x_bytes.append(abs(dx))
            else:
                x_bytes.extend(struct.pack(">h", dx))

            if dy == 0:
                f |= 0x20
            elif -255 <= dy <= 255:
                f |= 0x04
                if dy > 0:
                    f |= 0x20
                y_bytes.append(abs(dy))
            else:
                y_bytes.extend(struct.pack(">h", dy))

            flags.append(f)

        header = struct.pack(">hhhhh", n_contours, xmin, ymin, xmax, ymax)
        ends = struct.pack(f">{n_contours}H", *end_pts)
        instr_len = struct.pack(">H", 0)
        raw_glyph = header + ends + instr_len + bytes(flags) + bytes(x_bytes) + bytes(y_bytes)
        # Pad each glyph entry to 4 bytes for clean alignment
        padded = pad4(raw_glyph)
        glyf_chunks.append(padded)
        cur_off += len(padded)

    offsets.append(cur_off)
    loca_bytes = struct.pack(f">{len(offsets)}I", *offsets)
    return b"".join(glyf_chunks), loca_bytes, bounds_list, max_pts, max_contours


def build_cmap(cp_to_gid):
    """Build cmap table with Format 4 subtable for Platform 0 (Unicode) & Platform 3 (Win BMP)."""
    # Contiguous ASCII 0x20..0x7E
    codes = sorted(cp for cp in cp_to_gid if cp != 0)
    # Build contiguous segments
    segments = []
    s_start = codes[0]
    s_prev = codes[0]
    for c in codes[1:]:
        if c == s_prev + 1 and cp_to_gid[c] == cp_to_gid[s_prev] + 1:
            s_prev = c
        else:
            segments.append((s_start, s_prev, (cp_to_gid[s_start] - s_start) & 0xFFFF))
            s_start = s_prev = c
    segments.append((s_start, s_prev, (cp_to_gid[s_start] - s_start) & 0xFFFF))
    segments.append((0xFFFF, 0xFFFF, 1))  # Sentinel

    seg_count = len(segments)
    seg_count_x2 = seg_count * 2
    p2 = 1 << int(math.floor(math.log2(seg_count)))
    search_range = p2 * 2
    entry_selector = int(math.floor(math.log2(seg_count)))
    range_shift = seg_count_x2 - search_range

    end_codes = struct.pack(f">{seg_count}H", *[s[1] for s in segments])
    reserved = struct.pack(">H", 0)
    start_codes = struct.pack(f">{seg_count}H", *[s[0] for s in segments])
    id_deltas = struct.pack(f">{seg_count}H", *[s[2] for s in segments])
    id_range_offs = struct.pack(f">{seg_count}H", *([0] * seg_count))

    sub_body = struct.pack(">HHHH", seg_count_x2, search_range, entry_selector, range_shift)
    sub_body += end_codes + reserved + start_codes + id_deltas + id_range_offs
    sub_len = 6 + len(sub_body)
    subtable = struct.pack(">HHH", 4, sub_len, 0) + sub_body

    # Header: version 0, numTables 2
    offset = 4 + 2 * 8
    header = struct.pack(">HH", 0, 2)
    rec0 = struct.pack(">HHI", 0, 3, offset)
    rec3 = struct.pack(">HHI", 3, 1, offset)
    return header + rec0 + rec3 + subtable


STYLES = [
    {
        "family": "Freexima Thin",
        "subfamily": "Regular",
        "typo_family": "Freexima",
        "typo_subfamily": "Thin",
        "full_name": "Freexima Thin",
        "ps_name": "Freexima-Thin",
        "weight_class": 250,
        "panose_weight": 3,
        "mac_style": 0x0000,
        "fs_selection": 0x00C0,
        "italic_angle": 0.0,
        "caret_rise": 1,
        "caret_run": 0,
        "sw": 40,
        "sh": 37,
        "italic_deg": 0.0,
        "svg_style": "normal",
        "ttf_files": ("Freexima-Thin.ttf",),
        "woff_file": "Freexima-Thin.woff",
        "svg_file": "Freexima-Thin.svg",
    },
    {
        "family": "Freexima Thin",
        "subfamily": "Italic",
        "typo_family": "Freexima",
        "typo_subfamily": "Thin Italic",
        "full_name": "Freexima Thin Italic",
        "ps_name": "Freexima-ThinItalic",
        "weight_class": 250,
        "panose_weight": 3,
        "mac_style": 0x0002,
        "fs_selection": 0x0081,
        "italic_angle": -11.0,
        "caret_rise": 1000,
        "caret_run": 194,
        "sw": 40,
        "sh": 37,
        "italic_deg": 11.0,
        "svg_style": "italic",
        "ttf_files": ("Freexima-ThinItalic.ttf",),
        "woff_file": "Freexima-ThinItalic.woff",
        "svg_file": "Freexima-ThinItalic.svg",
    },
    {
        "family": "Freexima Light",
        "subfamily": "Regular",
        "typo_family": "Freexima",
        "typo_subfamily": "Light",
        "full_name": "Freexima Light",
        "ps_name": "Freexima-Light",
        "weight_class": 300,
        "panose_weight": 4,
        "mac_style": 0x0000,
        "fs_selection": 0x00C0,
        "italic_angle": 0.0,
        "caret_rise": 1,
        "caret_run": 0,
        "sw": 64,
        "sh": 58,
        "italic_deg": 0.0,
        "svg_style": "normal",
        "ttf_files": ("Freexima-Light.ttf",),
        "woff_file": "Freexima-Light.woff",
        "svg_file": "Freexima-Light.svg",
    },
    {
        "family": "Freexima Light",
        "subfamily": "Italic",
        "typo_family": "Freexima",
        "typo_subfamily": "Light Italic",
        "full_name": "Freexima Light Italic",
        "ps_name": "Freexima-LightItalic",
        "weight_class": 300,
        "panose_weight": 4,
        "mac_style": 0x0002,
        "fs_selection": 0x0081,
        "italic_angle": -11.0,
        "caret_rise": 1000,
        "caret_run": 194,
        "sw": 64,
        "sh": 58,
        "italic_deg": 11.0,
        "svg_style": "italic",
        "ttf_files": ("Freexima-LightItalic.ttf",),
        "woff_file": "Freexima-LightItalic.woff",
        "svg_file": "Freexima-LightItalic.svg",
    },
    {
        "family": "Freexima",
        "subfamily": "Regular",
        "typo_family": "Freexima",
        "typo_subfamily": "Regular",
        "full_name": "Freexima",
        "ps_name": "Freexima-Regular",
        "weight_class": 400,
        "panose_weight": 5,
        "mac_style": 0x0000,
        "fs_selection": 0x00C0,
        "italic_angle": 0.0,
        "caret_rise": 1,
        "caret_run": 0,
        "sw": 88,
        "sh": 78,
        "italic_deg": 0.0,
        "svg_style": "normal",
        "ttf_files": ("Freexima.ttf", "Freexima-Regular.ttf"),
        "woff_file": "Freexima.woff",
        "svg_file": "Freexima.svg",
    },
    {
        "family": "Freexima",
        "subfamily": "Italic",
        "typo_family": "Freexima",
        "typo_subfamily": "Italic",
        "full_name": "Freexima Italic",
        "ps_name": "Freexima-Italic",
        "weight_class": 400,
        "panose_weight": 5,
        "mac_style": 0x0002,
        "fs_selection": 0x0081,
        "italic_angle": -11.0,
        "caret_rise": 1000,
        "caret_run": 194,
        "sw": 88,
        "sh": 78,
        "italic_deg": 11.0,
        "svg_style": "italic",
        "ttf_files": ("Freexima-Italic.ttf",),
        "woff_file": "Freexima-Italic.woff",
        "svg_file": "Freexima-Italic.svg",
    },
    {
        "family": "Freexima",
        "subfamily": "Bold",
        "typo_family": "Freexima",
        "typo_subfamily": "Bold",
        "full_name": "Freexima Bold",
        "ps_name": "Freexima-Bold",
        "weight_class": 700,
        "panose_weight": 8,
        "mac_style": 0x0001,
        "fs_selection": 0x00A0,
        "italic_angle": 0.0,
        "caret_rise": 1,
        "caret_run": 0,
        "sw": 132,
        "sh": 114,
        "italic_deg": 0.0,
        "svg_style": "normal",
        "ttf_files": ("Freexima-Bold.ttf",),
        "woff_file": "Freexima-Bold.woff",
        "svg_file": "Freexima-Bold.svg",
    },
    {
        "family": "Freexima",
        "subfamily": "Bold Italic",
        "typo_family": "Freexima",
        "typo_subfamily": "Bold Italic",
        "full_name": "Freexima Bold Italic",
        "ps_name": "Freexima-BoldItalic",
        "weight_class": 700,
        "panose_weight": 8,
        "mac_style": 0x0003,
        "fs_selection": 0x00A1,
        "italic_angle": -11.0,
        "caret_rise": 1000,
        "caret_run": 194,
        "sw": 132,
        "sh": 114,
        "italic_deg": 11.0,
        "svg_style": "italic",
        "ttf_files": ("Freexima-BoldItalic.ttf",),
        "woff_file": "Freexima-BoldItalic.woff",
        "svg_file": "Freexima-BoldItalic.svg",
    },
]


def italicize_glyphs(glyphs, angle_deg=11.0):
    """Apply an oblique shear around y=252 while preserving CW/CCW winding."""
    if abs(angle_deg) < 1e-6:
        return glyphs
    k = math.tan(math.radians(angle_deg))
    out = {}
    for cp, (name, adv, cs) in glyphs.items():
        new_cs = []
        for c in cs:
            new_cs.append([(int(round(x + (y - 252.0) * k)), y, on) for x, y, on in c])
        out[cp] = (name, adv, new_cs)
    return out


def set_stroke_metrics(sw, sh):
    global SW, SH, HSW, HSH
    SW = sw
    SH = sh
    HSW = sw / 2.0
    HSH = sh / 2.0


def build_name(style=None):
    """Build OpenType 'name' table."""
    if style is None:
        style = STYLES[0]
    fam = style["family"]
    sub = style["subfamily"]
    typo_fam = style["typo_family"]
    typo_sub = style["typo_subfamily"]
    ps = style["ps_name"]
    full = style["full_name"]
    strings = {
        1: fam,
        2: sub,
        3: f"1.400;FRXM;{ps}",
        4: full,
        5: "Version 1.400",
        6: ps,
        9: "Freexima Type Design",
        16: typo_fam,
        17: typo_sub,
    }
    records = []
    str_blob = bytearray()
    # Platform 1 (Mac, encoding 0, lang 0) then Platform 3 (Windows, encoding 1, lang 0x0409)
    for nid in sorted(strings):
        b = strings[nid].encode("ascii")
        records.append((1, 0, 0, nid, len(b), len(str_blob)))
        str_blob.extend(b)
    for nid in sorted(strings):
        b = strings[nid].encode("utf-16-be")
        records.append((3, 1, 0x0409, nid, len(b), len(str_blob)))
        str_blob.extend(b)

    records.sort(key=lambda r: (r[0], r[1], r[2], r[3]))
    count = len(records)
    string_offset = 6 + count * 12
    out = bytearray(struct.pack(">HHH", 0, count, string_offset))
    for p, e, l, n, ln, off in records:
        out.extend(struct.pack(">HHHHHH", p, e, l, n, ln, off))
    out.extend(str_blob)
    return bytes(out)


def build_post(glyph_names, italic_angle=0.0):
    """Build PostScript 'post' Format 2.0 table."""
    STD_MAC = {
        ".notdef": 0, "space": 3, "exclam": 4, "quotedbl": 5, "numbersign": 6,
        "dollar": 7, "percent": 8, "ampersand": 9, "quotesingle": 10,
        "parenleft": 11, "parenright": 12, "asterisk": 13, "plus": 14,
        "comma": 15, "hyphen": 16, "period": 17, "slash": 18,
        "zero": 19, "one": 20, "two": 21, "three": 22, "four": 23,
        "five": 24, "six": 25, "seven": 26, "eight": 27, "nine": 28,
        "colon": 29, "semicolon": 30, "less": 31, "equal": 32, "greater": 33,
        "question": 34, "at": 35,
        "A": 36, "B": 37, "C": 38, "D": 39, "E": 40, "F": 41, "G": 42, "H": 43,
        "I": 44, "J": 45, "K": 46, "L": 47, "M": 48, "N": 49, "O": 50, "P": 51,
        "Q": 52, "R": 53, "S": 54, "T": 55, "U": 56, "V": 57, "W": 58, "X": 59,
        "Y": 60, "Z": 61, "bracketleft": 62, "backslash": 63, "bracketright": 64,
        "asciicircum": 65, "underscore": 66, "grave": 67,
        "a": 68, "b": 69, "c": 70, "d": 71, "e": 72, "f": 73, "g": 74, "h": 75,
        "i": 76, "j": 77, "k": 78, "l": 79, "m": 80, "n": 81, "o": 82, "p": 83,
        "q": 84, "r": 85, "s": 86, "t": 87, "u": 88, "v": 89, "w": 90, "x": 91,
        "y": 92, "z": 93, "braceleft": 94, "bar": 95, "braceright": 96,
        "asciitilde": 97,
    }
    italic_fixed = int(round(italic_angle * 65536))
    header = struct.pack(">IihhIIIII", 0x00020000, italic_fixed, -100, SW, 0, 0, 0, 0, 0)
    indices = []
    extra_pascal = bytearray()
    next_idx = 258
    for name in glyph_names:
        if name in STD_MAC:
            indices.append(STD_MAC[name])
        else:
            indices.append(next_idx)
            next_idx += 1
            nb = name.encode("ascii")
            extra_pascal.append(len(nb))
            extra_pascal.extend(nb)
    body = struct.pack(f">H{len(indices)}H", len(glyph_names), *indices) + bytes(extra_pascal)
    return header + body


def get_all_kern_pairs():
    from extended_glyphs import EXTENDED_KERN_PAIRS
    merged = dict(KERN_PAIRS)
    merged.update(EXTENDED_KERN_PAIRS)
    return merged


def build_kern(cp_to_gid):
    """Build TrueType 'kern' Format 0 table."""
    pairs = []
    for (lc, rc), val in get_all_kern_pairs().items():
        lcp, rcp = ord(lc), ord(rc)
        if lcp in cp_to_gid and rcp in cp_to_gid:
            lgid, rgid = cp_to_gid[lcp], cp_to_gid[rcp]
            pairs.append((lgid, rgid, int(val)))
    pairs.sort(key=lambda p: (p[0] << 16) | p[1])

    n = len(pairs)
    p2 = 1 << int(math.floor(math.log2(n))) if n > 0 else 1
    search_range = p2 * 6
    entry_selector = int(math.floor(math.log2(n))) if n > 0 else 0
    range_shift = n * 6 - search_range

    sub_body = struct.pack(">HHHH", n, search_range, entry_selector, range_shift)
    for lg, rg, v in pairs:
        sub_body += struct.pack(">HHh", lg, rg, v)
    sub_len = 6 + len(sub_body)
    subtable = struct.pack(">HHH", 0, sub_len, 1) + sub_body
    return struct.pack(">HH", 0, 1) + subtable


def compile_ttf_and_woff(glyphs, style=None):
    """Assemble all OpenType/TrueType tables and return (ttf_bytes, woff_bytes)."""
    if style is None:
        style = STYLES[0]
    # Glyph ID ordering: 0=.notdef, then sorted codepoints 0x20..0x7E
    cps = sorted(cp for cp in glyphs if cp != 0)
    ordered_cps = [0] + cps
    cp_to_gid = {cp: idx for idx, cp in enumerate(ordered_cps)}
    glyph_list = [glyphs[cp] for cp in ordered_cps]
    glyph_names = [g[0] for g in glyph_list]
    num_glyphs = len(glyph_list)

    glyf_bytes, loca_bytes, bounds_list, max_pts, max_contours = encode_glyf_and_loca(glyph_list)

    # Global bounds & metrics
    non_empty_bounds = [b for b in bounds_list if b is not None]
    g_xmin = min(b[0] for b in non_empty_bounds)
    g_ymin = min(b[1] for b in non_empty_bounds)
    g_xmax = max(b[2] for b in non_empty_bounds)
    g_ymax = max(b[3] for b in non_empty_bounds)

    advs = [g[1] for g in glyph_list]
    adv_max = max(advs)
    lsbs = [b[0] if b is not None else 0 for b in bounds_list]
    rsbs = [advs[i] - b[2] for i, b in enumerate(bounds_list) if b is not None]
    extents = [b[2] for b in non_empty_bounds]
    min_lsb = min(lsbs)
    min_rsb = min(rsbs)
    x_max_extent = max(extents)

    # hmtx
    hmtx_buf = bytearray()
    for i in range(num_glyphs):
        hmtx_buf.extend(struct.pack(">Hh", advs[i], lsbs[i]))
    hmtx_bytes = bytes(hmtx_buf)

    # Avg char width (lowercase a-z + space)
    lc_advs = [glyphs[c][1] for c in range(ord('a'), ord('z') + 1)]
    x_avg_width = int(round(sum(lc_advs) / len(lc_advs)))

    # mac timestamp (seconds since 1904-01-01)
    mac_now = int(time.time()) + 2082844800

    # head (checksumAdjustment=0 initially)
    head_bytes_0 = struct.pack(
        ">HHIIIHHqqhhhhHHhhh",
        1, 0,              # major, minor
        0x00010000,        # fontRevision
        0,                 # checkSumAdjustment
        0x5F0F3CF5,        # magicNumber
        0x000B,            # flags
        UPM,               # unitsPerEm
        mac_now, mac_now,  # created, modified
        g_xmin, g_ymin, g_xmax, g_ymax,
        style["mac_style"],  # macStyle
        8,                 # lowestRecPPEM
        2,                 # fontDirectionHint
        1,                 # indexToLocFormat (long 32-bit)
        0                  # glyphDataFormat
    )
    assert len(head_bytes_0) == 54

    hhea_bytes = struct.pack(
        ">HHhhhHhhhhhh4hhH",
        1, 0,
        920, -250, 0,
        adv_max, min_lsb, min_rsb, x_max_extent,
        style["caret_rise"], style["caret_run"], 0,
        0, 0, 0, 0,
        0, num_glyphs
    )
    assert len(hhea_bytes) == 36

    maxp_bytes = struct.pack(
        ">I14H",
        0x00010000,
        num_glyphs, max_pts, max_contours,
        0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0
    )
    assert len(maxp_bytes) == 32

    panose = bytes([2, 11, style["panose_weight"], 3, 2, 2, 2, 2, 2, 4])
    ur1 = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 31)
    ur2 = (1 << 1) | (1 << 3) | (1 << 5) | (1 << 6)
    first_cp = min(cps)
    last_cp = min(max(cps), 0xFFFF)
    os2_bytes = struct.pack(
        ">HhHHH11h10s4I4sHHHhhhHHIIhhHHH",
        4,                 # version
        x_avg_width,
        style["weight_class"],
        5,                 # usWidthClass (Normal)
        0,                 # fsType (Installable)
        650, 600, 0, 75,   # subscript
        650, 600, 0, 350,  # superscript
        style["sw"], 280,  # strikeout
        (8 << 8) | 2,      # sFamilyClass (Sans-serif Neo-grotesque)
        panose,
        ur1, ur2, 0, 0,    # Basic Latin, Latin-1, Latin Ext-A, Punctuation, Currency, Arrows, Math
        b"FRXM",           # achVendID
        style["fs_selection"],
        first_cp, last_cp, # first/last char
        850, -210, 0,      # typo metrics
        930, 260,          # win metrics
        0x00000003, 0,     # Latin 1 + Latin 2 codepages
        XH, CAP, 0, 32, 2  # xHeight, capHeight, default, break, maxContext
    )
    assert len(os2_bytes) == 96

    cmap_bytes = build_cmap(cp_to_gid)
    name_bytes = build_name(style)
    post_bytes = build_post(glyph_names, style["italic_angle"])
    kern_bytes = build_kern(cp_to_gid)

    tables = {
        b"OS/2": os2_bytes,
        b"cmap": cmap_bytes,
        b"glyf": glyf_bytes,
        b"head": head_bytes_0,
        b"hhea": hhea_bytes,
        b"hmtx": hmtx_bytes,
        b"kern": kern_bytes,
        b"loca": loca_bytes,
        b"maxp": maxp_bytes,
        b"name": name_bytes,
        b"post": post_bytes,
    }

    sorted_tags = sorted(tables.keys())
    num_tables = len(sorted_tags)
    p2 = 1 << int(math.floor(math.log2(num_tables)))
    search_range = p2 * 16
    entry_selector = int(math.floor(math.log2(num_tables)))
    range_shift = num_tables * 16 - search_range

    offset = 12 + num_tables * 16
    dir_entries = []
    padded_tables = []
    head_file_offset = None
    for tag in sorted_tags:
        raw = tables[tag]
        csum = calc_checksum(raw)
        if tag == b"head":
            head_file_offset = offset
        dir_entries.append(struct.pack(">4sIII", tag, csum, offset, len(raw)))
        p = pad4(raw)
        padded_tables.append(p)
        offset += len(p)

    offset_table = struct.pack(">IHHHH", 0x00010000, num_tables, search_range, entry_selector, range_shift)
    ttf_buf = bytearray(offset_table + b"".join(dir_entries) + b"".join(padded_tables))

    # Set head.checkSumAdjustment
    total_csum = calc_checksum(bytes(ttf_buf))
    csum_adj = (0xB1B0AFBA - total_csum) & 0xFFFFFFFF
    struct.pack_into(">I", ttf_buf, head_file_offset + 8, csum_adj)
    ttf_bytes = bytes(ttf_buf)

    # --------------------------------------------------------------------------
    # WOFF 1.0 Wrapper
    # --------------------------------------------------------------------------
    woff_dir = bytearray()
    woff_data = bytearray()
    w_offset = 44 + num_tables * 20
    # Wait: in WOFF, original 'head' uses the final head_bytes (with checkSumAdjustment)
    final_tables = dict(tables)
    final_tables[b"head"] = bytes(ttf_buf[head_file_offset:head_file_offset + 54])

    for tag in sorted_tags:
        raw = final_tables[tag]
        orig_csum = calc_checksum(raw)
        comp = zlib.compress(raw, level=9)
        if len(comp) < len(raw):
            payload = comp
        else:
            payload = raw
        woff_dir.extend(struct.pack(">4sIIII", tag, w_offset, len(payload), len(raw), orig_csum))
        p = pad4(payload)
        woff_data.extend(p)
        w_offset += len(p)

    woff_header = struct.pack(
        ">IIHHIIHHHHHII",
        0x774F4646,        # 'wOFF'
        0x00010000,        # flavor (TrueType)
        w_offset,          # total WOFF length
        num_tables,
        0,                 # reserved
        len(ttf_bytes),    # totalSfntSize
        1, 0,              # majorVersion, minorVersion
        0, 0, 0,           # metaOffset, metaLength, metaOrigLength
        0, 0               # privOffset, privLength
    )
    woff_bytes = woff_header + bytes(woff_dir) + bytes(woff_data)
    return ttf_bytes, woff_bytes


def contour_to_svg_d(contour):
    """Convert TrueType contour (x, y, on_curve) into SVG path string."""
    n = len(contour)
    if n < 2:
        return ""
    # Reconstruct full quadratic segments including implied midpoints
    pts = list(contour)
    # Ensure starting on an on-curve point
    if not pts[0][2]:
        # find first on-curve
        idx = next((i for i, p in enumerate(pts) if p[2]), None)
        if idx is not None:
            pts = pts[idx:] + pts[:idx]
        else:
            # all off-curve
            m0 = (0.5 * (pts[-1][0] + pts[0][0]), 0.5 * (pts[-1][1] + pts[0][1]), True)
            pts = [m0] + pts

    cmds = [f"M {pts[0][0]} {pts[0][1]}"]
    i = 1
    while i < len(pts):
        if pts[i][2]:
            cmds.append(f"L {pts[i][0]} {pts[i][1]}")
            i += 1
        else:
            cx, cy, _ = pts[i]
            if i + 1 < len(pts):
                if pts[i + 1][2]:
                    ex, ey, _ = pts[i + 1]
                    i += 2
                else:
                    ex = 0.5 * (cx + pts[i + 1][0])
                    ey = 0.5 * (cy + pts[i + 1][1])
                    i += 1
            else:
                ex, ey = pts[0][0], pts[0][1]
                i += 1
            cmds.append(f"Q {cx:.1f} {cy:.1f} {ex:.1f} {ey:.1f}")
    cmds.append("Z")
    return " ".join(cmds)


def build_svg_font(glyphs, style=None):
    """Generate SVG 1.1 Font XML string."""
    if style is None:
        style = STYLES[0]
    lines = [
        '<?xml version="1.0" standalone="no"?>',
        '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">',
        '<svg xmlns="http://www.w3.org/2000/svg">',
        '<defs>',
        f'  <font id="{style["ps_name"]}" horiz-adv-x="550">',
        f'    <font-face font-family="Freexima" font-weight="{style["weight_class"]}" font-style="{style["svg_style"]}" '
        f'units-per-em="{UPM}" cap-height="{CAP}" x-height="{XH}" ascent="920" descent="-250" />',
    ]
    nd_name, nd_adv, nd_cs = glyphs[0]
    nd_d = " ".join(contour_to_svg_d(c) for c in nd_cs)
    lines.append(f'    <missing-glyph horiz-adv-x="{nd_adv}" d="{nd_d}" />')

    for cp in sorted(c for c in glyphs if c != 0):
        name, adv, cs = glyphs[cp]
        ch = chr(cp)
        if ch == '&':
            u = "&amp;"
        elif ch == '<':
            u = "&lt;"
        elif ch == '>':
            u = "&gt;"
        elif ch == '"':
            u = "&quot;"
        elif ch == "'":
            u = "&apos;"
        elif cp > 0x7E:
            u = f"&#x{cp:04X};"
        else:
            u = ch
        d = " ".join(contour_to_svg_d(c) for c in cs)
        if d:
            lines.append(f'    <glyph glyph-name="{name}" unicode="{u}" horiz-adv-x="{adv}" d="{d}" />')
        else:
            lines.append(f'    <glyph glyph-name="{name}" unicode="{u}" horiz-adv-x="{adv}" />')

    for (lc, rc), val in sorted(get_all_kern_pairs().items()):
        if ord(lc) in glyphs and ord(rc) in glyphs:
            ln = glyphs[ord(lc)][0]
            rn = glyphs[ord(rc)][0]
            lines.append(f'    <hkern g1="{ln}" g2="{rn}" k="{-val}" />')

    lines.extend([
        '  </font>',
        '</defs>',
        '</svg>',
    ])
    return "\n".join(lines) + "\n"


def main():
    out_dir = os.path.dirname(os.path.abspath(__file__))
    base_cache = {}
    for style in STYLES:
        key = (style["sw"], style["sh"])
        if key not in base_cache:
            set_stroke_metrics(style["sw"], style["sh"])
            base_cache[key] = build_glyphs()
        set_stroke_metrics(style["sw"], style["sh"])
        glyphs = italicize_glyphs(base_cache[key], style["italic_deg"])
        ttf_bytes, woff_bytes = compile_ttf_and_woff(glyphs, style)
        svg_text = build_svg_font(glyphs, style)

        for fname in style["ttf_files"]:
            p = os.path.join(out_dir, fname)
            with open(p, "wb") as f:
                f.write(ttf_bytes)
            print(f"Wrote {p} ({len(ttf_bytes)} bytes)")

        woff_path = os.path.join(out_dir, style["woff_file"])
        with open(woff_path, "wb") as f:
            f.write(woff_bytes)
        print(f"Wrote {woff_path} ({len(woff_bytes)} bytes)")

        svg_path = os.path.join(out_dir, style["svg_file"])
        with open(svg_path, "w", encoding="utf-8") as f:
            f.write(svg_text)
        print(f"Wrote {svg_path} ({len(svg_text)} bytes)")

        print(f"Compiled {style['typo_subfamily']} ({len(glyphs)} glyphs).")
    set_stroke_metrics(40, 37)


if __name__ == "__main__":
    main()

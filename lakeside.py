#!/usr/bin/env python3
"""Lakeside seasons for the terminal: a dotted, truecolor port of ThreeJS/ThreeJSDottedLakesideSeasons/index.html (no dependencies).

Run:       python3 lakeside.py
Snapshot:  python3 lakeside.py --at 9     (one plain-text frame at t = 9 s, then exit)
           The frame is sized to the terminal; set COLUMNS and LINES to pick a size.

Keys:  Space pause · N next season · R restart · Q/Esc quit

Each terminal cell is one dot. The scene function is the same as the web shader (hash, noise, fbm,
curves, layers). Everything that does not move is computed once per terminal size; each frame only
mixes the season colours and adds ripples, sparkles, the swing, the strands and the falling particles.
"""
import argparse
import math
import os
import select
import shutil
import sys
import time

try:
    import termios
    import tty
except ImportError:  # non-POSIX: run without keyboard controls
    termios = tty = None

# ---------- timeline and layout ----------
CYCLE = 24.0
SEASON_MARKS = (4, 10.5, 18.5, 21, 28)     # N jumps to the next of these (same as the web page)
FPS = 30
CELL_ASPECT = 0.5                          # terminal cell width / height
TX = 0.20                                  # trunk x in scene units
MIN_COLS, MIN_ROWS = 20, 8

# ---------- colours (scene colours are 0..1, terminal colours 0..255) ----------
BG = (5, 7, 10)                            # #05070a
HUD_COL = (0x8A, 0x90, 0xA0)
HUD_DIM = (0x5D, 0x62, 0x72)
GOLD = (0xFF, 0xC9, 0x6B)
DOT_GAIN = 1.08                            # the web dot pass draws c * 1.08
GLYPH_BRIGHT, GLYPH_MID, GLYPH_DIM = "●", "•", "·"
VAL_BRIGHT, VAL_MID = 0.30, 0.10           # brightest channel of the shown colour (0..1) that picks the glyph

SKY_S, SKY_A, SKY_W = (0.80, 0.95, 0.90), (0.93, 0.90, 0.74), (0.82, 0.87, 0.94)
TREE_S, TREE_A, TREE_W = (0.12, 0.30, 0.20), (0.42, 0.32, 0.18), (0.45, 0.50, 0.62)
TREE_SNOW = (0.9, 0.93, 0.97)
LAKE_S, LAKE_W = (0.03, 0.42, 0.50), (0.18, 0.26, 0.40)
LAKE_GLOW = (0.6, 0.9, 0.9)
GRASS_S, GRASS_A = (0.50, 0.70, 0.14), (0.86, 0.64, 0.18)
LITTER_A, LITTER_B = (0.95, 0.42, 0.06), (1.0, 0.78, 0.25)
BANK_SNOW = (0.88, 0.92, 0.99)
BEAM_COL = (1.0, 0.96, 0.8)
ROPE_COL = (0.86, 0.72, 0.45)
SEAT_COL = (0.66, 0.46, 0.24)
TRUNK_COL = (0.22, 0.14, 0.09)
BRANCH_COL = (0.24, 0.15, 0.09)
SUN_COL = (1.0, 1.0, 0.86)
STRAND_BARE = (0.34, 0.25, 0.16)
FLAKE_COL = (0.96, 0.98, 1.0)
FALL_A, FALL_B = (1.0, 0.5, 0.08), (0.95, 0.78, 0.22)
LEAF_GREEN = ((0.02, 0.10, 0.03), (0.10, 0.30, 0.06), (0.40, 0.66, 0.10), (0.85, 0.96, 0.36))
LEAF_AUTUMN = ((0.22, 0.03, 0.0), (0.62, 0.13, 0.02), (0.97, 0.44, 0.05), (1.0, 0.80, 0.30))

SEAT_V, SEAT_HALF = 0.7025, 0.0085         # web: 0.694 < v < 0.711; kept at least one row tall here
FBM_AMP = (0.5, 0.25, 0.125, 0.0625, 0.03125)
FBM_MUL = tuple(2.03 ** k for k in range(5))

floor = math.floor
sin = math.sin


# ---------- shader helpers (same maths as the GLSL) ----------
def ss(a, b, x):
    t = (x - a) / (b - a)
    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
    return t * t * (3.0 - 2.0 * t)


def hash2(x, y):
    x = (x * 123.34) % 1.0
    y = (y * 456.21) % 1.0
    d = x * (x + 45.32) + y * (y + 45.32)
    return ((x + d) * (y + d)) % 1.0


def noise(x, y):
    ix, iy = floor(x), floor(y)
    fx, fy = x - ix, y - iy
    fx = fx * fx * (3.0 - 2.0 * fx)
    fy = fy * fy * (3.0 - 2.0 * fy)
    a, b = hash2(ix, iy), hash2(ix + 1, iy)
    c, d = hash2(ix, iy + 1), hash2(ix + 1, iy + 1)
    lo = a + (b - a) * fx
    return lo + (c + (d - c) * fx - lo) * fy


def fbm(x, y):
    s, a = 0.0, 0.5
    for _ in range(5):
        s += a * noise(x, y)
        x *= 2.03
        y *= 2.03
        a *= 0.5
    return s


def mix3(a, b, k):
    return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k)


def scale3(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def ramp4(stops, x):
    x = (0.0 if x < 0.0 else 1.0 if x > 1.0 else x) * 3.0
    if x < 1.0:
        return mix3(stops[0], stops[1], x)
    if x < 2.0:
        return mix3(stops[1], stops[2], x - 1.0)
    return mix3(stops[2], stops[3], x - 2.0)


def leaf_ramp(lum, autumn):
    return mix3(ramp4(LEAF_GREEN, lum), ramp4(LEAF_AUTUMN, lum), autumn)


def cub(p0, p1, p2, p3, t):
    s = 1.0 - t
    a, b, c, d = s * s * s, 3.0 * s * s * t, 3.0 * s * t * t, t * t * t
    return (a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1])


def d_seg(px, py, ax, ay, bx, by):
    pax, pay, bax, bay = px - ax, py - ay, bx - ax, by - ay
    h = (pax * bax + pay * bay) / (bax * bax + bay * bay)
    h = 0.0 if h < 0.0 else 1.0 if h > 1.0 else h
    return math.hypot(pax - bax * h, pay - bay * h)


def nearest_on(points, x, y):
    """Distance to the closest sample point and its index (first one wins, like the shader loop)."""
    best, bi = 1e9, 0
    for k, (cx, cy) in enumerate(points):
        d = math.hypot(x - cx, y - cy)
        if d < best:
            best, bi = d, k
    return best, bi


def in_box(box, x, y):
    return box[0] <= x <= box[1] and box[2] <= y <= box[3]


def bbox(points, margin):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (min(xs) - margin, max(xs) + margin, min(ys) - margin, max(ys) + margin)


# ---------- season timeline (port of seasonParams) ----------
def season_params(t):
    c = t % CYCLE
    autumn = ss(4, 7, c) if c < 12 else 0.0
    leaf = 1 - 0.95 * ss(7, 10.5, c) if c < 12 else ss(18.5, 21, c)
    snow = ss(10, 12, c) * (1 - ss(18, 21, c))
    winter = ss(10, 12.5, c) * (1 - ss(18, 20.5, c))
    fall = ss(6, 7.5, c) * (1 - ss(10, 11.5, c))
    flakes = ss(11, 12.5, c) * (1 - ss(17.5, 19, c))
    litter = ss(7, 10, c) * (1 - ss(11, 12.5, c))
    beam = (1 - winter) * (0.55 + 0.45 * (1 - autumn))
    name = "summer" if c < 4 or c >= 21 else "autumn" if c < 10.5 else "winter" if c < 18.5 else "spring"
    return {"c": c, "autumn": autumn, "leaf": leaf, "snow": snow, "winter": winter, "fall": fall,
            "flakes": flakes, "litter": litter, "beam": beam, "name": name}


def swing_angle(t):
    return 0.5 * sin(t * 1.4)


class Lattice(dict):
    """One row and octave of the lake ripple noise, collapsed to 1D: ix -> mix(hash(ix,iy), hash(ix,iy+1), fy).
    Filled lazily because the ripple drifts sideways forever."""
    __slots__ = ("iy", "fy")

    def __init__(self, y):
        super().__init__()
        self.iy = floor(y)
        f = y - self.iy
        self.fy = f * f * (3.0 - 2.0 * f)

    def __missing__(self, ix):
        a = hash2(ix, self.iy)
        v = a + (hash2(ix, self.iy + 1) - a) * self.fy
        self[ix] = v
        return v


# ---------- static precompute (once per terminal size) ----------
def build(cols, rows):
    A = cols * CELL_ASPECT / rows          # scene width in units of its height
    px = 1.0 / rows                        # one dot (row height) in scene units
    cw = A / cols                          # one cell width in scene units
    N = cols * rows
    B0, B1, B2, B3 = (TX + 0.03, 0.26), (TX + 0.30 * (A - TX), -0.02), (TX + 0.72 * (A - TX), 0.03), (A + 0.05, 0.20)
    bpts = [cub(B0, B1, B2, B3, k / 56.0) for k in range(57)]

    def branch_y(x):
        best, y = 1e9, 0.0
        for qx, qy in bpts:
            d = abs(qx - x)
            if d < best:
                best, y = d, qy
        return y

    limb1 = [cub((TX - 0.02, 0.30), (TX - 0.06, 0.15), (TX - 0.12, 0.06), (TX - 0.22, -0.05), k / 32.0) for k in range(33)]
    limb2 = [cub(cub(B0, B1, B2, B3, 0.22), (TX + 0.30, -0.02), (TX + 0.42, -0.06), (TX + 0.55, -0.12), k / 32.0)
             for k in range(33)]
    twigs = []                             # in cell units, so each twig is a one-dot line
    for k in range(26):
        ts = 0.1 + 0.88 * hash2(k, 1.0)
        a = cub(B0, B1, B2, B3, ts)
        up = 1.0 if hash2(k, 2.0) < 0.5 else -1.0
        ang = 1.5708 + up * (0.5 + 0.8 * hash2(k, 3.0))
        ln = 0.04 + 0.07 * hash2(k, 4.0)
        b = (a[0] + math.cos(ang) * 0.7 * ln, a[1] - math.sin(ang) * up * ln)
        ax, ay, bx, by = a[0] / cw, a[1] / px, b[0] / cw, b[1] / px
        twigs.append((ax, ay, bx, by, (min(ax, bx) - 1, max(ax, bx) + 1, min(ay, by) - 1, max(ay, by) + 1)))
    box_b, box_l1, box_l2 = bbox(bpts, 0.06), bbox(limb1, 0.04), bbox(limb2, 0.02)

    shore_top = [0.40 + 0.02 * fbm((c + 0.5) * cw * 9.0, 2.0) for c in range(cols)]
    bank_top = [0.735 + 0.01 * fbm((c + 0.5) * cw * 14.0, 1.0) for c in range(cols)]
    solid = [None] * N
    sky, tree, bank, canopy = [], [], [], []
    lake_rows = []

    for r in range(rows):
        v = (r + 0.5) * px
        cy = rows - 1 - r                  # the shader's cell.y counts from the bottom
        tc = TX - 0.04 * (1.0 - v)
        tw = 0.07 + 0.04 * v + 0.06 * ss(0.66, 0.8, v)
        tw_top = tw * (0.55 + 0.45 * ss(0.0, 0.35, v))
        edge_n = 0.015 * (fbm(v * 30.0, 3.0) - 0.5)
        beam_v = ss(0.12, 0.32, v) * ss(0.9, 0.5, v)
        lake_cells = []
        for c in range(cols):
            i = r * cols + c
            x = (c + 0.5) * cw

            # ---- solids: trunk, branch, limbs, twigs (static colours, drawn over the swing)
            s_col = None
            if v < 0.80 and abs(x - tc) < tw_top + edge_n:
                bark = 0.5 + 0.7 * fbm(x * 70.0, v * 7.0)
                s_col = scale3(TRUNK_COL, bark * (0.5 + 0.75 * ss(tc - tw, tc + tw, x)))
            if in_box(box_b, x, v):
                d, k = nearest_on(bpts, x, v)
                tt = k / 56.0
                thick = (0.045 + (0.007 - 0.045) * tt ** 0.6) * (0.85 + 0.3 * fbm(tt * 30.0, 0.0))
                if d < thick:
                    s_col = scale3(BRANCH_COL, (0.6 + 0.6 * fbm(x * 60.0, v * 60.0)) * (1.15 if d < thick * 0.4 else 0.9))
            if in_box(box_l1, x, v):
                d, k = nearest_on(limb1, x, v)
                if d < 0.035 + (0.012 - 0.035) * k / 32.0:
                    s_col = scale3(TRUNK_COL, 0.6 + 0.6 * fbm(x * 60.0, v * 60.0))
            if in_box(box_l2, x, v):
                d, k = nearest_on(limb2, x, v)
                if d < 0.018 + (0.006 - 0.018) * k / 32.0:
                    s_col = TRUNK_COL
            gx, gy = c + 0.5, r + 0.5
            for ax, ay, bx, by, box in twigs:
                if in_box(box, gx, gy) and d_seg(gx, gy, ax, ay, bx, by) < 0.55:
                    s_col = BRANCH_COL
            solid[i] = s_col

            # ---- base layers (skipped under solids, which overwrite them)
            if s_col is None:
                bm = 0.0
                if beam_v > 0.0:
                    bx_ = x * 0.8 - v * 0.6
                    bm = (0.5 + 0.5 * sin(bx_ * 20.0 + 1.0)) ** 5 * beam_v * ss(0.2, 0.6, fbm(bx_ * 8.0, 1.0)) * 0.26
                if v > bank_top[c]:
                    n = fbm(x * 40.0, v * 14.0)
                    sh = math.hypot((x - (TX + 0.35)) / 0.42, (v - 0.88) / 0.09) + 0.5 * (fbm(x * 6.0, v * 6.0) - 0.5)
                    shadow = ss(1.15, 0.7, sh)
                    dapple = ss(0.6, 0.68, fbm(x * 13.0 + 4.0, v * 13.0 + 4.0))
                    litter_col = mix3(LITTER_A, LITTER_B, hash2(c, cy))
                    bank.append((i, 0.65 + 0.6 * n, hash2(c * 2.3, cy * 2.3), litter_col, fbm(x * 7.0, v * 7.0) * 0.95,
                                 0.92 + 0.1 * n, shadow, dapple, bm))
                elif v > 0.45:
                    g = math.exp(-((x - 0.42 * A) ** 2 / 0.03 + (v - 0.585) ** 2 / 0.003))
                    lake_cells.append((i, x * 5.0, g, 0.993 - 0.25 * g, c, cy, bm))
                elif v > shore_top[c]:
                    tree.append((i, 0.7 + 0.45 * fbm(x * 30.0, v * 30.0), hash2(c * 1.7, cy * 1.7) > 0.75, bm))
                else:
                    sky.append((i, 0.85 + 0.15 * fbm(x * 5.0, v * 5.0), bm))

            # ---- canopy (cover can only pass 0.45 above v = 0.52)
            if v < 0.52:
                wx = x + 0.2 * fbm(x * 3.0 + 1.0, v * 3.0 + 1.0)
                wy = v + 0.2 * fbm(x * 3.0 + 5.0, v * 3.0 + 5.0)
                cover = fbm(wx * 4.5 + 1.7, wy * 6.0 + 1.7) + (0.30 - v) * 2.4 - 0.25 * ss(TX + 0.1, TX - 0.05, x)
                cb = ss(0.52, 0.55, cover)
                if hash2(c * 1.37, cy * 1.37) >= 0.55:
                    cb = max(cb, ss(0.45, 0.52, cover))
                if cb > 0.0:
                    tone = fbm(wx * 22.0 + 3.0, wy * 22.0 + 3.0)
                    lit = (tone - 0.42) * 2.2 + (0.33 - v) * 0.7 + 0.25
                    lit = 0.0 if lit < 0.0 else 1.0 if lit > 1.0 else lit
                    fac = 0.72 + 0.56 * hash2(c * 1.91, cy * 1.91)
                    canopy.append((i, cb, hash2(c * 0.73, cy * 0.73), scale3(ramp4(LEAF_GREEN, lit), fac),
                                   scale3(ramp4(LEAF_AUTUMN, lit), fac), ss(0.80, 0.88, fbm(x * 3.5 + 3.0, v * 3.5 + 3.0))))
        if lake_cells:
            tabs = [(FBM_MUL[k], FBM_AMP[k], Lattice(v * 30.0 * FBM_MUL[k])) for k in range(5)]
            lake_rows.append((tabs, v * 300.0, 0.80 + 0.35 * ss(0.53, 0.45, v), lake_cells))

    # hanging strands: one candidate per column, sway and length change per frame
    strands = []
    for c in range(cols):
        xc = (c + 0.5) * cw
        if xc < TX + 0.1 or xc > A - 0.02:
            continue
        h = hash2(c, 7.0)
        if h > 0.55:
            continue
        top = branch_y(xc) + 0.005
        ln = 0.05 + 0.40 * hash2(c, 3.0)
        r0, r1 = max(0, int(top * rows - 0.5)), min(rows - 1, int((top + ln) * rows + 0.5))
        gaps = {r: hash2(c, r) >= 0.15 for r in range(r0, r1 + 1)}
        strands.append((c, h, top, ln, 0.55 + 0.35 * hash2(c, 9.0), gaps))

    s0, sw = TX + 0.52 * (A - TX), 0.24
    ropes = [(s0 + k * sw, branch_y(s0 + k * sw) + 0.01, 0.01 if k == 0 else -0.01) for k in range(2)]
    return {"cols": cols, "rows": rows, "A": A, "px": px, "cw": cw, "solid": solid, "sky": sky, "tree": tree,
            "bank": bank, "lake_rows": lake_rows, "canopy": canopy, "strands": strands, "s0": s0, "sw": sw,
            "ropes": ropes, "spark_step": None, "sparks": set(), "frames": 0}


# ---------- per frame ----------
def render(S, t):
    """Colour of every cell at time t (scene colours, 0..1). Only the time-varying parts are computed here."""
    sp = season_params(t)
    au, lf, sn, wi = sp["autumn"], sp["leaf"], sp["snow"], sp["winter"]
    fa, fl, li, be = sp["fall"], sp["flakes"], sp["litter"], sp["beam"]
    cols, rows, A, px, cw = S["cols"], S["rows"], S["A"], S["px"], S["cw"]
    solid = S["solid"]
    col = solid[:]
    bcr, bcg, bcb = BEAM_COL[0] * be, BEAM_COL[1] * be, BEAM_COL[2] * be

    # sky
    sr, sg, sb = mix3(mix3(SKY_S, SKY_A, au), SKY_W, wi)
    for i, k, bm in S["sky"]:
        col[i] = (sr * k + bcr * bm, sg * k + bcg * bm, sb * k + bcb * bm)

    # far treeline (snow-tipped in deep winter)
    tr, tg, tb = mix3(mix3(TREE_S, TREE_A, au), TREE_W, wi)
    snowy_on = wi > 0.5
    for i, k, snowy, bm in S["tree"]:
        r, g, b = tr * k, tg * k, tb * k
        if snowy_on and snowy:
            r, g, b = r * 0.2 + TREE_SNOW[0] * 0.8, g * 0.2 + TREE_SNOW[1] * 0.8, b * 0.2 + TREE_SNOW[2] * 0.8
        col[i] = (r + bcr * bm, g + bcg * bm, b + bcb * bm)

    # lake: drifting ripples, sun sparkles, glow
    lr, lg, lb = mix3(LAKE_S, LAKE_W, wi)
    step = floor(t * 8.0)
    if step != S["spark_step"]:
        off = step * 1.31
        S["spark_step"] = step
        S["sparks"] = {i for _, _, _, cells in S["lake_rows"] for i, _, _, thr, c, cy, _ in cells
                       if hash2(c + off, cy + off) >= thr}
    sparks, spark_k, glow_k = S["sparks"], 1.0 - 0.75 * wi, 0.18 * (1.0 - wi)
    drift = t * 0.25
    S["frames"] += 1
    for tabs, ph, fade, cells in S["lake_rows"]:
        if S["frames"] % 900 == 0:         # the ripple lattice only grows; drop what has drifted past
            for _, _, tab in tabs:
                tab.clear()
        for i, x5, g, _, _, _, bm in cells:
            X = x5 + drift
            f = 0.0
            for m, a, tab in tabs:
                xo = X * m
                ix = floor(xo)
                u = xo - ix
                u = u * u * (3.0 - 2.0 * u)
                lo = tab[ix]
                f += a * (lo + (tab[ix + 1] - lo) * u)
            k = fade + 0.14 * sin(ph + f * 8.0)
            r, gg, b = lr * k, lg * k, lb * k
            if i in sparks:
                s = spark_k * (0.6 + 0.4 * g)
                r, gg, b = r + (1.0 - r) * s, gg + (1.0 - gg) * s, b + (1.0 - b) * s
            gk = g * glow_k
            col[i] = (r + LAKE_GLOW[0] * gk + bcr * bm, gg + LAKE_GLOW[1] * gk + bcg * bm, b + LAKE_GLOW[2] * gk + bcb * bm)

    # grass bank: litter, snow cover, tree shadow with dapples
    gr, gg_, gb = mix3(GRASS_S, GRASS_A, au)
    lthr = 1.0 - 0.4 * li if li > 0.0 else 2.0
    leaf_k, dap_k = 0.35 + 0.65 * lf, 1.0 - wi
    for i, base, h23, lcol, snowf, snowc, shadow, dapple, bm in S["bank"]:
        if h23 > lthr:
            r, g, b = lcol
        else:
            r, g, b = gr * base, gg_ * base, gb * base
        m = (sn - snowf) * 10.0
        if m > 0.0:
            m = 1.0 if m > 1.0 else m * m * (3.0 - 2.0 * m)
            r += (BANK_SNOW[0] * snowc - r) * m
            g += (BANK_SNOW[1] * snowc - g) * m
            b += (BANK_SNOW[2] * snowc - b) * m
        mul = 1.0 + (0.38 + 0.5 * dapple * dap_k - 1.0) * shadow * leaf_k
        col[i] = (r * mul + bcr * bm, g * mul + bcg * bm, b * mul + bcb * bm)

    # swing: two ropes from the branch and a seat over the water (solids stay on top)
    sx = sin(swing_angle(t)) * 0.05
    for xa, ya, lean in S["ropes"]:
        for r in range(max(0, int(ya * rows)), min(rows, int(0.70 * rows) + 1)):
            v = (r + 0.5) * px
            if not ya < v < 0.70:
                continue
            f = (v - ya) / (0.70 - ya)
            xr = (xa + lean * f + sx * f) / cw
            for c in range(int(xr - 0.5) - 1, int(xr - 0.5) + 2):
                if 0 <= c < cols and abs(c + 0.5 - xr) < 0.55 and solid[r * cols + c] is None:
                    col[r * cols + c] = ROPE_COL
    half = max(SEAT_HALF, 0.5 * px)
    x0, x1 = S["s0"] - 0.005 + sx, S["s0"] + S["sw"] + 0.005 + sx
    for r in range(rows):
        if abs((r + 0.5) * px - SEAT_V) < half:
            for c in range(max(0, int(x0 / cw - 0.5)), min(cols, int(x1 / cw + 0.5) + 1)):
                x = (c + 0.5) * cw
                i = r * cols + c
                if x0 < x < x1 and solid[i] is None:
                    col[i] = scale3(SEAT_COL, 0.8 + 0.3 * hash2(c, rows - 1 - r))

    # canopy leaves (thinned as leaves drop) and sunlit patches
    sun_k = 0.7 * (1.0 - wi)
    for i, cb, h73, gc, ac, sun in S["canopy"]:
        if lf < h73:
            continue
        if cb > 0.5:
            col[i] = (gc[0] + (ac[0] - gc[0]) * au, gc[1] + (ac[1] - gc[1]) * au, gc[2] + (ac[2] - gc[2]) * au)
        s = sun * cb * sun_k
        if s > 0.0:
            r, g, b = col[i]
            col[i] = (r + (SUN_COL[0] - r) * s, g + (SUN_COL[1] - g) * s, b + (SUN_COL[2] - b) * s)

    # hanging strands: thin, swaying; sparse bare twigs in winter
    keep, len_k, bare = 0.10 + 0.45 * lf, 0.35 + 0.65 * lf, max(wi, 1.0 - lf)
    for c, h, top, ln0, sl0, gaps in S["strands"]:
        if h > keep:
            continue
        ln = ln0 * len_k
        wave = sin(t * 1.2 + c * 0.6) * 1.1
        for r, gap in gaps.items():
            if not gap:
                continue
            v = (r + 0.5) * px
            if v < top or v > top + ln:
                continue
            fr = (v - top) / ln
            target = c + wave * fr ** 1.4
            X = floor(target + 0.5)
            if abs(X - target) < 0.5 and abs(X - c) <= 1 and 0 <= X < cols:
                col[r * cols + X] = mix3(leaf_ramp(sl0 - 0.25 * fr, au), STRAND_BARE, bare)

    # falling leaves and snow, about one dot each
    if fl > 0.0 or fa > 0.0:
        fthr = 1.0 - 0.18 * fl if fl > 0.0 else 2.0
        lthr = 0.08 * fa if fa > 0.0 else -1.0
        for layer in range(3):
            sc, spd, off = 9.0 + layer * 4.0, 1.0 + layer * 0.45, layer * 17.0
            shift = t * spd
            dots = rows / sc
            for iy in range(floor(-shift), floor(sc - shift) + 1):
                rc = (iy + 0.5 + shift) / sc * rows - 0.5
                for ix in range(-1, floor(A * sc + 0.35) + 1):
                    h = hash2(ix + off, iy + off)
                    flake = h > fthr
                    if not flake and not h < lthr:
                        continue
                    rad2 = 0.25 if flake else 0.64
                    paint = FLAKE_COL if flake else mix3(FALL_A, FALL_B, hash2(ix, iy))
                    for r in range(round(rc) - 1, round(rc) + 2):
                        if not 0 <= r < rows:
                            continue
                        v = (r + 0.5) * px
                        if not flake and v >= 0.82:
                            continue
                        py = v * sc - shift
                        if floor(py) != iy:
                            continue
                        dy = (py - iy - 0.5) * dots
                        wob = sin(py * 0.6 + layer * 2.0 + t) * 0.35
                        cc = (ix + 0.5 - wob) / sc / cw - 0.5
                        for c in range(round(cc) - 1, round(cc) + 2):
                            if not 0 <= c < cols:
                                continue
                            pxv = (c + 0.5) * cw * sc + wob
                            if floor(pxv) != ix:
                                continue
                            dx = (pxv - ix - 0.5) * dots / CELL_ASPECT
                            if dx * dx + dy * dy < rad2:
                                col[r * cols + c] = paint
    return col, sp


# ---------- output ----------
_ANSI = {}


def _cell(rgb_int, ansi):
    """Glyph (and colour escape) for one dot, cached by its 24-bit colour."""
    key = rgb_int if ansi else -1 - rgb_int
    s = _ANSI.get(key)
    if s is None:
        r, g, b = rgb_int >> 16, (rgb_int >> 8) & 255, rgb_int & 255
        val = max(r, g, b) / 255.0
        glyph = GLYPH_BRIGHT if val >= VAL_BRIGHT else GLYPH_MID if val >= VAL_MID else GLYPH_DIM
        s = "\x1b[38;2;%d;%d;%dm%s" % (r, g, b, glyph) if ansi else glyph
        if len(_ANSI) > 300000:
            _ANSI.clear()
        _ANSI[key] = s
    return s


def cells_of(col, ansi):
    k = 255.0 * DOT_GAIN
    get = _ANSI.get
    out = []
    append = out.append
    for r, g, b in col:
        r, g, b = int(r * k), int(g * k), int(b * k)
        key = ((r if r < 255 else 255) << 16) | ((g if g < 255 else 255) << 8) | (b if b < 255 else 255)
        s = get(key if ansi else -1 - key)
        append(s if s is not None else _cell(key, ansi))
    return out


def hud_text(sp, t, paused):
    deg = floor(swing_angle(t) * 57.3 + 0.5)
    left = " lakeside · %s  leaves %d%%  snow %d%%  swing %s%d° %s" % (
        sp["name"], floor(sp["leaf"] * 100 + 0.5), floor(sp["snow"] * 100 + 0.5),
        "+" if deg >= 0 else "-", abs(deg), " paused " if paused else "")
    return left, " t %05.2fs " % t, " Space pause · N next season · R restart · Q quit "


def overlay(cells, cols, rows, sp, t, paused, ansi):
    """HUD on the last line, clock at the top right, keys at the bottom right when they fit."""
    left, clock, keys = hud_text(sp, t, paused)

    def put(r, c0, text, rgb):
        for j, ch in enumerate(text):
            if 0 <= c0 + j < cols:
                cells[r * cols + c0 + j] = ("\x1b[38;2;%d;%d;%dm%s" % (rgb + (ch,))) if ansi else ch

    put(rows - 1, 0, left[:cols], HUD_COL)
    if len(left) + len(keys) + 2 <= cols:
        put(rows - 1, cols - len(keys), keys, HUD_DIM)
    if rows > 1 and len(clock) <= cols:
        put(0, cols - len(clock), clock, GOLD)


def frame_string(S, t, paused, ansi=True):
    col, sp = render(S, t)
    cells = cells_of(col, ansi)
    cols, rows = S["cols"], S["rows"]
    overlay(cells, cols, rows, sp, t, paused, ansi)
    body = ("\r\n" if ansi else "\n").join("".join(cells[r * cols:(r + 1) * cols]) for r in range(rows))
    if ansi:
        return "\x1b[H\x1b[48;2;%d;%d;%dm" % BG + body
    return body


# ---------- input ----------
def read_keys(fd):
    """Keys pressed since the last frame. Escape sequences (arrows etc.) are skipped; a lone Esc is 'esc'."""
    data = b""
    while select.select([fd], [], [], 0)[0]:
        chunk = os.read(fd, 64)
        if not chunk:
            break
        data += chunk
    text = data.decode(errors="ignore")
    keys, i = [], 0
    while i < len(text):
        ch = text[i]
        if ch == "\x1b":
            if text[i + 1:i + 2] in ("[", "O"):
                j = i + 2
                while j < len(text) and not ("@" <= text[j] <= "~"):
                    j += 1
                i = j + 1
                continue
            keys.append("esc")
        else:
            keys.append(ch.lower())
        i += 1
    return keys


def next_season(t):
    c = season_params(t)["c"]
    return t + next(m for m in SEASON_MARKS if m > c + 0.01) - c


def parse_args(argv):
    ap = argparse.ArgumentParser(description="Lakeside seasons as truecolor dots in the terminal.")
    ap.add_argument("--at", type=float, metavar="T", help="print one plain-text frame at T seconds and exit")
    return ap.parse_args(argv)


def main():
    args = parse_args(sys.argv[1:])
    if args.at is not None:
        cols, rows = shutil.get_terminal_size((120, 40))
        cols, rows = max(MIN_COLS, cols), max(MIN_ROWS, rows)
        print(frame_string(build(cols, rows), args.at, False, ansi=False))
        return

    out = sys.stdout
    fd = sys.stdin.fileno()
    old = None
    if termios and sys.stdin.isatty():
        old = termios.tcgetattr(fd)
        tty.setcbreak(fd)
    out.write("\x1b[?1049h\x1b[?25l\x1b[48;2;%d;%d;%dm\x1b[2J" % BG)
    out.flush()
    t, paused, last, size, S = 0.0, False, time.monotonic(), None, None
    try:
        while True:
            now = time.monotonic()
            dt, last = min(0.1, now - last), now
            for k in read_keys(fd) if old else []:
                if k in ("q", "esc"):
                    return
                if k == " ":
                    paused = not paused
                elif k == "r":
                    t = 0.0
                elif k == "n":
                    t = next_season(t)
            if not paused:
                t += dt
            cols, rows = shutil.get_terminal_size((120, 40))
            if (cols, rows) != size:
                size = (cols, rows)
                out.write("\x1b[48;2;%d;%d;%dm\x1b[2J" % BG)
                S = build(cols, rows) if cols >= MIN_COLS and rows >= MIN_ROWS else None
                last = time.monotonic()    # the rebuild is not scene time
            if S is None:
                out.write("\x1b[H\x1b[38;2;%d;%d;%dmMake the terminal at least %dx%d." % (HUD_COL + (MIN_COLS, MIN_ROWS)))
                out.flush()
                time.sleep(0.3)
                continue
            out.write(frame_string(S, t, paused))
            out.flush()
            time.sleep(max(0.0, 1.0 / FPS - (time.monotonic() - now)))
    except KeyboardInterrupt:
        pass
    finally:
        if old:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
        out.write("\x1b[0m\x1b[2J\x1b[?25h\x1b[?1049l")
        out.flush()


if __name__ == "__main__":
    main()

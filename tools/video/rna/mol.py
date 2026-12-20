"""Draws real RNA coordinates (PDB files) with cairo: a smooth backbone tube through the P atoms and a
stick for each base (C1' to the centre of its ring), sorted back to front, turning about the vertical axis."""
import math

INK = (0x1c / 255, 0x1f / 255, 0x24 / 255)
SLATE = (0x8a / 255, 0x94 / 255, 0xa1 / 255)
GOLD = (0xc4 / 255, 0x9a / 255, 0x2c / 255)
def hx(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


# (outline, fill) for strand 1 and strand 2
NEUTRAL = [(hx("#2a2f37"), hx("#525a66")), (hx("#6f7987"), hx("#a9b2be"))]   # single s2m hairpin
KC_PAL = [(hx("#1f3552"), hx("#41658f")), (hx("#4f6f96"), hx("#9db5d2"))]    # kissing complex: blue
ED_PAL = [(hx("#1c463c"), hx("#3b7565")), (hx("#4f8576"), hx("#9cc6b8"))]    # extended duplex: green
RING = {"N1", "C2", "N3", "C4", "C5", "C6", "N7", "C8", "N9"}


def load(path, gold=(), chains=None):
    """gold: residue numbers whose bases are drawn gold. Takes the first alternate location only."""
    res = {}
    for l in open(path):
        if not l.startswith(("ATOM", "HETATM")) or l[16] not in " A":
            continue
        ch = l[21]
        if chains and ch not in chains:
            continue
        name, rn = l[12:16].strip(), int(l[22:26])
        xyz = (float(l[30:38]), float(l[38:46]), float(l[46:54]))
        res.setdefault((ch, rn), {"_res": l[17:20].strip()[-1:]})[name] = xyz
    mol = {"chains": {}}
    allpts = []
    tips = {}
    for (ch, rn), at in sorted(res.items()):
        if "C1'" not in at:
            continue
        # the base's tip, where it meets its partner: N1 of a purine, N3 of a pyrimidine
        tip = at.get("N1") if "N9" in at else at.get("N3")
        if not tip:
            continue
        cen = tip
        c = mol["chains"].setdefault(ch, {"P": [], "bases": []})
        if "P" in at:
            c["P"].append(at["P"])
        else:  # first residue may have no phosphate: start the tube at its C4' / C5'
            c["P"].append(at.get("C5'", at.get("C4'", at["C1'"])))
        c["bases"].append((at["C1'"], cen, rn in gold, rn))
        tips[(ch, rn)] = (at["_res"], cen, at["C1'"], rn in gold)
        allpts += [at["C1'"], cen]
    # centre and put the long axis along x
    n = len(allpts)
    m = tuple(sum(p[i] for p in allpts) / n for i in range(3))
    cov = [[sum((p[i] - m[i]) * (p[j] - m[j]) for p in allpts) / n for j in range(3)] for i in range(3)]
    axes = power_axes(cov)
    def T(p):
        q = (p[0] - m[0], p[1] - m[1], p[2] - m[2])
        return tuple(sum(q[k] * ax[k] for k in range(3)) for ax in axes)
    # base pairs from the coordinates: Watson-Crick or G-U wobble, N1 (purine) to N3 (pyrimidine)
    # within 3.3 A, not between neighbours on one strand; each base keeps its closest partner
    ok = {"AU", "UA", "GC", "CG", "GU", "UG"}
    cand = []
    keys = sorted(tips)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if a[0] == b[0] and abs(a[1] - b[1]) < 3:
                continue
            if tips[a][0] + tips[b][0] in ok:
                d = math.dist(tips[a][1], tips[b][1])
                if d < 3.3:
                    cand.append((d, a, b))
    used, pairs = set(), []
    for d, a, b in sorted(cand):
        if a in used or b in used:
            continue
        used |= {a, b}
        pairs.append((a, b))
    names = sorted(mol["chains"])
    mol["pairs"] = [(T(tips[a][2]), T(tips[b][2]), names.index(a[0]), names.index(b[0]), tips[a][3], tips[b][3])
                    for a, b in pairs]
    for c in mol["chains"].values():
        c["P"] = [T(p) for p in c["P"]]
        c["bases"] = [(T(a), T(b), g, rn) for a, b, g, rn in c["bases"]]
    for ch, c in mol["chains"].items():           # unpaired bases stay as short sticks
        c["bases"] = [x for x in c["bases"] if (ch, x[3]) not in used]
    pts = [p for c in mol["chains"].values() for p in c["P"]]
    mol["extent"] = max(abs(p[0]) for p in pts)
    return mol


def power_axes(cov):
    """Eigenvectors of a 3x3 symmetric matrix, largest first (power iteration with deflation)."""
    axes = []
    A = [row[:] for row in cov]
    for _ in range(3):
        v = [1.0, 0.7, 0.3]
        for _ in range(200):
            w = [sum(A[i][j] * v[j] for j in range(3)) for i in range(3)]
            for a in axes:
                d = sum(w[i] * a[i] for i in range(3))
                w = [w[i] - d * a[i] for i in range(3)]
            nrm = math.sqrt(sum(x * x for x in w)) or 1
            v = [x / nrm for x in w]
        axes.append(v)
    # right-handed
    a, b = axes[0], axes[1]
    axes[2] = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    return axes


def spline(pts, sub=6):
    out = []
    for i in range(len(pts) - 1):
        p0 = pts[max(i - 1, 0)]; p1 = pts[i]; p2 = pts[i + 1]; p3 = pts[min(i + 2, len(pts) - 1)]
        for k in range(sub):
            t = k / sub
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in range(3)))
    out.append(pts[-1])
    return out


def mix(c, k):
    """Fade a colour toward white by k (0..1) for depth."""
    return tuple(c[i] + (1 - c[i]) * k for i in range(3))


def draw(ctx, mol, cx, cy, height, spin, tilt=0.18, alpha=1.0, gold_k=1.0, outline=True, pal=None):
    """Stands the molecule's long axis upright, `height` pixels tall, spun by `spin` radians about it."""
    s = height / (2 * mol["extent"])
    cs, ss, ct, st = math.cos(spin), math.sin(spin), math.cos(tilt), math.sin(tilt)
    def P(p):
        x, y, z = p                     # x = long axis
        y, z = y * cs - z * ss, y * ss + z * cs
        x, z = x * ct - z * st, x * st + z * ct
        return (cx + y * s, cy - x * s, z)
    segs = []
    pal = pal or NEUTRAL
    names = sorted(mol["chains"])
    for ci, ch in enumerate(names):
        c = mol["chains"][ch]
        dark, light = pal[ci % 2]
        tube = [P(p) for p in spline(c["P"], 8)]
        for a, b in zip(tube, tube[1:]):
            segs.append(((a[2] + b[2]) / 2, "tube", a, b, (dark, light)))
        for c1, tip, g, rn in c["bases"]:
            a, b = P(c1), P(tip)
            col = ((0x87/255, 0x63/255, 0x1a/255), GOLD) if g else (dark, light)
            if g and gold_k < 1:
                col = tuple(tuple(col[k][i] * gold_k + (dark, light)[k][i] * (1 - gold_k) for i in range(3)) for k in range(2))
            segs.append(((a[2] + b[2]) / 2 + 0.01, "base", a, b, col))
    gold_c = ((0x87/255, 0x63/255, 0x1a/255), GOLD)
    for c1a, c1b, ia, ib, ga, gb in mol.get("pairs", []):
        a, b = P(c1a), P(c1b)
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)
        for end, ci, g in ((a, ia, ga), (b, ib, gb)):
            col = pal[ci % len(pal)]
            if g:
                col = tuple(tuple(gold_c[k][i] * gold_k + col[k][i] * (1 - gold_k) for i in range(3)) for k in range(2))
            segs.append(((end[2] + m[2]) / 2 + 0.01, "rung", end, m, col))
    zs = [z for z, *_ in segs]
    zmin, zmax = min(zs), max(zs)
    segs.sort(key=lambda x: x[0])
    # draw in small batches, outlines first, so the tube reads as one smooth band
    B = 40
    for i in range(0, len(segs), B):
        batch = segs[i:i + B]
        for stage in ((0, 1, 2) if outline else (1, 2)):
            for z, kind, a, b, (dark, light) in batch:
                depth = (zmax - z) / (zmax - zmin + 1e-9)      # 0 front .. 1 back
                fade = 0.5 * depth
                w = s * {"tube": 2.2, "rung": 1.25, "base": 1.25}[kind] * (1 - 0.2 * depth)
                if stage == 0:
                    ctx.set_source_rgba(*mix(dark, fade * 0.8), alpha)
                    ctx.set_line_width(w + s * 0.6)
                elif stage == 1:
                    ctx.set_source_rgba(*mix(light, fade), alpha)
                    ctx.set_line_width(w)
                else:                                   # a soft highlight, so tubes read as round
                    if kind == "base":
                        continue
                    ctx.set_source_rgba(*mix(mix(light, 0.45), fade), alpha)
                    ctx.set_line_width(w * 0.3)
                    off = -w * 0.2
                    ctx.move_to(a[0] + off * 0.4, a[1] + off); ctx.line_to(b[0] + off * 0.4, b[1] + off); ctx.stroke()
                    continue
                ctx.move_to(a[0], a[1]); ctx.line_to(b[0], b[1]); ctx.stroke()


# ---------- glossy, glowing style (bright tubes on a dark panel) ----------
GLOW_KC = [(hx("#2f6fd6"), hx("#7fc0ff")), (hx("#5b8fe8"), hx("#b6dcff"))]     # (start, end) colour along each strand
GLOW_ED = [(hx("#139c86"), hx("#6fe6c4")), (hx("#3bb89c"), hx("#b2f5df"))]
GLOW_S2M = [(hx("#7d8db0"), hx("#d6def0")), (hx("#7d8db0"), hx("#d6def0"))]
AMBER = hx("#f4b740")
PANEL_BG = hx("#0b1628")


def lerp3(a, b, k):
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))


def draw_glow(ctx, mol, cx, cy, height, spin, tilt=0.18, alpha=1.0, gold_k=1.0, pal=None, bg=PANEL_BG):
    """Like draw(), but in the glossy style: a soft glow, a colour that runs along each strand,
    and a thin highlight on every tube and base. Meant for a dark background `bg`."""
    s = height / (2 * mol["extent"])
    cs, ss, ct, st = math.cos(spin), math.sin(spin), math.cos(tilt), math.sin(tilt)
    def P(p):
        x, y, z = p
        y, z = y * cs - z * ss, y * ss + z * cs
        x, z = x * ct - z * st, x * st + z * ct
        return (cx + y * s, cy - x * s, z)
    pal = pal or GLOW_S2M
    segs = []
    for ci, ch in enumerate(sorted(mol["chains"])):
        c = mol["chains"][ch]
        c0, c1 = pal[ci % len(pal)]
        tube = [P(p) for p in spline(c["P"], 5)]
        n = len(tube) - 1
        for i, (a, b) in enumerate(zip(tube, tube[1:])):
            segs.append(((a[2] + b[2]) / 2, "tube", a, b, lerp3(c0, c1, i / max(n, 1))))
        nb = len(c["bases"])
        for j, (c1_, tip, g, rn) in enumerate(c["bases"]):
            a, b = P(c1_), P(tip)
            col = lerp3(c0, c1, j / max(nb - 1, 1))
            if g:
                col = lerp3(col, AMBER, gold_k)
            segs.append(((a[2] + b[2]) / 2 + 0.01, "base", a, b, col))
    zs = [z for z, *_ in segs]
    zmin, zmax = min(zs), max(zs)
    segs.sort(key=lambda x: x[0])
    ctx.set_line_cap(1)  # round
    B = 10
    for i in range(0, len(segs), B):
        batch = segs[i:i + B]
        for stage in (0, 1, 2):          # glow, body, highlight
            for z, kind, a, b, col in batch:
                depth = (zmax - z) / (zmax - zmin + 1e-9)
                fade = 0.6 * depth
                c = lerp3(col, bg, fade)
                w = s * (2.0 if kind == "tube" else 1.45) * (1 - 0.25 * depth)
                if stage == 0:
                    ctx.set_source_rgba(*c, alpha * 0.16 * (1 - depth))
                    ctx.set_line_width(w * 2.6)
                elif stage == 1:
                    ctx.set_source_rgba(*c, alpha)
                    ctx.set_line_width(w)
                else:
                    hl = lerp3(c, (1, 1, 1), 0.55 * (1 - depth))
                    ctx.set_source_rgba(*hl, alpha)
                    ctx.set_line_width(max(w * 0.28, 1.0))
                    off = -w * 0.22
                    ctx.move_to(a[0] + off * 0.5, a[1] + off); ctx.line_to(b[0] + off * 0.5, b[1] + off); ctx.stroke()
                    continue
                ctx.move_to(a[0], a[1]); ctx.line_to(b[0], b[1]); ctx.stroke()

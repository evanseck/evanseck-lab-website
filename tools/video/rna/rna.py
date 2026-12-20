"""
Research explainer video 1: RNA kissing complexes (Evanseck group, ACS Phys. Chem. Au 2025, 5, 410-424).
Vertical 1080x1920, 30 fps. Each scene renders to its own mp4; then they are joined.
    python rna.py            # all scenes + join
    python rna.py still 3 4.2   # one frame of scene 3 at 4.2 s -> still.png
"""
import math, subprocess, sys, os
import cairocffi as cairo

W, H, FPS = 1080, 1920, 30
INK = (0x1c/255, 0x1f/255, 0x24/255)
TEXT = (0x1f/255, 0x22/255, 0x28/255)
MUTED = (0x54/255, 0x5b/255, 0x66/255)
LINE = (0xe2/255, 0xe4/255, 0xe7/255)
STRONG = (0xc9/255, 0xcd/255, 0xd3/255)
GOLD = (0xc4/255, 0x9a/255, 0x2c/255)
GOLDT = (0x87/255, 0x63/255, 0x1a/255)
BEAD = (0x9a/255, 0xa1/255, 0xab/255)
SERIF = "CMU Serif"
KC_C = (0x1f/255, 0x35/255, 0x52/255, 0x9d/255, 0xb5/255, 0xd2/255, 0x4f/255, 0x6f/255, 0x96/255)   # backbone, rung, bead
ED_C = (0x1c/255, 0x46/255, 0x3c/255, 0x9c/255, 0xc6/255, 0xb8/255, 0x4f/255, 0x85/255, 0x76/255)
GREY_C = INK + STRONG + BEAD
OUT = os.path.dirname(os.path.abspath(__file__))


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def ramp(t, a, b):
    return ease((t - a) / (b - a)) if b > a else float(t >= a)


def lerp(a, b, k):
    return a + (b - a) * k


# ---------- text ----------
def font(ctx, size, bold=False, italic=False):
    ctx.select_font_face(SERIF, cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)


def wrap(ctx, s, maxw):
    lines = []
    for para in s.split("\n"):
        cur = ""
        for w in para.split():
            trial = (cur + " " + w).strip()
            if ctx.text_extents(trial)[4] <= maxw or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def text(ctx, s, x, y, size, color=TEXT, alpha=1.0, bold=False, italic=False, align="left", maxw=None, lh=1.28):
    """Draws wrapped text with its first baseline at y; returns the y below the last line."""
    font(ctx, size, bold, italic)
    lines = wrap(ctx, s, maxw) if maxw else s.split("\n")
    ctx.set_source_rgba(*color, alpha)
    for ln in lines:
        adv = ctx.text_extents(ln)[4]
        xx = x - adv / 2 if align == "center" else (x - adv if align == "right" else x)
        ctx.move_to(xx, y)
        ctx.show_text(ln)
        y += size * lh
    return y


def frame_chrome(ctx, kicker, k=1.0):
    """White page, gold rule and kicker at the top, group name at the bottom."""
    ctx.set_source_rgb(1, 1, 1)
    ctx.paint()
    ctx.set_source_rgb(*GOLD)
    ctx.rectangle(90, 150, 90 * k, 6)
    ctx.fill()
    text(ctx, kicker.upper(), 90, 215, 30, GOLDT, bold=True)
    text(ctx, "Evanseck Research Group  ·  Duquesne University", W / 2, H - 90, 28, MUTED, align="center")


def headline(ctx, s, t, start=0.15, y=320, size=66):
    a = ramp(t, start, start + 0.6)
    return text(ctx, s, 90, y + 18 * (1 - a), size, INK, a, bold=True, maxw=W - 180, lh=1.12)


def caption(ctx, s, t, start, y=1560, size=44):
    a = ramp(t, start, start + 0.6)
    return text(ctx, s, 90, y + 14 * (1 - a), size, TEXT, a, maxw=W - 180, lh=1.3)


# ---------- molecules ----------
def rot(p, ang, about=(0, 0)):
    x, y = p[0] - about[0], p[1] - about[1]
    c, s = math.cos(ang), math.sin(ang)
    return (about[0] + c * x - s * y, about[1] + s * x + c * y)


def tf(p, ang, dx, dy):
    q = rot(p, ang)
    return (q[0] + dx, q[1] + dy)


def bead(ctx, p, r, color, alpha=1.0):
    ctx.set_source_rgba(*color, alpha)
    ctx.arc(p[0], p[1], r, 0, 2 * math.pi)
    ctx.fill()


def hairpin_geom(R=78, stem=300, w=54, nstem=7, nloop=11, ngold=4):
    """A hairpin in its own frame: loop centred at (0,0) opening to the left, stem along -x.
    Returns backbone polyline, stem rungs, loop beads (with a gold flag for the palindrome)."""
    phi = math.asin((w / 2) / R)
    a0, a1 = math.pi + phi, 3 * math.pi - phi
    x0 = -R * math.cos(phi)
    top = [(x0 - stem + i * stem / 40, -w / 2) for i in range(41)]
    arc = [(R * math.cos(a), R * math.sin(a)) for a in [a0 + (a1 - a0) * i / 60 for i in range(61)]]
    bot = [(x0 - i * stem / 40, w / 2) for i in range(41)]
    backbone = top + arc + bot
    rungs = [((x0 - 20 - i * (stem - 30) / (nstem - 1), -w / 2), (x0 - 20 - i * (stem - 30) / (nstem - 1), w / 2))
             for i in range(nstem)]
    # the palindrome (ngold bases) is centred on the side facing the partner loop; the other
    # loop bases fill the rest of the arc (11 loop nucleotides in all, as in the s2m terminal loop)
    step = math.radians(27)
    golds = [(k - (ngold - 1) / 2) * step for k in range(ngold)]
    top_end, bot_start = golds[0] - step, golds[-1] + step          # angles just past the palindrome
    rest = nloop - ngold
    n_top = (rest + 1) // 2
    n_bot = rest - n_top
    lo, hi = a0 - 2 * math.pi, a1 - 2 * math.pi                     # same arc, written as -pi..pi
    pad = math.radians(14)
    tops = [lo + pad + (top_end - lo - pad) * i / max(n_top - 1, 1) for i in range(n_top)]
    bots = [bot_start + (hi - pad - bot_start) * i / max(n_bot - 1, 1) for i in range(n_bot)]
    loop = [((R * math.cos(a), R * math.sin(a)), False) for a in tops]
    loop += [((R * math.cos(a), R * math.sin(a)), True) for a in golds]
    loop += [((R * math.cos(a), R * math.sin(a)), False) for a in bots]
    return backbone, rungs, loop


HP_R, HP_W = 78, 54
HP = hairpin_geom(R=HP_R, w=HP_W)


def draw_hairpin(ctx, ang, dx, dy, alpha=1.0, gold=True, bend=0.0, col=None):
    """bend: angle (radians) by which the stem is swung about the point where it meets the loop."""
    backbone, rungs, loop = HP
    jx = -HP_R * math.cos(math.asin(HP_W / 2 / HP_R))
    def stem(p):
        return rot(p, bend, (jx, 0)) if p[0] < jx - 0.5 else p
    T = lambda p: tf(stem(p), ang, dx, dy)
    c = col or GREY_C
    BB, RG, BD = c[0:3], c[3:6], c[6:9]
    ctx.set_line_width(7)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for a, b in rungs:
        ctx.set_source_rgba(*RG, alpha)
        ctx.move_to(*T(a)); ctx.line_to(*T(b)); ctx.stroke()
    ctx.set_source_rgba(*BB, alpha)
    pts = [T(p) for p in backbone]
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.stroke()
    for a, b in rungs:
        bead(ctx, T(a), 10, BD, alpha)
        bead(ctx, T(b), 10, BD, alpha)
    golds = []
    for p, g in loop:
        q = T(p)
        bead(ctx, q, 13 if g and gold else 10, GOLD if g and gold else BD, alpha)
        if g:
            golds.append(q)
    return golds


def kissing(ctx, cx, cy, kink_deg, approach=1.0, pair=1.0, alpha=1.0, col=KC_C):
    """Two hairpins meeting loop to loop at (cx, cy). kink_deg = angle between the two stems
    (180 = straight). approach 0..1 slides them in from the sides; pair 0..1 draws the gold base pairs."""
    R = 78
    sep = R + 46 + (1 - approach) * 330
    half = math.radians((180 - kink_deg) / 2)
    ga = draw_hairpin(ctx, 0.0, cx - sep, cy, alpha, bend=half, col=col)
    gb = draw_hairpin(ctx, math.pi, cx + sep, cy, alpha, bend=-half, col=col)
    a_c, b_c = (cx - sep, cy), (cx + sep, cy)
    if pair > 0:
        # pair the gold beads across the gap, matched by position along the line between the two loops
        ux, uy = b_c[0] - a_c[0], b_c[1] - a_c[1]
        L = math.hypot(ux, uy) or 1
        nx, ny = -uy / L, ux / L
        key = lambda q: q[0] * nx + q[1] * ny
        ga_s, gb_s = sorted(ga, key=key), sorted(gb, key=key)
        n = min(len(ga_s), len(gb_s))
        ctx.set_line_width(6)
        for i in range(n):
            if i / n >= pair:
                break
            pa, pb = ga_s[i], gb_s[i]
            ctx.set_source_rgba(*GOLD, alpha)
            ctx.move_to(*pa); ctx.line_to(*pb); ctx.stroke()
            bead(ctx, pa, 13, GOLD, alpha); bead(ctx, pb, 13, GOLD, alpha)


def duplex(ctx, cx, cy, length=820, w=54, bend_deg=180, alpha=1.0, triplets=False, n=18, ngold=4, col=ED_C):
    """A straight (or slightly bent) double helix drawn as a ladder; the middle rungs are gold."""
    half = math.radians((180 - bend_deg) / 2)
    pts_top, pts_bot, rungs = [], [], []
    # centre line bends smoothly: the direction turns by up to +-half around the middle
    def direction(s_):
        a = half * math.tanh(s_ / 110.0)
        return math.cos(a), -math.sin(a)
    def centre(s_):
        steps = 60
        x = y = 0.0
        for k in range(steps):
            u = s_ * (k + 0.5) / steps
            dx_, dy_ = direction(u)
            x += dx_ * s_ / steps; y += dy_ * s_ / steps
        return cx + x, cy + y
    for i in range(n):
        s_ = -length / 2 + i * length / (n - 1)
        px, py = centre(s_)
        tx, ty = direction(s_)
        nx, ny = -ty, tx
        t = (px + nx * w / 2, py + ny * w / 2)
        b = (px - nx * w / 2, py - ny * w / 2)
        pts_top.append(t); pts_bot.append(b)
        rungs.append((t, b, abs(i - (n - 1) / 2) <= (ngold - 1) / 2))
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_width(7)
    for t, b, g in rungs:
        ctx.set_source_rgba(*(GOLD if g else col[3:6]), alpha)
        ctx.move_to(*t); ctx.line_to(*b); ctx.stroke()
    for pts in (pts_top, pts_bot):
        ctx.set_source_rgba(*col[0:3], alpha)
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.stroke()
    for t, b, g in rungs:
        bead(ctx, t, 13 if g else 10, GOLD if g else col[6:9], alpha)
        bead(ctx, b, 13 if g else 10, GOLD if g else col[6:9], alpha)


def angle_marker(ctx, cx, cy, deg, r, label, alpha=1.0):
    """Arc showing the angle between two arms that open to the left and right."""
    half = math.radians((180 - deg) / 2)
    ctx.set_source_rgba(*GOLDT, alpha)
    ctx.set_line_width(4)
    ctx.set_dash([10, 8])
    a0 = math.pi + half      # left arm direction (pointing left, rotated by +half)
    a1 = 2 * math.pi - half  # right arm direction
    ctx.arc(cx, cy, r, a0, a1)
    ctx.stroke()
    ctx.set_dash([])
    text(ctx, label, cx, cy - r - 22, 44, GOLDT, alpha, bold=True, align="center")


# ---------- scenes ----------
def s1(ctx, t, d):  # hook
    frame_chrome(ctx, "RNA structure and dynamics", ramp(t, 0, 0.8))
    headline(ctx, "Two copies of a virus's RNA can grab each other by their loops.", t, 0.2, y=380, size=76)
    a = ramp(t, 1.2, 2.0)
    kissing(ctx, W / 2, 1180, 120, approach=ramp(t, 1.4, 3.6), pair=ramp(t, 3.4, 4.3), alpha=a)


def s2(ctx, t, d):  # hairpins and palindromes
    frame_chrome(ctx, "RNA structure and dynamics")
    headline(ctx, "A kissing complex", t, 0.1)
    kissing(ctx, W / 2, 1000, 120, approach=ramp(t, 0.3, 2.6), pair=ramp(t, 2.6, 4.0))
    y = caption(ctx, "Each RNA folds into a hairpin. The loops carry a palindrome (gold): a sequence that can pair with itself.", t, 0.6, y=1440)
    caption(ctx, "So two copies pair loop to loop.", t, 3.0, y=y + 20)


def s3(ctx, t, d):  # rearrangement to extended duplex
    frame_chrome(ctx, "RNA structure and dynamics")
    headline(ctx, "…which can rearrange into an extended duplex", t, 0.1)
    k = ramp(t, 1.6, 3.6)
    kissing(ctx, W / 2, 1000, 120, alpha=1 - k)
    duplex(ctx, W / 2, 1000, alpha=k)
    caption(ctx, "The stems open and re-pair with the other copy, making one long, straighter double helix.", t, 3.2, y=1440)


def s4(ctx, t, d):  # what gels show
    frame_chrome(ctx, "RNA structure and dynamics")
    headline(ctx, "Experiments show these dimers form. Not what they look like.", t, 0.1)
    a = ramp(t, 0.8, 1.6)
    gx, gy, gw, gh = 300, 640, 480, 760
    ctx.set_source_rgba(0.94, 0.95, 0.96, a)
    ctx.rectangle(gx, gy, gw, gh); ctx.fill()
    ctx.set_source_rgba(*STRONG, a)
    ctx.set_line_width(3)
    ctx.rectangle(gx, gy, gw, gh); ctx.stroke()
    lanes = [gx + gw * 0.3, gx + gw * 0.7]
    for x in lanes:
        ctx.set_source_rgba(*MUTED, a)
        ctx.rectangle(x - 60, gy + 30, 120, 18); ctx.fill()
    # lane 1: monomer only; lane 2: monomer + two dimer bands (slower, higher)
    bands = [(lanes[0], gy + 600, 1.0), (lanes[1], gy + 600, 0.6), (lanes[1], gy + 300, ramp(t, 1.8, 2.6)), (lanes[1], gy + 380, ramp(t, 2.2, 3.0))]
    for x, y, b in bands:
        ctx.set_source_rgba(*INK, a * b * 0.85)
        ctx.rectangle(x - 60, y, 120, 22); ctx.fill()
    text(ctx, "monomer", gx - 24, gy + 620, 34, MUTED, a, align="right")
    text(ctx, "dimers", gx + gw + 24, gy + 355, 34, GOLDT, ramp(t, 2.4, 3.0), bold=True)
    text(ctx, "gel (illustration)", W / 2, gy + gh + 50, 30, MUTED, a, italic=True, align="center")
    caption(ctx, "Gels showed that the s2m element of SARS-CoV and SARS-CoV-2 forms dimers. But there were no 3D structures to explain them.", t, 3.0, y=1560)


def s5(ctx, t, d):  # method + validation
    frame_chrome(ctx, "RNA structure and dynamics")
    headline(ctx, "So we predicted the 3D structures", t, 0.1)
    a = ramp(t, 0.6, 1.4)
    # predicted (gold, dashed) over known (ink) to show agreement
    ctx.save()
    kissing(ctx, W / 2, 960, 118, alpha=a * 0.35)
    ctx.restore()
    off = 14 * (1 - ramp(t, 1.6, 3.6))
    ctx.save(); ctx.translate(off, -off)
    kissing(ctx, W / 2, 960, 124, alpha=a)
    ctx.restore()
    text(ctx, "known structure (faint)  ·  prediction (bold)", W / 2, 1300, 30, MUTED, a, italic=True, align="center")
    y = caption(ctx, "First, a test on HIV-1, whose structures are known: the predictions landed within 3.3 Å of the crystal structures, on average.", t, 1.4, y=1440)
    caption(ctx, "Then: blind predictions for coronavirus s2m, refined with molecular dynamics.", t, 4.6, y=y + 20)


def s6(ctx, t, d):  # shapes / angles
    frame_chrome(ctx, "RNA structure and dynamics")
    headline(ctx, "Finding 1: the shapes differ", t, 0.1)
    a1, a2 = ramp(t, 0.6, 1.4), ramp(t, 2.4, 3.2)
    kissing(ctx, W / 2, 820, 100, alpha=a1)
    text(ctx, "Kissing complexes: kinked, 63°–133°", W / 2, 1000, 40, INK, a1, bold=True, align="center")
    duplex(ctx, W / 2, 1210, length=760, bend_deg=145, alpha=a2)
    text(ctx, "Extended duplexes: straighter, 127°–156°", W / 2, 1340, 40, INK, a2, bold=True, align="center")
    caption(ctx, "A kinked dimer moves through a gel differently from a straight one, which fits what the gels showed.", t, 4.2, y=1520)


def s7(ctx, t, d):  # stability
    frame_chrome(ctx, "RNA structure and dynamics")
    headline(ctx, "Finding 2: why some dimers hold on better", t, 0.1)
    a1, a2 = ramp(t, 0.6, 1.4), ramp(t, 2.2, 3.0)
    # SARS-CoV: stacked triplets (extra bead stacked on each gold pair)
    text(ctx, "SARS-CoV", 90, 590, 44, INK, a1, bold=True)
    for i in range(4):
        x = 250 + i * 170
        ctx.set_source_rgba(*GOLD, a1); ctx.set_line_width(7)
        ctx.move_to(x, 650); ctx.line_to(x, 770); ctx.stroke()
        bead(ctx, (x, 650), 15, GOLD, a1); bead(ctx, (x, 770), 15, GOLD, a1)
        bead(ctx, (x + 48, 710), 15, GOLDT, a1)
        ctx.set_source_rgba(*GOLDT, a1); ctx.set_line_width(4); ctx.set_dash([6, 6])
        ctx.move_to(x, 710); ctx.line_to(x + 48, 710); ctx.stroke(); ctx.set_dash([])
    text(ctx, "base triplets, stacked on each other", 90, 850, 38, GOLDT, a1, italic=True)
    text(ctx, "SARS-CoV-2 and Delta", 90, 1030, 44, INK, a2, bold=True)
    for i in range(4):
        x = 250 + i * 170
        ctx.set_source_rgba(*GOLD, a2); ctx.set_line_width(7)
        ctx.move_to(x, 1090); ctx.line_to(x, 1210); ctx.stroke()
        bead(ctx, (x, 1090), 15, GOLD, a2); bead(ctx, (x, 1210), 15, GOLD, a2)
    text(ctx, "ordinary base pairs only", 90, 1310, 38, MUTED, a2, italic=True)
    caption(ctx, "Fewer contacts holding the loops together: consistent with the weaker dimer bands for SARS-CoV-2 and Delta.", t, 3.6, y=1500)


def s8(ctx, t, d):  # takeaway + credit
    frame_chrome(ctx, "RNA structure and dynamics")
    headline(ctx, "Why it matters", t, 0.1)
    y = caption(ctx, "Atom-level pictures of how viral RNAs pair are a starting point for designing drugs that break those contacts apart.", t, 0.5, y=540, size=50)
    a = ramp(t, 2.0, 2.8)
    kissing(ctx, W / 2, 1120, 120, alpha=a * 0.9)
    a2 = ramp(t, 2.8, 3.6)
    yy = text(ctx, "Kensinger, Makowski, Mihailescu & Evanseck,", W / 2, 1480, 32, MUTED, a2, align="center")
    yy = text(ctx, "ACS Phys. Chem. Au 2025, 5, 410–424", W / 2, yy, 32, MUTED, a2, italic=True, align="center")
    text(ctx, "Drawings are illustrations, not simulation output.", W / 2, yy + 30, 28, MUTED, a2, italic=True, align="center")


SCENES = [(s1, 5.0), (s2, 7.5), (s3, 6.5), (s4, 7.5), (s5, 8.5), (s6, 8.0), (s7, 8.0), (s8, 6.5)]
FADE = 0.35


def render_frame(fn, t, d):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    fn(ctx, t, d)
    k = min(1.0, t / FADE, (d - t) / FADE)
    if k < 1:
        ctx.set_source_rgba(1, 1, 1, 1 - max(k, 0))
        ctx.paint()
    return surf


def render_scene(i):
    fn, d = SCENES[i]
    tmp, out = f"{OUT}/scene{i + 1}.tmp.mp4", f"{OUT}/scene{i + 1}.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                          "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
    for f in range(int(round(d * FPS))):
        p.stdin.write(bytes(render_frame(fn, f / FPS, d).get_data()))
    p.stdin.close()
    if p.wait() == 0:
        os.replace(tmp, out)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "still":
        i, t = int(sys.argv[2]) - 1, float(sys.argv[3])
        render_frame(SCENES[i][0], t, SCENES[i][1]).write_to_png(f"{OUT}/still-{i + 1}.png")
    else:
        which = [int(x) - 1 for x in sys.argv[1:]] or range(len(SCENES))
        for i in which:
            render_scene(i)
        if not sys.argv[1:]:
            with open(f"{OUT}/list.txt", "w") as f:
                f.writelines(f"file 'scene{i + 1}.mp4'\n" for i in range(len(SCENES)))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{OUT}/list.txt",
                            "-c", "copy", "-movflags", "+faststart", f"{OUT}/rna-kissing-complexes.mp4"], check=True)

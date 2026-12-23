"""
RNA explainer 3: the Omicron s2m hairpin. Every statement is quoted from the paper (PMC12621595, open access).
Matzel, Makowski, Kensinger, Oxenfarth, Wirtz Martin, Evanseck & Schwalbe, RNA 2025, 31, 1766-1787
(doi 10.1261/rna.080576.125).
Structures: 1XJR SARS-CoV s2m crystal structure; 9QZJ the Omicron s2m NMR structure, model 1 (RCSB PDB).
    python omicron.py                 # all scenes + join
    python omicron.py still 3 4.2     # one frame
"""
import math, os, subprocess, sys
import cairocffi as cairo
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "rna"))
sys.path.insert(0, os.path.join(HERE, ".."))
import narrate
T = narrate.Timing(HERE, hold={4: 1.5})            # when the voice says what (cues.json)
import mol
from rna import W, H, FPS, INK, TEXT, MUTED, GOLD, GOLDT, ramp, text, font, wrap, frame_chrome, headline, bead

_text = text


def text(ctx, s, *a, **k):
    """CMU Serif has no prime (U+2032): the 3′ and H1′ primes are set with the closing quote glyph."""
    return _text(ctx, s.replace("\u2032", "\u2019"), *a, **k)


OUT = HERE
NAME = "rna-s2m-omicron"
S2M1 = mol.load(os.path.join(HERE, "..", "rna", "pdb", "rcsb_pdb", "1XJR.pdb"))
CITE = "Matzel et al., RNA 2025"
KICK = "RNA structure and dynamics"
MOL_Y, MOL_H = 850, 700
LOOP = {8: "C", 9: "U", 10: "A", 11: "C", 12: "A"}     # pentaloop, nt 8-12 (paper numbering 1-19)
UAC = (9, 10, 11)
GREY = (0.45, 0.48, 0.53)
ACC = mol.hx("#7a4fb3")                                 # violet: the pentaloop


# ---------- the Omicron hairpin in 3D ----------
def first_model(path):
    """9QZJ holds 20 NMR models: keep model 1 only."""
    out, seen = [], False
    for l in open(path):
        if l.startswith("MODEL"):
            if seen:
                break
            seen = True
        if l.startswith(("ATOM", "HETATM")):
            out.append(l)
    tmp = os.path.join(os.environ.get("TMPDIR", "/tmp"), "9QZJ_model1.pdb")
    open(tmp, "w").writelines(out + ["END\n"])
    return tmp


PDB9 = os.path.join(HERE, "pdb", "9QZJ.pdb")
REAL = os.path.exists(PDB9)
OMI = mol.load(first_model(PDB9), gold=UAC) if REAL else None
OMI_LABEL = "s2m from Omicron \u00b7 NMR structure, PDB 9QZJ (model 1)"


# ---------- helpers ----------
def quote(ctx, s, t, start, y=1430, size=42, cite=True):
    """A quotation from the paper: gold bar, the words in quotation marks, and the source under it."""
    a = ramp(t, start, start + 0.7)
    s = s.replace("\u2032", "\u2019")
    font(ctx, size)
    lines = wrap(ctx, "\u201c" + s + "\u201d", W - 230)
    y0 = y + 12 * (1 - a)
    yy = text(ctx, "\n".join(lines), 130, y0, size, TEXT, a, lh=1.32)
    if cite:
        yy = text(ctx, "\u2014 " + CITE, 130, yy + 6, 28, GOLDT, a, italic=True)
    ctx.set_source_rgba(*GOLD, a)
    ctx.rectangle(90, y0 - size * 0.85, 6, yy - y0 + size * 0.35 - 28)
    ctx.fill()
    return yy


def label(ctx, s, t, start, y=MOL_Y + MOL_H / 2 + 60, color=MUTED, size=30):
    return text(ctx, s, W / 2, y, size, color, ramp(t, start, start + 0.6), italic=True, align="center", maxw=W - 160)


def spinning(ctx, m, t, a=1.0, gold_k=1.0, speed=0.45, phase=0.0, y=MOL_Y, h=MOL_H, x=W / 2, pal=None):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    mol.draw(ctx, m, x, y, h, spin=phase + speed * t, alpha=a, gold_k=gold_k, pal=pal)


def hairpin2d(ctx, cx, y0, t, alpha=1.0, wiggle=0.0, gold=(), loopcol=None, letters=True, s=1.0):
    """Flat drawing of the 19-nt Omicron hairpin: 7 base pairs (rungs) and the pentaloop C8-A12 on top.
    y0: where the loop meets the stem. wiggle: how much the loop bases jiggle (an illustration of motion)."""
    dx, dy, R = 46 * s, 62 * s, 82 * s
    left = [(cx - dx, y0 + (7 - n) * dy) for n in range(1, 8)]          # nt 1..7, bottom to top
    right = [(cx + dx, y0 + (n - 13) * dy) for n in range(13, 20)]      # nt 13..19, top to bottom
    oc = (cx, y0 - R * 0.62)
    loop = []
    for k, n in enumerate(range(8, 13)):
        th = math.radians(165 - k * 37.5)
        j = wiggle * math.sin(t * (3.1 + 0.9 * k) + k * 1.7)
        jr = wiggle * math.cos(t * (2.3 + 0.7 * k) + k)
        loop.append((oc[0] + (R + 9 * jr * s) * math.cos(th + 0.12 * j), oc[1] - (R + 9 * jr * s) * math.sin(th + 0.12 * j)))
    pts = left + loop + right
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_width(7 * s)
    for i in range(7):
        ctx.set_source_rgba(0.72, 0.75, 0.80, alpha)
        ctx.move_to(*left[i]); ctx.line_to(*right[6 - i]); ctx.stroke()
    ctx.set_source_rgba(*INK, alpha)
    sp = mol.spline([(p[0], p[1], 0) for p in pts], 8)
    ctx.move_to(sp[0][0], sp[0][1])
    for p in sp[1:]:
        ctx.line_to(p[0], p[1])
    ctx.stroke()
    for p in left + right:
        bead(ctx, p, 10 * s, GREY, alpha)
    lc = loopcol or ACC
    for (p, n) in zip(loop, range(8, 13)):
        g = n in gold
        bead(ctx, p, 15 * s, GOLD if g else lc, alpha)
        if letters:
            ux, uy = p[0] - oc[0], p[1] - oc[1]
            L = math.hypot(ux, uy) or 1
            text(ctx, f"{LOOP[n]}{n}", p[0] + ux / L * 52 * s, p[1] + uy / L * 52 * s + 12 * s, 34 * s,
                 GOLDT if g else lc, alpha, bold=True, align="center")
    text(ctx, "5\u2032", left[0][0] - 40 * s, left[0][1] + 12 * s, 30 * s, MUTED, alpha, align="center")
    text(ctx, "3\u2032", right[-1][0] + 40 * s, right[-1][1] + 12 * s, 30 * s, MUTED, alpha, align="center")


def bars(ctx, x0, y0, rows, t, start, maxv, wbar=560, lab_w=250, unit="%", h=40, gap=26):
    """Horizontal bars: rows = (label, value, colour). Values are printed as given in the paper."""
    y = y0
    for i, (lab, v, col, vs) in enumerate(rows):
        a = ramp(t, start + 0.25 * i, start + 0.25 * i + 0.7)
        text(ctx, lab, x0 + lab_w - 18, y + h * 0.72, 30, TEXT, a, align="right")
        ctx.set_source_rgba(*col, a)
        ctx.rectangle(x0 + lab_w, y, wbar * v / maxv * a, h); ctx.fill()
        text(ctx, vs, x0 + lab_w + wbar * v / maxv * a + 14, y + h * 0.72, 30, INK, a, bold=True)
        y += h + gap
    return y


# ---------- scenes ----------
def s1(ctx, t, d):
    frame_chrome(ctx, KICK, ramp(t, 0, 0.8))
    headline(ctx, "A small, conserved viral RNA", t, 0.2)
    spinning(ctx, S2M1, t, ramp(t, 0.4, 1.4))
    label(ctx, "s2m of SARS-CoV (the 2003 virus) \u00b7 crystal structure, PDB 1XJR", t, 1.0)
    quote(ctx, "The stem\u2013loop-II motif (s2m) is a conserved viral RNA element located in the 3\u2032UTR "
               "of different viruses including SARS-CoV-2.", t, 1.6)


def s2(ctx, t, d):
    frame_chrome(ctx, KICK)
    headline(ctx, "Omicron cut it short", t, 0.1)
    a = ramp(t, 0.4, 1.3)
    hairpin2d(ctx, W / 2, 700, t, a)
    label(ctx, "drawing: s2m from Omicron, nucleotides 1\u201319 \u00b7 7 base pairs \u00b7 violet: the 5-nt loop",
          t, 1.2, y=1250)
    quote(ctx, "With the Omicron variant, a large deletion occurred for s2m, resulting in a relatively short "
               "hairpin with an apical pentaloop.", t, 1.6)


def s3(ctx, t, d):
    frame_chrome(ctx, KICK)
    headline(ctx, "Measured by NMR in Frankfurt", t, 0.1)
    if REAL:
        spinning(ctx, OMI, t, ramp(t, 0.3, 1.2), gold_k=0, y=820, h=600)
        label(ctx, OMI_LABEL, t, 0.9, y=1290, size=28)
    else:
        hairpin2d(ctx, W / 2, 700, t, ramp(t, 0.3, 1.2), wiggle=0.6)
        label(ctx, "drawing, not the NMR structure \u00b7 the 20-model NMR bundle is in the PDB as 9QZJ",
              t, 0.9, y=1250, size=28)
    quote(ctx, "We determined the NMR solution structure of s2m_omicron using a variety of torsion-angle "
               "sensitive NMR parameters in addition to NOE distance restraints.", t, 1.5)


def s4(ctx, t, d):
    frame_chrome(ctx, KICK)
    headline(ctx, "The loop moves; the stem holds", t, 0.1)
    a = ramp(t, 0.3, 1.1)
    hairpin2d(ctx, W * 0.30, 690, t, a, wiggle=ramp(t, T.at(4, 3), T.at(4, 3) + 1.0), s=0.85)
    text(ctx, "drawing: the loop", W * 0.30, 1180, 28, MUTED, a, italic=True, align="center")
    text(ctx, "bases jiggle", W * 0.30, 1216, 28, MUTED, a, italic=True, align="center")
    # mean hetNOE values (ribose H1'-C1'): stem 1.14, loop 1.32
    b = ramp(t, 0.9, 1.7)
    text(ctx, "mean hetNOE", W * 0.73, 560, 32, INK, b, bold=True, align="center")
    text(ctx, "(ribose H1\u2032\u2013C1\u2032)", W * 0.73, 600, 28, MUTED, b, italic=True, align="center")
    base, top = 1120, 640
    for i, (lab, v, col) in enumerate((("stem", 1.14, GREY), ("loop", 1.32, ACC))):
        k = ramp(t, T.at(4, 2 + i), T.at(4, 2 + i) + 0.9)
        x = W * 0.73 + (i - 0.5) * 170
        hpx = (base - top) * v / 1.40 * k
        ctx.set_source_rgba(*col, b); ctx.rectangle(x - 55, base - hpx, 110, hpx); ctx.fill()
        text(ctx, f"{v:.2f}", x, base - hpx - 16, 34, INK, k, bold=True, align="center")
        text(ctx, lab, x, base + 40, 30, TEXT, b, align="center")
    ctx.set_source_rgba(*MUTED, b); ctx.set_line_width(2)
    ctx.move_to(W * 0.73 - 200, base); ctx.line_to(W * 0.73 + 200, base); ctx.stroke()
    quote(ctx, "Overall, we detected significantly higher hetNOE values for the loop nucleotides U9, A10, C11, "
               "and A12.", t, T.at(4, 3), y=1360)
    quote(ctx, "These data indicate structural diversity and dynamics within the loop of s2m_omicron.",
          t, T.at(4, 3) + 1.6, y=1600, cite=False)


def s5(ctx, t, d):
    frame_chrome(ctx, KICK)
    headline(ctx, "Twenty structures, three main states", t, 0.1)
    # the 20 structures of the NMR bundle (PDB 9QZJ), coloured by state: A 9, B 5, C 3, exotic 3
    groups = [("state A", 9, mol.hx("#41658f")), ("state B", 5, mol.hx("#3b7565")),
              ("state C", 3, ACC), ("\u201cexotic\u201d", 3, (0.62, 0.65, 0.70))]
    y = 560
    k = 0
    g0 = T.at(5, 2) + 0.4
    for gi, (name, n, col) in enumerate(groups):
        a = ramp(t, g0 + 0.5 * gi, g0 + 0.6 + 0.5 * gi)
        text(ctx, name, 330, y + 14, 36, INK, a, bold=True, align="right")
        for j in range(n):
            bead(ctx, (390 + j * 64, y), 24 * (0.6 + 0.4 * ramp(t, g0 + 0.5 * gi + 0.05 * j, g0 + 0.5 + 0.5 * gi + 0.05 * j)), col, a)
        text(ctx, str(n), 390 + n * 64 + 10, y + 14, 36, col, a, bold=True)
        y += 120
        k += n
    label(ctx, "each dot: one of the 20 structures in the NMR bundle (PDB 9QZJ)", t, T.at(5, 2) + 2.4, y=y + 10)
    quote(ctx, "Nine out of the 20 structures were assigned to state A, five to state B, and three to state C.",
          t, T.at(5, 2) + 1.6, y=1250)
    quote(ctx, "The main difference between all structures is based on the relative orientation of A10, C11 "
               "and A12.", t, T.at(5, 3), y=1520, cite=False)


def s6(ctx, t, d):
    frame_chrome(ctx, KICK)
    headline(ctx, "Simulation, checked against experiment", t, 0.1)
    # left: ten 1-microsecond runs
    a = ramp(t, 0.3, 1.0)
    text(ctx, "10 runs \u00d7 1 \u00b5s", 90, 560, 34, INK, a, bold=True)
    for i in range(10):
        k = ramp(t, 0.5 + 0.08 * i, 2.2 + 0.08 * i)
        ctx.set_source_rgba(0.88, 0.89, 0.91, a); ctx.rectangle(90, 590 + i * 30, 330, 16); ctx.fill()
        ctx.set_source_rgba(*mol.hx("#41658f"), a); ctx.rectangle(90, 590 + i * 30, 330 * k, 16); ctx.fill()
    text(ctx, "Goethe University Frankfurt: NMR", 90, 920, 26, MUTED, a, italic=True)
    text(ctx, "Duquesne: molecular dynamics", 90, 955, 26, MUTED, a, italic=True)
    # right: populations before and after reweighting (MD -> BME)
    m0 = T.at(6, 2)
    b = ramp(t, m0 - 1.6, m0 - 0.9)
    text(ctx, "share of the ensemble", 760, 560, 30, INK, b, bold=True, align="center")
    text(ctx, "MD \u2192 after reweighting", 760, 596, 26, MUTED, b, italic=True, align="center")
    rows = [("State B/C", 66.8, 75.1), ("State A", 10.9, 16.3), ("Exotic", 22.3, 8.6)]
    y = 640
    for i, (nm, v0, v1) in enumerate(rows):
        c = ramp(t, m0 - 1.4 + 0.3 * i, m0 - 0.7 + 0.3 * i)
        mv = ramp(t, T.at(6, 3) + 1.6, T.at(6, 3) + 4.0)
        v = v0 + (v1 - v0) * mv
        text(ctx, nm, 520, y + 22, 26, TEXT, c)
        ctx.set_source_rgba(*(GOLD if nm == "Exotic" else mol.hx("#3b7565")), c)
        ctx.rectangle(520, y + 34, 360 * v / 80, 22); ctx.fill()
        text(ctx, f"{v0:.1f}% \u2192 {v1:.1f}%" if mv > 0.98 else f"{v0:.1f}%", 520 + 360 * v / 80 + 10, y + 54,
             24, INK, c, bold=True)
        y += 100
    quote(ctx, "To address this problem, we performed ten 1 microsecond MD-simulations from the NMR structure "
               "bundle as a starting point and applied Bayesian maximum entropy (BME) reweighting to refine the "
               "ensemble with the \u00b3J-coupling constant data.", t, 1.0, y=1110, size=40)


def s7(ctx, t, d):
    frame_chrome(ctx, KICK)
    headline(ctx, "What stays: U, A and C at the tip", t, 0.1)
    a = ramp(t, 0.3, 1.1)
    if REAL:
        spinning(ctx, OMI, t, a, gold_k=ramp(t, T.at(7, 2), T.at(7, 2) + 1.0), y=725, h=440, phase=2.0)
        label(ctx, OMI_LABEL + " \u00b7 gold: U9 A10 C11", t, 1.0, y=1030, size=26)
    else:
        g = UAC if t > T.at(7, 2) else ()
        hairpin2d(ctx, W / 2, 620, t, a, wiggle=0.5 * ramp(t, 1.6, 2.4), gold=g, s=0.8)
        label(ctx, "drawing \u00b7 gold: U9 A10 C11, the tip of the loop", t, 1.6, y=1040, size=28)
    y = quote(ctx, "The tip of both loops consists of the same three nucleotides U, A, and C, and for all s2m "
                   "variants, significant dynamics are present for these nucleotides\u2026", t, T.at(7, 2), y=1160, size=40)
    quote(ctx, "Possibly, this dynamic UAC base triplet is crucial for the still unknown function of s2m.",
          t, T.at(7, 4), y=y + 50, size=40)


def s8(ctx, t, d):
    frame_chrome(ctx, KICK)
    headline(ctx, "In short", t, 0.1)
    quote(ctx, "\u2026our work contributes to the pool of knowledge necessary to make novel structural and "
               "dynamics connections to reveal biological function of s2m.", t, 0.5, y=500, size=46, cite=False)
    a = ramp(t, T.credits, T.credits + 0.8)
    yy = text(ctx, "Matzel, T.; Makowski, J. A.; Kensinger, A. H.; Oxenfarth, A.; Wirtz Martin, M. A.; "
                   "Evanseck, J. D.; Schwalbe, H.", W / 2, 860, 30, INK, a, align="center", maxw=W - 180)
    yy = text(ctx, "Integrated NMR and MD structure and dynamics of the stem\u2013loop-II motif (s2m) from the "
                   "Omicron variant of SARS-CoV-2.", W / 2, yy, 30, INK, a, italic=True, align="center", maxw=W - 200)
    yy = text(ctx, "RNA 2025, 31, 1766\u20131787. doi:10.1261/rna.080576.125", W / 2, yy, 30, INK, a,
              align="center", maxw=W - 160)
    a2 = ramp(t, T.credits + 0.6, T.credits + 1.4)
    yy = text(ctx, "A collaboration of the Schwalbe group (NMR, Goethe University Frankfurt) and the Evanseck "
                   "group (molecular dynamics, Duquesne).", W / 2, yy + 40, 26, MUTED, a2, italic=True,
              align="center", maxw=W - 200)
    credit = ("Structures: 1XJR from RCSB PDB (Robertson et al., 2005)" +
              ("; Omicron s2m NMR structure PDB 9QZJ, model 1 (Matzel et al., 2025). " if REAL else
               ". Omicron s2m NMR structure: PDB 9QZJ (Matzel et al., 2025). ") +
              "Hairpin drawings and charts are illustrations; their numbers are from the paper. " + narrate.CREDIT)
    text(ctx, credit, W / 2, yy + 20, 26, MUTED, a2, italic=True, align="center", maxw=W - 200)


SCENES = [(f, T.end[i]) for i, f in enumerate((s1, s2, s3, s4, s5, s6, s7, s8), 1)]
FADE = 0.35


def render_frame(fn, t, d):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    ctx = cairo.Context(surf)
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
        if len(sys.argv) > 1:
            for i in which:
                render_scene(i)
        else:
            from concurrent.futures import ProcessPoolExecutor
            with ProcessPoolExecutor(2) as ex:
                list(ex.map(render_scene, which))
            with open(f"{OUT}/list.txt", "w") as f:
                f.writelines(f"file 'scene{i + 1}.mp4'\n" for i in range(len(SCENES)))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{OUT}/list.txt",
                            "-c", "copy", "-movflags", "+faststart", f"{OUT}/silent.mp4"], check=True)
        T.add_sound(f"{OUT}/silent.mp4", f"{OUT}/{NAME}.mp4")

"""
RNA explainer, version 2: every statement quoted from the paper, real structures from the PDB.
Kensinger, Makowski, Mihailescu & Evanseck, ACS Phys. Chem. Au 2025, 5, 410-424 (doi 10.1021/acsphyschemau.5c00031).
Structures (RCSB PDB): 1XPF HIV-1 DIS kissing complex; 1Y99 HIV-1 DIS extended duplex; 1XJR SARS-CoV s2m.
    python rna2.py                 # all scenes + join
    python rna2.py still 3 4.2     # one frame
"""
import math, os, subprocess, sys
import cairocffi as cairo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mol
from rna import (W, H, FPS, INK, TEXT, MUTED, GOLD, GOLDT, ramp, text, font, wrap, frame_chrome, headline,
                 kissing, duplex, bead)

OUT = os.path.dirname(os.path.abspath(__file__))
KC = mol.load(f"{OUT}/pdb/rcsb_pdb/1XPF.pdb", gold=range(10, 16))   # palindrome GUGCAC, nt 10-15
ED = mol.load(f"{OUT}/pdb/rcsb_pdb/1Y99.pdb", gold=range(10, 16))
S2M = mol.load(f"{OUT}/pdb/rcsb_pdb/1XJR.pdb", gold=range(24, 28))   # GUAC palindrome, nt 24-27 in 1XJR numbering
sys.path.insert(0, os.path.join(OUT, ".."))
import narrate
T = narrate.Timing(OUT, starts={1: 1.0, 8: 0.8}, credits=8.0, lead=1.5)      # when the voice says what (cues.json)
END, CREDITS, TRIP = T.end, T.credits, T.at(7, 3)
CITE = "Kensinger et al., ACS Phys. Chem. Au 2025"
MOL_Y, MOL_H = 860, 760


def quote(ctx, s, t, start, y=1430, size=42, cite=True):
    """A quotation from the paper: gold bar, the words in quotation marks, and the source under it."""
    a = ramp(t, start, start + 0.7)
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


KC_T = mol.KC_PAL[0][0]
ED_T = mol.ED_PAL[0][0]


def label(ctx, s, t, start, y=MOL_Y + MOL_H / 2 + 60, color=MUTED):
    text(ctx, s, W / 2, y, 30, color, ramp(t, start, start + 0.6), italic=True, align="center", maxw=W - 160)


import random
import rna as _rna
_rng = random.Random(7)
STARS = [(_rng.uniform(0, 1), _rng.uniform(0, 1), _rng.uniform(0.6, 2.2), _rng.uniform(0.15, 0.6)) for _ in range(90)]
PANEL = (60, 440, W - 60, 1290)
# glowing colours for the drawings (backbone, rung, bead), to sit on the dark panel
KC_GC = mol.hx("#7fc0ff") + mol.hx("#2f5fa8") + mol.hx("#b6dcff")
ED_GC = mol.hx("#6fe6c4") + mol.hx("#1f7a68") + mol.hx("#b2f5df")
KC_L, ED_L, NOTE_L = mol.hx("#9cc8ff"), mol.hx("#8beed2"), mol.hx("#8c9ab3")


def panel(ctx, a=1.0, box=PANEL):
    """The dark 'viewer' the molecules sit in: navy, lighter at the centre, a few faint stars."""
    x0, y0, x1, y1 = box
    r = 28
    ctx.new_path()
    ctx.arc(x0 + r, y0 + r, r, math.pi, 1.5 * math.pi); ctx.arc(x1 - r, y0 + r, r, 1.5 * math.pi, 2 * math.pi)
    ctx.arc(x1 - r, y1 - r, r, 0, 0.5 * math.pi); ctx.arc(x0 + r, y1 - r, r, 0.5 * math.pi, math.pi)
    ctx.close_path()
    g = cairo.RadialGradient((x0 + x1) / 2, (y0 + y1) / 2, 40, (x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0) * 0.75)
    g.add_color_stop_rgba(0, *mol.hx("#14294b"), a)
    g.add_color_stop_rgba(1, *mol.hx("#060c17"), a)
    ctx.save(); ctx.clip_preserve(); ctx.set_source(g); ctx.fill()
    for u, v, rr, al in STARS:
        ctx.set_source_rgba(0.8, 0.88, 1, al * a)
        ctx.arc(x0 + u * (x1 - x0), y0 + v * (y1 - y0), rr, 0, 2 * math.pi); ctx.fill()
    ctx.restore()


class glowing_drawings:
    """Inside a panel, the drawings use amber for the palindrome, like the molecules."""
    def __enter__(self):
        self.g = _rna.GOLD; self.gt = _rna.GOLDT
        _rna.GOLD = mol.AMBER; _rna.GOLDT = mol.hx("#c98a1c")
    def __exit__(self, *e):
        _rna.GOLD = self.g; _rna.GOLDT = self.gt


def spinning(ctx, m, t, a=1.0, gold_k=1.0, speed=0.45, phase=0.0, y=MOL_Y, h=MOL_H, x=W / 2, pal=None):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    mol.draw(ctx, m, x, y, h, spin=phase + speed * t, alpha=a, gold_k=gold_k, pal=pal)


def s1(ctx, t, d):
    frame_chrome(ctx, "RNA structure and dynamics", ramp(t, 0, 0.8))
    headline(ctx, "RNA kissing complexes", t, 0.2)
    spinning(ctx, KC, t, ramp(t, 0.4, 1.4), gold_k=0, pal=mol.KC_PAL)
    label(ctx, "HIV-1 kissing complex \u00b7 crystal structure, PDB 1XPF", t, 1.0, color=KC_T)
    quote(ctx, "RNA kissing complexes (KC) and extended duplexes (ED) are dynamic, interconverting dimers "
               "formed through base pairing of complementary hairpin loops.", t, 1.6)


def s2(ctx, t, d):
    frame_chrome(ctx, "RNA structure and dynamics")
    headline(ctx, "The palindrome", t, 0.1)
    spinning(ctx, KC, t, 1.0, gold_k=ramp(t, 0.8, 2.0), phase=END[1] * 0.45, pal=mol.KC_PAL)
    label(ctx, "HIV-1 kissing complex (PDB 1XPF) \u00b7 gold: palindrome GUGCAC", t, 1.4, color=KC_T)
    quote(ctx, "\u2026the formation of KC structures is often facilitated through a palindromic sequence in the "
               "hairpin terminal loop, which form canonical base pairs when inverted\u2026", t, 1.0)


def s3(ctx, t, d):
    frame_chrome(ctx, "RNA structure and dynamics")
    headline(ctx, "The extended duplex", t, 0.1)
    k = ramp(t, 1.0, 2.6)
    spinning(ctx, KC, t, 1 - k, phase=(END[1] + END[2]) * 0.45, pal=mol.KC_PAL)
    spinning(ctx, ED, t, k, phase=(END[1] + END[2]) * 0.45, pal=mol.ED_PAL)
    text(ctx, "HIV-1 kissing complex, PDB 1XPF", W / 2, MOL_Y + MOL_H / 2 + 60, 30, KC_T, 1 - k, italic=True, align="center")
    text(ctx, "HIV-1 extended duplex \u00b7 crystal structure, PDB 1Y99", W / 2, MOL_Y + MOL_H / 2 + 60, 30, ED_T, k, italic=True, align="center")
    quote(ctx, "Representative KC and ED structures (PDBs 1XPF and 1Y99, respectively).", t, 2.4)


def s4(ctx, t, d):
    frame_chrome(ctx, "RNA structure and dynamics")
    headline(ctx, "The coronavirus s2m element", t, 0.1)
    spinning(ctx, S2M, t, ramp(t, 0.3, 1.2), gold_k=ramp(t, 1.6, 2.6))
    label(ctx, "SARS-CoV s2m, one copy (PDB 1XJR) \u00b7 gold: palindrome GUAC", t, 0.8)
    quote(ctx, "However, the absence of 3D structural data on s2m dimers limits structural interpretation needed "
               "to explain differences in stability indicated by native PAGE\u2026", t, 1.2)


def s5(ctx, t, d):
    frame_chrome(ctx, "RNA structure and dynamics")
    headline(ctx, "First, a test on known HIV-1 structures", t, 0.1)
    a = ramp(t, 0.3, 1.2)
    spinning(ctx, KC, t, a, phase=2.0, x=W * 0.3, h=640, pal=mol.KC_PAL)
    spinning(ctx, ED, t, a, phase=2.0, x=W * 0.7, h=640, pal=mol.ED_PAL)
    text(ctx, "kissing complex", W * 0.3, MOL_Y + 375, 30, KC_T, a, bold=True, align="center")
    text(ctx, "PDB 1XPF", W * 0.3, MOL_Y + 412, 28, KC_T, a, italic=True, align="center")
    text(ctx, "extended duplex", W * 0.7, MOL_Y + 375, 30, ED_T, a, bold=True, align="center")
    text(ctx, "PDB 1Y99", W * 0.7, MOL_Y + 412, 28, ED_T, a, italic=True, align="center")
    quote(ctx, "\u2026HIV-1 DIS predictions achieved an average RMSD of 3.28 \u00c5 relative to crystal structures\u2026",
          t, 1.2)


def s6(ctx, t, d):
    frame_chrome(ctx, "RNA structure and dynamics")
    headline(ctx, "Finding 1: the shapes of the s2m dimers", t, 0.1)
    a1, a2 = ramp(t, 0.4, 1.2), ramp(t, 1.4, 2.2)
    kissing(ctx, W / 2, 720, 100, alpha=a1)
    duplex(ctx, W / 2, 1060, length=760, bend_deg=145, alpha=a2)
    text(ctx, "kissing complex: kinked", W / 2, 890, 36, KC_T, a1, bold=True, align="center")
    text(ctx, "extended duplex: straighter", W / 2, 1180, 36, ED_T, a2, bold=True, align="center")
    label(ctx, "drawings, not the predicted structures \u00b7 gold: the GUAC palindromes", t, 1.6, y=1260)
    quote(ctx, "\u2026KCs are more kinked (63\u00b0 to 133\u00b0) than linear ED dimers (127\u00b0 to 156\u00b0).", t, 2.6)


def s7(ctx, t, d):
    frame_chrome(ctx, "RNA structure and dynamics")
    headline(ctx, "Finding 2: base triplets in SARS-CoV s2m", t, 0.1)
    a = ramp(t, 0.4, 1.2)
    kc_bb = mol.KC_PAL[0][0]
    ctx.set_source_rgba(*kc_bb, a); ctx.set_line_width(7)
    for yb in (540, 660):                         # the two loops' backbones
        ctx.move_to(200, yb); ctx.line_to(820, yb); ctx.stroke()
    for i in range(4):
        x = 250 + i * 170
        ctx.set_source_rgba(*GOLD, a); ctx.set_line_width(7)
        ctx.move_to(x, 540); ctx.line_to(x, 660); ctx.stroke()
        bead(ctx, (x, 540), 15, GOLD, a); bead(ctx, (x, 660), 15, GOLD, a)
        ka = ramp(t, TRIP + 0.4 * i, TRIP + 0.6 + 0.4 * i)
        bead(ctx, (x + 50, 600), 15, GOLDT, a * ka)
        ctx.set_source_rgba(*GOLDT, a * ka); ctx.set_line_width(4); ctx.set_dash([6, 6])
        ctx.move_to(x, 600); ctx.line_to(x + 50, 600); ctx.stroke(); ctx.set_dash([])
    text(ctx, "drawing: the two loops of the kissing complex (blue), four GUAC pairs (gold), each joined by a flanking purine (dark gold)",
         W / 2, 740, 28, MUTED, a, italic=True, align="center", maxw=W - 200)
    y = quote(ctx, "Each of the four palindromic base pairs in the SARS-CoV s2m KC is stabilized by a triplet "
                   "interaction through one of the flanking purines in the terminal loop.", t, TRIP, y=900, cite=False)
    quote(ctx, "The triplet interactions result in 20 additional stabilizing hydrogen bonds that are not observed "
               "in the SARS-CoV-2 or Delta s2m KC simulations.", t, T.at(7, 4) - 0.4, y=y + 60)


def s8(ctx, t, d):
    frame_chrome(ctx, "RNA structure and dynamics")
    headline(ctx, "In short", t, 0.1)
    y = quote(ctx, "These structural and dynamical features correlate with PAGE results suggesting SARS-CoV s2m "
                   "favors stable dimer formation, while SARS-CoV-2 and Delta s2m exist primarily as monomers with "
                   "only minor KC or ED populations.", t, 0.5, y=520, size=46, cite=False)
    a = ramp(t, CREDITS, CREDITS + 0.8)
    yy = text(ctx, "Kensinger, A. H.; Makowski, J. A.; Mihailescu, M.-R.; Evanseck, J. D.", W / 2, 1180, 30, INK, a, align="center")
    yy = text(ctx, "Structural Prediction of Coronavirus s2m Kissing Complexes and Extended Duplexes.",
              W / 2, yy, 30, INK, a, italic=True, align="center", maxw=W - 200)
    yy = text(ctx, "ACS Phys. Chem. Au 2025, 5, 410\u2013424. doi:10.1021/acsphyschemau.5c00031", W / 2, yy, 30, INK, a, align="center", maxw=W - 160)
    a2 = ramp(t, CREDITS + 1.0, CREDITS + 1.8)
    yy = text(ctx, "Structures from RCSB PDB: 1XPF (Ennifar et al., 2006), 1Y99 (Ennifar et al., 1999), "
                   "1XJR (Robertson et al., 2005). Drawings in the findings are illustrations. "
                   + narrate.CREDIT,
              W / 2, yy + 40, 26, MUTED, a2, italic=True, align="center", maxw=W - 200)


SCENES = [(f, END[i]) for i, f in enumerate((s1, s2, s3, s4, s5, s6, s7, s8), 1)]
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
    tmp, out = f"{OUT}/v2_scene{i + 1}.tmp.mp4", f"{OUT}/v2_scene{i + 1}.mp4"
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
            with open(f"{OUT}/list2.txt", "w") as f:
                f.writelines(f"file 'v2_scene{i + 1}.mp4'\n" for i in range(len(SCENES)))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{OUT}/list2.txt",
                            "-c", "copy", "-movflags", "+faststart", f"{OUT}/silent.mp4"], check=True)
            T.add_sound(f"{OUT}/silent.mp4", f"{OUT}/rna-kissing-complexes.mp4")

"""
Organic explainer (Aggregation): every statement quoted from the paper.
Neal, M. J.; Chartier, E. J.; ...; Evanseck, J. D.; Montgomery, T. D. J. Org. Chem. 2025, 90, 3673-3683.
doi 10.1021/acs.joc.4c03090 (open access, PMC11915385).
Molecules: 3D models built from their chemical structures (RDKit), not the paper's computed geometries.
    python org.py                # all scenes + join
    python org.py still 3 4.2    # one frame
"""
import math, os, subprocess, sys
import cairocffi as cairo
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "rna"))
sys.path.insert(0, os.path.join(HERE, ".."))
import narrate
T = narrate.Timing(HERE)            # when the voice says what (cues.json)
import ballstick as bs
from rna import (W, H, FPS, INK, TEXT, MUTED, LINE, STRONG, GOLD, GOLDT, ramp, text, font, wrap, frame_chrome, headline)

KICK = "Organic chemistry \u00b7 Aggregation"
CITE = "Neal et al., J. Org. Chem. 2025"
NOX = bs.centred("noxide")
THF = bs.centred("thf")
LDA = bs.centred("lda_dimer")
NOTE = "3D model built from the chemical structure, not a computed geometry from the paper"


def quote(ctx, s, t, start, y=1430, size=42, cite=True):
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


def label(ctx, s, t, start, y, color=MUTED, size=30):
    return text(ctx, s, W / 2, y, size, color, ramp(t, start, start + 0.6), italic=True, align="center", maxw=W - 160)


def box(ctx, x, y, w, h, s, a, fill=(0.97, 0.975, 0.98), edge=STRONG, color=INK, size=32, bold=False):
    r = 18
    ctx.new_path()
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); ctx.arc(x + w - r, y + r, r, 1.5 * math.pi, 2 * math.pi)
    ctx.arc(x + w - r, y + h - r, r, 0, 0.5 * math.pi); ctx.arc(x + r, y + h - r, r, 0.5 * math.pi, math.pi)
    ctx.close_path()
    ctx.set_source_rgba(*fill, a); ctx.fill_preserve()
    ctx.set_source_rgba(*edge, a); ctx.set_line_width(3); ctx.stroke()
    font(ctx, size, bold)
    lines = wrap(ctx, s, w - 40)
    yy = y + h / 2 - (len(lines) - 1) * size * 0.62 + size * 0.35
    text(ctx, "\n".join(lines), x + w / 2, yy, size, color, a, bold=bold, align="center", lh=1.24)


def arrow(ctx, x0, y0, x1, y1, a, color=INK, width=5):
    ctx.set_source_rgba(*color, a); ctx.set_line_width(width)
    ctx.move_to(x0, y0); ctx.line_to(x1, y1); ctx.stroke()
    ang = math.atan2(y1 - y0, x1 - x0)
    for d in (2.6, -2.6):
        ctx.move_to(x1, y1); ctx.line_to(x1 + 26 * math.cos(ang + d), y1 + 26 * math.sin(ang + d))
    ctx.stroke()


def paths(ctx, t, a, favor=None):
    """The two competing routes from the paper (Figure 4): Path A via the iminium, Path B via the
    multi-ion bridged intermediate. favor='B' highlights Path B in gold."""
    kA = 0.35 if favor == "B" else 1.0
    cA = MUTED if favor == "B" else INK
    cB = GOLDT if favor == "B" else INK
    box(ctx, 290, 470, 500, 110, "common ground state: N-oxide, THF, dimeric LDA", a, size=30)
    arrow(ctx, 430, 590, 300, 760, a * kA, cA)
    arrow(ctx, 650, 590, 780, 760, a, cB, 7 if favor == "B" else 5)
    text(ctx, "Path A", 150, 660, 32, cA, a * kA, bold=True)
    text(ctx, "N\u2013O dissociation", 120, 700, 28, cA, a * kA, italic=True)
    text(ctx, "Path B", 830, 660, 32, cB, a, bold=True)
    text(ctx, "second deprotonation", 760, 700, 28, cB, a, italic=True)
    box(ctx, 80, 780, 420, 130, "iminium cation + LiO\u2212", a * kA, size=32, color=cA)
    box(ctx, 580, 780, 420, 130, "multi-ion bridged intermediate", a, size=32, color=cB,
        edge=GOLD if favor == "B" else STRONG, fill=(1, 0.975, 0.93) if favor == "B" else (0.97, 0.975, 0.98))
    arrow(ctx, 300, 925, 450, 1065, a * kA, cA)
    arrow(ctx, 780, 925, 630, 1065, a, cB, 7 if favor == "B" else 5)
    box(ctx, 340, 1075, 400, 110, "azomethine ylide", a, size=34, bold=True)


# ---------- scenes ----------
def s1(ctx, t, d):
    frame_chrome(ctx, KICK, ramp(t, 0, 0.8))
    headline(ctx, "The physical model matters", t, 0.2)
    bs.draw(ctx, NOX, W / 2, 860, 640, yaw=0.5 + 0.45 * t, alpha=ramp(t, 0.4, 1.3))
    label(ctx, "1-tert-butylpyrrolidine N-oxide", t, 0.9, 1240, INK, 32)
    label(ctx, NOTE, t, 1.1, 1285, size=26)
    quote(ctx, "The physical model used to compute natural phenomena is crucial for accurate structural and "
               "mechanism elucidation.", t, 1.6)


def s2(ctx, t, d):
    frame_chrome(ctx, KICK)
    headline(ctx, "Three players", t, 0.1)
    a1, a2, a3 = (ramp(t, T.at(2, n) - 0.2, T.at(2, n) + 0.5) for n in (2, 3, 4))
    bs.draw(ctx, NOX, 250, 620, 330, yaw=0.5 + 0.45 * t, alpha=a1)
    bs.draw(ctx, THF, 820, 620, 260, yaw=1.0 + 0.45 * t, alpha=a2)
    bs.draw(ctx, LDA, W / 2, 1020, 560, yaw=0.4 + 0.35 * t, pitch=0.5, alpha=a3)
    text(ctx, "N-oxide", 250, 820, 32, INK, a1, bold=True, align="center")
    text(ctx, "THF (solvent)", 820, 820, 32, INK, a2, bold=True, align="center")
    text(ctx, "LDA dimer, with THF on each lithium", W / 2, 1320, 32, INK, a3, bold=True, align="center")
    quote(ctx, "\u2026we examine the mechanistic consequences of an explicit LDA dimer, THF, and N-oxide aggregate "
               "formation at the rate-limiting step for two competing reaction pathways\u2026", t, T.at(2, 5), y=1440, size=40)


def s3(ctx, t, d):
    frame_chrome(ctx, KICK)
    headline(ctx, "LDA travels as a dimer", t, 0.1)
    bs.draw(ctx, LDA, W / 2, 880, 800, yaw=0.3 + 0.35 * t, pitch=0.55, alpha=ramp(t, 0.3, 1.2))
    a = ramp(t, 0.9, 1.5)
    x0 = 150
    for i, (el, name) in enumerate((("Li", "lithium"), ("N", "nitrogen"), ("O", "oxygen"), ("C", "carbon"))):
        col = bs.ELEM[el][0]
        ctx.set_source_rgba(*col, a); ctx.arc(x0 + i * 215, 1255, 13, 0, 2 * math.pi); ctx.fill()
        text(ctx, name, x0 + i * 215 + 24, 1265, 28, MUTED, a)
    label(ctx, "a four-membered ring of two lithiums and two nitrogens; " + NOTE.lower(), t, 1.2, 1310, size=26)
    quote(ctx, "It has been shown by experiment that LDA has an important aggregate role in mechanisms and that "
               "LDA in THF prefers to exist in a dimerized form with bridging LDA molecules.", t, T.at(3, 2), y=1440, size=40)


def s4(ctx, t, d):
    frame_chrome(ctx, KICK)
    headline(ctx, "Two competing paths", t, 0.1)
    paths(ctx, t, ramp(t, 0.4, 1.4))
    label(ctx, "after the paper's Figure 4 (redrawn)", t, 1.2, 1260, size=26)
    quote(ctx, "Path A involves the dissociation of the nitrogen\u2013oxygen bond, forming both the lithium oxide "
               "anion (LiO\u2212) and an iminium cation. Alternatively, Path B involves a second directed "
               "deprotonation, generating a multi-ion bridged intermediate.", t, T.at(4, 2), y=1360, size=38)


def s5(ctx, t, d):
    frame_chrome(ctx, KICK)
    headline(ctx, "Explicit solvent changes the barrier", t, 0.1)
    a = ramp(t, 0.3, 1.0)
    x_axis, y_base, scale = 230, 1150, 12.0            # 12 px per kcal/mol
    ctx.set_source_rgba(*STRONG, a); ctx.set_line_width(3)
    ctx.move_to(x_axis, y_base - 50 * scale - 10); ctx.line_to(x_axis, y_base); ctx.line_to(950, y_base); ctx.stroke()
    for v in (0, 10, 20, 30, 40, 50):
        yy = y_base - v * scale
        text(ctx, str(v), x_axis - 20, yy + 10, 26, MUTED, a, align="right")
        ctx.set_source_rgba(*LINE, a); ctx.set_line_width(1.5)
        ctx.move_to(x_axis + 2, yy); ctx.line_to(950, yy); ctx.stroke()
    ctx.save(); ctx.translate(120, y_base - 25 * scale); ctx.rotate(-math.pi / 2)
    text(ctx, "free energy barrier, kcal/mol", 0, 0, 28, MUTED, a, align="center"); ctx.restore()
    for (x, v, name, sub, col, start) in ((420, 44.6, "3a", "one LDA + one THF", STRONG, T.at(5, 3) + 3.0),
                                           (720, 28.7, "4a", "a second LDA added", GOLD, T.at(5, 4) + 1.0)):
        k = ramp(t, start, start + 1.0)
        hgt = v * scale * k
        ctx.set_source_rgba(*col, a); ctx.rectangle(x - 80, y_base - hgt, 160, hgt); ctx.fill()
        text(ctx, f"{v:.1f}", x, y_base - hgt - 18, 38, INK, k, bold=True, align="center")
        text(ctx, name, x, y_base + 48, 34, INK, a, bold=True, align="center")
        text(ctx, sub, x, y_base + 88, 28, MUTED, a, italic=True, align="center")
    quote(ctx, "Comparison of the dissociation activation free energies of 3a (44.6 kcal/mol) and 4a "
               "(28.7 kcal/mol) demonstrates the impact of the explicit solvent model.", t, T.at(5, 4) + 0.8, y=1420, size=40)


def s6(ctx, t, d):
    frame_chrome(ctx, KICK)
    headline(ctx, "Back in line with experiment", t, 0.1)
    paths(ctx, t, ramp(t, 0.3, 1.0), favor="B" if t > T.at(6, 2) + 3.0 else None)
    label(ctx, "Path B, the second deprotonation, is favored", t, T.at(6, 2) + 3.2, 1260, GOLDT, 30)
    quote(ctx, "When the activation energies were calculated, the second deprotonation was the more energetically "
               "favorable transition by 3.4 kcal/mol, bringing this back in line with experiment.", t, T.at(6, 2) + 1.0, y=1420, size=40)


def s7(ctx, t, d):
    frame_chrome(ctx, KICK)
    headline(ctx, "A third dimension for the Pople diagram", t, 0.1)
    a = ramp(t, 0.3, 1.0)
    ox, oy = 330, 1060
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    arrow(ctx, ox, oy, ox + 560, oy, a, INK, 5)                 # level of theory
    arrow(ctx, ox, oy, ox, oy - 470, a, INK, 5)                 # basis set
    text(ctx, "level of theory", ox + 300, oy + 50, 32, INK, a, align="center")
    ctx.save(); ctx.translate(ox - 40, oy - 230); ctx.rotate(-math.pi / 2)
    text(ctx, "basis set", 0, 0, 32, INK, a, align="center"); ctx.restore()
    k = ramp(t, T.at(7, 2), T.at(7, 2) + 1.4)
    ex, ey = ox - 210 * k, oy + 170 * k                          # third axis, toward the viewer
    if k > 0.02:
        arrow(ctx, ox, oy, ex, ey, k, GOLD, 7)
        text(ctx, "model sophistication", ex + 110, ey + 70, 32, GOLDT, k, bold=True, align="center")
        text(ctx, "explicit solvent, aggregation", ex + 110, ey + 110, 28, GOLDT, k, italic=True, align="center")
    ctx.set_source_rgba(*LINE, a * 0.9); ctx.set_line_width(2); ctx.set_dash([8, 8])
    for f in (0.33, 0.66):
        ctx.move_to(ox + 560 * f, oy); ctx.line_to(ox + 560 * f, oy - 470); ctx.stroke()
        ctx.move_to(ox, oy - 470 * f); ctx.line_to(ox + 560, oy - 470 * f); ctx.stroke()
    ctx.set_dash([])
    label(ctx, "drawing", t, 1.0, 560, size=26)
    quote(ctx, "Our results identify a unique aggregate that incorporates the N-oxide, THF, and LDA for azomethine "
               "ylide formation, which suggests a third dimension to the John Pople diagram to enhance the accuracy "
               "through model sophistication.", t, T.at(7, 2) + 1.0, y=1425, size=38)


def s8(ctx, t, d):
    frame_chrome(ctx, KICK)
    headline(ctx, "In short", t, 0.1)
    quote(ctx, "When studying the mechanism of polarized intermediates, it is important to account for the role "
               "explicit solvation plays within the quantum system and how solvent aggregates in order to draw "
               "accurate structural, energetic, and mechanistic conclusions.", t, 0.5, y=520, size=46, cite=False)
    a = ramp(t, T.credits, T.credits + 0.8)
    yy = text(ctx, "Neal, M. J.; Chartier, E. J.; Lane, A. M.; Hejnosz, S. L.; Jesikiewicz, L. T.; Liu, P.; Rohde, J. J.; "
                   "Lummis, P.; Fox, D. J.; Evanseck, J. D.; Montgomery, T. D.", W / 2, 1090, 28, INK, a, align="center",
              maxw=W - 180)
    yy = text(ctx, "N-Oxide Insertion into LDA Dimeric Aggregates for Azomethine Ylide Formation: Explicit Solvation "
                   "in Quantum Mechanical Treatment of Polarized Intermediates.", W / 2, yy, 28, INK, a, italic=True,
              align="center", maxw=W - 180)
    yy = text(ctx, "J. Org. Chem. 2025, 90, 3673\u20133683. doi:10.1021/acs.joc.4c03090", W / 2, yy, 28, INK, a,
              align="center", maxw=W - 160)
    text(ctx, "Molecules are 3D models built from their chemical structures, not the computed geometries; "
              "the pathway and Pople diagrams are drawings. Energies are quoted from the paper. " + narrate.CREDIT,
         W / 2, yy + 34, 24, MUTED, ramp(t, T.credits + 0.6, T.credits + 1.4), italic=True, align="center", maxw=W - 200)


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
    tmp, out = f"{HERE}/scene{i + 1}.tmp.mp4", f"{HERE}/scene{i + 1}.mp4"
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
        render_frame(SCENES[i][0], t, SCENES[i][1]).write_to_png(f"{HERE}/still-{i + 1}.png")
    elif len(sys.argv) > 1:
        for i in [int(x) - 1 for x in sys.argv[1:]]:
            render_scene(i)
    else:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(2) as ex:
            list(ex.map(render_scene, range(len(SCENES))))
        with open(f"{HERE}/list.txt", "w") as f:
            f.writelines(f"file 'scene{i + 1}.mp4'\n" for i in range(len(SCENES)))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{HERE}/list.txt",
                        "-c", "copy", "-movflags", "+faststart", f"{HERE}/silent.mp4"], check=True)
        T.add_sound(f"{HERE}/silent.mp4", f"{HERE}/organic-aggregation.mp4")

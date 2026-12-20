"""Glossy ball-and-stick molecules with cairo: shaded spheres for atoms, two-tone sticks for bonds,
sorted back to front, turning about the vertical axis. For a white background."""
import json, math, os
import cairocffi as cairo


def hx(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


# element colours (muted, readable on white) and drawn radii in angstrom
ELEM = {"C": (hx("#6b7584"), 0.34), "H": (hx("#e6eaef"), 0.22), "N": (hx("#3a64b0"), 0.36),
        "O": (hx("#e0663a"), 0.36), "Li": (hx("#8a5cc8"), 0.40)}
MODELS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "models.json")))


def centred(name, hide_h=False):
    m = MODELS[name]
    keep = [i for i, a in enumerate(m["atoms"]) if not (hide_h and a == "H")]
    P = [m["xyz"][i] for i in keep]
    c = [sum(p[k] for p in P) / len(P) for k in range(3)]
    idx = {i: n for n, i in enumerate(keep)}
    atoms = [m["atoms"][i] for i in keep]
    xyz = [[m["xyz"][i][k] - c[k] for k in range(3)] for i in keep]
    bonds = [(idx[a], idx[b]) for a, b in m["bonds"] if a in idx and b in idx]
    ext = max(math.sqrt(sum(v * v for v in p)) for p in xyz) + 0.5
    return {"atoms": atoms, "xyz": xyz, "bonds": bonds, "ext": ext}


def mix(c, k, to=(1, 1, 1)):
    return tuple(c[i] + (to[i] - c[i]) * k for i in range(3))


def draw(ctx, mol, cx, cy, size, yaw, pitch=0.35, alpha=1.0, glow_atoms=()):
    """size: pixels across the molecule's full extent."""
    s = size / (2 * mol["ext"])
    cy_, sy_, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    proj = []
    for x, y, z in mol["xyz"]:
        x, z = x * cy_ + z * sy_, -x * sy_ + z * cy_
        y, z = y * cp - z * sp, y * sp + z * cp
        proj.append((cx + x * s, cy - y * s, z))
    zs = [p[2] for p in proj]
    zmin, zmax = min(zs), max(zs)
    items = []
    for a, b in mol["bonds"]:
        pa, pb = proj[a], proj[b]
        m = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2, (pa[2] + pb[2]) / 2)
        items.append(((pa[2] + m[2]) / 2 - 0.3, "bond", pa, m, mol["atoms"][a]))
        items.append(((pb[2] + m[2]) / 2 - 0.3, "bond", pb, m, mol["atoms"][b]))
    for i, p in enumerate(proj):
        items.append((p[2], "atom", p, None, mol["atoms"][i], i))
    items.sort(key=lambda t: t[0])
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for it in items:
        z = it[0]
        depth = 1 - (z - zmin) / (zmax - zmin + 1e-9)     # 0 front .. 1 back (z grows toward viewer)
        fade = 0.45 * depth
        el = it[4]
        col, rad = ELEM.get(el, (hx("#999999"), 0.3))
        if it[1] == "bond":
            _, _, a, b, _ = it
            w = s * 0.17
            ctx.set_source_rgba(*mix(mix(col, 0.0, (0, 0, 0)), fade), alpha)
            ctx.set_source_rgba(*mix(tuple(c * 0.72 for c in col), fade), alpha)
            ctx.set_line_width(w + s * 0.05)
            ctx.move_to(a[0], a[1]); ctx.line_to(b[0], b[1]); ctx.stroke()
            ctx.set_source_rgba(*mix(mix(col, 0.25), fade), alpha)
            ctx.set_line_width(w * 0.7)
            ctx.move_to(a[0], a[1]); ctx.line_to(b[0], b[1]); ctx.stroke()
        else:
            p = it[2]
            r = rad * s * (1 - 0.12 * depth)
            base = mix(col, fade)
            g = cairo.RadialGradient(p[0] - r * 0.35, p[1] - r * 0.4, r * 0.05, p[0], p[1], r)
            g.add_color_stop_rgba(0, *mix(base, 0.75), alpha)
            g.add_color_stop_rgba(0.45, *base, alpha)
            g.add_color_stop_rgba(1, *mix(tuple(c * 0.6 for c in col), fade), alpha)
            ctx.set_source(g)
            ctx.arc(p[0], p[1], r, 0, 2 * math.pi); ctx.fill()
            if it[5] in glow_atoms:
                ctx.set_source_rgba(0xc4 / 255, 0x9a / 255, 0x2c / 255, alpha)
                ctx.set_line_width(max(3, r * 0.22))
                ctx.arc(p[0], p[1], r * 1.25, 0, 2 * math.pi); ctx.stroke()

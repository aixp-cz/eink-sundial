#!/usr/bin/env python3
"""Generate a 3D-printable gnomon (disc foot + truncated cone) as an ASCII STL.

Geometry (all mm, centred on the z axis):
  foot: disc, diameter foot-d, z = 0 .. foot-h
  cone: frustum, diameter base-d at z = foot-h -> diameter tip-d at z = height
--height is the TOTAL height (glass surface to tip).
"""
import argparse
import math
import os
import sys
from collections import Counter


def build(height, base_d, foot_d, foot_h, tip_d, segments, bead_z=None, bead_d=2.5):
    if bead_z is not None:
        return build_bead(height, base_d, foot_d, foot_h, tip_d, segments, bead_z, bead_d)
    rf = foot_d / 2.0
    rb = base_d / 2.0
    rt = tip_d / 2.0
    hf = foot_h
    H = height
    n = segments

    verts = []

    def add(x, y, z):
        verts.append((x, y, z))
        return len(verts) - 1

    ang = [2.0 * math.pi * i / n for i in range(n)]
    A = [add(rf * math.cos(t), rf * math.sin(t), 0.0) for t in ang]  # foot bottom rim
    B = [add(rf * math.cos(t), rf * math.sin(t), hf) for t in ang]   # foot top rim
    C = [add(rb * math.cos(t), rb * math.sin(t), hf) for t in ang]   # cone base rim
    D = [add(rt * math.cos(t), rt * math.sin(t), H) for t in ang]    # cone tip rim
    c0 = add(0.0, 0.0, 0.0)
    c1 = add(0.0, 0.0, H)

    tris = []
    for i in range(n):
        j = (i + 1) % n
        tris.append((c0, A[j], A[i]))                 # bottom cap (-z)
        tris.append((A[i], A[j], B[j]))               # foot side
        tris.append((A[i], B[j], B[i]))
        tris.append((B[i], B[j], C[j]))               # foot top annulus (+z)
        tris.append((B[i], C[j], C[i]))
        tris.append((C[i], C[j], D[j]))               # cone side
        tris.append((C[i], D[j], D[i]))
        tris.append((c1, D[i], D[j]))                 # tip cap (+z)
    return verts, tris


BEAD_T = 0.8


def bead_profile(height, base_d, foot_d, foot_h, tip_d, bead_z, bead_d):
    """(r, z) polyline, bottom centre -> ... -> tip centre; one revolved closed profile."""
    rf, rb, rt = foot_d / 2.0, base_d / 2.0, tip_d / 2.0
    rc = bead_d / 2.0

    def cone_r(z):
        return rb + (rt - rb) * (z - foot_h) / (height - foot_h)

    z0, z1 = bead_z - BEAD_T / 2.0, bead_z + BEAD_T / 2.0
    return [(rf, 0.0), (rf, foot_h), (rb, foot_h), (cone_r(z0), z0), (rc, z0), (rc, z1), (cone_r(z1), z1), (rt, height)]


def profile_volume(prof):
    """Pappus volume of the closed solid: profile (r,z) closed down to the axis at both ends."""
    pts = [(0.0, prof[0][1])] + prof + [(0.0, prof[-1][1])]
    a = 0.0
    cx = 0.0
    for (r0, z0), (r1, z1) in zip(pts, pts[1:] + pts[:1]):
        cr = r0 * z1 - r1 * z0
        a += cr
        cx += (r0 + r1) * cr
    a /= 2.0
    cx /= 6.0 * a
    return abs(2.0 * math.pi * cx * a)


def build_bead(height, base_d, foot_d, foot_h, tip_d, n, bead_z, bead_d):
    prof = bead_profile(height, base_d, foot_d, foot_h, tip_d, bead_z, bead_d)
    verts = []
    rings = []
    for r, z in prof:
        rings.append([len(verts) + i for i in range(n)])
        for i in range(n):
            t = 2.0 * math.pi * i / n
            verts.append((r * math.cos(t), r * math.sin(t), z))
    c0 = len(verts)
    verts.append((0.0, 0.0, prof[0][1]))
    c1 = len(verts)
    verts.append((0.0, 0.0, prof[-1][1]))
    tris = []
    for i in range(n):
        j = (i + 1) % n
        tris.append((c0, rings[0][j], rings[0][i]))
        for a, b in zip(rings, rings[1:]):
            tris.append((a[i], a[j], b[j]))
            tris.append((a[i], b[j], b[i]))
        tris.append((c1, rings[-1][i], rings[-1][j]))
    return verts, tris


def signed_volume(verts, tris):
    v = 0.0
    for a, b, c in tris:
        ax, ay, az = verts[a]
        bx, by, bz = verts[b]
        cx, cy, cz = verts[c]
        # a . (b x c)
        v += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
    return v / 6.0


def check(verts, tris, height, base_d, foot_d, foot_h, tip_d, bead_z=None, bead_d=2.5):
    ok_all = True
    lines = []

    # 1. every undirected edge shared by exactly 2 triangles
    edge_count = Counter()
    directed = Counter()
    for a, b, c in tris:
        for p, q in ((a, b), (b, c), (c, a)):
            edge_count[tuple(sorted((p, q)))] += 1
            directed[(p, q)] += 1
    bad_edges = sum(1 for k, v in edge_count.items() if v != 2)
    ok = bad_edges == 0
    ok_all &= ok
    lines.append(f"  edges: {len(edge_count)} total, shared by exactly 2 triangles: "
                 f"{'OK' if ok else f'FAIL ({bad_edges} bad)'}")

    # 2. consistent winding: each directed edge p->q has an opposite q->p
    unpaired = sum(1 for (p, q) in directed if directed.get((q, p), 0) != 1)
    ok = unpaired == 0
    ok_all &= ok
    lines.append(f"  winding: consistent (every edge traversed once each way): "
                 f"{'OK' if ok else f'FAIL ({unpaired} unpaired)'}")

    # 3. volume: positive and within 1 % of analytic (foot disc + frustum)
    vol = signed_volume(verts, tris)
    rf, rb, rt = foot_d / 2.0, base_d / 2.0, tip_d / 2.0
    if bead_z is not None:
        v_an = profile_volume(bead_profile(height, base_d, foot_d, foot_h, tip_d, bead_z, bead_d))
    else:
        v_an = math.pi * rf * rf * foot_h + math.pi * (height - foot_h) * (rb * rb + rb * rt + rt * rt) / 3.0
    dev = abs(vol - v_an) / v_an * 100.0
    ok = vol > 0 and dev < 1.0
    ok_all &= ok
    lines.append(f"  volume: mesh {vol:.3f} mm^3, analytic {v_an:.3f} mm^3, "
                 f"deviation {dev:.3f} %, positive: {'yes' if vol > 0 else 'no'} -> "
                 f"{'OK' if ok else 'FAIL'}")

    # 4. bounding box z-range == [0, height]
    zs = [p[2] for p in verts]
    zmin, zmax = min(zs), max(zs)
    ok = abs(zmin - 0.0) < 1e-9 and abs(zmax - height) < 1e-9
    ok_all &= ok
    lines.append(f"  z-range: [{zmin:.6f}, {zmax:.6f}], expected [0.000000, {height:.6f}] -> "
                 f"{'OK' if ok else 'FAIL'}")

    return ok_all, lines


def normal_of(p0, p1, p2):
    ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    ln = math.sqrt(nx * nx + ny * ny + nz * nz)
    if ln == 0.0:
        return 0.0, 0.0, 0.0
    return nx / ln, ny / ln, nz / ln


def write_ascii_stl(path, verts, tris, name="gnomon"):
    with open(path, "w", encoding="ascii", newline="\n") as f:
        f.write(f"solid {name}\n")
        for a, b, c in tris:
            p0, p1, p2 = verts[a], verts[b], verts[c]
            nx, ny, nz = normal_of(p0, p1, p2)
            f.write(f"  facet normal {nx:.6e} {ny:.6e} {nz:.6e}\n")
            f.write("    outer loop\n")
            for p in (p0, p1, p2):
                f.write(f"      vertex {p[0]:.6f} {p[1]:.6f} {p[2]:.6f}\n")
            f.write("    endloop\n")
            f.write("  endfacet\n")
        f.write(f"endsolid {name}\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Generate a gnomon (foot disc + cone) ASCII STL.")
    ap.add_argument("--height", type=float, required=True, help="total height glass->tip, mm")
    ap.add_argument("--base-d", type=float, required=True, help="cone base diameter at foot top, mm")
    ap.add_argument("--foot-d", type=float, required=True, help="foot disc diameter, mm")
    ap.add_argument("--foot-h", type=float, required=True, help="foot disc thickness, mm")
    ap.add_argument("--tip-d", type=float, required=True, help="flat tip diameter, mm")
    ap.add_argument("--bead-z", type=float, default=None, help="height of bead/collar centre above glass, mm")
    ap.add_argument("--bead-d", type=float, default=2.5, help="bead collar diameter, mm")
    ap.add_argument("--segments", type=int, default=64, help="circle segments (default 64)")
    ap.add_argument("--out", default=os.path.join("out", "gnomon", "gnomon.stl"))
    a = ap.parse_args(argv)

    if a.segments < 3:
        ap.error("--segments must be >= 3")
    if not (a.foot_h > 0 and a.foot_h < a.height):
        ap.error("need 0 < --foot-h < --height")
    if not (a.tip_d > 0 and a.tip_d <= a.base_d < a.foot_d):
        ap.error("need 0 < --tip-d <= --base-d < --foot-d")

    if a.bead_z is not None and not (a.foot_h < a.bead_z - BEAD_T / 2 and a.bead_z + BEAD_T / 2 < a.height):
        ap.error("--bead-z must lie between foot top and tip")
    verts, tris = build(a.height, a.base_d, a.foot_d, a.foot_h, a.tip_d, a.segments, a.bead_z, a.bead_d)

    out_dir = os.path.dirname(os.path.abspath(a.out))
    os.makedirs(out_dir, exist_ok=True)
    name = os.path.splitext(os.path.basename(a.out))[0]
    write_ascii_stl(a.out, verts, tris, name=name)

    ok, lines = check(verts, tris, a.height, a.base_d, a.foot_d, a.foot_h, a.tip_d, a.bead_z, a.bead_d)
    print(f"wrote {os.path.abspath(a.out)}  ({len(tris)} triangles, {len(verts)} vertices)")
    print("self-check:")
    for line in lines:
        print(line)
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

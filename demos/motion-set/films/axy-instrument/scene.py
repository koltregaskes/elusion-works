"""Axy Lusion object film: scene, materials, light, camera and render.

Run through make.py. Everything is procedural and seeded; the frame number is the only clock.
Units: geometry is authored in millimetres and built in metres.
"""
import math, os, sys, argparse, random

import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "lib"))
sys.path.insert(0, HERE)
import easing as E          # noqa: E402
import timeline as T        # noqa: E402
import dof as DOF           # noqa: E402

MM = 0.001
FONT = os.path.join(ROOT, "assets", "fonts", "BarlowSemiCondensed-Medium.ttf")
SEED = 20261223
SCALE_TH = math.pi * 1.22       # where the engraved scales sit round the barrel: up, turned toward camera


# ----------------------------------------------------------------------------- geometry
def fillet(points, radius, n=4):
    """Round every corner of a closed (z, r) profile with a small quadratic arc."""
    out = []
    N = len(points)
    for i in range(N):
        p = Vector(points[i]); a = Vector(points[i - 1]); b = Vector(points[(i + 1) % N])
        da = (a - p); db = (b - p)
        d = min(radius, 0.45 * da.length, 0.45 * db.length)
        if d <= 1e-6:
            out.append(tuple(p)); continue
        s = p + da.normalized() * d
        e = p + db.normalized() * d
        for k in range(n + 1):
            t = k / n
            q = (1 - t) ** 2 * s + 2 * (1 - t) * t * p + t * t * e
            out.append((q.x, q.y))
    return out


def mesh_object(name, verts, faces, parent=None, sharp_deg=38.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-8)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    lim = math.radians(sharp_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < lim
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def lathe(name, profile, segs=192, parent=None, radial=None, sharp_deg=38.0):
    """Revolve a closed (z, r) profile in millimetres about Z.
    radial(theta, z, r) may return a radius offset in millimetres (flutes, scallops)."""
    verts, faces = [], []
    P = len(profile)
    for s in range(segs):
        th = 2 * math.pi * s / segs
        c, sn = math.cos(th), math.sin(th)
        for (z, r) in profile:
            rr = r + (radial(th, z, r) if radial else 0.0)
            rr = max(rr, 0.0)
            verts.append((rr * c * MM, rr * sn * MM, z * MM))
    for s in range(segs):
        s2 = (s + 1) % segs
        for i in range(P):
            i2 = (i + 1) % P
            if profile[i][1] <= 1e-9 and profile[i2][1] <= 1e-9:
                continue
            faces.append((s * P + i, s * P + i2, s2 * P + i2, s2 * P + i))
    return mesh_object(name, verts, faces, parent, sharp_deg)


def knurl_ring(name, z0, z1, r0, height, around, parent=None, top=0.22):
    """Diamond knurl: truncated pyramids on a diamond lattice wrapped on a cylinder.
    `around` diamonds round the circumference; pitch along the axis matches for square diamonds."""
    pitch = 2 * math.pi * r0 / around          # mm, diamond diagonal
    rows = max(2, int(round((z1 - z0) / pitch)))
    pz = (z1 - z0) / rows
    verts, faces, index = [], [], {}
    rnd = random.Random(SEED + around)

    def base(i, j):                              # half-step lattice, i wraps
        i %= 2 * around
        key = (i, j)
        if key not in index:
            th = math.pi * i / around
            z = z0 + 0.5 * pz * j
            index[key] = len(verts)
            verts.append((r0 * math.cos(th) * MM, r0 * math.sin(th) * MM, z * MM))
        return index[key]

    for j in range(1, 2 * rows, 1):
        for i in range(0, 2 * around):
            if (i + j) % 2:
                continue
            # diamond centred on (i, j): corners at (i-1,j) (i,j+1) (i+1,j) (i,j-1)
            cs = [(i - 1, j), (i, j + 1), (i + 1, j), (i, j - 1)]
            b = [base(*c) for c in cs]
            tops = []
            # no two teeth are alike: height, crown size and crown position all vary a little,
            # the way a rolled knurl tears and burrs the metal
            tp = top * rnd.uniform(0.55, 1.25)
            hh = height * rnd.uniform(0.84, 1.0)
            ji = rnd.uniform(-0.07, 0.07); jj = rnd.uniform(-0.07, 0.07)
            tilt = [rnd.uniform(-0.05, 0.05) for _ in range(4)]
            mids = []
            for ring, (scale, drop) in enumerate(((min(0.92, tp * 2.1), 0.085), (tp, 0.0))):
                for q, (ci, cj) in enumerate(cs):
                    ti = i + ji * (0.5 + 0.5 * ring) + (ci - i) * scale
                    tj = j + jj * (0.5 + 0.5 * ring) + (cj - j) * scale
                    th = math.pi * ti / around
                    z = z0 + 0.5 * pz * tj
                    r = r0 + hh - drop + tilt[q] * (0.4 + 0.6 * ring)
                    (mids if ring == 0 else tops).append(len(verts))
                    verts.append((r * math.cos(th) * MM, r * math.sin(th) * MM, z * MM))
            for k in range(4):
                k2 = (k + 1) % 4
                faces.append((b[k], b[k2], mids[k2], mids[k]))
                faces.append((mids[k], mids[k2], tops[k2], tops[k]))
            faces.append(tuple(tops))
    # half diamonds at the two rims are closed by the neighbouring shoulders of the ring body
    ob = mesh_object(name, verts, faces, parent, sharp_deg=12.0)
    return ob


def glass_element(name, zc, radius, r1, r2, edge, parent=None, segs=128, n=28):
    """Biconvex element. r1, r2 are surface radii of curvature (mm); edge is the edge thickness."""
    prof = []
    sag1 = r1 - math.sqrt(r1 * r1 - radius * radius)
    sag2 = r2 - math.sqrt(r2 * r2 - radius * radius)
    for k in range(n + 1):                       # front surface, axis to edge
        rr = radius * k / n
        prof.append((zc + edge / 2 + sag1 - (r1 - math.sqrt(r1 * r1 - rr * rr)), rr))
    for k in range(n, -1, -1):                   # back surface, edge to axis
        rr = radius * k / n
        prof.append((zc - edge / 2 - sag2 + (r2 - math.sqrt(r2 * r2 - rr * rr)), rr))
    return lathe(name, prof, segs=segs, parent=parent, sharp_deg=50.0)


def lens_element(name, zf, radius, R1, R2, ct, mats, parent=None, segs=128, n=28):
    """One glass element. zf is the front vertex (mm), ct the centre thickness. R1 and R2 are the
    radii of curvature of the front and back surfaces: positive bulges outward, negative is hollow.
    mats: front coating, back coating, blackened ground edge."""
    def sag(R, rr):
        return (abs(R) - math.sqrt(R * R - rr * rr)) * (1.0 if R > 0 else -1.0)
    front = lambda rr: zf - sag(R1, rr)
    back = lambda rr: zf - ct + sag(R2, rr)
    if front(radius) - back(radius) < 0.4:
        raise ValueError("%s: edge thickness %.2f mm" % (name, front(radius) - back(radius)))
    prof = [(front(radius * k / n), radius * k / n) for k in range(n + 1)]
    prof += [(back(radius * k / n), radius * k / n) for k in range(n, -1, -1)]
    ob = lathe(name, prof, segs=segs, parent=parent, sharp_deg=50.0)
    for m in mats:
        ob.data.materials.append(m)
    for poly in ob.data.polygons:
        c = poly.center
        rr, z = math.hypot(c.x, c.y) / MM, c.z / MM
        if rr > radius * (1.0 - 0.25 / n):
            poly.material_index = 2
        else:
            poly.material_index = 0 if abs(z - front(min(rr, radius))) < abs(z - back(min(rr, radius))) else 1
    return ob


def text_mesh(body, size_mm, spacing=1.0, align="CENTER"):
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = body
    cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    cu.size = size_mm
    cu.align_x = align
    cu.space_character = spacing
    cu.resolution_u = 6
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bm = bmesh.new(); bm.from_mesh(me)
    for _ in range(2):
        long_edges = [e for e in bm.edges if e.calc_length() > 0.35]
        if long_edges:
            bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1)
            bmesh.ops.triangulate(bm, faces=bm.faces)
    pts = [(v.co.x, v.co.y) for v in bm.verts]
    tris = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free(); bpy.data.meshes.remove(me)
    return pts, tris


def text_on_barrel(name, body, size, radius, z, theta0, parent, mat, spacing=1.05, lift=0.02, flip=False):
    """Paint-filled marking wrapped round a barrel. Baseline runs round the circumference."""
    pts, tris = text_mesh(body, size, spacing)
    verts = []
    R = radius + lift
    for (x, y) in pts:
        if flip:
            x, y = -x, -y
        th = theta0 + x / radius
        verts.append((R * math.cos(th) * MM, R * math.sin(th) * MM, (z + y) * MM))
    ob = mesh_object(name, verts, tris, parent, sharp_deg=180.0)
    ob.data.materials.append(mat)
    ob.visible_shadow = False
    return ob


def text_on_face(name, body, size, radius, z, theta0, parent, mat, spacing=1.05):
    """Marking on a flat front face, baseline on a circle, reading from the front (+Z)."""
    pts, tris = text_mesh(body, size, spacing)
    verts = []
    for (x, y) in pts:
        th = theta0 - x / radius
        r = radius + y
        verts.append((r * math.cos(th) * MM, r * math.sin(th) * MM, z * MM))
    ob = mesh_object(name, verts, tris, parent, sharp_deg=180.0)
    ob.data.materials.append(mat)
    ob.visible_shadow = False
    return ob


# ----------------------------------------------------------------------------- materials
def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    return m, nt, bsdf, out


def N(nt, kind, **props):
    n = nt.nodes.new(kind)
    for k, v in props.items():
        setattr(n, k, v)
    return n


def cyl_coords(nt):
    """Returns sockets (arc, z): arc length round the axis in metres, and height, in object space."""
    tc = N(nt, "ShaderNodeTexCoord")
    sep = N(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    at = N(nt, "ShaderNodeMath", operation="ARCTAN2")
    nt.links.new(sep.outputs["Y"], at.inputs[0]); nt.links.new(sep.outputs["X"], at.inputs[1])
    arc = N(nt, "ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(at.outputs[0], arc.inputs[0]); arc.inputs[1].default_value = 0.032
    comb = N(nt, "ShaderNodeCombineXYZ")
    nt.links.new(arc.outputs[0], comb.inputs["X"]); nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    return comb.outputs[0], tc.outputs["Object"]


def metal(name, color, rough=0.2, aniso=0.55, turn=1.0, smudge=0.12, scratch=1.0, seed=0.0, wear=None):
    """Machined metal: turning marks round the axis, smudges, fine circumferential scratches."""
    m, nt, b, out = new_mat(name)
    L = nt.links
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Anisotropic"].default_value = aniso
    tan = N(nt, "ShaderNodeTangent", direction_type="RADIAL", axis="Z")
    L.new(tan.outputs[0], b.inputs["Tangent"])
    cyl, obj = cyl_coords(nt)

    # smudges and handling marks: large soft noise, sharpened
    sm = N(nt, "ShaderNodeTexNoise"); sm.inputs["Scale"].default_value = 95.0
    sm.inputs["Detail"].default_value = 6.0; sm.inputs["Roughness"].default_value = 0.62
    smm = N(nt, "ShaderNodeMapping"); smm.inputs["Location"].default_value = (seed, seed * 0.7, 0)
    L.new(obj, smm.inputs[0]); L.new(smm.outputs[0], sm.inputs["Vector"])
    smr = N(nt, "ShaderNodeMapRange"); smr.inputs["From Min"].default_value = 0.48
    smr.inputs["From Max"].default_value = 0.72; smr.inputs["To Max"].default_value = smudge
    L.new(sm.outputs["Fac"], smr.inputs["Value"])

    # fine scratches running round the part: noise stretched hard along the circumference
    scm = N(nt, "ShaderNodeMapping"); scm.inputs["Scale"].default_value = (35.0, 9000.0, 1.0)
    scm.inputs["Location"].default_value = (seed * 3.1, seed, 0)
    L.new(cyl, scm.inputs[0])
    sc = N(nt, "ShaderNodeTexNoise"); sc.inputs["Scale"].default_value = 1.0
    sc.inputs["Detail"].default_value = 3.0; sc.inputs["Roughness"].default_value = 0.7
    L.new(scm.outputs[0], sc.inputs["Vector"])

    # sparse deeper scratches at random angles
    dsm = N(nt, "ShaderNodeMapping"); dsm.inputs["Scale"].default_value = (260.0, 14.0, 1.0)
    dsm.inputs["Rotation"].default_value = (0, 0, 0.5 + seed)
    L.new(cyl, dsm.inputs[0])
    ds = N(nt, "ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE"); ds.inputs["Scale"].default_value = 1.0
    L.new(dsm.outputs[0], ds.inputs["Vector"])
    dsr = N(nt, "ShaderNodeMapRange"); dsr.inputs["From Min"].default_value = 0.0
    dsr.inputs["From Max"].default_value = 0.012; dsr.inputs["To Min"].default_value = 1.0
    dsr.inputs["To Max"].default_value = 0.0
    L.new(ds.outputs["Distance"], dsr.inputs["Value"])
    dmask = N(nt, "ShaderNodeTexNoise"); dmask.inputs["Scale"].default_value = 60.0
    L.new(smm.outputs[0], dmask.inputs["Vector"])
    dmr = N(nt, "ShaderNodeMapRange"); dmr.inputs["From Min"].default_value = 0.55
    dmr.inputs["From Max"].default_value = 0.7
    L.new(dmask.outputs["Fac"], dmr.inputs["Value"])
    dmul = N(nt, "ShaderNodeMath", operation="MULTIPLY")
    L.new(dsr.outputs[0], dmul.inputs[0]); L.new(dmr.outputs[0], dmul.inputs[1])

    # roughness = base + smudge + scratch modulation
    r1 = N(nt, "ShaderNodeMapRange"); r1.inputs["To Min"].default_value = rough - 0.05 * turn
    r1.inputs["To Max"].default_value = rough + 0.07 * turn
    L.new(sc.outputs["Fac"], r1.inputs["Value"])
    add = N(nt, "ShaderNodeMath", operation="ADD"); L.new(r1.outputs[0], add.inputs[0]); L.new(smr.outputs[0], add.inputs[1])
    add2 = N(nt, "ShaderNodeMath", operation="MULTIPLY_ADD")
    L.new(dmul.outputs[0], add2.inputs[0]); add2.inputs[1].default_value = 0.10 * scratch; L.new(add.outputs[0], add2.inputs[2])
    L.new(add2.outputs[0], b.inputs["Roughness"])

    # bump: turning marks + deep scratches
    hs = N(nt, "ShaderNodeMath", operation="MULTIPLY_ADD")
    L.new(dmul.outputs[0], hs.inputs[0]); hs.inputs[1].default_value = -0.6 * scratch; L.new(sc.outputs["Fac"], hs.inputs[2])
    bump = N(nt, "ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.10 * turn
    bump.inputs["Distance"].default_value = 0.00002
    L.new(hs.outputs[0], bump.inputs["Height"])
    L.new(bump.outputs[0], b.inputs["Normal"])

    # slight colour shift in smudged areas (oxide and oil)
    mix = N(nt, "ShaderNodeMix", data_type="RGBA")
    mix.inputs[6].default_value = (*color, 1)
    mix.inputs[7].default_value = (color[0] * 0.72, color[1] * 0.62, color[2] * 0.55, 1)
    smc = N(nt, "ShaderNodeMapRange"); smc.inputs["From Min"].default_value = 0.0
    smc.inputs["From Max"].default_value = max(smudge, 1e-4); smc.inputs["To Max"].default_value = 0.6
    L.new(smr.outputs[0], smc.inputs["Value"]); L.new(smc.outputs[0], mix.inputs[0])
    L.new(mix.outputs[2], b.inputs["Base Color"])
    if wear:
        # wear=(valley radius, crown radius) in metres: crowns are handled bright, valleys hold oxide and grime
        tc2 = N(nt, "ShaderNodeTexCoord"); sp = N(nt, "ShaderNodeSeparateXYZ"); L.new(tc2.outputs["Object"], sp.inputs[0])
        cx = N(nt, "ShaderNodeCombineXYZ"); L.new(sp.outputs["X"], cx.inputs["X"]); L.new(sp.outputs["Y"], cx.inputs["Y"])
        ln = N(nt, "ShaderNodeVectorMath", operation="LENGTH"); L.new(cx.outputs[0], ln.inputs[0])
        hr = N(nt, "ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        hr.inputs["From Min"].default_value = wear[0]; hr.inputs["From Max"].default_value = wear[1]
        L.new(ln.outputs["Value"], hr.inputs["Value"])
        gn = N(nt, "ShaderNodeTexNoise"); gn.inputs["Scale"].default_value = 900.0; gn.inputs["Detail"].default_value = 4.0
        L.new(obj, gn.inputs["Vector"])
        gm = N(nt, "ShaderNodeMath", operation="MULTIPLY_ADD"); L.new(gn.outputs["Fac"], gm.inputs[0]); gm.inputs[1].default_value = 0.5
        L.new(hr.outputs[0], gm.inputs[2])
        gc = N(nt, "ShaderNodeMapRange"); gc.inputs["From Min"].default_value = 0.25; gc.inputs["From Max"].default_value = 1.15
        L.new(gm.outputs[0], gc.inputs["Value"])
        cm = N(nt, "ShaderNodeMix", data_type="RGBA")
        cm.inputs[6].default_value = (color[0] * 0.20, color[1] * 0.16, color[2] * 0.10, 1)
        L.new(gc.outputs[0], cm.inputs[0]); L.new(mix.outputs[2], cm.inputs[7]); L.new(cm.outputs[2], b.inputs["Base Color"])
        rr = N(nt, "ShaderNodeMapRange"); rr.inputs["To Min"].default_value = 0.30; rr.inputs["To Max"].default_value = -0.07
        L.new(gc.outputs[0], rr.inputs["Value"])
        ra = N(nt, "ShaderNodeMath", operation="ADD", use_clamp=True); L.new(add2.outputs[0], ra.inputs[0]); L.new(rr.outputs[0], ra.inputs[1])
        # rolled metal is torn, not cut: fine pitting and burr over every facet, and no two teeth
        # carry the same polish
        bev = N(nt, "ShaderNodeBevel"); bev.samples = 4; bev.inputs["Radius"].default_value = 0.00004
        L.new(bev.outputs["Normal"], bump.inputs["Normal"])      # every cut edge is slightly rolled over
        pit = N(nt, "ShaderNodeTexNoise"); pit.inputs["Scale"].default_value = 11000.0
        pit.inputs["Detail"].default_value = 5.0; pit.inputs["Roughness"].default_value = 0.7
        L.new(obj, pit.inputs["Vector"])
        pb = N(nt, "ShaderNodeBump"); pb.inputs["Strength"].default_value = 0.5; pb.inputs["Distance"].default_value = 0.00002
        L.new(pit.outputs["Fac"], pb.inputs["Height"]); L.new(bump.outputs[0], pb.inputs["Normal"])
        # a rolled flank is never a plane: each one is slightly bellied and carries the roller's drag lines,
        # so every facet shows a gradient of the light instead of one flat value
        belly = N(nt, "ShaderNodeTexNoise"); belly.inputs["Scale"].default_value = 1300.0; belly.inputs["Detail"].default_value = 1.0
        L.new(obj, belly.inputs["Vector"])
        bb = N(nt, "ShaderNodeBump"); bb.inputs["Strength"].default_value = 1.0; bb.inputs["Distance"].default_value = 0.00009
        L.new(belly.outputs["Fac"], bb.inputs["Height"]); L.new(pb.outputs[0], bb.inputs["Normal"])
        dm = N(nt, "ShaderNodeMapping"); dm.inputs["Scale"].default_value = (26000.0, 26000.0, 500.0)
        dm.inputs["Rotation"].default_value = (0.0, 0.0, 0.0)
        L.new(obj, dm.inputs[0])
        drag = N(nt, "ShaderNodeTexNoise"); drag.inputs["Scale"].default_value = 1.0; drag.inputs["Detail"].default_value = 2.0
        L.new(dm.outputs[0], drag.inputs["Vector"])
        db = N(nt, "ShaderNodeBump"); db.inputs["Strength"].default_value = 0.35; db.inputs["Distance"].default_value = 0.00001
        L.new(drag.outputs["Fac"], db.inputs["Height"]); L.new(bb.outputs[0], db.inputs["Normal"])
        L.new(db.outputs[0], b.inputs["Normal"])
        cell = N(nt, "ShaderNodeTexVoronoi"); cell.inputs["Scale"].default_value = 1500.0
        L.new(obj, cell.inputs["Vector"])
        cr = N(nt, "ShaderNodeMapRange"); cr.inputs["To Min"].default_value = -0.04; cr.inputs["To Max"].default_value = 0.05
        sepc = N(nt, "ShaderNodeSeparateColor"); L.new(cell.outputs["Color"], sepc.inputs[0])
        L.new(sepc.outputs[0], cr.inputs["Value"])
        ra2 = N(nt, "ShaderNodeMath", operation="ADD", use_clamp=True); L.new(ra.outputs[0], ra2.inputs[0]); L.new(cr.outputs[0], ra2.inputs[1])
        L.new(ra2.outputs[0], b.inputs["Roughness"])
    return m


def enamel(name, color, seed=0.0):
    """Stoved enamel: deep pigment under a glossy coat with orange peel, dust and wipe marks."""
    m, nt, b, out = new_mat(name)
    L = nt.links
    cyl, obj = cyl_coords(nt)
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = 0.42
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat IOR"].default_value = 1.55
    mp = N(nt, "ShaderNodeMapping"); mp.inputs["Location"].default_value = (seed, 0, seed * 0.3)
    L.new(obj, mp.inputs[0])
    # orange peel on the coat normal
    op = N(nt, "ShaderNodeTexNoise"); op.inputs["Scale"].default_value = 3200.0
    op.inputs["Detail"].default_value = 1.0
    L.new(mp.outputs[0], op.inputs["Vector"])
    bump = N(nt, "ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.05
    bump.inputs["Distance"].default_value = 0.00004
    L.new(op.outputs["Fac"], bump.inputs["Height"]); L.new(bump.outputs[0], b.inputs["Coat Normal"])
    # wipe marks and smudges in the coat roughness
    wm = N(nt, "ShaderNodeMapping"); wm.inputs["Scale"].default_value = (30.0, 1400.0, 1.0)
    L.new(cyl, wm.inputs[0])
    wn = N(nt, "ShaderNodeTexNoise"); wn.inputs["Scale"].default_value = 1.0; wn.inputs["Detail"].default_value = 4.0
    L.new(wm.outputs[0], wn.inputs["Vector"])
    sm = N(nt, "ShaderNodeTexNoise"); sm.inputs["Scale"].default_value = 80.0; sm.inputs["Detail"].default_value = 5.0
    L.new(mp.outputs[0], sm.inputs["Vector"])
    smr = N(nt, "ShaderNodeMapRange"); smr.inputs["From Min"].default_value = 0.5; smr.inputs["From Max"].default_value = 0.75
    smr.inputs["To Max"].default_value = 0.11
    L.new(sm.outputs["Fac"], smr.inputs["Value"])
    wr = N(nt, "ShaderNodeMapRange"); wr.inputs["To Min"].default_value = 0.018; wr.inputs["To Max"].default_value = 0.055
    L.new(wn.outputs["Fac"], wr.inputs["Value"])
    add = N(nt, "ShaderNodeMath", operation="ADD"); L.new(wr.outputs[0], add.inputs[0]); L.new(smr.outputs[0], add.inputs[1])
    L.new(add.outputs[0], b.inputs["Coat Roughness"])
    # pigment depth variation
    pv = N(nt, "ShaderNodeTexNoise"); pv.inputs["Scale"].default_value = 40.0; pv.inputs["Detail"].default_value = 3.0
    L.new(mp.outputs[0], pv.inputs["Vector"])
    mix = N(nt, "ShaderNodeMix", data_type="RGBA")
    mix.inputs[6].default_value = (color[0] * 0.8, color[1] * 0.7, color[2] * 0.7, 1)
    mix.inputs[7].default_value = (color[0] * 1.18, color[1] * 1.1, color[2] * 1.1, 1)
    L.new(pv.outputs["Fac"], mix.inputs[0])
    # edge wear: where the form is sharp the enamel has rubbed through to the brass underneath
    geo = N(nt, "ShaderNodeNewGeometry")
    en = N(nt, "ShaderNodeTexNoise"); en.inputs["Scale"].default_value = 900.0; en.inputs["Detail"].default_value = 6.0
    L.new(mp.outputs[0], en.inputs["Vector"])
    pr = N(nt, "ShaderNodeMapRange"); pr.inputs["From Min"].default_value = 0.53; pr.inputs["From Max"].default_value = 0.60
    L.new(geo.outputs["Pointiness"], pr.inputs["Value"])
    er = N(nt, "ShaderNodeMapRange"); er.inputs["From Min"].default_value = 0.42; er.inputs["From Max"].default_value = 0.62
    L.new(en.outputs["Fac"], er.inputs["Value"])
    wearm = N(nt, "ShaderNodeMath", operation="MULTIPLY"); L.new(pr.outputs[0], wearm.inputs[0]); L.new(er.outputs[0], wearm.inputs[1])
    wmix = N(nt, "ShaderNodeMix", data_type="RGBA"); wmix.inputs[7].default_value = (0.80, 0.53, 0.20, 1)
    L.new(wearm.outputs[0], wmix.inputs[0]); L.new(mix.outputs[2], wmix.inputs[6]); L.new(wmix.outputs[2], b.inputs["Base Color"])
    L.new(wearm.outputs[0], b.inputs["Metallic"])
    inv = N(nt, "ShaderNodeMath", operation="SUBTRACT"); inv.inputs[0].default_value = 1.0; L.new(wearm.outputs[0], inv.inputs[1])
    L.new(inv.outputs[0], b.inputs["Coat Weight"])
    return m


def glass(name, film=310.0, ior=1.62, film_ior=1.38):
    m, nt, b, out = new_mat(name)
    L = nt.links
    b.inputs["Base Color"].default_value = (1, 1, 1, 1)
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["IOR"].default_value = ior
    b.inputs["Thin Film Thickness"].default_value = film     # nanometres: a coating that returns magenta and green
    b.inputs["Thin Film IOR"].default_value = film_ior
    # roughness: clean glass with faint wipe haze
    tc = N(nt, "ShaderNodeTexCoord")
    sm = N(nt, "ShaderNodeTexNoise"); sm.inputs["Scale"].default_value = 60.0; sm.inputs["Detail"].default_value = 5.0
    L.new(tc.outputs["Object"], sm.inputs["Vector"])
    r = N(nt, "ShaderNodeMapRange"); r.inputs["From Min"].default_value = 0.45; r.inputs["From Max"].default_value = 0.8
    r.inputs["To Min"].default_value = 0.0; r.inputs["To Max"].default_value = 0.003
    L.new(sm.outputs["Fac"], r.inputs["Value"]); L.new(r.outputs[0], b.inputs["Roughness"])
    # let direct light into the barrel: glass is transparent to shadow rays
    lp = N(nt, "ShaderNodeLightPath")
    tr = N(nt, "ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.92, 0.94, 0.92, 1)
    mix = N(nt, "ShaderNodeMixShader")
    L.new(lp.outputs["Is Shadow Ray"], mix.inputs[0])
    L.new(b.outputs[0], mix.inputs[1]); L.new(tr.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])
    return m


def paint(name, color, rough=0.5):
    m, nt, b, out = new_mat(name)
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def softbox_mat(name, strength, color=(1, 1, 1), edge=0.35, grid=0.0, round_=False, core=1.0):
    """Emissive panel with a hot centre and feathered edges, like diffusion over a strip bank."""
    m, nt, b, out = new_mat(name)
    nt.nodes.remove(b)
    L = nt.links
    tc = N(nt, "ShaderNodeTexCoord")
    sep = N(nt, "ShaderNodeSeparateXYZ"); L.new(tc.outputs["UV"], sep.inputs[0])

    def feather(sock, width):
        a = N(nt, "ShaderNodeMath", operation="SUBTRACT"); L.new(sock, a.inputs[0]); a.inputs[1].default_value = 0.5
        ab = N(nt, "ShaderNodeMath", operation="ABSOLUTE"); L.new(a.outputs[0], ab.inputs[0])
        mr = N(nt, "ShaderNodeMapRange", interpolation_type="SMOOTHERSTEP")
        mr.inputs["From Min"].default_value = 0.5; mr.inputs["From Max"].default_value = 0.5 - width
        L.new(ab.outputs[0], mr.inputs["Value"])
        return mr.outputs[0]
    if round_:
        # octabox: circular face, feathered rim
        ctr = N(nt, "ShaderNodeVectorMath", operation="DISTANCE"); L.new(tc.outputs["UV"], ctr.inputs[0])
        ctr.inputs[1].default_value = (0.5, 0.5, 0.0)
        mr = N(nt, "ShaderNodeMapRange", interpolation_type="SMOOTHERSTEP")
        mr.inputs["From Min"].default_value = 0.5; mr.inputs["From Max"].default_value = 0.5 - edge
        L.new(ctr.outputs["Value"], mr.inputs["Value"])
        mul = N(nt, "ShaderNodeMath", operation="MULTIPLY"); L.new(mr.outputs[0], mul.inputs[0]); mul.inputs[1].default_value = 1.0
    else:
        fx = feather(sep.outputs["X"], edge); fy = feather(sep.outputs["Y"], min(0.5, edge * 0.5))
        mul = N(nt, "ShaderNodeMath", operation="MULTIPLY"); L.new(fx, mul.inputs[0]); L.new(fy, mul.inputs[1])
        if core < 1.0:
            # diffusion is never even: a hot centre falling away to `core` of its level at the frame
            gx = feather(sep.outputs["X"], 0.5); gy = feather(sep.outputs["Y"], 0.5)
            g = N(nt, "ShaderNodeMath", operation="MULTIPLY"); L.new(gx, g.inputs[0]); L.new(gy, g.inputs[1])
            gm = N(nt, "ShaderNodeMath", operation="MULTIPLY_ADD"); L.new(g.outputs[0], gm.inputs[0])
            gm.inputs[1].default_value = 1.0 - core; gm.inputs[2].default_value = core
            m2 = N(nt, "ShaderNodeMath", operation="MULTIPLY"); L.new(mul.outputs[0], m2.inputs[0]); L.new(gm.outputs[0], m2.inputs[1])
            mul = m2
    pw = N(nt, "ShaderNodeMath", operation="MULTIPLY"); L.new(mul.outputs[0], pw.inputs[0]); pw.inputs[1].default_value = strength
    em = N(nt, "ShaderNodeEmission"); em.inputs["Color"].default_value = (*color, 1)
    L.new(pw.outputs[0], em.inputs["Strength"])
    L.new(em.outputs[0], out.inputs["Surface"])
    return m


# ----------------------------------------------------------------------------- build
PARTS = {}
FLOOR = True


def build_lens(rig):
    brass = metal("brass", (0.79, 0.52, 0.19), rough=0.20, seed=1.3)
    brass_knurl = metal("brass_knurl", (0.88, 0.52, 0.15), rough=0.17, aniso=0.0, turn=0.5, smudge=0.22, seed=4.1, wear=(0.03275, 0.03322))
    brass_bright = metal("brass_bright", (0.80, 0.53, 0.20), rough=0.17, aniso=0.7, turn=0.7, smudge=0.035, scratch=0.4, seed=2.2)
    blued = metal("blued_steel", (0.26, 0.30, 0.42), rough=0.30, aniso=0.3, smudge=0.05, seed=7.7)
    black = metal("black_anodised", (0.012, 0.012, 0.014), rough=0.46, aniso=0.2, smudge=0.05, seed=9.1)
    ox = enamel("oxblood", (0.105, 0.005, 0.011), seed=3.3)
    gl = glass("glass")
    # coatings: each surface returns its own colour, as on a real multi-coated lens
    coat = {k: glass("coat_%s" % k, film=v, film_ior=1.90) for k, v in
            (("amber", 240.0), ("magenta", 310.0), ("green", 350.0), ("gold", 420.0), ("violet", 520.0), ("cyan", 600.0))}
    edge_black = paint("ground_edge", (0.008, 0.008, 0.008), 0.7)
    # iris blades: blued spring steel, brushed along each blade. Three finishes in rotation and a
    # few degrees of lean, so each blade takes the light differently and the fan reads through the glass
    blade_mats = [metal("blade_%d" % i, c, rough=r, aniso=0.6, turn=1.4, smudge=0.06, seed=11.0 + i)
                  for i, (c, r) in enumerate((((0.20, 0.23, 0.33), 0.30), ((0.16, 0.18, 0.27), 0.38), ((0.24, 0.26, 0.34), 0.34)))]
    brass_shoulder = metal("brass_shoulder", (0.80, 0.53, 0.20), rough=0.075, aniso=0.5, turn=0.5, smudge=0.05, seed=5.5)   # polished: it mirrors the cards
    cream = paint("cream_paint", (0.82, 0.74, 0.58), 0.45)
    ink = paint("black_fill", (0.01, 0.01, 0.01), 0.5)
    brass_fill = paint("gold_fill", (0.80, 0.50, 0.16), 0.38)

    def part(key):
        e = bpy.data.objects.new("part_" + key, None)
        bpy.context.scene.collection.objects.link(e)
        e.parent = rig
        PARTS[key] = e
        return e

    def add(ob, mat):
        ob.data.materials.append(mat)
        return ob

    # mount: brass ring with three bayonet lugs
    p = part("mount")
    add(lathe("mount_ring", fillet([(0, 19), (0, 24.5), (5.2, 24.5), (6, 27.5), (7.2, 27.5), (7.2, 19)], 0.25), parent=p), brass_bright)
    def lug(th, z, r):
        k = (th % (2 * math.pi / 3)) / (2 * math.pi / 3)
        return 2.2 if (k < 0.36 and 19.5 < r) else 0.0
    add(lathe("mount_lugs", [(-2.4, 18.6), (-2.4, 20.2), (0.05, 20.2), (0.05, 18.6)], segs=240, parent=p, radial=lug, sharp_deg=25), brass_bright)
    add(lathe("inner_barrel", fillet([(0.5, 17.5), (0.5, 19.1), (69, 21.0), (69, 19.6)], 0.1), parent=p,
              radial=lambda th, z, r: (0.35 * (1 if (z * 1.3) % 1.0 < 0.5 else 0) if r < 19.9 and 1 < z < 68 else 0.0)), black)
    lens_element("rear_glass", 13.4, 15.5, 38.0, 60.0, 7.6, (coat["green"], coat["magenta"], edge_black), parent=p)
    lens_element("fifth_glass", 25.6, 15.5, -60.0, 24.0, 6.0, (coat["amber"], coat["violet"], edge_black), parent=p)
    lens_element("fourth_glass", 28.5, 14.5, -17.0, 40.0, 2.0, (coat["cyan"], coat["gold"], edge_black), parent=p)
    add(lathe("rear_spacer", fillet([(19.0, 15.6), (19.0, 17.8), (36.2, 17.8), (36.2, 14.6), (35.6, 14.6), (35.6, 15.6)], 0.1), parent=p), black)
    add(lathe("rear_retainer", fillet([(6.5, 15.2), (6.5, 17.6), (11.5, 17.6), (11.5, 15.2)], 0.15), parent=p), black)

    # rear barrel: oxblood, carries the index mark
    p = part("rear_barrel")
    add(lathe("rear_barrel", fillet([(7.2, 22), (7.2, 28.6), (9.0, 30.4), (21.8, 30.4), (21.8, 22)], 0.35), parent=p), ox)
    text_on_barrel("index_mark", "|", 3.2, 30.4, 18.4, SCALE_TH, p, cream)

    # aperture ring: brass, scalloped grip, black-filled stops
    p = part("aperture_ring")
    def scallop(th, z, r):
        if r < 31.0 or z < 26.6 or z > 30.6:
            return 0.0
        k = (th * 60 / (2 * math.pi)) % 1.0
        # milled flutes: flat land, crisp wall, flat floor, crisp wall
        if k < 0.46:
            d = 0.0
        elif k < 0.54:
            d = (k - 0.46) / 0.08
        elif k < 0.90:
            d = 1.0
        else:
            d = 1.0 - (k - 0.90) / 0.10
        return -0.55 * d
    add(lathe("aperture_ring", fillet([(22.0, 23), (22.0, 30.9), (22.6, 31.6), (26.2, 31.6), (26.8, 32.4), (30.4, 32.4), (31.0, 31.4), (31.0, 23)], 0.22),
              segs=720, parent=p, radial=scallop), brass)
    stops = ["1.4", "2", "2.8", "4", "5.6", "8", "11", "16"]
    for i, s in enumerate(stops):
        text_on_barrel("stop_" + s, s, 2.5, 31.6, 23.15, SCALE_TH + (i - 1.0) * 0.2, p, ink, flip=False)

    # mid barrel: oxblood, depth-of-field scale
    p = part("mid_barrel")
    add(lathe("mid_barrel", fillet([(31.0, 22), (31.0, 31.0), (39.8, 31.0), (39.8, 22)], 0.3), parent=p), ox)
    for i, s in enumerate(["16", "8", "4", "|", "4", "8", "16"]):
        text_on_barrel("dof_%d" % i, s, 2.2 if s != "|" else 4.0, 31.0, 33.6 if s != "|" else 33.2, SCALE_TH + (i - 3) * 0.13, p, cream)

    # iris: nine blued blades on a carrier
    p = part("iris")
    add(lathe("iris_carrier", fillet([(36.4, 18.2), (36.4, 20.2), (39.6, 20.2), (39.6, 18.2)], 0.1), parent=p), black)
    blades = []
    for k in range(9):
        piv = bpy.data.objects.new("blade_pivot_%d" % k, None)
        bpy.context.scene.collection.objects.link(piv)
        piv.parent = p
        piv.rotation_euler = (0, 0, 2 * math.pi * k / 9)
        piv.location = (0, 0, (38.0 + 0.045 * k) * MM)
        verts, faces = [], []
        n = 20
        for i in range(n + 1):                    # leading edge: shallow concave arc
            x = -19.0 + 38.0 * i / n
            verts.append((x * MM, (0.016 * x * x) * MM, 0))
        for i in range(n + 1):
            x = 19.0 - 38.0 * i / n
            verts.append((x * MM, 19.0 * MM, 0))
        faces.append(tuple(range(len(verts))))
        bl = mesh_object("blade_%d" % k, verts, faces, None)
        bl.parent = piv
        bl.rotation_euler = (math.radians(3.4), 0, math.radians(0.0))
        add(bl, blade_mats[k % 3])
        blades.append(bl)
    PARTS["_blades"] = blades

    # focus ring: brass, diamond knurl between polished shoulders
    p = part("focus_ring")
    add(lathe("focus_ring", fillet([(40.0, 23), (40.0, 32.2), (40.6, 33.1), (42.4, 33.1), (42.4, 32.72), (55.6, 32.72), (55.6, 33.1), (57.4, 33.1), (58.0, 32.2), (58.0, 23)], 0.2),
              segs=360, parent=p), brass_shoulder)
    add(knurl_ring("focus_knurl", 42.4, 55.6, 32.7, 0.60, 132, parent=p, top=0.10), brass_knurl)

    # front barrel: oxblood, distance scale in cream
    p = part("front_barrel")
    add(lathe("front_barrel", fillet([(58.0, 22), (58.0, 31.6), (66.0, 31.6), (69.6, 30.2), (69.6, 22)], 0.35), parent=p), ox)
    for i, s in enumerate(["0.45", "0.6", "0.8", "1", "1.5", "3", "\u221e"]):
        text_on_barrel("dist_%d" % i, s, 2.5, 31.6, 60.2, SCALE_TH + (i - 3) * 0.21, p, cream)
    text_on_barrel("dist_unit", "m", 1.9, 31.6, 63.6, SCALE_TH - 0.8, p, cream)

    # front group: element, black name ring with brass-filled lettering
    p = part("front_glass")
    lens_element("front_glass", 72.6, 21.4, 46.0, -120.0, 6.0, (coat["magenta"], coat["green"], edge_black), parent=p)
    lens_element("second_glass", 65.6, 18.5, 30.0, -48.0, 5.5, (coat["amber"], coat["cyan"], edge_black), parent=p)
    lens_element("third_glass", 59.4, 15.0, 36.0, -17.5, 2.5, (coat["violet"], coat["gold"], edge_black), parent=p)
    add(lathe("front_spacer", fillet([(48.6, 15.1), (48.6, 18.6), (56.2, 18.6), (49.4, 15.1)], 0.08), parent=p), black)
    add(lathe("name_ring", fillet([(64.0, 21.2), (64.0, 29.6), (70.9, 29.6), (71.5, 28.9), (71.5, 27.9), (71.15, 27.75), (71.15, 27.45), (71.5, 27.3), (71.5, 22.9), (72.1, 22.7), (72.1, 21.7), (71.7, 21.2)], 0.06), parent=p), black)
    text_on_face("name_text", "AXY LUSION", 2.4, 23.8, 71.52, math.pi, p, brass_fill, spacing=1.4)
    text_on_face("spec_text", "1:1.4  f=50mm", 1.9, 24.1, 71.52, 0.0, p, cream, spacing=1.2)
    text_on_face("serial_text", "No 000127", 1.5, 24.3, 71.52, -math.pi / 2, p, cream, spacing=1.25)

    # front rim: thin polished brass filter ring with a fine thread inside
    p = part("front_rim")
    add(lathe("front_rim", fillet([(69.6, 29.7), (69.6, 31.9), (70.4, 32.6), (75.4, 32.6), (76.0, 32.0), (76.0, 30.3), (75.6, 29.7)], 0.18),
              segs=360, parent=p, radial=lambda th, z, r: (0.18 * (1 if ((z * 1.6) % 1.0) < 0.5 else 0) if (r < 29.9 and 71.6 < z < 75.4) else 0.0)), brass_bright)

    # dust: a fixed scatter of specks and a few fibres resting on the upper surfaces
    rnd = random.Random(SEED)
    dv, df = [], []
    for _ in range(420):
        th = rnd.uniform(0.15, math.pi - 0.15) if rnd.random() < 0.8 else rnd.uniform(0, 2 * math.pi)
        z = rnd.uniform(8, 75)
        r = 30.4 if z < 22 else 32.4 if z < 31 else 31.0 if z < 40 else 33.25 if z < 58 else 31.6 if z < 66 else 32.6
        s = rnd.uniform(0.012, 0.045) * (2.2 if rnd.random() < 0.05 else 1)
        c = Vector((r * math.cos(th), r * math.sin(th), z))
        base = len(dv)
        for (dx, dy, dz) in [(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]:
            j = Vector((dx, dy, dz)) * s * rnd.uniform(0.6, 1.3)
            dv.append(((c.x + j.x) * MM, (c.y + j.y) * MM, (c.z + j.z) * MM))
        df += [(base, base + 1, base + 4), (base + 1, base + 2, base + 4), (base + 2, base + 3, base + 4), (base + 3, base, base + 4),
               (base + 1, base, base + 5), (base + 2, base + 1, base + 5), (base + 3, base + 2, base + 5), (base, base + 3, base + 5)]
    # lint fibres: thin curled ribbons lying across the knurl and barrels
    for _ in range(46):
        th = rnd.uniform(0.2, math.pi - 0.2) + math.pi / 2 + rnd.uniform(-0.3, 0.3)
        z = rnd.uniform(41, 57) if rnd.random() < 0.6 else rnd.uniform(8, 75)
        r = (33.3 if 42 < z < 56 else 33.2 if 40 <= z <= 58 else 30.5 if z < 22 else 32.5 if z < 31 else 31.1 if z < 40 else 31.7) + 0.03
        ln = rnd.uniform(0.5, 2.6); wd = rnd.uniform(0.006, 0.014)
        dirn = rnd.uniform(0, 2 * math.pi); curl = rnd.uniform(-1.6, 1.6)
        a_, z_ = th * r, z
        prev = None
        for k in range(9):
            ang = dirn + curl * k / 8
            a_ += math.cos(ang) * ln / 8; z_ += math.sin(ang) * ln / 8
            lift = r + 0.05 * math.sin(math.pi * k / 8) * rnd.uniform(0.5, 2.0)
            pts = []
            for sgn in (-1, 1):
                aa = a_ - math.sin(ang) * wd * sgn; zz2 = z_ + math.cos(ang) * wd * sgn
                pts.append(len(dv)); dv.append((lift * math.cos(aa / r) * MM, lift * math.sin(aa / r) * MM, zz2 * MM))
            if prev:
                df.append((prev[0], prev[1], pts[1], pts[0]))
            prev = pts
    if os.environ.get("AXY_DEBUG_NO_GLASS"):         # look-development aid: see the mechanism without the elements
        for ob in bpy.data.objects:
            if ob.name.endswith("_glass"):
                ob.hide_render = True
    dust = mesh_object("dust", dv, df, rig, sharp_deg=180)
    dm = paint("dust", (0.55, 0.52, 0.48), 0.9)
    dust.data.materials.append(dm)
    PARTS["_dust"] = dust
    return PARTS


def panel(name, w, h, mat):
    """Emissive rectangle with UVs, facing -Z in its own space."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 3, 2, 1)])
    uv = me.uv_layers.new(name="UVMap")
    for i, co in enumerate([(0, 0), (0, 1), (1, 1), (1, 0)]):
        uv.data[i].uv = co
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.visible_camera = False
    return ob


def aim(ob, loc, target, roll=0.0):
    loc = Vector(loc); target = Vector(target)
    ob.location = loc
    d = (target - loc).normalized()
    q = d.to_track_quat("-Z", "Y")
    ob.rotation_euler = (q.to_matrix() @ Matrix.Rotation(roll, 3, "Z")).to_euler()


# ----------------------------------------------------------------------------- per-frame state
AXIS = Vector((1, 0, 0))        # optical axis in world space (rig turns local Z onto world X)


def part_state(frame):
    """Offset along the axis (mm) and screw rotation (radians) for every part at a frame."""
    st = {}
    seats = {n: (s, e, t) for (n, s, e, t) in T.ASSEMBLY}
    for key, ex in T.EXPLODE.items():
        if key not in seats:
            st[key] = (0.0, 0.0) if frame >= 224 else (ex * 0.0, 0.0)
            continue
        s, e, turns = seats[key]
        if frame <= s:
            # slow weightless drift before the move, with a small anticipation pull-back
            ant = E.seg(frame, s - 12, s, "gather-in")
            off = ex * (1.0 + 0.035 * ant)
            rot = -turns * 2 * math.pi
        else:
            # travel: glide for the bulk, spring for the seat (overshoot comes from the spring)
            sec = (frame - s) / T.FPS
            dur = (e - s) / T.FPS
            g = E.seg(frame, s, e, "glide")
            sp = E.spring("seat", max(0.0, sec - dur * 0.72) * 2.2)
            k = min(1.0, g * 0.985 + 0.015 * sp) if frame < e else 1.0 - (1.0 - min(sp, 1.02)) * 0.0
            off = ex * 1.035 * (1.0 - k) if frame < e else 0.0
            rot = -turns * 2 * math.pi * (1.0 - E.seg(frame, s, e, "settle-out"))
        st[key] = (off, rot)
    return st


def aperture_at(frame):
    """Clear aperture radius in mm."""
    a, b = T.IRIS_CLOSE
    if frame < a:
        return 17.5
    return E.lerp(17.5, 6.0, E.seg(frame, a, b, "glide"))


# camera and light choreography per shot --------------------------------------
def shot_state(frame):
    name, a, b = T.shot_at(frame)
    u = (frame - a) / float(b - a)
    cam = {}
    lights = {}
    if name == "macro":
        # tangential view across the top of the focus ring: the knurl curves away to a horizon.
        # slow dolly along the axis; focus racks from the near flank to the horizon line.
        d = E.ease("drift", u)
        ox = T.EXPLODE["focus_ring"] * MM            # the ring is still floating apart in this shot
        cam["loc"] = Vector((ox + 0.0600 - 0.007 * d, -0.120, 0.0445 - 0.0016 * d))
        cam["look"] = Vector((ox + 0.0470, 0.0, 0.0300))
        cam["lens"] = 180.0
        cam["fstop"] = 13.0
        r = E.seg(frame, T.MACRO_RACK[0], T.MACRO_RACK[1], "rack")
        near = Vector((ox + 0.0500, -0.0215, 0.0255)); far = Vector((ox + 0.0490, -0.0040, 0.0331))
        cam["focus"] = near.lerp(far, r)
        s = E.seg(frame, T.MACRO_SWEEP[0], T.MACRO_SWEEP[1], "sweep")
        # the key sits behind and above, so the knurl mirrors it. It is a narrow feathered band
        # that enters from the right, crosses the field slowly and comes to rest over the ring.
        kx = ox + 0.049 + E.lerp(0.112, 0.004, s)
        lights["key_loc"] = Vector((kx, 0.24, 0.26))
        lights["key_aim"] = Vector((kx, 0.0, 0.03))
        up = E.seg(frame, 0, 56, "sweep")            # the band also fades up, so the shot opens from black
        lights["key_gain"] = 0.012 + 0.38 * up
        lights["front_gain"] = 0.9 * up      # small hard source: clipped pings on the facet tips
        lights["key_size"] = (0.55, 1.0)
        lights["rim_gain"] = 0.02 + 0.38 * s
        lights["fill_gain"] = 0.01 + 0.08 * s
        lights["top_gain"] = 0.01 + 0.10 * s
        lights["front_gain"] = 0.0
        lights["cool_gain"] = 0.05 + 0.75 * s
        lights["card_gain"] = 0.25 + 0.75 * up
        lights["card_loc"] = Vector((ox + 0.10, -0.42, 0.02)); lights["card_aim"] = Vector((ox + 0.049, 0, 0.03))
        lights["cool_loc"] = Vector((ox - 0.16, -0.10, 0.20)); lights["cool_aim"] = Vector((ox + 0.049, 0, 0.03))
    elif name == "hero":
        d = E.ease("ritardando", u)
        ang = math.radians(E.lerp(44.0, 38.0, d))
        dist = E.lerp(0.98, 0.92, d)
        cam["loc"] = Vector((0.045 + dist * math.cos(ang), -dist * math.sin(ang), 0.19 - 0.03 * d))
        cam["look"] = Vector((0.040, -0.002, -0.004))
        cam["lens"] = 210.0
        cam["fstop"] = 16.0
        cam["focus"] = Vector((0.070, -0.022, 0.018))
        s = E.seg(frame, T.HERO_SWEEP[0], T.HERO_SWEEP[1], "sweep")
        # key: one long strip above, lying along the axis; it slides forward along the lens
        # placed by reflection: for a cylinder on the x axis the light must sit behind the lens, mirrored
        # across it from the camera. The key line lands about 60 degrees up the barrel and slides down
        ky = E.lerp(0.22, 0.10, s)
        lights["key_loc"] = Vector((-0.56, ky, 0.41))
        lights["key_aim"] = Vector((-0.56, 0.0, 0.0))
        lights["key_size"] = (5.0, 0.28)
        lights["key_gain"] = 2.6
        # rim: a second long strip, lower on the camera side, for the line along the flank
        lights["rim_loc"] = Vector((-0.56, -0.35, 0.24)); lights["rim_aim"] = Vector((-0.56, 0, 0.0))
        lights["rim_size"] = (1.6, 0.45); lights["rim_gain"] = 1.5
        # cool: thin line from behind along the top edge, separating the barrel from the ground
        lights["cool_loc"] = Vector((0.0, 0.46, 0.20)); lights["cool_aim"] = Vector((0.03, 0, 0.0))
        lights["cool_roll"] = math.pi / 2; lights["cool_size"] = (1.0, 1.8); lights["cool_gain"] = 0.9
        lights["fill_gain"] = 2.4
        lights["top_gain"] = 2.2
        lights["front_gain"] = 3.0      # beside the camera: the barrel cannot mirror it, so it only gives the enamel its colour
        lights["glint_gain"] = 1.0
        lights["card_gain"] = 0.0
        # far card behind the set: the mirror floor carries it as a soft horizon glow behind the lens
        lights["kick_loc"] = Vector((-1.60, 1.19, 0.36)); lights["kick_aim"] = Vector((0.0, 0.0, 0.05)); lights["kick_gain"] = 0.0055; lights["kick_size"] = (70.0, 0.42)
    else:
        d = E.ease("drift", u)
        cam["loc"] = Vector((0.045 + 0.05 * d, -0.42, 0.10))
        cam["look"] = Vector((0.045, 0.0, 0.0))
        cam["lens"] = 70.0
        cam["fstop"] = 5.6
        cam["focus"] = Vector((0.045, -0.03, 0.0))
        kx = E.lerp(0.3, -0.1, d)
        lights["key_loc"] = Vector((kx, -0.10, 0.30))
        lights["key_aim"] = Vector((kx * 0.55 + 0.02, 0.0, 0.0))
        lights["key_gain"] = 1.0
        lights["rim_gain"] = 0.8
        lights["fill_gain"] = 0.7
        lights["top_gain"] = 1.0
        lights["front_gain"] = 1.0
        lights["cool_gain"] = 0.6
    return name, cam, lights


# ----------------------------------------------------------------------------- scene
def pick_device(sc):
    """Use a GPU when one is present (Metal on Apple Silicon), otherwise the CPU. Same command either way."""
    sc.cycles.device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except Exception:
        return "CPU"
    for kind in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == kind]
            if devs:
                for d in prefs.devices:
                    d.use = True
                sc.cycles.device = "GPU"
                return kind
        except Exception:
            continue
    return "CPU"


def build_scene(quality):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.render.fps = T.FPS
    sc.unit_settings.scale_length = 1.0
    sc.frame_start, sc.frame_end = 0, T.DURATION - 1

    rig = bpy.data.objects.new("lens_rig", None)
    sc.collection.objects.link(rig)
    rig.rotation_euler = (0, math.radians(90), 0)       # local Z -> world X
    parts = build_lens(rig)

    # world: near-black studio with a faint warm-to-cool gradient so nothing falls to pure zero
    w = bpy.data.worlds.new("studio"); sc.world = w; w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25; ramp.color_ramp.elements[0].color = (0.0012, 0.0010, 0.0012, 1)
    ramp.color_ramp.elements[1].position = 1.0; ramp.color_ramp.elements[1].color = (0.010, 0.008, 0.007, 1)
    nt.links.new(sep.outputs["Z"], ramp.inputs[0]); nt.links.new(ramp.outputs[0], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0

    L = {}
    # key: long strip softbox above, parallel to the axis; it slides along the axis for the sweep
    L["key"] = panel("key_strip", 0.15, 0.085, softbox_mat("key_mat", 46.0, (1.0, 0.93, 0.84), edge=0.42))
    # rim: narrow cool strip from behind and below, gives the back edge
    L["rim"] = panel("rim_strip", 0.50, 0.03, softbox_mat("rim_mat", 55.0, (1.0, 0.95, 0.88), edge=0.12, core=0.35))
    # fill: large dim warm card camera-side, low
    L["fill"] = panel("fill_card", 0.6, 0.4, softbox_mat("fill_mat", 1.6, (1.0, 0.80, 0.62), edge=0.5))
    # top: big soft overhead, very dim, gives the enamel its long gradient
    L["top"] = panel("top_bank", 0.9, 0.5, softbox_mat("top_mat", 2.2, (0.95, 0.95, 1.0), edge=0.5))
    # kicker: small warm square far back for a second, smaller reflection in the brass
    L["kick"] = panel("kicker", 0.022, 0.34, softbox_mat("kick_mat", 22.0, (1.0, 0.72, 0.45), edge=0.5))
    # cool: narrow blue-white strip low on the camera's left, for colour contrast in the shadow side
    L["cool"] = panel("cool_strip", 0.03, 0.40, softbox_mat("cool_mat", 26.0, (0.62, 0.80, 1.0), edge=0.14, core=0.35))
    # front: tall softbox camera-left, the window that the front element mirrors
    L["front"] = panel("front_box", 0.20, 0.20, softbox_mat("front_mat", 16.0, (1.0, 0.95, 0.88), edge=0.07, round_=True))

    # floor: black acrylic the lens rests on. It is there for the camera only (a mirror image that
    # falls away with distance); it casts no shadow and is not seen in reflections, so the lights
    # set below the lens still do their work.
    if FLOOR:
        me = bpy.data.meshes.new("floor")
        me.from_pydata([(-3, -3, 0), (3, -3, 0), (3, 3, 0), (-3, 3, 0)], [], [(0, 1, 2, 3)])
        fl = bpy.data.objects.new("floor", me); sc.collection.objects.link(fl); fl.location = (0, 0, -0.0334)
        fm, fnt, fb, fout = new_mat("floor_acrylic")
        fb.inputs["Base Color"].default_value = (0.004, 0.004, 0.005, 1)
        fb.inputs["Roughness"].default_value = 0.5
        fb.inputs["Coat Weight"].default_value = 1.0
        tcf = N(fnt, "ShaderNodeTexCoord")
        nf = N(fnt, "ShaderNodeTexNoise"); nf.inputs["Scale"].default_value = 9.0; nf.inputs["Detail"].default_value = 6.0
        fnt.links.new(tcf.outputs["Object"], nf.inputs["Vector"])
        rf = N(fnt, "ShaderNodeMapRange"); rf.inputs["To Min"].default_value = 0.02; rf.inputs["To Max"].default_value = 0.05
        fnt.links.new(nf.outputs["Fac"], rf.inputs["Value"]); fnt.links.new(rf.outputs[0], fb.inputs["Coat Roughness"])
        me.materials.append(fm)
        fl.visible_shadow = False; fl.visible_glossy = False; fl.visible_diffuse = False; fl.visible_transmission = False

    # card: a deep red card low on the camera side, as a photographer would set one, so the
    # shadow side of the brass carries the oxblood instead of going to brown
    L["card"] = panel("red_card", 0.7, 0.45, softbox_mat("card_mat", 3.0, (0.62, 0.035, 0.05), edge=0.4))

    # glint: tall strip ahead of the lens on the far side of the axis, placed where the front
    # element can mirror it to the camera; every coated surface returns it in its own colour
    L["glint"] = panel("glint_strip", 0.20, 0.62, softbox_mat("glint_mat", 120.0, (1.0, 0.97, 0.93), edge=0.48, core=0.06))

    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data); sc.collection.objects.link(cam); sc.camera = cam
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.005; cam_data.clip_end = 20.0
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_blades = 9
    cam_data.dof.aperture_ratio = 1.0
    focus = bpy.data.objects.new("focus", None); sc.collection.objects.link(focus)
    cam_data.dof.focus_object = focus

    # colour: scene-linear, AgX view
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.0
    sc.display_settings.display_device = "sRGB"

    cy = sc.cycles
    pick_device(sc)
    final = quality == "final"
    # the picture is rendered sharp and the lens blur is built afterwards from depth (lib/dof.py).
    # A sharp frame converges quickly: 32 samples with a 0.015 noise threshold is clean after denoising.
    # Rendering the blur in camera needed far more samples and still left blotches in dark soft areas.
    cy.samples = 32 if final else 16
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.015 if final else 0.05
    cy.adaptive_min_samples = 24 if final else 12
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    try:
        cy.denoising_prefilter = "ACCURATE"
    except Exception:
        pass
    cy.max_bounces = 28; cy.glossy_bounces = 6; cy.transmission_bounces = 26; cy.diffuse_bounces = 2
    cy.caustics_reflective = False; cy.caustics_refractive = False
    cy.sample_clamp_indirect = 8.0
    cy.blur_glossy = 0.3
    cy.pixel_filter_type = "BLACKMAN_HARRIS"; cy.filter_width = 1.5
    cy.seed = SEED % 100000
    cy.use_animated_seed = True
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5                 # 180 degree shutter
    sc.render.use_persistent_data = True
    sc.render.threads_mode = "AUTO"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "16"
    sc.render.image_settings.compression = 15
    return sc, rig, parts, L, cam, focus


def apply_frame(frame, rig, parts, L, cam, focus, key=True):
    st = part_state(frame)
    for k, (off, rot) in st.items():
        ob = parts[k]
        ob.location = (0, 0, off * MM)
        ob.rotation_euler = (0, 0, rot)
        if key:
            ob.keyframe_insert("location", frame=frame); ob.keyframe_insert("rotation_euler", frame=frame)
    ra = aperture_at(frame)
    for bl in parts["_blades"]:
        bl.location = (0, ra * MM, 0)
        if key:
            bl.keyframe_insert("location", frame=frame)
    name, c, lg = shot_state(frame)
    aim(cam, c["loc"], c["look"])
    cam.data.lens = c["lens"]; cam.data.dof.aperture_fstop = c["fstop"]
    focus.location = c["focus"]
    # lights
    aim(L["key"], lg["key_loc"], lg["key_aim"], roll=0.0)
    for nm in ("key", "rim", "cool", "kick"):
        sx, sy = lg.get(nm + "_size", (1.0, 1.0))
        L[nm].scale = (sx, sy, 1.0)
        if key:
            L[nm].keyframe_insert("scale", frame=frame)
    aim(L["rim"], lg.get("rim_loc", Vector((0.02, 0.30, -0.10))), lg.get("rim_aim", Vector((0.04, 0, 0))), roll=lg.get("rim_roll", 0.0))
    aim(L["fill"], (0.25, -0.55, -0.12), (0.04, 0, 0))
    aim(L["top"], (0.0, 0.05, 0.75), (0.04, 0, 0))
    aim(L["kick"], lg.get("kick_loc", Vector((-0.35, -0.25, 0.16))), lg.get("kick_aim", Vector((0.04, 0, 0))))
    aim(L["front"], (0.80, -0.30, 0.42), (0.07, 0, 0))
    aim(L["card"], lg.get("card_loc", Vector((0.20, -0.50, -0.02))), lg.get("card_aim", Vector((0.04, 0, 0))))
    aim(L["glint"], lg.get("glint_loc", Vector((0.95, 0.30, 0.06))), (0.07, 0, 0))
    aim(L["cool"], lg.get("cool_loc", Vector((-0.30, -0.22, -0.02))), lg.get("cool_aim", Vector((0.04, 0, 0))), roll=lg.get("cool_roll", 0.0))
    for nm, gain in (("key", lg["key_gain"]), ("rim", lg["rim_gain"]), ("fill", lg["fill_gain"]), ("top", lg["top_gain"]), ("front", lg["front_gain"]), ("cool", lg["cool_gain"]), ("glint", lg.get("glint_gain", 0.0)), ("card", lg.get("card_gain", 0.0)), ("kick", lg.get("kick_gain", 1.0))):
        node = [n for n in L[nm].data.materials[0].node_tree.nodes if n.type == "MATH" and n.operation == "MULTIPLY" and not n.inputs[1].is_linked][-1]
        if "base" not in node:
            node["base"] = node.inputs[1].default_value
        node.inputs[1].default_value = node["base"] * gain
        if key:
            node.inputs[1].keyframe_insert("default_value", frame=frame)
    if key:
        for ob in (cam, focus, L["key"], L["rim"], L["fill"], L["top"], L["kick"], L["front"], L["cool"], L["glint"], L["card"]):
            ob.keyframe_insert("location", frame=frame); ob.keyframe_insert("rotation_euler", frame=frame)
        cam.data.keyframe_insert("lens", frame=frame)
        cam.data.dof.keyframe_insert("aperture_fstop", frame=frame)


def linearise(ids):
    for idb in ids:
        ad = getattr(idb, "animation_data", None)
        if not ad or not ad.action:
            continue
        act = ad.action
        fcs = []
        try:
            fcs = list(act.fcurves)
        except Exception:
            for layer in act.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        fcs += list(bag.fcurves)
        for fc in fcs:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--quality", default="preview", choices=["preview", "final"])
    ap.add_argument("--frames", default="0-0")
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=0)
    ap.add_argument("--threshold", type=float, default=0.0)
    ap.add_argument("--crop", default="")           # x0,x1,y0,y1 in 0..1 (border render)
    ap.add_argument("--save-blend", default="")
    ap.add_argument("--allow-mixed", action="store_true")
    a = ap.parse_args(argv)
    f0, f1 = [int(x) for x in a.frames.split("-")]
    sc, rig, parts, L, cam, focus = build_scene(a.quality)
    if a.samples:
        sc.cycles.samples = a.samples
    if a.threshold:
        sc.cycles.adaptive_threshold = a.threshold
    if T.shot_at(f0)[0] == "macro":
        # no glass is in view in the macro shot, so the long paths the element stack needs are not paid for
        sc.cycles.max_bounces = 8; sc.cycles.glossy_bounces = 5; sc.cycles.transmission_bounces = 10
    sc.render.resolution_x = 1920; sc.render.resolution_y = 1080; sc.render.resolution_percentage = a.scale
    if a.crop:
        x0, x1, y0, y1 = [float(v) for v in a.crop.split(",")]
        sc.render.use_border = True; sc.render.use_crop_to_border = True
        sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = x0, x1, y0, y1
    # bake every frame in range (plus one either side for motion blur) as linear keys
    name0 = T.shot_at(f0)[0]
    for f in range(max(0, f0 - 1), min(T.DURATION - 1, f1 + 1) + 1):
        if T.shot_at(f)[0] != name0 and not (f0 <= f <= f1):
            continue    # never blur across a cut
        apply_frame(f, rig, parts, L, cam, focus, key=True)
    ids = list(bpy.data.objects) + list(bpy.data.cameras) + [m.node_tree for m in bpy.data.materials if m.node_tree]
    linearise(ids)
    if a.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=a.save_blend)
    os.makedirs(a.out, exist_ok=True)
    exr_dir = os.path.join(a.out, "linear"); os.makedirs(exr_dir, exist_ok=True)
    # one frame folder, one version of the picture: refuse to add frames from changed sources
    stamp = os.path.join(a.out, "source.sha256")
    now = source_hash()
    if os.path.exists(stamp):
        if open(stamp).read().strip() != now and not a.allow_mixed:
            sys.exit("sources changed since the frames in %s were rendered; clear the folder or render to a new one" % a.out)
    else:
        open(stamp, "w").write(now)
    depth_mat = depth_material()
    for f in range(f0, f1 + 1, a.step):
        target = os.path.join(a.out, "f%04d.png" % f)
        if os.path.exists(target):
            continue
        sc.frame_set(f)
        beauty = os.path.join(exr_dir, "b%04d.exr" % f)
        zfile = os.path.join(exr_dir, "z%04d.exr" % f)
        cam.data.dof.use_dof = False                     # sharp render; lens blur is built from depth afterwards
        if not os.path.exists(beauty):
            render_exr(sc, beauty)
        if not os.path.exists(zfile):
            render_depth(sc, depth_mat, zfile)
        rgb = load_exr(beauty)[..., :3]
        z = load_exr(zfile)[..., 0]
        focus_dist = (focus.matrix_world.translation - cam.matrix_world.translation).dot(
            (cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))))
        out = DOF.lens_blur(rgb, z, focus_dist, cam.data.dof.aperture_fstop, cam.data.lens * MM, cam.data.sensor_width * MM,
                            max_radius=110.0 * sc.render.resolution_percentage / 100.0)
        save_view(sc, out, target)
        print("RENDERED", f, flush=True)


def source_hash():
    """Hash of everything that decides this film's picture. Of the shared easing library only the
    curves this film names are counted, so another film adding a curve does not disturb a render."""
    import hashlib, json
    h = hashlib.sha256()
    text = b""
    for path in (os.path.abspath(__file__), os.path.join(HERE, "timeline.py"),
                 os.path.join(ROOT, "lib", "easing.py"), os.path.join(ROOT, "lib", "dof.py")):
        data = open(path, "rb").read()
        h.update(data)
        text += data
    lib = json.load(open(os.path.join(ROOT, "lib", "easing.json")))
    for kind in ("bezier", "spring"):
        for name in sorted(lib[kind]):
            if ('"%s"' % name).encode() in text:
                h.update(json.dumps([kind, name, lib[kind][name]], sort_keys=True).encode())
    return h.hexdigest()


def depth_material():
    m, nt, b, out = new_mat("depth_override")
    nt.nodes.remove(b)
    cd = N(nt, "ShaderNodeCameraData")
    em = N(nt, "ShaderNodeEmission")
    nt.links.new(cd.outputs["View Z Depth"], em.inputs["Strength"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def render_exr(sc, path):
    im = sc.render.image_settings
    im.file_format = "OPEN_EXR"; im.color_depth = "32"; im.exr_codec = "ZIP"; im.color_mode = "RGB"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def render_depth(sc, mat, path):
    """One unfiltered sample per pixel with every surface emitting its own distance from the camera."""
    cy = sc.cycles; vl = bpy.context.view_layer
    keep = (cy.samples, cy.use_adaptive_sampling, cy.use_denoising, sc.render.use_motion_blur, cy.pixel_filter_type, cy.filter_width)
    world_strength = sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value
    cy.samples = 1; cy.use_adaptive_sampling = False; cy.use_denoising = False
    sc.render.use_motion_blur = False; cy.pixel_filter_type = "BOX"; cy.filter_width = 0.01
    sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
    vl.material_override = mat
    hidden = [o for o in bpy.data.objects if o.type == "MESH" and not o.visible_camera]
    try:
        render_exr(sc, path)
    finally:
        vl.material_override = None
        sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = world_strength
        (cy.samples, cy.use_adaptive_sampling, cy.use_denoising, sc.render.use_motion_blur, cy.pixel_filter_type, cy.filter_width) = keep


def load_exr(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    arr = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(arr)
    bpy.data.images.remove(img)
    return arr.reshape(h, w, 4)[::-1]


def save_view(sc, rgb, path):
    """Write a scene-linear image through the scene's view transform (AgX) as a 16-bit PNG."""
    h, w, _ = rgb.shape
    img = bpy.data.images.new("finish", w, h, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Linear Rec.709"
    buf = np.ones((h, w, 4), np.float32); buf[..., :3] = rgb[::-1]
    img.pixels.foreach_set(buf.ravel())
    im = sc.render.image_settings
    im.file_format = "PNG"; im.color_depth = "16"; im.color_mode = "RGB"; im.compression = 15
    img.save_render(path, scene=sc)
    bpy.data.images.remove(img)


if __name__ == "__main__":
    main()

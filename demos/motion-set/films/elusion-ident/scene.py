"""Elusion Works ident, second idea: the name is only ever a reflection.

A copper lock-up (the brand's own, from lockup.py) hangs off camera. All the camera ever sees is its
reflection in a slab of fractured obsidian. Each fracture face has its own tilt, so each throws its piece
of the reflection somewhere else; `disagree` scales every tilt, and at 0 the faces are one plane and
the reflection is whole. One light, one camera. Rendered with Cycles (Blender as a Python module).

    python scene.py --out still.png [--disagree 0.0] [--scale 100] [--samples 96] [--seed 7]"""
import argparse, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
from scipy.spatial import Voronoi

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "out", "elusion-ident", "reflection")
LOCKUP = os.path.join(OUT, "lockup.png")

# brand colours, exactly as the site has them
OBSIDIAN = "#030305"; BONE = "#f4efe7"; COPPER = "#d7a16f"; COPPER_HI = "#f5c79a"; SLATE = "#9bb0c2"

CAM_POS = (0.0, -7.2, 5.4); CAM_LENS = 70.0
IMAGE_DEPTH = 3.4            # how far behind the glass the reflection appears to float
IMAGE_WIDTH = 5.3            # width of the lock-up image (with its clear space) in the reflection, scene units
MAX_TILT = math.radians(11.0) # the largest tilt of any face when disagree = 1
TONE = 0.30                  # the site sets ELUSION in a greyer tone than Works; in the reflection the two are pulled close so the lock-up holds as one
BAR = 3.2                    # emission of the bar of light inside the soft box
GLOW = 5.5                   # the even glow under the copper, so no letter ever goes dark
SIGN_LIGHT = 9000.0          # the strip of light that travels across the copper
SIGN = 15.0                  # emission of the copper lock-up; what you see is a few per cent of it
ROOM = 0.02                  # brightness of the room's glow at its brightest
CHAMFER = 0.035              # width of the broken edge of a face
GAP = 0.004                  # half-width of a fracture line
BLOW = (-2.05, -1.1)          # where the glass was struck: below and left of the name, clear of it
SPOKES = 17; ARC = 12        # cracks running out from the blow; straight pieces per curved crack
AIM = (0.0, 0.25, 0.0)       # the point on the glass the camera looks at
LOCKUP_ASPECT = 2160 / 4840  # height over width of the lock-up image lockup.py makes
INK = (1.0, 1.0)            # the share of that image, each way, that the lock-up itself fills (with a little margin)
NAME_REST = 0.011            # the faces under the name rest a hair out of plane too: it stays a reflection in broken glass
REST = 0.26                  # how far out of plane the outer faces stay at rest
FSTOP = 4.0                  # the cracks sit nearer than the reflection, so they go a little soft
STAGGER = 2                  # frames between one ring of faces arriving and the next
SOFTBOX = 0.9                # emission of the large soft slate light the glass reflects


def lin(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255.0
    return tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)) + (1.0,)


def cells(seed):
    """Fracture faces. Glass struck at one point breaks in long cracks that run out from the blow and
    short curved ones that ring it, and the rings do not line up from one sector to the next."""
    rg = np.random.default_rng(seed)
    ang = np.sort(rg.uniform(0, 2 * np.pi, SPOKES))
    ang = np.sort((np.linspace(0, 2 * np.pi, SPOKES, endpoint=False) + rg.uniform(-0.5, 0.5, SPOKES) * 2 * np.pi / SPOKES * 0.8))
    out = []
    for i in range(SPOKES):
        a0, a1 = ang[i], ang[(i + 1) % SPOKES] + (2 * np.pi if i == SPOKES - 1 else 0.0)
        radii = [0.0]
        r = rg.uniform(0.35, 0.8)
        while r < 30.0:
            radii.append(r); r *= rg.uniform(1.6, 2.4)
        radii.append(60.0)
        for r0, r1 in zip(radii, radii[1:]):
            arc = np.linspace(a0, a1, ARC + 1)
            bow0, bow1 = rg.uniform(0.96, 1.0), rg.uniform(0.94, 1.0)       # the ring cracks are not true circles
            outer = [(r1 * (bow1 + (1 - bow1) * abs(2 * t - 1)) * np.cos(a), r1 * (bow1 + (1 - bow1) * abs(2 * t - 1)) * np.sin(a))
                     for t, a in zip(np.linspace(0, 1, ARC + 1), arc)]
            inner = [(r0 * (bow0 + (1 - bow0) * abs(2 * t - 1)) * np.cos(a), r0 * (bow0 + (1 - bow0) * abs(2 * t - 1)) * np.sin(a))
                     for t, a in zip(np.linspace(0, 1, ARC + 1), arc)][::-1] if r0 > 0 else [(0.0, 0.0)]
            poly = np.array(outer + inner) + np.array(BLOW)
            c = poly.mean(axis=0)
            out.append((c, poly, rg.normal(0, 1, 2), rg.uniform(-1, 1)))
    return out


def height_map():
    """The lock-up's alpha, softened, as a height map: the letters stand a little proud with rounded edges."""
    from PIL import Image, ImageFilter
    path = os.path.join(OUT, "lockup-height.png")
    if not os.path.exists(path) or os.path.getmtime(path) < os.path.getmtime(LOCKUP):
        Image.open(LOCKUP).getchannel("A").filter(ImageFilter.GaussianBlur(4)).save(path)
    return path


def footprint():
    """The patch of the slab the name is seen in: the camera's rays through the corners of the lock-up's
    ink, carried to the glass. Worked out from the same numbers the scene is built from."""
    aim = np.array(AIM); cam = np.array(CAM_POS)
    d = (aim - cam) / np.linalg.norm(aim - cam)
    right = np.cross(d, [0, 0, 1.0]); right /= np.linalg.norm(right); up = np.cross(right, d)
    centre = aim + d * IMAGE_DEPTH
    w, h = IMAGE_WIDTH * INK[0], IMAGE_WIDTH * LOCKUP_ASPECT * INK[1]
    quad = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        p = centre + right * sx * w / 2 + up * sy * h / 2
        t = cam[2] / (cam[2] - p[2]); quad.append((cam + (p - cam) * t)[:2])
    return np.array(quad)


def inside(pts, poly):
    x, y = pts[:, 0][:, None], pts[:, 1][:, None]
    x0, y0 = poly[:, 0][None], poly[:, 1][None]; x1, y1 = np.roll(poly[:, 0], -1)[None], np.roll(poly[:, 1], -1)[None]
    cross = ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-12) + x0)
    return cross.sum(axis=1) % 2 == 1


_GRID = None


def under_name(poly):
    """True for a face that carries any part of the name: those come to rest in one plane. The faces
    around them never quite settle, which is what keeps the still frame a piece of broken glass."""
    global _GRID
    if _GRID is None:
        q = footprint(); u, v = np.meshgrid(np.linspace(0, 1, 60), np.linspace(0, 1, 24))
        _GRID = ((1 - u) * (1 - v))[..., None] * q[0] + (u * (1 - v))[..., None] * q[1] + (u * v)[..., None] * q[2] + ((1 - u) * v)[..., None] * q[3]
        _GRID = _GRID.reshape(-1, 2)
    return bool(inside(_GRID, np.asarray(poly)).any())


def pose(d, tilt, lift, named):
    """Where a face sits when it disagrees by d."""
    k = d + NAME_REST * (1.0 - min(1.0, abs(d))) if named else d + REST * (1.0 - abs(d)) * (1 if d >= 0 else -1)
    return (0.008 * lift * k,), (MAX_TILT * 0.5 * tilt[0] * k, MAX_TILT * 0.5 * tilt[1] * k, 0.0)


def lags(cs):
    """Frames by which each face runs ahead of the timeline. The faces that carry the name arrive in
    three groups outward from the blow, STAGGER frames apart; the farthest group is the largest and
    lands exactly on the beat. The faces around them follow the same wave."""
    dist = np.array([float(np.hypot(c[0] - BLOW[0], c[1] - BLOW[1])) for c, _, _, _ in cs])
    named = [under_name(poly) for _, poly, _, _ in cs]
    nd = np.sort(dist[np.array(named)])
    cut1, cut2 = nd[len(nd) // 8], nd[len(nd) // 4]          # an eighth, an eighth, then three quarters of them on the beat
    group = lambda d: 2 if d < cut1 else (1 if d < cut2 else 0)
    return [float(group(d) * STAGGER) for d in dist], named


def build(disagree, seed, light_x=-5.0, sweep=0.38, glow=1.0, blur=None, push=0.0, flash=1.0, bar=0.62, flash_sign=1.0, lamp=1.0):
    """disagree: a number (every face the same), or a function of a face's lag in frames.
    blur: None, or the same kind of thing for the next frame; then the faces are keyed across the
    frame and Cycles blurs their travel over a half-open shutter."""
    dfun = disagree if callable(disagree) else (lambda lag: disagree)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    sc = bpy.context.scene
    # obsidian: black volcanic glass. Nearly all of what you see in it is reflection.
    mat = bpy.data.materials.new("obsidian"); mat.use_nodes = True
    nt = mat.node_tree; bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = lin(OBSIDIAN)
    bsdf.inputs["Roughness"].default_value = 0.035
    bsdf.inputs["IOR"].default_value = 1.49
    # faint flow banding: the roughness wanders very slightly along one direction
    tex = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); wave = nt.nodes.new("ShaderNodeTexWave")
    mp.inputs["Rotation"].default_value = (0, 0, 0.5); wave.inputs["Scale"].default_value = 1.6; wave.inputs["Distortion"].default_value = 5.0
    wave.inputs["Detail"].default_value = 3.0
    ramp = nt.nodes.new("ShaderNodeMapRange"); ramp.inputs["To Min"].default_value = 0.002; ramp.inputs["To Max"].default_value = 0.007
    nt.links.new(tex.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Value"]); nt.links.new(ramp.outputs["Result"], bsdf.inputs["Roughness"])
    # the fracture surface: where the glass broke it is not polished. Conchoidal ripples (rings spreading
    # from the point of the blow) catch the light as thin bright arcs.
    fr = bpy.data.materials.new("fracture"); fr.use_nodes = True
    fn = fr.node_tree; fb = fn.nodes["Principled BSDF"]
    fb.inputs["Base Color"].default_value = lin(OBSIDIAN); fb.inputs["Roughness"].default_value = 0.045; fb.inputs["IOR"].default_value = 1.49
    ftc = fn.nodes.new("ShaderNodeTexCoord"); rings = fn.nodes.new("ShaderNodeTexWave"); rings.wave_type = "RINGS"
    rings.inputs["Scale"].default_value = 3.0; rings.inputs["Distortion"].default_value = 2.5; rings.inputs["Detail"].default_value = 2.0
    bump = fn.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.22; bump.inputs["Distance"].default_value = 0.02
    fn.links.new(ftc.outputs["Object"], rings.inputs["Vector"]); fn.links.new(rings.outputs["Fac"], bump.inputs["Height"])
    cs = cells(seed); lag, names = lags(cs)
    quiet = fr.copy(); quiet.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6     # under the name the breaks do not glint: the name is whole
    quiet.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.15
    for (c, poly, tilt, lift), lg, named in zip(cs, lag, names):
        me = bpy.data.meshes.new("face"); bm = bmesh.new()
        inset = c + (poly - c) * (1.0 - GAP / max(0.2, np.linalg.norm(poly - c, axis=1).min()))
        top = [bm.verts.new((x - c[0], y - c[1], 0.0)) for x, y in inset]
        f = bm.faces.new(top)
        r = bmesh.ops.extrude_face_region(bm, geom=[f])
        bmesh.ops.translate(bm, vec=(0, 0, -0.6), verts=[v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new("face", me); sc.collection.objects.link(ob)
        own = mat.copy(); rr = own.node_tree.nodes["Map Range"]; q = 0.5 + 0.5 * lift
        rr.inputs["To Min"].default_value = 0.002 + 0.004 * q; rr.inputs["To Max"].default_value = 0.006 + 0.008 * q
        ob.data.materials.append(own); ob.data.materials.append(quiet if named else fr)
        bev = ob.modifiers.new("edge", "BEVEL"); bev.width = CHAMFER * (0.6 + 0.8 * abs(lift)) * (0.12 if named else 1.0); bev.segments = 2; bev.profile = 0.7
        bev.limit_method = "ANGLE"; bev.material = 1; bev.harden_normals = True
        if named:                                        # every face that carries the name throws its piece well away
            m = math.hypot(tilt[0], tilt[1]) or 1.0
            if m < 0.8:
                tilt = (tilt[0] * 0.8 / m, tilt[1] * 0.8 / m)
        z, rot = pose(dfun(lg), tilt, lift, named)
        ob.location = (c[0], c[1], z[0]); ob.rotation_euler = rot
        if blur is not None:
            ob.keyframe_insert("location", frame=1); ob.keyframe_insert("rotation_euler", frame=1)
            z2, rot2 = pose(blur(lg), tilt, lift, named)
            ob.location = (c[0], c[1], z2[0]); ob.rotation_euler = rot2
            ob.keyframe_insert("location", frame=2); ob.keyframe_insert("rotation_euler", frame=2)
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(30.0))
    # camera
    cam = bpy.data.cameras.new("cam"); cam.lens = CAM_LENS; cam.sensor_width = 36.0
    co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
    aim = Vector(AIM); cam_pos = Vector(CAM_POS)
    co.location = cam_pos + (cam_pos - aim) * push       # push > 0 is further back; the film ends at 0
    cam.dof.use_dof = True; cam.dof.aperture_fstop = FSTOP
    cam.dof.focus_distance = (cam_pos - aim).length * (1 + push) + IMAGE_DEPTH     # focus on the reflection, not the glass
    co.rotation_euler = (aim - cam_pos).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    # where the reflection should appear: a card facing the camera, behind the glass; the real lock-up
    # is that card mirrored in the plane of the glass, which puts it above the slab and out of frame
    d = (aim - cam_pos).normalized()
    centre = aim + d * IMAGE_DEPTH
    img = bpy.data.images.load(LOCKUP); iw, ih = img.size
    w, h = IMAGE_WIDTH, IMAGE_WIDTH * ih / iw
    me = bpy.data.meshes.new("lockup")
    me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 1, 2, 3)])
    me.uv_layers.new(name="uv"); 
    for loop, uv in zip(me.uv_layers[0].data, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop.uv = uv
    lo = bpy.data.objects.new("lockup", me); sc.collection.objects.link(lo)
    virtual = co.matrix_world.to_3x3().to_4x4(); virtual.translation = centre     # facing the camera, upright in its view
    mirror = Matrix.Diagonal((1, 1, -1, 1))
    lo.matrix_world = mirror @ virtual
    # the sign is real copper: brushed metal, raised a little so its edges catch, lit by its own strip of
    # light that travels across it. What the glass shows is therefore a reflection of lit metal, with a
    # hot streak and roll-off, never a flat fill. A low even glow underneath keeps every letter readable.
    lm = bpy.data.materials.new("copper-sign"); lm.use_nodes = True; n = lm.node_tree
    pb = n.nodes["Principled BSDF"]; out = n.nodes["Material Output"]
    pb.inputs["Base Color"].default_value = lin(COPPER); pb.inputs["Metallic"].default_value = 1.0
    pb.inputs["Roughness"].default_value = 0.5; pb.inputs["Anisotropic"].default_value = 0.4
    it = n.nodes.new("ShaderNodeTexImage"); it.image = img; it.extension = "CLIP"
    ht = n.nodes.new("ShaderNodeTexImage"); ht.image = bpy.data.images.load(height_map()); ht.extension = "CLIP"; ht.image.colorspace_settings.name = "Non-Color"
    bp = n.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 1.0; bp.inputs["Distance"].default_value = 0.025
    n.links.new(ht.outputs["Color"], bp.inputs["Height"])     # the raised edge is kept available but not wired: it made small letters hollow and soft
    em = n.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = lin(COPPER); em.inputs["Strength"].default_value = GLOW
    add = n.nodes.new("ShaderNodeAddShader"); mix = n.nodes.new("ShaderNodeMixShader"); tr = n.nodes.new("ShaderNodeBsdfTransparent")
    n.links.new(pb.outputs[0], add.inputs[0]); n.links.new(em.outputs[0], add.inputs[1])
    n.links.new(it.outputs["Alpha"], mix.inputs["Fac"]); n.links.new(tr.outputs[0], mix.inputs[1]); n.links.new(add.outputs[0], mix.inputs[2])
    n.links.new(mix.outputs[0], out.inputs["Surface"])
    me.materials.append(lm)
    front = (lo.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized(); side = (lo.matrix_world.to_3x3() @ Vector((1, 0, 0))).normalized()
    if front.z > 0:
        front = -front                                  # the face the glass sees looks down at the slab
    sl = bpy.data.lights.new("sign-light", "AREA"); sl.shape = "RECTANGLE"; sl.size = 5.5; sl.size_y = 5.0; sl.energy = SIGN_LIGHT * flash_sign
    sl.color = lin(COPPER_HI)[:3]
    so_ = bpy.data.objects.new("sign-light", sl); sc.collection.objects.link(so_)
    target = lo.matrix_world.translation + side * (sweep - 0.5) * IMAGE_WIDTH
    so_.location = target + front * 4.6 + side * 0.6
    so_.rotation_euler = (target - so_.location).to_track_quat("-Z", "Y").to_euler()
    only = bpy.data.collections.new("lit-by-sign-light"); only.objects.link(lo)       # light linking: this light falls on the copper only,
    so_.light_linking.receiver_collection = only                                      # so the glass never shows the lamp itself
    # the one light: a long soft strip, low and to the left, that the fracture edges catch
    ld = bpy.data.lights.new("key", "AREA"); ld.shape = "RECTANGLE"; ld.size = 9.0; ld.size_y = 0.5; ld.energy = 2000.0 * flash
    ld.color = lin(COPPER_HI)[:3]
    lt = bpy.data.objects.new("key", ld); sc.collection.objects.link(lt)
    lt.location = (light_x, 5.5, 0.9); lt.rotation_euler = (Vector((0, 0.5, 0)) - Vector(lt.location)).to_track_quat("-Z", "Y").to_euler()
    # what the glass has to reflect: one large soft slate light, low and far, whose lower edge fades out.
    # At rest it is a calm glow along the top of the frame; a tilted face swings a slab of it into view.
    sm = bpy.data.meshes.new("softbox"); W, y0, z0, z1 = 40.0, 34.0, 8.0, 22.0
    sm.from_pydata([(-W, y0, z0), (W, y0, z0), (W, y0, z1), (-W, y0, z1)], [], [(0, 1, 2, 3)])
    sm.uv_layers.new(name="uv")
    for loop, uv in zip(sm.uv_layers[0].data, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop.uv = uv
    so = bpy.data.objects.new("softbox", sm); sc.collection.objects.link(so)
    sb = bpy.data.materials.new("softbox"); sb.use_nodes = True; q = sb.node_tree
    for node in list(q.nodes):
        q.nodes.remove(node)
    qo = q.nodes.new("ShaderNodeOutputMaterial"); qe = q.nodes.new("ShaderNodeEmission"); qt = q.nodes.new("ShaderNodeTexCoord")
    qs = q.nodes.new("ShaderNodeSeparateXYZ"); qr = q.nodes.new("ShaderNodeMapRange"); qr.interpolation_type = "SMOOTHERSTEP"
    qr.inputs["From Min"].default_value = 1.0; qr.inputs["From Max"].default_value = 0.45; qr.inputs["To Min"].default_value = 0.0; qr.inputs["To Max"].default_value = SOFTBOX * glow
    qe.inputs["Color"].default_value = lin(SLATE)
    q.links.new(qt.outputs["UV"], qs.inputs["Vector"]); q.links.new(qs.outputs["Y"], qr.inputs["Value"])
    # a long bar of light inside the box: a soft-edged strip the glass can be seen to reflect, and which travels
    bar_lo = q.nodes.new("ShaderNodeMapRange"); bar_lo.interpolation_type = "SMOOTHERSTEP"; bar_hi = q.nodes.new("ShaderNodeMapRange"); bar_hi.interpolation_type = "SMOOTHERSTEP"
    bar_lo.inputs["From Min"].default_value = bar - 0.13; bar_lo.inputs["From Max"].default_value = bar - 0.0
    bar_hi.inputs["From Min"].default_value = bar + 0.13; bar_hi.inputs["From Max"].default_value = bar + 0.0
    bm_ = q.nodes.new("ShaderNodeMath"); bm_.operation = "MULTIPLY"; bs = q.nodes.new("ShaderNodeMath"); bs.operation = "MULTIPLY_ADD"; bs.inputs[1].default_value = BAR * glow * lamp
    q.links.new(qs.outputs["Y"], bar_lo.inputs["Value"]); q.links.new(qs.outputs["Y"], bar_hi.inputs["Value"])
    q.links.new(bar_lo.outputs["Result"], bm_.inputs[0]); q.links.new(bar_hi.outputs["Result"], bm_.inputs[1])
    q.links.new(bm_.outputs[0], bs.inputs[0]); q.links.new(qr.outputs["Result"], bs.inputs[2]); q.links.new(bs.outputs[0], qe.inputs["Strength"])
    q.links.new(qe.outputs[0], qo.inputs["Surface"]); sm.materials.append(sb)
    world = bpy.data.worlds.new("w"); world.use_nodes = True; sc.world = world
    # the room: dark, with a faint slate glow low on one side, so a tilted face has something to show
    wn = world.node_tree; bg = wn.nodes["Background"]; tc = wn.nodes.new("ShaderNodeTexCoord"); sx = wn.nodes.new("ShaderNodeSeparateXYZ")
    mr = wn.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = -0.2; mr.inputs["From Max"].default_value = 1.0
    mr.inputs["To Min"].default_value = 0.0; mr.inputs["To Max"].default_value = ROOM
    bg.inputs["Color"].default_value = lin(SLATE)
    wn.links.new(tc.outputs["Generated"], sx.inputs["Vector"]); wn.links.new(sx.outputs["Y"], mr.inputs["Value"]); wn.links.new(mr.outputs["Result"], bg.inputs["Strength"])
    return sc, co, lo


def off_frame(sc, co, lo):
    """The real lock-up must never be in shot: every corner projects outside the frame."""
    from bpy_extras.object_utils import world_to_camera_view
    pts = [world_to_camera_view(sc, co, lo.matrix_world @ v.co) for v in lo.data.vertices]
    return all(not (0 <= p.x <= 1 and 0 <= p.y <= 1 and p.z > 0) for p in pts), [(round(p.x, 3), round(p.y, 3)) for p in pts]


def at(f, cut="test"):
    """(disagree as a function of a face's lag, light x, sweep, glow) at frame f of a cut, from
    timeline.py, on named curves only."""
    sys.path.insert(0, HERE)
    import ease as E, timeline as T
    c = T.CUTS[cut]; k = c["keys"]

    def d(lag=0.0):
        g = f + lag
        if g >= c["catch"]:
            return E.ring("agree", (g - c["catch"]) / T.FPS, 0.0, c["overshoot"])
        v = k[0][1]
        for (fa, va, _), (fb, vb, curve) in zip(k, k[1:]):
            if fa <= g <= fb:
                v = va + (vb - va) * E.seg(g, fa, fb, curve)
        return v
    track = lambda name: float(np.interp(f, [q[0] for q in c[name]], [q[1] for q in c[name]]))
    return d, track("light"), track("sweep"), track("glow"), track("push"), track("flash"), track("bar"), track("lamp")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--disagree", type=float, default=0.0)
    ap.add_argument("--frames", default=""); ap.add_argument("--cut", default="test")
    ap.add_argument("--scale", type=int, default=100); ap.add_argument("--samples", type=int, default=96); ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    if a.frames:
        # a run of frames into a folder; frames already there are kept, so a stopped render resumes
        import shutil, timeline as T
        first, last = [int(v) for v in a.frames.split("-")]; os.makedirs(a.out, exist_ok=True)
        for f in range(first, last + 1):
            path = os.path.join(a.out, "f%04d.png" % f)
            if os.path.exists(path):
                continue
            hold = T.CUTS[a.cut]["hold_from"]
            if f > hold:
                shutil.copyfile(os.path.join(a.out, "f%04d.png" % hold), path)      # the hold is one frame, held
                continue
            d, lx, sw, gl, pu, fl, br, lp = at(f, a.cut)
            still = f >= hold
            sc, co, lo = build((lambda lag: 0.0) if still else d, a.seed, lx, sw, gl, blur=None if still else at(f + 1, a.cut)[0], push=pu, flash=fl, bar=br, flash_sign=1.0 + 0.15 * (fl - 1.0), lamp=lp); setup(sc, a)
            if still:
                sc.render.filepath = os.path.abspath(path); bpy.ops.render.render(write_still=True); print("frame %d hold" % f, flush=True)
                continue
            sc.frame_set(1); sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5; sc.render.motion_blur_position = "START"
            sc.render.filepath = os.path.abspath(path); bpy.ops.render.render(write_still=True)
            print("frame %d disagree %.4f" % (f, d(0.0)), flush=True)
        return
    sc, co, lo = build(a.disagree, a.seed)
    ok, where = off_frame(sc, co, lo)
    if not ok:
        raise SystemExit("the real lock-up is in shot: %s" % where)
    setup(sc, a)
    sc.render.filepath = os.path.abspath(a.out)
    bpy.ops.render.render(write_still=True)
    print("lock-up corners in camera view (outside 0..1 is off frame):", where)


def setup(sc, a):
    sc.cycles.sample_clamp_direct = 12.0; sc.cycles.sample_clamp_indirect = 4.0      # no fireflies on the fracture lips
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6; sc.cycles.seed = a.seed
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, a.scale
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_depth = "16"
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"
    sc.render.threads_mode = "AUTO"


if __name__ == "__main__":
    main()

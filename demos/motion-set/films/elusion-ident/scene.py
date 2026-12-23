"""Elusion Works ident, second idea: the name is only ever a reflection.

A copper lock-up (the brand's own, from lockup.py) hangs off camera. All the camera ever sees is its
reflection in a slab of fractured obsidian. Each fracture face has its own tilt, so each throws its piece
of the reflection somewhere else; `disagree` scales every tilt, and at 0 the faces are one plane and
the reflection is whole. One light, one camera. Rendered with Cycles (Blender as a Python module).

    python scene.py --out still.png [--disagree 0.0] [--scale 100] [--samples 96] [--seed 7]"""
import argparse, math, os, sys
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
from scipy.spatial import Voronoi

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "out", "elusion-ident", "reflection")
LOCKUP = os.path.join(OUT, "lockup.png")

# brand colours, exactly as the site has them
OBSIDIAN = "#030305"; BONE = "#f4efe7"; COPPER = "#d7a16f"; COPPER_HI = "#f5c79a"; SLATE = "#9bb0c2"

CAM_POS = Vector((0.0, -7.2, 5.4)); CAM_LENS = 70.0
IMAGE_DEPTH = 3.4            # how far behind the glass the reflection appears to float
IMAGE_WIDTH = 5.3            # width of the lock-up image (with its clear space) in the reflection, scene units
MAX_TILT = math.radians(7.0) # the largest tilt of any face when disagree = 1
SIGN = 15.0                  # emission of the copper lock-up; what you see is a few per cent of it
ROOM = 0.10                  # brightness of the room's glow at its brightest
GAP = 0.004                  # half-width of a fracture line
CELLS = 26


def lin(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255.0
    return tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)) + (1.0,)


def cells(seed):
    """Fracture faces: Voronoi cells over the slab, larger towards the middle where the name lies."""
    rg = np.random.default_rng(seed)
    pts = np.column_stack([rg.uniform(-8, 8, CELLS), rg.uniform(-6, 9, CELLS)])
    far = np.array([[-40, -40], [40, -40], [-40, 40], [40, 40], [0, -60], [0, 60], [-60, 0], [60, 0]])
    vor = Voronoi(np.vstack([pts, far]))
    out = []
    for i in range(CELLS):
        reg = vor.regions[vor.point_region[i]]
        if -1 in reg or not reg:
            continue
        poly = vor.vertices[reg]
        c = poly.mean(axis=0)
        ang = np.arctan2(poly[:, 1] - c[1], poly[:, 0] - c[0]); poly = poly[np.argsort(ang)]
        out.append((c, poly, rg.normal(0, 1, 2), rg.uniform(-1, 1)))
    return out


def build(disagree, seed, light_x=-7.5):
    bpy.ops.wm.read_factory_settings(use_empty=True)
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
    for c, poly, tilt, lift in cells(seed):
        me = bpy.data.meshes.new("face"); bm = bmesh.new()
        inset = c + (poly - c) * (1.0 - GAP / max(0.2, np.linalg.norm(poly - c, axis=1).min()))
        top = [bm.verts.new((x - c[0], y - c[1], 0.0)) for x, y in inset]
        f = bm.faces.new(top)
        r = bmesh.ops.extrude_face_region(bm, geom=[f])
        bmesh.ops.translate(bm, vec=(0, 0, -0.6), verts=[v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new("face", me); sc.collection.objects.link(ob)
        ob.data.materials.append(mat)
        bev = ob.modifiers.new("edge", "BEVEL"); bev.width = 0.022; bev.segments = 4; bev.limit_method = "ANGLE"
        ob.location = (c[0], c[1], 0.02 * lift * disagree)
        ob.rotation_euler = (MAX_TILT * 0.5 * tilt[0] * disagree, MAX_TILT * 0.5 * tilt[1] * disagree, 0.0)
        for p in me.polygons:
            p.use_smooth = False
    # camera
    cam = bpy.data.cameras.new("cam"); cam.lens = CAM_LENS; cam.sensor_width = 36.0
    co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
    co.location = CAM_POS
    aim = Vector((0.0, 0.25, 0.0))
    co.rotation_euler = (aim - CAM_POS).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    # where the reflection should appear: a card facing the camera, behind the glass; the real lock-up
    # is that card mirrored in the plane of the glass, which puts it above the slab and out of frame
    d = (aim - CAM_POS).normalized()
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
    lm = bpy.data.materials.new("copper-sign"); lm.use_nodes = True; n = lm.node_tree
    for node in list(n.nodes):
        n.nodes.remove(node)
    out = n.nodes.new("ShaderNodeOutputMaterial"); mix = n.nodes.new("ShaderNodeMixShader"); tr = n.nodes.new("ShaderNodeBsdfTransparent")
    em = n.nodes.new("ShaderNodeEmission"); it = n.nodes.new("ShaderNodeTexImage"); it.image = img; it.extension = "CLIP"
    bw = n.nodes.new("ShaderNodeRGBToBW"); mul = n.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = SIGN
    em.inputs["Color"].default_value = lin(COPPER)
    n.links.new(it.outputs["Color"], bw.inputs["Color"]); n.links.new(bw.outputs["Val"], mul.inputs[0]); n.links.new(mul.outputs[0], em.inputs["Strength"])
    n.links.new(it.outputs["Alpha"], mix.inputs["Fac"]); n.links.new(tr.outputs[0], mix.inputs[1]); n.links.new(em.outputs[0], mix.inputs[2])
    n.links.new(mix.outputs[0], out.inputs["Surface"])
    me.materials.append(lm)
    # the one light: a long soft strip, low and to the left, that the fracture edges catch
    ld = bpy.data.lights.new("key", "AREA"); ld.shape = "RECTANGLE"; ld.size = 9.0; ld.size_y = 0.5; ld.energy = 900.0
    ld.color = lin(COPPER_HI)[:3]
    lt = bpy.data.objects.new("key", ld); sc.collection.objects.link(lt)
    lt.location = (light_x, 5.5, 0.9); lt.rotation_euler = (Vector((0, 0.5, 0)) - Vector(lt.location)).to_track_quat("-Z", "Y").to_euler()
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


def at(f):
    """(disagree, light x) at frame f of the test, from timeline.py, on named curves only."""
    sys.path.insert(0, HERE)
    import ease as E, timeline as T
    k = T.TEST["keys"]
    if f >= T.TEST["catch"]:
        d = E.ring("agree", (f - T.TEST["catch"]) / T.FPS, 0.0, T.TEST["overshoot"])
    else:
        d = k[0][1]
        for (fa, va, _), (fb, vb, curve) in zip(k, k[1:]):
            if fa <= f <= fb:
                d = va + (vb - va) * E.seg(f, fa, fb, curve)
    return d, float(np.interp(f, [q[0] for q in T.TEST["light"]], [q[1] for q in T.TEST["light"]]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--disagree", type=float, default=0.0)
    ap.add_argument("--frames", default="")
    ap.add_argument("--scale", type=int, default=100); ap.add_argument("--samples", type=int, default=96); ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    if a.frames:
        # a run of frames into a folder; frames already there are kept, so a stopped render resumes
        first, last = [int(v) for v in a.frames.split("-")]; os.makedirs(a.out, exist_ok=True)
        for f in range(first, last + 1):
            path = os.path.join(a.out, "f%04d.png" % f)
            if os.path.exists(path):
                continue
            d, lx = at(f)
            sc, co, lo = build(d, a.seed, lx); setup(sc, a)
            sc.render.filepath = os.path.abspath(path); bpy.ops.render.render(write_still=True)
            print("frame %d disagree %.4f" % (f, d), flush=True)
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
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6; sc.cycles.seed = a.seed
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, a.scale
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_depth = "16"
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"
    sc.render.threads_mode = "AUTO"


if __name__ == "__main__":
    main()

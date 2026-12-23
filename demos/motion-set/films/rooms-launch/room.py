"""The lit room behind the Daily Brief door, in Blender (Cycles), rendered scene-linear.

World: the interface is a wall in the plane y = 0, one CSS pixel = 4 mm, the stage centre at the
origin. The camera starts 6.827 m back with a 32 mm lens, so the wall fills the frame exactly and a
flat interface is, to the pixel, what the lens sees. The door is the Daily Brief tile cut out of
that wall; the room is behind it. The wall's front face is a holdout: the page itself draws the wall
(crisp at every scale) and this render supplies only what is seen through and around the opening.

Light: one warm table lamp (a real bulb inside a linen shade), a brass picture light over the wall
panel, and the panel's own glow. No world light. Every surface that catches the lamp has a
roughness map; nothing has a single roughness value.

Used as a module by scene.py (build(), set_state(), render())."""
import math, os
import numpy as np
import bpy
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.dirname(os.path.dirname(HERE)), "out", "cache", "polyhaven")
import sys
sys.path.insert(0, HERE)
from layout import PX, LENS, SENSOR, CAM_D0, px_to_world      # noqa: E402
WALL_T = 0.16                      # wall thickness (the jamb you see)
DOOR_T = 0.045
PANEL_SPILL_W = 110.0               # the wall panel's light into the room
LAMP_W = 170.0                      # the standing light
LAMP_BAR_GLOW = 5.0                # how bright the bar itself looks
FLOOR_DROP = 0.0                   # the floor is level with the bottom of the door


# ---------------------------------------------------------------- helpers
def mesh(name, verts, faces, mat=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        me.materials.append(mat)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return ob


def box(name, lo, hi, mat=None, bevel=0.0):
    x0, y0, z0 = lo; x1, y1, z1 = hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    ob = mesh(name, v, f, mat)
    if bevel > 0:
        m = ob.modifiers.new("bevel", "BEVEL"); m.width = bevel; m.segments = 3; m.limit_method = "ANGLE"
        for p in ob.data.polygons:
            p.use_smooth = True
    return ob


def quad(name, pts, mat=None):
    return mesh(name, pts, [(0, 1, 2, 3)], mat)


def lathe(name, profile, segs=64, mat=None):
    """profile: (radius, z) pairs; revolved about z."""
    verts, faces = [], []
    n = len(profile)
    for s in range(segs):
        a = 2 * math.pi * s / segs
        for r, z in profile:
            verts.append((r * math.cos(a), r * math.sin(a), z))
    for s in range(segs):
        s2 = (s + 1) % segs
        for i in range(n - 1):
            faces.append((s * n + i, s2 * n + i, s2 * n + i + 1, s * n + i + 1))
    return mesh(name, verts, faces, mat, smooth=True)


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return m, nt


def N(nt, kind, **props):
    n = nt.nodes.new(kind)
    for k, v in props.items():
        setattr(n, k, v)
    return n


def tex(nt, path, colorspace="sRGB", extension="REPEAT", interp="Cubic", box=False):
    n = N(nt, "ShaderNodeTexImage")
    if box:
        n.projection = "BOX"; n.projection_blend = 0.15
    n.image = bpy.data.images.load(path, check_existing=True)
    n.image.colorspace_settings.name = colorspace
    n.extension = extension
    n.interpolation = interp
    return n


def mapped(nt, scale=(1, 1, 1), rot=0.0, coord="UV", loc=(0, 0, 0)):
    tc = N(nt, "ShaderNodeTexCoord")
    mp = N(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = scale
    mp.inputs["Rotation"].default_value = (0, 0, rot)
    mp.inputs["Location"].default_value = loc
    nt.links.new(tc.outputs[coord], mp.inputs["Vector"])
    return mp


def out(nt, bsdf):
    o = N(nt, "ShaderNodeOutputMaterial")
    nt.links.new(bsdf.outputs[0], o.inputs["Surface"])
    return o


def pbr(name, tid, scale, tint=None, gain=1.0, rough_mul=1.0, rough_add=0.0, normal=1.0, coord="Object", rot=0.0, sat=1.0, box=True):
    """A scanned Poly Haven material: colour, roughness map and normal map. tint multiplies the colour."""
    m, nt = new_mat(name)
    d = os.path.join(CACHE, "textures", tid)
    mp = mapped(nt, (scale, scale, scale), rot, coord)
    col = tex(nt, os.path.join(d, "Diffuse.jpg"), box=box); nt.links.new(mp.outputs[0], col.inputs["Vector"])
    rgh = tex(nt, os.path.join(d, "Rough.jpg"), "Non-Color", box=box); nt.links.new(mp.outputs[0], rgh.inputs["Vector"])
    nor = tex(nt, os.path.join(d, "nor_gl.jpg"), "Non-Color", box=box); nt.links.new(mp.outputs[0], nor.inputs["Vector"])
    b = N(nt, "ShaderNodeBsdfPrincipled")
    hsv = N(nt, "ShaderNodeHueSaturation"); hsv.inputs["Saturation"].default_value = sat; hsv.inputs["Value"].default_value = gain
    nt.links.new(col.outputs[0], hsv.inputs["Color"])
    src = hsv.outputs[0]
    if tint is not None:
        mx = N(nt, "ShaderNodeMixRGB", blend_type="MULTIPLY"); mx.inputs[0].default_value = 1.0
        mx.inputs[2].default_value = (*tint, 1)
        nt.links.new(src, mx.inputs[1]); src = mx.outputs[0]
    nt.links.new(src, b.inputs["Base Color"])
    ma = N(nt, "ShaderNodeMath", operation="MULTIPLY_ADD"); ma.inputs[1].default_value = rough_mul; ma.inputs[2].default_value = rough_add
    ma.use_clamp = True
    nt.links.new(rgh.outputs[0], ma.inputs[0]); nt.links.new(ma.outputs[0], b.inputs["Roughness"])
    nm = N(nt, "ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = normal
    nt.links.new(nor.outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], b.inputs["Normal"])
    out(nt, b)
    return m


def noise_rough(nt, b, base, spread, scale=40.0, streak=1.0, seed=0.0):
    """Roughness that varies: fine noise plus soft smudges, so highlights break up like a real surface."""
    tc = N(nt, "ShaderNodeTexCoord")
    mp = N(nt, "ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale, scale * streak, scale)
    mp.inputs["Location"].default_value = (seed, seed * 0.7, 0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    n1 = N(nt, "ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 1.0; n1.inputs["Detail"].default_value = 8.0
    n2 = N(nt, "ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 0.07; n2.inputs["Detail"].default_value = 3.0
    nt.links.new(mp.outputs[0], n1.inputs["Vector"]); nt.links.new(mp.outputs[0], n2.inputs["Vector"])
    a = N(nt, "ShaderNodeMath", operation="ADD"); nt.links.new(n1.outputs[0], a.inputs[0]); nt.links.new(n2.outputs[0], a.inputs[1])
    r = N(nt, "ShaderNodeMapRange"); r.inputs["From Min"].default_value = 0.6; r.inputs["From Max"].default_value = 1.4
    r.inputs["To Min"].default_value = base - spread; r.inputs["To Max"].default_value = base + spread
    nt.links.new(a.outputs[0], r.inputs["Value"]); nt.links.new(r.outputs[0], b.inputs["Roughness"])
    bump = N(nt, "ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.02; bump.inputs["Distance"].default_value = 0.002
    nt.links.new(n1.outputs[0], bump.inputs["Height"]); nt.links.new(bump.outputs[0], b.inputs["Normal"])


def brass(name="brass", seed=0.0):
    m, nt = new_mat(name)
    b = N(nt, "ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (0.78, 0.52, 0.22, 1)
    b.inputs["Metallic"].default_value = 1.0
    noise_rough(nt, b, 0.30, 0.14, scale=90.0, streak=14.0, seed=seed)
    out(nt, b)
    return m


def lacquer(name, color, base=0.34, spread=0.12, seed=0.0):
    m, nt = new_mat(name)
    b = N(nt, "ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*color, 1)
    noise_rough(nt, b, base, spread, scale=30.0, seed=seed)
    b.inputs["Coat Weight"].default_value = 0.25
    b.inputs["Coat Roughness"].default_value = 0.2
    out(nt, b)
    return m


def screen(name, image_path, strength=1.0, gloss=True, base=0.0):
    """An interface surface: the captured page as emission behind a sheet of glass that takes the room's light."""
    m, nt = new_mat(name)
    mp = mapped(nt)
    t = tex(nt, image_path, "sRGB", "EXTEND"); nt.links.new(mp.outputs[0], t.inputs["Vector"])
    b = N(nt, "ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (base, base, base, 1)
    nt.links.new(t.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = strength
    if gloss:
        noise_rough(nt, b, 0.16, 0.07, scale=6.0, seed=3.0)
        b.inputs["Specular IOR Level"].default_value = 0.5
    else:
        b.inputs["Roughness"].default_value = 0.6
    out(nt, b)
    m["screen_tex"] = t.name
    return m


def emit(name, color, strength):
    m, nt = new_mat(name)
    e = N(nt, "ShaderNodeEmission"); e.inputs["Color"].default_value = (*color, 1); e.inputs["Strength"].default_value = strength
    out(nt, e)
    return m


def holdout(name="holdout"):
    m, nt = new_mat(name)
    out(nt, N(nt, "ShaderNodeHoldout"))
    return m


def import_model(aid, loc, rot_z=0.0, scale=1.0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(CACHE, "models", aid, aid + ".gltf"))
    new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(aid + "_root", None)
    bpy.context.scene.collection.objects.link(root)
    for o in new:
        if o.parent is None:
            o.parent = root
    root.location = loc; root.rotation_euler = (0, 0, rot_z); root.scale = (scale,) * 3
    return root, new


# ---------------------------------------------------------------- the scene
def build(door_rect, door_png, panel_png, quality="preview", res=(1920, 1080), samples=None):
    """door_rect: the tile's rect in CSS px. door_png / panel_png: captured interface images."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    final = quality == "final"
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.device = "CPU"
    cy.samples = samples or (256 if final else 48)
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.012 if final else 0.05
    cy.adaptive_min_samples = 48 if final else 16
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    cy.max_bounces = 8; cy.diffuse_bounces = 4; cy.glossy_bounces = 3; cy.transmission_bounces = 2
    cy.caustics_reflective = False; cy.caustics_refractive = False
    cy.sample_clamp_indirect = 6.0
    cy.pixel_filter_type = "BLACKMAN_HARRIS"; cy.filter_width = float(os.environ.get("ROOMS_FILTER", "1.5"))
    cy.seed = 7
    sc.render.threads_mode = "AUTO"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.use_motion_blur = False
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "16"
    sc.render.image_settings.exr_codec = "ZIP"
    sc.view_settings.view_transform = "Standard"
    sc.display_settings.display_device = "sRGB"
    sc.render.use_persistent_data = True
    w = bpy.data.worlds.new("w"); w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
    sc.world = w

    x0, z1 = px_to_world(door_rect["x"], door_rect["y"])
    x1, z0 = px_to_world(door_rect["x"] + door_rect["w"], door_rect["y"] + door_rect["h"])
    dw, dh = x1 - x0, z1 - z0
    cx = 0.5 * (x0 + x1)
    floor = z0 - FLOOR_DROP
    # the room: wider than the door, on the door's centre line
    RX0, RX1 = cx - 2.75, cx + 2.75
    RY0, RY1 = WALL_T, 6.2
    CEIL = floor + 3.2

    m_hold = holdout()
    # wall front with the door-shaped hole (a holdout: the page draws the wall)
    B = 60.0
    verts = [(-B, 0, -B), (B, 0, -B), (B, 0, B), (-B, 0, B), (x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)]
    faces = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    wall = mesh("wall_front", verts, faces, m_hold)
    wall.visible_shadow = False; wall.visible_diffuse = False; wall.visible_glossy = False

    # the jamb: what the wall is made of, seen in the thickness of the opening
    m_jamb = lacquer("jamb", (0.030, 0.033, 0.036), base=0.36, spread=0.13, seed=1.0)
    quad("jamb_l", [(x0, 0, z0), (x0, WALL_T, z0), (x0, WALL_T, z1), (x0, 0, z1)], m_jamb)
    quad("jamb_r", [(x1, 0, z0), (x1, 0, z1), (x1, WALL_T, z1), (x1, WALL_T, z0)], m_jamb)
    quad("jamb_t", [(x0, 0, z1), (x0, WALL_T, z1), (x1, WALL_T, z1), (x1, 0, z1)], m_jamb)
    m_steel = lacquer("steel", (0.045, 0.047, 0.05), base=0.30, spread=0.10, seed=3.0)
    m_steel.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1.0
    quad("threshold", [(x0, 0, z0), (x1, 0, z0), (x1, WALL_T, z0), (x0, WALL_T, z0)], m_steel)

    # room shell: a reading room of now. Dark mineral plaster, oak floor; colour comes from light and material.
    m_wall = pbr("plaster", "painted_plaster_wall", 0.55, tint=(0.105, 0.105, 0.11), gain=1.2, rough_mul=0.9, rough_add=0.05, normal=0.9, sat=0.0)
    m_floor = pbr("parquet", "herringbone_parquet", 0.62, gain=0.7, rough_mul=0.6, rough_add=0.02, normal=0.7, sat=0.75)
    m_ceil = pbr("ceiling", "painted_plaster_wall", 0.5, tint=(0.08, 0.08, 0.083), gain=0.9, normal=0.5, sat=0.0)
    quad("floor", [(RX0, 0.0, floor), (RX1, 0.0, floor), (RX1, RY1, floor), (RX0, RY1, floor)], m_floor)
    quad("ceil", [(RX0, RY0, CEIL), (RX0, RY1, CEIL), (RX1, RY1, CEIL), (RX1, RY0, CEIL)], m_ceil)
    quad("back", [(RX0, RY1, floor), (RX1, RY1, floor), (RX1, RY1, CEIL), (RX0, RY1, CEIL)], m_wall)
    quad("left", [(RX0, RY0, floor), (RX0, RY1, floor), (RX0, RY1, CEIL), (RX0, RY0, CEIL)], m_wall)
    quad("right", [(RX1, RY0, floor), (RX1, RY0, CEIL), (RX1, RY1, CEIL), (RX1, RY1, floor)], m_wall)
    # the room side of the interface wall, with the same opening
    v2 = [(RX0, RY0, floor), (RX1, RY0, floor), (RX1, RY0, CEIL), (RX0, RY0, CEIL), (x0, RY0, z0), (x1, RY0, z0), (x1, RY0, z1), (x0, RY0, z1)]
    mesh("front_inside", v2, [(0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], m_wall)
    # the interface grid, built: fine panel joints on the page's own column pitch (144 px = 0.576 m) and a low skirting
    TB = []
    TB.append(((RX0, RY1 - 0.012, floor), (RX1, RY1, floor + 0.06)))
    TB.append(((RX0, RY0, floor), (RX0 + 0.012, RY1, floor + 0.06)))
    TB.append(((RX1 - 0.012, RY0, floor), (RX1, RY1, floor + 0.06)))
    m_bat = pbr("batten", "painted_plaster_wall", 0.55, tint=(0.07, 0.07, 0.074), gain=1.0, rough_mul=0.7, rough_add=0.0, normal=0.5, sat=0.0)
    PITCH = 144 * PX
    k0 = int(math.ceil((RX0 - cx) / PITCH)); k1 = int(math.floor((RX1 - cx) / PITCH))
    for k in range(k0, k1 + 1):
        xb = cx + (k + 0.5) * PITCH
        if RX0 + 0.05 < xb < RX1 - 0.05:
            TB.append(((xb - 0.003, RY1 - 0.004, floor + 0.06), (xb + 0.003, RY1, CEIL)))
    ny = int((RY1 - RY0) / PITCH)
    for k in range(1, ny + 1):
        yb = RY1 - k * PITCH
        if yb > RY0 + 0.1:
            TB.append(((RX0, yb - 0.003, floor + 0.06), (RX0 + 0.004, yb + 0.003, CEIL)))
            TB.append(((RX1 - 0.004, yb - 0.003, floor + 0.06), (RX1, yb + 0.003, CEIL)))
    tv, tf = [], []
    for lo, hi in TB:
        a0, b0, c0 = lo; a1, b1, c1 = hi; o = len(tv)
        tv += [(a0, b0, c0), (a1, b0, c0), (a1, b1, c0), (a0, b1, c0), (a0, b0, c1), (a1, b0, c1), (a1, b1, c1), (a0, b1, c1)]
        tf += [tuple(o + i for i in f) for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]]
    trim = mesh("trim", tv, tf, m_bat)

    # the door: the tile itself, 45 mm thick, hinged on its left edge at the back face
    m_face = screen("door_face", door_png, strength=1.0)
    m_wood = pbr("door_wood", "oak_veneer_01", 1.6, tint=(0.36, 0.22, 0.13), gain=0.9, rough_mul=0.8, rough_add=0.05, normal=0.6, rot=math.pi / 2)
    pivot = bpy.data.objects.new("door_pivot", None); sc.collection.objects.link(pivot)
    pivot.location = (x0, DOOR_T, 0)
    g = 0.0015
    body = box("door_body", (g, -DOOR_T + 0.0006, z0 + g), (dw - g, 0, z1 - g), m_wood, 0.0025)
    body.parent = pivot
    facev = [(g, -DOOR_T, z0 + g), (dw - g, -DOOR_T, z0 + g), (dw - g, -DOOR_T, z1 - g), (g, -DOOR_T, z1 - g)]
    face = mesh("door_face", facev, [(0, 1, 2, 3)], m_face)
    uv = face.data.uv_layers.new(name="UVMap")
    for li, co in zip(range(4), [(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[li].uv = co
    face.parent = pivot
    # two steel hinge knuckles
    for k, zc in enumerate((z0 + 0.14 + 0.07, z1 - 0.14 - 0.07)):
        h = lathe("hinge%d" % k, [(0.0, -0.07), (0.011, -0.07), (0.011, 0.07), (0.0, 0.07)], 24, m_steel)
        h.location = (x0 + 0.004, DOOR_T + 0.004, zc)

    # the wall panel: the brief, a large lit sheet in a thin dark steel frame. It is the subject of the room.
    PW, PH = 2.72, 1.70
    pz0 = floor + 0.87
    m_panel = screen("panel", panel_png, strength=1.0, gloss=True, base=0.0)
    pv = [(cx - PW / 2, RY1 - 0.045, pz0), (cx + PW / 2, RY1 - 0.045, pz0), (cx + PW / 2, RY1 - 0.045, pz0 + PH), (cx - PW / 2, RY1 - 0.045, pz0 + PH)]
    pan = mesh("panel", pv, [(0, 1, 2, 3)], m_panel)
    uvp = pan.data.uv_layers.new(name="UVMap")
    for li, co in zip(range(4), [(0, 0), (1, 0), (1, 1), (0, 1)]):
        uvp.data[li].uv = co
    fr = 0.008
    box("frame_b", (cx - PW / 2 - fr, RY1 - 0.055, pz0 - fr), (cx + PW / 2 + fr, RY1, pz0), m_steel, 0.0015)
    box("frame_t", (cx - PW / 2 - fr, RY1 - 0.055, pz0 + PH), (cx + PW / 2 + fr, RY1, pz0 + PH + fr), m_steel, 0.0015)
    box("frame_l", (cx - PW / 2 - fr, RY1 - 0.055, pz0), (cx - PW / 2, RY1, pz0 + PH), m_steel, 0.0015)
    box("frame_r", (cx + PW / 2, RY1 - 0.055, pz0), (cx + PW / 2 + fr, RY1, pz0 + PH), m_steel, 0.0015)
    # the panel's own cool light falling into the room (the screen is emissive but small in the bake; this carries its spill)
    sp = bpy.data.lights.new("panel_spill", "AREA"); sp.shape = "RECTANGLE"; sp.size = PW * 0.9; sp.size_y = PH * 0.9
    sp.energy = PANEL_SPILL_W; sp.color = (0.78, 0.86, 1.0); sp.spread = math.radians(150)
    spo = bpy.data.objects.new("panel_spill", sp); sc.collection.objects.link(spo)
    spo.location = (cx, RY1 - 0.07, pz0 + PH / 2); spo.rotation_euler = (-math.pi / 2, 0, 0)
    spo.visible_camera = False; spo.visible_glossy = False

    # furniture of our own: a long low oak sideboard on a recessed plinth, with a shadow gap under its top
    m_oak = pbr("oak", "oak_veneer_01", 1.3, tint=(0.34, 0.22, 0.14), gain=0.85, rough_mul=0.85, rough_add=0.04, normal=0.6)
    SBW, SBD, SBH = 2.88, 0.44, 0.46
    sy0 = RY1 - 0.02 - SBD
    box("sideboard_plinth", (cx - SBW / 2 + 0.06, sy0 + 0.05, floor), (cx + SBW / 2 - 0.06, RY1 - 0.04, floor + 0.07), m_steel, 0.002)
    box("sideboard_body", (cx - SBW / 2, sy0, floor + 0.07), (cx + SBW / 2, RY1 - 0.02, floor + SBH - 0.03), m_oak, 0.003)
    box("sideboard_top", (cx - SBW / 2 - 0.01, sy0 - 0.012, floor + SBH - 0.018), (cx + SBW / 2 + 0.01, RY1 - 0.02, floor + SBH), m_oak, 0.003)
    for k in range(1, 5):                     # door lines on the page's pitch
        xd = cx - SBW / 2 + k * (SBW / 5)
        box("sideboard_gap%d" % k, (xd - 0.002, sy0 - 0.001, floor + 0.08), (xd + 0.002, sy0 + 0.004, floor + SBH - 0.035), m_steel)
    cab_top = floor + SBH
    import_model("ceramic_vase_03", (cx - 1.08, RY1 - 0.26, cab_top), 0.4)
    import_model("office_notepads", (cx + 0.92, RY1 - 0.27, cab_top), math.radians(-6), 0.55)
    import_model("potted_plant_02", (cx - 2.02, RY1 - 0.55, floor), 1.1, 1.0)
    # no rug: the oak floor carries the lamp's pool and the panel's reflection to the threshold

    # the one warm source: a slim standing light of our own, a lit vertical bar on a steel foot, right of the panel
    lx, ly = cx + 1.86, RY1 - 0.22
    box("lamp_foot", (lx - 0.09, ly - 0.09, floor), (lx + 0.09, ly + 0.09, floor + 0.012), m_steel, 0.002)
    box("lamp_stem", (lx - 0.012, ly + 0.004, floor + 0.012), (lx + 0.012, ly + 0.024, floor + 1.92), m_steel, 0.002)
    m_bar, nt = new_mat("lamp_bar")
    tc = N(nt, "ShaderNodeTexCoord"); sep = N(nt, "ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    d = N(nt, "ShaderNodeMath", operation="SUBTRACT"); d.inputs[1].default_value = 0.5; nt.links.new(sep.outputs["Z"], d.inputs[0])
    ab = N(nt, "ShaderNodeMath", operation="ABSOLUTE"); nt.links.new(d.outputs[0], ab.inputs[0])
    fall = N(nt, "ShaderNodeMapRange"); fall.inputs["From Min"].default_value = 0.25; fall.inputs["From Max"].default_value = 0.5
    fall.inputs["To Min"].default_value = 1.0; fall.inputs["To Max"].default_value = 0.25
    nt.links.new(ab.outputs[0], fall.inputs["Value"])
    es = N(nt, "ShaderNodeMath", operation="MULTIPLY"); es.inputs[1].default_value = LAMP_BAR_GLOW; nt.links.new(fall.outputs[0], es.inputs[0])
    e = N(nt, "ShaderNodeEmission"); e.inputs["Color"].default_value = (1.0, 0.62, 0.34, 1); nt.links.new(es.outputs[0], e.inputs["Strength"])
    out(nt, e)
    bar = box("lamp_bar", (lx - 0.010, ly - 0.004, floor + 0.42), (lx + 0.010, ly + 0.004, floor + 1.88), m_bar)
    bar.visible_diffuse = False; bar.visible_glossy = True
    lb = bpy.data.lights.new("lamp_light", "AREA"); lb.shape = "RECTANGLE"; lb.size = 0.02; lb.size_y = 1.46
    lb.energy = LAMP_W; lb.color = (1.0, 0.62, 0.34); lb.spread = math.radians(170)
    lbo = bpy.data.objects.new("lamp_light", lb); sc.collection.objects.link(lbo)
    lbo.location = (lx, ly - 0.012, floor + 1.15); lbo.rotation_euler = (math.pi / 2, 0, 0)
    lbo.visible_camera = False

    # camera
    cam = bpy.data.cameras.new("cam"); cam.lens = LENS; cam.sensor_width = SENSOR; cam.sensor_fit = "HORIZONTAL"
    cam.clip_start = 0.02; cam.clip_end = 100
    co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
    co.rotation_euler = (math.pi / 2, 0, 0)
    co.location = (0, -CAM_D0, 0)
    pc = [Vector(v) for v in pv]
    return dict(scene=sc, cam=co, pivot=pivot, door_mat=m_face, panel_mat=m_panel, door_parts=(body, face), door_c=(dw / 2, 0.5 * (z0 + z1)),
                panel_corners=[(v.x, v.y, v.z) for v in pc], info=dict(cx=cx, floor=floor, x0=x0, x1=x1, z0=z0, z1=z1, RY1=RY1))


# ---------------------------------------------------------------- baked light
# The room does not move, so its diffuse light is path traced once into lightmaps (many samples, no
# per-frame noise, nothing for a denoiser to smear) and each frame then only traces what depends on
# the view: reflections, the door, the brass. Lightmap sizes are for final quality; preview divides them.
LM_SIZE = {"floor": 2048, "back": 2048, "left": 1024, "right": 1024, "ceil": 512, "front_inside": 512, "trim": 2048, "rug": 512}
LM_DEFAULT = 512
NO_BAKE = ("wall_front", "door_", "jamb_", "threshold", "hinge", "panel", "frame_", "lamp_", "sideboard_gap", "sideboard_plinth")


# surfaces whose reflections matter keep a live glossy layer; the rest are matte and show baked light only
GLOSSY = ("floor", "sideboard_body", "sideboard_top", "ceramic_vase")


def _clean_lightmap(img):
    """Remove single-texel speckle and the last of the sampling noise from a baked lightmap.
    Light on a matte surface is smooth except at shadow edges, so a speckle test against the local
    median followed by a slight masked blur is safe. Empty texels never bleed in."""
    from scipy import ndimage
    w, h = img.size
    a = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    mask = (a[..., 3] > 0.5).astype(np.float32)
    rgb = a[..., :3]
    lum = rgb.mean(axis=2)
    filled = np.where(mask > 0, lum, np.nan)
    med = ndimage.generic_filter(filled, np.nanmedian, size=3, mode="nearest") if (w * h <= 128 * 128) else None
    if med is None:
        # fast path: median of valid texels approximated by median over a fill of the local masked mean
        s1 = ndimage.uniform_filter(lum * mask, 5, mode="nearest"); s0 = ndimage.uniform_filter(mask, 5, mode="nearest")
        fill = np.where(mask > 0, lum, s1 / np.maximum(s0, 1e-6))
        med = ndimage.median_filter(fill, size=3, mode="nearest")
    med = np.nan_to_num(med)
    hot = (lum > 1.5 * med + 0.004) & (mask > 0)
    scale = np.where(hot, med / np.maximum(lum, 1e-6), 1.0)
    rgb = rgb * scale[..., None]
    num = np.stack([ndimage.gaussian_filter(rgb[..., c] * mask, 0.85, mode="nearest") for c in range(3)], axis=2)
    den = ndimage.gaussian_filter(mask, 0.85, mode="nearest")
    rgb = np.where(mask[..., None] > 0, num / np.maximum(den, 1e-6)[..., None], rgb)
    # push colour outward into empty texels so filtering at island edges never reads black
    for _ in range(6):
        num = np.stack([ndimage.uniform_filter(rgb[..., c] * mask, 3, mode="nearest") for c in range(3)], axis=2)
        den = ndimage.uniform_filter(mask, 3, mode="nearest")
        grow = (mask < 0.5) & (den > 1e-6)
        rgb = np.where(grow[..., None], num / np.maximum(den, 1e-6)[..., None], rgb)
        mask = np.where(grow, 1.0, mask)
    a[..., :3] = rgb; a[..., 3] = 1.0
    img.pixels.foreach_set(a.ravel())


def _bakeable(ob):
    return ob.type == "MESH" and not any(ob.name.startswith(k) for k in NO_BAKE)


def _lm_size(ob, div):
    n = LM_DEFAULT
    for k, v in LM_SIZE.items():
        if ob.name.startswith(k):
            n = v
    if ob.name.startswith("sideboard_"):
        n = 1024
    return max(64, n // div)


def bake(S, cache, quality="preview", door_deg=96.0, force=False):
    """Bakes diffuse light (direct and indirect, without surface colour) for every static object,
    then rewires its material to show that light times its own colour map, keeping the glossy layer live."""
    sc = S["scene"]; final = quality == "final"
    div = 2 if final else 4        # full-size maps cost hours on a small machine and the cleaning pass hides the gain
    os.makedirs(cache, exist_ok=True)
    set_state(S, (0, -CAM_D0, 0), door_deg)
    keep = (sc.cycles.samples, sc.cycles.use_adaptive_sampling, sc.cycles.diffuse_bounces, sc.cycles.max_bounces)
    sc.cycles.samples = 160 if final else 96
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.diffuse_bounces = 5; sc.cycles.max_bounces = 8
    sc.cycles.sample_clamp_indirect = 3.0; sc.cycles.blur_glossy = 1.0
    sc.render.bake.margin = 0
    sc.render.bake.use_clear = True
    sc.render.bake.target = "IMAGE_TEXTURES"
    obs = [o for o in sc.objects if _bakeable(o)]
    vl = bpy.context.view_layer
    todo = []
    for ob in obs:
        # one material per object, one lightmap UV layer
        for i, m in enumerate(ob.data.materials):
            if m is not None and m.users > 1:
                ob.data.materials[i] = m.copy()
        me = ob.data
        if "LM" not in me.uv_layers:
            src = me.uv_layers.active
            lm = me.uv_layers.new(name="LM")
            if src is not None:
                src.active_render = True
            me.uv_layers.active = lm
            for o in vl.objects:
                o.select_set(False)
            ob.select_set(True); vl.objects.active = ob
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
            bpy.ops.object.mode_set(mode="OBJECT")
        me.uv_layers.active = me.uv_layers["LM"]
        n = _lm_size(ob, div)
        path = os.path.join(cache, "%s_%d.exr" % (ob.name.replace(".", "_"), n))
        todo.append((ob, n, path))
    for ob, n, path in todo:
        if os.path.exists(path) and not force:
            img = bpy.data.images.load(path, check_existing=True)
        else:
            img = bpy.data.images.new("LM_" + ob.name, n, n, alpha=True, float_buffer=True)
            img.generated_color = (0, 0, 0, 0)
            img.colorspace_settings.name = "Non-Color"
            nodes = []
            for m in ob.data.materials:
                if m is None:
                    continue
                t = N(m.node_tree, "ShaderNodeTexImage"); t.image = img; t.name = "LM_BAKE"
                m.node_tree.nodes.active = t; nodes.append((m, t))
            for o in vl.objects:
                o.select_set(False)
            ob.select_set(True); vl.objects.active = ob
            bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, margin=0, use_clear=True)
            _clean_lightmap(img)
            img.filepath_raw = path; img.file_format = "OPEN_EXR"; img.save()
            for m, t in nodes:
                m.node_tree.nodes.remove(t)
            print("baked", ob.name, n, flush=True)
        img.colorspace_settings.name = "Non-Color"
        for m in ob.data.materials:
            if m is not None:
                _use_lightmap(m, img, matte=not any(ob.name.startswith(k) for k in GLOSSY))
    (sc.cycles.samples, sc.cycles.use_adaptive_sampling, sc.cycles.diffuse_bounces, sc.cycles.max_bounces) = keep
    # per-frame work is now only what depends on the view
    sc.cycles.diffuse_bounces = 1; sc.cycles.glossy_bounces = 2; sc.cycles.max_bounces = 3
    sc.cycles.sample_clamp_indirect = 6.0
    S["baked"] = True


def _use_lightmap(m, img, matte=False):
    nt = m.node_tree
    b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None or m.get("lm_done"):
        return
    uvn = N(nt, "ShaderNodeUVMap"); uvn.uv_map = "LM"
    lt = N(nt, "ShaderNodeTexImage"); lt.image = img; lt.interpolation = "Cubic"; lt.extension = "EXTEND"
    nt.links.new(uvn.outputs[0], lt.inputs["Vector"])
    mul = N(nt, "ShaderNodeMixRGB", blend_type="MULTIPLY"); mul.inputs[0].default_value = 1.0
    bc = b.inputs["Base Color"]
    if bc.is_linked:
        src = bc.links[0].from_socket
        nt.links.new(src, mul.inputs[1])
        nt.links.remove(bc.links[0])
    else:
        mul.inputs[1].default_value = bc.default_value[:]
    nt.links.new(lt.outputs[0], mul.inputs[2])
    bc.default_value = (0, 0, 0, 1)
    for nm in ("Subsurface Weight", "Sheen Weight", "Transmission Weight"):
        if nm in b.inputs and not b.inputs[nm].is_linked:
            b.inputs[nm].default_value = 0.0
    em = b.inputs["Emission Color"]
    if em.is_linked:
        nt.links.remove(em.links[0])
    nt.links.new(mul.outputs[0], em)
    b.inputs["Emission Strength"].default_value = 1.0
    try:
        m.cycles.emission_sampling = "NONE"
    except Exception:
        pass
    if matte:
        # baked light only: the ray ends here, so there is nothing to sample and nothing to flicker
        e = N(nt, "ShaderNodeEmission")
        nt.links.new(mul.outputs[0], e.inputs["Color"])
        o = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        al = b.inputs["Alpha"]
        if al.is_linked:
            tr = N(nt, "ShaderNodeBsdfTransparent"); mx = N(nt, "ShaderNodeMixShader")
            nt.links.new(al.links[0].from_socket, mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(e.outputs[0], mx.inputs[2])
            nt.links.new(mx.outputs[0], o.inputs["Surface"])
        else:
            nt.links.new(e.outputs[0], o.inputs["Surface"])
    m["lm_done"] = True


def face_gain(door_deg):
    """A lit screen seen off its axis: full strength square on, a little under half at the door's rest angle."""
    return 1.0 - 0.55 * min(1.0, max(0.0, door_deg / 96.0)) ** 1.4


def _apply(S, cam, door_deg, door_scale):
    S["cam"].location = cam
    S["pivot"].rotation_euler = (0, 0, math.radians(door_deg))
    cxl, czl = S["door_c"]
    for ob in S["door_parts"]:
        ob.scale = (door_scale, 1.0, door_scale)
        ob.location = (cxl * (1 - door_scale), 0.0, czl * (1 - door_scale))


def set_state(S, cam, door_deg, panel_png=None, door_png=None, door_scale=1.0):
    _apply(S, cam, door_deg, door_scale)
    S["door_mat"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = face_gain(door_deg)
    for key, p in (("panel_mat", panel_png), ("door_mat", door_png)):
        if p:
            m = S[key]; t = m.node_tree.nodes[m["screen_tex"]]
            if bpy.path.abspath(t.image.filepath) != p:
                t.image = bpy.data.images.load(p, check_existing=True)
                t.image.colorspace_settings.name = "sRGB"


def key_state(S, t, cam, door_deg, door_scale=1.0):
    """Keyframe the moving things at a (fractional) frame, so the renderer's own shutter can blur true motion."""
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    _apply(S, cam, door_deg, door_scale)
    S["cam"].keyframe_insert("location", frame=t)
    S["pivot"].keyframe_insert("rotation_euler", frame=t)
    for ob in S["door_parts"]:
        ob.keyframe_insert("scale", frame=t); ob.keyframe_insert("location", frame=t)


def set_frame(S, f, blur, shutter=0.5):
    sc = S["scene"]
    sc.render.use_motion_blur = bool(blur)
    sc.render.motion_blur_shutter = shutter
    sc.render.motion_blur_position = "CENTER"
    sc.frame_set(int(f))


def render(S, path, crop=None):
    """Writes a scene-linear RGBA EXR. crop: (x0, x1, y0, y1) as fractions of the frame, y up; the rest is left empty."""
    sc = S["scene"]
    sc.render.filepath = path
    if crop:
        sc.render.use_border = True; sc.render.use_crop_to_border = False
        sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = crop
    else:
        sc.render.use_border = False
    bpy.ops.render.render(write_still=True)

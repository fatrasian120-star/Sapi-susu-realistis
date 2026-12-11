"""
SAPI -> SUSU  |  Animasi 3D cutaway realistis (Blender 3.6 - 4.x, mesin render Cycles)

CARA PAKAI
  1. Blender > tab Scripting > Open > pilih file ini > Run Script
     (lalu simpan project: File > Save As, supaya hasil render masuk ke folder yang sama)
  2. Render > Render Animation (Ctrl+F12)
  atau lewat terminal:  blender -b -P sapi_susu_realistis.py -a

DUA JALUR BENTUK SAPI
  A. Prosedural (default): sapi dibangun dari bentuk dasar lalu dilebur (voxel remesh) dan dihaluskan.
     Cukup bagus untuk video penjelasan, tapi bukan model pahatan seniman.
  B. Model sapi siap pakai (paling realistis): isi MODEL_PATH dengan file .glb / .fbx / .obj.
     Skrip akan mengubah ukurannya, menempelkan kulit transparan, dan memasang organ dalam.
     Cari model di Sketchfab / Free3D / TurboSquid dan PERIKSA LISENSINYA sebelum dipakai untuk konten.

CATATAN: skrip ini belum pernah dijalankan di Blender oleh penulisnya. Jika ada error, kirim pesannya.
"""
import bpy, math, random, os

# ===================== PENGATURAN =====================
DRAFT = os.environ.get("SAPI_DRAFT", "1") == "1"   # True = cepat untuk tes (50% resolusi). False = kualitas akhir. (GitHub mengatur lewat SAPI_DRAFT)
MODEL_PATH = os.environ.get("SAPI_MODEL", "")      # contoh: "C:/model/sapi.glb" (kosong = sapi prosedural)
MODEL_ROTATE_Z = 0        # putar model (derajat) agar kepala menghadap arah -X
USE_FUR = True            # bulu pendek (lebih realistis, render lebih lama)
TARGET_LENGTH = 3.5       # panjang sapi (meter), moncong sampai pantat
FRAMES = 300              # 10 detik @ 30 fps
random.seed(7)

# ===================== SCENE =====================
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
scene = bpy.context.scene
scene.render.fps = 30
scene.frame_start, scene.frame_end = 1, FRAMES
scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
scene.render.resolution_percentage = 50 if DRAFT else 100
scene.render.engine = 'CYCLES'
scene.cycles.samples = 24 if DRAFT else 128
scene.cycles.use_denoising = True
scene.cycles.transparent_max_bounces = 16
scene.cycles.max_bounces = 8
# GPU: Edit > Preferences > System > Cycles Render Devices, lalu aktifkan baris berikut:
# scene.cycles.device = 'GPU'
for vt in ("AgX", "Filmic"):
    try:
        scene.view_settings.view_transform = vt
        break
    except TypeError:
        pass
scene.render.image_settings.file_format = 'FFMPEG'
scene.render.ffmpeg.format = 'MPEG4'
scene.render.ffmpeg.codec = 'H264'
scene.render.filepath = "//sapi_susu_realistis.mp4"

# langit
world = bpy.data.worlds.new("Dunia")
scene.world = world
world.use_nodes = True
wt = world.node_tree
bg = wt.nodes["Background"]
try:
    sky = wt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = 'NISHITA'
    sky.sun_elevation = math.radians(38)
    sky.sun_rotation = math.radians(200)
    try:
        sky.sun_disc = False
    except Exception:
        pass
    wt.links.new(sky.outputs["Color"], bg.inputs["Color"])
except Exception:
    bg.inputs["Color"].default_value = (0.60, 0.78, 0.92, 1)


# ===================== FUNGSI BANTU =====================
def set_input(node, names, value):
    for n in names:
        if n in node.inputs:
            node.inputs[n].default_value = value
            return True
    return False


def link(nt, a, b):
    nt.links.new(a, b)


def noise_bump(nt, bsdf, scale, strength):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 6
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = strength
    link(nt, tc.outputs["Object"], nz.inputs["Vector"])
    link(nt, nz.outputs["Fac"], bp.inputs["Height"])
    link(nt, bp.outputs["Normal"], bsdf.inputs["Normal"])


def wet_mat(name, color, rough=0.3, bump=0.25, emit=0.0):
    """Material organ basah/mengilap."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    set_input(b, ("Subsurface Weight", "Subsurface"), 0.15)
    if emit:
        set_input(b, ("Emission Color", "Emission"), (*color, 1))
        set_input(b, ("Emission Strength",), emit)
    if bump:
        noise_bump(nt, b, 45, bump)
    return m


def skin_material():
    """Kulit sapi Holstein: bercak hitam-putih dari noise, bump halus, dan Mix Shader
    ke Transparent (faktor 0 = kulit utuh, ~0.9 = tembus pandang)."""
    m = bpy.data.materials.new("kulit_sapi")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.0
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 1.7, 1.0)
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 1.35
    n1.inputs["Detail"].default_value = 3
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.47
    ramp.color_ramp.elements[0].color = (0.035, 0.03, 0.03, 1)
    ramp.color_ramp.elements[1].position = 0.53
    ramp.color_ramp.elements[1].color = (0.80, 0.77, 0.70, 1)
    bsdf.inputs["Roughness"].default_value = 0.55
    set_input(bsdf, ("Subsurface Weight", "Subsurface"), 0.08)
    link(nt, tc.outputs["Object"], mp.inputs["Vector"])
    link(nt, mp.outputs["Vector"], n1.inputs["Vector"])
    link(nt, n1.outputs["Fac"], ramp.inputs["Fac"])
    link(nt, ramp.outputs["Color"], bsdf.inputs["Base Color"])
    noise_bump(nt, bsdf, 220, 0.04)
    link(nt, bsdf.outputs["BSDF"], mix.inputs[1])
    link(nt, tr.outputs["BSDF"], mix.inputs[2])
    link(nt, mix.outputs["Shader"], out.inputs["Surface"])
    return m, mix


def sphere(name, loc, scale, mat=None, rot=(0, 0, 0), seg=40):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    o.rotation_euler = tuple(math.radians(r) for r in rot)
    if mat:
        o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return o


def tube(name, pts, radius, mat):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius
    cu.bevel_resolution = 5
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(pts) - 1)
    for bp, v in zip(sp.bezier_points, pts):
        bp.co = v
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    o = bpy.data.objects.new(name, cu)
    scene.collection.objects.link(o)
    o.data.materials.append(mat)
    return o


def flow(name, pts, mat, start, dur, count, size):
    """Bola kecil bergerak sepanjang jalur `pts`, diulang `count` kali."""
    gap = max(1, dur // count)
    for k in range(count):
        s = start + k * gap
        o = sphere(f"{name}_{k}", pts[0], (0, 0, 0), mat, seg=12)
        o.scale = (0, 0, 0)
        o.keyframe_insert("scale", frame=s - 1)
        o.scale = (size,) * 3
        o.keyframe_insert("scale", frame=s)
        for i, p in enumerate(pts):
            o.location = p
            o.keyframe_insert("location", frame=int(s + dur * i / (len(pts) - 1)))
        o.scale = (size,) * 3
        o.keyframe_insert("scale", frame=s + dur)
        o.scale = (0, 0, 0)
        o.keyframe_insert("scale", frame=s + dur + 1)


def join_objects(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    return o


# ===================== MATERIAL =====================
skin_m, skin_mix = skin_material()
rumen_m = wet_mat("rumen", (0.42, 0.50, 0.20), rough=0.45, bump=0.6)
stomach_m = wet_mat("lambung", (0.72, 0.38, 0.32), rough=0.3)
gut_m = wet_mat("usus", (0.82, 0.52, 0.48), rough=0.25, bump=0.1)
lung_m = wet_mat("paru", (0.88, 0.50, 0.55), rough=0.5, bump=0.15)
heart_m = wet_mat("jantung", (0.55, 0.06, 0.08), rough=0.25, bump=0.15)
vessel_m = wet_mat("pembuluh", (0.70, 0.05, 0.07), rough=0.2, bump=0.0)
blood_m = wet_mat("darah", (0.85, 0.05, 0.07), rough=0.1, bump=0.0, emit=1.2)
nutri_m = wet_mat("nutrisi", (0.50, 0.85, 0.20), rough=0.2, bump=0.0, emit=1.2)
grass_m = wet_mat("rumput", (0.30, 0.55, 0.12), rough=0.6, bump=0.0)
eso_m = wet_mat("kerongkongan", (0.75, 0.42, 0.38), rough=0.3, bump=0.1)
milk_m = wet_mat("susu", (1.0, 0.99, 0.96), rough=0.12, bump=0.0, emit=0.35)
alv_m = wet_mat("alveoli", (1.0, 0.82, 0.86), rough=0.25, bump=0.0, emit=0.0)
eye_m = wet_mat("mata", (0.01, 0.01, 0.01), rough=0.05, bump=0.0)
alv_bsdf = alv_m.node_tree.nodes["Principled BSDF"]

# ===================== TANAH =====================
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
ground = bpy.context.object
gm = bpy.data.materials.new("tanah")
gm.use_nodes = True
gb = gm.node_tree.nodes["Principled BSDF"]
gb.inputs["Base Color"].default_value = (0.20, 0.38, 0.10, 1)
gb.inputs["Roughness"].default_value = 0.95
noise_bump(gm.node_tree, gb, 35, 0.6)
ground.data.materials.append(gm)

# ===================== TUBUH SAPI =====================
fur_mod = None
if MODEL_PATH:
    # ---- Jalur B: model siap pakai ----
    before = set(bpy.data.objects)
    ext = MODEL_PATH.lower().rsplit(".", 1)[-1]
    if ext in ("glb", "gltf"):
        bpy.ops.import_scene.gltf(filepath=MODEL_PATH)
    elif ext == "fbx":
        bpy.ops.import_scene.fbx(filepath=MODEL_PATH)
    else:
        try:
            bpy.ops.wm.obj_import(filepath=MODEL_PATH)
        except AttributeError:
            bpy.ops.import_scene.obj(filepath=MODEL_PATH)
    new_objs = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new("sapi_root", None)
    scene.collection.objects.link(root)
    for o in new_objs:
        if o.parent is None:
            o.parent = root
    root.rotation_euler.z = math.radians(MODEL_ROTATE_Z)
    meshes = [o for o in new_objs if o.type == 'MESH']

    from mathutils import Vector

    def bbox():
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
        return (min(p.x for p in pts), max(p.x for p in pts), min(p.y for p in pts),
                max(p.y for p in pts), min(p.z for p in pts))

    x0, x1, y0, y1, z0 = bbox()
    k = TARGET_LENGTH / max(x1 - x0, y1 - y0)
    root.scale = (k, k, k)
    x0, x1, y0, y1, z0 = bbox()
    root.location = (-(x0 + x1) / 2 + 0.2, -(y0 + y1) / 2, -z0)
    for o in meshes:                      # ganti material model dengan kulit transparan
        o.data.materials.clear()
        o.data.materials.append(skin_m)
    body = meshes[0]
else:
    # ---- Jalur A: sapi prosedural (bentuk dasar -> dilebur -> dihaluskan) ----
    parts = []
    A = parts.append
    A(sphere("badan", (0.05, 0, 1.25), (1.15, 0.40, 0.46)))
    A(sphere("dada", (-0.75, 0, 1.22), (0.45, 0.35, 0.48)))
    A(sphere("pantat", (0.95, 0, 1.30), (0.50, 0.37, 0.44)))
    A(sphere("leher", (-1.28, 0, 1.42), (0.50, 0.20, 0.23), rot=(0, -18, 0)))
    A(sphere("kepala", (-1.82, 0, 1.22), (0.30, 0.14, 0.17), rot=(0, -45, 0)))
    A(sphere("moncong", (-2.02, 0, 1.06), (0.12, 0.12, 0.10)))
    for sy in (-1, 1):
        A(sphere("telinga", (-1.66, sy * 0.21, 1.40), (0.07, 0.13, 0.035), rot=(0, 0, sy * 25)))
        for fx, up, lo in ((-0.80, 0.10, 0.065), (1.05, 0.13, 0.07)):   # kaki depan, belakang
            A(sphere("paha", (fx, sy * 0.22, 0.68), (up, up * 0.9, 0.30)))
            A(sphere("betis", (fx, sy * 0.22, 0.30), (lo, lo, 0.29)))
            A(sphere("kuku", (fx, sy * 0.22, 0.05), (0.075, 0.085, 0.05)))
    A(sphere("ambing", (0.78, 0, 0.72), (0.26, 0.22, 0.20)))
    for tx in (0.68, 0.88):
        for ty in (-0.09, 0.09):
            A(sphere("puting", (tx, ty, 0.52), (0.040, 0.040, 0.085), seg=16))
    body = join_objects(parts, "sapi_badan")
    body.data.materials.append(skin_m)
    body.data.remesh_voxel_size = 0.022
    bpy.ops.object.voxel_remesh()
    sm = body.modifiers.new("haluskan", 'SMOOTH')
    sm.factor = 0.55
    sm.iterations = 12
    bpy.ops.object.shade_smooth()
    # ekor + mata
    tube("ekor", [(1.38, 0, 1.52), (1.52, 0, 1.15), (1.50, 0, 0.62)], 0.025, skin_m)
    sphere("jumbai_ekor", (1.50, 0, 0.50), (0.05, 0.05, 0.13), eye_m)
    for sy in (-1, 1):
        sphere("mata", (-1.80, sy * 0.115, 1.29), (0.030, 0.030, 0.030), eye_m, seg=16)

# bulu pendek (disembunyikan saat kulit jadi transparan)
if USE_FUR and body is not None:
    try:
        bpy.context.view_layer.objects.active = body
        bpy.ops.object.particle_system_add()
        ps = body.particle_systems[-1].settings
        ps.type = 'HAIR'
        ps.count = 20000 if DRAFT else 60000
        ps.hair_length = 0.018
        ps.child_type = 'NONE'
        try:
            ps.root_radius = 0.0006
            ps.tip_radius = 0.0001
        except Exception:
            pass
        fur_mod = body.modifiers[-1]
        fur_mod.show_render = True
        fur_mod.keyframe_insert("show_render", frame=68)
        fur_mod.show_render = False
        fur_mod.keyframe_insert("show_render", frame=69)
        fur_mod.show_viewport = False
    except Exception as e:
        print("Bulu dilewati:", e)

# kulit jadi tembus pandang (frame 70 - 100)
skin_mix.inputs[0].default_value = 0.0
skin_mix.inputs[0].keyframe_insert("default_value", frame=70)
skin_mix.inputs[0].default_value = 0.90
skin_mix.inputs[0].keyframe_insert("default_value", frame=100)

# ===================== ORGAN DALAM =====================
ESO = [(-2.00, 0, 1.08), (-1.78, 0, 1.26), (-1.30, 0, 1.46), (-0.85, 0, 1.52), (-0.45, 0, 1.50), (-0.20, -0.04, 1.44)]
VESSEL = [(-0.78, 0, 0.98), (-0.55, -0.10, 0.86), (-0.10, -0.12, 0.80), (0.40, -0.10, 0.80), (0.78, -0.05, 0.84)]
GUT = [(0.05, 0.10, 0.90), (0.45, 0.10, 1.00), (0.70, 0.04, 0.88), (0.95, 0.10, 1.05),
       (1.10, 0.02, 0.92), (1.25, 0.08, 1.15), (1.38, 0, 1.30)]

sphere("rumen", (0.15, -0.04, 1.30), (0.58, 0.28, 0.36), rumen_m)
sphere("retikulum", (-0.62, -0.04, 1.00), (0.12, 0.12, 0.12), stomach_m)
sphere("omasum", (-0.40, 0.12, 1.02), (0.13, 0.13, 0.13), stomach_m)
sphere("abomasum", (-0.05, 0.10, 0.92), (0.22, 0.10, 0.10), stomach_m, rot=(0, 15, 0))
tube("usus", GUT, 0.04, gut_m)
tube("kerongkongan", ESO, 0.045, eso_m)
for sy in (-1, 1):
    sphere("paru", (-0.62, sy * 0.13, 1.47), (0.30, 0.12, 0.27), lung_m)
heart = sphere("jantung", (-0.78, 0, 1.03), (0.12, 0.10, 0.14), heart_m)
tube("pembuluh", VESSEL, 0.022, vessel_m)

# alveoli + saluran susu di dalam ambing
alv_pos = []
for i in range(16):
    while True:
        dx, dy, dz = (random.uniform(-1, 1) for _ in range(3))
        if dx * dx + dy * dy + dz * dz < 1:
            break
    p = (0.78 + dx * 0.19, dy * 0.15, 0.74 + dz * 0.13)
    alv_pos.append(p)
    sphere(f"alveoli_{i}", p, (0.028, 0.028, 0.028), alv_m, seg=14)
for tx in (0.68, 0.88):
    for ty in (-0.09, 0.09):
        tube("saluran_susu", [(0.78, ty * 0.5, 0.74), (tx, ty, 0.62), (tx, ty, 0.46)], 0.012, milk_m)

# detak jantung
for f in range(1, FRAMES + 1, 12):
    heart.scale = (0.12, 0.10, 0.14)
    heart.keyframe_insert("scale", frame=f)
    heart.scale = (0.14, 0.12, 0.17)
    heart.keyframe_insert("scale", frame=f + 4)

# alveoli menyala saat produksi susu
for f, v in ((200, 0.0), (225, 2.5)):
    set_input(alv_bsdf, ("Emission Color", "Emission"), (1.0, 0.85, 0.88, 1))
    set_input(alv_bsdf, ("Emission Strength",), v)
    alv_bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)

# ===================== ALIRAN =====================
flow("rumput", ESO, grass_m, start=75, dur=60, count=8, size=0.05)           # rumput -> rumen
flow("darah", VESSEL, blood_m, start=145, dur=55, count=10, size=0.035)       # darah -> ambing
flow("nutrisi", VESSEL, nutri_m, start=152, dur=55, count=6, size=0.035)
for k, (tx, ty) in enumerate(((0.68, -0.09), (0.88, -0.09), (0.68, 0.09), (0.88, 0.09))):
    flow(f"susu_{k}", [(tx, ty, 0.44), (tx, ty, 0.05)], milk_m, 225 + 3 * k, 22, 4, 0.028)

# ===================== CAHAYA =====================
bpy.ops.object.light_add(type='SUN', location=(4, -6, 9))
sun = bpy.context.object
sun.data.energy = 3.5
sun.data.angle = math.radians(2.5)
sun.rotation_euler = (math.radians(48), 0, math.radians(35))
bpy.ops.object.light_add(type='AREA', location=(-3, -5, 3))      # cahaya isi lembut
fill = bpy.context.object
fill.data.energy = 250
fill.data.size = 5
fill.rotation_euler = (math.radians(75), 0, math.radians(-30))
bpy.ops.object.light_add(type='AREA', location=(2, 4, 3.5))      # cahaya tepi
rim = bpy.context.object
rim.data.energy = 300
rim.data.size = 4
rim.rotation_euler = (math.radians(-110), 0, math.radians(160))

# ===================== KAMERA =====================
target = bpy.data.objects.new("target_kamera", None)
scene.collection.objects.link(target)
bpy.ops.object.camera_add(location=(0, -7, 1.5))
cam = bpy.context.object
cam.data.lens = 35
scene.camera = cam
con = cam.constraints.new('TRACK_TO')
con.target = target
con.track_axis = 'TRACK_NEGATIVE_Z'
con.up_axis = 'UP_Y'
cam.data.dof.use_dof = True
cam.data.dof.focus_object = target
cam.data.dof.aperture_fstop = 4.0


def orbit(deg, dist, z, c):
    a = math.radians(deg)
    return (c[0] + dist * math.sin(a), c[1] - dist * math.cos(a), z)


body_c, udder_c = (0.0, 0.0, 1.1), (0.78, 0.0, 0.66)
for f, deg, dist, z, c in ((1, -14, 7.0, 1.6, body_c), (200, 14, 7.0, 1.4, body_c),
                           (252, 18, 2.8, 0.95, udder_c), (FRAMES, 25, 2.6, 0.90, udder_c)):
    cam.location = orbit(deg, dist, z, c)
    cam.keyframe_insert("location", frame=f)
    target.location = c
    target.keyframe_insert("location", frame=f)

print("Selesai. Render > Render Animation (Ctrl+F12).")

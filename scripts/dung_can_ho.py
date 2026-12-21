"""Dựng căn hộ 3D từ mặt bằng – Blender 5.x (bpy 5.0.1).  Chạy:  python dung_can_ho.py -- ra/can_ho.blend
Đây là MẪU đã dựng cho căn 2PN 9610 x 10120 mm. Với căn khác, giữ nguyên các hàm dựng sẵn và chỉ sửa
các khối dữ liệu có đánh dấu [SỬA THEO CĂN]:
  1. TỶ LỆ: S, X(), Y(), H        – quy đổi pixel trên ảnh mặt bằng sang mét
  2. WALLS, OPEN                  – tường, cửa đi, cửa sổ (toạ độ pixel đọc bằng luoi_toa_do.py)
  3. slab()/skirting               – sàn từng phòng, trần, len chân tường
  4. Nội thất (# Living … # Yard)  – mỗi món là 1 object, origin ở đáy-giữa, quy ước hướng xem N_/S_/E_/W_
  5. Đèn (UV(), fixture, cove…)    – toạ độ lấy từ bản mặt bằng đèn, mã đèn = tên object
  6. window_fill AS_*, camera      – ánh sáng cửa sổ ban ngày và các góc chụp
Texture lấy ở thư mục tex/ cạnh script (hoặc biến môi trường TEX_DIR).
Mỗi món nội thất là 1 object riêng, gốc (origin) đặt ở đáy-giữa để dễ kéo/xoay; cửa đi có origin ở bản lề.
"""
import bpy, bmesh, math, sys
from mathutils import Vector, Matrix

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "/tmp/apt.blend"

# ---------------------------------------------------------------- scale
S = 0.012          # [SỬA THEO CĂN] m / pixel = chiều rộng thật (m) / số pixel của chiều đó trên ảnh
def X(px): return (px - 48) * S
def Y(py): return (958 - py) * S
H = 2.65           # trần +2.650
DOOR_H = 2.15

# ---------------------------------------------------------------- reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'

def coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or scene.collection).children.link(c)
    return c

C_ARCH = coll("01_Kien_truc")
C_WALL = coll("Tuong", C_ARCH)
C_FLOOR = coll("San", C_ARCH)
C_CEIL = coll("Tran", C_ARCH)
C_OPEN = coll("Cua_va_Cua_so", C_ARCH)
C_FURN = coll("02_Noi_that")
ROOMS = {}
for r in ["Phong_khach", "Phong_an", "Bep", "Ngu_chinh", "Ngu_2", "Tam_chinh", "Tam_2", "San_phoi", "Lo_gia"]:
    ROOMS[r] = coll(r, C_FURN)
C_LIGHT = coll("03_Den")
C_CAM = coll("04_Camera")

# ---------------------------------------------------------------- materials
def mat(name, color, rough=0.5, metal=0.0, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for k, v in kw.items():
        b.inputs[k].default_value = v
    m.diffuse_color = (*color, 1)
    return m

def _bsdf(m): return m.node_tree.nodes["Principled BSDF"]

def wood_mat(name, c1, c2, scale=(1, 12, 1), planks=None):
    """procedural wood grain; planks=(w,h) adds plank seams (brick texture)."""
    m = mat(name, c1, 0.45)
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = _bsdf(m)
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = scale
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    noise = N.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 3; noise.inputs["Detail"].default_value = 8
    L.new(mp.outputs[0], noise.inputs["Vector"])
    wave = N.new("ShaderNodeTexWave"); wave.inputs["Scale"].default_value = 2.5
    wave.inputs["Distortion"].default_value = 6; wave.inputs["Detail"].default_value = 4
    L.new(mp.outputs[0], wave.inputs["Vector"])
    mix = N.new("ShaderNodeMix"); mix.data_type = 'RGBA'
    mix.inputs[6].default_value = (*c1, 1); mix.inputs[7].default_value = (*c2, 1)
    ramp_in = N.new("ShaderNodeMath"); ramp_in.operation = 'MULTIPLY'
    L.new(wave.outputs["Fac"], ramp_in.inputs[0]); L.new(noise.outputs["Fac"], ramp_in.inputs[1])
    L.new(ramp_in.outputs[0], mix.inputs["Factor"])
    out_col = mix.outputs[2]
    if planks:
        br = N.new("ShaderNodeTexBrick")
        br.inputs["Scale"].default_value = 1.0
        br.inputs["Brick Width"].default_value = planks[0]
        br.inputs["Row Height"].default_value = planks[1]
        br.inputs["Mortar Size"].default_value = 0.002
        br.inputs["Color1"].default_value = (1, 1, 1, 1)
        br.inputs["Color2"].default_value = (0.62, 0.58, 0.55, 1)
        br.inputs["Mortar"].default_value = (0.25, 0.25, 0.25, 1)
        br.offset = 0.37
        L.new(tc.outputs["Object"], br.inputs["Vector"])
        mul = N.new("ShaderNodeMix"); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
        mul.inputs["Factor"].default_value = 1
        L.new(out_col, mul.inputs[6]); L.new(br.outputs["Color"], mul.inputs[7])
        out_col = mul.outputs[2]
        bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.35; bump.inputs["Distance"].default_value = 0.002
        L.new(br.outputs["Fac"], bump.inputs["Height"]); L.new(bump.outputs["Normal"], b.inputs["Normal"])
        b.inputs["Roughness"].default_value = 0.32
    L.new(out_col, b.inputs["Base Color"])
    return m

import os
TEX = os.environ.get("TEX_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex")) + "/"
def img(N, path, noncolor=False, proj='FLAT'):
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(path, check_existing=True)
    if noncolor: t.image.colorspace_settings.name = 'Non-Color'
    t.projection = proj
    if proj == 'BOX': t.projection_blend = 0.25
    return t

def floor_wood_mat(name, tint=(0.42, 0.26, 0.17), size=(2.4, 1.2)):
    m = mat(name, tint, 0.35)
    N = m.node_tree.nodes; Lk = m.node_tree.links; b = _bsdf(m)
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1/size[0], 1/size[1], 1)
    mp.inputs["Rotation"].default_value = (0, 0, math.pi/2)
    Lk.new(tc.outputs["Object"], mp.inputs["Vector"])
    d = img(N, TEX + "hardwood2_diffuse.jpg"); r = img(N, TEX + "hardwood2_roughness.jpg", True); bu = img(N, TEX + "hardwood2_bump.jpg", True)
    for t in (d, r, bu): Lk.new(mp.outputs[0], t.inputs["Vector"])
    hsv = N.new("ShaderNodeHueSaturation"); hsv.inputs["Saturation"].default_value = 0.75; hsv.inputs["Value"].default_value = 1.0
    Lk.new(d.outputs["Color"], hsv.inputs["Color"])
    mul = N.new("ShaderNodeMix"); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs["Factor"].default_value = 1
    mul.inputs[7].default_value = (*tint, 1)
    Lk.new(hsv.outputs["Color"], mul.inputs[6])
    gam = N.new("ShaderNodeGamma"); gam.inputs["Gamma"].default_value = 1.35
    Lk.new(mul.outputs[2], gam.inputs["Color"]); Lk.new(gam.outputs[0], b.inputs["Base Color"])
    mr = N.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 0.18; mr.inputs["To Max"].default_value = 0.5
    Lk.new(r.outputs["Color"], mr.inputs["Value"]); Lk.new(mr.outputs[0], b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.25; bp.inputs["Distance"].default_value = 0.003
    Lk.new(bu.outputs["Color"], bp.inputs["Height"]); Lk.new(bp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Coat Weight"].default_value = 0.25; b.inputs["Coat Roughness"].default_value = 0.08
    return m

def grain_wood_mat(name, c1, c2, rough=0.42, scale=1.6):
    m = mat(name, c1, rough)
    N = m.node_tree.nodes; Lk = m.node_tree.links; b = _bsdf(m)
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale, scale, scale)
    Lk.new(tc.outputs["Object"], mp.inputs["Vector"])
    t = img(N, TEX + "wood_grain.png", proj='BOX'); Lk.new(mp.outputs[0], t.inputs["Vector"])
    bw = N.new("ShaderNodeRGBToBW"); Lk.new(t.outputs["Color"], bw.inputs[0])
    mr = N.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.12; mr.inputs["From Max"].default_value = 0.45
    Lk.new(bw.outputs[0], mr.inputs["Value"])
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'
    mx.inputs[6].default_value = (*c2, 1); mx.inputs[7].default_value = (*c1, 1)
    Lk.new(mr.outputs[0], mx.inputs["Factor"]); Lk.new(mx.outputs[2], b.inputs["Base Color"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.08
    Lk.new(bw.outputs[0], bp.inputs["Height"]); Lk.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m

def tile_mat(name, c, grout, size=0.6, rough=0.35):
    m = mat(name, c, rough)
    nt = m.node_tree; N = nt.nodes; L = nt.links
    tc = N.new("ShaderNodeTexCoord")
    br = N.new("ShaderNodeTexBrick")
    br.offset = 0.0
    br.inputs["Scale"].default_value = 1.0 / size
    br.inputs["Brick Width"].default_value = 1.0
    br.inputs["Row Height"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.004
    br.inputs["Color1"].default_value = (*c, 1)
    br.inputs["Color2"].default_value = (c[0] * 0.95, c[1] * 0.95, c[2] * 0.96, 1)
    br.inputs["Mortar"].default_value = (*grout, 1)
    L.new(tc.outputs["Object"], br.inputs["Vector"])
    noise = N.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 6
    mix = N.new("ShaderNodeMix"); mix.data_type = 'RGBA'; mix.blend_type = 'OVERLAY'
    mix.inputs["Factor"].default_value = 0.12
    L.new(br.outputs["Color"], mix.inputs[6]); L.new(noise.outputs["Color"], mix.inputs[7])
    L.new(tc.outputs["Object"], noise.inputs["Vector"])
    L.new(mix.outputs[2], _bsdf(m).inputs["Base Color"])
    return m

def add_bump(m, scale=180.0, strength=0.25):
    nt = m.node_tree; N = nt.nodes; L = nt.links
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = 6
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength
    L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], _bsdf(m).inputs["Normal"])
    return m

def stripe_mat(name, c1, c2, scale=9.0):
    m = mat(name, c1, 1.0)
    nt = m.node_tree; N = nt.nodes; L = nt.links
    tc = N.new("ShaderNodeTexCoord")
    wv = N.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'Y'; wv.inputs["Scale"].default_value = scale
    L.new(tc.outputs["Object"], wv.inputs["Vector"])
    gt = N.new("ShaderNodeMath"); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = 0.6
    L.new(wv.outputs["Fac"], gt.inputs[0])
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'
    mx.inputs[6].default_value = (*c1, 1); mx.inputs[7].default_value = (*c2, 1)
    L.new(gt.outputs[0], mx.inputs["Factor"]); L.new(mx.outputs[2], _bsdf(m).inputs["Base Color"])
    return add_bump(m, 220, 0.2)

def emit_mat(name, color, strength):
    m = mat(name, color, 0.5)
    b = _bsdf(m)
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = strength
    return m

def glass_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    N = m.node_tree.nodes; L = m.node_tree.links
    N.remove(N["Principled BSDF"])
    out = N["Material Output"]
    tr = N.new("ShaderNodeBsdfTransparent")
    gl = N.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.02
    mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.08
    L.new(tr.outputs[0], mx.inputs[1]); L.new(gl.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs[0])
    m.diffuse_color = (0.7, 0.8, 0.85, 0.3)
    return m

def sheer_mat(name, color, alpha):
    m = bpy.data.materials.new(name); m.use_nodes = True
    N = m.node_tree.nodes; L = m.node_tree.links
    b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = 1
    tr = N.new("ShaderNodeBsdfTranslucent"); tr.inputs[0].default_value = (*color, 1)
    t2 = N.new("ShaderNodeBsdfTransparent")
    m1 = N.new("ShaderNodeMixShader"); m1.inputs[0].default_value = 0.5
    L.new(b.outputs[0], m1.inputs[1]); L.new(tr.outputs[0], m1.inputs[2])
    m2 = N.new("ShaderNodeMixShader"); m2.inputs[0].default_value = alpha
    L.new(t2.outputs[0], m2.inputs[1]); L.new(m1.outputs[0], m2.inputs[2])
    L.new(m2.outputs[0], N["Material Output"].inputs[0])
    m.diffuse_color = (*color, 1)
    return m

M = {}
M["wall"] = mat("Tuong_son_trang_am", (0.74, 0.70, 0.64), 0.9)
M["ceil"] = mat("Tran_trang", (0.80, 0.79, 0.77), 0.9)
M["floor_wood"] = floor_wood_mat("San_go_soi_dam")
M["floor_tile"] = tile_mat("Gach_xam_600", (0.56, 0.56, 0.54), (0.42, 0.42, 0.41), 0.6, 0.16)
M["floor_bath"] = tile_mat("Gach_ve_sinh_300", (0.46, 0.45, 0.43), (0.35, 0.35, 0.34), 0.3, 0.5)
M["floor_out"] = tile_mat("Gach_ngoai_troi", (0.40, 0.38, 0.35), (0.3, 0.3, 0.3), 0.4, 0.6)
M["oak"] = grain_wood_mat("Go_soi_sang", (0.60, 0.42, 0.25), (0.40, 0.26, 0.14))
M["oak_pale"] = grain_wood_mat("Go_soi_nhat", (0.76, 0.64, 0.50), (0.60, 0.47, 0.34))
M["white"] = mat("Son_trang_mo", (0.85, 0.84, 0.81), 0.45)
M["fabric"] = mat("Vai_be", (0.66, 0.61, 0.54), 1.0)
M["fabric_light"] = mat("Vai_kem", (0.60, 0.54, 0.46), 1.0)
M["fabric_grey"] = mat("Vai_xam_nhat", (0.42, 0.41, 0.39), 1.0)
M["linen"] = mat("Ga_trai_giuong", (0.74, 0.72, 0.68), 1.0)
M["stripe"] = stripe_mat("Chan_soc_xam", (0.66, 0.65, 0.62), (0.42, 0.42, 0.41))
M["rug"] = mat("Tham_coi", (0.62, 0.55, 0.45), 1.0)
M["black"] = mat("Kim_loai_den", (0.03, 0.03, 0.03), 0.4, 0.6)
M["frame"] = mat("Khung_nhom_xam", (0.12, 0.12, 0.13), 0.35, 0.7)
M["chrome"] = mat("Inox", (0.8, 0.8, 0.8), 0.15, 1.0)
M["ceramic"] = mat("Su_trang", (0.92, 0.92, 0.91), 0.1)
M["stone"] = mat("Da_mat_bep", (0.88, 0.87, 0.85), 0.2)
M["screen"] = mat("Man_hinh_TV", (0.01, 0.01, 0.012), 0.3)
M["glass"] = glass_mat("Kinh")
M["rattan"] = mat("May_dan", (0.62, 0.46, 0.28), 0.6)

M["mirror"] = mat("Guong", (0.95, 0.95, 0.95), 0.0, 1.0)
M["curtain"] = mat("Rem_vai_be", (0.60, 0.52, 0.42), 1.0)
M["sheer"] = sheer_mat("Rem_voan", (0.92, 0.90, 0.86), 0.55)
M["shade"] = emit_mat("Chao_den_vai", (1.0, 0.80, 0.58), 0.45)
M["led"] = emit_mat("Mat_den_LED", (1.0, 0.92, 0.8), 30.0)
def emit_temp(name, k, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True
    N = m.node_tree.nodes; Lk = m.node_tree.links
    N.remove(N["Principled BSDF"])
    bb = N.new("ShaderNodeBlackbody"); bb.inputs[0].default_value = k
    em = N.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = strength
    Lk.new(bb.outputs[0], em.inputs["Color"]); Lk.new(em.outputs[0], N["Material Output"].inputs[0])
    return m
M["led_4000"] = emit_temp("Mat_LED_4000K", 4000, 40)
M["led_3000"] = emit_temp("Mat_LED_3000K", 3000, 25)
M["reflector"] = mat("Choa_den", (0.6, 0.6, 0.6), 0.25, 1.0)
M["led_strip"] = emit_mat("Day_LED", (1.0, 0.75, 0.5), 8.0)
M["leaf"] = mat("La_cay", (0.035, 0.10, 0.03), 0.45)
M["pot"] = mat("Chau_gom", (0.78, 0.74, 0.68), 0.7)
M["art"] = mat("Tranh", (0.75, 0.68, 0.58), 0.8)
M["grey_dark"] = mat("Xam_dam", (0.18, 0.18, 0.18), 0.5)
M["door_white"] = mat("Cua_trang", (0.88, 0.87, 0.84), 0.4)
for k in ("fabric", "fabric_light", "fabric_grey", "linen", "rug", "curtain"):
    add_bump(M[k], 260 if k != "rug" else 90, 0.3 if k != "rug" else 0.6)
    _bsdf(M[k]).inputs["Sheen Weight"].default_value = 0.8; _bsdf(M[k]).inputs["Sheen Roughness"].default_value = 0.4
    _bsdf(M[k]).inputs["Specular IOR Level"].default_value = 0.2
_bsdf(M["stripe"]).inputs["Sheen Weight"].default_value = 0.8
add_bump(M["wall"], 40, 0.04)

# ---------------------------------------------------------------- mesh helpers
def _obj(name, me, col):
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    return o

def box(name, x0, y0, z0, x1, y1, z1, m, col=None, bevel=0.0, seg=2, subsurf=0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = x0 + (v.co.x + 0.5) * (x1 - x0)
        v.co.y = y0 + (v.co.y + 0.5) * (y1 - y0)
        v.co.z = z0 + (v.co.z + 0.5) * (z1 - z0)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(m)
    o = _obj(name, me, col or scene.collection)
    if bevel:
        bv = o.modifiers.new("Bevel", 'BEVEL'); bv.width = bevel; bv.segments = seg
        bv.limit_method = 'ANGLE'
    if subsurf:
        ss = o.modifiers.new("Subsurf", 'SUBSURF'); ss.levels = subsurf; ss.render_levels = subsurf
    return o

def cyl(name, x, y, z0, z1, r, m, col=None, r2=None, verts=32):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r if r2 is None else r2, depth=z1 - z0)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(x, y, (z0 + z1) / 2))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(m)
    return _obj(name, me, col or scene.collection)

def sphere(name, x, y, z, r, m, col=None, sz=1.0):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
    for v in bm.verts: v.co.z *= sz
    bmesh.ops.translate(bm, verts=bm.verts, vec=(x, y, z))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(m)
    return _obj(name, me, col or scene.collection)

def bake(o):
    """apply modifiers in place"""
    if not o.modifiers: return o
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    old = o.data
    o.modifiers.clear()
    o.data = me
    bpy.data.meshes.remove(old)
    return o

def bake_xf(o):
    o.data.transform(o.matrix_basis.copy())
    o.matrix_basis.identity()
    return o

def item(name, parts, col, loc=(0, 0, 0), rot=0.0, bevel=0.0):
    """join parts (built in local coords) into one movable object, origin at bottom-centre."""
    for p in parts: bake(p)
    for p in parts:
        for c in p.users_collection: c.objects.unlink(p)
        col.objects.link(p)
    root = parts[0]
    if len(parts) > 1:
        with bpy.context.temp_override(active_object=root, selected_editable_objects=parts, selected_objects=parts):
            bpy.ops.object.join()
    root.name = name; root.data.name = name
    vs = [v.co for v in root.data.vertices]
    cx = (min(v.x for v in vs) + max(v.x for v in vs)) / 2
    cy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2
    cz = min(v.z for v in vs)
    root.data.transform(Matrix.Translation((-cx, -cy, -cz)))
    off = Matrix.Rotation(rot, 4, 'Z') @ Vector((cx, cy, cz))
    root.location = Vector(loc) + off
    root.rotation_euler.z = rot
    if bevel:
        bv = root.modifiers.new("Bevel", 'BEVEL'); bv.width = bevel; bv.segments = 2
        bv.limit_method = 'ANGLE'; bv.harden_normals = False
    return root

def tmp(): return scene.collection

# ---------------------------------------------------------------- walls
# rectangles in plan pixels (x0, y0, x1, y1), full height unless h given
WALLS = [   # [SỬA THEO CĂN] (tên, x0, y0, x1, y1 [, cao]) pixel
    ("T_tren_trai", 46, 112, 472, 125),
    ("T_bep_vach", 458, 125, 472, 185),
    ("T_tren_phai", 472, 112, 697, 125),
    ("T_WC2_trai", 685, 125, 697, 410),
    ("T_WC2_tren", 697, 155, 850, 168),
    ("T_phai", 836, 155, 850, 850),
    ("T_ngu2_duoi", 600, 836, 850, 850),
    ("T_trai", 46, 112, 60, 958),
    ("T_ngu_chinh_duoi", 46, 944, 340, 958),
    ("T_ngu_chinh_phai", 320, 555, 338, 958),
    ("T_WC_chinh_phai", 320, 320, 332, 490),
    ("T_khach_logia", 338, 836, 600, 850),
    ("T_cot_logia", 565, 830, 610, 856),
    ("T_ngu2_trai", 595, 410, 607, 836),
    ("T_WC2_duoi", 595, 404, 836, 416),
    ("T_WC_chinh_tren", 60, 316, 332, 326),
    ("T_san_phoi_vach", 185, 125, 193, 316),
    ("T_WC_chinh_duoi", 60, 462, 320, 472),
    ("T_tu_ao_vach", 60, 627, 222, 637),
    ("T_logia_lan_can", 338, 946, 662, 958, 1.05),
    ("T_logia_phai", 650, 850, 662, 958, 1.05),
]
wall_objs = []
for w in WALLS:
    n, x0, y0, x1, y1 = w[:5]
    h = w[5] if len(w) > 5 else H
    o = box(n, X(x0), Y(y1), 0, X(x1), Y(y0), h, M["wall"], C_WALL)
    wall_objs.append(o)

# openings: (kind, name, x0,y0,x1,y1 in px, z0, z1)   kind: door/win/slide/open
OPEN = [
    ("door", "Cua_chinh", 487, 105, 578, 132, 0, 2.2),
    ("open", "Lo_san_phoi", 185, 140, 193, 230, 0, DOOR_H),      # cửa xếp ra sân phơi
    ("door", "Cua_WC2", 680, 338, 702, 405, 0, DOOR_H),
    ("door", "Cua_ngu2", 590, 422, 612, 498, 0, DOOR_H),
    ("door", "Cua_ngu_chinh", 315, 492, 345, 553, 0, DOOR_H),
    ("door", "Cua_WC_chinh", 178, 455, 240, 478, 0, DOOR_H),
    ("slide", "Cua_kinh_logia", 372, 830, 562, 856, 0, 2.4),
    ("win", "CS_san_phoi", 40, 135, 66, 312, 0.9, 2.5),
    ("win", "CS_bep_tren", 62, 105, 180, 130, 1.1, 2.4),
    ("win", "CS_WC2", 830, 180, 856, 300, 1.5, 2.2),
    ("win", "CS_ngu2_phai", 830, 610, 856, 828, 0.35, 2.45),
    ("win", "CS_ngu2_duoi", 672, 830, 828, 856, 0.35, 2.45),
    ("win", "CS_ngu_chinh_trai", 40, 712, 66, 935, 0.35, 2.45),
    ("win", "CS_ngu_chinh_duoi", 92, 938, 312, 964, 0.35, 2.45),
]

def cut(o, cutter):
    mod = o.modifiers.new("cut", 'BOOLEAN'); mod.object = cutter; mod.solver = 'EXACT'
    bake(o)

def bbox_hit(o, x0, y0, x1, y1):
    vs = [v.co for v in o.data.vertices]
    return not (max(v.x for v in vs) <= x0 or min(v.x for v in vs) >= x1 or max(v.y for v in vs) <= y0 or min(v.y for v in vs) >= y1)

for kind, n, px0, py0, px1, py1, z0, z1 in OPEN:
    x0, y0, x1, y1 = X(px0), Y(py1), X(px1), Y(py0)
    c = box("cutter", x0, y0, z0, x1, y1, z1, M["wall"])
    for w in wall_objs:
        wz = max(v.co.z for v in w.data.vertices)
        if wz < z0: continue
        if bbox_hit(w, x0, y0, x1, y1): cut(w, c)
    bpy.data.objects.remove(c)

# ---------------------------------------------------------------- doors & windows
def orient(px0, py0, px1, py1):
    """returns (along_x?, centre, length, thickness)"""
    x0, y0, x1, y1 = X(px0), Y(py1), X(px1), Y(py0)
    return (x1 - x0) > (y1 - y0), ((x0 + x1) / 2, (y0 + y1) / 2), max(x1 - x0, y1 - y0), min(x1 - x0, y1 - y0)

def build_window(n, px0, py0, px1, py1, z0, z1):
    ax, (cx, cy), L, T = orient(px0, py0, px1, py1)
    parts = []
    f = 0.05; t = 0.07
    # frame in local coords: along X, thickness Y
    parts += [box("f", -L/2, -t/2, z0, L/2, t/2, z0 + f, M["frame"]),
              box("f", -L/2, -t/2, z1 - f, L/2, t/2, z1, M["frame"]),
              box("f", -L/2, -t/2, z0, -L/2 + f, t/2, z1, M["frame"]),
              box("f", L/2 - f, -t/2, z0, L/2, t/2, z1, M["frame"])]
    nm = max(1, round(L / 0.9))
    for i in range(1, nm):
        xm = -L/2 + i * L / nm
        parts.append(box("m", xm - f/2, -t/2, z0, xm + f/2, t/2, z1, M["frame"]))
    if z1 - z0 > 1.6:
        parts.append(box("m", -L/2, -t/2, z1 - 0.45, L/2, t/2, z1 - 0.40, M["frame"]))
    parts.append(box("g", -L/2, -0.006, z0, L/2, 0.006, z1, M["glass"]))
    o = item(n, parts, C_OPEN, loc=(cx, cy, 0), rot=0 if ax else math.pi/2)
    o.location.z = z0
    return o

def build_door(n, px0, py0, px1, py1, z1, swing=1, mat_leaf=None, open_deg=0):
    ax, (cx, cy), L, T = orient(px0, py0, px1, py1)
    rot = 0 if ax else math.pi/2
    fr = 0.045
    frame = [box("j", -L/2, -T/2 - 0.01, 0, -L/2 + fr, T/2 + 0.01, z1, M["door_white"] if mat_leaf is None else mat_leaf),
             box("j", L/2 - fr, -T/2 - 0.01, 0, L/2, T/2 + 0.01, z1, M["door_white"] if mat_leaf is None else mat_leaf),
             box("j", -L/2, -T/2 - 0.01, z1 - fr, L/2, T/2 + 0.01, z1, M["door_white"] if mat_leaf is None else mat_leaf)]
    item(n + "_khung", frame, C_OPEN, loc=(cx, cy, 0), rot=rot)
    lw = L - 2 * fr
    leaf = [box("l", 0, -0.02, 0.005, lw, 0.02, z1 - fr - 0.003, mat_leaf or M["door_white"]),
            box("h", lw - 0.12, 0.02, 1.0, lw - 0.04, 0.045, 1.03, M["chrome"]),
            box("h", lw - 0.12, -0.045, 1.0, lw - 0.04, -0.02, 1.03, M["chrome"])]
    o = item(n + "_canh", leaf, C_OPEN)
    # move origin to hinge edge
    o.data.transform(Matrix.Translation((lw / 2, 0, 0)))
    hinge_local = Vector((-L/2 + fr, 0, 0))
    o.location = Vector((cx, cy, 0)) + Matrix.Rotation(rot, 4, 'Z') @ hinge_local
    o.rotation_euler.z = rot + math.radians(open_deg) * swing
    return o

def build_slider(n, px0, py0, px1, py1, z1):
    ax, (cx, cy), L, T = orient(px0, py0, px1, py1)
    parts = []
    f = 0.05
    for i, off in enumerate((-0.02, 0.02)):
        xa = -L/2 + i * (L/2 - 0.05); xb = xa + L/2 + 0.05
        parts += [box("f", xa, off - 0.02, 0, xa + f, off + 0.02, z1, M["frame"]),
                  box("f", xb - f, off - 0.02, 0, xb, off + 0.02, z1, M["frame"]),
                  box("f", xa, off - 0.02, 0, xb, off + 0.02, 0.06, M["frame"]),
                  box("f", xa, off - 0.02, z1 - f, xb, off + 0.02, z1, M["frame"]),
                  box("g", xa, off - 0.005, 0, xb, off + 0.005, z1, M["glass"])]
    item(n, parts, C_OPEN, loc=(cx, cy, 0), rot=0 if ax else math.pi/2)

for kind, n, px0, py0, px1, py1, z0, z1 in OPEN:
    if kind == "win": build_window(n, px0, py0, px1, py1, z0, z1)
    elif kind == "slide": build_slider(n, px0, py0, px1, py1, z1)
    elif kind == "door":
        build_door(n, px0, py0, px1, py1, z1, mat_leaf=M["oak"] if n == "Cua_chinh" else None,
                   open_deg={"Cua_chinh": 0, "Cua_ngu_chinh": 0, "Cua_ngu2": 0}.get(n, 0))

# folding glass door to drying yard
item("Cua_xep_san_phoi", [box("f", -0.02, -0.53, 0, 0.02, 0.53, DOOR_H, M["frame"]),
                           box("g", -0.008, -0.5, 0.05, 0.008, 0.5, DOOR_H - 0.05, M["glass"])],
     C_OPEN, loc=(X(189), Y(185), 0))

# ---------------------------------------------------------------- floors & ceiling
def slab(n, px0, py0, px1, py1, z, m, col, th=0.02):
    return box(n, X(px0), Y(py1), z - th, X(px1), Y(py0), z, m, col)

slab("San_chung_gach", 46, 112, 850, 958, 0.0, M["floor_tile"], C_FLOOR, 0.1)
slab("San_go_ngu_chinh", 60, 472, 320, 944, 0.004, M["floor_wood"], C_FLOOR)
slab("San_go_ngu_2", 607, 416, 836, 836, 0.004, M["floor_wood"], C_FLOOR)
slab("San_WC_chinh", 60, 326, 320, 462, 0.004, M["floor_bath"], C_FLOOR)
slab("San_WC_2", 697, 168, 836, 404, 0.004, M["floor_bath"], C_FLOOR)
slab("San_logia", 338, 850, 650, 946, 0.004, M["floor_out"], C_FLOOR)
slab("San_san_phoi", 60, 125, 185, 316, 0.004, M["floor_out"], C_FLOOR)
ceil = slab("Tran_thach_cao", 46, 112, 850, 958, H + 0.12, M["ceil"], C_CEIL, 0.12)

# skirting boards (len kept simple: along main room walls)
def skirting(n, px0, py0, px1, py1):
    box(n, X(px0), Y(py1), 0, X(px1), Y(py0), 0.08, M["white"], C_WALL)

for args in [("Len_chan_khach_trai", 338, 555, 341, 836), ("Len_chan_khach_phai", 592, 500, 595, 836),
             ("Len_chan_ngu_trai", 60, 637, 63, 944), ("Len_chan_ngu_phai", 317, 555, 320, 944),
             ("Len_chan_ngu2_trai", 607, 498, 610, 836), ("Len_chan_ngu2_tren", 607, 416, 836, 419)]:
    skirting(*args)

# ---------------------------------------------------------------- furniture builders
# local convention: object faces -Y (front), back towards +Y.  rot: back→N 0, →S pi, →E -pi/2, →W +pi/2
N_, S_, E_, W_ = 0, math.pi, -math.pi/2, math.pi/2

def sofa(name, col, loc, rot, w=2.0, d=0.88):
    p = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(cyl("leg", sx*(w/2-0.08), sy*(d/2-0.1), 0, 0.14, 0.022, M["oak"], r2=0.015))
    p.append(box("base", -w/2, -d/2, 0.14, w/2, d/2, 0.30, M["fabric_light"], bevel=0.03, seg=3))
    p.append(box("back", -w/2+0.12, d/2-0.22, 0.30, w/2-0.12, d/2, 0.82, M["fabric_light"], bevel=0.06, seg=4))
    for sx in (-1, 1):
        p.append(box("arm", sx*w/2 - (0.15 if sx > 0 else 0), -d/2, 0.14, sx*w/2 + (0 if sx > 0 else 0.15), d/2, 0.62, M["fabric_light"], bevel=0.06, seg=4))
    cw = (w - 0.3) / 2
    for i in range(2):
        x0 = -w/2 + 0.15 + i*cw
        p.append(box("cush", x0+0.005, -d/2+0.02, 0.30, x0+cw-0.005, d/2-0.2, 0.44, M["fabric_light"], bevel=0.05, seg=4))
    p.append(box("pil", -w/2+0.2, d/2-0.32, 0.42, -w/2+0.65, d/2-0.2, 0.80, M["fabric"], bevel=0.06, seg=4))
    return item(name, p, col, loc, rot)

def tv_console(name, col, loc, rot, w=1.8, d=0.42, h=0.5, m=None):
    m = m or M["oak"]
    p = [box("body", -w/2, -d/2, 0.08, w/2, d/2, h, m),
         box("plinth", -w/2+0.03, -d/2+0.04, 0, w/2-0.03, d/2-0.02, 0.08, M["grey_dark"])]
    # drawer gaps / handles
    for x in (-w/2+0.3, w/2-0.3):
        p.append(box("hd", x-0.08, -d/2-0.012, h-0.12, x+0.08, -d/2, h-0.105, M["black"]))
    p.append(box("niche", -0.3, -d/2-0.002, 0.14, 0.3, -d/2+0.3, h-0.06, M["grey_dark"]))
    p.append(box("book", -0.2, -d/2+0.05, h, 0.05, -d/2+0.25, h+0.06, M["fabric_light"]))
    return item(name, p, col, loc, rot, bevel=0.006)

def tv(name, col, loc, rot, w=1.45, h=0.83):
    p = [box("tv", -w/2, -0.03, 0, w/2, 0.0, h, M["black"]),
         box("scr", -w/2+0.01, -0.032, 0.01, w/2-0.01, -0.03, h-0.01, M["screen"])]
    return item(name, p, col, loc, rot)

def coffee_table(name, col, loc, rot, w=1.1, d=0.6, h=0.42):
    p = [box("top", -w/2, -d/2, h-0.035, w/2, d/2, h, M["oak_pale"], bevel=0.01),
         box("shelf", -w/2+0.05, -d/2+0.05, 0.12, w/2-0.05, d/2-0.05, 0.14, M["oak_pale"])]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(box("leg", sx*(w/2-0.05)-0.02, sy*(d/2-0.05)-0.02, 0, sx*(w/2-0.05)+0.02, sy*(d/2-0.05)+0.02, h-0.035, M["oak_pale"]))
    p.append(cyl("vase", 0.2, 0, h, h+0.18, 0.05, M["pot"], r2=0.025))
    p.append(box("bk", -0.35, -0.12, h, -0.1, 0.08, h+0.03, M["white"]))
    return item(name, p, col, loc, rot)

def round_table(name, col, loc, r=0.42, h=0.45):
    p = [cyl("top", 0, 0, h-0.035, h, r, M["oak_pale"], verts=64),
         cyl("shelf", 0, 0, 0.12, 0.145, r-0.04, M["oak_pale"], verts=64)]
    for i in range(4):
        a = i*math.pi/2 + math.pi/4
        p.append(cyl("leg", (r-0.07)*math.cos(a), (r-0.07)*math.sin(a), 0, h-0.035, 0.018, M["oak_pale"]))
    for i in range(56):
        a = i*2*math.pi/56
        p.append(cyl("slat", (r-0.045)*math.cos(a), (r-0.045)*math.sin(a), 0.145, h-0.035, 0.006, M["rattan"], verts=6))
    p.append(cyl("vase", 0.12, 0.05, h, h+0.2, 0.055, M["pot"], r2=0.025))
    p.append(cyl("cup", -0.1, 0.12, h, h+0.08, 0.035, M["pot"]))
    p.append(box("bk", -0.2, -0.2, h, 0.05, 0.0, h+0.025, M["white"]))
    for i in range(7):
        a = i*0.9
        p.append(cyl("twig", 0.12+0.06*math.cos(a), 0.05+0.06*math.sin(a), h+0.2, h+0.42+0.04*math.sin(i), 0.003, M["oak"]))
        p.append(sphere("flw", 0.12+0.07*math.cos(a), 0.05+0.07*math.sin(a), h+0.42+0.04*math.sin(i), 0.025, M["linen"]))
    return item(name, p, col, loc)

def dressing(name, col, loc, rot):
    p = [box("top", -0.45, -0.22, 0.72, 0.45, 0.22, 0.75, M["white"], bevel=0.005),
         box("drw", -0.45, -0.22, 0.6, 0.45, 0.22, 0.72, M["white"])]
    for sx in (-1, 1):
        p.append(box("leg", sx*0.42-0.02, -0.02, 0, sx*0.42+0.02, 0.2, 0.6, M["white"]))
    p.append(box("mirror", -0.3, 0.2, 1.0, 0.3, 0.22, 1.9, M["mirror"]))
    p.append(cyl("jar", 0.25, 0.05, 0.75, 0.85, 0.035, M["pot"]))
    return item(name, p, col, loc, rot)

def stool(name, col, loc):
    p = [box("seat", -0.22, -0.17, 0.38, 0.22, 0.17, 0.46, M["fabric"], bevel=0.03, seg=3),
         box("base", -0.2, -0.15, 0, 0.2, 0.15, 0.38, M["white"])]
    return item(name, p, col, loc)

def rug(name, col, loc, rot, w, d):
    return item(name, [box("rug", -w/2, -d/2, 0, w/2, d/2, 0.012, M["rug"], bevel=0.004)], col, loc, rot)

def dining_table(name, col, loc, rot, w=1.4, d=0.8, h=0.75):
    p = [box("top", -w/2, -d/2, h-0.03, w/2, d/2, h, M["oak"], bevel=0.005)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(box("leg", sx*(w/2-0.08)-0.02, sy*(d/2-0.08)-0.02, 0, sx*(w/2-0.08)+0.02, sy*(d/2-0.08)+0.02, h-0.03, M["black"]))
    p.append(box("ap", -w/2+0.08, -d/2+0.07, h-0.1, w/2-0.08, d/2-0.07, h-0.03, M["black"]))
    p.append(cyl("vase", 0, 0, h, h+0.22, 0.06, M["pot"], r2=0.03))
    return item(name, p, col, loc, rot)

def chair(name, col, loc, rot):
    p = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(cyl("leg", sx*0.17, sy*0.17, 0, 0.45, 0.016, M["oak"], r2=0.012))
    p.append(box("seat", -0.23, -0.23, 0.43, 0.23, 0.23, 0.50, M["fabric_grey"], bevel=0.04, seg=4))
    p.append(box("back", -0.22, 0.16, 0.50, 0.22, 0.25, 0.86, M["fabric_grey"], bevel=0.04, seg=4))
    return item(name, p, col, loc, rot)

def bed(name, col, loc, rot, w=1.8, l=2.0):
    # headboard at +Y (back), foot towards -Y
    p = [box("frame", -w/2-0.06, -l/2, 0.05, w/2+0.06, l/2, 0.38, M["fabric_light"], bevel=0.04, seg=3),
         box("head", -w/2-0.08, l/2, 0.05, w/2+0.08, l/2+0.12, 1.15, M["fabric_light"], bevel=0.04, seg=3)]
    for i in range(6):
        for j in range(2):
            x0 = -w/2 - 0.06 + i*(w+0.12)/6
            z0 = 0.45 + j*0.35
            p.append(box("tuft", x0+0.01, l/2-0.04, z0, x0+(w+0.12)/6-0.01, l/2, z0+0.33, M["fabric_light"], bevel=0.035, seg=3))
    p.append(box("mat", -w/2, -l/2+0.02, 0.38, w/2, l/2-0.02, 0.58, M["linen"], bevel=0.04, seg=3))
    p.append(box("duvet", -w/2-0.05, -l/2+0.0, 0.40, w/2+0.05, l/2-0.55, 0.64, M["stripe"], bevel=0.06, seg=4))
    p.append(box("throw", -w/2-0.06, -l/2+0.1, 0.41, w/2+0.06, -l/2+0.55, 0.66, M["fabric_grey"], bevel=0.05, seg=3))
    for sx in (-1, 1):
        p.append(box("pil", sx*w/4-0.36, l/2-0.42, 0.58, sx*w/4+0.36, l/2-0.06, 0.78, M["fabric_grey"], subsurf=2))
        p.append(box("pil2", sx*w/4-0.3, l/2-0.5, 0.58, sx*w/4+0.3, l/2-0.32, 0.74, M["linen"], subsurf=2))
    return item(name, p, col, loc, rot)

def nightstand(name, col, loc, rot):
    p = [box("body", -0.25, -0.2, 0.25, 0.25, 0.2, 0.55, M["oak_pale"], bevel=0.008),
         box("drawer", -0.22, -0.205, 0.30, 0.22, -0.2, 0.47, M["oak_pale"])]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(cyl("leg", sx*0.2, sy*0.15, 0, 0.26, 0.018, M["oak_pale"], r2=0.012))
    return item(name, p, col, loc, rot)

LAMP_LIGHTS = []
def table_lamp(name, col, loc, z=0.55):
    p = [cyl("base", 0, 0, 0, 0.02, 0.07, M["oak_pale"]),
         cyl("stem", 0, 0, 0.02, 0.32, 0.01, M["chrome"]),
         cyl("shade", 0, 0, 0.30, 0.52, 0.16, M["shade"], r2=0.13)]
    o = item(name, p, col, (loc[0], loc[1], z))
    ld = bpy.data.lights.new(name + "_light", 'POINT'); ld.energy = 25; ld.color = (1, 0.75, 0.48); ld.shadow_soft_size = 0.08
    lo = bpy.data.objects.new(name + "_light", ld); C_LIGHT.objects.link(lo)
    lo.parent = o; lo.location = (0, 0, 0.40)
    LAMP_LIGHTS.append(lo)
    return o

def wardrobe(name, col, loc, rot, w, d=0.6, h=2.4, m=None):
    m = m or M["oak_pale"]
    p = [box("body", -w/2, -d/2, 0.0, w/2, d/2, h, m)]
    n = max(1, round(w / 0.5))
    for i in range(1, n):
        x = -w/2 + i*w/n
        p.append(box("gap", x-0.002, -d/2-0.003, 0.02, x+0.002, -d/2+0.001, h-0.02, M["grey_dark"]))
    for i in range(n):
        x = -w/2 + (i + (0.85 if i % 2 == 0 else 0.15))*w/n
        p.append(box("hd", x-0.008, -d/2-0.02, 0.9, x+0.008, -d/2, 1.3, M["black"]))
    return item(name, p, col, loc, rot)

def plant(name, col, loc, h=1.1):
    p = [cyl("pot", 0, 0, 0, 0.3, 0.16, M["pot"], r2=0.13),
         cyl("trunk", 0, 0, 0.3, h*0.8, 0.012, M["oak"])]
    import random
    rnd = random.Random(hash(name) & 0xffff)
    for i in range(140):
        a = rnd.uniform(0, 6.28); z = rnd.uniform(0.5, h); r = rnd.uniform(0.03, 0.22) * (1.1 - (z - 0.5) / h)
        lf = sphere("lf", 0, 0, 0, 1.0, M["leaf"])
        lf.scale = (0.045, 0.022, 0.006)
        lf.rotation_euler = (rnd.uniform(-0.8, 0.8), rnd.uniform(-0.8, 0.8), a)
        lf.location = (r*math.cos(a), r*math.sin(a), z)
        bake_xf(lf)
        p.append(lf)
    return item(name, p, col, loc)

def art(name, col, loc, rot, w=0.45, h=0.6):
    p = [box("fr", -w/2, -0.03, 0, w/2, 0, h, M["oak_pale"]),
         box("pic", -w/2+0.04, -0.032, 0.05, w/2-0.04, -0.03, h-0.05, M["art"])]
    return item(name, p, col, loc, rot)

def curtain(name, col, x0, y0, x1, y1, h=2.46, m=None, folds=14, amp=0.04):
    """wavy curtain panel between two plan points (metres)"""
    L = math.hypot(x1 - x0, y1 - y0)
    nx, nz = max(8, int(L * 40)), 2
    bm = bmesh.new()
    rows = []
    for k in range(nz):
        row = []
        for i in range(nx + 1):
            t = i / nx
            off = amp * math.sin(t * folds * 2 * math.pi)
            row.append(bm.verts.new((t * L, off, k * h)))
        rows.append(row)
    for i in range(nx):
        bm.faces.new((rows[0][i], rows[0][i+1], rows[1][i+1], rows[1][i]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for pp in me.polygons: pp.use_smooth = True
    me.materials.append(m or M["curtain"])
    o = _obj(name, me, tmp())
    sol = o.modifiers.new("Solid", 'SOLIDIFY'); sol.thickness = 0.01
    o.rotation_euler.z = math.atan2(y1 - y0, x1 - x0)
    o.location = (x0, y0, 0.03)
    for c in o.users_collection: c.objects.unlink(o)
    col.objects.link(o)
    return o

def curtain_set(prefix, col, x0, y0, x1, y1, inward):
    """sheer full width + two side drapes. inward = unit (dx,dy) pointing into the room"""
    ix, iy = inward
    curtain(prefix + "_voan", col, x0 + ix*0.12, y0 + iy*0.12, x1 + ix*0.12, y1 + iy*0.12, m=M["sheer"], folds=int(math.hypot(x1-x0, y1-y0)*5), amp=0.03)
    L = math.hypot(x1 - x0, y1 - y0); ux, uy = (x1 - x0)/L, (y1 - y0)/L
    pw = min(0.55, L * 0.2)
    for i, (a, b) in enumerate(((0, pw), (L - pw, L))):
        curtain(f"{prefix}_rem_{i+1}", col, x0 + ux*a + ix*0.2, y0 + uy*a + iy*0.2, x0 + ux*b + ix*0.2, y0 + uy*b + iy*0.2, folds=5, amp=0.05)
    box(prefix + "_ray", min(x0, x1) + ix*0.15 - 0.02, min(y0, y1) + iy*0.15 - 0.02, 2.485, max(x0, x1) + ix*0.15 + 0.02, max(y0, y1) + iy*0.15 + 0.02, 2.52, M["frame"], col)

# ---------------------------------------------------------------- place furniture
R = ROOMS
# Living
rug("Tham_phong_khach", R["Phong_khach"], (X(435), Y(690), 0), 0, 2.2, 2.6)
sofa("Sofa", R["Phong_khach"], (X(345) + 0.45, Y(690), 0), W_, w=1.95, d=0.88)
round_table("Ban_tra_tron", R["Phong_khach"], (X(450) + 0.07, Y(700), 0))
tv_console("Ke_TV_phong_khach", R["Phong_khach"], (X(595) - 0.22, Y(690), 0), E_, w=1.8)
tv("TV_phong_khach", R["Phong_khach"], (X(595) - 0.005, Y(690), 1.0), E_)
plant("Cay_canh_phong_khach", R["Phong_khach"], (X(570), Y(575), 0), 1.2)
art("Tranh_phong_khach", R["Phong_khach"], (X(338) + 0.005, Y(610), 1.35), W_)
curtain_set("Rem_phong_khach", R["Phong_khach"], X(372), Y(836), X(562), Y(836), (0, 1))

# Dining
dining_table("Ban_an", R["Phong_an"], (X(388), Y(412), 0), 0, w=1.4, d=0.8)
for i, (dx, dy, r) in enumerate([(-0.32, 0.58, S_), (0.32, 0.58, S_), (-0.32, -0.58, N_), (0.32, -0.58, N_)]):
    chair(f"Ghe_an_{i+1}", R["Phong_an"], (X(388) + dx, Y(412) + dy, 0), r)
art("Tranh_phong_an", R["Phong_an"], (X(332) + 0.005, Y(420), 1.3), W_, 0.5, 0.7)

# Kitchen
kx0, kx1 = X(193), X(458)
kp = [box("base", 0, -0.6, 0.1, kx1 - kx0, 0, 0.86, M["oak"]),
      box("plinth", 0.0, -0.55, 0, kx1 - kx0, 0, 0.1, M["grey_dark"]),
      box("top", 0, -0.62, 0.86, kx1 - kx0, 0, 0.9, M["stone"]),
      box("upper", 0, -0.35, 1.5, kx1 - kx0, 0, 2.3, M["white"]),
      box("splash", 0, -0.01, 0.9, kx1 - kx0, 0, 1.5, M["stone"])]
for i in range(1, int((kx1 - kx0) / 0.45)):
    xx = i * 0.45
    kp.append(box("gap", xx - 0.002, -0.603, 0.1, xx + 0.002, -0.598, 0.84, M["grey_dark"]))
    kp.append(box("gapu", xx - 0.002, -0.353, 1.5, xx + 0.002, -0.348, 2.3, M["grey_dark"]))
item("Tu_bep", kp, R["Bep"], (kx0, Y(125), 0), 0, bevel=0.003)   # mép sau áp tường, chạy từ vách sân phơi tới vách bếp
item("Bep_tu", [box("hob", -0.3, -0.25, 0, 0.3, 0.25, 0.01, M["screen"])], R["Bep"], (X(280), Y(155), 0.9))
item("Chau_rua", [box("rim", -0.4, -0.22, 0, 0.4, 0.22, 0.01, M["chrome"]),
                  cyl("faucet", 0, 0.18, 0.01, 0.32, 0.014, M["chrome"])], R["Bep"], (X(385), Y(155), 0.9))
item("Tu_lanh", [box("f", -0.38, -0.35, 0, 0.38, 0.35, 1.85, M["chrome"]),
                 box("gap", -0.002, -0.352, 0.05, 0.002, -0.348, 1.8, M["grey_dark"])], R["Bep"], (X(237), Y(290), 0), S_, bevel=0.01)
item("Quay_bar", [box("b", -1.12, -0.3, 0.1, 1.12, 0.3, 0.88, M["oak"]),
                  box("p", -1.1, -0.25, 0, 1.1, 0.25, 0.1, M["grey_dark"]),
                  box("t", -1.15, -0.35, 0.88, 1.15, 0.35, 0.92, M["stone"])], R["Bep"], (X(376), Y(290), 0), 0, bevel=0.004)

# Master bedroom
bed("Giuong_ngu_chinh", R["Ngu_chinh"], (X(60) + 1.1, Y(805), 0), W_, w=1.8, l=2.0)
nightstand("Tab_ngu_chinh_1", R["Ngu_chinh"], (X(60) + 0.25, Y(805) + 1.25, 0), W_)
nightstand("Tab_ngu_chinh_2", R["Ngu_chinh"], (X(60) + 0.25, Y(805) - 1.25, 0), W_)
table_lamp("Den_ngu_chinh_1", R["Ngu_chinh"], (X(60) + 0.25, Y(805) + 1.25))
table_lamp("Den_ngu_chinh_2", R["Ngu_chinh"], (X(60) + 0.25, Y(805) - 1.25))
tv_console("Ke_TV_ngu_chinh", R["Ngu_chinh"], (X(320) - 0.21, Y(810), 0), E_, w=1.5, d=0.4, m=M["oak_pale"])
tv("TV_ngu_chinh", R["Ngu_chinh"], (X(320) - 0.005, Y(810), 1.05), E_, w=1.2, h=0.7)
wardrobe("Tu_ao_ngu_chinh_1", R["Ngu_chinh"], (X(220) / 2 + X(68) / 2, Y(627) + 0.305, 0), N_, w=X(220) - X(68), m=M["oak_pale"])
wardrobe("Tu_ao_ngu_chinh_2", R["Ngu_chinh"], (X(60) + 0.3, Y(522), 0), W_, w=Y(475) - Y(570), m=M["oak_pale"])
curtain_set("Rem_ngu_chinh_duoi", R["Ngu_chinh"], X(92), Y(944), X(312), Y(944), (0, 1))
curtain_set("Rem_ngu_chinh_trai", R["Ngu_chinh"], X(60), Y(935), X(60), Y(712), (1, 0))

# Bedroom 2
bed("Giuong_ngu_2", R["Ngu_2"], (X(836) - 1.1, Y(705), 0), E_, w=1.6, l=2.0)
nightstand("Tab_ngu_2_1", R["Ngu_2"], (X(836) - 0.25, Y(705) + 1.15, 0), E_)
nightstand("Tab_ngu_2_2", R["Ngu_2"], (X(836) - 0.25, Y(705) - 1.15, 0), E_)
table_lamp("Den_ngu_2_1", R["Ngu_2"], (X(836) - 0.25, Y(705) + 1.15))
table_lamp("Den_ngu_2_2", R["Ngu_2"], (X(836) - 0.25, Y(705) - 1.15))
wardrobe("Tu_ao_ngu_2", R["Ngu_2"], (X(836) - 0.3, Y(480), 0), E_, w=Y(420) - Y(545), m=M["oak_pale"])
tv_console("Ke_TV_ngu_2", R["Ngu_2"], (X(607) + 0.21, Y(640), 0), W_, w=1.4, d=0.4, m=M["oak_pale"])
dressing("Ban_trang_diem_ngu_2", R["Ngu_2"], (X(607) + 0.23, Y(760), 0), W_)
stool("Ghe_dau_ngu_2", R["Ngu_2"], (X(607) + 0.42, Y(760), 0))   # đẩy vào gầm bàn trang điểm, không chạm giường
wardrobe("Tu_cao_ngu_2", R["Ngu_2"], (X(607) + 0.2, Y(812), 0), W_, w=0.4, d=0.4, h=1.9, m=M["oak_pale"])
tv("TV_ngu_2", R["Ngu_2"], (X(607) + 0.005, Y(640), 1.05), W_, w=1.2, h=0.7)
curtain_set("Rem_ngu_2_phai", R["Ngu_2"], X(836), Y(610), X(836), Y(828), (-1, 0))
curtain_set("Rem_ngu_2_duoi", R["Ngu_2"], X(672), Y(836), X(828), Y(836), (0, 1))

# Bathrooms
def toilet(name, col, loc, rot):
    p = [cyl("bowl", 0, -0.1, 0, 0.40, 0.19, M["ceramic"], r2=0.17),
         box("tank", -0.19, 0.05, 0.0, 0.19, 0.22, 0.75, M["ceramic"], bevel=0.03, seg=3),
         cyl("seat", 0, -0.1, 0.40, 0.43, 0.2, M["ceramic"])]
    return item(name, p, col, loc, rot)

def vanity(name, col, loc, rot, w=0.8):
    p = [box("cab", -w/2, -0.24, 0.35, w/2, 0.24, 0.82, M["oak"]),
         box("top", -w/2, -0.25, 0.82, w/2, 0.25, 0.86, M["stone"]),
         cyl("basin", 0, -0.02, 0.86, 0.98, 0.18, M["ceramic"], r2=0.2),
         cyl("tap", 0, 0.2, 0.86, 1.1, 0.012, M["chrome"]),
         box("mirror", -w/2+0.05, 0.22, 1.15, w/2-0.05, 0.25, 1.85, M["mirror"])]
    return item(name, p, col, loc, rot)

def shower(name, col, loc, rot, w, d):
    p = [box("tray", -w/2, -d/2, 0, w/2, d/2, 0.03, M["ceramic"]),
         box("glass", -w/2, -d/2, 0.03, w/2, -d/2+0.01, 2.0, M["glass"]),
         cyl("pipe", 0, d/2-0.05, 0.9, 2.05, 0.012, M["chrome"]),
         cyl("head", 0, d/2-0.2, 2.03, 2.06, 0.12, M["chrome"])]
    return item(name, p, col, loc, rot)

toilet("Bon_cau_WC_chinh", R["Tam_chinh"], (X(283), Y(380), 0), N_)
vanity("Lavabo_WC_chinh", R["Tam_chinh"], (X(207), Y(326) - 0.25, 0), N_, w=0.8)
shower("Cabin_tam_WC_chinh", R["Tam_chinh"], (X(113), Y(418), 0), W_, w=Y(372) - Y(462), d=X(165) - X(60))
toilet("Bon_cau_WC_2", R["Tam_2"], (X(836) - 0.3, Y(305), 0), E_)
vanity("Lavabo_WC_2", R["Tam_2"], (X(836) - 0.26, Y(368), 0), E_, w=0.6)
shower("Cabin_tam_WC_2", R["Tam_2"], (X(748), Y(168) - 0.6, 0), N_, w=X(800) - X(697), d=1.15)

# Yard / Loggia
_cua_mg = cyl("door", 0, 0, -0.01, 0.01, 0.17, M["glass"]); _cua_mg.rotation_euler.x = math.pi / 2
_cua_mg.location = (0, -0.3, 0.5); bake_xf(_cua_mg)
item("May_giat", [box("b", -0.3, -0.3, 0, 0.3, 0.3, 0.85, M["ceramic"], bevel=0.02), _cua_mg],
     R["San_phoi"], (X(160), Y(316) + 0.31, 0), S_)   # lưng áp tường WC, cửa lồng giặt quay ra sân phơi
item("Gian_phoi", [box("bar", -0.02, -0.7, 0, 0.02, 0.7, 0.03, M["chrome"])], R["San_phoi"], (X(120), Y(220), 2.4))
item("Cuc_nong_dieu_hoa", [box("b", -0.4, -0.15, 0, 0.4, 0.15, 0.55, M["ceramic"], bevel=0.01),
                           cyl("fan", 0.1, -0.15, 0.27, 0.28, 0.18, M["grey_dark"])], R["Lo_gia"], (X(610), Y(900), 0), E_)
plant("Cay_logia", R["Lo_gia"], (X(370), Y(915), 0), 0.9)

# ---------------------------------------------------------------- lighting (phương án V12)
# toạ độ đèn lấy từ bản "Mặt bằng đèn trần V12": u,v là pixel trên bản vẽ, 95.1 px = 1 m
def UV(u, v): return ((u - 183) / 95.1, (1337 - v) / 95.1)

C_DL = coll("Den_downlight_4000K", C_LIGHT)
C_SP = coll("Den_spot_3000K", C_LIGHT)
C_LED = coll("LED_hat_tran_3000K", C_LIGHT)
C_DEC = coll("Den_trang_tri_2700K", C_LIGHT)
C_OUT = coll("Den_lo_gia_3000K", C_LIGHT)
C_COVE = coll("Hoc_tran_thach_cao", C_ARCH)

def temp_light(ld, k):
    ld.use_temperature = True; ld.temperature = k; ld.color = (1, 1, 1)

def fixture(code, u, v, col, kind="down", k=4000, energy=55, angle=60, aim=None):
    x, y = UV(u, v)
    r_trim = 0.05 if kind != "wet" else 0.055
    parts = [cyl("trim", 0, 0, -0.004, 0.0, r_trim, M["white"], verts=32),
             cyl("refl", 0, 0, -0.0045, -0.004, r_trim - 0.012, M["reflector"], verts=32),
             cyl("lens", 0, 0, -0.005, -0.0045, 0.022 if kind != "wet" else 0.035, M["led_" + str(k)], verts=24)]
    o = item(f"{code}_{'Downlight' if kind in ('down', 'wet') else 'Spot'}", parts, col, (x, y, H))
    o.location.z = H - 0.005
    ld = bpy.data.lights.new(code + "_light", 'SPOT')
    temp_light(ld, k); ld.energy = energy
    ld.spot_size = math.radians(angle); ld.spot_blend = 0.35 if kind != "spot" else 0.2
    ld.shadow_soft_size = 0.02
    lo = bpy.data.objects.new(code + "_light", ld); col.objects.link(lo)
    lo.parent = o; lo.location = (0, 0, -0.012)
    if aim:
        d = Vector(aim) - Vector((x, y, H - 0.017))
        lo.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return o

# Downlight âm sâu 4000K (lối đi, phòng ngủ, bếp, WC)
for code, u, v in [("E1", 741, 432), ("E2", 741, 571), ("E3", 741, 750), ("K1", 444, 480), ("K2", 582, 480),
                   ("L3", 727, 1128), ("L4", 600, 829), ("L5", 720, 989),
                   ("M1", 442, 864), ("M3", 344, 1291), ("M4", 303, 987), ("M5", 303, 852), ("M6", 344, 1049),
                   ("N1", 971, 792), ("N2", 883, 884), ("N4", 984, 940), ("N5", 984, 1161),
                   ("W5", 426, 738), ("W6", 970, 620)]:
    fixture(code, u, v, C_DL, "down", 4000, 60, 60)
# Đèn cho khu ẩm 4000K
for code, u, v in [("U1", 255, 499), ("W2", 251, 714), ("W4", 1005, 492)]:
    fixture(code, u, v, C_DL, "wet", 4000, 45, 80)
# Spot chỉnh hướng 3000K: tranh, bàn trà, cuối giường
fixture("L1", 738, 889, C_SP, "spot", 3000, 70, 32, aim=(X(595) - 0.05, UV(738, 889)[1] - 0.1, 1.2))
fixture("L2", 642, 1036, C_SP, "spot", 3000, 60, 30, aim=(*UV(642, 1036), 0.45))
fixture("M2", 405, 1170, C_SP, "spot", 3000, 55, 34, aim=(UV(405, 1170)[0] - 0.6, UV(405, 1170)[1], 0.6))
fixture("N3", 891, 1052, C_SP, "spot", 3000, 55, 34, aim=(UV(891, 1052)[0] + 0.6, UV(891, 1052)[1], 0.6))
# Spotlight bồn rửa 3000K
fixture("W1", 359, 650, C_SP, "spot", 3000, 45, 30, aim=(X(207), Y(326) - 0.27, 0.86))
fixture("W3", 1053, 664, C_SP, "spot", 3000, 45, 30, aim=(X(836) - 0.28, Y(368), 0.86))

# Hốc trần hắt sáng gián tiếp: trần +2.650, đáy hốc +2.520
COVE_Z = 2.52
def cove(code, axis, a0, a1, wall, inward, energy_per_m=22):
    """axis 'x' or 'y' = direction of the strip; wall = coordinate of the wall face; inward = +1/-1"""
    w = 0.30
    w0, w1 = sorted((wall, wall + inward * w))
    l0, l1 = sorted((wall + inward * (w - 0.015), wall + inward * w))
    if axis == 'y':
        band = box(code + "_ban_ha_tran", w0, a0, COVE_Z, w1, a1, COVE_Z + 0.04, M["ceil"], C_COVE)
        lip = box(code + "_go_hoc", l0, a0, COVE_Z + 0.04, l1, a1, COVE_Z + 0.075, M["ceil"], C_COVE)
        cx, cy = wall + inward * 0.2, (a0 + a1) / 2
        sx, sy = 0.02, a1 - a0
        tilt = (0, inward * math.radians(35), 0)
    else:
        band = box(code + "_ban_ha_tran", a0, w0, COVE_Z, a1, w1, COVE_Z + 0.04, M["ceil"], C_COVE)
        lip = box(code + "_go_hoc", a0, l0, COVE_Z + 0.04, a1, l1, COVE_Z + 0.075, M["ceil"], C_COVE)
        cx, cy = (a0 + a1) / 2, wall + inward * 0.2
        sx, sy = a1 - a0, 0.02
        tilt = (-inward * math.radians(35), 0, 0)
    strip = box(code + "_day_LED", cx - sx / 2, cy - sy / 2, COVE_Z + 0.04, cx + sx / 2, cy + sy / 2, COVE_Z + 0.045, M["led_3000"], C_LED)
    ld = bpy.data.lights.new(code + "_LED", 'AREA'); ld.shape = 'RECTANGLE'
    ld.size = sx; ld.size_y = sy; ld.energy = energy_per_m * max(sx, sy); temp_light(ld, 3000)
    lo = bpy.data.objects.new(code + "_LED", ld); C_LED.objects.link(lo)
    lo.location = (cx, cy, COVE_Z + 0.05)
    lo.rotation_euler = (math.pi + tilt[0], tilt[1], 0)
    lo.visible_camera = False
    return band

cove("H1a", 'y', 1.76, 4.70, X(338), +1)
cove("H1b", 'x', X(338), 5.96, Y(836), +1)
cove("H2", 'y', 0.44, 2.60, X(60), +1)
cove("H3", 'y', 1.86, 3.89, X(836), -1)

# LED gầm tủ bếp 3000K
kl = X(458) - X(193) - 0.1
box("LED_gam_tu_bep_day", X(193) + 0.05, Y(125) - 0.33, 1.495, X(458) - 0.05, Y(125) - 0.31, 1.5, M["led_3000"], C_LED)
ld = bpy.data.lights.new("LED_gam_tu_bep", 'AREA'); ld.shape = 'RECTANGLE'; ld.size = kl; ld.size_y = 0.02
ld.energy = 14 * kl; temp_light(ld, 3000)
lo = bpy.data.objects.new("LED_gam_tu_bep", ld); C_LED.objects.link(lo)
lo.location = (X(193) + (X(458) - X(193)) / 2, Y(125) - 0.32, 1.49); lo.rotation_euler = (math.radians(-20), 0, 0)
lo.visible_camera = False

# Đèn thả bàn ăn P1 2700K
px_, py_ = UV(575, 710)
pd = item("P1_Den_tha_ban_an", [cyl("cord", 0, 0, 0.3, 1.0, 0.004, M["black"]),
                                cyl("cap", 0, 0, 0.98, 1.0, 0.05, M["white"]),
                                cyl("shade", 0, 0, 0, 0.30, 0.225, M["shade"], verts=64)], C_DEC, (px_, py_, H - 1.0))
ld = bpy.data.lights.new("P1_light", 'POINT'); ld.energy = 55; temp_light(ld, 2700); ld.shadow_soft_size = 0.1
lo = bpy.data.objects.new("P1_light", ld); C_DEC.objects.link(lo); lo.parent = pd; lo.location = (0, 0, 0.13)

# Lô-gia: B1 đèn tường hướng xuống, O1 đèn ốp trần
bx, by = UV(841, 1223)
b1 = item("B1_Den_tuong_lo_gia", [box("b", -0.06, -0.05, 0, 0.06, 0.0, 0.16, M["frame"]),
                                  box("l", -0.045, -0.052, 0.0, 0.045, -0.04, 0.01, M["led_3000"])], C_OUT, (bx, Y(850), 2.1), N_)
ld = bpy.data.lights.new("B1_light", 'SPOT'); ld.energy = 25; temp_light(ld, 3000); ld.spot_size = math.radians(90); ld.spot_blend = 0.5
lo = bpy.data.objects.new("B1_light", ld); C_OUT.objects.link(lo); lo.parent = b1; lo.location = (0, -0.04, -0.01)
ox, oy = UV(690, 1272)
o1 = item("O1_Den_op_tran_lo_gia", [cyl("body", 0, 0, 0, 0.06, 0.15, M["white"], verts=48),
                                    cyl("diff", 0, 0, -0.002, 0.0, 0.13, M["led_3000"], verts=48)], C_OUT, (ox, oy, H - 0.06))
ld = bpy.data.lights.new("O1_light", 'POINT'); ld.energy = 30; temp_light(ld, 3000); ld.shadow_soft_size = 0.12
lo = bpy.data.objects.new("O1_light", ld); C_OUT.objects.link(lo); lo.parent = o1; lo.location = (0, 0, -0.03)

# đèn bàn đầu giường 2700K (đã gắn theo tab đầu giường)
for o in LAMP_LIGHTS:
    temp_light(o.data, 2700); o.data.energy = 18
    for c in o.users_collection: c.objects.unlink(o)
    C_DEC.objects.link(o)

# phông nền thành phố về đêm (chỉ bật khi render buổi tối)
C_BG = coll("05_Phong_nen_dem")
city = bpy.data.materials.new("Thanh_pho_dem"); city.use_nodes = True
Nn = city.node_tree.nodes; Ll = city.node_tree.links
Nn.remove(Nn["Principled BSDF"])
tc = Nn.new("ShaderNodeTexCoord")
br = Nn.new("ShaderNodeTexBrick"); br.inputs["Scale"].default_value = 0.9; br.inputs["Mortar Size"].default_value = 0.12
br.inputs["Brick Width"].default_value = 1.6; br.inputs["Row Height"].default_value = 1.0
br.inputs["Color1"].default_value = (1, 0.7, 0.4, 1); br.inputs["Color2"].default_value = (0.0, 0.0, 0.0, 1)
br.inputs["Mortar"].default_value = (0, 0, 0, 1); br.inputs["Bias"].default_value = -0.55
Ll.new(tc.outputs["Object"], br.inputs["Vector"])
grad = Nn.new("ShaderNodeMix"); grad.data_type = 'RGBA'; grad.blend_type = 'ADD'; grad.inputs["Factor"].default_value = 1
grad.inputs[6].default_value = (0.004, 0.007, 0.018, 1)
Ll.new(br.outputs["Color"], grad.inputs[7])
em = Nn.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 0.35
Ll.new(grad.outputs[2], em.inputs["Color"])
Ll.new(em.outputs[0], Nn["Material Output"].inputs[0])
for nm, x0, y0, x1, y1 in (("Nam", -30, -26, 40, -25), ("Dong", 34, -30, 35, 40), ("Tay", -26, -30, -25, 40), ("Bac", -30, 35, 40, 36)):
    box("Nen_" + nm, x0, y0, -40, x1, y1, -2, city, C_BG)

# daylight
sun_d = bpy.data.lights.new("Mat_troi", 'SUN'); sun_d.energy = 5.0; sun_d.angle = math.radians(2)
sun_d.color = (1.0, 0.92, 0.82)
sun = bpy.data.objects.new("Mat_troi", sun_d); C_LIGHT.objects.link(sun)
sun.rotation_euler = (math.radians(58), 0, math.radians(28))

def window_fill(name, x0, y0, x1, y1, z0, z1, inward, power):
    ld = bpy.data.lights.new(name, 'AREA'); ld.shape = 'RECTANGLE'
    L = math.hypot(x1 - x0, y1 - y0)
    ld.size = L; ld.size_y = z1 - z0; ld.energy = power; ld.color = (0.92, 0.95, 1.0)
    o = bpy.data.objects.new(name, ld); C_LIGHT.objects.link(o)
    ix, iy = inward
    o.location = ((x0 + x1)/2 - ix*0.25, (y0 + y1)/2 - iy*0.25, (z0 + z1)/2)
    # area light emits along local -Z; rotate so -Z points inward
    d = Vector((ix, iy, 0))
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    o.visible_camera = False; o.visible_glossy = False
    return o

window_fill("AS_cua_logia", X(372), Y(836), X(562), Y(836), 0, 2.4, (0, 1), 450)
window_fill("AS_ngu_chinh_duoi", X(92), Y(944), X(312), Y(944), 0.35, 2.45, (0, 1), 320)
window_fill("AS_ngu_chinh_trai", X(60), Y(935), X(60), Y(712), 0.35, 2.45, (1, 0), 260)
window_fill("AS_ngu2_phai", X(836), Y(610), X(836), Y(828), 0.35, 2.45, (-1, 0), 260)
window_fill("AS_ngu2_duoi", X(672), Y(836), X(828), Y(836), 0.35, 2.45, (0, 1), 220)
window_fill("AS_san_phoi", X(60), Y(140), X(60), Y(310), 0.9, 2.5, (1, 0), 400)

world = bpy.data.worlds.new("Troi"); scene.world = world; world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.75, 0.82, 0.95, 1); bg.inputs["Strength"].default_value = 1.2

# ground outside
box("Mat_dat", -30, -30, -3.2, 40, 40, -3.0, mat("Dat", (0.35, 0.38, 0.33), 1.0))

# ---------------------------------------------------------------- cameras
def cam(name, loc, target, lens=20, ortho=None):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens; cd.clip_start = 0.05
    if ortho:
        cd.type = 'ORTHO'; cd.ortho_scale = ortho
    o = bpy.data.objects.new(name, cd); C_CAM.objects.link(o)
    o.location = loc
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return o

cx, cy = X(448), Y(535)
cam("Cam_Tong_the", (cx + 6, cy - 7.7, 17), (cx, cy + 1.0, 0), lens=50, ortho=19)
cam("Cam_Mat_bang", (cx, cy, 20), (cx, cy + 0.0001, 0), ortho=11.5)
cam("Cam_Phong_khach", (X(548), Y(805), 1.25), (X(410), Y(320), 1.1), lens=18)
cam("Cam_Ngu_chinh", (X(305), Y(648), 1.45), (X(110), Y(900), 0.95), lens=17)
cam("Cam_Bep_An", (X(560), Y(600), 1.5), (X(300), Y(200), 1.0), lens=18)
cam("Cam_Ngu_2", (X(718), Y(428), 1.3), (X(728), Y(836), 1.1), lens=17)
scene.camera = bpy.data.objects["Cam_Phong_khach"]

# ---------------------------------------------------------------- render settings
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 96
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 4
scene.cycles.glossy_bounces = 3
scene.cycles.transparent_max_bounces = 12
scene.render.resolution_x = 1600
scene.render.resolution_y = 900
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Base Contrast'
scene.view_settings.exposure = 0.0

bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print("SAVED", OUT, len(bpy.data.objects), "objects")

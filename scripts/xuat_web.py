"""Xuất file .blend sang bộ web 3D tương tác (three.js).
Chạy:  python xuat_web.py -- can_ho.blend cau_hinh_web.json thu_muc_web/
Tạo trong thu_muc_web/: can_ho.gltf.json (mô hình, buffer base64), canh.json (đèn + camera + cấu hình),
tex/ (texture thu nhỏ cho web), index.html + app.js (chép từ thư mục web_mau cạnh script nếu chưa có).
"""
import bpy, bmesh, sys, os, re, json, math, base64, struct, shutil
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
src, cfg_path, outdir = args[0], args[1], args[2]
os.makedirs(outdir, exist_ok=True)
CFG = json.load(open(cfg_path, encoding="utf-8"))
HERE = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.open_mainfile(filepath=src)

def t3(v): return [round(v[0], 4), round(v[2], 4), round(-v[1], 4)]   # Blender Z-up -> three Y-up
RULES = [(re.compile(p), r) for p, r in CFG["phong_theo_ten"]]
def room_of(name):
    for rx, r in RULES:
        if rx.search(name): return r
    return CFG.get("phong_mac_dinh", CFG["phong"][0]["id"])
B = CFG["bien"]
def zone_at(x, y):
    if x < B[0] or x > B[2] or y < B[1] or y > B[3]: return -1
    for z, r, *_ in CFG["vung"]:
        if r[0] <= x <= r[2] and r[1] <= y <= r[3]: return z
    return 0
def group_of(o): return o.users_collection[0].name

lights, canh_bao = [], []
for o in bpy.data.objects:
    if o.type != 'LIGHT': continue
    d = o.data; mw = o.matrix_world
    dirv = (mw.to_3x3() @ Vector((0, 0, -1))).normalized()
    e = dict(name=o.name, type=d.type, energy=d.energy, pos=t3(mw.translation), dir=t3(dirv),
             fixture=o.parent.name if o.parent else None, group=group_of(o))
    if d.type == 'SPOT': e.update(angle=round(d.spot_size / 2, 4), blend=round(d.spot_blend, 3))
    if d.type == 'AREA':
        e.update(sx=d.size, sy=d.size_y if d.shape in ('RECTANGLE', 'ELLIPSE') else d.size)
        e['xaxis'] = t3((mw.to_3x3() @ Vector((1, 0, 0))).normalized())
    if d.type == 'SUN': e['angle'] = d.angle
    e['kelvin'] = int(d.temperature) if getattr(d, "use_temperature", False) else 4000
    # vùng sáng: lấy điểm hơi lệch theo hướng chiếu (đèn cửa sổ AS_* đặt ngoài kính, LED hắt sát tường)
    p = mw.translation + dirv * (0.6 if o.name.startswith("AS_") else 0.15)
    e['zone'] = zone_at(p.x, p.y)
    if o.name.startswith('AS_') or d.type == 'SUN': e['day'] = True
    else:
        e['room'] = room_of(o.parent.name if o.parent else o.name)
        if e['room'] not in {r["id"] for r in CFG["phong"]}: canh_bao.append(f"{o.name}: phòng '{e['room']}' không có trong cấu hình")
        if e['zone'] < 0: canh_bao.append(f"{o.name}: nằm ngoài biên căn hộ")
    lights.append(e)
# đèn cùng phòng phải cùng vùng, nếu không web sẽ chiếu sai phòng
by_room = {}
for e in lights:
    if not e.get('day'): by_room.setdefault(e['room'], {}).setdefault(e['zone'], []).append(e['name'])
for r, zs in by_room.items():
    if len(zs) > 1: canh_bao.append(f"Phòng {r} có đèn ở nhiều vùng: {zs}. Sửa 'vung' hoặc 'phong_theo_ten'")

cams = []
for o in bpy.data.collections['04_Camera'].objects:
    mw = o.matrix_world; f = (mw.to_3x3() @ Vector((0, 0, -1))).normalized()
    cams.append(dict(name=o.name, pos=t3(mw.translation), dir=t3(f), fov=math.degrees(o.data.angle_y)))

# bỏ những gì web không cần
for o in list(bpy.data.objects):
    if o.type in ('LIGHT', 'CAMERA') or (o.users_collection and o.users_collection[0].name == '05_Phong_nen_dem'):
        bpy.data.objects.remove(o)
# gắn nhóm + UV hộp theo toạ độ thế giới (1 đơn vị UV = 1 m) để texture web lặp đúng kích thước
for o in bpy.data.objects:
    if o.type != 'MESH': continue
    o['nhom'] = group_of(o)
    p = o.users_collection[0]
    par = [c.name for c in bpy.data.collections if p.name in c.children]
    o['nhom_cha'] = par[0] if par else ''
    me = o.data
    if me.users > 1: o.data = me = me.copy()
    bm = bmesh.new(); bm.from_mesh(me)
    uv = bm.loops.layers.uv.verify()
    mw = o.matrix_world; n3 = mw.to_3x3()
    for f in bm.faces:
        n = (n3 @ f.normal); a = [abs(n.x), abs(n.y), abs(n.z)]; ax = a.index(max(a))
        for l in f.loops:
            w = mw @ l.vert.co
            l[uv].uv = (w.x, w.y) if ax == 2 else (w.x, w.z) if ax == 1 else (w.y, w.z)
    bm.to_mesh(me); bm.free()
    while len(me.uv_layers) > 1: me.uv_layers.remove(me.uv_layers[1 if me.uv_layers[0].active else 0])

glb = os.path.join(outdir, 'can_ho.glb')
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', export_apply=True,
    export_extras=True, export_cameras=False, export_lights=False, export_image_format='NONE',
    export_texcoords=True, export_normals=True, export_yup=True)

# GLB -> glTF JSON có buffer base64 (Artifact không nhận .glb nhị phân; app.js tự ghép lại GLB khi tải)
raw = open(glb, 'rb').read()
jl = struct.unpack_from('<I', raw, 12)[0]
gl = json.loads(raw[20:20 + jl])
bl = struct.unpack_from('<I', raw, 20 + jl)[0]
binc = raw[28 + jl:28 + jl + bl]
gl['buffers'][0]['uri'] = 'data:application/octet-stream;base64,' + base64.b64encode(binc).decode()
json.dump(gl, open(os.path.join(outdir, 'can_ho.gltf.json'), 'w'), separators=(',', ':'))
os.remove(glb)

json.dump(dict(cau_hinh=CFG, lights=lights, cams=cams), open(os.path.join(outdir, 'canh.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=0)

# texture web: thu nhỏ ảnh gỗ từ tex/ (cần Pillow); chép giao diện mẫu nếu thư mục web chưa có
tex_src = os.environ.get("TEX_DIR", os.path.join(os.path.dirname(os.path.abspath(src)), "tex"))
os.makedirs(os.path.join(outdir, 'tex'), exist_ok=True)
try:
    from PIL import Image
    for a, b, s in [("hardwood2_diffuse.jpg", "san_go.jpg", 1024), ("hardwood2_roughness.jpg", "san_go_rough.jpg", 512),
                    ("hardwood2_bump.jpg", "san_go_bump.jpg", 512), ("wood_grain.png", "van_go.jpg", 512)]:
        fa = os.path.join(tex_src, a)
        if os.path.exists(fa):
            im = Image.open(fa).convert("RGB"); im.thumbnail((s, s)); im.save(os.path.join(outdir, 'tex', b), quality=82)
        else: canh_bao.append(f"Thiếu texture {fa}")
except ImportError:
    canh_bao.append("Không có Pillow: cài 'pillow' hoặc tự chép texture web vào tex/ (san_go*.jpg, van_go.jpg)")
for f in ("index.html", "app.js"):
    dst = os.path.join(outdir, f); mau = os.path.join(HERE, "web_mau", f)
    if not os.path.exists(dst) and os.path.exists(mau): shutil.copy(mau, dst)

for c in canh_bao: print("CẢNH BÁO", c)
size = os.path.getsize(os.path.join(outdir, 'can_ho.gltf.json')) / 1e6
print(f"OK {len(lights)} đèn, {len(cams)} camera, mô hình {size:.1f} MB -> {outdir}")

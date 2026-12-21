"""Vẽ ngược model lên ảnh mặt bằng để soát lệch: tường (xám), nội thất (xanh), đèn (đỏ + mã).
Chạy: python doi_chieu_mat_bang.py -- can_ho.blend mat_bang.png ra.png PX_PER_M U0 V0
  với toạ độ ảnh: u = U0 + x*PX_PER_M,  v = V0 - y*PX_PER_M   (x, y mét trong Blender)
  (căn mẫu, bản đèn V12: 95.1 183 1337;  mặt bằng gốc: 83.333 48 958)"""
import bpy, sys
from mathutils import Vector
from PIL import Image, ImageDraw
a = sys.argv[sys.argv.index("--") + 1:]
blend, src, out, K, U0, V0 = a[0], a[1], a[2], float(a[3]), float(a[4]), float(a[5])
bpy.ops.wm.open_mainfile(filepath=blend)
im = Image.open(src).convert("RGB"); g = ImageDraw.Draw(im, "RGBA")
P = lambda x, y: (U0 + x * K, V0 - y * K)
def rect(o, fill, line, w=1):
    vs = [o.matrix_world @ Vector(c) for c in o.bound_box]
    x0, x1 = min(v.x for v in vs), max(v.x for v in vs); y0, y1 = min(v.y for v in vs), max(v.y for v in vs)
    (u0, v1), (u1, v0) = P(x0, y0), P(x1, y1)
    g.rectangle([u0, v0, u1, v1], fill=fill, outline=line, width=w)
D = bpy.data.collections
for o in D["Tuong"].objects: rect(o, (60, 60, 60, 90), (40, 40, 40, 255))
for c in D["02_Noi_that"].children:
    for o in c.objects:
        if o.parent is None and o.type == 'MESH': rect(o, (40, 120, 255, 35), (40, 90, 220, 200))
for o in bpy.data.objects:
    if o.type != 'LIGHT' or o.name.startswith("AS_") or o.data.type == 'SUN': continue
    p = o.matrix_world.translation; u, v = P(p.x, p.y)
    if o.data.type == 'AREA':
        rect(o, None, (230, 30, 30, 255), 3)
    g.ellipse([u - 9, v - 9, u + 9, v + 9], outline=(230, 30, 30, 255), width=3)
    g.text((u + 11, v - 18), o.name.split("_light")[0].split("_LED")[0], fill=(200, 0, 0, 255))
im.save(out); print("OK", out)

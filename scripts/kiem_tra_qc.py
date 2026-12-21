"""QC tự động cho file .blend căn hộ.  Chạy:  python kiem_tra_qc.py -- can_ho.blend
In ra danh sách LỖI (phải sửa) và CẢNH BÁO (xem lại bằng mắt). Thoát mã 1 nếu có lỗi."""
import bpy, sys
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath=sys.argv[sys.argv.index("--") + 1])
D = bpy.data; err, warn = [], []
def bb(o):
    vs = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return [min(v[i] for v in vs) for i in range(3)], [max(v[i] for v in vs) for i in range(3)]
def inside(p, b, m=0.0): return all(b[0][i] + m < p[i] < b[1][i] - m for i in range(3))
def col(name): return D.collections.get(name)

# 1. cấu trúc collection bắt buộc
for c in ["01_Kien_truc", "Tuong", "San", "Tran", "Cua_va_Cua_so", "02_Noi_that", "03_Den", "04_Camera", "05_Phong_nen_dem"]:
    if not col(c): err.append(f"Thiếu collection {c}")
walls = list(col("Tuong").objects) if col("Tuong") else []
floor = [o for o in (col("San").objects if col("San") else []) if o.type == 'MESH']
ceil_z = max(bb(o)[0][2] for o in col("Tran").objects) if col("Tran") and col("Tran").objects else 2.65
fb = (bb(floor[0])[0], bb(floor[0])[1]) if floor else None
real_walls = [w for w in walls if not w.name.startswith("Len_chan")]

# 2. đèn: trong căn hộ, không kẹt trong tường, dưới trần, có nhiệt độ màu, công suất > 0
codes = {}
for o in D.objects:
    if o.type != 'LIGHT': continue
    d = o.data; p = o.matrix_world.translation
    if d.type == 'SUN' or o.name.startswith("AS_"):
        continue
    if d.energy <= 0: err.append(f"Đèn {o.name} công suất 0")
    if not getattr(d, "use_temperature", False): warn.append(f"Đèn {o.name} chưa đặt nhiệt độ màu (K)")
    if fb and not (fb[0][0] < p.x < fb[1][0] and fb[0][1] < p.y < fb[1][1]): err.append(f"Đèn {o.name} nằm ngoài mặt sàn {tuple(round(v,2) for v in p)}")
    if p.z > ceil_z + 0.01: err.append(f"Đèn {o.name} cao hơn trần ({p.z:.2f} > {ceil_z:.2f})")
    for w in real_walls:
        if inside(p, bb(w), 0.005): err.append(f"Đèn {o.name} kẹt trong tường {w.name}")
    code = o.name.split("_")[0]
    codes.setdefault(code, []).append(o.name)
for c, ns in codes.items():
    if len(ns) > 1 and c not in ("Den", "LED", "AS"): warn.append(f"Mã đèn {c} dùng cho nhiều đèn: {ns}")

# 3. nội thất: mỗi món 1 object gốc, origin ở đáy, không xuyên tường
furn = [o for c in (col("02_Noi_that").children if col("02_Noi_that") else []) for o in c.objects if o.parent is None and o.type == 'MESH']
if not furn: err.append("Không có nội thất trong 02_Noi_that/*")
for o in furn:
    lo, hi = bb(o)
    if abs(lo[2] - o.matrix_world.translation.z) > 0.03 and not any(k in o.name for k in ("Rem", "Tranh", "Den", "Tivi", "Tu_bep_tren", "Ke")):
        warn.append(f"{o.name}: origin không ở đáy (đáy {lo[2]:.2f}, origin {o.matrix_world.translation.z:.2f})")
    for w in real_walls:
        wl, wh = bb(w)
        ov = [min(hi[i], wh[i]) - max(lo[i], wl[i]) for i in range(3)]
        if min(ov) > 0.04 and (ov[0] * ov[1]) > 0.01:
            warn.append(f"{o.name} xuyên tường {w.name} ~{min(ov[0], ov[1])*100:.0f} cm")

# 3b. nội thất chồng lên nhau (bỏ qua thảm, rèm, đồ đặt lên đồ khác)
BO_QUA = ("Tham", "Rem", "Den", "Tranh", "TV", "Tivi", "Bep_tu", "Chau_rua", "Cay", "Binh", "Goi")
fb_ = [(o, bb(o)) for o in furn if not any(k in o.name for k in BO_QUA)]
for i in range(len(fb_)):
    for j in range(i + 1, len(fb_)):
        (a, (al, ah)), (b, (bl, bh)) = fb_[i], fb_[j]
        if {a.name[:3], b.name[:3]} == {"Ban", "Ghe"} and min(ah[2], bh[2]) < 0.9: continue  # ghế đẩy vào gầm bàn
        ov = [min(ah[k], bh[k]) - max(al[k], bl[k]) for k in range(3)]
        if min(ov) > 0.05: warn.append(f"{a.name} chồng lên {b.name} ({ov[0]*100:.0f}x{ov[1]*100:.0f} cm)")

# 4. camera: trong căn hộ, không trong tường (trừ camera tổng thể/mặt bằng)
for o in (col("04_Camera").objects if col("04_Camera") else []):
    p = o.matrix_world.translation
    if o.data.type == 'ORTHO' or p.z > ceil_z: continue
    for w in real_walls:
        if inside(p, bb(w)): err.append(f"Camera {o.name} nằm trong tường {w.name}")
    if not (0.9 < p.z < 1.8): warn.append(f"Camera {o.name} cao {p.z:.2f} m (nên 1.1–1.6)")

# 5. ngày/đêm: phải có mặt trời + đèn cửa sổ AS_* + phông nền đêm
if not any(o.type == 'LIGHT' and o.data.type == 'SUN' for o in D.objects): err.append("Thiếu đèn mặt trời (ban ngày)")
if not any(o.name.startswith("AS_") for o in D.objects): warn.append("Không có đèn cửa sổ AS_* — ảnh ban ngày sẽ tối")
if bpy.context.scene.render.engine != 'CYCLES': warn.append("Engine không phải Cycles")

n_light = sum(o.type == 'LIGHT' for o in D.objects)
print(f"== QC: {len(D.objects)} object, {n_light} đèn, {len(furn)} món nội thất, {len(walls)} tường ==")
for e in err: print("LỖI     ", e)
for w in warn: print("CẢNH BÁO", w)
print("KẾT QUẢ:", "ĐẠT" if not err else f"{len(err)} LỖI")
sys.exit(1 if err else 0)

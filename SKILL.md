---
name: can-ho-3d-anh-sang
description: Dựng căn hộ 3D từ ảnh mặt bằng, bố trí đèn, render ban ngày và ban đêm bằng Blender, rồi xuất bản web 3D tương tác (bật tắt đèn, đi bộ, ngày đêm). Dùng khi người dùng gửi mặt bằng căn hộ và muốn mô hình 3D, phương án chiếu sáng, phối cảnh hay căn hộ 3D xem trên web.
---

# Căn hộ 3D có ánh sáng: từ mặt bằng đến web tương tác

Quy trình 6 bước, mỗi bước có một cổng QC. Không sang bước sau khi bước trước chưa đạt.

```
Mặt bằng ──► 1 Đọc toạ độ ──► 2 Dựng .blend ──► 3 Bố trí đèn ──► 4 QC ──► 5 Render ngày/đêm ──► 6 Web 3D
                                                   ▲                │
                                                   └──── sửa ◄──────┘
```

## Bộ script

Tìm bộ script theo thứ tự: `/mnt/project-files/skill-can-ho-3d/` → thư mục người dùng chỉ ra →
file `skill-can-ho-3d.zip` người dùng tải lên. Không có thì hỏi người dùng gửi zip, đừng viết lại từ đầu.

| File | Việc |
|---|---|
| `scripts/luoi_toa_do.py` | Phủ lưới pixel lên ảnh mặt bằng để đọc toạ độ tường, cửa, đèn |
| `scripts/dung_can_ho.py` | Mẫu dựng toàn bộ căn hộ (tường, cửa, sàn, trần, nội thất, đèn, camera, nền đêm, mặt trời) |
| `scripts/kiem_tra_qc.py` | QC tự động file .blend (đèn kẹt tường, nội thất xuyên tường/chồng nhau, camera…) |
| `scripts/doi_chieu_mat_bang.py` | Vẽ ngược tường, nội thất, đèn của model lên ảnh mặt bằng để soát lệch bằng mắt |
| `scripts/render_ngay_dem.py` | Render 1 camera, chế độ `day` hoặc `night` |
| `scripts/xuat_web.py` | Xuất .blend + `cau_hinh_web.json` thành bộ web three.js |
| `scripts/web_mau/` | `index.html` + `app.js` giao diện web dùng chung cho mọi căn |
| `mau/cau_hinh_web.json` | Cấu hình web mẫu (vùng, phòng, kịch bản đèn, góc nhìn) |
| `tex/` | Texture gỗ (hardwood2_*, wood_grain) |

## Môi trường

```bash
uv venv -p 3.11 /tmp/bv && VIRTUAL_ENV=/tmp/bv uv pip install bpy==5.0.1 pillow
PY=/tmp/bv/bin/python      # mọi script Blender chạy bằng: $PY script.py -- tham_so...
```
- Làm việc trong thư mục nháp (`/tmp/ch/`), chép `scripts/` và `tex/` vào, chỉ chép kết quả cuối về `/mnt/project-files/<du-an>/`.
- Đừng đặt tên script trùng module chuẩn Python (`inspect.py`, `json.py`…): bpy sẽ hỏng khi import.
- Máy chỉ có CPU vài nhân: render thử ở 25–30 % độ phân giải, 16 spp (vài giây/ảnh); ảnh chốt 1920×1080, 96–128 spp (~10–30 phút/ảnh). Chạy render dài ở chế độ nền.

## Bước 1. Đọc mặt bằng

1. Xem ảnh mặt bằng. Ghi: kích thước phủ bì (mm), chiều cao trần, các phòng, cửa đi (chiều mở), cửa sổ, lô-gia.
2. `$PY scripts/luoi_toa_do.py mat_bang.png luoi.png 20 [x0 y0 x1 y1]` rồi xem `luoi.png` (cắt từng vùng nếu ảnh lớn) để đọc toạ độ pixel góc tường, mép cửa.
3. Tỷ lệ: `S = chiều rộng thật (m) / số pixel chiều rộng tường ngoài`. Kiểm tra lại bằng chiều kia (sai < 1 %).
   Gốc: `X(px) = (px - px_mép_trái) * S`, `Y(py) = (py_mép_dưới - py) * S` (trục y Blender hướng lên trên ảnh).
4. Hỏi người dùng nếu thiếu: chiều cao trần, phong cách/vật liệu, nội thất bắt buộc. Nếu họ đã có bản bố trí đèn thì dùng bản đó, không tự nghĩ phương án khác.

## Bước 2. Dựng file .blend

Chép `dung_can_ho.py` thành script của căn mới, chỉ sửa các khối `[SỬA THEO CĂN]` (xem đầu file). Giữ các hàm dựng sẵn: `box`, `cyl`, `item`, `build_door/window/slider`, `sofa`, `bed`, `wardrobe`, `curtain_set`, `fixture`, `cove`, `window_fill`, `cam`…

Quy ước bắt buộc (web và QC dựa vào đây):
- Collection: `01_Kien_truc/{Tuong, San, Tran, Cua_va_Cua_so, Hoc_tran_thach_cao}`, `02_Noi_that/<Phòng>`, `03_Den/<nhóm theo loại + nhiệt độ màu>`, `04_Camera`, `05_Phong_nen_dem`.
- Mỗi món nội thất = 1 object (dùng `item()`), origin ở đáy-giữa; cửa đi `<tên>_canh` có origin ở bản lề (web cho bấm mở cửa).
- `item(name, parts, col, loc, rot)`: các phần dựng theo toạ độ cục bộ rồi **cộng thêm `loc`**, không tự canh giữa. Phần dựng từ 0 → L thì `loc` là mép trái, không phải tâm (lỗi tủ bếp đã gặp).
- Hướng: mặt trước đồ vật quay về −Y cục bộ; `rot`: lưng hướng Bắc `N_=0`, Nam `S_=π`, Đông `E_=-π/2`, Tây `W_=π/2`. Đồ áp tường: lưng quay vào tường.
- Tên tiếng Việt không dấu, nối bằng `_` (`Tu_ao_ngu_chinh_1`).
- Vật liệu cần trông thật: gỗ dùng texture ảnh (`tex/`), gạch có ron, rèm voan trong mờ, kính, inox; trần thạch cao trắng ấm, tường trắng kem.

Chạy: `$PY dung_can_ho.py -- /tmp/ch/can_ho.blend` (vài giây).

## Bước 3. Bố trí đèn

Nếu người dùng chưa có phương án, đề xuất theo 3 lớp sáng rồi xin chốt trước khi render:
- **Nền**: downlight âm trần 4000 K (lối đi, bếp, WC, phòng ngủ), khoảng cách 1,2–1,8 m, cách tường ≥ 0,5 m; khu ẩm dùng loại chống ẩm.
- **Nhấn**: spot chỉnh hướng 3000 K rọi tranh, bàn trà, cuối giường, lavabo (`aim=` toạ độ điểm rọi).
- **Không khí**: LED hắt trần 3000 K trong hốc thạch cao (`cove`, đáy hốc thấp hơn trần ~13 cm), LED gầm tủ bếp 3000 K, đèn thả bàn ăn và đèn bàn đầu giường 2700 K, đèn lô-gia 3000 K.
- Mỗi đèn có **mã** (E1, K1, L2, H1a…) và mã chính là đầu tên object (`L2_Spot`, `L2_light`). Toạ độ đèn lấy từ bản mặt bằng đèn bằng hàm quy đổi riêng (`UV(u, v)`), vì ảnh bản đèn thường có tỷ lệ khác ảnh mặt bằng.
- Công suất tham khảo (Cycles, W): downlight 55–60, chống ẩm 45, spot 45–70, LED hắt 22 W/m, gầm tủ 14 W/m, đèn thả 55, đèn bàn 18. Luôn bật `use_temperature`.
- Ban ngày: mặt trời `Mat_troi` + đèn vùng `AS_*` đặt ngay ngoài mỗi cửa sổ, chiếu vào trong (`window_fill`).
- Nền đêm: hộp phát sáng thành phố trong `05_Phong_nen_dem`, chỉ bật khi render đêm.

## Bước 4. QC (bắt buộc trước khi render)

1. `$PY scripts/kiem_tra_qc.py -- can_ho.blend` → phải **ĐẠT** (không có LỖI). Đọc từng CẢNH BÁO:
   xuyên tường > 4 cm hay đồ chồng lên nhau (trừ ghế trong gầm bàn) là lỗi đặt đồ thật, sửa toạ độ rồi chạy lại.
2. `$PY scripts/doi_chieu_mat_bang.py -- can_ho.blend mat_bang_den.png doi_chieu.png PX_PER_M U0 V0`, xem ảnh:
   tường xám phải trùng tường vẽ, khung xanh nội thất nằm đúng chỗ, vòng đỏ đèn trùng ký hiệu đèn. Làm cho cả ảnh mặt bằng gốc.
3. Render thử từng camera ở 30 %, 16 spp, cả `day` và `night`, xem bằng mắt: đồ có chắn cửa đi không, tủ có áp tường không, đèn có tối/cháy sáng không, có vật thể lơ lửng không.
4. Kể với người dùng những lỗi đã sửa ở bước này.

Lỗi đã gặp ở căn mẫu (soát lại mỗi lần): tủ bếp lệch 1,6 m chắn cửa chính và cách tường 30 cm; tủ áo xuyên vách 7 cm; máy giặt quay ngược, cửa lồng nằm ngang; ghế đôn đâm vào giường; đường dẫn texture tuyệt đối làm script không chạy ở máy khác.

## Bước 5. Render ngày và đêm

```bash
# render_ngay_dem.py -- file.blend CAMERA ra.png SPP PHAN_TRAM day|night [RONG CAO] [EXPOSURE] [WB_K]
$PY scripts/render_ngay_dem.py -- can_ho.blend Cam_Phong_khach r/Phong_khach_dem.png 128 100 night 1920 1080 0 4300
$PY scripts/render_ngay_dem.py -- can_ho.blend Cam_Phong_khach r/Phong_khach_ngay.png 96 100 day 1920 1080
```
- `night`: tắt mặt trời và `AS_*`, nền trời xanh thẫm, look AgX Medium High Contrast, cân bằng trắng 4300 K (ấm vừa). Tối quá thì exposure +0.3 đến +0.6.
- `day`: tắt phông nền đêm. Camera tổng thể và mặt bằng tự ẩn trần.
- Camera chuẩn: `Cam_Tong_the` (phối cảnh từ trên), `Cam_Mat_bang` (trực giao), mỗi phòng chính 1 camera cao 1,25–1,5 m, ống kính 17–20 mm.
- Người dùng ưu tiên cảnh đêm làm nổi ánh sáng: làm đủ ảnh đêm trước, ảnh ngày sau. Xuất JPG chất lượng 90 để gửi (PNG 4 MB/ảnh).

## Bước 6. Căn hộ 3D tương tác trên web

1. Chép `mau/cau_hinh_web.json` rồi sửa cho căn mới:
   - `bien`, `tam`: biên và tâm căn hộ (m, toạ độ Blender).
   - `vung`: hình chữ nhật từng phòng kín (ngủ, WC, lô-gia…); mọi chỗ khác là vùng 0 (khu chung). Đèn chỉ chiếu trong vùng của nó nên ánh sáng không xuyên tường.
   - `phong`: id, tên hiển thị, `c` = toạ độ đặt nhãn. `phong_theo_ten`: regex tên đèn → id phòng.
   - `nhom_den` (tên collection đèn → nhãn), `mo_ta_den`, `nhan_den`, `kich_ban` (Đầy đủ, Tiếp khách, Ăn tối, Xem phim, Đêm khuya, Tắt hết), `goc_nhin` (tên camera).
2. `$PY scripts/xuat_web.py -- can_ho.blend cau_hinh_web.json web/` → `can_ho.gltf.json`, `canh.json`, `tex/`, `index.html`, `app.js`.
   Phải không có CẢNH BÁO nào (đặc biệt "Phòng … có đèn ở nhiều vùng": sửa `vung` hoặc `phong_theo_ten`).
3. Thử trên Chrome không giao diện: phục vụ `web/` bằng `python3 -m http.server`, cài `three@0.170.0` + `puppeteer-core` bằng npm, đổi importmap sang bản three cục bộ (cdn.jsdelivr.net có thể bị chặn), mở với `--use-angle=swiftshader`, đợi `window.__app`, rồi chụp các góc qua `__app.goView(__app.VIEWS[i]); __app.finish(); __app.render()`. Không có lỗi console (trừ favicon 404), đủ số đèn, ngày/đêm và kịch bản đều đổi được.
4. Đăng thành Artifact bằng `publish_files` (index.html, app.js, canh.json, can_ho.gltf.json, tex/*). Artifact không nhận `.glb` nên mô hình để dạng glTF JSON base64, `app.js` tự ghép lại GLB khi tải. Cập nhật thì dùng lại slug cũ.

Web có: toàn cảnh xoay/phóng, đi bộ WASD (bấm sàn để đi tới, có phím ảo trên điện thoại), ngày/đêm, kịch bản đèn, bật tắt theo loại/phòng/từng đèn, chỉnh độ sáng từng phòng, bấm đèn để bật tắt, bấm cửa để mở, hiện mã đèn, AO, phơi sáng, hào quang.

## Bàn giao

Đặt ở `/mnt/project-files/<du-an>/`: `can_ho_3d.blend`, script dựng riêng của căn, `render/` (ảnh ngày + đêm từng phòng, tổng thể, mặt bằng đèn), `web/`, link Artifact.
Trả lời người dùng ngắn: ảnh đêm nổi bật nhất kèm link web, danh sách lỗi QC đã sửa, việc còn chờ họ chốt.
Ghi vào bộ nhớ dự án: đường dẫn file, tỷ lệ quy đổi, phương án đèn đã chốt, slug Artifact.

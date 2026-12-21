# LYK skill căn hộ 3D

Skill cho Claude: từ **ảnh mặt bằng căn hộ** dựng ra **mô hình 3D trong Blender**, **bố trí đèn**, **render phối cảnh ban ngày và ban đêm**, rồi xuất thành **căn hộ 3D xem trên web** (bật tắt từng đèn, đi bộ trong nhà, chuyển ngày đêm).

## Skill làm được gì

1. Đọc mặt bằng (kích thước, phòng, cửa, cửa sổ) và quy ra toạ độ.
2. Dựng file `.blend`: tường, cửa, sàn, trần, hốc trần, nội thất (mỗi món là một vật thể riêng, kéo dời được).
3. Bố trí đèn theo bản thiết kế đèn có sẵn (downlight, spot, LED hắt trần, đèn thả, đèn bàn…).
4. Tự kiểm tra lỗi (đèn kẹt tường, nội thất xuyên tường, chồng nhau…) và đối chiếu lại với mặt bằng.
5. Render ảnh phối cảnh ban ngày và ban đêm.
6. Xuất bản web 3D tương tác để gửi khách xem trên điện thoại hoặc máy tính.

## Cài đặt vào Claude

1. Tải skill về: bấm nút xanh **Code** → **Download ZIP** ở đầu trang này.
2. Vào [claude.ai](https://claude.ai) → **Settings (Cài đặt)** → **Capabilities** → mục **Skills** → **Upload skill**, chọn file ZIP vừa tải.
   (Nếu Claude báo lỗi, giải nén ZIP rồi nén lại sao cho thư mục gốc chứa ngay `SKILL.md`.)
3. Bật skill vừa thêm.

Với Claude Code: chép cả thư mục này vào `~/.claude/skills/lyk-skill-can-ho-3d/`.

## Cách dùng

Mở một cuộc trò chuyện mới với Claude, gửi kèm:

- **Ảnh mặt bằng** căn hộ (càng rõ nét càng tốt, có ghi kích thước).
- **Chiều cao trần** (ví dụ 2.650 mm).
- **Bản bố trí đèn** nếu đã có.
- Phong cách và vật liệu mong muốn (ví dụ: tối giản ấm, sàn gỗ sồi, tường trắng kem).

Ví dụ câu lệnh:

> Dựng căn hộ 3D từ mặt bằng này, trần cao 2.650, bố trí đèn theo bản đèn đính kèm, render phòng khách và phòng ngủ ban đêm, rồi làm bản web 3D cho khách xem.

Claude sẽ làm lần lượt từng bước, kiểm tra lỗi ở mỗi bước, và gửi lại file `.blend`, ảnh render và link web 3D.

## Lưu ý

- Mỗi ảnh render chất lượng cao mất khoảng 10–30 phút, Claude sẽ render thử bản nhỏ trước để duyệt góc và ánh sáng.
- Mặt bằng mờ hoặc thiếu kích thước thì Claude sẽ hỏi lại; trả lời đủ để model khớp với thực tế.

## Bên trong có gì

| Thư mục / file | Nội dung |
|---|---|
| `SKILL.md` | Hướng dẫn quy trình 6 bước cho Claude |
| `scripts/` | Script Blender: dựng căn hộ, kiểm tra lỗi, đối chiếu mặt bằng, render, xuất web |
| `scripts/web_mau/` | Giao diện web 3D dùng chung |
| `mau/cau_hinh_web.json` | Cấu hình web mẫu (phòng, kịch bản đèn, góc nhìn) |
| `tex/` | Texture vân gỗ |

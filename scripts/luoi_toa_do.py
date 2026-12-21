"""Phủ lưới toạ độ pixel lên ảnh mặt bằng để đọc vị trí tường, cửa, đèn.
Chạy: python luoi_toa_do.py mat_bang.png ra.png [buoc=50] [x0 y0 x1 y1 (vùng cắt)]
Vạch đậm mỗi 5 bước, có ghi số pixel. Mở ảnh ra.png, đọc toạ độ góc tường, rồi ghi vào bảng WALLS/OPEN."""
import sys
from PIL import Image, ImageDraw
src, out = sys.argv[1], sys.argv[2]
step = int(sys.argv[3]) if len(sys.argv) > 3 else 50
im = Image.open(src).convert("RGB")
if len(sys.argv) > 7: im = im.crop(tuple(int(v) for v in sys.argv[4:8]))
ox, oy = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 7 else (0, 0)
g = ImageDraw.Draw(im, "RGBA"); W, H = im.size
for x in range(0, W, step):
    strong = ((x + ox) // step) % 5 == 0
    g.line([(x, 0), (x, H)], fill=(255, 0, 0, 140 if strong else 50), width=1)
    if strong: g.text((x + 2, 2), str(x + ox), fill=(200, 0, 0, 255)); g.text((x + 2, H - 12), str(x + ox), fill=(200, 0, 0, 255))
for y in range(0, H, step):
    strong = ((y + oy) // step) % 5 == 0
    g.line([(0, y), (W, y)], fill=(0, 0, 255, 140 if strong else 50), width=1)
    if strong: g.text((2, y + 2), str(y + oy), fill=(0, 0, 200, 255)); g.text((W - 40, y + 2), str(y + oy), fill=(0, 0, 200, 255))
im.save(out); print("OK", out, im.size)

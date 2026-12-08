"""
quicktest.py — chỗ để bạn sửa thử code rồi bấm ▶ (hoặc F5) là chạy.
Không cần argument dòng lệnh, không cần terminal.

Đặt breakpoint ở bất kỳ dòng nào rồi F5 để xem biến.
"""

import cv2

import alpr_core as core

# ---------------------------------------------------------------------------
# 1. ĐỔI ĐƯỜNG DẪN ẢNH CỦA BẠN Ở ĐÂY (dùng / hay \\ đều được trên Windows)
# ---------------------------------------------------------------------------
IMAGE = "sample1.jpg"

# 2. Thử tinh chỉnh ngưỡng ngay tại đây
MIN_DET = 0.35      # detector phải tin >= mức này mới nhận
MIN_TEXT = 0.50     # OCR phải tin >= mức này mới trả kết quả

print(f"Đang đọc: {IMAGE}")
img = core.read_image(IMAGE)
print(f"Kích thước ảnh: {img.shape[1]}x{img.shape[0]} px")

plates = core.recognize(img, min_det=MIN_DET, min_text=MIN_TEXT)
print(f"Tìm thấy {len(plates)} biển\n")

for i, p in enumerate(plates, 1):
    print(f"--- Biển #{i} ---")
    print(f"  Đọc được   : {p.text_display}   (raw: {p.text})")
    print(f"  Đúng format: {p.is_vietnam_format}")
    print(f"  Tỉnh       : {p.province or 'không xác định'}")
    print(f"  Series/số  : {p.series} / {p.number}")
    print(f"  Loại nền   : {p.background}")
    print(f"  Score OCR  : {p.score}   (det: {p.det_conf})")
    print(f"  Box        : {p.box}")
    print(f"  Điểm từng ký tự: {p.char_scores}")

if not plates:
    print("Không thấy biển nào. Thử:")
    print("  - ảnh gần biển hơn, sáng hơn, ít nhoè")
    print("  - hạ MIN_DET xuống 0.2 và MIN_TEXT xuống 0.3")
    print("  - đổi detector sang 'yolo-v9-s-608-license-plate-end2end' trong alpr_core.py")

# ---------------------------------------------------------------------------
# 3. Lưu ảnh đã vẽ box để xem bằng mắt
# ---------------------------------------------------------------------------
out_path = "out/quicktest_result.jpg"
import os
os.makedirs("out", exist_ok=True)
cv2.imwrite(out_path, core.annotate(img, plates))
print(f"\nẢnh đã vẽ box: {out_path}  (mở file này trong VS Code để xem)")

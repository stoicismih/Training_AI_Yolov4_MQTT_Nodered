# ALPR self-host — thay thế api.platerecognizer.com

Được rồi, **hoàn toàn tự code được** và không cần token của ai. Gói này là engine
nhận diện biển số chạy **local (ONNX + CPU)**, tự tải model ~10MB về lần đầu, sau đó
offline 100% — không quota, không tính tiền theo request.

Đã test thực tế trên máy này (CPU, không GPU):

| Ảnh test | Kết quả | Score |
|---|---|---|
| `vietnamese-license-plate-car-photo-2.jpg` | `61A-395.34` (Bình Dương) | 0.94 |
| `vietnamese-license-plate-car-photo-3.jpg` | `30F-5594` (Hà Nội) | 1.00 |
| Video 20 frame | 38 fps, đọc đúng `61A-395.34` | 0.97 |

---

## 1. Kiến trúc: 2 model, không phải 1

Một hệ ALPR luôn gồm 2 bước, và đây là chỗ bạn có thể thay linh kiện:

```
Ảnh → [DETECTOR: tìm + cắt biển số] → [OCR: đọc ký tự] → hậu xử lý format VN
        YOLOv9-tiny (7MB)               CCT-XS v2 (3MB)
```

| Thành phần | Dùng trong repo | Thay thế khác (nếu cần) |
|---|---|---|
| Detector | `yolo-v9-t-384-license-plate-end2end` | `yolo-v9-s-608-...` (chính xác hơn, chậm hơn), YOLOv8 tự train |
| OCR | `cct-xs-v2-global-model` | CRNN, PaddleOCR, EasyOCR (nặng hơn, chậm hơn) |
| Runtime | onnxruntime CPU | `onnxruntime-gpu` / `onnxruntime-openvino` (nhanh gấp 3–10x) |

Đổi model chỉ cần sửa 2 biến `DETECTOR_MODEL` / `OCR_MODEL` đầu file `alpr_core.py`.

> Vì sao không dùng EasyOCR/PaddleOCR cho bước đọc? Chúng nhận diện *text trong ảnh tự nhiên*,
> còn biển số là ảnh crop rất nhỏ, méo, nghiêng. Model chuyên cho biển (CCT) nhẹ hơn ~20x
> và chính xác hơn hẳn ở bài toán này.

**Hậu xử lý cho Việt Nam** (phần API trả phí không làm sẵn — đây là lợi thế khi tự code):
- Chuẩn hoá text + sửa nhầm lẫn `O↔0, I↔1, S↔5, B↔8, Z↔2` **chỉ trong phần số**.
- Validate format: xe con `51G-123.45`, xe máy `59-X1 123.45`.
- Suy ra **mã tỉnh → tên tỉnh** (`PROVINCE_BY_CODE` trong `alpr_core.py`, sửa/bổ sung theo địa phương bạn).
- Đo nền biển: **vàng** (kinh doanh vận tải) / **trắng** (tư nhân).

---

## 2. Chạy thử

```bash
cd alpr
pip install -r requirements.txt      # fast-alpr, onnxruntime, fastapi, uvicorn...

# CLI trên 1 ảnh / cả thư mục (vẽ box ra ./out)
python cli.py anh.jpg
python cli.py ./anh/ --save-dir ./out --json ketqua.jsonl

# Video / webcam / RTSP
python cli.py video.mp4 --every 5 --save-video ra.mp4
python cli.py 0 --show                 # webcam index 0
python cli.py rtsp://user:pass@ip:554/stream --rtsp   # in JSON từng phát hiện

# API server (có giao diện web để test)
uvicorn app:app --host 0.0.0.0 --port 8000
#  → http://localhost:8000        UI upload ảnh
#  → http://localhost:8000/docs   Swagger
```

Lần chạy đầu tự tải model về `~/.cache` (cần internet 1 lần). Sau đó tắt mạng vẫn chạy.

---

## 3. API — thay vào chỗ code cũ

Giữ nguyên path giống Plate Recognizer, nên code cũ chỉ cần **đổi base URL và bỏ header token**:

```python
# TRƯỚC
requests.post("https://api.platerecognizer.com/v1/plate-reader/",
              headers={"Authorization": "Token abc..."}, files={"upload_file": f})

# SAU
requests.post("http://127.0.0.1:8000/v1/plate-reader",
              files={"upload_file": f}, params={"api_style": "true"})
```

Các endpoint:

| Method | Path | Mô tả |
|---|---|---|
| GET | `/health` | trạng thái + danh sách provider (GPU?) |
| POST | `/v1/plate-reader` | multipart `upload_file` → JSON (thêm `?api_style=true` để ra format Plate Recognizer) |
| POST | `/v1/plate-reader-url` | `{"url": "https://..."}` |
| POST | `/v1/plate-reader-b64` | `{"image": "data:image/jpeg;base64,..."}` (mobile/webcam) |
| POST | `/v1/plate-reader-annotated` | trả về ảnh JPEG đã vẽ box |

Response `api_style=true` (gần như y hệt bên kia, code cũ không phải sửa gì):

```json
{
  "processing_time_ms": 52.4,
  "count": 1,
  "results": [{
    "plate": "61A39534",
    "plate_display": "61A-395.34",
    "score": 0.9427,
    "dscore": 0.8377,
    "box": {"xmin": 91, "ymin": 78, "xmax": 132, "ymax": 93},
    "region": {"code": "61", "province": "Bình Dương"},
    "meta": {"background": "white", "vn_format": true, "series": "61A", "number": "39534"}
  }]
}
```

`client.py` là ví dụ gọi server từ Python.

---

## 4. Hiệu năng & phần cứng

| Cấu hình | Tốc độ | Ghi chú |
|---|---|---|
| CPU 2–4 core (như máy test) | ~40–100ms/ảnh | đủ cho 10–20 camera ở 1 fps |
| `onnxruntime-gpu` + GPU NVIDIA | ~10–20ms/ảnh | `pip install onnxruntime-gpu` rồi khởi động lại, tự nhận provider |
| Jetson / mini-PC (INT8) | 30–60 fps@640 | dùng bản detector `t-384` |

Cách tăng độ chính xác theo thứ tự hiệu quả:
1. **Ảnh đầu vào tốt**: biển chiếm ≥ 60px chiều cao, đủ sáng, không nhoè chuyển động.
2. Đổi detector sang **`yolo-v9-s-608-license-plate-end2end`** (chậm ~3x, chính xác hơn ở ảnh xa).
3. Với camera cố định: **crop ROI vùng cổng/biển** trước khi detect — giảm false positive cực mạnh.
4. **Voting nhiều frame**: gom 5–10 kết quả liên tiếp, chọn chuỗi có nhiều phiếu nhất (đã đủ để chống đọc sai 1 ký tự).
5. Ảnh đêm: bật IR camera hoặc thêm CLAHE/sharpen trước khi detect.

---

## 5. Code cũ đang dùng tính năng gì của Plate Recognizer?

| Tính năng bên đó | Tự host được? |
|---|---|
| Đọc biển từ ảnh/video | ✅ (repo này) |
| Box, score, region | ✅ |
| Nhận diện loại xe (make/model/màu) | ⚠️ cần thêm model khác (`vehicle` để `null` trong response) |
| Config per-camera lưu trên cloud | ➖ tự lưu DB của bạn, đơn giản hơn |
| Dashboard/webhook cloud | ➖ tự viết webhook vài dòng, kiểm soát hơn |

Nếu bạn cần thêm nhận diện **loại xe / màu xe**, nói tôi biết — thêm model vehicle-attributes vào cùng pipeline là được.

---

## 6. Cấu trúc repo

```
alpr/
├── alpr_core.py     # engine: load model, detect+OCR, chuẩn hoá VN, vẽ box
├── app.py           # FastAPI: /v1/plate-reader + giao diện test tại "/"
├── cli.py           # CLI: ảnh / thư mục / video / webcam / RTSP
├── client.py        # ví dụ gọi API thay cho Plate Recognizer
├── quicktest.py     # sửa thử code rồi bấm ▶ / F5 trong VS Code
├── requirements.txt
├── Dockerfile
├── .vscode/         # launch.json (F5 là chạy) + settings.json
├── HUONG-DAN-CHAY.md   # chạy ở đâu, trên máy nào
├── VSCODE.md           # hướng dẫn riêng cho VS Code
└── out/             # ảnh đã vẽ box + jsonl mẫu
```

## 7. Docker

```bash
docker build -t alpr .
docker run -p 8000:8000 alpr        # thêm --gpus all + onnxruntime-gpu nếu có GPU
```

Lưu ý bảo mật khi deploy: đây là API nội bộ, hãy đặt sau nginx + API key riêng
(ví dụ kiểm tra header `X-API-Key` trong middleware) nếu mở ra internet.

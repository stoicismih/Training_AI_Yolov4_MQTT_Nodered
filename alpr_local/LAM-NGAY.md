# LÀM NGAY — 4 bước

Tôi đã sửa xong flow của bạn. File: **`alpr/flowsaa-da-sua.json`**

---

## Bước 1 — Khởi động lại server (bắt buộc)

Nếu chưa làm lần nào: tải `alpr.zip` mới → giải nén đè → tắt hẳn server cũ
(`Ctrl+C` ở cửa sổ đen, kiểm tra Task Manager còn `python.exe` thì End task) → bấm đúp
`1-BAM-DUP-TOI-WINDOWS.bat`.

Kiểm tra: mở trình duyệt → `http://127.0.0.1:8000/health`
→ phải thấy `"version": "1.1.0"`. **Không thấy số này thì bước sau vẫn lỗi 404.**

---

## Bước 2 — Import flow đã sửa

1. Node-RED → menu **☰** (góc trên phải) → **Import**
2. Chọn tab **Clipboard**
3. Mở file `flowsaa-da-sua.json` bằng **Notepad** → `Ctrl+A` → `Ctrl+C` → dán vào ô
   *(hoặc bấm "select a file to import…" rồi chọn file)*
4. **Import** → đóng hộp thoại
5. Bấm nút đỏ **Deploy** (góc phải)

---

## Bước 3 — Test bằng ảnh thật

Trong flow có node inject mới: **"Test: ảnh 51A-123.45 qua luồng thật"**
(chứa sẵn ảnh base64, đi qua đúng đường thật: Ảnh→bytes → server → Kiểm tra).

Bấm nút **▶** bên trái node đó, rồi xem panel **Debug** bên phải:

```
Xe 51A12345 được phép vào      ← kỳ vọng
```

và node "Kiểm tra biển số" hiện chấm **xanh** với chữ `51A12345 OPEN`.

Nếu ra **`Xe ... không được phép vào`** hoặc báo lỗi → xem bước 4.

---

## Bước 4 — Nếu còn lỗi: đọc thông báo (tôi đã ghi tiếng Việt vào đó)

Node **"Kiểm tra biển số"** giờ báo đúng nguyên nhân, xem panel Debug:

| Debug hiện | Nghĩa | Sửa |
|---|---|---|
| `ALPR statusCode = 404` | Server chưa cập nhật / sai URL | Quay lại Bước 1 |
| `ALPR statusCode = 422` | Payload không phải ảnh | Bấm ▶ node **"🔍 Chẩn đoán"** (nằm dưới, góc trái) — nó in ra `image_bytes` hoặc báo lỗi |
| `ALPR statusCode = 400` | Body rỗng | Node "Ảnh → bytes" không chạy — kiểm tra dây nối |
| `statusCode = undefined / ECONNREFUSED` | Server chưa chạy | Bấm đúp `1-BAM-DUP-TOI-WINDOWS.bat` |
| `Không có biển số trong kết quả` | Ảnh không có biển rõ | Bình thường, đổi ảnh khác |
| `DENY ... không nằm trong danh sách` | Đọc đúng nhưng biển chưa được cho phép | Thêm biển vào `allowedList` trong node "Kiểm tra biển số" |

---

## Tôi đã sửa những gì trong flow của bạn

| Node | Trước | Sau |
|---|---|---|
| **`Base64 + header`** → đổi tên **`Ảnh → bytes`** | Đóng gói `multipart/form-data` kiểu Plate Recognizer (server tự host không hiểu) | Gửi **body = bytes ảnh**. Tự nhận: Buffer ảnh, base64, data-uri, JSON, object lồng |
| **`ALPR self-host`** (http request) | `.../v1/plate-reader-raw` | `.../v1/plate-reader-auto` (tự tìm ảnh trong mọi kiểu payload), bật "send errors to catch node" |
| **`Kiểm tra biển số`** | Đọc `results[0].plate`, `score`, `dscore` kiểu Plate Recognizer | Vẫn đọc như vậy nhưng hiểu thêm `found`, `region.province`, `meta.background`; thông báo lỗi tiếng Việt theo từng mã |
| **Token** | `const TOKEN = "..."` | Bỏ hẳn — không cần nữa |

**Giữ nguyên:** logic mở/đóng barie (`Open` / `Close` → MQTT `Barrier`), danh sách biển cho phép
(`51A12345`, `30F99999`, `12B116888`), ngưỡng `MIN_SCORE 0.8` / `MIN_DSCORE 0.5`, nhánh MQTT camera,
các node "Giả lập ALPR (test)". Tôi không đụng vào mấy chỗ đó.

**Thêm mới:** node inject test ảnh thật, node **"🔍 Chẩn đoán"**, node ghi chú.

---

## Đã test thật (không phải đoán)

Tôi chạy chính 2 function node của bạn bằng Node.js, gửi lên server thật:

```
✓ Buffer ảnh (JPEG thô)              -> bytes=11859 head=ffd8ff http=200 plate=61A-395.34
✓ Chuỗi base64                       -> bytes=11859 head=ffd8ff http=200 plate=61A-395.34
✓ data-uri                           -> bytes=11859 head=ffd8ff http=200 plate=61A-395.34
✓ Object {image: base64}             -> bytes=11859 head=ffd8ff http=200 plate=61A-395.34
✓ Object lồng {payload:{image:...}}  -> bytes=11859 head=ffd8ff http=200 plate=61A-395.34
✓ Chuỗi JSON {"image": "..."}        -> bytes=11859 head=ffd8ff http=200 plate=61A-395.34
✓ Buffer chứa base64 (http-in text)  -> bytes=11859 head=ffd8ff http=200 plate=61A-395.34
✓ Rác "hello world"                  -> dừng flow (đúng), báo lỗi rõ

Luồng thật đầu-cuối (inject ảnh 51A-123.45):
  prep -> bytes 12534, jpeg ✓
  server -> 51A-123.45 | found: true
  check -> action: OPEN | plate: 51A12345 | province: TP. Hồ Chí Minh
```

---

## Một điều bạn nên biết về dữ liệu camera

Node `mqtt in "camera"` của bạn nhận ảnh qua MQTT. Ảnh lớn (100KB–2MB) gửi qua MQTT sẽ
chậm và có thể bị broker giới hạn kích thước message. Nếu camera gửi được **HTTP POST** thì
dùng luồng có sẵn `http in "/plate"` sẽ ổn định hơn. Hoặc cấu hình MQTT broker (Mosquitto)
`message_size_limit 0` (không giới hạn) nếu vẫn muốn dùng MQTT.

Cần tôi đổi flow sang nhận ảnh bằng HTTP POST từ camera (bỏ MQTT) thì nói, tôi sửa luôn.

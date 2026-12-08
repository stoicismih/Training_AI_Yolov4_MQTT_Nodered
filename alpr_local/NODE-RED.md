# NODE-RED.md — thay link api.platerecognizer.com bằng server của bạn

Trả lời ngắn: **được, chỉ đổi URL trong node `http request`**. Không cần token,
không cần header `Authorization` nữa.

---

## Sửa đúng 1 ô trong Node-RED

Trong hình của bạn, node **Edit http request node**:

| Ô | Trước | Sau |
|---|---|---|
| Method | `POST` | giữ nguyên `POST` |
| **URL** | `https://api.platerecognizer.com/v1/plate-reader/` | **`http://127.0.0.1:8000/v1/plate-reader-raw`** |
| Return | a parsed JSON object | giữ nguyên |
| Headers | (có `Authorization: Token ...`) | **xoá hết** |

Rồi bấm **Done**. Hết.

> Địa chỉ server tuỳ máy chạy:
> - Node-RED và server ALPR **cùng máy** → `http://127.0.0.1:8000`
> - Server chạy máy khác trong LAN → `http://192.168.1.x:8000` (xem IP bằng `ipconfig` / `ifconfig`)
> - Nhớ **mở firewall** cổng 8000 và chạy server với `--host 0.0.0.0`

---

## Vì sao dùng `/v1/plate-reader-raw` chứ không phải `/v1/plate-reader`

Node-RED có 3 kiểu gửi ảnh, tôi làm 3 endpoint cho khớp — chọn theo cái node camera của bạn đang cho ra:

| Camera node của bạn cho ra | Dùng URL | Cần thêm gì |
|---|---|---|
| **`msg.payload` = Buffer** (nội dung file ảnh thô, thường là vậy) | `/v1/plate-reader-raw` | không, gửi thẳng |
| `msg.payload` = chuỗi **base64** | `/v1/plate-reader-b64` | cần 1 function node: `msg.payload = {image: msg.payload}; return msg;` |
| Có **link ảnh** (http URL) | `/v1/plate-reader-url` | function: `msg.payload = {url: msg.payload}; return msg;` |

`/v1/plate-reader-raw` nhận body trần là bytes ảnh — đây là kiểu Node-RED gửi tự nhiên nhất
khi bạn có Buffer, nên ít lỗi nhất.

---

## Cấu trúc kết quả trả về

Node `http request` với *Return: a parsed JSON object* sẽ đưa vào `msg.payload`:

```json
{
  "processing_time_ms": 51.4,
  "image": { "width": 640, "height": 480 },
  "count": 1,
  "found": true,                       ← tiện cho node switch
  "plate": "61A-395.34",               ← biển số đã format, tiện hiển thị
  "results": [
    {
      "plate": "61A39534",             ← dạng thô (không dấu)
      "plate_display": "61A-395.34",
      "score": 0.9427,                 ← độ tin cậy
      "dscore": 0.8377,                ← độ tin cậy khâu tìm biển
      "box": { "xmin": 91, "ymin": 78, "xmax": 132, "ymax": 93 },
      "region": { "code": "61", "province": "Bình Dương" },
      "meta": { "background": "white", "vn_format": true, "series": "61A", "number": "39534" }
    }
  ]
}
```

**Đường dẫn hay dùng trong Node-RED:**

| Muốn lấy | Dùng |
|---|---|
| Biển số để hiển thị / gửi đi | `msg.payload.plate` |
| Kiểm tra có biển hay không | `msg.payload.found` (dùng node **switch**) |
| Tỉnh/thành | `msg.payload.results[0].region.province` |
| Độ tin cậy (lọc nhiễu) | `msg.payload.results[0].score` |
| Xe kinh doanh (biển vàng) | `msg.payload.results[0].meta.background` = `"yellow"` |
| Toạ độ khung biển | `msg.payload.results[0].box` |

Lưu ý Node-RED: node **swich** không so sánh được object, nên dùng `payload.found`
(kiểu true/false) hoặc `payload.plate` (chuỗi) làm property.

---

## Flow mẫu — import là chạy

File **`node-red-flow.json`** trong thư mục này. Trong Node-RED:

1. Menu ☰ (góc trên phải) → **Import**
2. Chọn tab **Clipboard** → mở `node-red-flow.json` bằng Notepad → copy toàn bộ → dán vào
3. **Import** → kéo các node ra chỗ trống → bấm **Deploy**

Flow gồm: đọc `sample1.jpg` → gọi server → function lấy biển ra → debug → switch rẽ nhánh
có biển/không có biển. Node function đã ghi chú chỗ bạn thay bằng việc mở barie / ghi DB / MQTT.

**Kiểm tra server còn sống** trước khi test flow — mở trình duyệt:
`http://127.0.0.1:8000/health` → thấy `{"status":"ok"...}` là được.

---

## Lỗi hay gặp trong Node-RED

| Hiện tượng | Nguyên nhân / cách sửa |
|---|---|
| `Error: connect ECONNREFUSED 127.0.0.1:8000` | Server ALPR **chưa chạy**. Chạy nó trước (bấm đúp `1-BAM-DUP-TOI-WINDOWS.bat`) |
| `Error: getaddrinfo ENOTFOUND` | Chưa đổi URL, vẫn còn link platerecognizer.com |
| `400: Body rỗng` | `msg.payload` không phải Buffer ảnh (có thể đang là object/string). Kiểm tra bằng debug node **trước** http request, và bật *"Output as Buffer"* ở node camera |
| `400: Không decode được ảnh` | Buffer không phải file ảnh (vd. nội dung JSON). Kiểm tra lại luồng dữ liệu từ camera |
| `401 Unauthorized` | Còn sót header `Authorization` cũ của platerecognizer → xoá đi |
| Node-RED chạy trong **Docker** mà server ở máy host | `127.0.0.1` trong container là chính container. Dùng `http://host.docker.internal:8000` (Mac/Win) hoặc IP của máy host (`172.17.0.1`) |
| Trả về `found: false` liên tục | Ảnh xa/nhòe, hoặc gửi ảnh thumbnail quá nhỏ. Dùng luồng stream chính của camera thay vì sub-stream 320px |
| Timeout khi camera gửi liên tục | Giãn tần suất (node `delay`), hoặc chỉ gửi khi có chuyển động |

---

## Tắt bớt tải khi chạy 24/7

Node-RED gửi ảnh mỗi giây sẽ làm CPU tăng. Vài mẹo:

- **Node `delay`** (rate limit 1 msg/giây) trước http request.
- Chỉ gửi ảnh **khi có chuyển động** (node `image change` / camera motion event).
- Bật **dedupe**: nếu `msg.payload.plate` trùng biển vừa nhận trong 10 giây thì bỏ qua (function node vài dòng).
- Nếu có nhiều camera: mỗi camera 1 flow riêng, dùng chung 1 server — server xử lý được ~15–20 ảnh/giây trên CPU 4 core.

Cần tôi viết sẵn function node chống trùng biển (debounce 10s) không? Nói là tôi thêm vào flow.

# SỬA LỖI NODE-RED — 404 Not Found

Nhìn ảnh debug của bạn:

```
ALPR statusCode = 404
ALPR response: {"detail":"Not Found"}
msg.payload : string[37]
```

→ **2 lỗi riêng biệt, chồng lên nhau.**

| # | Lỗi | Nghĩa |
|---|---|---|
| 1 | `404 Not Found` | Server đang chạy **bản CŨ** (chưa có `/v1/plate-reader-raw`). Endpoint không tồn tại → 404. Không phải lỗi mạng, không phải lỗi ảnh. |
| 2 | `msg.payload : string[37]` | `msg.payload` đang là **chuỗi 37 ký tự**, không phải ảnh. Nên kể cả đúng URL cũng không đọc được ảnh. |

---

## Sửa lỗi 1: khởi động lại server bằng bản mới

1. **Tải lại `alpr.zip`** (bản mới nhất) và giải nén **đè** lên thư mục cũ.
2. **Tắt hẳn** cửa sổ đen đang chạy server: bấm vào cửa sổ đó rồi `Ctrl + C`, hoặc bấm ✕ đóng cửa sổ.
   ⚠️ Chỉ đóng cửa sổ thôi chưa đủ chắc — mở **Task Manager** (`Ctrl+Shift+Esc`), tìm `python.exe`
   còn sót thì **End task**.
3. **Bấm đúp lại** `1-BAM-DUP-TOI-WINDOWS.bat`.
4. Kiểm tra: mở trình duyệt → `http://127.0.0.1:8000/health`
   Phải thấy `"version": "1.1.0"`. Nếu thấy số cũ hơn → server chưa được thay, làm lại bước 2.

> Cách nhanh để biết server mới hay cũ: mở `http://127.0.0.1:8000/docs`.
> Bản mới có endpoint **`/v1/plate-reader-auto`** trong danh sách. Bản cũ không có.

---

## Sửa lỗi 2: đổi URL + làm sạch msg.payload

### Đổi URL (bản mới có endpoint "ăn tất")

Trong node `http request`:

```
http://127.0.0.1:8000/v1/plate-reader-auto
```

Endpoint này **tự tìm ảnh** trong bất cứ thứ gì bạn gửi: bytes ảnh, chuỗi base64,
`data:image/jpeg;base64,...`, JSON `{"image": ...}`, JSON lồng `{"payload": {...}}`.
Nên bạn không cần quan tâm node camera trả kiểu gì — cứ gửi, nó tự xử lý.

### Nếu vẫn báo 422 — payload chưa phải ảnh

1. Đặt một **debug node** ngay **TRƯỚC** node http request, đặt `msg.payload`.
2. Bấm nút test, xem debug hiện gì:
   - `Buffer[12345]` → tốt, gửi được luôn.
   - `string[37]` / `object` → thêm **change node** để lấy đúng phần ảnh:

| Change node | Rule |
|---|---|
| `lấy ảnh từ field con` | `msg.payload` ← `msg.payload.image` (hoặc `msg.payload.payload`, `msg.payload.data`) |
| `base64 -> Buffer` | `msg.payload` ← `msg.payload`, kiểu **binary** (ô "to" chọn `binary buffer`) |

Xong là gửi đi được.

---

## Flow mẫu đã sửa — import là chạy

File **`node-red-flow.json`** (bản mới):

1. Node-RED → menu ☰ → **Import**
2. Tab **Clipboard** → mở file bằng Notepad → `Ctrl+A`, `Ctrl+C` → dán vào → **Import**
3. Bấm **Deploy** (nút đỏ góc phải)
4. Bấm nút **Test** ở node inject → xem panel Debug bên phải

Flow có sẵn:
- debug node **trước** http request (để bạn thấy payload là gì)
- nhánh chính dùng `/v1/plate-reader-auto`
- nhánh phụ có 2 change node (lấy field con + base64→Buffer) cho trường hợp camera trả object
- function `Lấy biển số` → ra `payload.plate`, `payload.province`, `payload.found`
- switch rẽ nhánh có biển / không có biển

---

## Kiểm tra server bằng trình duyệt trước khi sửa Node-RED

Đừng sửa Node-RED khi chưa chắc server đúng. Làm theo thứ tự:

1. Trình duyệt mở `http://127.0.0.1:8000/health` → thấy `"status":"ok"` + `"version":"1.1.0"`
2. Trình duyệt mở `http://127.0.0.1:8000` → kéo `sample1.jpg` vào → bấm **Nhận diện**
   → phải ra `61A-395.34`. Nếu bước này ra kết quả thì server tốt, lỗi nằm ở Node-RED.
3. Chỉ khi 1 và 2 đều OK mới quay lại Node-RED.

---

## Bảng tra lỗi

| Node-RED báo | Nghĩa | Sửa |
|---|---|---|
| `404 {"detail":"Not Found"}` | URL sai **hoặc** server bản cũ | Dùng `/v1/plate-reader-auto` và khởi động lại server bản 1.1.0 |
| `422 Không tìm thấy dữ liệu ảnh` | Payload không phải ảnh | Thêm 2 change node (mục trên); xem `nhan_duoc` trong lỗi để biết server nhận được gì |
| `400 Body rỗng` | Node http request không gửi body | Bật "Return: a parsed JSON object", kiểm tra debug trước đó |
| `500` | Server lỗi khi xử lý ảnh | Xem cửa sổ đen của server, chép dòng cuối gửi tôi |
| `ECONNREFUSED` | Server chưa chạy | Bấm đúp `1-BAM-DUP-TOI-WINDOWS.bat` |
| `ETIMEDOUT` | Sai IP / firewall | Cùng máy thì dùng `127.0.0.1`; khác máy mở firewall cổng 8000 |

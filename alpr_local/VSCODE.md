# VSCODE.md — chạy bằng Visual Studio Code

Repo đã cấu hình sẵn 2 file trong `.vscode/`, nên bạn **không phải gõ lệnh dài**.
Lưu ý: `.vscode` là thư mục ẩn — trong VS Code Explorer nó vẫn hiện bình thường.

---

## Chuẩn bị (làm 1 lần)

### 1. Mở đúng thư mục
`File → Open Folder…` → chọn **thư mục `alpr`** (không chọn thư mục cha, không mở lẻ file `.py`).
Góc trái Explorer phải thấy `alpr_core.py`, `app.py`, `cli.py`, `.vscode/`.

### 2. Cài 2 extension (bắt buộc + nên có)
- **Python** (Microsoft) — bắt buộc
- **Pylance** — đi kèm, gợi ý code
- *(tuỳ chọn)* **Even Better TOML**, **Markdown Preview** không cần

Mở panel Extensions: `Ctrl+Shift+X` (Windows/Linux) / `Cmd+Shift+X` (Mac).

### 3. Tạo môi trường ảo — dùng Command Palette, không cần terminal
1. `Ctrl+Shift+P` → gõ **`Python: Create Environment`** → chọn **Venv** → chọn **Python 3.10+** (khuyên 3.11/3.12)
2. VS Code tự tạo `.venv` và **tự activate** ở terminal mới
3. Mở terminal trong VS Code: `Ctrl+`` ` (dấu huyền, cạnh phím 1) rồi chạy:
   ```bash
   pip install -r requirements.txt
   ```
   > Kiểm tra đã đúng venv chưa: dòng đầu terminal phải có `(.venv)`.
   > Nếu chưa: `Ctrl+Shift+P` → **`Python: Select Interpreter`** → chọn `./.venv/bin/python`
   > (Windows: `.\.venv\Scripts\python.exe`).

Lần chạy đầu cần internet để tải 2 model (~11MB), sau đó offline.

---

## Chạy: bấm F5

Mở panel **Run and Debug** bằng `Ctrl+Shift+D`, ở ô dropdown chọn 1 trong 5 cấu hình:

| Chọn cấu hình | Việc nó làm |
|---|---|
| **▶ Chạy API server (uvicorn :8000)** | chạy server, tự reload khi sửa code |
| **▶ Nhận diện ảnh sample1.jpg** | chạy CLI trên ảnh mẫu |
| **▶ Nhận diện cả thư mục (lưu ảnh vẽ box)** | quét thư mục, ảnh kết quả ghi vào `out/` |
| **▶ Webcam (mở cửa sổ)** | mở webcam, bấm `q` trong cửa sổ để thoát |
| **▶ Test nhanh trong 1 file (quicktest.py)** | chỗ để bạn sửa thử code, có sẵn breakpoint |

Rồi bấm **F5** (hoặc nút ▶ xanh). Dừng bằng `Shift+F5`.

### Sau khi chạy "Chạy API server"
Mở trình duyệt tới:
- **http://localhost:8000** → giao diện kéo‑thả ảnh
- **http://localhost:8000/docs** → Swagger để test bằng click

Nếu bạn thấy dòng `Address already in use` → cổng 8000 đang bị chiếm (lần chạy trước chưa tắt).
Sửa: đổi `--port` trong `.vscode/launch.json` thành `8001`, hoặc tắt tiến trình cũ.

---

## Debug từng dòng (cách hữu ích nhất khi tự code)

1. Mở `alpr_core.py`, bấm vào lề trái dòng `plates = ...` trong hàm `recognize()` để đặt **breakpoint** (chấm đỏ).
2. Chọn cấu hình **▶ Nhận diện ảnh sample1.jpg** → `F5`.
3. Code dừng lại, panel bên trái hiện biến. Rê chuột lên `r.ocr.text` để xem OCR trả về gì thô.
4. `F10` chạy qua từng dòng, `F11` nhảy vào hàm, `F5` chạy tiếp.

Đây là cách nhanh nhất để tự tinh chỉnh ngưỡng `MIN_DET_CONF`, `MIN_TEXT_SCORE`
hoặc thêm rule hậu xử lý cho biển VN.

---

## Chạy bằng file, không cần F5 (nút ▶ góc phải trên)

Mở `cli.py`, bấm nút **▶ Run Python File** ở góc trên phải. Nhưng cách này **không có
argument**, nên `source` sẽ trống → lỗi. Muốn truyền tham số thì dùng `launch.json` (F5)
hoặc thêm vào `.vscode/settings.json`:

```json
"python.terminal.launchArgs": ["sample1.jpg"]
```

Hoặc sửa tạm `quicktest.py` (đã có sẵn) rồi bấm ▶ — nó không cần tham số dòng lệnh.

---

## Dùng terminal tích hợp thay cho F5 (nếu bạn thích gõ lệnh)

`Ctrl+`` ` để mở terminal (đã tự activate `.venv`), rồi:

```bash
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
python cli.py sample1.jpg
python cli.py "rtsp://user:pass@192.168.1.64:554/Streaming/Channels/101" --rtsp --every 5
```

---

## Bảng lỗi hay gặp riêng trong VS Code

| Hiện tượng | Sửa |
|---|---|
| F5 báo `ModuleNotFoundError: fast_alpr` | Chưa chọn đúng interpreter: `Ctrl+Shift+P` → `Python: Select Interpreter` → chọn `.venv` |
| Dropdown F5 trống, không có cấu hình nào | Chưa mở đúng thư mục `alpr` (phải thấy `.vscode/` trong Explorer) |
| `"type": "python"` báo lỗi cấu hình | Cập nhật extension **Python** (bản mới dùng `"type": "debugpy"`) — file launch.json đã dùng `debugpy` |
| Terminal không có `(.venv)` | Chọn interpreter lại, hoặc đóng/mở terminal mới (`Ctrl+Shift+`` `) |
| `Import "cv2" could not be resolved` (gạch vàng) | Chọn đúng interpreter là hết, không ảnh hưởng chạy |
| Cổng 8000 bận | Đổi `--port 8001` trong `launch.json` |
| Webcam không mở / `--show` lỗi | Máy không có GUI/không có cam, hoặc app khác đang chiếm cam; dùng cấu hình ảnh thay thế |
| Server chạy nhưng sửa code không đổi | Đang bật `--reload` nên phải **lưu file** (`Ctrl+S`) mới reload |

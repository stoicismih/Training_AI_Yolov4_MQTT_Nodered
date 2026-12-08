# Chạy ở đâu, như thế nào?

Mã nguồn nằm trong thư mục `alpr/` của workspace này. Nó là **một app Python độc lập**,
nên muốn chạy thì phải copy ra một máy bạn kiểm soát (máy bạn, VPS, mini-PC ở cổng...).

> Workspace này chỉ để *viết code + test*. Server đang chạy trong sandbox chỉ sống trong
> phiên chat, không phải chỗ deploy thật.

---

## Bước 0 — Lấy code ra khỏi workspace

Tải cả thư mục `alpr/` về máy (nút tải file trong khung xem file), hoặc từ nay tôi có thể
nén thành `alpr.zip` để bạn tải 1 lần.

---

## Bước 1 — Chọn chỗ chạy

| Chỗ chạy | Hợp với | Ghi chú |
|---|---|---|
| **Laptop/PC của bạn** (Win/Mac/Linux) | thử nghiệm, đọc ảnh lẻ, demo | dễ nhất, 2 phút là xong |
| **VPS Linux** (2–4 vCPU RAM 4GB) | API cho web/app gọi lên | ~100–200k/tháng, không cần GPU |
| **Mini-PC / NUC / Jetson ở cổng** | camera bãi xe, chạy 24/7 tại chỗ | không phụ thuộc mạng, độ trễ thấp |
| **Docker** | deploy lặp lại nhiều máy | có sẵn `Dockerfile` |

Yêu cầu phần cứng: **CPU 2 core + 2GB RAM** là chạy được (~50–100ms/ảnh).
Có GPU NVIDIA thì nhanh hơn 3–10 lần, không có cũng không sao.

---

## Bước 2 — Cài đặt (chọn 1 cách)

### Cách A: Python trực tiếp (khuyên dùng khi mới bắt đầu)

```bash
cd alpr
python -m venv .venv

# Linux / macOS
source .venv/bin/activate
# Windows (PowerShell)
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

### Cách B: Docker (không cần cài Python)

```bash
cd alpr
docker build -t alpr .
docker run -p 8000:8000 alpr
# có GPU NVIDIA:
# docker run --gpus all -p 8000:8000 alpr
```

Lần cài/chạy đầu tiên cần internet để tải 2 model ONNX (~11MB) về cache
(`~/.cache/open-image-models`, `~/.cache/fast-plate-ocr`). Sau đó **tắt mạng vẫn chạy**.
Nếu máy không có internet, copy 2 thư mục cache đó sang cùng đường dẫn là được.

---

## Bước 3 — Chạy

### 3.1 Test nhanh bằng CLI (không cần server)

```bash
python cli.py sample1.jpg          # đọc 1 ảnh, in ra terminal
python cli.py ./anh/ --save-dir out   # cả thư mục, lưu ảnh đã vẽ box vào ./out
python cli.py video.mp4 --every 5 --save-video ra.mp4
python cli.py 0 --show             # webcam số 0 (cần màn hình)
```

Kết quả in ra dạng:
```
sample1.jpg    61A-395.34    score=0.943 det=0.838 [Bình Dương]
```

### 3.2 Chạy API server

```bash
uvicorn app:app --host 0.0.0.0 --port 8000
```

Mở trình duyệt:
- `http://localhost:8000` → giao diện kéo‑thả ảnh để test
- `http://localhost:8000/docs` → Swagger, bấm "Try it out" gửi ảnh

Gọi từ code khác (đổi base URL, bỏ token):

```bash
curl -X POST "http://localhost:8000/v1/plate-reader?api_style=true" \
     -F "upload_file=@sample1.jpg"
```

Server chạy ở foreground; tắt bằng `Ctrl+C`.

### 3.3 Chạy nền 24/7 trên Linux (systemd)

Tạo `/etc/systemd/system/alpr.service`:

```ini
[Unit]
Description=ALPR self-host
After=network.target

[Service]
User=alpr
WorkingDirectory=/opt/alpr
ExecStart=/opt/alpr/.venv/bin/uvicorn app:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now alpr
sudo systemctl status alpr       # xem trạng thái
journalctl -u alpr -f            # xem log realtime
```

Nhanh hơn (không cần systemd): `nohup uvicorn app:app --host 0.0.0.0 --port 8000 &`
hoặc dùng `tmux`/`screen`.

### 3.4 Windows: chạy nền

```powershell
# trong PowerShell tại thư mục alpr, sau khi activate venv
Start-Process -NoNewWindow python -ArgumentList "-m","uvicorn","app:app","--host","0.0.0.0","--port","8000"
```

Hoặc đơn giản: mở 1 cửa sổ PowerShell, chạy lệnh `uvicorn ...`, thu nhỏ lại.
Muốn tự chạy khi khởi động máy: Task Scheduler → Create Task → Trigger "At log on" →
Action: `C:\...\alpr\.venv\Scripts\uvicorn.exe` với argument `app:app --host 0.0.0.0 --port 8000`,
"Start in" = `C:\...\alpr`.

---

## Bước 4 — Gọi từ máy khác / app

Mặc định máy khác **không** vào được, kiểm tra 2 thứ:

1. Server phải bind `0.0.0.0` (lệnh trên đã vậy), không phải `127.0.0.1`.
2. Mở firewall cổng 8000:
   ```bash
   # Ubuntu
   sudo ufw allow 8000/tcp
   # Windows
   New-NetFirewallRule -DisplayName "ALPR" -Direction Inbound -LocalPort 8000 -Protocol TCP -Action Allow
   ```
3. Từ máy khác gọi `http://<IP-máy-chạy>:8000/health`.

Nếu qua internet, **đừng mở thẳng cổng 8000**. Đặt sau nginx + HTTPS + API key:

```nginx
server {
    listen 443 ssl;
    server_name alpr.example.com;
    # ssl_certificate ... (dùng certbot)

    location / {
        if ($http_x_api_key != "chuoi-bi-mat-cua-ban") { return 401; }
        proxy_pass http://127.0.0.1:8000;
        client_max_body_size 15m;
        proxy_read_timeout 60s;
    }
}
```

---

## Bước 5 — Camera IP / RTSP tại cổng

Camera IP (Hikvision, Dahua, Imou...) thường có RTSP:

```
rtsp://user:pass@192.168.1.64:554/Streaming/Channels/101   # Hikvision
rtsp://user:pass@192.168.1.65:554/cam/realmonitor?channel=1&subtype=0   # Dahua
```

Chạy liên tục, in JSON mỗi lần thấy biển:

```bash
python cli.py "rtsp://user:pass@192.168.1.64:554/Streaming/Channels/101" --rtsp --every 5
```

Mỗi dòng JSON in ra có `plate`, `display`, `score`, `frame`, `t` → bạn pipe vào
file/DB/webhook tùy ý:

```bash
python cli.py "rtsp://..." --rtsp --every 5 >> plates.jsonl
```

Lưu ý: dùng **sub-stream độ phân giải thấp** của camera (704×576) cho detector,
nhanh gấp 4 lần full HD mà độ chính xác gần như không đổi.

---

## Bước 6 — Chỗ hay vướng

| Lỗi | Nguyên nhân / cách sửa |
|---|---|
| `ModuleNotFoundError: fast_alpr` | chưa activate venv, hoặc `pip install -r requirements.txt` chưa chạy |
| Lần đầu chạy rất chậm / treo vài giây | đang tải model 11MB, chỉ 1 lần |
| `Address already in use` | cổng 8000 bị chiếm: đổi `--port 8001` hoặc `lsof -i:8000` |
| Máy khác không gọi được | chưa bind `0.0.0.0` hoặc firewall chặn cổng |
| `libGL.so.1: cannot open shared object file` (Linux server) | `sudo apt install libgl1 libglib2.0-0` |
| Không thấy biển nào | ảnh xa/nhòe: crop gần biển hơn, đổi detector `yolo-v9-s-608-license-plate-end2end` |
| Đọc sai 1 ký tự | bật vote nhiều frame — nói tôi, tôi thêm vào `cli.py` |

---

## Tóm tắt 4 dòng

```bash
cd alpr && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python cli.py sample1.jpg                       # test 1 ảnh
uvicorn app:app --host 0.0.0.0 --port 8000      # chạy API
```

Mở `http://localhost:8000` là có giao diện upload để thử ngay.

# ĐỌC FILE NÀY TRƯỚC (dành cho người mới)

Chào bạn, không cần biết lập trình cũng chạy được. Chỉ **3 bước**.

---

## Bước 1: Tải code về máy

Trong khung xem file ở đây, tải file **`alpr.zip`** (nằm ở thư mục gốc workspace).
Sau đó **giải nén** ra Desktop cho dễ tìm. Windows: chuột phải → *Extract All…*.

Bạn sẽ có 1 thư mục tên `alpr`, trong đó có các file:
`1-BAM-DUP-TOI-WINDOWS.bat`, `CHAY-TAT-CA.py`, `app.py`, `sample1.jpg`…

> Cài Python trước nếu máy chưa có — xem mục cuối file này.

---

## Bước 2: Bấm đúp vào file chạy

| Máy bạn dùng | Bấm đúp file |
|---|---|
| **Windows** | `1-BAM-DUP-TOI-WINDOWS.bat` |
| **macOS** | `1-BAM-DUP-TOI-MAC-LINUX.command` (phải chuột → Open lần đầu) |
| **Linux** | `1-BAM-DUP-TOI-MAC-LINUX.command` |

Một cửa sổ đen hiện ra và tự chạy. **Lần đầu mất 2–5 phút** (nó tự cài
thư viện + tải model). Các lần sau mở chỉ mất ~5 giây.

Những gì nó tự làm, bạn không phải làm gì cả:
1. Kiểm tra Python
2. Tạo môi trường riêng trong thư mục `.venv` (không ảnh hưởng máy bạn)
3. Cài thư viện
4. Tải model nhận diện (~11MB)
5. Mở giao diện web

---

## Bước 3: Dùng

Khi thấy dòng chữ **"XONG! Giao diện sẽ tự mở trong trình duyệt"**,
trình duyệt tự mở trang `http://localhost:8000`.

Trên trang đó:
1. Bấm vào ô **"Kéo & thả ảnh vào đây"** → chọn ảnh chụp biển số xe
2. Bấm nút xanh **"Nhận diện"**
3. Đợi ~1 giây → hiện biển số đọc được, ví dụ `61A-395.34`, kèm ảnh có khung vuông

Thử ngay bằng file **`sample1.jpg`** trong thư mục để chắc mọi thứ chạy đúng.

**Để tắt:** quay lại cửa sổ đen, bấm `Ctrl + C` (hoặc đóng cửa sổ đó).
**Lần sau dùng:** bấm đúp lại file đó là xong.

---

## Nếu chưa cài Python (máy Windows)

Cửa sổ đen sẽ báo *"KHONG TIM THAY PYTHON"* và tự mở trang tải. Làm:

1. Vào https://www.python.org/downloads/ → bấm **Download Python 3.x**
2. Mở file vừa tải. Ở màn hình đầu tiên, nhớ **TÍCH ô ở dưới cùng**:
   ☑ **Add python.exe to PATH** ← quan trọng nhất
3. Bấm **Install Now**, đợi xong, đóng lại
4. Bấm đúp lại `1-BAM-DUP-TOI-WINDOWS.bat`

---

## Câu hỏi hay gặp

**Cửa sổ đen hiện chữ đỏ rồi tắt?**
Bấm đúp lại, rồi **chụp màn hình cửa sổ đó** gửi cho tôi — nhìn chữ là tôi biết lỗi gì.
File `CHAY-TAT-CA.py` có cơ chế giữ cửa sổ lại chờ Enter, nên bạn đọc được thông báo.

**Windows Defender báo xanh/đỏ khi chạy file .bat?**
Bấm *More info* → *Run anyway*. File này chỉ là chữ, mở bằng Notepad là đọc được, nó chỉ gọi Python.

**Lần đầu chạy mãi không xong?**
Đang tải thư viện/model, cần ~100MB internet. Xem có bị mất mạng không.

**Báo "Address already in use"?**
Lần trước chưa tắt. Đóng hết cửa sổ đen rồi bấm đúp lại.

**Đọc không ra biển số?**
Ảnh xa quá hoặc nhoè. Chụp gần hơn, biển chiếm khoảng 1/4 khung hình, đủ sáng.

**Có an toàn không?**
Có. Mọi thứ chạy trên máy bạn, không gửi ảnh lên mạng. Model chỉ tải 1 lần,
sau đó rút mạng vẫn chạy được.

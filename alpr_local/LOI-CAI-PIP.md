# LỖI CÀI PIP — sửa thế nào

Nhìn ảnh của bạn:

```
[3/5] Cài thư viện
      Cập nhật pip...
ERROR: To modify pip, please run the following command:
D:\cameravision\alpr (2)\alpr\.venv\Scripts\python.exe -m pip install --upgrade pip -q
```

## Nguyên nhân (1 câu)

Script cũ gọi `pip.exe` để **nâng cấp chính pip**. Pip **không cho** tự nâng cấp khi đang
được gọi như vậy → báo lỗi → script dừng. **Không phải lỗi mạng, không phải lỗi máy bạn.**

Tin tốt: **Python 3.14 của bạn dùng được** — tôi đã kiểm tra, `onnxruntime`, `numpy`,
`opencv-python` đều đã có bản cho 3.14.

---

## Cách sửa — chọn 1 trong 2

### Cách A (khuyên): tải lại bản mới, bấm đúp lại

1. Tải lại **`alpr.zip`** (bản mới) → giải nén **đè** lên thư mục cũ
   (`D:\cameravision\alpr (2)\alpr\`).
   > Nếu giải nén đè khó, cứ giải nén ra chỗ mới rồi bấm đúp ở đó — không cần xoá cái cũ.
2. Bấm đúp **`1-BAM-DUP-TOI-WINDOWS.bat`** như cũ.

Bản mới đã sửa:
- Cài bằng `python -m pip` (không còn dùng `pip.exe`) → hết lỗi "To modify pip"
- Bỏ luôn bước nâng cấp pip (không cần thiết)
- **Hiện tiến trình khi tải** (trước đây im lặng 2–5 phút, dễ tưởng bị treo)
- Nếu cách 1 lỗi, tự thử cách 2 (nâng pip rồi cài lại), rồi cách 3 (cài từng gói)
- Nếu vẫn lỗi: ghi chi tiết vào file **`loi-cai-dat.log`** để bạn gửi tôi

### Cách B: cài tay ngay bây giờ (không cần tải lại gì)

Trong thư mục `D:\cameravision\alpr (2)\alpr\`, mở **Command Prompt** tại đó
(gõ `cmd` vào thanh địa chỉ của File Explorer rồi Enter — cách nhanh nhất), dán đúng 1 dòng:

```bat
.venv\Scripts\python.exe -m pip install --prefer-binary -r requirements.txt
```

Đợi 2–5 phút (nó in tiến trình). Xong không thấy chữ đỏ là OK.

Rồi bấm đúp lại `1-BAM-DUP-TOI-WINDOWS.bat` — lần này nó thấy đã cài đủ nên bỏ qua bước 3,
chạy thẳng tới bước tải model và mở giao diện.

Tôi cũng để sẵn file **`2-CAI-LAI-THU-CONG.bat`** — bấm đúp nó là nó chạy đúng dòng lệnh trên.

---

## Sau khi cài xong, kiểm tra

Mở trình duyệt: `http://127.0.0.1:8000` → kéo `sample3.jpg` (biển `51A-123.45`) vào → **Nhận diện**.
Ra `51A-123.45` là chạy đúng. Rồi quay lại Node-RED import `flowsaa-da-sua.json`.

---

## Nếu vẫn lỗi — gửi tôi 1 trong 2 thứ

1. File **`loi-cai-dat.log`** trong thư mục `alpr` (bản mới tự ghi ra), hoặc
2. Ảnh chụp cửa sổ đen, **nhất là phần chữ có màu đỏ** ở cuối

Nhìn log là tôi biết chính xác thiếu gì.

---

## Vài câu hỏi bạn có thể có

**Có phải do đường dẫn có dấu cách `alpr (2)` không?**
Không. Script đã xử lý dấu cách. Cứ để nguyên.

**Có phải do ổ D: không?**
Không, miễn ổ D: còn trống ~500MB và bạn có quyền ghi (bạn đang ghi được nên OK).

**Có cần xoá thư mục `.venv` cũ không?**
Không cần. Bản mới kiểm tra `.venv` cũ; nếu hỏng nó tự xoá và tạo lại.

**Cài xong có cần internet nữa không?**
Không. Lần đầu tải thư viện + model (~150MB), sau đó rút mạng vẫn chạy.

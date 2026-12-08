"""
alpr_core.py — Nhận diện biển số xe (ALPR/ANPR) self-host, không cần API key.

Engine:
  - Detect biển số : YOLOv9-tiny end2end (ONNX) — fast-alpr / open-image-models
  - Đọc ký tự (OCR): CCT-XS v2 global (ONNX)
  - Runtime        : onnxruntime (CPU) hoặc onnxruntime-gpu / -openvino

Tất cả model tự tải về ở lần chạy đầu (cache ~/.cache) và chạy OFFLINE sau đó.
Không gọi mạng, không giới hạn quota, không tính tiền theo request.
"""

from __future__ import annotations

import io
import re
import time
from dataclasses import dataclass, field, asdict
from typing import Any

import cv2
import numpy as np

# ----------------------------------------------------------------------------
# Cấu hình model (đổi ở đây nếu muốn bản nặng/nhẹ hơn)
# ----------------------------------------------------------------------------
DETECTOR_MODEL = "yolo-v9-t-384-license-plate-end2end"   # nhẹ, ~7MB
# Lựa chọn khác: "yolo-v9-s-608-license-plate-end2end"   # chính xác hơn, chậm hơn
OCR_MODEL = "cct-xs-v2-global-model"                     # global, đa quốc gia
# Lựa chọn khác: "cct-xs-v2-global-model" / các bản europe / us trong fast-plate-ocr

MIN_DET_CONF = 0.35   # ngưỡng tin cậy của detector
MIN_TEXT_SCORE = 0.50  # ngưỡng điểm trung bình của OCR (0..1)

_alpr = None


def get_alpr():
    """Singleton — load model 1 lần, dùng cho mọi request."""
    global _alpr
    if _alpr is None:
        from fast_alpr import ALPR
        _alpr = ALPR(detector_model=DETECTOR_MODEL, ocr_model=OCR_MODEL)
    return _alpr


# ----------------------------------------------------------------------------
# Chuẩn hoá & hậu xử lý kết quả cho biển số Việt Nam
# ----------------------------------------------------------------------------
# Một số cặp ký tự OCR hay nhầm. Chỉ áp dụng trong "vùng số" cho an toàn.
_DIGIT_FIX = {"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "B": "8", "G": "6"}

# Mã tỉnh/thành (2 số đầu). Dữ liệu tham khảo — cập nhật theo địa phương bạn dùng.
PROVINCE_BY_CODE = {
    "29": "Hà Nội", "30": "Hà Nội", "31": "Hà Nội", "32": "Hà Nội", "33": "Hà Nội", "40": "Hà Nội",
    "41": "TP. Hồ Chí Minh", "50": "TP. Hồ Chí Minh", "51": "TP. Hồ Chí Minh",
    "52": "TP. Hồ Chí Minh", "53": "TP. Hồ Chí Minh", "54": "TP. Hồ Chí Minh",
    "55": "TP. Hồ Chí Minh", "56": "TP. Hồ Chí Minh", "57": "TP. Hồ Chí Minh",
    "58": "TP. Hồ Chí Minh", "59": "TP. Hồ Chí Minh",
    "60": "Đồng Nai", "61": "Bình Dương", "62": "Long An", "63": "Tiền Giang",
    "64": "Vĩnh Long", "65": "Cần Thơ", "66": "Đồng Tháp", "67": "An Giang",
    "68": "Kiên Giang", "69": "Cà Mau", "70": "Tây Ninh", "71": "Bến Tre",
    "72": "Bà Rịa - Vũng Tàu", "73": "Quảng Bình", "74": "Quảng Trị",
    "75": "Thừa Thiên Huế", "76": "Quảng Ngãi", "77": "Bình Định", "78": "Phú Yên",
    "79": "Khánh Hoà", "81": "Gia Lai", "82": "Kon Tum", "83": "Sóc Trăng",
    "84": "Trà Vinh", "85": "Ninh Thuận", "86": "Bình Thuận", "88": "Đắk Lắk",
    "89": "Đắk Nông", "90": "Lào Cai", "92": "Quảng Nam",
    "14": "Quảng Ninh", "15": "Hải Phòng", "16": "Hải Phòng", "17": "Thái Bình",
    "18": "Nam Định", "19": "Phú Thọ", "20": "Thái Nguyên", "21": "Yên Bái",
    "22": "Tuyên Quang", "23": "Hà Giang", "24": "Lào Cai", "25": "Lai Châu",
    "26": "Sơn La", "27": "Điện Biên", "28": "Hoà Bình", "34": "Hải Dương",
    "35": "Ninh Bình", "36": "Thanh Hoá", "37": "Nghệ An", "38": "Hà Tĩnh",
    "43": "Đà Nẵng", "47": "Đắk Lắk", "48": "Đắk Lắk", "49": "Lâm Đồng",
}

# Biển nền vàng = xe kinh doanh vận tải / xe công (ở VN)
def _plate_kind(hsv_mean: tuple[float, float, float]) -> str:
    h, s, v = hsv_mean
    if s > 60 and 10 <= h <= 40 and v > 90:
        return "yellow"     # kinh doanh vận tải
    if s < 45 and v > 120:
        return "white"      # xe tư nhân
    return "unknown"


@dataclass
class Plate:
    text: str                  # dạng đã chuẩn hoá, vd: "51G12345"
    text_display: str          # dạng dễ đọc, vd: "51G-123.45"
    is_vietnam_format: bool
    score: float               # độ tin cậy trung bình của OCR 0..1
    det_conf: float
    box: list[int]             # [x1, y1, x2, y2]
    province: str | None = None
    series: str | None = None  # vd "51G"
    number: str | None = None  # vd "12345"
    background: str = "unknown"  # white / yellow / unknown
    char_scores: list[float] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_VN_CAR = re.compile(r"^(\d{2})([A-Z]{1,2})(\d)(\d{3,5})$")
_VN_MOTO = re.compile(r"^(\d{2})([A-Z][A-Z0-9]?)(\d{3})(\d{2})$")


def normalize_text(raw: str) -> str:
    """Chỉ giữ A-Z0-9, viết hoa; sửa các nhầm lẫn O/0, I/1 trong phần số."""
    s = re.sub(r"[^A-Za-z0-9]", "", raw or "").upper()
    if not s:
        return ""
    # tách phần "số" ở cuối (>=3 ký tự) để fix confusion, giữ phần series (chữ)
    m = re.match(r"^(.*?)(\d{3,5})$", s)
    if m:
        head, tail = m.group(1), m.group(2)
        head = re.sub(r"[^A-Z0-9]", "", head)
        tail = "".join(_DIGIT_FIX.get(c, c) for c in tail)
        s = head + tail
    return s


def format_display(text: str) -> str:
    """51G12345 -> 51G-123.45 ; 59X112345 -> 59-X1 123.45 (kiểu xe máy)."""
    m = _VN_CAR.match(text)
    if m:
        p, ser, d, rest = m.groups()
        num = d + rest
        if len(num) == 5:
            return f"{p}{ser}-{num[:3]}.{num[3:]}"
        return f"{p}{ser}-{num}"
    m = _VN_MOTO.match(text)
    if m:
        p, ser, first, last = m.groups()
        return f"{p}-{ser} {first}.{last}"
    return text


def parse_plate(text: str) -> dict[str, Any]:
    out: dict[str, Any] = {"is_vietnam_format": False, "province": None, "series": None, "number": None}
    for rx, car in ((_VN_CAR, True), (_VN_MOTO, False)):
        m = rx.match(text)
        if m:
            p, ser = m.group(1), m.group(2)
            rest = "".join(m.groups()[2:])
            out.update(
                is_vietnam_format=True,
                province=PROVINCE_BY_CODE.get(p),
                series=p + ser,
                number=rest,
            )
            break
    return out


def _mean_hsv(img_bgr: np.ndarray) -> tuple[float, float, float]:
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    # lấy vùng giữa để tránh viền khung
    h, w = hsv.shape[:2]
    crop = hsv[int(h * 0.2): int(h * 0.8), int(w * 0.2): int(w * 0.8)]
    return tuple(float(x) for x in crop.reshape(-1, 3).mean(axis=0))


def _exif_fix(img: np.ndarray, raw_bytes: bytes) -> np.ndarray:
    """Xoay ảnh theo EXIF (ảnh chụp điện thoại hay bị quay)."""
    try:
        from PIL import Image, ImageOps
        pil = Image.open(io.BytesIO(raw_bytes))
        exif = pil.getexif()
        if exif:
            pil = ImageOps.exif_transpose(pil)
            return cv2.cvtColor(np.array(pil.convert("RGB")), cv2.COLOR_RGB2BGR)
    except Exception:
        pass
    return img


def read_image(data: bytes | str) -> np.ndarray:
    """Nhận bytes ảnh hoặc đường dẫn → ndarray BGR, tự xử lý EXIF + ảnh quá lớn."""
    if isinstance(data, str):
        img = cv2.imread(data, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError(f"Không đọc được ảnh: {data}")
        return img
    if not data:
        raise ValueError("File rỗng")
    arr = np.frombuffer(data, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Không decode được ảnh (JPEG/PNG/WebP?)")
    img = _exif_fix(img, data)
    # ảnh quá lớn chỉ làm chậm, không tăng độ chính xác
    h, w = img.shape[:2]
    max_side = 1920
    if max(h, w) > max_side:
        sc = max_side / max(h, w)
        img = cv2.resize(img, (int(w * sc), int(h * sc)), interpolation=cv2.INTER_AREA)
    return img


def recognize(img: np.ndarray, min_det: float = MIN_DET_CONF, min_text: float = MIN_TEXT_SCORE) -> list[Plate]:
    """Chạy detect + OCR, trả về danh sách biển số đã chuẩn hoá."""
    alpr = get_alpr()
    results = alpr.predict(img)
    out: list[Plate] = []
    for r in results:
        if r.ocr is None or not r.ocr.text:
            continue
        bb = r.detection.bounding_box
        det_conf = float(getattr(r.detection, "confidence", 1.0) or 1.0)
        if det_conf < min_det:
            continue
        scores = [float(s) for s in np.ravel(r.ocr.confidence)] if r.ocr.confidence is not None else []
        score = float(np.mean(scores)) if scores else 1.0
        if score < min_text:
            continue
        text = normalize_text(r.ocr.text)
        if len(text) < 5:
            continue
        parsed = parse_plate(text)
        x1, y1, x2, y2 = int(bb.x1), int(bb.y1), int(bb.x2), int(bb.y2)
        x1, y1 = max(0, x1), max(0, y1)
        crop = img[y1:y2, x1:x2]
        bg = _plate_kind(_mean_hsv(crop)) if crop.size else "unknown"
        out.append(
            Plate(
                text=text,
                text_display=format_display(text),
                is_vietnam_format=parsed["is_vietnam_format"],
                score=round(score, 4),
                det_conf=round(det_conf, 4),
                box=[x1, y1, x2, y2],
                province=parsed["province"],
                series=parsed["series"],
                number=parsed["number"],
                background=bg,
                char_scores=[round(s, 4) for s in scores],
            )
        )
    out.sort(key=lambda p: p.score * p.det_conf, reverse=True)
    return out


def recognize_bytes(data: bytes, **kw) -> tuple[list[Plate], np.ndarray, float]:
    img = read_image(data)
    t0 = time.perf_counter()
    plates = recognize(img, **kw)
    ms = (time.perf_counter() - t0) * 1000
    return plates, img, ms


def annotate(img: np.ndarray, plates: list[Plate]) -> np.ndarray:
    """Vẽ box + text lên ảnh (dùng cho debug / hiển thị)."""
    vis = img.copy()
    for p in plates:
        x1, y1, x2, y2 = p.box
        color = (0, 200, 0) if p.is_vietnam_format else (0, 165, 255)
        cv2.rectangle(vis, (x1, y1), (x2, y2), color, 2)
        label = f"{p.text_display} {p.score:.2f}"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        y_text = max(y1 - 8, th + 4)
        cv2.rectangle(vis, (x1, y_text - th - 4), (x1 + tw + 6, y_text + 4), color, -1)
        cv2.putText(vis, label, (x1 + 3, y_text), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2, cv2.LINE_AA)
    return vis


def encode_jpeg(img: np.ndarray, quality: int = 88) -> bytes:
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError("encode JPEG thất bại")
    return buf.tobytes()

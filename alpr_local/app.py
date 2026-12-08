"""
app.py — REST API tự host, thay thế cho api.platerecognizer.com/v1/plate-reader/

Chạy:
    pip install -r requirements.txt
    uvicorn app:app --host 0.0.0.0 --port 8000

Endpoint:
    GET  /health
    POST /v1/plate-reader                      (multipart: upload_file)   <- giống Plate Recognizer
    POST /v1/plate-reader-url                  (json: {"url": "..."} )
    POST /v1/plate-reader-annotated            (multipart) -> trả ảnh JPEG đã vẽ box
    GET  /                                     giao diện upload để test
    GET  /docs                                 Swagger UI

Gợi ý: giữ nguyên path /v1/plate-reader để code cũ chỉ cần đổi BASE_URL.
"""

from __future__ import annotations

import asyncio
import base64
import io
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel

import alpr_core as core

MAX_BYTES = int(os.getenv("MAX_UPLOAD_MB", "12")) * 1024 * 1024


@asynccontextmanager
async def lifespan(app: FastAPI):
    # warm-up: load model vào RAM trước khi nhận request đầu tiên
    await asyncio.to_thread(core.get_alpr)
    yield


app = FastAPI(title="Self-hosted ALPR", version="1.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)


def _to_response(plates: list[core.Plate], ms: float, img_size: tuple[int, int], api_style: bool):
    """api_style=True -> format giống Plate Recognizer (results[].plate, .score, .box)."""
    base = {
        "processing_time_ms": round(ms, 1),
        "image": {"width": img_size[0], "height": img_size[1]},
        "count": len(plates),
        # 2 field tiện cho Node-RED / if-else node
        "plate": plates[0].text_display if plates else None,
        "found": bool(plates),
    }
    if api_style:
        base["results"] = [
            {
                "plate": p.text,
                "plate_display": p.text_display,
                "score": p.score,
                "dscore": p.det_conf,
                "box": {"xmin": p.box[0], "ymin": p.box[1], "xmax": p.box[2], "ymax": p.box[3]},
                "region": {"code": (p.series or "")[:2] or None, "province": p.province},
                "candidates": [],
                "vehicle": {"type": None, "score": None},
                "meta": {"background": p.background, "vn_format": p.is_vietnam_format,
                         "series": p.series, "number": p.number},
            }
            for p in plates
        ]
    else:
        base["results"] = [p.to_dict() for p in plates]
    return base


async def _read_upload(file: UploadFile) -> bytes:
    data = await file.read()
    if not data:
        raise HTTPException(400, "File rỗng")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, f"File quá lớn (> {MAX_BYTES // 1024 // 1024}MB)")
    return data


@app.get("/health")
async def health():
    import socket
    return {"status": "ok", "detector": core.DETECTOR_MODEL, "ocr": core.OCR_MODEL,
            "runtime": "onnxruntime", "gpu": _gpu_info(),
            "hostname": socket.gethostname(),
            "version": "1.1.0",
            "endpoints": ["/v1/plate-reader (multipart upload_file)",
                          "/v1/plate-reader-auto (Node-RED: tự nhận bytes/base64/json)",
                          "/v1/plate-reader-raw (body = bytes ảnh, dùng cho Node-RED)",
                          "/v1/plate-reader-url (json url)",
                          "/v1/plate-reader-b64 (json base64)",
                          "/v1/plate-reader-annotated (trả ảnh đã vẽ box)",
                          "/cam (chụp từ điện thoại)"]}


def _gpu_info():
    try:
        import onnxruntime as ort
        return [p for p in ort.get_available_providers() if p != "CPUExecutionProvider"]
    except Exception:
        return []


@app.post("/v1/plate-reader")
async def plate_reader(upload_file: UploadFile = File(...), api_style: bool = False):
    data = await _read_upload(upload_file)
    try:
        plates, img, ms = await asyncio.to_thread(core.recognize_bytes, data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return _to_response(plates, ms, (img.shape[1], img.shape[0]), api_style=api_style)


class UrlIn(BaseModel):
    url: str
    api_style: bool = False


@app.post("/v1/plate-reader-url")
async def plate_reader_url(body: UrlIn):
    import urllib.request

    def _fetch():
        req = urllib.request.Request(body.url, headers={"User-Agent": "selfhost-alpr/1.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.read()

    try:
        data = await asyncio.to_thread(_fetch)
    except Exception as e:
        raise HTTPException(400, f"Không tải được ảnh: {e}")
    plates, img, ms = await asyncio.to_thread(core.recognize_bytes, data)
    return _to_response(plates, ms, (img.shape[1], img.shape[0]), api_style=body.api_style)


@app.post("/v1/plate-reader-annotated")
async def plate_reader_annotated(upload_file: UploadFile = File(...)):
    data = await _read_upload(upload_file)
    try:
        plates, img, _ = await asyncio.to_thread(core.recognize_bytes, data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    vis = core.annotate(img, plates)
    return Response(content=core.encode_jpeg(vis), media_type="image/jpeg")


@app.post("/v1/plate-reader-b64")
async def plate_reader_b64(payload: dict):
    """Nhận {"image": "<base64>"} — tiện cho app mobile / webcam."""
    raw = payload.get("image") or ""
    if raw.startswith("data:"):
        raw = raw.split(",", 1)[-1]
    try:
        data = base64.b64decode(raw)
    except Exception:
        raise HTTPException(400, "base64 không hợp lệ")
    plates, img, ms = await asyncio.to_thread(core.recognize_bytes, data)
    return _to_response(plates, ms, (img.shape[1], img.shape[0]), api_style=bool(payload.get("api_style")))


@app.post("/v1/plate-reader-raw")
async def plate_reader_raw(request: Request):
    """
    DÀNH CHO NODE-RED "http request" NODE:
    gửi thẳng bytes của ảnh trong body (body trần, không multipart).

    Cách dùng trong Node-RED:
      - Lấy bytes ảnh (file/ camera) bằng node "file in" rồi "file in" → object msg.payload (Buffer)
      - http request node: Method POST, URL http://127.0.0.1:8000/v1/plate-reader-raw
      - Return: a parsed JSON object
    Không cần header, không cần Authorization.
    """
    data = await request.body()
    if not data:
        raise HTTPException(400, "Body rỗng — node http request phải gửi bytes ảnh, không phải object")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, f"Ảnh quá lớn (> {MAX_BYTES // 1024 // 1024}MB)")
    try:
        plates, img, ms = await asyncio.to_thread(core.recognize_bytes, data)
    except ValueError as e:
        raise HTTPException(400, f"{e} — kiểm tra msg.payload có thật là nội dung file ảnh (Buffer) không")
    return _to_response(plates, ms, (img.shape[1], img.shape[0]), api_style=True)


def _extract_images(payload) -> list[bytes]:
    """
    Cứu hộ dữ liệu từ Node-RED: tìm mọi thứ có thể là ảnh trong 1 object bất kỳ.
    Nhận được: bytes | str (base64/data-uri/JSON/url) | dict {image|url|payload|data...}
    | list các thứ trên. Nhờ vậy không cần biết node camera của bạn trả gì.
    """
    import json as _json
    import urllib.request

    found: list[bytes] = []

    def _try_b64_str(s: str) -> bytes | None:
        s = s.strip()
        if s.startswith("data:"):                       # data:image/jpeg;base64,....
            s = s.split(",", 1)[-1]
        try:
            raw = base64.b64decode(s, validate=False)
        except Exception:
            return None
        # chỉ nhận nếu decode ra ảnh thật
        import numpy as np, cv2
        if len(raw) < 100:
            return None
        if cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR) is None:
            return None
        return raw

    def _try_fetch(url: str) -> bytes | None:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "selfhost-alpr/1.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                data = r.read()
            import numpy as np, cv2
            if cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) is None:
                return None
            return data
        except Exception:
            return None

    def walk(x, depth=0):
        if depth > 6 or x is None:
            return
        if isinstance(x, (bytes, bytearray)):
            found.append(bytes(x))
        elif isinstance(x, str):
            s = x.strip()
            if not s:
                return
            b = _try_b64_str(s)
            if b:
                found.append(b)
                return
            if s.startswith(("http://", "https://")):
                b = _try_fetch(s)
                if b:
                    found.append(b)
                return
            if s[:1] in "{[":
                try:
                    walk(_json.loads(s), depth + 1)
                except Exception:
                    pass
        elif isinstance(x, dict):
            # ưu tiên các key hay gặp trước
            for k in ("image", "img", "frame", "url", "payload", "data", "body", "base64", "content"):
                if k in x:
                    walk(x[k], depth + 1)
            for v in x.values():
                walk(v, depth + 1)
        elif isinstance(x, (list, tuple)):
            for v in x[:5]:
                walk(v, depth + 1)

    walk(payload)
    # bỏ trùng
    uniq, seen = [], set()
    for b in found:
        h = hash(b[:2048] + bytes(len(b)))
        if h not in seen:
            seen.add(h)
            uniq.append(b)
    return uniq


@app.post("/v1/plate-reader-auto")
async def plate_reader_auto(request: Request):
    """
    ENDPOINT 'ĂN TẤT' cho Node-RED: nhận bất cứ thứ gì, tự tìm ảnh bên trong.
      - body = bytes ảnh                      -> OK
      - body = chuỗi base64 / data-uri        -> OK
      - body = JSON {image|url|payload|...}   -> OK
      - body = JSON lồng nhau, list           -> OK
    """
    raw = await request.body()
    if not raw:
        raise HTTPException(400, "Body rỗng — node http request chưa gửi gì")
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, f"Dữ liệu quá lớn (> {MAX_BYTES // 1024 // 1024}MB)")

    # thử bytes ảnh trước
    import numpy as np, cv2
    img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if img is not None:
        plates, img2, ms = await asyncio.to_thread(core.recognize_bytes, raw)
        return _to_response(plates, ms, (img2.shape[1], img2.shape[0]), api_style=True)

    # thử text / json
    candidates = _extract_images(raw.decode("utf-8", "ignore"))
    if not candidates:
        snippet = raw[:120].decode("utf-8", "replace")
        raise HTTPException(
            422,
            detail={
                "error": "Không tìm thấy dữ liệu ảnh trong request",
                "goi_y": [
                    "msg.payload nên là Buffer nội dung file ảnh (không phải object)",
                    "Nếu payload là object: đặt ảnh vào msg.payload.image hoặc msg.payload.url",
                    "Kiểm tra bằng debug node đặt NGAY TRƯỚC node http request",
                    "Node camera: thêm change node set msg.payload = msg.payload.payload ?",
                ],
                "nhan_duoc": snippet,
            },
        )
    plates: list[core.Plate] = []
    shape = (0, 0)
    best_ms = 0.0
    for data in candidates[:3]:
        pl, im, ms = await asyncio.to_thread(core.recognize_bytes, data)
        if len(pl) > len(plates):
            plates, shape, best_ms = pl, (im.shape[1], im.shape[0]), ms
        if plates:
            break
    return _to_response(plates, best_ms, shape or (0, 0), api_style=True)


@app.get("/cam")
async def cam_page():
    """Trang chụp/tải ảnh từ điện thoại để test nhanh (cùng wifi với máy chạy server)."""
    return HTMLResponse(CAM_HTML)


CAM_HTML = """<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chụp biển số</title><style>
body{margin:0;background:#111;color:#eee;font-family:system-ui,sans-serif;text-align:center}
video{width:100%;max-width:640px;background:#000}
button{margin:10px;padding:14px 22px;font-size:17px;border:0;border-radius:10px;background:#238636;color:#fff;font-weight:700}
input[type=file]{margin:16px}
#res{font-family:ui-monospace,monospace;font-size:26px;letter-spacing:2px;background:#eee;color:#111;
  display:inline-block;padding:8px 16px;border-radius:6px;border:3px solid #111;margin:12px}
</style></head><body>
<h3>Chụp biển số để nhận diện</h3>
<video id="v" autoplay playsinline muted></video><br>
<button id="shot">📷 Chụp &amp; nhận diện</button>
<div id="out"></div>
<input type="file" accept="image/*" capture="environment" id="pick">
<p style="color:#888;font-size:13px">hoặc chọn ảnh có sẵn ở nút trên</p>
<script>
let stream=null;
navigator.mediaDevices?.getUserMedia({video:{facingMode:'environment'}})
  .then(s=>{stream=s;document.getElementById('v').srcObject=s}).catch(()=>{});
async function send(blob){
  document.getElementById('out').textContent='Đang nhận diện...';
  const r=await fetch('/v1/plate-reader-raw',{method:'POST',body:blob});
  const j=await r.json();
  let h = j.count ? '<div id="res">'+j.results[0].plate_display+'</div>'
                  : '<p>Không thấy biển số. Chụp gần hơn nhé.</p>';
  h += '<pre style="text-align:left;font-size:11px;color:#888;overflow:auto">'+JSON.stringify(j,null,1)+'</pre>';
  document.getElementById('out').innerHTML=h;
}
document.getElementById('shot').onclick=()=>{
  const v=document.getElementById('v');
  if(!v.videoWidth){alert('Chưa có camera. Dùng nút chọn ảnh bên dưới.');return;}
  const c=document.createElement('canvas');c.width=v.videoWidth;c.height=v.videoHeight;
  c.getContext('2d').drawImage(v,0,0);
  c.toBlob(send,'image/jpeg',0.92);
};
document.getElementById('pick').onchange=e=>{ if(e.target.files[0]) send(e.target.files[0]); };
</script></body></html>"""



DEMO_HTML = """<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ALPR self-host — test nhận diện biển số</title>
<style>
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:#0d1117;color:#e6edf3}
.wrap{max-width:900px;margin:0 auto;padding:32px 20px 64px}
h1{font-size:22px;margin:0 0 6px}
p.sub{color:#8b949e;margin:0 0 24px;font-size:14px}
.card{background:#161b22;border:1px solid #30363d;border-radius:12px;padding:20px}
#drop{border:2px dashed #30363d;border-radius:10px;padding:36px;text-align:center;cursor:pointer;transition:.15s}
#drop.hot{border-color:#2f81f7;background:#1c2331}
#drop small{display:block;color:#8b949e;margin-top:8px}
button{background:#238636;color:#fff;border:0;border-radius:8px;padding:10px 18px;font-size:14px;cursor:pointer;font-weight:600}
button:disabled{opacity:.5;cursor:not-allowed}
.row{display:flex;gap:12px;flex-wrap:wrap;align-items:center;margin-top:16px}
#out{margin-top:20px}
.plate{display:inline-block;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:26px;letter-spacing:2px;
  background:#f5f5f5;color:#111;border:3px solid #111;border-radius:6px;padding:6px 14px;margin:6px 8px 6px 0}
.meta{font-size:13px;color:#8b949e;margin-top:4px}
img.vis{max-width:100%;border-radius:10px;margin-top:16px;border:1px solid #30363d}
pre{background:#0d1117;border:1px solid #30363d;border-radius:8px;padding:12px;overflow:auto;font-size:12px}
.badge{font-size:11px;padding:2px 7px;border-radius:99px;background:#1f6feb33;color:#79c0ff;border:1px solid #1f6feb66}
</style></head><body><div class="wrap">
<h1>Nhận diện biển số — self-host <span class="badge">no API key</span></h1>
<p class="sub">YOLOv9-tiny detector + CCT-XS OCR (ONNX, chạy local). Kéo ảnh vào hoặc bấm để chọn.</p>
<div class="card">
  <div id="drop">Kéo &amp; thả ảnh vào đây<small>hoặc bấm để chọn file — JPG / PNG / WebP</small></div>
  <input id="file" type="file" accept="image/*" hidden>
  <div class="row">
    <button id="go" disabled>Nhận diện</button>
    <label class="meta"><input type="checkbox" id="ann" checked> vẽ box lên ảnh</label>
  </div>
  <div id="out"></div>
</div>
</div>
<script>
const drop=document.getElementById('drop'),file=document.getElementById('file'),
      go=document.getElementById('go'),out=document.getElementById('out'),ann=document.getElementById('ann');
let picked=null;
drop.onclick=()=>file.click();
drop.ondragover=e=>{e.preventDefault();drop.classList.add('hot')};
drop.ondragleave=()=>drop.classList.remove('hot');
drop.ondrop=e=>{e.preventDefault();drop.classList.remove('hot');if(e.dataTransfer.files[0])setFile(e.dataTransfer.files[0])};
file.onchange=()=>file.files[0]&&setFile(file.files[0]);
function setFile(f){picked=f;drop.innerHTML='Đã chọn: <b>'+f.name+'</b><small>bấm để chọn ảnh khác</small>';go.disabled=false;out.innerHTML='';}
go.onclick=async()=>{
  if(!picked)return; go.disabled=true; go.textContent='Đang nhận diện...'; out.innerHTML='';
  const fd=new FormData(); fd.append('upload_file',picked);
  try{
    const r=await fetch('/v1/plate-reader?api_style=true',{method:'POST',body:fd});
    const j=await r.json();
    if(!r.ok) throw new Error(j.detail||r.statusText);
    let html='';
    if(!j.results.length){html='<p class="meta">Không tìm thấy biển số nào. Thử ảnh rõ hơn / gần hơn.</p>';}
    for(const p of j.results){
      html+='<div class="plate">'+p.plate_display+'</div>';
      html+='<div class="meta">score '+p.score.toFixed(3)+' · det '+p.dscore.toFixed(3)+
            (p.region.province?' · '+p.region.province:'')+(p.meta.vn_format?' · đúng format VN':'')+'</div>';
    }
    html+='<div class="meta">⏱ '+(j.processing_time_ms/1000).toFixed(2)+'s · '+j.count+' biển</div>';
    if(ann.checked){
      const r2=await fetch('/v1/plate-reader-annotated',{method:'POST',body:fd});
      if(r2.ok){const b=await r2.blob();html+='<img class="vis" src="'+URL.createObjectURL(b)+'">';}
    }
    html+='<pre>'+JSON.stringify(j,null,2)+'</pre>';
    out.innerHTML=html;
  }catch(e){out.innerHTML='<p style="color:#f85149">Lỗi: '+e.message+'</p>';}
  go.disabled=false; go.textContent='Nhận diện';
};
</script></body></html>"""


@app.get("/", response_class=HTMLResponse)
async def demo():
    return DEMO_HTML

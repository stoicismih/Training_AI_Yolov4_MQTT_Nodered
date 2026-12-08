import json, pathlib

src = pathlib.Path("/home/user/uploads/flowsaa.json")
flow = json.loads(src.read_text())
nodes = {n["id"]: n for n in flow}
TAB = "432671a9b44c764f"

# ============ 1) NODE MỚI: "Ảnh → bytes" (thay "Base64 + header") ============
PREP_FUNC = r'''// =====================================================================
//  Ảnh -> bytes  (thay cho node "Base64 + header")
//  Server tu host nhan: body = BYTES anh, POST /v1/plate-reader-raw
//  Khong can token, khong can multipart, khong can header.
//  Ho tro moi kieu dau vao: Buffer anh, base64, data-uri, JSON.
// =====================================================================

// Noi nhan anh: body tran = bytes anh
msg.headers = { "Content-Type": "application/octet-stream" };

// ---------- lay du lieu anh tu payload (du kieu) ----------
function rawFrom(p) {
    if (p === null || p === undefined) return null;
    if (Buffer.isBuffer(p)) return p;                      // http-in tho
    if (typeof p === "string") return p.trim();             // base64 / data-uri / JSON string
    if (typeof p === "object") {
        var keys = ["image", "base64", "payload", "data", "frame", "img"];
        for (var i = 0; i < keys.length; i++) {
            var k = keys[i];
            if (p[k] !== undefined && p[k] !== null) return rawFrom(p[k]);
        }
    }
    return null;
}

var raw = rawFrom(msg.payload);

// chuoi JSON long {"image": "..."} -> parse roi lay tiep
if (typeof raw === "string" && (raw.charAt(0) === "{" || raw.charAt(0) === "[")) {
    try {
        raw = rawFrom(JSON.parse(raw));
    } catch (e) { /* khong phai JSON, de nguyen */ }
}

var buf = null;

if (Buffer.isBuffer(raw)) {
    // --- truong hop tot nhat: da la bytes anh ---
    var isImage = raw.length > 2 && (
        (raw[0] === 0xFF && raw[1] === 0xD8) ||   // JPEG
        (raw[0] === 0x89 && raw[1] === 0x50) ||   // PNG
        (raw[0] === 0x77 && raw[1] === 0x45)      // RIFF/WebP
    );
    if (isImage) {
        buf = raw;
    } else {
        // Buffer chua ky tu base64 -> decode
        var s0 = raw.toString("utf8");
        if (/^[A-Za-z0-9+/=\s]+$/.test(s0) && s0.trim().length > 100) {
            buf = Buffer.from(
                s0.replace(/^data:image\/[a-zA-Z0-9.+-]+;base64,/, "").replace(/\s+/g, ""),
                "base64"
            );
        }
    }
} else if (typeof raw === "string") {
    var b64 = raw.replace(/^data:image\/[a-zA-Z0-9.+-]+;base64,/, "").replace(/\s+/g, "");
    if (b64.length > 100 && /^[A-Za-z0-9+/]+={0,2}$/.test(b64)) {
        buf = Buffer.from(b64, "base64");
    }
}

if (!buf || buf.length < 100) {
    node.error("Khong tim thay anh trong msg.payload. Kiem tra bang debug node ngay TRUOC node nay.", msg);
    msg.payload = { error: "payload khong phai anh", got: typeof raw };
    return null;   // dung flow, khong gui du lieu rac len server
}

msg.image_bytes = buf.length;
msg.payload = buf;         // <-- body gui di = bytes anh
return msg;
'''

nodes["7d7e25f23aa3db96"]["name"] = "Ảnh → bytes"
nodes["7d7e25f23aa3db96"]["func"] = PREP_FUNC

# ============ 2) http request: đổi sang endpoint "auto" ======================
hr = nodes["6b4d6db23784d208"]
hr["url"] = "http://127.0.0.1:8000/v1/plate-reader-auto"
hr["name"] = "ALPR self-host"
hr["headers"] = []
hr["senderr"] = True

# ============ 3) Node kiểm tra: hiểu kết quả của server tự host =============
CHECK_FUNC = r'''// =====================================================================
//  Kiem tra bien so - phien ban cho SERVER TU HOST
//  Server tra: { found, plate, count, results:[ {plate, plate_display,
//                score, dscore, box, region:{province}, meta:{...}} ] }
// =====================================================================

// --- 1) chuan hoa statusCode (chong undefined lan "200") -------------
const code = Number(msg.statusCode);

// --- 2) khong phai 200/201 -> loi, KHONG cho mo cong (fail-closed) ---
if (code !== 200 && code !== 201) {
    const detail = msg.payload;
    let hint = "";

    if (code === 404) hint = " (sai URL, thieu /v1/plate-reader-auto)";
    else if (code === 422) hint = " (payload khong phai anh - xem node 'Anh -> bytes')";
    else if (code === 400) hint = " (body rong / anh hong)";
    else if (code === 0 || isNaN(code)) hint = " (server chua chay? ECONNREFUSED)";

    node.warn("ALPR statusCode = " + msg.statusCode + hint);
    try { node.warn("ALPR response: " + JSON.stringify(detail)); } catch (e) {}

    msg.action = "DENY";
    msg.reason = "ALPR loi " + msg.statusCode + hint;
    msg.alpr_raw = detail;
    delete msg.headers;
    return [msg, null];
}

// --- 3) lay ket qua an toan ------------------------------------------
const payload = msg.payload || {};
const results = Array.isArray(payload.results) ? payload.results : [];
const r = results[0];

if (!payload.found || !r || typeof r.plate !== "string" || r.plate.trim() === "") {
    msg.action = "DENY";
    msg.reason = "Khong co bien so trong ket qua";
    msg.alpr_raw = payload;
    msg.payload = { plate: null, action: "DENY", reason: msg.reason };
    return [msg, null];
}

// --- 4) chuan hoa bien so -------------------------------------------
function normalizePlate(s) {
    return String(s).toUpperCase().replace(/[^A-Z0-9]/g, "");
}

const plate = normalizePlate(r.plate);
const province = (r.region && r.region.province) ? r.region.province : null;
const background = (r.meta && r.meta.background) ? r.meta.background : null;

const allowedList = [
    "51A12345",
    "30F99999",
    "12B116888"
].map(normalizePlate);

const MIN_SCORE  = 0.8;
const MIN_DSCORE = 0.5;

const score  = Number(r.score);
const dscore = (r.dscore !== undefined) ? Number(r.dscore) : 1;

const ok = Number.isFinite(score) &&
    score >= MIN_SCORE &&
    dscore >= MIN_DSCORE &&
    allowedList.includes(plate);

// --- 5) dau ra ------------------------------------------------------
msg.alpr_raw = payload;
msg.plate = plate;
msg.display = r.plate_display || plate;
msg.province = province;
msg.background = background;      // "white" = xe tu nhan, "yellow" = kinh doanh
msg.action = ok ? "OPEN" : "DENY";
msg.allow = ok;

msg.payload = {
    plate: plate,
    display: msg.display,
    province: province,
    score: score,
    dscore: dscore,
    action: msg.action,
    matched: ok,
    reason: ok ? "bien so hop le" : "khong nam trong danh sach / diem thap"
};

node.status({
    fill: ok ? "green" : "yellow",
    shape: "dot",
    text: plate + " " + msg.action
});

return ok ? [msg, msg] : [msg, null];
'''
nodes["107899319266fa73"]["func"] = CHECK_FUNC

# ============ 4) node chẩn đoán mới (disabled) ==============================
diag = {
  "id": "alpr_diag_prep",
  "type": "function",
  "z": TAB,
  "name": "🔍 Chẩn đoán (xem payload có phải ảnh không)",
  "func": PREP_FUNC,
  "outputs": 1,
  "timeout": "",
  "noerr": 0,
  "initialize": "",
  "finalize": "",
  "libs": [],
  "x": 430,
  "y": 470,
  "wires": [["alpr_diag_dbg"]]
}
diag_dbg = {
  "id": "alpr_diag_dbg",
  "type": "debug",
  "z": TAB,
  "name": "bytes ảnh / lỗi",
  "active": True,
  "tosidebar": True,
  "console": False,
  "tostatus": True,
  "complete": "image_bytes",
  "targetType": "msg",
  "statusVal": "image_bytes",
  "statusType": "auto",
  "x": 720,
  "y": 470,
  "wires": []
}
flow += [diag, diag_dbg]

note = {
  "id": "alpr_note",
  "type": "comment",
  "z": TAB,
  "name": "ALPR tự host: POST http://127.0.0.1:8000/v1/plate-reader-auto — body là BYTES ảnh",
  "info": "Không cần token. Server phải chạy trước (bấm đúp 1-BAM-DUP-TOI-WINDOWS.bat).\nKiểm tra: http://127.0.0.1:8000/health phải thấy \"version\":\"1.1.0\".",
  "x": 260,
  "y": 40,
  "wires": []
}
flow.append(note)

pathlib.Path("/home/user/alpr/flowsaa-da-sua.json").write_text(json.dumps(flow, ensure_ascii=False, indent=2))
print("OK:", len(flow), "nodes")

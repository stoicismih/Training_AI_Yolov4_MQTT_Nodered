"""
CHAY-TAT-CA.py  —  BẤM ĐÚP VÀO FILE NÀY LÀ CHẠY. Không cần gõ lệnh gì.

Nó sẽ tự làm hết:
  1. Kiểm tra bạn đã cài Python chưa
  2. Tự tạo môi trường riêng (.venv) cho project
  3. Tự cài các thư viện cần thiết (lần đầu mất 2-5 phút, cần internet)
  4. Tự tải model nhận diện (~11MB, chỉ lần đầu)
  5. Mở giao diện web để bạn kéo ảnh vào

Chỉ cần bấm đúp. Nếu Windows hỏi gì thì bấm "Yes"/"Run anyway".
"""

import os
import platform
import subprocess
import sys
import venv
from pathlib import Path

HERE = Path(__file__).resolve().parent
VENV = HERE / ".venv"
IS_WIN = platform.system() == "Windows"
PY = VENV / ("Scripts/python.exe" if IS_WIN else "bin/python")
LOG = HERE / "loi-cai-dat.log"

BANNER = "=" * 62
REQ = HERE / "requirements.txt"


def pause_and_exit(msg="", code=1):
    if msg:
        print("\n" + BANNER)
        print(msg)
        print(BANNER)
    print("\nNhấn Enter để đóng cửa sổ này...")
    try:
        input()
    except Exception:
        pass
    sys.exit(code)


def step(n, total, text):
    print(f"\n[{n}/{total}] {text}")


def run_py(args, desc, show=False, stream=False, timeout=2400):
    """
    Chạy python trong .venv với tham số args. Trả về (ok, output).
    stream=True: in tiến trình ra màn hình ngay (dùng khi cài, để không bị tưởng treo).
    """
    print(f"      {desc}...")
    try:
        proc = subprocess.Popen([str(PY)] + args, cwd=str(HERE),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, bufsize=1)
    except Exception as e:
        return False, str(e)

    lines: list[str] = []
    last_print = 0.0
    import time as _t
    try:
        for line in proc.stdout:            # đọc từng dòng khi tiến trình còn chạy
            lines.append(line)
            if stream:
                # chỉ in các dòng quan trọng để đỡ rối (Downloading/Installing/error...)
                low = line.lower()
                if any(k in low for k in ("download", "install", "collect", "error",
                                          "success", "requirement", "building", "warning")):
                    print("        " + line.rstrip()[:150])
            last_print = _t.time()
        proc.wait(timeout=timeout)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
        return False, "".join(lines) + "\n(timeout/ngắt)"

    out = "".join(lines)
    ok = proc.returncode == 0
    if not ok or (not stream and show):
        tail = out.strip().splitlines()[-25:]
        print("\n".join("        " + ln[:160] for ln in tail))
    return ok, out


def check_python():
    if sys.version_info < (3, 10):
        pause_and_exit(
            "Máy bạn đang dùng Python cũ quá (cần 3.10 trở lên).\n\n"
            "Cách sửa:\n"
            "  1. Vào https://www.python.org/downloads/\n"
            "  2. Tải bản mới nhất, khi cài NHỚ TÍCH ô 'Add Python to PATH'\n"
            "  3. Cài xong, bấm đúp lại file này."
        )
    v = ".".join(str(n) for n in sys.version_info[:3])
    print(f"      Python {v} — OK")
    if sys.version_info[:2] >= (3, 14):
        print("      (Python rất mới — các thư viện đều đã hỗ trợ, không sao)")


def make_venv():
    # đã có .venv thì kiểm tra xem còn dùng được không
    if PY.exists():
        ok, _ = run_py(["-c", "import sys; print(sys.version)"], "Kiểm tra môi trường cũ")
        if ok:
            print("      Đã có sẵn và dùng được — bỏ qua bước này")
            return
        print("      Môi trường cũ bị lỗi — tạo lại...")
        import shutil
        try:
            shutil.rmtree(VENV)
        except Exception as e:
            pause_and_exit(f"Không xoá được thư mục .venv ({e}).\n"
                           "Hãy xoá thủ công thư mục .venv trong thư mục này rồi chạy lại.")

    print("      Đang tạo môi trường riêng cho project (thư mục .venv)...")
    try:
        venv.EnvBuilder(with_pip=True, clear=False).create(VENV)
    except Exception as e:
        pause_and_exit(f"Không tạo được .venv: {e}\n\n"
                       "Trên Linux thiếu gói venv: sudo apt install python3-venv")
    if not PY.exists():
        pause_and_exit("Tạo .venv xong nhưng không thấy python bên trong.\n"
                       "Hãy xoá thư mục .venv rồi chạy lại file này.")
    print("      Xong")


def deps_ok() -> bool:
    ok, _ = run_py(["-c", "import fast_alpr, onnxruntime, fastapi, uvicorn, cv2, numpy"],
                   "Kiểm tra thư viện")
    return ok


def install_deps():
    if deps_ok():
        print("      Đã cài đủ rồi — bỏ qua")
        return

    print("      Bắt đầu cài (lần đầu 2-5 phút, cần internet)...")
    # Cách 1: gọi pip qua "python -m pip" (KHÔNG dùng pip.exe — sẽ lỗi khi tự nâng cấp)
    print("      (đang tải, có thể mất 2-5 phút — ĐỪNG đóng cửa sổ này)\n")
    ok, out1 = run_py(["-m", "pip", "install", "--prefer-binary", "-r", str(REQ)],
                      "Cài thư viện", stream=True)
    if ok:
        return

    # Cách 2: pip cũ quá -> nâng pip bằng "python -m pip" rồi cài lại
    print("\n      Lần 1 chưa được — thử nâng cấp pip rồi cài lại...")
    run_py(["-m", "pip", "install", "--upgrade", "pip"], "Nâng cấp pip", stream=True)
    ok, out2 = run_py(["-m", "pip", "install", "--no-cache-dir", "--retries", "5",
                       "--timeout", "60", "-r", str(REQ)], "Cài lại thư viện", stream=True)
    if ok:
        return

    # Cách 3: không cần requirements, cài từng gói
    print("\n      Lần 2 chưa được — thử cài từng gói riêng...")
    pkgs = ["numpy", "opencv-python", "onnxruntime", "fast-plate-ocr",
            "open-image-models", "fast-alpr", "fastapi", "uvicorn[standard]",
            "python-multipart", "requests"]
    failed = []
    for p in pkgs:
        ok1, o = run_py(["-m", "pip", "install", "--no-cache-dir", p], f"  - {p}", stream=True)
        if not ok1:
            failed.append((p, o))
    if deps_ok():
        return

    # ghi log để người dùng gửi đi nhờ trợ giúp
    try:
        LOG.write_text(
            "===== LOG CÀI ĐẶT =====\n"
            f"Python: {sys.version}\nPlatform: {platform.platform()}\n"
            f"Thư mục: {HERE}\n\n"
            "--- Lần 1 ---\n" + out1[-4000:] + "\n\n--- Lần 2 ---\n" + out2[-4000:] + "\n\n"
            + "\n\n".join(f"--- {p} ---\n{o[-1500:]}" for p, o in failed),
            encoding="utf-8")
    except Exception:
        pass

    pause_and_exit(
        "Cài thư viện KHÔNG thành công.\n\n"
        "Đã thử 3 cách mà vẫn lỗi. Nguyên nhân thường gặp:\n"
        "  - Mạng công ty / trường chặn pypi.org  → thử mạng khác (4G)\n"
        "  - Diệt virus chặn ghi file vào .venv  → tạm tắt rồi chạy lại\n"
        "  - Ổ D: hết dung lượng hoặc không có quyền ghi\n\n"
        f"File chi tiết lỗi đã lưu: {LOG.name}\n"
        "Bạn gửi file đó (hoặc chụp màn hình cửa sổ này) cho tôi là tôi chỉ cách sửa."
    )


def download_models():
    print("      Đang kiểm tra model (lần đầu tải ~11MB)...")
    ok, out = run_py(["-c", "import alpr_core; alpr_core.get_alpr(); print('MODEL_OK')"],
                     "Chuẩn bị model", stream=True)
    if not ok or "MODEL_OK" not in out:
        pause_and_exit(
            "Không tải được model nhận diện.\n\n"
            "Model tải từ GitHub/HuggingFace lần đầu (~11MB). Kiểm tra:\n"
            "  - Máy có internet không\n"
            "  - Mạng công ty có chặn github.com không\n\n"
            f"Chi tiết: xem cuối cửa sổ này hoặc file loi-cai-dat.log\n\n{out[-1500:]}"
        )
    print("      Model sẵn sàng")


def start_server():
    port = os.environ.get("ALPR_PORT", "8000")
    print("\n" + BANNER)
    print("  XONG! Giao diện sẽ tự mở trong trình duyệt.")
    print(f"  Nếu không tự mở, bạn tự mở link: http://localhost:{port}")
    print("")
    print("  >>> ĐỂ TẮT: quay lại cửa sổ này, bấm Ctrl+C hoặc đóng cửa sổ.")
    print(BANNER + "\n")
    subprocess.run(
        [str(PY), "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", port],
        cwd=str(HERE), env=dict(os.environ),
    )


if __name__ == "__main__":
    print(BANNER)
    print("  NHẬN DIỆN BIỂN SỐ XE — bản chạy tại máy bạn")
    print("  (cứ để cửa sổ này mở trong lúc dùng)")
    print(BANNER)

    step(1, 5, "Kiểm tra Python")
    check_python()

    step(2, 5, "Chuẩn bị môi trường riêng")
    make_venv()

    step(3, 5, "Cài thư viện")
    install_deps()

    step(4, 5, "Chuẩn bị model nhận diện")
    download_models()

    step(5, 5, "Khởi động giao diện")
    start_server()

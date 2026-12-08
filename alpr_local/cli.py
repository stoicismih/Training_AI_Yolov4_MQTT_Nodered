"""
cli.py — chạy nhận diện từ dòng lệnh (ảnh, thư mục, video, webcam).

Ví dụ:
    python cli.py anh.jpg
    python cli.py ./anh/ --json ketqua.jsonl --save-dir ./out
    python cli.py video.mp4 --save-video out.mp4 --every 5
    python cli.py 0 --camera 30          # webcam index 0, ~30 frame
    python cli.py video.mp4 --rtsp out    # in ra stdout theo dõi realtime
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

import cv2

import alpr_core as core

IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}


def handle_image(path: str, args, fp=None) -> list[dict]:
    plates = core.recognize(core.read_image(path))
    rows = [p.to_dict() for p in plates]
    for p in plates:
        print(f"{os.path.basename(path):40s} {p.text_display:16s} score={p.score:.3f} det={p.det_conf:.3f}"
              f" {('[' + p.province + ']') if p.province else ''}")
    if not plates:
        print(f"{os.path.basename(path):40s} (không thấy biển)")
    if args.save_dir:
        os.makedirs(args.save_dir, exist_ok=True)
        vis = core.annotate(core.read_image(path), plates)
        outp = os.path.join(args.save_dir, os.path.splitext(os.path.basename(path))[0] + "_alpr.jpg")
        cv2.imwrite(outp, vis)
    if fp:
        for r in rows:
            fp.write(json.dumps({"file": path, **r}, ensure_ascii=False) + "\n")
    return rows


def handle_video(src, args, is_camera: bool, fp=None):
    cap = cv2.VideoCapture(src)
    if not cap.isOpened():
        sys.exit(f"Không mở được nguồn video: {src}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    writer = None
    if args.save_video:
        writer = cv2.VideoWriter(args.save_video, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    idx = seen = 0
    last_log = 0.0
    max_frames = args.camera if is_camera else None
    t_start = time.perf_counter()
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            idx += 1
            if max_frames and idx > max_frames:
                break
            if idx % max(1, args.every) != 0:
                if writer:
                    writer.write(frame)
                continue
            plates = core.recognize(frame)
            seen += len(plates)
            vis = core.annotate(frame, plates)
            if writer:
                writer.write(vis)
            if args.rtsp or time.perf_counter() - last_log > 0.5:
                for p in plates:
                    line = json.dumps({"frame": idx, "t": round(idx / fps, 2), "plate": p.text,
                                       "display": p.text_display, "score": p.score}, ensure_ascii=False)
                    print(line, flush=True)
                    if fp:
                        fp.write(line + "\n")
                last_log = time.perf_counter()
            if args.show:
                cv2.imshow("ALPR", vis)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        if writer:
            writer.release()
        if args.show:
            try:
                cv2.destroyAllWindows()
            except cv2.error:
                pass
        dur = time.perf_counter() - t_start
        print(f"\n[done] {idx} frame, {seen} biển, {dur:.1f}s "
              f"(~{idx / max(dur, 1e-6):.1f} fps)", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description="ALPR self-host CLI")
    ap.add_argument("source", help="ảnh / thư mục / video / index webcam (0)")
    ap.add_argument("--json", help="ghi kết quả ra file JSONL")
    ap.add_argument("--save-dir", help="thư mục lưu ảnh đã vẽ box")
    ap.add_argument("--save-video", help="ghi video đã vẽ box")
    ap.add_argument("--every", type=int, default=1, help="chạy nhận diện mỗi N frame (video)")
    ap.add_argument("--camera", type=int, default=200, help="số frame tối đa khi dùng webcam")
    ap.add_argument("--show", action="store_true", help="hiện cửa sổ video (cần GUI)")
    ap.add_argument("--rtsp", action="store_true", help="in mọi phát hiện ngay (dùng với RTSP)")
    args = ap.parse_args()

    fp = open(args.json, "w", encoding="utf-8") if args.json else None
    try:
        src = args.source
        if src.isdigit():                     # webcam
            handle_video(int(src), args, True, fp)
        elif os.path.isdir(src):
            files = sorted(f for f in os.listdir(src) if os.path.splitext(f)[1].lower() in IMG_EXT)
            print(f"{len(files)} ảnh trong {src}\n")
            for f in files:
                handle_image(os.path.join(src, f), args, fp)
        elif os.path.splitext(src)[1].lower() in IMG_EXT:
            handle_image(src, args, fp)
        else:
            handle_video(src, args, False, fp)
    finally:
        if fp:
            fp.close()


if __name__ == "__main__":
    main()

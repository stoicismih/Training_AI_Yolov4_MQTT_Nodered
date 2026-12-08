"""
client.py — thay thế code đang gọi Plate Recognizer.

Trước:
    requests.post("https://api.platerecognizer.com/v1/plate-reader/", headers={"Authorization": "Token xxx"}, ...)

Sau:
    chỉ đổi BASE_URL sang server của bạn. Không cần token.
"""

import requests

BASE_URL = "http://127.0.0.1:8000"   # server self-host của bạn


def read_plate(image_path: str) -> list[dict]:
    with open(image_path, "rb") as f:
        r = requests.post(
            f"{BASE_URL}/v1/plate-reader",
            files={"upload_file": f},
            params={"api_style": "true"},   # format giống Plate Recognizer
            timeout=30,
        )
    r.raise_for_status()
    data = r.json()
    return [
        {
            "plate": p["plate"],
            "display": p["plate_display"],
            "score": p["score"],
            "province": p["region"]["province"],
        }
        for p in data["results"]
    ]


if __name__ == "__main__":
    import sys

    for p in read_plate(sys.argv[1] if len(sys.argv) > 1 else "test.jpg"):
        print(f"{p['display']:16s} score={p['score']:.3f}  {p['province'] or ''}")

#!/bin/bash
# Bấm đúp file này (macOS/Linux). Nếu macOS báo "không mở được":
#   chuột phải vào file → Open → Open
cd "$(dirname "$0")" || exit 1

if command -v python3 >/dev/null 2>&1; then
    python3 "CHAY-TAT-CA.py"
else
    echo
    echo "============================================================"
    echo "  KHONG TIM THAY PYTHON TREN MAY"
    echo "============================================================"
    echo
    echo "  macOS:  mo Terminal, chay:  brew install python"
    echo "          (neu chua co brew: xem https://brew.sh)"
    echo "  Ubuntu: sudo apt install python3 python3-venv python3-pip"
    echo
    read -r -p "Nhan Enter de dong..."
fi

#!/bin/bash

echo ""
echo " ╔══════════════════════════════════════╗"
echo " ║       🤖 SmartBot Pro v2.0           ║"
echo " ╚══════════════════════════════════════╝"
echo ""

# التحقق من Python
if ! command -v python3 &> /dev/null; then
    echo " ❌ Python3 غير مثبت!"
    echo " Linux:  sudo apt install python3 python3-pip"
    echo " macOS:  brew install python"
    exit 1
fi

# التحقق من المكتبات
echo " 🔍 التحقق من المكتبات..."
if ! python3 -c "import pyautogui" &> /dev/null; then
    echo " 📦 تثبيت المكتبات..."
    pip3 install -r requirements.txt
fi

# متطلبات Linux الإضافية
if [[ "$OSTYPE" == "linux-gnu"* ]]; then
    if ! command -v tesseract &> /dev/null; then
        echo " ⚠️  Tesseract غير مثبت."
        echo "     sudo apt install tesseract-ocr tesseract-ocr-ara"
    fi
    # xdotool مطلوب لبعض ميزات PyAutoGUI على Linux
    if ! command -v xdotool &> /dev/null; then
        echo " ⚠️  يُنصح بتثبيت: sudo apt install xdotool"
    fi
fi

echo " ✅ جاري التشغيل..."
echo ""
python3 smart_bot_pro.py

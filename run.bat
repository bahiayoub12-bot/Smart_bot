@echo off
chcp 65001 >nul
title SmartBot Pro — تشغيل

echo.
echo  ╔══════════════════════════════════════╗
echo  ║       🤖 SmartBot Pro v2.0           ║
echo  ╚══════════════════════════════════════╝
echo.

:: التحقق من Python
python --version >nul 2>&1
if errorlevel 1 (
    echo  ❌ Python غير مثبت!
    echo  📥 حمّله من: https://python.org/downloads
    echo.
    pause
    exit /b 1
)

:: التحقق من المكتبات وتثبيتها إن لزم
echo  🔍 التحقق من المكتبات...
pip show pyautogui >nul 2>&1
if errorlevel 1 (
    echo  📦 تثبيت المكتبات المطلوبة...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo  ❌ فشل تثبيت المكتبات
        pause
        exit /b 1
    )
)

echo  ✅ كل شيء جاهز — جاري التشغيل...
echo.
python smart_bot_pro.py

if errorlevel 1 (
    echo.
    echo  ❌ حدث خطأ. راجع السجل في مجلد bot_logs
    pause
)

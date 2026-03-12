@echo off
chcp 65001 >nul
title SmartBot Pro — بناء EXE

echo.
echo  ╔══════════════════════════════════════════════╗
echo  ║    🔨 SmartBot Pro — بناء ملف EXE           ║
echo  ╚══════════════════════════════════════════════╝
echo.

:: التحقق من Python
python --version >nul 2>&1
if errorlevel 1 (
    echo  ❌ Python غير مثبت!
    pause
    exit /b 1
)

:: تثبيت PyInstaller إن لم يكن موجوداً
pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo  📦 تثبيت PyInstaller...
    pip install pyinstaller
)

:: تثبيت باقي المكتبات
echo  📦 التحقق من المكتبات...
pip install -r requirements.txt -q

:: تنظيف البناء السابق
echo  🧹 تنظيف ملفات البناء القديمة...
if exist build  rmdir /s /q build
if exist dist   rmdir /s /q dist
if exist SmartBotPro.spec del /q SmartBotPro.spec

:: بناء EXE
echo.
echo  🔨 جاري البناء... (قد يستغرق دقيقة أو أكثر)
echo.

pyinstaller ^
    --onefile ^
    --windowed ^
    --name "SmartBotPro" ^
    --add-data "assets;assets" ^
    --hidden-import "PIL._tkinter_finder" ^
    --hidden-import "cv2" ^
    --hidden-import "numpy" ^
    --collect-all "pytesseract" ^
    smart_bot_pro.py

:: التحقق من نجاح البناء
if errorlevel 1 (
    echo.
    echo  ❌ فشل البناء! راجع الأخطاء أعلاه.
    pause
    exit /b 1
)

:: نسخ الملفات الضرورية بجانب EXE
echo.
echo  📁 نسخ الملفات المطلوبة...
if not exist dist\assets mkdir dist\assets
copy requirements.txt dist\ >nul

:: إنشاء مجلدات العمل
mkdir dist\bot_logs   2>nul
mkdir dist\snips      2>nul
mkdir dist\screenshots 2>nul

echo.
echo  ╔══════════════════════════════════════════════════╗
echo  ║  ✅ تم البناء بنجاح!                             ║
echo  ║                                                  ║
echo  ║  📂 الملف الناتج: dist\SmartBotPro.exe          ║
echo  ║                                                  ║
echo  ║  ⚠️  ملاحظة: Tesseract يجب تثبيته منفصلاً       ║
echo  ║  وتحديد مساره من الإعدادات داخل البرنامج        ║
echo  ╚══════════════════════════════════════════════════╝
echo.

:: فتح مجلد dist تلقائياً
explorer dist

pause

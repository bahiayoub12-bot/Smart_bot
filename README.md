<div align="center">

# 🤖 SmartBot Pro

**أداة أتمتة سطح المكتب الذكية — مبنية بـ Python**

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue?logo=python)](https://python.org)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey)](.)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Version](https://img.shields.io/badge/Version-2.0.0-orange)](.)

أتمتة أي مهمة متكررة على حاسوبك باستخدام التعرف على الصور، قراءة النصوص، وواجهة رسومية احترافية — بدون أي خبرة برمجية مسبقة.

</div>

---

## ✨ المميزات

| الميزة | الوصف |
|--------|-------|
| 🖼 **Image Recognition** | يجد أي زر أو أيقونة على الشاشة وينقر عليها تلقائياً |
| 📖 **OCR** | يقرأ النصوص من الشاشة (عربي + إنجليزي) ويحفظها في الذاكرة |
| 🧠 **bot_memory** | مشاركة البيانات بين المهام — اقرأ قيمة ثم اكتبها في مكان آخر |
| ⚠️ **Smart Error Handling** | لكل مهمة سياسة فشل: إيقاف / تخطي / إعادة المحاولة |
| ✂️ **Snipping Tool** | التقط أي عنصر على الشاشة وأضفه كمهمة بنقرة واحدة |
| ⚙️ **config.json** | احفظ مسار Tesseract وكل الإعدادات بدون تعديل الكود |
| 📡 **Logging** | سجل كامل لكل عملية في ملف `.log` مع الواجهة |
| 💾 **حفظ / تحميل** | احفظ سلسلة مهامك كـ JSON وشغّلها متى تريد |

---

## 🚀 التشغيل السريع

### الطريقة 1 — تشغيل مباشر (Windows)
```
انقر مرتين على: run.bat
```

### الطريقة 2 — سطر الأوامر
```bash
# تثبيت المتطلبات
pip install -r requirements.txt

# تشغيل البوت
python smart_bot_pro.py
```

### الطريقة 3 — ملف EXE جاهز
```
انقر مرتين على: build.bat
ثم شغّل: dist/SmartBotPro.exe
```

---

## 📋 المتطلبات

```
Python 3.8 أو أحدث
```

**Tesseract OCR (لميزة قراءة النصوص):**
- **Windows:** [تحميل من هنا](https://github.com/UB-Mannheim/tesseract/wiki)
- **Linux:** `sudo apt install tesseract-ocr tesseract-ocr-ara`
- **macOS:** `brew install tesseract`

> بعد التثبيت، افتح البوت وحدد مسار `tesseract.exe` من تبويب ⚙️ الإعدادات

---

## 📁 هيكل المشروع

```
SmartBotPro/
│
├── smart_bot_pro.py      ← الكود الرئيسي
├── requirements.txt      ← المكتبات المطلوبة
├── config.json           ← الإعدادات (تُنشأ تلقائياً)
│
├── run.bat               ← تشغيل مباشر (Windows)
├── build.bat             ← بناء EXE (Windows)
├── run.sh                ← تشغيل مباشر (Linux/macOS)
│
├── bot_logs/             ← ملفات السجل
├── snips/                ← صور القصاصات
├── screenshots/          ← لقطات الشاشة
└── assets/               ← صور القوالب الخاصة بك
```

---

## 🧠 مثال: قراءة رقم وكتابته تلقائياً

```json
[
  {
    "type": "read_ocr",
    "memory_key": "invoice_number",
    "region": [100, 200, 400, 250]
  },
  {
    "type": "click_image",
    "path": "assets/input_field.png",
    "confidence": 0.85
  },
  {
    "type": "type_text",
    "text": "{{invoice_number}}"
  }
]
```

---

## 🛡️ الإيقاف الطارئ

> حرّك الماوس بسرعة إلى **الزاوية العلوية اليسرى** من الشاشة لإيقاف البوت فوراً.

---

## 📄 الرخصة

MIT License — حر الاستخدام للمشاريع الشخصية والتجارية.

---

<div align="center">
بُني بـ ❤️ باستخدام Python + PyAutoGUI + OpenCV + Tesseract
</div>

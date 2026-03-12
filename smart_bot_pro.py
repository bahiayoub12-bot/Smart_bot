"""
╔══════════════════════════════════════════════════════════════════════╗
║          SmartBot Pro v2.0 — أداة الأتمتة الاحترافية                ║
║                                                                      ║
║  المميزات:                                                           ║
║   ✦ نظام الذاكرة (bot_memory) — مشاركة البيانات بين المهام          ║
║   ✦ معالجة أخطاء ذكية (إيقاف / تخطي / إعادة المحاولة)             ║
║   ✦ بحث صور محسّن بـ OpenCV Grayscale + دعم متعدد الشاشات          ║
║   ✦ أداة قص الشاشة المدمجة (Snipping Tool)                         ║
║   ✦ Type Hinting + Docstrings احترافية                              ║
║   ✦ إعداد مسار Tesseract عبر config.json                            ║
║                                                                      ║
║  المتطلبات:                                                          ║
║   pip install pyautogui opencv-python pytesseract pillow             ║
╚══════════════════════════════════════════════════════════════════════╝
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk
from typing import Any, Callable, Dict, List, Literal, Optional, Tuple

# ══════════════════════════════════════════════════════════════════════
# الثوابت والمسارات
# ══════════════════════════════════════════════════════════════════════

VERSION       = "2.0.0"
CONFIG_FILE   = Path("config.json")
LOG_DIR       = Path("bot_logs")
SNIPS_DIR     = Path("snips")          # مجلد صور القص

LOG_DIR.mkdir(exist_ok=True)
SNIPS_DIR.mkdir(exist_ok=True)

# ── إعداد نظام السجل ─────────────────────────────────────────────────

_log_filename = LOG_DIR / f"bot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.FileHandler(_log_filename, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
_logger = logging.getLogger("SmartBot")

# ── أنواع مخصصة ──────────────────────────────────────────────────────

FailurePolicy = Literal["stop", "skip", "retry"]
LogLevel       = Literal["DEBUG", "INFO", "WARNING", "ERROR", "SUCCESS"]
Task           = Dict[str, Any]


# ══════════════════════════════════════════════════════════════════════
# مدير الإعدادات (ConfigManager)
# ══════════════════════════════════════════════════════════════════════

class ConfigManager:
    """
    يدير ملف config.json لحفظ إعدادات البوت بشكل دائم.

    الحقول المدعومة:
        tesseract_path  : المسار الكامل لـ tesseract.exe
        default_lang    : لغة OCR الافتراضية (مثال: 'ara+eng')
        mouse_pause     : التأخير بين أوامر PyAutoGUI (ثواني)
        failsafe        : تفعيل/تعطيل إيقاف الماوس الطارئ
    """

    DEFAULTS: Dict[str, Any] = {
        "tesseract_path": "",
        "default_lang":   "ara+eng",
        "mouse_pause":    0.4,
        "failsafe":       True,
    }

    def __init__(self, path: Path = CONFIG_FILE) -> None:
        self._path = path
        self._data: Dict[str, Any] = {}
        self._load()

    # ── عمليات الحفظ والتحميل ─────────────────────────────────────────

    def _load(self) -> None:
        """يحمّل الإعدادات من الملف، أو يُنشئ قيم افتراضية إن لم يوجد."""
        if self._path.exists():
            try:
                with self._path.open(encoding="utf-8") as fh:
                    self._data = {**self.DEFAULTS, **json.load(fh)}
                _logger.info(f"📋 تم تحميل الإعدادات من: {self._path}")
            except (json.JSONDecodeError, OSError) as exc:
                _logger.warning(f"⚠️ خطأ في قراءة config.json: {exc} — استخدام القيم الافتراضية")
                self._data = dict(self.DEFAULTS)
        else:
            self._data = dict(self.DEFAULTS)
            self.save()

    def save(self) -> None:
        """يحفظ الإعدادات الحالية في ملف JSON."""
        try:
            with self._path.open("w", encoding="utf-8") as fh:
                json.dump(self._data, fh, ensure_ascii=False, indent=2)
        except OSError as exc:
            _logger.error(f"❌ فشل حفظ الإعدادات: {exc}")

    # ── الوصول للقيم ──────────────────────────────────────────────────

    def get(self, key: str, default: Any = None) -> Any:
        """يُرجع قيمة مفتاح، أو القيمة الافتراضية إن لم يوجد."""
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """يُحدّث قيمة مفتاح ويحفظ الملف فوراً."""
        self._data[key] = value
        self.save()

    def as_dict(self) -> Dict[str, Any]:
        """يُرجع نسخة من جميع الإعدادات."""
        return dict(self._data)


# ══════════════════════════════════════════════════════════════════════
# محرك الأتمتة (SmartBotEngine)
# ══════════════════════════════════════════════════════════════════════

class SmartBotEngine:
    """
    المحرك الأساسي للبوت الذكي.

    المسؤوليات:
        - تحميل المكتبات بشكل آمن
        - تنفيذ المهام مع معالجة الأخطاء
        - إدارة الذاكرة المشتركة (bot_memory)
        - البحث عن الصور بـ OpenCV Grayscale
        - قراءة النصوص عبر Tesseract OCR

    Attributes:
        bot_memory: قاموس مشترك لتبادل البيانات بين المهام.
        is_running: حالة التشغيل الحالية.
    """

    def __init__(
        self,
        config:       ConfigManager,
        log_callback: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        self._config       = config
        self._log_callback = log_callback
        self.is_running    = False

        # ── الذاكرة المشتركة بين المهام ──────────────────────────────
        self.bot_memory: Dict[str, Any] = {}

        # ── المكتبات الخارجية ─────────────────────────────────────────
        self.pag:         Any = None   # pyautogui
        self.cv2:         Any = None   # opencv
        self.pytess:      Any = None   # pytesseract
        self.ImageGrab:   Any = None   # PIL.ImageGrab
        self.PILImage:    Any = None   # PIL.Image

        self._init_libs()

    # ── تهيئة المكتبات ────────────────────────────────────────────────

    def _init_libs(self) -> None:
        """يحمّل جميع المكتبات الخارجية المطلوبة بشكل آمن."""

        # PyAutoGUI
        try:
            import pyautogui as pag
            pag.FAILSAFE = self._config.get("failsafe", True)
            pag.PAUSE    = self._config.get("mouse_pause", 0.4)
            self.pag = pag
            self._log("✅ PyAutoGUI جاهزة", "INFO")
        except ImportError:
            self._log("❌ PyAutoGUI غير مثبتة — pip install pyautogui", "ERROR")

        # OpenCV
        try:
            import cv2
            self.cv2 = cv2
            self._log("✅ OpenCV جاهزة (Grayscale مفعّل)", "INFO")
        except ImportError:
            self._log("⚠️ OpenCV غير مثبتة — pip install opencv-python", "WARNING")

        # Pillow + Pytesseract
        try:
            from PIL import ImageGrab, Image
            import pytesseract

            tess_path = self._config.get("tesseract_path", "")
            if tess_path and Path(tess_path).exists():
                pytesseract.pytesseract.tesseract_cmd = tess_path
                self._log(f"✅ Tesseract: {tess_path}", "INFO")
            else:
                self._log("⚠️ مسار Tesseract غير محدد — استخدام PATH النظام", "WARNING")

            self.pytess    = pytesseract
            self.ImageGrab = ImageGrab
            self.PILImage  = Image
            self._log("✅ Tesseract/OCR جاهزة", "INFO")
        except ImportError:
            self._log("⚠️ Pytesseract/Pillow غير مثبتة — pip install pytesseract pillow", "WARNING")

    def reload_tesseract_path(self) -> None:
        """يُحدّث مسار Tesseract من الإعدادات دون إعادة تشغيل البوت."""
        if not self.pytess:
            return
        tess_path = self._config.get("tesseract_path", "")
        if tess_path and Path(tess_path).exists():
            self.pytess.pytesseract.tesseract_cmd = tess_path
            self._log(f"🔄 تم تحديث مسار Tesseract: {tess_path}", "INFO")

    # ── نظام السجل ────────────────────────────────────────────────────

    def _log(self, message: str, level: str = "INFO") -> None:
        """
        يسجّل رسالة في ملف السجل والواجهة الرسومية.

        Args:
            message: نص الرسالة.
            level:   مستوى الرسالة (INFO / WARNING / ERROR / SUCCESS).
        """
        log_fn = getattr(_logger, level.lower(), _logger.info)
        log_fn(message)
        if self._log_callback:
            self._log_callback(message, level)

    # ── البحث عن الصور بـ OpenCV ──────────────────────────────────────

    def find_image_on_screen(
        self,
        template_path: str,
        confidence:    float = 0.85,
        grayscale:     bool  = True,
    ) -> Optional[Tuple[int, int]]:
        """
        يبحث عن صورة على *جميع الشاشات* باستخدام OpenCV مع Grayscale.

        الخوارزمية:
            1. التقاط لقطة شاشة كاملة (تشمل شاشات متعددة).
            2. تحويل الصورتين (الشاشة + القالب) إلى Grayscale لتسريع المطابقة.
            3. استخدام cv2.matchTemplate مع TM_CCOEFF_NORMED.
            4. إرجاع مركز أفضل تطابق إذا تجاوز عتبة confidence.

        Args:
            template_path: المسار الكامل لصورة القالب (PNG).
            confidence:    الحد الأدنى لدرجة التطابق (0.0 – 1.0).
            grayscale:     تحويل للرمادي لتسريع المعالجة (افتراضي: True).

        Returns:
            (x, y) مركز التطابق على الشاشة، أو None إن لم يوجد.
        """
        if not self.cv2 or not self.ImageGrab:
            self._log("❌ OpenCV أو Pillow غير متاحة", "ERROR")
            return None

        if not Path(template_path).exists():
            self._log(f"❌ ملف الصورة غير موجود: {template_path}", "ERROR")
            return None

        # التقاط الشاشة الكاملة (all_screens=True يدعم الشاشات المتعددة)
        try:
            screenshot = self.ImageGrab.grab(all_screens=True)
        except TypeError:
            # إصدارات Pillow القديمة لا تدعم all_screens
            screenshot = self.ImageGrab.grab()

        screen_np = self.cv2.cvtColor(
            self.cv2.cvtColor(
                __import__("numpy").array(screenshot),
                self.cv2.COLOR_RGB2BGR
            ),
            self.cv2.COLOR_BGR2GRAY if grayscale else self.cv2.COLOR_BGR2BGR,
        )

        template = self.cv2.imread(template_path, self.cv2.IMREAD_GRAYSCALE if grayscale else self.cv2.IMREAD_COLOR)
        if template is None:
            self._log(f"❌ تعذّر قراءة الصورة: {template_path}", "ERROR")
            return None

        result  = self.cv2.matchTemplate(screen_np, template, self.cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = self.cv2.minMaxLoc(result)

        if max_val >= confidence:
            h, w = template.shape[:2]
            center_x = max_loc[0] + w // 2
            center_y = max_loc[1] + h // 2
            self._log(f"🎯 تطابق {max_val:.2%} عند ({center_x}, {center_y})", "INFO")
            return center_x, center_y

        self._log(f"⚠️ أفضل تطابق كان {max_val:.2%} < {confidence:.2%}", "WARNING")
        return None

    def click_on_image(
        self,
        template_path: str,
        confidence:    float = 0.85,
        timeout:       int   = 10,
        on_failure:    FailurePolicy = "stop",
        retries:       int   = 3,
    ) -> bool:
        """
        يبحث عن صورة على الشاشة وينقر عليها مع معالجة فشل متقدمة.

        Args:
            template_path: مسار صورة القالب.
            confidence:    دقة التطابق (0–1).
            timeout:       ثواني الانتظار في كل محاولة.
            on_failure:    سياسة الفشل: 'stop' | 'skip' | 'retry'.
            retries:       عدد مرات إعادة المحاولة (فعّال مع on_failure='retry').

        Returns:
            True عند النجاح، False عند الفشل.
        """
        attempts = retries if on_failure == "retry" else 1

        for attempt in range(1, attempts + 1):
            if attempts > 1:
                self._log(f"🔁 محاولة {attempt}/{attempts}", "INFO")

            deadline = time.time() + timeout
            while time.time() < deadline:
                pos = self.find_image_on_screen(template_path, confidence)
                if pos:
                    self.pag.moveTo(pos[0], pos[1], duration=0.25)
                    self.pag.click()
                    self._log(f"✅ نقر ناجح على ({pos[0]}, {pos[1]})", "INFO")
                    return True
                time.sleep(0.4)

        self._log(f"❌ فشل البحث عن: {Path(template_path).name}", "ERROR")
        return False

    # ── قراءة النصوص (OCR) ────────────────────────────────────────────

    def read_screen_text(
        self,
        region:      Optional[Tuple[int, int, int, int]] = None,
        lang:        Optional[str]                        = None,
        memory_key:  Optional[str]                        = None,
    ) -> str:
        """
        يلتقط منطقة من الشاشة ويقرأ نصها باستخدام Tesseract OCR.

        Args:
            region:     (x1, y1, x2, y2) — None لالتقاط الشاشة كاملة.
            lang:       رمز اللغة (مثال: 'ara', 'eng', 'ara+eng').
                        يستخدم default_lang من الإعدادات إن لم يُحدَّد.
            memory_key: إن حُدّد، يُحفظ النص المقروء في bot_memory[memory_key].

        Returns:
            النص المستخرج من الصورة (مع إزالة المسافات الزائدة).
        """
        if not self.pytess or not self.ImageGrab:
            self._log("❌ Pytesseract / Pillow غير متاحة", "ERROR")
            return ""

        lang = lang or self._config.get("default_lang", "ara+eng")

        try:
            self._log("📸 التقاط منطقة للقراءة...", "INFO")
            screenshot = self.ImageGrab.grab(bbox=region)
            text = self.pytess.image_to_string(screenshot, lang=lang).strip()

            preview = text[:80] + ("…" if len(text) > 80 else "")
            self._log(f"📖 OCR [{len(text)} حرف]: {preview}", "INFO")

            # حفظ في الذاكرة المشتركة إن طُلب
            if memory_key:
                self.bot_memory[memory_key] = text
                self._log(f"💾 حُفظ في bot_memory['{memory_key}']", "INFO")

            return text

        except Exception as exc:
            self._log(f"❌ خطأ OCR: {exc}", "ERROR")
            return ""

    # ── تنفيذ سلسلة المهام ────────────────────────────────────────────

    def execute_task_sequence(
        self,
        tasks:       List[Task],
        stop_event:  threading.Event,
        progress_cb: Optional[Callable[[int, int], None]] = None,
    ) -> None:
        """
        ينفذ قائمة المهام بالترتيب مع دعم كامل للإيقاف والأخطاء.

        بنية المهمة (Task):
            type         : نوع المهمة (انظر القائمة أدناه)
            on_failure   : 'stop' | 'skip' | 'retry'  (افتراضي: 'skip')
            retries      : عدد محاولات الإعادة            (افتراضي: 3)
            delay_after  : ثواني انتظار بعد المهمة       (افتراضي: 0.2)

        أنواع المهام المدعومة:
            click_image  : البحث عن صورة والنقر عليها
            click_coords : النقر على إحداثيات محددة
            type_text    : كتابة نص (يدعم {{memory_key}} لاستدعاء الذاكرة)
            wait         : انتظار عدد ثوانٍ
            hotkey       : اختصار لوحة مفاتيح
            read_ocr     : قراءة نص من الشاشة وحفظه في الذاكرة
            screenshot   : التقاط لقطة شاشة وحفظها
            clear_memory : مسح bot_memory

        Args:
            tasks:       قائمة المهام.
            stop_event:  حدث الإيقاف من الواجهة.
            progress_cb: دالة اختيارية تُستدعى بـ (رقم_المهمة, الإجمالي).
        """
        self.is_running = True
        total = len(tasks)
        self._log(f"🚀 بدء تنفيذ {total} مهمة | ذاكرة: {self.bot_memory}", "INFO")

        for idx, task in enumerate(tasks, start=1):
            if stop_event.is_set():
                self._log("🛑 إيقاف المستخدم", "WARNING")
                break

            if progress_cb:
                progress_cb(idx, total)

            t_type      = task.get("type", "")
            on_failure: FailurePolicy = task.get("on_failure", "skip")
            retries     = int(task.get("retries", 3))
            delay_after = float(task.get("delay_after", 0.2))

            self._log(f"▶ [{idx}/{total}] {t_type}", "INFO")

            success = self._dispatch_task(task, t_type, on_failure, retries)

            if not success:
                if on_failure == "stop":
                    self._log(f"🛑 توقف بسبب فشل المهمة [{idx}]: {t_type}", "ERROR")
                    break
                elif on_failure == "skip":
                    self._log(f"⏭ تخطي المهمة [{idx}]", "WARNING")
                # retry: تمت المحاولات بالفعل داخل click_on_image

            time.sleep(delay_after)

        self.is_running = False
        self._log("✅ انتهى تنفيذ جميع المهام", "INFO")

    def _dispatch_task(
        self,
        task:       Task,
        t_type:     str,
        on_failure: FailurePolicy,
        retries:    int,
    ) -> bool:
        """
        يوزّع مهمة واحدة على الدالة المناسبة.

        Returns:
            True إن نجحت المهمة، False عند الفشل.
        """
        try:
            # ── النقر بالصورة ──────────────────────────────────────────
            if t_type == "click_image":
                return self.click_on_image(
                    template_path = task.get("path", ""),
                    confidence    = float(task.get("confidence", 0.85)),
                    timeout       = int(task.get("timeout", 10)),
                    on_failure    = on_failure,
                    retries       = retries,
                )

            # ── النقر بالإحداثيات ──────────────────────────────────────
            elif t_type == "click_coords":
                x, y = int(task.get("x", 0)), int(task.get("y", 0))
                self.pag.click(x, y)
                self._log(f"🖱 نقر ({x}, {y})", "INFO")
                return True

            # ── كتابة نص (مع دعم {{متغير}}) ────────────────────────────
            elif t_type == "type_text":
                text: str = task.get("text", "")
                # استبدال {{key}} بقيم من bot_memory
                for key, val in self.bot_memory.items():
                    text = text.replace(f"{{{{{key}}}}}", str(val))
                self.pag.write(text, interval=0.04)
                self._log(f"⌨ كتابة: {text[:40]}", "INFO")
                return True

            # ── انتظار ─────────────────────────────────────────────────
            elif t_type == "wait":
                secs = float(task.get("seconds", 1))
                self._log(f"⏳ انتظار {secs}s", "INFO")
                time.sleep(secs)
                return True

            # ── اختصار لوحة مفاتيح ─────────────────────────────────────
            elif t_type == "hotkey":
                keys: List[str] = task.get("keys", [])
                self.pag.hotkey(*keys)
                self._log(f"⌨ اختصار: {'+'.join(keys)}", "INFO")
                return True

            # ── قراءة OCR وحفظها في الذاكرة ────────────────────────────
            elif t_type == "read_ocr":
                region     = task.get("region", None)
                memory_key = task.get("memory_key", None)
                lang       = task.get("lang", None)
                result = self.read_screen_text(region=region, lang=lang, memory_key=memory_key)
                task["_result"] = result   # حفظ نتيجة في المهمة للمراجعة
                return bool(result)

            # ── لقطة شاشة ──────────────────────────────────────────────
            elif t_type == "screenshot":
                save_path = task.get("save_path") or f"screenshot_{int(time.time())}.png"
                self.pag.screenshot(save_path)
                self._log(f"📷 لقطة: {save_path}", "INFO")
                return True

            # ── مسح الذاكرة ────────────────────────────────────────────
            elif t_type == "clear_memory":
                keys_to_clear: List[str] = task.get("keys", [])
                if keys_to_clear:
                    for k in keys_to_clear:
                        self.bot_memory.pop(k, None)
                    self._log(f"🗑 مسح من الذاكرة: {keys_to_clear}", "INFO")
                else:
                    self.bot_memory.clear()
                    self._log("🗑 مسح الذاكرة بالكامل", "INFO")
                return True

            else:
                self._log(f"⚠️ نوع مهمة غير معروف: {t_type}", "WARNING")
                return False

        except Exception as exc:
            self._log(f"❌ استثناء في {t_type}: {exc}", "ERROR")
            return False


# ══════════════════════════════════════════════════════════════════════
# أداة قص الشاشة (SnippingOverlay)
# ══════════════════════════════════════════════════════════════════════

class SnippingOverlay:
    """
    نافذة شفافة تمتد على الشاشة كاملة تُتيح للمستخدم سحب مستطيل
    لتحديد منطقة، ثم حفظها كصورة PNG جاهزة للاستخدام كقالب.

    الاستخدام:
        overlay = SnippingOverlay(on_save=callback)
        overlay.start()   # يفتح الشاشة ويُعيد التحكم بعد الانتهاء
    """

    def __init__(self, on_save: Callable[[str], None]) -> None:
        """
        Args:
            on_save: دالة تُستدعى بمسار الصورة المحفوظة بعد القص.
        """
        self._on_save = on_save
        self._start_x = self._start_y = 0
        self._rect_id: Optional[int] = None

    def start(self) -> None:
        """يفتح نافذة التحديد على الشاشة الكاملة."""
        self._root = tk.Toplevel()
        self._root.attributes("-fullscreen", True)
        self._root.attributes("-alpha", 0.25)
        self._root.attributes("-topmost", True)
        self._root.configure(cursor="crosshair", bg="navy")
        self._root.title("قص الشاشة — اسحب لتحديد المنطقة")

        self._canvas = tk.Canvas(
            self._root,
            cursor="crosshair",
            bg="navy",
            highlightthickness=0,
        )
        self._canvas.pack(fill="both", expand=True)

        # إرشادات للمستخدم
        self._canvas.create_text(
            self._root.winfo_screenwidth() // 2,
            30,
            text="اسحب بالماوس لتحديد المنطقة المطلوبة • ESC للإلغاء",
            fill="white",
            font=("Arial", 14, "bold"),
        )

        self._canvas.bind("<ButtonPress-1>",   self._on_press)
        self._canvas.bind("<B1-Motion>",        self._on_drag)
        self._canvas.bind("<ButtonRelease-1>",  self._on_release)
        self._root.bind("<Escape>",             lambda _: self._root.destroy())

    def _on_press(self, event: tk.Event) -> None:
        self._start_x, self._start_y = event.x, event.y
        if self._rect_id:
            self._canvas.delete(self._rect_id)

    def _on_drag(self, event: tk.Event) -> None:
        if self._rect_id:
            self._canvas.delete(self._rect_id)
        self._rect_id = self._canvas.create_rectangle(
            self._start_x, self._start_y, event.x, event.y,
            outline="#00aaff", width=2, fill="#00aaff", stipple="gray25",
        )

    def _on_release(self, event: tk.Event) -> None:
        x1 = min(self._start_x, event.x)
        y1 = min(self._start_y, event.y)
        x2 = max(self._start_x, event.x)
        y2 = max(self._start_y, event.y)

        self._root.destroy()

        if (x2 - x1) < 10 or (y2 - y1) < 10:
            _logger.warning("⚠️ المنطقة المحددة صغيرة جداً")
            return

        self._capture_and_save(x1, y1, x2, y2)

    def _capture_and_save(self, x1: int, y1: int, x2: int, y2: int) -> None:
        """يلتقط المنطقة المحددة ويحفظها كـ PNG."""
        try:
            from PIL import ImageGrab
            # تأخير قصير لإغلاق النافذة قبل اللقطة
            time.sleep(0.15)
            img      = ImageGrab.grab(bbox=(x1, y1, x2, y2))
            filename = SNIPS_DIR / f"snip_{int(time.time())}.png"
            img.save(filename)
            _logger.info(f"✂️ تم حفظ القصاصة: {filename}")
            self._on_save(str(filename))
        except Exception as exc:
            _logger.error(f"❌ خطأ في حفظ القصاصة: {exc}")


# ══════════════════════════════════════════════════════════════════════
# واجهة المستخدم الرسومية (SmartBotGUI)
# ══════════════════════════════════════════════════════════════════════

class SmartBotGUI:
    """
    الواجهة الرسومية الاحترافية لـ SmartBot Pro.

    التبويبات:
        المهام   : إدارة وتشغيل قائمة المهام
        الذاكرة  : عرض bot_memory في الوقت الفعلي
        الإعدادات: ضبط مسار Tesseract والخيارات الأخرى
        السجل    : متابعة جميع العمليات

    Threading:
        جميع عمليات البوت تعمل في thread مستقل.
        التحديثات على الواجهة تتم دائماً عبر root.after() لضمان
        سلامة Tkinter.
    """

    # ── نظام الألوان ──────────────────────────────────────────────────
    C = {
        "bg":      "#0d1117",
        "panel":   "#161b22",
        "border":  "#30363d",
        "accent":  "#58a6ff",
        "green":   "#3fb950",
        "yellow":  "#d29922",
        "red":     "#f85149",
        "text":    "#c9d1d9",
        "muted":   "#8b949e",
        "btn":     "#21262d",
        "btn2":    "#2d333b",
    }

    def __init__(self) -> None:
        self._config = ConfigManager()
        self._engine = SmartBotEngine(
            config       = self._config,
            log_callback = self._thread_safe_log,
        )
        self._tasks:      List[Task]       = []
        self._stop_event: threading.Event  = threading.Event()

        self._root = tk.Tk()
        self._root.title(f"🤖 SmartBot Pro v{VERSION}")
        self._root.geometry("1050x720")
        self._root.configure(bg=self.C["bg"])
        self._root.resizable(True, True)
        self._root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._build_ui()
        self._refresh_memory_view()

    # ── بناء الواجهة ─────────────────────────────────────────────────

    def _build_ui(self) -> None:
        """يبني الهيكل الكامل للواجهة."""

        # شريط العنوان
        self._build_header()

        # شريط التبويبات
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Dark.TNotebook",
            background=self.C["bg"], borderwidth=0,
        )
        style.configure(
            "Dark.TNotebook.Tab",
            background=self.C["btn"], foreground=self.C["muted"],
            padding=[14, 6], font=("Courier New", 10),
        )
        style.map(
            "Dark.TNotebook.Tab",
            background=[("selected", self.C["panel"])],
            foreground=[("selected", self.C["accent"])],
        )

        notebook = ttk.Notebook(self._root, style="Dark.TNotebook")
        notebook.pack(fill="both", expand=True, padx=8, pady=(4, 0))

        # تبويب المهام
        tab_tasks = tk.Frame(notebook, bg=self.C["bg"])
        notebook.add(tab_tasks, text="  📋 المهام  ")
        self._build_tasks_tab(tab_tasks)

        # تبويب الذاكرة
        tab_memory = tk.Frame(notebook, bg=self.C["bg"])
        notebook.add(tab_memory, text="  🧠 الذاكرة  ")
        self._build_memory_tab(tab_memory)

        # تبويب الإعدادات
        tab_settings = tk.Frame(notebook, bg=self.C["bg"])
        notebook.add(tab_settings, text="  ⚙️ الإعدادات  ")
        self._build_settings_tab(tab_settings)

        # تبويب السجل
        tab_log = tk.Frame(notebook, bg=self.C["bg"])
        notebook.add(tab_log, text="  📡 السجل  ")
        self._build_log_tab(tab_log)

        # شريط الحالة
        self._status_bar = tk.Label(
            self._root,
            text="⬤  جاهز",
            font=("Courier New", 10, "bold"),
            bg=self.C["border"], fg=self.C["green"],
            anchor="w", padx=12, pady=4,
        )
        self._status_bar.pack(fill="x", side="bottom")

    def _build_header(self) -> None:
        hdr = tk.Frame(self._root, bg=self.C["accent"], height=46)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        tk.Label(
            hdr,
            text=f"🤖  SmartBot Pro  v{VERSION}",
            font=("Courier New", 13, "bold"),
            bg=self.C["accent"], fg="#0d1117",
        ).pack(side="left", padx=14)

        tk.Label(
            hdr,
            text=f"📁 {_log_filename.name}",
            font=("Courier New", 9),
            bg=self.C["accent"], fg="#0d1117",
        ).pack(side="right", padx=14)

        # مؤشرات المكتبات
        libs = [
            ("PAG", self._engine.pag    is not None),
            ("CV2", self._engine.cv2    is not None),
            ("OCR", self._engine.pytess is not None),
        ]
        for name, ok in reversed(libs):
            color = "#1a7f37" if ok else "#b91c1c"
            icon  = "●" if ok else "○"
            tk.Label(
                hdr, text=f"{icon} {name}",
                font=("Courier New", 9, "bold"),
                bg=color, fg="white", padx=6, pady=2,
            ).pack(side="right", padx=2, pady=8)

    # ── تبويب المهام ─────────────────────────────────────────────────

    def _build_tasks_tab(self, parent: tk.Frame) -> None:
        pane = tk.PanedWindow(parent, orient="horizontal",
                              bg=self.C["bg"], sashwidth=5)
        pane.pack(fill="both", expand=True, padx=8, pady=8)

        # ── لوحة اليسار: قائمة المهام ──
        left = tk.Frame(pane, bg=self.C["panel"])
        pane.add(left, minsize=320)

        self._section_label(left, "📋  قائمة المهام")

        # Listbox
        lb_frame = tk.Frame(left, bg=self.C["panel"])
        lb_frame.pack(fill="both", expand=True, padx=6, pady=4)

        sb = ttk.Scrollbar(lb_frame)
        sb.pack(side="right", fill="y")

        self._tasks_lb = tk.Listbox(
            lb_frame,
            bg=self.C["bg"], fg=self.C["text"],
            selectbackground=self.C["accent"], selectforeground="#000",
            font=("Courier New", 10), bd=0, highlightthickness=0,
            yscrollcommand=sb.set, activestyle="none",
        )
        self._tasks_lb.pack(fill="both", expand=True)
        sb.config(command=self._tasks_lb.yview)

        # أزرار المهام
        btns_add = tk.Frame(left, bg=self.C["panel"])
        btns_add.pack(fill="x", padx=6)

        add_btns = [
            ("🖼  بحث عن صورة",       self._dlg_add_image),
            ("✂️  تصوير عنصر (Snip)",  self._snip_and_add),
            ("⌨️  كتابة نص",           self._dlg_add_type),
            ("📖  قراءة OCR",          self._dlg_add_ocr),
            ("⏳  انتظار",             self._dlg_add_wait),
            ("⌨️  اختصار",             self._dlg_add_hotkey),
            ("📷  لقطة شاشة",         self._add_screenshot_task),
            ("🗑  حذف المحدد",         self._delete_selected, "red"),
        ]
        for item in add_btns:
            color = item[2] if len(item) == 3 else "btn"
            self._btn(btns_add, item[0], item[1], color).pack(fill="x", pady=1)

        # أزرار التشغيل
        run_frame = tk.Frame(left, bg=self.C["panel"])
        run_frame.pack(fill="x", padx=6, pady=4)

        self._run_btn = self._btn(run_frame, "▶  تشغيل", self._run_tasks, "green", 12)
        self._run_btn.pack(fill="x", pady=2)
        self._stop_btn = self._btn(run_frame, "■  إيقاف", self._stop_tasks, "red", 12)
        self._stop_btn.pack(fill="x", pady=2)

        io_row = tk.Frame(left, bg=self.C["panel"])
        io_row.pack(fill="x", padx=6, pady=(0, 6))
        self._btn(io_row, "💾 حفظ",   self._save_tasks).pack(side="left", fill="x", expand=True, padx=(0,2))
        self._btn(io_row, "📂 تحميل", self._load_tasks).pack(side="left", fill="x", expand=True, padx=(2,0))

        # ── لوحة اليمين: شريط التقدم + إعدادات المهمة ──
        right = tk.Frame(pane, bg=self.C["panel"])
        pane.add(right, minsize=260)

        self._section_label(right, "📊  التقدم")

        # شريط التقدم
        prog_frame = tk.Frame(right, bg=self.C["panel"])
        prog_frame.pack(fill="x", padx=10, pady=6)

        self._progress_var = tk.DoubleVar(value=0)
        style = ttk.Style()
        style.configure("Green.Horizontal.TProgressbar",
                        troughcolor=self.C["border"],
                        background=self.C["green"], thickness=18)
        self._progressbar = ttk.Progressbar(
            prog_frame, variable=self._progress_var,
            maximum=100, style="Green.Horizontal.TProgressbar",
        )
        self._progressbar.pack(fill="x")
        self._progress_label = tk.Label(
            prog_frame, text="0 / 0",
            bg=self.C["panel"], fg=self.C["muted"],
            font=("Courier New", 9),
        )
        self._progress_label.pack()

        # عرض الذاكرة السريعة
        self._section_label(right, "🧠  الذاكرة (مباشر)")
        self._mini_memory = tk.Text(
            right, height=6,
            bg=self.C["bg"], fg=self.C["green"],
            font=("Courier New", 9), bd=0,
            state="disabled",
        )
        self._mini_memory.pack(fill="x", padx=10, pady=4)

    # ── تبويب الذاكرة ────────────────────────────────────────────────

    def _build_memory_tab(self, parent: tk.Frame) -> None:
        self._section_label(parent, "🧠  محتوى bot_memory")

        btn_row = tk.Frame(parent, bg=self.C["bg"])
        btn_row.pack(fill="x", padx=10, pady=4)
        self._btn(btn_row, "🔄 تحديث",        self._refresh_memory_view).pack(side="left", padx=2)
        self._btn(btn_row, "🗑 مسح الكل",      self._clear_all_memory, "red").pack(side="left", padx=2)

        self._memory_text = scrolledtext.ScrolledText(
            parent,
            bg=self.C["bg"], fg=self.C["green"],
            font=("Courier New", 11), bd=0, wrap="word",
            state="disabled",
        )
        self._memory_text.pack(fill="both", expand=True, padx=10, pady=6)

    # ── تبويب الإعدادات ───────────────────────────────────────────────

    def _build_settings_tab(self, parent: tk.Frame) -> None:
        frm = tk.Frame(parent, bg=self.C["bg"])
        frm.pack(fill="both", expand=True, padx=20, pady=20)

        fields = [
            ("مسار Tesseract (.exe):",   "tesseract_path", "path"),
            ("لغة OCR الافتراضية:",      "default_lang",   "text"),
            ("تأخير الماوس (ثانية):",    "mouse_pause",    "text"),
        ]

        self._setting_vars: Dict[str, tk.StringVar] = {}

        for i, (label_text, key, kind) in enumerate(fields):
            tk.Label(
                frm, text=label_text,
                bg=self.C["bg"], fg=self.C["text"],
                font=("Courier New", 10),
            ).grid(row=i, column=0, sticky="w", pady=8, padx=(0, 10))

            var = tk.StringVar(value=str(self._config.get(key, "")))
            self._setting_vars[key] = var

            entry = tk.Entry(
                frm, textvariable=var,
                bg=self.C["btn2"], fg=self.C["text"],
                font=("Courier New", 10), bd=0,
                insertbackground=self.C["text"], width=45,
            )
            entry.grid(row=i, column=1, sticky="ew", pady=8)

            if kind == "path":
                self._btn(
                    frm, "استعراض…",
                    lambda v=var: self._browse_tesseract(v),
                ).grid(row=i, column=2, padx=(6, 0))

        frm.columnconfigure(1, weight=1)

        # Failsafe Checkbox
        self._failsafe_var = tk.BooleanVar(value=self._config.get("failsafe", True))
        chk = tk.Checkbutton(
            frm,
            text="تفعيل الإيقاف الطارئ (حرّك الماوس لأعلى يسار الشاشة)",
            variable=self._failsafe_var,
            bg=self.C["bg"], fg=self.C["text"],
            selectcolor=self.C["btn2"],
            activebackground=self.C["bg"],
            font=("Courier New", 10),
        )
        chk.grid(row=len(fields), column=0, columnspan=3, sticky="w", pady=12)

        self._btn(frm, "💾  حفظ الإعدادات", self._save_settings, "green").grid(
            row=len(fields)+1, column=0, columnspan=3, sticky="ew", pady=6,
        )

        # معلومات
        info = (
            "💡  نصائح:\n"
            "• مسار Tesseract (Windows): C:\\Program Files\\Tesseract-OCR\\tesseract.exe\n"
            "• لغة OCR: 'ara' عربي | 'eng' إنجليزي | 'ara+eng' كليهما\n"
            "• تأخير الماوس: قيمة أعلى = تحرك أبطأ = أكثر استقراراً\n"
            "• في type_text استخدم {{اسم_المتغير}} لإدراج قيمة من الذاكرة"
        )
        tk.Label(
            frm, text=info,
            bg=self.C["panel"], fg=self.C["muted"],
            font=("Courier New", 9), justify="right",
            wraplength=560, relief="flat", padx=12, pady=10,
        ).grid(row=len(fields)+2, column=0, columnspan=3, sticky="ew", pady=12)

    # ── تبويب السجل ──────────────────────────────────────────────────

    def _build_log_tab(self, parent: tk.Frame) -> None:
        top = tk.Frame(parent, bg=self.C["bg"])
        top.pack(fill="x", padx=8, pady=4)
        self._section_label(top, "📡  سجل العمليات", pack_side="left")
        self._btn(top, "مسح", self._clear_log, font_size=9).pack(side="right", padx=4)
        self._btn(top, "📁 فتح مجلد السجلات", self._open_log_dir, font_size=9).pack(side="right", padx=4)

        self._log_text = scrolledtext.ScrolledText(
            parent,
            bg=self.C["bg"], fg=self.C["text"],
            font=("Courier New", 10), bd=0, wrap="word", state="disabled",
        )
        self._log_text.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        # ألوان مستويات السجل
        self._log_text.tag_configure("INFO",    foreground=self.C["text"])
        self._log_text.tag_configure("SUCCESS", foreground=self.C["green"])
        self._log_text.tag_configure("WARNING", foreground=self.C["yellow"])
        self._log_text.tag_configure("ERROR",   foreground=self.C["red"])
        self._log_text.tag_configure("DEBUG",   foreground=self.C["muted"])

    # ── مساعدات بناء الواجهة ─────────────────────────────────────────

    def _section_label(self, parent: tk.Widget, text: str, pack_side: str = "top") -> None:
        tk.Label(
            parent, text=text,
            font=("Courier New", 11, "bold"),
            bg=self.C["panel"], fg=self.C["accent"],
            pady=6, padx=10,
        ).pack(fill="x" if pack_side == "top" else None, side=pack_side)

    def _btn(
        self,
        parent:    tk.Widget,
        text:      str,
        command:   Callable,
        color:     str  = "btn",
        font_size: int  = 10,
    ) -> tk.Button:
        """يُنشئ زراً بتصميم موحد."""
        palette = {
            "btn":   (self.C["btn"],    self.C["text"]),
            "green": (self.C["green"],  "#0d1117"),
            "red":   (self.C["red"],    "#fff"),
            "accent":(self.C["accent"], "#0d1117"),
        }
        bg, fg = palette.get(color, palette["btn"])
        return tk.Button(
            parent, text=text, command=command,
            bg=bg, fg=fg,
            font=("Courier New", font_size),
            bd=0, relief="flat",
            activebackground=self.C["border"],
            activeforeground=self.C["text"],
            cursor="hand2", padx=6, pady=5,
        )

    # ── حوارات إضافة المهام ──────────────────────────────────────────

    def _dlg_add_image(self) -> None:
        """حوار إضافة مهمة البحث عن صورة."""
        path = filedialog.askopenfilename(
            title="اختر صورة القالب",
            filetypes=[("PNG", "*.png"), ("All", "*.*")],
        )
        if not path:
            return

        dlg = self._make_dialog("إعدادات مهمة: بحث عن صورة", 400, 280)

        fields = {}
        rows = [
            ("مسار الصورة:",       "path",       path),
            ("دقة التطابق:",       "confidence", "0.85"),
            ("مهلة الانتظار (ث):", "timeout",    "10"),
            ("إعادة المحاولة:",    "retries",    "3"),
        ]
        for i, (lbl, key, default) in enumerate(rows):
            tk.Label(dlg, text=lbl, bg=self.C["bg"], fg=self.C["text"],
                     font=("Courier New", 9)).grid(row=i, column=0, padx=10, pady=4, sticky="w")
            var = tk.StringVar(value=default)
            fields[key] = var
            tk.Entry(dlg, textvariable=var, bg=self.C["btn2"], fg=self.C["text"],
                     bd=0, width=30).grid(row=i, column=1, padx=10, pady=4)

        failure_var = tk.StringVar(value="skip")
        tk.Label(dlg, text="عند الفشل:", bg=self.C["bg"], fg=self.C["text"],
                 font=("Courier New", 9)).grid(row=len(rows), column=0, padx=10, pady=4, sticky="w")
        ttk.Combobox(dlg, textvariable=failure_var,
                     values=["stop", "skip", "retry"], width=10).grid(
            row=len(rows), column=1, padx=10, pady=4, sticky="w")

        def confirm() -> None:
            task: Task = {
                "type":       "click_image",
                "path":       fields["path"].get(),
                "confidence": float(fields["confidence"].get()),
                "timeout":    int(fields["timeout"].get()),
                "retries":    int(fields["retries"].get()),
                "on_failure": failure_var.get(),
            }
            self._push_task(task, f"🖼 بحث صورة: {Path(task['path']).name}")
            dlg.destroy()

        self._btn(dlg, "✓ إضافة", confirm, "green").grid(
            row=len(rows)+1, column=0, columnspan=2, pady=10, sticky="ew", padx=10)

    def _snip_and_add(self) -> None:
        """يفتح أداة القص ثم يضيف الصورة كمهمة."""
        self._root.iconify()   # تصغير الواجهة لترك الشاشة مرئية

        def on_saved(path: str) -> None:
            self._root.deiconify()
            task: Task = {
                "type":       "click_image",
                "path":       path,
                "confidence": 0.85,
                "timeout":    10,
                "on_failure": "skip",
            }
            self._push_task(task, f"✂️ قصاصة: {Path(path).name}")
            self._thread_safe_log(f"✂️ تم إضافة قصاصة: {path}", "SUCCESS")

        overlay = SnippingOverlay(on_save=on_saved)
        overlay.start()

    def _dlg_add_type(self) -> None:
        """حوار إضافة مهمة كتابة نص (مع دعم المتغيرات)."""
        dlg = self._make_dialog("إضافة: كتابة نص", 420, 200)

        tk.Label(dlg, text="النص (استخدم {{مفتاح}} للمتغيرات):",
                 bg=self.C["bg"], fg=self.C["text"],
                 font=("Courier New", 9)).pack(padx=14, pady=(12, 4), anchor="w")
        text_var = tk.StringVar()
        tk.Entry(dlg, textvariable=text_var, bg=self.C["btn2"], fg=self.C["text"],
                 bd=0, width=44, font=("Courier New", 10)).pack(padx=14, pady=4)

        failure_row = tk.Frame(dlg, bg=self.C["bg"])
        failure_row.pack(fill="x", padx=14)
        tk.Label(failure_row, text="عند الفشل:", bg=self.C["bg"], fg=self.C["text"],
                 font=("Courier New", 9)).pack(side="left")
        failure_var = tk.StringVar(value="skip")
        ttk.Combobox(failure_row, textvariable=failure_var,
                     values=["stop", "skip"], width=8).pack(side="left", padx=6)

        def confirm() -> None:
            t = text_var.get()
            if t:
                task: Task = {"type": "type_text", "text": t, "on_failure": failure_var.get()}
                self._push_task(task, f"⌨ كتابة: {t[:25]}")
                dlg.destroy()

        self._btn(dlg, "✓ إضافة", confirm, "green").pack(pady=10, padx=14, fill="x")

    def _dlg_add_ocr(self) -> None:
        """حوار إضافة مهمة OCR مع تحديد مفتاح الذاكرة."""
        dlg = self._make_dialog("إضافة: قراءة OCR", 380, 210)

        rows = [
            ("مفتاح الذاكرة (memory_key):", "memory_key", "ocr_result"),
            ("اللغة (lang):",               "lang",        ""),
        ]
        field_vars: Dict[str, tk.StringVar] = {}
        for i, (lbl, key, default) in enumerate(rows):
            tk.Label(dlg, text=lbl, bg=self.C["bg"], fg=self.C["text"],
                     font=("Courier New", 9)).grid(row=i, column=0, padx=10, pady=6, sticky="w")
            var = tk.StringVar(value=default)
            field_vars[key] = var
            tk.Entry(dlg, textvariable=var, bg=self.C["btn2"], fg=self.C["text"],
                     bd=0, width=22).grid(row=i, column=1, padx=10, pady=6)

        tk.Label(dlg,
                 text="اتركه فارغاً لاستخدام اللغة الافتراضية من الإعدادات",
                 bg=self.C["bg"], fg=self.C["muted"],
                 font=("Courier New", 8)).grid(row=len(rows), column=0, columnspan=2, padx=10)

        def confirm() -> None:
            mk   = field_vars["memory_key"].get() or None
            lang = field_vars["lang"].get() or None
            task: Task = {"type": "read_ocr", "memory_key": mk, "lang": lang, "on_failure": "skip"}
            label = f"📖 OCR → {mk}" if mk else "📖 OCR"
            self._push_task(task, label)
            dlg.destroy()

        self._btn(dlg, "✓ إضافة", confirm, "green").grid(
            row=len(rows)+1, column=0, columnspan=2, pady=10, sticky="ew", padx=10)

    def _dlg_add_wait(self) -> None:
        dlg = self._make_dialog("إضافة: انتظار", 280, 140)
        tk.Label(dlg, text="المدة (ثواني):", bg=self.C["bg"], fg=self.C["text"],
                 font=("Courier New", 10)).pack(pady=(16, 4))
        spin = ttk.Spinbox(dlg, from_=0.5, to=120, increment=0.5, width=10)
        spin.set(2)
        spin.pack()

        def confirm() -> None:
            s = float(spin.get())
            self._push_task({"type": "wait", "seconds": s}, f"⏳ انتظار {s}s")
            dlg.destroy()

        self._btn(dlg, "✓ إضافة", confirm, "green").pack(pady=10, padx=14, fill="x")

    def _dlg_add_hotkey(self) -> None:
        dlg = self._make_dialog("إضافة: اختصار", 340, 150)
        tk.Label(dlg, text="المفاتيح (مفصولة بفاصلة، مثال: ctrl,c):",
                 bg=self.C["bg"], fg=self.C["text"],
                 font=("Courier New", 9)).pack(pady=(16, 4), padx=14, anchor="w")
        var = tk.StringVar(value="ctrl,s")
        tk.Entry(dlg, textvariable=var, bg=self.C["btn2"], fg=self.C["text"],
                 bd=0, width=26).pack(padx=14)

        def confirm() -> None:
            keys = [k.strip() for k in var.get().split(",") if k.strip()]
            if keys:
                self._push_task({"type": "hotkey", "keys": keys}, f"⌨ اختصار: {'+'.join(keys)}")
                dlg.destroy()

        self._btn(dlg, "✓ إضافة", confirm, "green").pack(pady=10, padx=14, fill="x")

    def _add_screenshot_task(self) -> None:
        path = f"screenshots/screen_{int(time.time())}.png"
        Path("screenshots").mkdir(exist_ok=True)
        self._push_task({"type": "screenshot", "save_path": path}, f"📷 لقطة شاشة")

    # ── إدارة قائمة المهام ───────────────────────────────────────────

    def _push_task(self, task: Task, label: str) -> None:
        """يضيف مهمة للقائمة وتحديث Listbox."""
        self._tasks.append(task)
        self._tasks_lb.insert("end", f"  {label}")
        self._thread_safe_log(f"➕ {label}", "SUCCESS")

    def _delete_selected(self) -> None:
        sel = self._tasks_lb.curselection()
        if sel:
            idx = sel[0]
            self._tasks_lb.delete(idx)
            self._tasks.pop(idx)
            self._thread_safe_log("🗑 تم حذف المهمة", "WARNING")

    # ── تشغيل المهام ─────────────────────────────────────────────────

    def _run_tasks(self) -> None:
        if self._engine.is_running:
            messagebox.showwarning("تنبيه", "البوت يعمل بالفعل!")
            return
        if not self._tasks:
            messagebox.showinfo("تنبيه", "قائمة المهام فارغة!")
            return

        self._stop_event.clear()
        self._set_status("⬤  يعمل…", self.C["yellow"])
        self._progress_var.set(0)

        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self) -> None:
        """دالة الـ thread الخلفي — تُشغّل المهام وتُحدّث الواجهة."""
        self._engine.execute_task_sequence(
            tasks       = self._tasks,
            stop_event  = self._stop_event,
            progress_cb = self._update_progress,
        )
        self._root.after(0, self._refresh_memory_view)
        self._root.after(0, lambda: self._set_status("⬤  جاهز", self.C["green"]))

    def _stop_tasks(self) -> None:
        self._stop_event.set()
        self._set_status("⬤  جاري الإيقاف…", self.C["red"])
        self._thread_safe_log("🛑 طلب إيقاف المستخدم", "WARNING")

    def _update_progress(self, current: int, total: int) -> None:
        """يُحدّث شريط التقدم (thread-safe)."""
        def _do() -> None:
            pct = (current / total) * 100 if total else 0
            self._progress_var.set(pct)
            self._progress_label.configure(text=f"{current} / {total}")
            # تحديث mini memory
            self._mini_memory.configure(state="normal")
            self._mini_memory.delete(1.0, "end")
            for k, v in self._engine.bot_memory.items():
                self._mini_memory.insert("end", f"{k}: {str(v)[:60]}\n")
            self._mini_memory.configure(state="disabled")
        self._root.after(0, _do)

    # ── الذاكرة ──────────────────────────────────────────────────────

    def _refresh_memory_view(self) -> None:
        """يُحدّث عرض bot_memory في تبويب الذاكرة."""
        self._memory_text.configure(state="normal")
        self._memory_text.delete(1.0, "end")
        mem = self._engine.bot_memory
        if mem:
            for k, v in mem.items():
                self._memory_text.insert("end", f"🔑  {k}\n", "key")
                self._memory_text.insert("end", f"   {v}\n\n")
        else:
            self._memory_text.insert("end", "( الذاكرة فارغة )\n")
        self._memory_text.configure(state="disabled")

        self._memory_text.tag_configure("key", foreground=self.C["accent"],
                                        font=("Courier New", 10, "bold"))

    def _clear_all_memory(self) -> None:
        self._engine.bot_memory.clear()
        self._refresh_memory_view()
        self._thread_safe_log("🗑 تم مسح الذاكرة بالكامل", "WARNING")

    # ── الإعدادات ────────────────────────────────────────────────────

    def _browse_tesseract(self, var: tk.StringVar) -> None:
        path = filedialog.askopenfilename(
            title="اختر tesseract.exe",
            filetypes=[("EXE", "*.exe"), ("All", "*.*")],
        )
        if path:
            var.set(path)

    def _save_settings(self) -> None:
        for key, var in self._setting_vars.items():
            val: Any = var.get()
            if key == "mouse_pause":
                try:
                    val = float(val)
                except ValueError:
                    val = 0.4
            self._config.set(key, val)

        self._config.set("failsafe", self._failsafe_var.get())
        self._engine.reload_tesseract_path()

        if self._engine.pag:
            self._engine.pag.PAUSE    = self._config.get("mouse_pause", 0.4)
            self._engine.pag.FAILSAFE = self._config.get("failsafe",    True)

        self._thread_safe_log("💾 تم حفظ الإعدادات في config.json", "SUCCESS")
        messagebox.showinfo("الإعدادات", "✅ تم حفظ الإعدادات بنجاح!")

    # ── السجل ────────────────────────────────────────────────────────

    def _thread_safe_log(self, message: str, level: str = "INFO") -> None:
        """يُضيف رسالة للسجل المرئي بشكل آمن من أي thread."""
        def _do() -> None:
            self._log_text.configure(state="normal")
            ts  = datetime.now().strftime("%H:%M:%S")
            tag = "SUCCESS" if level == "SUCCESS" or "✅" in message else level
            self._log_text.insert("end", f"[{ts}]  {message}\n", tag)
            self._log_text.see("end")
            self._log_text.configure(state="disabled")
        self._root.after(0, _do)

    def _clear_log(self) -> None:
        self._log_text.configure(state="normal")
        self._log_text.delete(1.0, "end")
        self._log_text.configure(state="disabled")

    def _open_log_dir(self) -> None:
        import subprocess, sys
        if sys.platform == "win32":
            os.startfile(LOG_DIR)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(LOG_DIR)])
        else:
            subprocess.Popen(["xdg-open", str(LOG_DIR)])

    # ── حفظ / تحميل المهام ───────────────────────────────────────────

    def _save_tasks(self) -> None:
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON", "*.json")],
        )
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(self._tasks, fh, ensure_ascii=False, indent=2)
            self._thread_safe_log(f"💾 حُفظت {len(self._tasks)} مهمة: {Path(path).name}", "SUCCESS")

    def _load_tasks(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if not path:
            return
        with open(path, encoding="utf-8") as fh:
            self._tasks = json.load(fh)

        self._tasks_lb.delete(0, "end")
        _LABELS: Dict[str, Callable[[Task], str]] = {
            "click_image":  lambda t: f"🖼 بحث صورة: {Path(t.get('path','')).name}",
            "type_text":    lambda t: f"⌨ كتابة: {t.get('text','')[:20]}",
            "wait":         lambda t: f"⏳ انتظار {t.get('seconds',1)}s",
            "read_ocr":     lambda t: f"📖 OCR → {t.get('memory_key','?')}",
            "click_coords": lambda t: f"🖱 نقر ({t.get('x')},{t.get('y')})",
            "screenshot":   lambda t: "📷 لقطة شاشة",
            "hotkey":       lambda t: f"⌨ اختصار: {'+'.join(t.get('keys',[]))}",
            "clear_memory": lambda t: "🗑 مسح الذاكرة",
        }
        for task in self._tasks:
            fn    = _LABELS.get(task.get("type", ""), lambda t: str(t))
            label = fn(task)
            self._tasks_lb.insert("end", f"  {label}")

        self._thread_safe_log(f"📂 تم تحميل {len(self._tasks)} مهمة", "SUCCESS")

    # ── مساعدات ──────────────────────────────────────────────────────

    def _make_dialog(self, title: str, w: int, h: int) -> tk.Toplevel:
        """ينشئ نافذة حوار بتصميم موحد."""
        dlg = tk.Toplevel(self._root)
        dlg.title(title)
        dlg.geometry(f"{w}x{h}")
        dlg.configure(bg=self.C["bg"])
        dlg.resizable(False, False)
        dlg.transient(self._root)
        dlg.grab_set()
        return dlg

    def _set_status(self, text: str, color: str) -> None:
        self._status_bar.configure(text=text, fg=color)

    def _on_close(self) -> None:
        if self._engine.is_running:
            if not messagebox.askyesno("تأكيد", "البوت يعمل. هل تريد الإيقاف والخروج؟"):
                return
            self._stop_event.set()
        self._root.destroy()

    # ── نقطة التشغيل ─────────────────────────────────────────────────

    def run(self) -> None:
        """يبدأ حلقة الأحداث الرئيسية لـ Tkinter."""
        self._thread_safe_log(f"🎉 SmartBot Pro v{VERSION} جاهز!", "SUCCESS")
        self._thread_safe_log("💡 حرّك الماوس لأعلى يسار الشاشة للإيقاف الطارئ", "INFO")
        self._root.mainloop()


# ══════════════════════════════════════════════════════════════════════
# نقطة التشغيل
# ══════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = SmartBotGUI()
    app.run()

from keep_alive import keep_alive
# academic_guide_bot_2026.py
# Single-file Telegram bot (python-telegram-bot) with Arabic/English UI + Qatar contact verification gate.

from __future__ import annotations

import asyncio
import html
import io
import json
import logging
import os
import re
import threading
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputFile,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    Update,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# ===================== Runtime Config =====================

DATA_DIR = Path(os.getenv("BOT_DATA_DIR", Path(__file__).resolve().parent))
DATA_DIR.mkdir(parents=True, exist_ok=True)

# ✅ كما طلبت (ضع توكن صحيح لاحقًا)
BOT_TOKEN = os.getenv("BOT_TOKEN", "8246063932:AAHYcRbfFJyiROqT56Jkq6T9eiiMIRwbHf4").strip()

MOEHE_OFFICIAL_URL = "https://www.edu.gov.qa/ar"
SECONDARY_RESULTS_URL = "https://eduservices.edu.gov.qa/WebParts/DisplayMarks/#/"

MOEHE_NEWS_URLS = [
    "https://www.edu.gov.qa/ar/News",
    "https://moewebprod.edu.gov.qa/ar/News",
]

# ===================== Staff =====================

SUPER_ADMIN_USERNAME = "QHGPB"
SUPER_ADMIN_ID = 8136678328
LOG_GROUP_INVITE = "https://t.me/+cTN73kcvpqszZTJk"

# ===================== Files =====================

USERS_FILE = DATA_DIR / "users.json"
USER_RECORDS_FILE = DATA_DIR / "user_records.json"
GROUPS_FILE = DATA_DIR / "groups.json"
MODS_FILE = DATA_DIR / "mods.json"
VERIFIED_FILE = DATA_DIR / "verified_users.json"
ATTEMPTS_FILE = DATA_DIR / "attempts.json"
CONFIG_FILE = DATA_DIR / "config.json"
SUBS_RESULTS_FILE = DATA_DIR / "subs_results.json"
SERVICE_STATUS_FILE = DATA_DIR / "service_status.json"

# NEW: language + verification gate status
LANG_FILE = DATA_DIR / "user_lang.json"
VERIFY_STATUS_FILE = DATA_DIR / "verify_status.json"

# ===================== Logging =====================

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("academic-guide-bot-2026")

# ===================== i18n =====================

LANG_AR = "ar"
LANG_EN = "en"
SUPPORTED_LANGS = {LANG_AR, LANG_EN}


def _safe_html(s: str) -> str:
    return html.escape(s or "", quote=False)


def now_ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


UI: Dict[str, Dict[str, str]] = {
    LANG_AR: {
        # Language
        "LANG_PICK_TITLE": "اختر اللغة:",
        "LANG_AR": "🇶🇦 عربي",
        "LANG_EN": "🇬🇧 English",
        "LANG_SAVED": "✅ تم حفظ اللغة: <b>العربية</b>",
        # Generic
        "ONLY_STAFF": "❌ هذا الخيار للمشرفين فقط.",
        "CHOOSE_FROM_BTNS": "اختار من الأزرار الموجودة 👇",
        "CLOSED": "تم الإغلاق ✅",
        "BACK_HOME_DONE": "🏠 رجعت للرئيسية ✅",
        "CANCEL_DONE": "تم الإلغاء ✅",
        # Service maintenance
        "SERVICE_DOWN": (
            "⛔ <b>الخدمة متوقفة مؤقتاً</b>\n\n"
            "المرشد الأكاديمي تحت الصيانة والتطوير.\n"
            "سيعود قريباً بخدمات أفضل.\n\n"
            "⏰ للاستفسارات: @QHEduSupport"
        ),
        # Verification gate
        "VERIFY_TITLE": "🔐 <b>تأكيد الهوية الإلزامي - 2026</b>\n\n",
        "VERIFY_BODY": (
            "بموجب سياسات الخصوصية والتحقق الجديدة:\n"
            "✅ يجب مشاركة رقم هاتفك القطري (+974)\n"
            "✅ الرقم يستخدم للتحقق مرة واحدة فقط\n"
            "✅ لن يتم مشاركة رقمك مع أي جهة\n\n"
            "📱 اضغط زر 'مشاركة رقمي' للمتابعة"
        ),
        "VERIFY_BTN": "📱 مشاركة رقمي القطري (إجباري)",
        "VERIFY_NOT_SELF": "❌ لازم تشارك رقمك من الزر.",
        "NOT_QATARI_MSG": (
            "❌ <b>رقم غير قطري</b>\n\n"
            "بموجب سياسات الخدمة للعام 2026:\n"
            "• الخدمة متاحة للأرقام القطرية فقط (+974)\n"
            "• يمكنك استخدام رقم قطري صالح\n"
            "• أو التواصل مع الدعم للحالات الخاصة\n\n"
            "📞 الدعم: @QHEduSupport"
        ),
        "VERIFY_OK_WELCOME": (
            "✅ <b>تم التحقق بنجاح!</b>\n\n"
            "🎓 <b>مرحبًا بك في المرشد الأكاديمي 2026</b>\n"
            "خدماتنا المتاحة:\n"
            "• دليل الجامعات القطرية\n"
            "• متطلبات وشروط القبول\n"
            "• مواعيد التقديم للعام 2026\n"
            "• روابط المجموعات الاستشارية\n\n"
            "📊 تم التحقق بنجاح في: "
        ),
        # Intro/Help
        "BOT_INTRO": (
            "<b>مرحبًا 👋</b>\n"
            "أنا <b>المرشد الأكاديمي 2026</b> لخريجي الثانوية العامة في قطر.\n"
            "أساعدك في الجامعات والكليات وروابط قروبات الاستفسارات.\n\n"
            f"🌐 وزارة التربية والتعليم:\n{MOEHE_OFFICIAL_URL}\n\n"
            "📱 <b>قد يُطلب منك مشاركة رقمك القطري للمتابعة</b>"
        ),
        "HELP": (
            "<b>مساعدة</b>\n"
            "• الجامعات → اختر جامعة → الكليات.\n"
            "• زر (🎓 نتائج الثانوية العامة) يفتح الموقع الرسمي.\n"
            "• زر (🔎 تجهيز الاستعلام) يسهل النسخ.\n"
            "• زر (🔔 الإشعارات) لتفعيل تنبيه عند إعلان النتائج رسميًا.\n\n"
            "⚠️ قد يُطلب مشاركة رقم هاتف قطري للتحقق"
        ),
        # Buttons - public
        "BTN_BEGIN": "▶️ ابدأ",
        "BTN_MOEHE": "🌐 وزارة التربية والتعليم",
        "BTN_RESULTS": "🎓 نتائج الثانوية العامة",
        "BTN_NOTIFICATIONS": "🔔 الإشعارات",
        "BTN_CANCEL": "❌ إلغاء",
        "BTN_HOME": "🏠 الرئيسية",
        "BTN_BACK": "⬅️ رجوع",
        "BTN_BACK_HOME": "⬅️ رجوع للرئيسية",
        "BTN_BACK_UNIS": "⬅️ رجوع للجامعات",
        "BTN_HELP": "ℹ️ المساعدة",
        "BTN_UNIS_MENU": "📚 الجامعات في قطر 2026",
        "BTN_COLLEGES_MENU": "🏫 الكليات والتخصصات",
        "BTN_ADMISSION_MENU": "🎓 متطلبات القبول",
        "BTN_DEADLINES_MENU": "📅 مواعيد 2026",
        # Results flow
        "BTN_RESULTS_QUERY": "🔎 تجهيز الاستعلام",
        "BTN_RESULTS_OPEN": "🌐 فتح الموقع الرسمي",
        "BTN_RESULTS_BACK": "⬅️ رجوع",
        "RESULTS_TITLE": "🎓 <b>نتائج الثانوية العامة</b>\n\n",
        "RESULTS_BODY": (
            "• افتح الموقع الرسمي مباشرة.\n"
            "• أو جهّز الرقم الشخصي + رقم الجلوس داخل البوت لتسهيل النسخ.\n\n"
            "⚠️ الكابتشا لازم تُكتب يدويًا."
        ),
        "RESULTS_QUERY_TITLE": "🔎 <b>تجهيز الاستعلام</b>\n\n",
        "RESULTS_ASK_PID": (
            "أرسل <b>الرقم الشخصي</b> (11 رقم).\n"
            "مثال: 12345678901\n\n"
            "❗ لن يتم حفظ البيانات (فقط مؤقتًا)."
        ),
        "RESULTS_BAD_PID": "❌ الرقم الشخصي غير صحيح.\nأرسله كـ <b>11 رقم</b> فقط.",
        "RESULTS_ASK_SEAT": "تمام ✅\nالآن أرسل <b>رقم الجلوس</b> (أرقام فقط).",
        "RESULTS_BAD_SEAT": "❌ رقم الجلوس غير صحيح. أرسله أرقام فقط.",
        "RESULTS_DONE": (
            "✅ جهزنا لك البيانات.\n\n"
            "1) افتح الموقع الرسمي\n"
            "2) الصق الرقم الشخصي + رقم الجلوس\n"
            "3) اكتب الكابتشا يدويًا ثم اضغط (بحث)\n\n"
            "🔒 لم يتم حفظ أي بيانات."
        ),
        "RESULTS_OFFICIAL_LINK": "فتح النتائج (الموقع الرسمي)",
        # Uni menu
        "BTN_COLLEGES": "🏫 الكليات",
        "BTN_REQUIREMENTS": "📝 متطلبات التسجيل",
        "BTN_UNI_ABOUT": "📌 معلومات عن الجامعة",
        "BTN_GROUPS": "👥 قروب الاستفسارات",
        "BTN_UNI_DEADLINE": "📅 مواعيد 2026",
        "BTN_UNI_FEES": "💰 الرسوم الدراسية",
        "UNI_PICK": "<b>اختر الجامعة:</b>",
        "UNI_WHAT": "اختر ماذا تريد:",
        "UNI_PICK_COLLEGE": "اختر الكلية:",
        "UNI_GENERAL_REQ": (
            "<b>متطلبات القبول العامة 2026:</b>\n\n"
            "• معدل الثانوية العامة: يختلف حسب الجامعة\n"
            "• اختبارات اللغة الإنجليزية: IELTS أو TOEFL\n"
            "• اختبارات قدرات للتخصصات العلمية\n"
            "• مقابلات شخصية لبعض التخصصات\n\n"
            "اختر جامعة لعرض متطلباتها المحددة."
        ),
        "UNI_GENERAL_DEADLINES": (
            "<b>مواعيد التقديم للجامعات 2026:</b>\n\n"
            "• معظم الجامعات: يناير - أبريل 2026\n"
            "• بعض الجامعات تقبل فصل الربيع\n"
            "• المواعيد تختلف حسب الجامعة\n\n"
            "اختر جامعة لعرض مواعيدها المحددة."
        ),
        # Group buttons
        "BTN_GROUP_WA": "🔗 رابط قروب واتساب",
        "BTN_GROUP_TG": "🔗 رابط قروب تليجرام",
        "BTN_EDIT_GROUP_LINKS": "🛠️ تعديل روابط القروب",
        "BTN_VIEW_LINKS": "📎 عرض الروابط الحالية",
        "BTN_EDIT_WA": "✏️ تعديل واتساب",
        "BTN_EDIT_TG": "✏️ تعديل تليجرام",
        "BTN_DEL_WA": "🗑️ حذف واتساب",
        "BTN_DEL_TG": "🗑️ حذف تليجرام",
        "BTN_BACK_GROUP_MENU": "⬅️ رجوع لقائمة القروب",
        "GROUP_PICK": "اختر رابط القروب:",
        "GROUP_EDIT_TITLE": "🛠️ تعديل روابط القروب",
        "GROUP_URL_BAD": "❌ الرابط غير صحيح.\nأرسل رابط يبدأ بـ https://\n\nأو اضغط (❌ إلغاء).",
        "GROUP_SAVED": "✅ تم حفظ الرابط بنجاح.",
        "GROUP_NONE_WA": "لا يوجد رابط واتساب محفوظ.",
        "GROUP_NONE_TG": "لا يوجد رابط تليجرام محفوظ.",
        # Notifications
        "NOTIF_TITLE": "🔔 <b>الإشعارات</b>\nفعّل التنبيه لتصلك رسالة تلقائيًا عند نشر خبر رسمي عن نتائج الثانوية.",
        "BTN_SUB_ON": "✅ تفعيل إشعار النتائج",
        "BTN_SUB_OFF": "🚫 إيقاف إشعار النتائج",
        "BTN_SUB_SRC": "🌐 المصدر الرسمي",
        "BTN_SUB_BACK": "⬅️ رجوع من الإشعارات",
        "NOTIF_PRIVATE_ONLY_ON": "⚠️ فعل الإشعارات من الخاص مع البوت.",
        "NOTIF_PRIVATE_ONLY_OFF": "⚠️ أوقف الإشعارات من الخاص مع البوت.",
        "NOTIF_ON_OK": "✅ تم تفعيل إشعار النتائج لك.",
        "NOTIF_OFF_OK": "🚫 تم إيقاف إشعار النتائج.",
        "NOTIF_SOURCES": (
            "🌐 المصادر الرسمية:\n"
            f"• أخبار الوزارة: {MOEHE_OFFICIAL_URL}\n"
            f"• صفحة النتائج: {SECONDARY_RESULTS_URL}"
        ),
        "NOTIF_BACK_OK": "رجعناك ✅",
        # Confirmation
        "BTN_YES": "✅ نعم، تأكيد",
        "BTN_NO": "❌ لا، إلغاء",
        "BTN_YES_DELETE": "⚠️ نعم، قم بالحذف",
        "BTN_YES_START": "🟢 نعم، تشغيل",
        "BTN_YES_STOP": "🔴 نعم، إيقاف",
        # Dev panel
        "BTN_DEV_PANEL": "👨‍💻 لوحة المطورين",
        "BTN_SERVICE_CONTROL": "⚙️ تحكم الخدمة",
        "BTN_VERIFY_CONTROL": "🔐 شرط التحقق",
        "BTN_BROWSE_USERS": "👤 تصفح المستخدمين",
        "BTN_MANAGE_BTNS": "🧩 إدارة الأزرار",
        "BTN_ADS": "📢 الإعلانات",
        "BTN_DEV_NOTIF": "🔔 إشعارات النتائج",
        "BTN_STATS": "📊 إحصائيات",
        "BTN_EXPORT_USERS": "📥 تصدير المستخدمين",
        "BTN_BACK_DEV": "⬅️ رجوع من لوحة المطورين",
        "BTN_SERVICE_ON": "🟢 تشغيل الخدمة",
        "BTN_SERVICE_OFF": "🔴 إيقاف الخدمة",
        "BTN_VERIFY_ON": "🟢 تفعيل شرط التحقق",
        "BTN_VERIFY_OFF": "🔴 إيقاف شرط التحقق",
        "DEV_TITLE": "👨‍💻 <b>لوحة المطورين</b>",
        "SERVICE_TITLE": "⚙️ <b>تحكم في الخدمة</b>\n\n",
        "VERIFY_TITLE_PANEL": "🔐 <b>شرط التحقق</b>\n\n",
        "SERVICE_ON_DONE": "🟢 <b>تم تشغيل الخدمة بنجاح</b>\n\nالخدمة نشطة الآن للمستخدمين.",
        "SERVICE_OFF_DONE": "🔴 <b>تم إيقاف الخدمة بنجاح</b>\n\nالخدمة متوقفة الآن.",
        "VERIFY_ON_DONE": "🟢 <b>تم تفعيل شرط التحقق</b>\n\nسيُطلب رقم قطري (+974) من المستخدمين.",
        "VERIFY_OFF_DONE": "🔴 <b>تم إيقاف شرط التحقق</b>\n\nلن يُطلب رقم الهاتف من المستخدمين.",
        "SERVICE_CONFIRM_ON": (
            "🟢 <b>تأكيد تشغيل الخدمة</b>\n\n"
            "هل تريد تشغيل الخدمة للمستخدمين؟\n"
            "سيؤدي هذا إلى:\n"
            "• السماح للمستخدمين بالدخول\n"
            "• تفعيل جميع الميزات\n"
            "• استئناف المهام التلقائية"
        ),
        "SERVICE_CONFIRM_OFF": (
            "🔴 <b>تأكيد إيقاف الخدمة</b>\n\n"
            "هل تريد إيقاف الخدمة؟\n"
            "سيؤدي هذا إلى:\n"
            "• منع المستخدمين الجدد من الدخول\n"
            "• إيقاف جميع المهام التلقائية\n"
            "• عرض رسالة الصيانة للجميع"
        ),
        "VERIFY_CONFIRM_ON": (
            "🟢 <b>تأكيد تفعيل شرط التحقق</b>\n\n"
            "هل تريد تفعيل شرط مشاركة رقم قطري (+974) للمستخدمين؟"
        ),
        "VERIFY_CONFIRM_OFF": (
            "🔴 <b>تأكيد إيقاف شرط التحقق</b>\n\n"
            "هل تريد إيقاف شرط مشاركة رقم الهاتف للمستخدمين؟"
        ),
        # Manage buttons menu
        "BTN_BTN_LIST": "📋 عرض الأزرار",
        "BTN_BTN_ADD": "➕ إضافة زر",
        "BTN_BTN_DEL": "🗑️ حذف زر",
        "BTN_BTN_BACK": "⬅️ رجوع",
        "CUSTOM_TITLE": "🧩 <b>إدارة الأزرار</b>",
        "CUSTOM_NONE": "لا يوجد أزرار مخصصة حالياً.",
        "CUSTOM_LIST": "<b>📋 الأزرار المخصصة:</b>\n",
        "CUSTOM_ASK_LABEL": "➕ ارسل <b>اسم الزر</b> الجديد.",
        "CUSTOM_ASK_DEL": "🗑️ ارسل <b>اسم الزر</b> المراد حذفه (بالضبط).\n\nأو اضغط (❌ إلغاء).",
        # Ads menu
        "BTN_AD_NEW": "➕ إعلان جديد",
        "BTN_AD_BACK": "⬅️ رجوع من الإعلانات",
        "BTN_AD_SEND": "✅ إرسال الإعلان",
        "BTN_AD_CANCEL": "❌ إلغاء الإعلان",
        "ADS_TITLE": "📢 <b>الإعلانات</b>",
        "ADS_ASK_TEXT": "➕ ارسل <b>نص الإعلان</b> الآن.\n\nأو اضغط (❌ إلغاء الإعلان).",
        # Stats/export
        "EXPORT_SENDING": "📥 جاري إرسال ملف التصدير...",
        "NOTIF_CHECK_NOW": "🔔 يتم فحص أخبار الوزارة الآن...",
        "LOG_GROUP_SET_OK": "✅ تم تعيين قروب السجل بنجاح.",
        "LOG_GROUP_SET_GROUP_ONLY": "استخدم الأمر داخل القروب فقط.",
        "ADMIN_WELCOME": "👨‍💻 <b>مرحبًا بالأدمن</b>\n\nيمكنك استخدام البوت مباشرة.",
        "BEGIN_OK": "تم الدخول ✅",
        "WELCOME_BACK": "مرحبًا بك ✅",
    },
    LANG_EN: {
        # Language
        "LANG_PICK_TITLE": "Choose language:",
        "LANG_AR": "🇶🇦 Arabic",
        "LANG_EN": "🇬🇧 English",
        "LANG_SAVED": "✅ Language saved: <b>English</b>",
        # Generic
        "ONLY_STAFF": "❌ This option is for admins only.",
        "CHOOSE_FROM_BTNS": "Please use the buttons below 👇",
        "CLOSED": "Closed ✅",
        "BACK_HOME_DONE": "🏠 Back to home ✅",
        "CANCEL_DONE": "Cancelled ✅",
        # Service maintenance
        "SERVICE_DOWN": (
            "⛔ <b>Service is temporarily unavailable</b>\n\n"
            "The academic guide is under maintenance.\n"
            "It will be back soon.\n\n"
            "⏰ Support: @QHEduSupport"
        ),
        # Verification gate
        "VERIFY_TITLE": "🔐 <b>Mandatory Verification - 2026</b>\n\n",
        "VERIFY_BODY": (
            "Due to updated privacy & verification policy:\n"
            "✅ You must share your Qatari phone number (+974)\n"
            "✅ Used for one-time verification only\n"
            "✅ Your number will not be shared\n\n"
            "📱 Tap 'Share my number' to continue"
        ),
        "VERIFY_BTN": "📱 Share my Qatari number (Required)",
        "VERIFY_NOT_SELF": "❌ Please share YOUR number using the button.",
        "NOT_QATARI_MSG": (
            "❌ <b>Non-Qatari number</b>\n\n"
            "Policy for 2026:\n"
            "• Service is available for Qatari numbers only (+974)\n"
            "• Use a valid Qatari number\n"
            "• Or contact support for special cases\n\n"
            "📞 Support: @QHEduSupport"
        ),
        "VERIFY_OK_WELCOME": (
            "✅ <b>Verified successfully!</b>\n\n"
            "🎓 <b>Welcome to the Academic Guide 2026</b>\n"
            "Available services:\n"
            "• Qatar universities guide\n"
            "• Admission requirements\n"
            "• 2026 application deadlines\n"
            "• Advisory group links\n\n"
            "📊 Verified at: "
        ),
        # Intro/Help
        "BOT_INTRO": (
            "<b>Welcome 👋</b>\n"
            "I am the <b>Academic Guide 2026</b> for Qatar high-school graduates.\n"
            "I help with universities, colleges, and advisory group links.\n\n"
            f"🌐 Ministry of Education:\n{MOEHE_OFFICIAL_URL}\n\n"
            "📱 <b>You may be asked to share your Qatari number to continue</b>"
        ),
        "HELP": (
            "<b>Help</b>\n"
            "• Universities → pick a university → colleges.\n"
            "• (🎓 Secondary Results) opens the official website.\n"
            "• (🔎 Prepare Query) helps you copy the required numbers.\n"
            "• (🔔 Notifications) enables alerts when official results news is posted.\n\n"
            "⚠️ You may be asked to share a Qatari phone number"
        ),
        # Buttons - public
        "BTN_BEGIN": "▶️ Start",
        "BTN_MOEHE": "🌐 Ministry of Education",
        "BTN_RESULTS": "🎓 Secondary Results",
        "BTN_NOTIFICATIONS": "🔔 Notifications",
        "BTN_CANCEL": "❌ Cancel",
        "BTN_HOME": "🏠 Home",
        "BTN_BACK": "⬅️ Back",
        "BTN_BACK_HOME": "⬅️ Back to Home",
        "BTN_BACK_UNIS": "⬅️ Back to Universities",
        "BTN_HELP": "ℹ️ Help",
        "BTN_UNIS_MENU": "📚 Universities in Qatar 2026",
        "BTN_COLLEGES_MENU": "🏫 Colleges & Majors",
        "BTN_ADMISSION_MENU": "🎓 Admission Requirements",
        "BTN_DEADLINES_MENU": "📅 2026 Deadlines",
        # Results flow
        "BTN_RESULTS_QUERY": "🔎 Prepare Query",
        "BTN_RESULTS_OPEN": "🌐 Open Official Website",
        "BTN_RESULTS_BACK": "⬅️ Back",
        "RESULTS_TITLE": "🎓 <b>Secondary Results</b>\n\n",
        "RESULTS_BODY": (
            "• Open the official website.\n"
            "• Or prepare your ID + Seat No. here to copy easily.\n\n"
            "⚠️ CAPTCHA must be typed manually."
        ),
        "RESULTS_QUERY_TITLE": "🔎 <b>Prepare Query</b>\n\n",
        "RESULTS_ASK_PID": (
            "Send your <b>Personal ID</b> (11 digits).\n"
            "Example: 12345678901\n\n"
            "❗ Nothing is saved (temporary only)."
        ),
        "RESULTS_BAD_PID": "❌ Invalid ID.\nSend <b>11 digits</b> only.",
        "RESULTS_ASK_SEAT": "Great ✅\nNow send your <b>Seat Number</b> (digits only).",
        "RESULTS_BAD_SEAT": "❌ Invalid seat number. Digits only.",
        "RESULTS_DONE": (
            "✅ Prepared.\n\n"
            "1) Open the official website\n"
            "2) Paste ID + Seat No.\n"
            "3) Type CAPTCHA manually and press Search\n\n"
            "🔒 No data was saved."
        ),
        "RESULTS_OFFICIAL_LINK": "Open results (official website)",
        # Uni menu
        "BTN_COLLEGES": "🏫 Colleges",
        "BTN_REQUIREMENTS": "📝 Registration Requirements",
        "BTN_UNI_ABOUT": "📌 About the University",
        "BTN_GROUPS": "👥 Advisory Group",
        "BTN_UNI_DEADLINE": "📅 2026 Deadlines",
        "BTN_UNI_FEES": "💰 Tuition Fees",
        "UNI_PICK": "<b>Choose a university:</b>",
        "UNI_WHAT": "What would you like to see?",
        "UNI_PICK_COLLEGE": "Choose a college:",
        "UNI_GENERAL_REQ": (
            "<b>General admission requirements (2026):</b>\n\n"
            "• High-school GPA: varies by university\n"
            "• English test: IELTS or TOEFL\n"
            "• Aptitude tests for STEM majors\n"
            "• Interviews for some programs\n\n"
            "Pick a university to view its details."
        ),
        "UNI_GENERAL_DEADLINES": (
            "<b>University deadlines (2026):</b>\n\n"
            "• Most universities: Jan–Apr 2026\n"
            "• Some have Spring intake\n"
            "• Dates vary by university\n\n"
            "Pick a university to see specific dates."
        ),
        # Group buttons
        "BTN_GROUP_WA": "🔗 WhatsApp Group Link",
        "BTN_GROUP_TG": "🔗 Telegram Group Link",
        "BTN_EDIT_GROUP_LINKS": "🛠️ Edit Group Links",
        "BTN_VIEW_LINKS": "📎 View current links",
        "BTN_EDIT_WA": "✏️ Edit WhatsApp",
        "BTN_EDIT_TG": "✏️ Edit Telegram",
        "BTN_DEL_WA": "🗑️ Delete WhatsApp",
        "BTN_DEL_TG": "🗑️ Delete Telegram",
        "BTN_BACK_GROUP_MENU": "⬅️ Back to Group Menu",
        "GROUP_PICK": "Choose a link:",
        "GROUP_EDIT_TITLE": "🛠️ Edit group links",
        "GROUP_URL_BAD": "❌ Invalid link.\nSend a link starting with https://\n\nOr tap (Cancel).",
        "GROUP_SAVED": "✅ Link saved successfully.",
        "GROUP_NONE_WA": "No WhatsApp link saved.",
        "GROUP_NONE_TG": "No Telegram link saved.",
        # Notifications
        "NOTIF_TITLE": "🔔 <b>Notifications</b>\nEnable alerts to receive an automatic message when official results news is posted.",
        "BTN_SUB_ON": "✅ Enable results alerts",
        "BTN_SUB_OFF": "🚫 Disable results alerts",
        "BTN_SUB_SRC": "🌐 Official sources",
        "BTN_SUB_BACK": "⬅️ Back from notifications",
        "NOTIF_PRIVATE_ONLY_ON": "⚠️ Enable notifications from a private chat with the bot.",
        "NOTIF_PRIVATE_ONLY_OFF": "⚠️ Disable notifications from a private chat with the bot.",
        "NOTIF_ON_OK": "✅ Results alerts enabled for you.",
        "NOTIF_OFF_OK": "🚫 Results alerts disabled.",
        "NOTIF_SOURCES": (
            "🌐 Official sources:\n"
            f"• Ministry news: {MOEHE_OFFICIAL_URL}\n"
            f"• Results page: {SECONDARY_RESULTS_URL}"
        ),
        "NOTIF_BACK_OK": "Back ✅",
        # Confirmation
        "BTN_YES": "✅ Yes, confirm",
        "BTN_NO": "❌ No, cancel",
        "BTN_YES_DELETE": "⚠️ Yes, delete",
        "BTN_YES_START": "🟢 Yes, enable",
        "BTN_YES_STOP": "🔴 Yes, disable",
        # Dev panel
        "BTN_DEV_PANEL": "👨‍💻 Admin Panel",
        "BTN_SERVICE_CONTROL": "⚙️ Service Control",
        "BTN_VERIFY_CONTROL": "🔐 Verification Gate",
        "BTN_BROWSE_USERS": "👤 Browse Users",
        "BTN_MANAGE_BTNS": "🧩 Custom Buttons",
        "BTN_ADS": "📢 Ads",
        "BTN_DEV_NOTIF": "🔔 Results News Check",
        "BTN_STATS": "📊 Stats",
        "BTN_EXPORT_USERS": "📥 Export Users",
        "BTN_BACK_DEV": "⬅️ Back from Admin Panel",
        "BTN_SERVICE_ON": "🟢 Enable Service",
        "BTN_SERVICE_OFF": "🔴 Disable Service",
        "BTN_VERIFY_ON": "🟢 Enable verification gate",
        "BTN_VERIFY_OFF": "🔴 Disable verification gate",
        "DEV_TITLE": "👨‍💻 <b>Admin Panel</b>",
        "SERVICE_TITLE": "⚙️ <b>Service Control</b>\n\n",
        "VERIFY_TITLE_PANEL": "🔐 <b>Verification Gate</b>\n\n",
        "SERVICE_ON_DONE": "🟢 <b>Service enabled</b>\n\nService is now available for users.",
        "SERVICE_OFF_DONE": "🔴 <b>Service disabled</b>\n\nService is now unavailable for users.",
        "VERIFY_ON_DONE": "🟢 <b>Verification gate enabled</b>\n\nUsers must share a Qatari number (+974).",
        "VERIFY_OFF_DONE": "🔴 <b>Verification gate disabled</b>\n\nUsers will not be asked for phone number.",
        "SERVICE_CONFIRM_ON": (
            "🟢 <b>Confirm enabling service</b>\n\n"
            "Do you want to enable the service?\n"
            "This will:\n"
            "• allow users to access\n"
            "• enable all features\n"
            "• resume scheduled jobs"
        ),
        "SERVICE_CONFIRM_OFF": (
            "🔴 <b>Confirm disabling service</b>\n\n"
            "Do you want to disable the service?\n"
            "This will:\n"
            "• block new users\n"
            "• stop scheduled jobs\n"
            "• show maintenance message"
        ),
        "VERIFY_CONFIRM_ON": (
            "🟢 <b>Confirm enabling verification gate</b>\n\n"
            "Require users to share a Qatari number (+974)?"
        ),
        "VERIFY_CONFIRM_OFF": (
            "🔴 <b>Confirm disabling verification gate</b>\n\n"
            "Stop requiring phone sharing for users?"
        ),
        # Manage buttons menu
        "BTN_BTN_LIST": "📋 List buttons",
        "BTN_BTN_ADD": "➕ Add button",
        "BTN_BTN_DEL": "🗑️ Delete button",
        "BTN_BTN_BACK": "⬅️ Back",
        "CUSTOM_TITLE": "🧩 <b>Custom Buttons</b>",
        "CUSTOM_NONE": "No custom buttons yet.",
        "CUSTOM_LIST": "<b>📋 Custom buttons:</b>\n",
        "CUSTOM_ASK_LABEL": "➕ Send the <b>new button name</b>.",
        "CUSTOM_ASK_DEL": "🗑️ Send the <b>button name</b> to delete (exactly).\n\nOr tap (Cancel).",
        # Ads menu
        "BTN_AD_NEW": "➕ New ad",
        "BTN_AD_BACK": "⬅️ Back from ads",
        "BTN_AD_SEND": "✅ Send ad",
        "BTN_AD_CANCEL": "❌ Cancel ad",
        "ADS_TITLE": "📢 <b>Ads</b>",
        "ADS_ASK_TEXT": "➕ Send the <b>ad text</b> now.\n\nOr tap (Cancel).",
        # Stats/export
        "EXPORT_SENDING": "📥 Sending export file...",
        "NOTIF_CHECK_NOW": "🔔 Checking ministry news now...",
        "LOG_GROUP_SET_OK": "✅ Log group set successfully.",
        "LOG_GROUP_SET_GROUP_ONLY": "Use this command inside a group only.",
        "ADMIN_WELCOME": "👨‍💻 <b>Welcome, admin</b>\n\nYou can use the bot directly.",
        "BEGIN_OK": "Entered ✅",
        "WELCOME_BACK": "Welcome back ✅",
    },
}


def tr(lang: str, key: str) -> str:
    return UI.get(lang, UI[LANG_AR]).get(key, UI[LANG_AR].get(key, key))


# ===================== Helpers (phones/urls/ids) =====================

def normalize_phone(phone: str) -> str:
    return "".join(re.findall(r"\d+", phone or ""))


def is_qatari_phone(phone: str) -> bool:
    d = normalize_phone(phone)
    return d.startswith("974") and len(d) == 11


def mask_phone_digits(phone_digits: str) -> str:
    d = normalize_phone(phone_digits)
    if len(d) <= 4:
        return d
    return ("*" * (len(d) - 4)) + d[-4:]


def normalize_digits_only(text: str) -> str:
    return "".join(re.findall(r"\d+", text or ""))


def is_valid_url(s: str) -> bool:
    s = (s or "").strip()
    return s.startswith("http://") or s.startswith("https://")


def parse_possible_user_id(text: str) -> Optional[int]:
    t = (text or "").strip()
    if not t.isdigit():
        return None
    try:
        return int(t)
    except Exception:
        return None


# ===================== Service Status (Maintenance) =====================

def load_service_status() -> bool:
    try:
        if not SERVICE_STATUS_FILE.exists():
            return True
        data = json.loads(SERVICE_STATUS_FILE.read_text(encoding="utf-8"))
        return bool(data.get("enabled", True))
    except Exception:
        return True


def save_service_status(
    enabled: bool,
    admin_id: Optional[int] = None,
    reason: str = "",
    previous_enabled: Optional[bool] = None,
) -> None:
    try:
        if previous_enabled is None:
            previous_enabled = load_service_status()
        data = {
            "enabled": enabled,
            "changed_at": now_ts(),
            "changed_by": admin_id,
            "reason": reason,
            "previous_enabled": previous_enabled,
        }
        SERVICE_STATUS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:
        log.warning("save_service_status failed: %s", exc)


SERVICE_ENABLED = load_service_status()

# ===================== Verification Gate Status (NEW) =====================

def load_verify_status() -> bool:
    try:
        if not VERIFY_STATUS_FILE.exists():
            return True
        data = json.loads(VERIFY_STATUS_FILE.read_text(encoding="utf-8"))
        return bool(data.get("enabled", True))
    except Exception:
        return True


def save_verify_status(
    enabled: bool,
    admin_id: Optional[int] = None,
    reason: str = "",
    previous_enabled: Optional[bool] = None,
) -> None:
    try:
        if previous_enabled is None:
            previous_enabled = load_verify_status()
        data = {
            "enabled": enabled,
            "changed_at": now_ts(),
            "changed_by": admin_id,
            "reason": reason,
            "previous_enabled": previous_enabled,
        }
        VERIFY_STATUS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:
        log.warning("save_verify_status failed: %s", exc)


VERIFY_REQUIRED = load_verify_status()

# ===================== Storage =====================

class JsonStore:
    """Atomic JSON store (tmp -> replace) with a lock."""

    def __init__(self) -> None:
        self._lock = threading.Lock()

    def load(self, path: Path, default: Any) -> Any:
        try:
            if not path.exists():
                return default
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            log.warning("JSON load failed %s: %s", path.name, exc)
            return default

    def save(self, path: Path, data: Any) -> None:
        try:
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(path)
        except Exception as exc:
            log.error("JSON save failed %s: %s", path.name, exc)

    def locked_load(self, path: Path, default: Any) -> Any:
        with self._lock:
            return self.load(path, default)

    def locked_save(self, path: Path, data: Any) -> None:
        with self._lock:
            self.save(path, data)


STORE = JsonStore()

# ===================== Persistent Data =====================

def load_config() -> Dict[str, Any]:
    cfg = STORE.locked_load(CONFIG_FILE, {})
    if not isinstance(cfg, dict):
        cfg = {}
    cfg.setdefault("log_group_chat_id", None)
    cfg.setdefault("log_group_invite", LOG_GROUP_INVITE)
    cfg.setdefault("custom_buttons", [])
    cfg.setdefault("results_last_news_id", "")
    cfg.setdefault("results_last_check_ts", "")
    cfg.setdefault("service_enabled_shadow", True)
    return cfg


def save_config(cfg: Dict[str, Any]) -> None:
    STORE.locked_save(CONFIG_FILE, cfg)


CONFIG: Dict[str, Any] = load_config()


def get_log_group_chat_id() -> Optional[int]:
    v = CONFIG.get("log_group_chat_id")
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.lstrip("-").isdigit():
        return int(v)
    return None


def load_set_int(path: Path) -> Set[int]:
    data = STORE.locked_load(path, [])
    if not isinstance(data, list):
        return set()
    out: Set[int] = set()
    for x in data:
        try:
            out.add(int(x))
        except Exception:
            continue
    return out


def save_set_int(path: Path, values: Set[int]) -> None:
    STORE.locked_save(path, sorted(values))


KNOWN_USERS: Set[int] = load_set_int(USERS_FILE)
MODS: Set[int] = load_set_int(MODS_FILE)


def load_attempts() -> List[Dict[str, Any]]:
    data = STORE.locked_load(ATTEMPTS_FILE, [])
    return data if isinstance(data, list) else []


def save_attempts(items: List[Dict[str, Any]]) -> None:
    STORE.locked_save(ATTEMPTS_FILE, items)


ATTEMPTS: List[Dict[str, Any]] = load_attempts()


def load_verified() -> Dict[str, Any]:
    data = STORE.locked_load(VERIFIED_FILE, {})
    return data if isinstance(data, dict) else {}


def save_verified(data: Dict[str, Any]) -> None:
    STORE.locked_save(VERIFIED_FILE, data)


VERIFIED_USERS: Dict[str, Any] = load_verified()


def load_group_links() -> Dict[str, Dict[str, str]]:
    data = STORE.locked_load(GROUPS_FILE, {})
    return data if isinstance(data, dict) else {}


def save_group_links(data: Dict[str, Dict[str, str]]) -> None:
    STORE.locked_save(GROUPS_FILE, data)


GROUP_LINKS: Dict[str, Dict[str, str]] = load_group_links()


def load_user_records() -> Dict[str, Dict[str, Any]]:
    data = STORE.locked_load(USER_RECORDS_FILE, {})
    return data if isinstance(data, dict) else {}


def save_user_records(data: Dict[str, Dict[str, Any]]) -> None:
    STORE.locked_save(USER_RECORDS_FILE, data)


USER_RECORDS: Dict[str, Dict[str, Any]] = load_user_records()


def load_subs_results() -> Set[int]:
    data = STORE.locked_load(SUBS_RESULTS_FILE, [])
    if not isinstance(data, list):
        return set()
    out: Set[int] = set()
    for x in data:
        try:
            out.add(int(x))
        except Exception:
            continue
    return out


def save_subs_results(values: Set[int]) -> None:
    STORE.locked_save(SUBS_RESULTS_FILE, sorted(values))


SUBS_RESULTS: Set[int] = load_subs_results()

# ===================== Language persistence (NEW) =====================

def load_user_langs() -> Dict[str, str]:
    data = STORE.locked_load(LANG_FILE, {})
    if not isinstance(data, dict):
        return {}
    out: Dict[str, str] = {}
    for k, v in data.items():
        if str(k).isdigit() and v in SUPPORTED_LANGS:
            out[str(k)] = v
    return out


def save_user_langs(data: Dict[str, str]) -> None:
    STORE.locked_save(LANG_FILE, data)


USER_LANGS: Dict[str, str] = load_user_langs()


def get_lang_for_uid(uid: Optional[int]) -> str:
    if not uid:
        return LANG_AR
    return USER_LANGS.get(str(uid), LANG_AR)


def set_lang_for_uid(uid: int, lang: str) -> None:
    if lang not in SUPPORTED_LANGS:
        lang = LANG_AR
    USER_LANGS[str(uid)] = lang
    save_user_langs(USER_LANGS)


def get_lang(update: Update) -> str:
    u = update.effective_user
    return get_lang_for_uid(u.id if u else None)

# ===================== Service Check =====================

async def check_service_status(update: Update) -> Tuple[bool, Optional[str]]:
    if not SERVICE_ENABLED:
        if is_staff(update):
            return True, None
        lang = get_lang(update)
        return False, tr(lang, "SERVICE_DOWN")
    return True, None

# ===================== Confirmation System =====================

CONFIRMATION_KEY = "awaiting_confirmation"

def confirmation_clear(context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop(CONFIRMATION_KEY, None)

def confirmation_set(context: ContextTypes.DEFAULT_TYPE, action: str, data: Any) -> None:
    context.user_data[CONFIRMATION_KEY] = {"action": action, "data": data, "timestamp": now_ts()}

def confirmation_get(context: ContextTypes.DEFAULT_TYPE) -> Optional[Dict[str, Any]]:
    v = context.user_data.get(CONFIRMATION_KEY)
    return v if isinstance(v, dict) else None

# ===================== Roles =====================

def is_super_admin(update: Update) -> bool:
    u = update.effective_user
    if not u:
        return False
    return (u.id == SUPER_ADMIN_ID) or ((u.username or "").lower() == SUPER_ADMIN_USERNAME.lower())

def is_staff(update: Update) -> bool:
    u = update.effective_user
    if not u:
        return False
    return is_super_admin(update) or (int(u.id) in MODS)

def remember_user(update: Update) -> None:
    user = update.effective_user
    chat = update.effective_chat
    if not user:
        return

    uid = int(user.id)
    uname = f"@{user.username}" if user.username else ""
    full = (user.full_name or "").strip()
    ts = now_ts()

    rec = USER_RECORDS.get(str(uid), {})
    if not rec:
        rec = {
            "user_id": uid,
            "name": full,
            "username": uname,
            "first_seen": ts,
            "last_seen": ts,
            "private_chat_id": None,
        }
    else:
        rec["name"] = full or rec.get("name", "")
        rec["username"] = uname or rec.get("username", "")
        rec["last_seen"] = ts

    if chat and getattr(chat, "type", None) == "private":
        rec["private_chat_id"] = int(chat.id)
        cid = int(chat.id)
        if cid not in KNOWN_USERS:
            KNOWN_USERS.add(cid)
            save_set_int(USERS_FILE, KNOWN_USERS)

    USER_RECORDS[str(uid)] = rec
    save_user_records(USER_RECORDS)

# ===================== Attempts Logging =====================

def get_user_brief(update: Update) -> Dict[str, Any]:
    user = update.effective_user
    chat = update.effective_chat
    name = (user.full_name or "").strip() if user else ""
    username = f"@{user.username}" if user and user.username else ""
    return {
        "name": name,
        "username": username,
        "user_id": int(user.id) if user else None,
        "chat_id": int(chat.id) if chat else None,
    }

def user_brief_text(update: Update) -> str:
    b = get_user_brief(update)
    name = _safe_html(b.get("name") or "(no name)")
    username = _safe_html(b.get("username") or "(no username)")
    cid = b.get("chat_id")
    return f"• name: {name}\n• username: {username}\n• chat_id: <code>{cid}</code>"

async def send_to_log_group(context: ContextTypes.DEFAULT_TYPE, text: str) -> None:
    gid = get_log_group_chat_id()
    if not gid:
        return
    try:
        await context.bot.send_message(chat_id=gid, text=text, parse_mode=ParseMode.HTML)
    except Exception as exc:
        log.warning("send_to_log_group failed: %s", exc)

def add_attempt(update: Update, status: str, phone_digits: str = "", reason: str = "") -> None:
    b = get_user_brief(update)
    item = {
        "ts": now_ts(),
        "status": status,
        "reason": reason,
        "name": b.get("name", ""),
        "username": b.get("username", ""),
        "user_id": b.get("user_id"),
        "chat_id": b.get("chat_id"),
        "phone": normalize_phone(phone_digits),
        "phone_masked": mask_phone_digits(phone_digits) if phone_digits else "",
    }
    ATTEMPTS.append(item)
    if len(ATTEMPTS) > 3000:
        del ATTEMPTS[: len(ATTEMPTS) - 3000]
    save_attempts(ATTEMPTS)

# ===================== Verification =====================

def is_verified_chat(chat_id: int) -> bool:
    return str(chat_id) in VERIFIED_USERS

def kb_request_contact(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [[KeyboardButton(tr(lang, "VERIFY_BTN"), request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )

async def ensure_verified_or_ask(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    global VERIFY_REQUIRED

    if not VERIFY_REQUIRED:
        return True

    if is_staff(update):
        return True

    chat = update.effective_chat
    msg = update.effective_message
    if not chat or not msg:
        return False

    if is_verified_chat(int(chat.id)):
        return True

    lang = get_lang(update)
    await msg.reply_text(
        tr(lang, "VERIFY_TITLE") + tr(lang, "VERIFY_BODY"),
        parse_mode=ParseMode.HTML,
        reply_markup=kb_request_contact(lang),
    )
    return False

# ===================== Universities (bilingual data) =====================

UNIS: Dict[str, Dict[str, Any]] = {
    "QU": {
        "name": {LANG_AR: "جامعة قطر (QU)", LANG_EN: "Qatar University (QU)"},
        "website": "https://www.qu.edu.qa/",
        "about": {
            LANG_AR: "الجامعة الوطنية الرائدة في قطر، تأسست عام 1973. تقدم برامج بكالوريوس وماجستير ودكتوراه في مختلف التخصصات.",
            LANG_EN: "Qatar’s national leading university (founded in 1973). Offers undergraduate and graduate programs across many disciplines.",
        },
        "requirements": {
            LANG_AR: (
                "• معدل ثانوية عامة لا يقل عن 70%\n"
                "• اختبار قبول في اللغة الإنجليزية (IELTS 5.5 أو TOEFL 61)\n"
                "• اختبارات تحديد مستوى للمواد الأساسية\n"
                "• مقابلة شخصية لبعض التخصصات"
            ),
            LANG_EN: (
                "• High-school GPA: at least 70%\n"
                "• English test (IELTS 5.5 or TOEFL 61)\n"
                "• Placement tests for core subjects\n"
                "• Interviews for some programs"
            ),
        },
        "college_min_default": {LANG_AR: "80% للتخصصات الصحية، 70% للتخصصات الأخرى", LANG_EN: "80% for health majors, 70% for other majors"},
        "deadline_2026": {LANG_AR: "31 أغسطس 2026", LANG_EN: "31 August 2026"},
        "fees": {LANG_AR: "مجانية للطلاب القطريين، 2000 ريال/ساعة للطلاب غير القطريين", LANG_EN: "Free for Qatari students; ~2000 QAR/credit-hour for non-Qatari students"},
        "colleges": [
            {"ar": "كلية الآداب والعلوم", "en": "College of Arts and Sciences"},
            {"ar": "كلية الإدارة والاقتصاد", "en": "College of Business and Economics"},
            {"ar": "كلية التربية", "en": "College of Education"},
            {"ar": "كلية الهندسة", "en": "College of Engineering"},
            {"ar": "كلية القانون", "en": "College of Law"},
            {"ar": "كلية العلوم الصحية", "en": "College of Health Sciences"},
            {"ar": "كلية الصيدلة", "en": "College of Pharmacy"},
            {"ar": "كلية الطب", "en": "College of Medicine"},
            {"ar": "كلية التمريض", "en": "College of Nursing"},
            {"ar": "كلية طب الأسنان", "en": "College of Dental Medicine"},
            {"ar": "كلية الشريعة والدراسات الإسلامية", "en": "College of Sharia and Islamic Studies"},
            {"ar": "كلية علوم الرياضة", "en": "College of Sport Sciences"},
        ],
    },
    "UDST": {
        "name": {LANG_AR: "جامعة الدوحة للعلوم والتكنولوجيا (UDST)", LANG_EN: "University of Doha for Science and Technology (UDST)"},
        "website": "https://www.udst.edu.qa/",
        "about": {
            LANG_AR: "جامعة تطبيقية رائدة في مجال التعليم التقني والمهني، تأسست عام 2021. تركز على المهارات العملية وسوق العمل.",
            LANG_EN: "A leading applied university in technical and vocational education (founded 2021), focused on practical skills and employability.",
        },
        "requirements": {
            LANG_AR: (
                "• معدل ثانوية عامة لا يقل عن 65%\n"
                "• اختبار تحديد مستوى في اللغة الإنجليزية والرياضيات\n"
                "• مقابلة شخصية\n"
                "• بعض التخصصات تتطلب ملف إنجازات"
            ),
            LANG_EN: (
                "• High-school GPA: at least 65%\n"
                "• Placement tests (English & Math)\n"
                "• Interview\n"
                "• Some programs require a portfolio"
            ),
        },
        "college_min_default": {LANG_AR: "65% للتخصصات العامة، 70% للتخصصات الهندسية", LANG_EN: "65% general majors, 70% engineering majors"},
        "deadline_2026": {LANG_AR: "15 سبتمبر 2026", LANG_EN: "15 September 2026"},
        "fees": {LANG_AR: "مجانية للطلاب القطريين، 1500 ريال/ساعة للطلاب غير القطريين", LANG_EN: "Free for Qatari students; ~1500 QAR/credit-hour for non-Qatari students"},
        "colleges": [
            {"ar": "كلية الأعمال والإدارة", "en": "College of Business and Management"},
            {"ar": "كلية الحوسبة وتقنية المعلومات", "en": "College of Computing and IT"},
            {"ar": "كلية الهندسة والتكنولوجيا المتقدمة", "en": "College of Engineering and Advanced Technology"},
            {"ar": "كلية العلوم الصحية والحيوية", "en": "College of Health and Life Sciences"},
            {"ar": "كلية التصميم والفنون الإبداعية", "en": "College of Design and Creative Arts"},
            {"ar": "كلية التعليم العام واللغات", "en": "College of General Education and Languages"},
        ],
    },
    "HBKU": {
        "name": {LANG_AR: "جامعة حمد بن خليفة (HBKU)", LANG_EN: "Hamad Bin Khalifa University (HBKU)"},
        "website": "https://www.hbku.edu.qa/",
        "about": {
            LANG_AR: "جامعة بحثية متعددة التخصصات ضمن مؤسسة قطر، تركز على الابتكار والبحوث المتقدمة.",
            LANG_EN: "A multidisciplinary research university under Qatar Foundation, focused on innovation and advanced research.",
        },
        "requirements": {
            LANG_AR: (
                "• معدل ثانوية عامة لا يقل عن 85%\n"
                "• IELTS 6.0 أو TOEFL 80\n"
                "• اختبار SAT (للبرامج الجامعية)\n"
                "• خطاب تحفيزي\n"
                "• مقابلة شخصية"
            ),
            LANG_EN: (
                "• High-school GPA: at least 85%\n"
                "• IELTS 6.0 or TOEFL 80\n"
                "• SAT (for undergraduate tracks)\n"
                "• Motivation letter\n"
                "• Interview"
            ),
        },
        "college_min_default": {LANG_AR: "85% للبرامج البحثية، 80% للبرامج الأخرى", LANG_EN: "85% research programs, 80% other programs"},
        "deadline_2026": {LANG_AR: "30 يونيو 2026", LANG_EN: "30 June 2026"},
        "fees": {LANG_AR: "تختلف حسب البرنامج، تبدأ من 2500 ريال/ساعة", LANG_EN: "Varies by program; starting ~2500 QAR/credit-hour"},
        "colleges": [
            {"ar": "كلية الدراسات الإسلامية (CIS)", "en": "College of Islamic Studies (CIS)"},
            {"ar": "كلية العلوم الإنسانية والاجتماعية (CHSS)", "en": "College of Humanities and Social Sciences (CHSS)"},
            {"ar": "كلية العلوم والهندسة (CSE)", "en": "College of Science and Engineering (CSE)"},
            {"ar": "كلية القانون (CL)", "en": "College of Law (CL)"},
            {"ar": "كلية علوم الصحة والحياة (CHLS)", "en": "College of Health and Life Sciences (CHLS)"},
            {"ar": "كلية السياسات العامة (CPP)", "en": "College of Public Policy (CPP)"},
            {"ar": "كلية/مدرسة الاقتصاد والإدارة (SEM)", "en": "School of Economics and Management (SEM)"},
        ],
    },
    "QF": {
        "name": {LANG_AR: "الفروع الدولية (المدينة التعليمية)", LANG_EN: "International Branches (Education City)"},
        "website": "https://www.qf.org.qa/education/higher-education",
        "about": {
            LANG_AR: "مجموعة من الفروع الدولية لجامعات عالمية ضمن مؤسسة قطر، تقدم تعليمًا عالميًا داخل قطر.",
            LANG_EN: "A set of international university branch campuses under Qatar Foundation, offering world-class education in Qatar.",
        },
        "requirements": {
            LANG_AR: (
                "• شروط تختلف حسب الجامعة\n"
                "• معدل ثانوية عامة 80-90%\n"
                "• اختبارات لغة متقدمة\n"
                "• اختبارات دولية (SAT, ACT)\n"
                "• ملف شامل"
            ),
            LANG_EN: (
                "• Requirements vary by university\n"
                "• High-school GPA: typically 80–90%\n"
                "• Advanced language tests\n"
                "• International tests (SAT/ACT)\n"
                "• Strong application/portfolio"
            ),
        },
        "college_min_default": {LANG_AR: "حسب الجامعة والبرنامج", LANG_EN: "Depends on university/program"},
        "deadline_2026": {LANG_AR: "تختلف حسب الجامعة (يناير - مارس 2026)", LANG_EN: "Varies (Jan–Mar 2026)"},
        "fees": {LANG_AR: "عالية، تتراوح بين 50,000 - 150,000 ريال/عام", LANG_EN: "High (approx. 50,000–150,000 QAR/year)"},
        "colleges": [
            {"ar": "كلية طب وايل كورنيل - قطر (Weill Cornell Medicine-Qatar)", "en": "Weill Cornell Medicine-Qatar"},
            {"ar": "جامعة تكساس إيه آند إم في قطر (Texas A&M University at Qatar)", "en": "Texas A&M University at Qatar"},
            {"ar": "جامعة كارنيجي ميلون في قطر (Carnegie Mellon University in Qatar)", "en": "Carnegie Mellon University in Qatar"},
            {"ar": "جامعة جورجتاون في قطر (Georgetown University in Qatar)", "en": "Georgetown University in Qatar"},
            {"ar": "جامعة نورثويسترن في قطر (Northwestern University in Qatar)", "en": "Northwestern University in Qatar"},
            {"ar": "جامعة HEC باريس في قطر (HEC Paris in Qatar)", "en": "HEC Paris in Qatar"},
            {"ar": "كلية فيرجينيا كومنولث للفنون في قطر (VCUarts Qatar)", "en": "VCUarts Qatar"},
        ],
    },
}

# ===================== Buttons helpers =====================

def b(lang: str, key: str) -> str:
    return tr(lang, key)

def is_btn(text: str, key: str) -> bool:
    t = (text or "").strip()
    return t == tr(LANG_AR, key) or t == tr(LANG_EN, key)

def uni_display_name(uni_id: str, lang: str) -> str:
    u = UNIS.get(uni_id, {})
    name = (u.get("name") or {}).get(lang)
    return str(name or (u.get("name") or {}).get(LANG_AR) or uni_id)

def uni_id_from_label(text: str) -> Optional[str]:
    t = (text or "").strip()
    for uid, u in UNIS.items():
        if t == (u.get("name") or {}).get(LANG_AR) or t == (u.get("name") or {}).get(LANG_EN):
            return uid
    return None

def college_label_list(uni_id: str, lang: str) -> List[str]:
    u = UNIS.get(uni_id, {})
    cols = u.get("colleges") or []
    out: List[str] = []
    for c in cols:
        out.append(str(c.get(lang) or c.get(LANG_AR) or "—"))
    return out

def is_college_label(uni_id: str, text: str, lang: str) -> bool:
    t = (text or "").strip()
    for c in UNIS.get(uni_id, {}).get("colleges", []):
        if t == str(c.get(lang) or "") or t == str(c.get(LANG_AR) or "") or t == str(c.get(LANG_EN) or ""):
            return True
    return False

# ===================== Keyboards =====================

def chunk_buttons(items: List[str], per_row: int = 2) -> List[List[str]]:
    rows: List[List[str]] = []
    row: List[str] = []
    for it in items:
        row.append(it)
        if len(row) == per_row:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return rows

def kb_language_picker(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[
            InlineKeyboardButton(tr(LANG_AR, "LANG_AR"), callback_data="lang:ar"),
            InlineKeyboardButton(tr(LANG_EN, "LANG_EN"), callback_data="lang:en"),
        ]]
    )

def kb_start_screen(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup([[b(lang, "BTN_BEGIN")]], resize_keyboard=True)

def kb_home(update: Update, lang: str) -> ReplyKeyboardMarkup:
    rows = [
        [b(lang, "BTN_UNIS_MENU"), b(lang, "BTN_COLLEGES_MENU")],
        [b(lang, "BTN_ADMISSION_MENU"), b(lang, "BTN_DEADLINES_MENU")],
        [b(lang, "BTN_RESULTS"), b(lang, "BTN_NOTIFICATIONS")],
        [b(lang, "BTN_MOEHE"), b(lang, "BTN_HELP")],
    ]
    if is_staff(update):
        rows.append([b(lang, "BTN_DEV_PANEL")])
    rows.append([b(lang, "BTN_BACK_HOME")])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)

def kb_universities(lang: str) -> ReplyKeyboardMarkup:
    rows = chunk_buttons([uni_display_name(uid, lang) for uid in UNIS.keys()], per_row=2)
    rows.append([b(lang, "BTN_BACK_HOME")])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)

def kb_uni_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [b(lang, "BTN_COLLEGES"), b(lang, "BTN_REQUIREMENTS")],
            [b(lang, "BTN_UNI_ABOUT"), b(lang, "BTN_UNI_DEADLINE")],
            [b(lang, "BTN_UNI_FEES"), b(lang, "BTN_GROUPS")],
            [b(lang, "BTN_BACK_UNIS"), b(lang, "BTN_BACK_HOME")],
        ],
        resize_keyboard=True,
    )

def kb_colleges_list(uni_id: str, lang: str) -> ReplyKeyboardMarkup:
    rows = chunk_buttons(college_label_list(uni_id, lang), per_row=2)
    rows.append([b(lang, "BTN_BACK"), b(lang, "BTN_BACK_HOME")])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)

def kb_group_menu(update: Update, lang: str) -> ReplyKeyboardMarkup:
    rows = [[b(lang, "BTN_GROUP_WA"), b(lang, "BTN_GROUP_TG")]]
    if is_staff(update):
        rows.append([b(lang, "BTN_EDIT_GROUP_LINKS")])
    rows.append([b(lang, "BTN_BACK"), b(lang, "BTN_BACK_HOME")])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)

def kb_group_admin_edit(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [b(lang, "BTN_VIEW_LINKS")],
            [b(lang, "BTN_EDIT_WA"), b(lang, "BTN_EDIT_TG")],
            [b(lang, "BTN_DEL_WA"), b(lang, "BTN_DEL_TG")],
            [b(lang, "BTN_BACK_GROUP_MENU"), b(lang, "BTN_BACK_HOME")],
        ],
        resize_keyboard=True,
    )

def kb_results_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [b(lang, "BTN_RESULTS_QUERY")],
            [b(lang, "BTN_RESULTS_OPEN")],
            [b(lang, "BTN_RESULTS_BACK"), b(lang, "BTN_BACK_HOME")],
        ],
        resize_keyboard=True,
    )

def kb_cancel_only(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup([[b(lang, "BTN_CANCEL")], [b(lang, "BTN_BACK_HOME")]], resize_keyboard=True)

def kb_confirm_cancel(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [[b(lang, "BTN_YES")], [b(lang, "BTN_NO")], [b(lang, "BTN_BACK_HOME")]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )

def kb_confirm_delete(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [[b(lang, "BTN_YES_DELETE")], [b(lang, "BTN_NO")], [b(lang, "BTN_BACK_HOME")]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )

def kb_confirm_service_start(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [[b(lang, "BTN_YES_START")], [b(lang, "BTN_NO")], [b(lang, "BTN_BACK_HOME")]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )

def kb_confirm_service_stop(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [[b(lang, "BTN_YES_STOP")], [b(lang, "BTN_NO")], [b(lang, "BTN_BACK_HOME")]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )

def kb_dev_panel(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [b(lang, "BTN_STATS"), b(lang, "BTN_EXPORT_USERS")],
            [b(lang, "BTN_BROWSE_USERS"), b(lang, "BTN_MANAGE_BTNS")],
            [b(lang, "BTN_ADS"), b(lang, "BTN_SERVICE_CONTROL")],
            [b(lang, "BTN_VERIFY_CONTROL"), b(lang, "BTN_DEV_NOTIF")],
            [b(lang, "BTN_BACK_DEV"), b(lang, "BTN_BACK_HOME")],
        ],
        resize_keyboard=True,
    )

def kb_service_control(lang: str) -> ReplyKeyboardMarkup:
    if SERVICE_ENABLED:
        rows = [[b(lang, "BTN_SERVICE_OFF")], ["📊 Status"], [b(lang, "BTN_BACK_DEV"), b(lang, "BTN_BACK_HOME")]]
    else:
        rows = [[b(lang, "BTN_SERVICE_ON")], ["📊 Status"], [b(lang, "BTN_BACK_DEV"), b(lang, "BTN_BACK_HOME")]]
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)

def kb_verify_control(lang: str) -> ReplyKeyboardMarkup:
    if VERIFY_REQUIRED:
        rows = [[b(lang, "BTN_VERIFY_OFF")], ["📊 Status"], [b(lang, "BTN_BACK_DEV"), b(lang, "BTN_BACK_HOME")]]
    else:
        rows = [[b(lang, "BTN_VERIFY_ON")], ["📊 Status"], [b(lang, "BTN_BACK_DEV"), b(lang, "BTN_BACK_HOME")]]
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)

def kb_manage_buttons_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [b(lang, "BTN_BTN_LIST"), b(lang, "BTN_BTN_ADD")],
            [b(lang, "BTN_BTN_DEL")],
            [b(lang, "BTN_BTN_BACK"), b(lang, "BTN_BACK_HOME")],
        ],
        resize_keyboard=True,
    )

def kb_ads_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [[b(lang, "BTN_AD_NEW")], [b(lang, "BTN_AD_BACK"), b(lang, "BTN_BACK_HOME")]],
        resize_keyboard=True,
    )

def kb_ads_confirm(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [[b(lang, "BTN_AD_SEND"), b(lang, "BTN_AD_CANCEL")], [b(lang, "BTN_BACK_HOME")]],
        resize_keyboard=True,
    )

def kb_notifications_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [b(lang, "BTN_SUB_ON"), b(lang, "BTN_SUB_OFF")],
            [b(lang, "BTN_SUB_SRC")],
            [b(lang, "BTN_SUB_BACK"), b(lang, "BTN_BACK_HOME")],
        ],
        resize_keyboard=True,
    )

def results_inline_kb(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton(tr(lang, "RESULTS_OFFICIAL_LINK"), url=SECONDARY_RESULTS_URL)]])

# ===================== Custom Buttons =====================

def get_custom_buttons() -> List[Dict[str, str]]:
    items = CONFIG.get("custom_buttons", [])
    return items if isinstance(items, list) else []

def find_custom_button(label: str) -> Optional[Dict[str, str]]:
    label = (label or "").strip()
    for it in get_custom_buttons():
        if str(it.get("label", "")).strip() == label:
            return it
    return None

def _reserved_labels() -> Set[str]:
    keys = [
        "BTN_BEGIN", "BTN_MOEHE", "BTN_RESULTS", "BTN_NOTIFICATIONS", "BTN_CANCEL",
        "BTN_RESULTS_QUERY", "BTN_RESULTS_OPEN", "BTN_RESULTS_BACK",
        "BTN_COLLEGES", "BTN_REQUIREMENTS", "BTN_UNI_ABOUT", "BTN_GROUPS",
        "BTN_BACK_UNIS", "BTN_HOME", "BTN_BACK",
        "BTN_GROUP_WA", "BTN_GROUP_TG", "BTN_EDIT_GROUP_LINKS", "BTN_VIEW_LINKS",
        "BTN_EDIT_WA", "BTN_EDIT_TG", "BTN_DEL_WA", "BTN_DEL_TG",
        "BTN_BACK_GROUP_MENU",
        "BTN_DEV_PANEL", "BTN_SERVICE_CONTROL", "BTN_VERIFY_CONTROL",
        "BTN_BROWSE_USERS", "BTN_MANAGE_BTNS", "BTN_ADS", "BTN_DEV_NOTIF",
        "BTN_STATS", "BTN_EXPORT_USERS", "BTN_BACK_DEV",
        "BTN_SERVICE_ON", "BTN_SERVICE_OFF", "BTN_VERIFY_ON", "BTN_VERIFY_OFF",
        "BTN_BTN_LIST", "BTN_BTN_ADD", "BTN_BTN_DEL", "BTN_BTN_BACK",
        "BTN_AD_NEW", "BTN_AD_BACK", "BTN_AD_SEND", "BTN_AD_CANCEL",
        "BTN_SUB_ON", "BTN_SUB_OFF", "BTN_SUB_SRC", "BTN_SUB_BACK",
        "BTN_YES", "BTN_NO", "BTN_YES_DELETE", "BTN_YES_START", "BTN_YES_STOP",
        "BTN_UNIS_MENU", "BTN_COLLEGES_MENU", "BTN_ADMISSION_MENU", "BTN_DEADLINES_MENU",
        "BTN_HELP", "BTN_BACK_HOME", "BTN_UNI_DEADLINE", "BTN_UNI_FEES",
    ]
    labels: Set[str] = set()
    for lang in (LANG_AR, LANG_EN):
        for k in keys:
            labels.add(tr(lang, k))
        for uid in UNIS.keys():
            labels.add(uni_display_name(uid, lang))
    return labels

def add_custom_button(label: str, response: str, url: str = "") -> Tuple[bool, str]:
    label = (label or "").strip()
    response = (response or "").strip()
    url = (url or "").strip()

    if not label or not response:
        return False, "Need button name + response text."

    if label in _reserved_labels():
        return False, "Button name conflicts with existing buttons. Choose another name."

    items = get_custom_buttons()
    for it in items:
        if str(it.get("label", "")).strip() == label:
            return False, "This button already exists."

    if url and not is_valid_url(url):
        return False, "URL must start with https:// or http://"

    items.append({"label": label, "response": response, "url": url})
    CONFIG["custom_buttons"] = items
    save_config(CONFIG)
    return True, "✅ Added."

def delete_custom_button(label: str) -> Tuple[bool, str]:
    label = (label or "").strip()
    items = get_custom_buttons()
    new_items = [it for it in items if str(it.get("label", "")).strip() != label]
    if len(new_items) == len(items):
        return False, "Not found."
    CONFIG["custom_buttons"] = new_items
    save_config(CONFIG)
    return True, "🗑️ Deleted."

def custom_button_inline_url(url: str, lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("Open link" if lang == LANG_EN else "فتح الرابط", url=url)]])

# ===================== Results Flow =====================

RESULTS_FLOW_KEY = "results_flow"

def results_flow_clear(context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop(RESULTS_FLOW_KEY, None)

def results_flow_get(context: ContextTypes.DEFAULT_TYPE) -> Optional[Dict[str, Any]]:
    v = context.user_data.get(RESULTS_FLOW_KEY)
    return v if isinstance(v, dict) else None

def results_flow_set(context: ContextTypes.DEFAULT_TYPE, **kwargs: Any) -> None:
    context.user_data[RESULTS_FLOW_KEY] = {**(results_flow_get(context) or {}), **kwargs}

async def results_flow_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update)
    results_flow_set(context, step="ask_pid", pid=None, seat=None)
    await update.effective_message.reply_text(
        tr(lang, "RESULTS_QUERY_TITLE") + tr(lang, "RESULTS_ASK_PID"),
        parse_mode=ParseMode.HTML,
        reply_markup=kb_cancel_only(lang),
    )

async def results_flow_handle(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str) -> bool:
    lang = get_lang(update)
    flow = results_flow_get(context)
    if not flow:
        return False

    msg = update.effective_message
    if not msg:
        return True

    if is_btn(text, "BTN_CANCEL"):
        results_flow_clear(context)
        await msg.reply_text(tr(lang, "CANCEL_DONE"), reply_markup=kb_home(update, lang))
        return True

    step = flow.get("step")

    if step == "ask_pid":
        pid = normalize_digits_only(text)
        if len(pid) != 11:
            await msg.reply_text(
                tr(lang, "RESULTS_BAD_PID"),
                parse_mode=ParseMode.HTML,
                reply_markup=kb_cancel_only(lang),
            )
            return True

        results_flow_set(context, pid=pid, step="ask_seat")
        await msg.reply_text(tr(lang, "RESULTS_ASK_SEAT"), parse_mode=ParseMode.HTML, reply_markup=kb_cancel_only(lang))
        return True

    if step == "ask_seat":
        seat = normalize_digits_only(text)
        if not (1 <= len(seat) <= 12):
            await msg.reply_text(tr(lang, "RESULTS_BAD_SEAT"), reply_markup=kb_cancel_only(lang))
            return True

        pid = str(flow.get("pid") or "")
        results_flow_clear(context)

        await msg.reply_text(tr(lang, "RESULTS_DONE"), reply_markup=kb_home(update, lang))
        await msg.reply_text(
            ("📌 Personal ID: " if lang == LANG_EN else "📌 الرقم الشخصي: ")
            + f"<code>{_safe_html(pid)}</code>\n"
            + ("📌 Seat No.: " if lang == LANG_EN else "📌 رقم الجلوس: ")
            + f"<code>{_safe_html(seat)}</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=results_inline_kb(lang),
        )
        return True

    results_flow_clear(context)
    return False

# ===================== Edit Group Link Flow =====================

EDIT_GROUP_LINK_KEY = "edit_group_link"

def edit_group_flow_clear(context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop(EDIT_GROUP_LINK_KEY, None)

def edit_group_flow_get(context: ContextTypes.DEFAULT_TYPE) -> Optional[Dict[str, Any]]:
    v = context.user_data.get(EDIT_GROUP_LINK_KEY)
    return v if isinstance(v, dict) else None

def edit_group_flow_set(context: ContextTypes.DEFAULT_TYPE, uni: str, kind: str) -> None:
    context.user_data[EDIT_GROUP_LINK_KEY] = {"uni": uni, "kind": kind, "step": "await_url"}

async def edit_group_flow_handle(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str) -> bool:
    lang = get_lang(update)
    flow = edit_group_flow_get(context)
    if not flow:
        return False

    msg = update.effective_message
    if not msg:
        return True

    if is_btn(text, "BTN_CANCEL") or is_btn(text, "BTN_HOME") or is_btn(text, "BTN_BACK_HOME"):
        edit_group_flow_clear(context)
        await msg.reply_text(tr(lang, "CANCEL_DONE"), reply_markup=kb_home(update, lang))
        return True

    uni = str(flow.get("uni") or "")
    kind = str(flow.get("kind") or "")
    if uni not in UNIS or kind not in ("whatsapp", "telegram"):
        edit_group_flow_clear(context)
        await msg.reply_text("Session error. Back to home ✅", reply_markup=kb_home(update, lang))
        return True

    if not is_valid_url(text):
        await msg.reply_text(tr(lang, "GROUP_URL_BAD"), reply_markup=kb_cancel_only(lang))
        return True

    GROUP_LINKS.setdefault(uni, {"whatsapp": "", "telegram": ""})
    GROUP_LINKS[uni][kind] = text.strip()
    save_group_links(GROUP_LINKS)

    edit_group_flow_clear(context)
    kind_label = "WhatsApp" if (lang == LANG_EN and kind == "whatsapp") else ("Telegram" if (lang == LANG_EN) else ("واتساب" if kind == "whatsapp" else "تليجرام"))
    await msg.reply_text(
        f"{tr(lang, 'GROUP_SAVED')}\n<b>{_safe_html(uni_display_name(uni, lang))}</b>\n• type: <b>{_safe_html(kind_label)}</b>",
        parse_mode=ParseMode.HTML,
        reply_markup=kb_group_admin_edit(lang),
    )
    return True

# ===================== Group Links Functions =====================

def get_uni_links(uni_id: str) -> Dict[str, str]:
    return GROUP_LINKS.get(uni_id, {"whatsapp": "", "telegram": ""})

def clear_uni_link(uni_id: str, kind: str) -> None:
    GROUP_LINKS.setdefault(uni_id, {"whatsapp": "", "telegram": ""})
    GROUP_LINKS[uni_id][kind] = ""
    save_group_links(GROUP_LINKS)

# ===================== Custom Buttons Flow =====================

CUSTOM_BTN_FLOW_KEY = "custom_btn_flow"

def custom_btn_flow_clear(context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop(CUSTOM_BTN_FLOW_KEY, None)

def custom_btn_flow_get(context: ContextTypes.DEFAULT_TYPE) -> Optional[Dict[str, Any]]:
    v = context.user_data.get(CUSTOM_BTN_FLOW_KEY)
    return v if isinstance(v, dict) else None

def custom_btn_flow_set(context: ContextTypes.DEFAULT_TYPE, **kwargs: Any) -> None:
    context.user_data[CUSTOM_BTN_FLOW_KEY] = {**(custom_btn_flow_get(context) or {}), **kwargs}

# ===================== Ads Flow =====================

ADS_FLOW_KEY = "ads_flow"

def ads_flow_clear(context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop(ADS_FLOW_KEY, None)

def ads_flow_get(context: ContextTypes.DEFAULT_TYPE) -> Optional[Dict[str, Any]]:
    v = context.user_data.get(ADS_FLOW_KEY)
    return v if isinstance(v, dict) else None

def ads_flow_set(context: ContextTypes.DEFAULT_TYPE, **kwargs: Any) -> None:
    context.user_data[ADS_FLOW_KEY] = {**(ads_flow_get(context) or {}), **kwargs}

# ===================== Broadcast Function =====================

async def broadcast_to_all_private(context: ContextTypes.DEFAULT_TYPE, text: str, url: str = "") -> Tuple[int, int]:
    sent = 0
    failed = 0

    targets: Set[int] = set()
    for rec in USER_RECORDS.values():
        try:
            cid = rec.get("private_chat_id")
            if cid is not None:
                targets.add(int(cid))
        except Exception:
            continue

    kb = InlineKeyboardMarkup([[InlineKeyboardButton("Open link", url=url)]]) if url and is_valid_url(url) else None

    for cid in sorted(targets):
        try:
            await context.bot.send_message(chat_id=cid, text=text, parse_mode=ParseMode.HTML, reply_markup=kb)
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)

    return sent, failed

# ===================== User Browser (unchanged UI mostly) =====================

USER_BROWSER_PAGE_SIZE = 10

def user_ids_sorted() -> List[int]:
    ids: List[int] = []
    for k in USER_RECORDS.keys():
        if str(k).isdigit():
            ids.append(int(k))
    ids.sort()
    return ids

def _get_verified_for_uid(uid: int) -> Tuple[bool, str, str]:
    rec = USER_RECORDS.get(str(uid), {}) or {}
    private_chat_id = rec.get("private_chat_id")
    if not private_chat_id:
        return False, "", ""
    vinfo = VERIFIED_USERS.get(str(int(private_chat_id)), {})
    if not vinfo:
        return False, "", ""
    phone_masked = mask_phone_digits(str(vinfo.get("phone", "")))
    vts = str(vinfo.get("ts", ""))
    return True, phone_masked, vts

def ub_list_kb(page: int, total_pages: int, page_user_ids: List[int]) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    row: List[InlineKeyboardButton] = []

    for uid in page_user_ids:
        rec = USER_RECORDS.get(str(uid), {}) or {}
        name = str(rec.get("name", "") or "No Name").strip()
        short = name[:18] + ("…" if len(name) > 18 else "")
        row.append(InlineKeyboardButton(f"👤 View: {short}", callback_data=f"ub_u:{uid}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)

    nav: List[InlineKeyboardButton] = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"ub_p:{page-1}"))
    nav.append(InlineKeyboardButton(f"{page+1}/{total_pages}", callback_data="ub_noop"))
    if page < total_pages - 1:
        nav.append(InlineKeyboardButton("Next ➡️", callback_data=f"ub_p:{page+1}"))
    rows.append(nav)
    rows.append([InlineKeyboardButton("❌ Close", callback_data="ub_close")])

    return InlineKeyboardMarkup(rows)

def ub_detail_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("❌ Close", callback_data="ub_close")]])

def format_user_line(idx_global: int, uid: int) -> str:
    rec = USER_RECORDS.get(str(uid), {}) or {}
    name = _safe_html(str(rec.get("name", "") or "(No Name)"))
    username = _safe_html(str(rec.get("username", "") or ""))
    verified, phone_masked, _vts = _get_verified_for_uid(uid)
    vicon = "✅" if verified else "❌"
    phone = _safe_html(phone_masked) if phone_masked else "—"
    return (
        f"{idx_global}) {vicon} <b>{name}</b>"
        + (f" • <b>{username}</b>" if username else "")
        + f"\n   • user_id: <code>{uid}</code> • phone: <code>{phone}</code>"
    )

async def render_user_list_page(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int, edit_message: bool) -> None:
    msg = update.effective_message
    if not msg:
        return

    ids = user_ids_sorted()
    if not ids:
        await msg.reply_text("No users yet.")
        return

    total_pages = (len(ids) + USER_BROWSER_PAGE_SIZE - 1) // USER_BROWSER_PAGE_SIZE
    page = max(0, min(page, total_pages - 1))

    start = page * USER_BROWSER_PAGE_SIZE
    end = min(start + USER_BROWSER_PAGE_SIZE, len(ids))
    page_ids = ids[start:end]

    lines = [f"<b>👥 Users</b>\nPage: <b>{page+1}</b> / <b>{total_pages}</b>\n"]
    for i, uid in enumerate(page_ids, start=start + 1):
        lines.append(format_user_line(i, uid))

    text = "\n\n".join(lines)
    kb = ub_list_kb(page, total_pages, page_ids)

    if edit_message and update.callback_query and update.callback_query.message:
        try:
            await update.callback_query.message.edit_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
            return
        except Exception:
            pass

    await msg.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)

async def send_user_detail_card(context: ContextTypes.DEFAULT_TYPE, chat_id: int, uid: int) -> None:
    rec = USER_RECORDS.get(str(uid), {}) or {}
    name = _safe_html(str(rec.get("name", "") or "(No Name)"))
    username = _safe_html(str(rec.get("username", "") or ""))
    first_seen = _safe_html(str(rec.get("first_seen", "")))
    last_seen = _safe_html(str(rec.get("last_seen", "")))

    verified, phone_masked, vts = _get_verified_for_uid(uid)
    vicon = "✅" if verified else "❌"

    caption = (
        f"<b>👤 User details</b>\n\n"
        f"• name: <b>{name}</b>\n"
        f"• username: <b>{username or '—'}</b>\n"
        f"• user_id: <code>{uid}</code>\n"
        f"• verified: <b>{vicon}</b>\n"
        f"• phone (masked): <code>{_safe_html(phone_masked) if phone_masked else '—'}</code>\n"
        f"• verified at: <code>{_safe_html(vts) if vts else '—'}</code>\n\n"
        f"• first seen: <code>{first_seen or '—'}</code>\n"
        f"• last seen: <code>{last_seen or '—'}</code>\n"
    )

    await context.bot.send_message(
        chat_id=chat_id,
        text=caption,
        parse_mode=ParseMode.HTML,
        reply_markup=ub_detail_kb(),
    )

async def user_browser_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    lang = get_lang(update)
    if not msg:
        return
    if not is_staff(update):
        await msg.reply_text(tr(lang, "ONLY_STAFF"), reply_markup=kb_home(update, lang))
        return
    await msg.reply_text("👥 Opened users list.", reply_markup=kb_dev_panel(lang))
    await render_user_list_page(update, context, page=0, edit_message=False)

async def user_browser_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not q:
        return
    await q.answer()

    if not is_staff(update):
        try:
            await q.message.reply_text("❌ Admins only.")
        except Exception:
            pass
        return

    data = q.data or ""
    if data == "ub_noop":
        return
    if data == "ub_close":
        try:
            if q.message:
                await q.message.edit_text(tr(get_lang(update), "CLOSED"))
        except Exception:
            pass
        return

    if data.startswith("ub_p:"):
        try:
            page = int(data.split(":", 1)[1])
        except Exception:
            page = 0
        await render_user_list_page(update, context, page=page, edit_message=True)
        return

    if data.startswith("ub_u:"):
        try:
            uid = int(data.split(":", 1)[1])
        except Exception:
            return
        if q.message:
            await send_user_detail_card(context, q.message.chat_id, uid)
        return

# ===================== News Scraping =====================

class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._chunks: List[str] = []
        self._skip = False

    def handle_starttag(self, tag, attrs):
        if (tag or "").lower() in ("script", "style", "noscript"):
            self._skip = True

    def handle_endtag(self, tag):
        if (tag or "").lower() in ("script", "style", "noscript"):
            self._skip = False

    def handle_data(self, data):
        if self._skip:
            return
        s = (data or "").strip()
        if s:
            self._chunks.append(s)

    def text(self) -> str:
        return " ".join(self._chunks)

async def fetch_url(url: str) -> Optional[str]:
    headers = {"User-Agent": "AcademicGuideBot/1.2 (+Telegram)"}
    try:
        async with httpx.AsyncClient(timeout=20, headers=headers, follow_redirects=True) as client:
            r = await client.get(url)
            if r.status_code >= 400:
                return None
            return r.text
    except Exception:
        return None

def extract_detail_links(news_list_html: str) -> List[Tuple[str, str]]:
    if not news_list_html:
        return []
    found = re.findall(r'href="(/ar/News/Details/(\d+))"', news_list_html)
    seen: Set[str] = set()
    out: List[Tuple[str, str]] = []
    for path, did in found:
        if did in seen:
            continue
        seen.add(did)
        out.append((did, "https://www.edu.gov.qa" + path))
    return out

def looks_like_results_article(text: str) -> bool:
    t = (text or "")
    must_have = "نتائج" in t
    context_ok = ("الثانوية" in t) or ("الشهادة الثانوية" in t) or ("الثانوية العامة" in t)
    hint_ok = ("إعلان" in t) or ("اعتماد" in t) or ("نشر" in t) or ("رفع" in t) or ("صدور" in t)
    return must_have and context_ok and hint_ok

async def find_latest_results_news() -> Optional[Tuple[str, str]]:
    for list_url in MOEHE_NEWS_URLS:
        list_html = await fetch_url(list_url)
        if not list_html:
            continue
        candidates = extract_detail_links(list_html)[:8]
        if not candidates:
            continue

        for did, url in candidates:
            detail_html = await fetch_url(url)
            if not detail_html:
                continue
            parser = _TextExtractor()
            try:
                parser.feed(detail_html)
            except Exception:
                pass
            txt = parser.text()
            if looks_like_results_article(txt):
                return did, url
    return None

async def check_results_news_and_notify(context: ContextTypes.DEFAULT_TYPE) -> Tuple[bool, str]:
    CONFIG["results_last_check_ts"] = now_ts()
    save_config(CONFIG)

    last_id = str(CONFIG.get("results_last_news_id") or "").strip()
    found = await find_latest_results_news()
    if not found:
        return False, "No suitable news found."

    did, details_url = found
    if did == last_id:
        return False, "No new news (same ID)."

    if not SUBS_RESULTS:
        CONFIG["results_last_news_id"] = did
        save_config(CONFIG)
        return True, "New news detected, but there are no subscribers."

    text = (
        "🔔 <b>Official alert</b>\n"
        "A new official news item about <b>secondary results</b> was posted.\n\n"
        f"📰 Official news link:\n{details_url}\n\n"
        f"🎓 Results page:\n{SECONDARY_RESULTS_URL}"
    )

    sent = 0
    failed = 0
    for cid in sorted(SUBS_RESULTS):
        try:
            await context.bot.send_message(chat_id=cid, text=text, parse_mode=ParseMode.HTML)
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)

    CONFIG["results_last_news_id"] = did
    save_config(CONFIG)

    await send_to_log_group(context, f"🔔 Results alert broadcast.\n• sent={sent} • failed={failed}\n• News: {details_url}")
    return True, f"Sent to subscribers: sent={sent} failed={failed}."

# ===================== Stats / Export =====================

def build_stats_text(lang: str) -> str:
    total_users = len(USER_RECORDS)
    verified_count = len(VERIFIED_USERS)
    mods_count = len(MODS)
    attempts_count = len(ATTEMPTS)
    custom_count = len(get_custom_buttons())
    subs_count = len(SUBS_RESULTS)
    last_check = str(CONFIG.get("results_last_check_ts") or "")
    last_id = str(CONFIG.get("results_last_news_id") or "")
    service_status = "🟢 Enabled" if SERVICE_ENABLED else "🔴 Disabled"
    verify_status = "🟢 Enabled" if VERIFY_REQUIRED else "🔴 Disabled"

    return (
        "<b>📊 Bot stats</b>\n\n"
        f"• Service: <b>{service_status}</b>\n"
        f"• Verification gate: <b>{verify_status}</b>\n"
        f"• Users: <b>{total_users}</b>\n"
        f"• Verified: <b>{verified_count}</b>\n"
        f"• Admins (MODS): <b>{mods_count}</b>\n"
        f"• Attempts log: <b>{attempts_count}</b>\n"
        f"• Custom buttons: <b>{custom_count}</b>\n"
        f"• Results subscribers: <b>{subs_count}</b>\n\n"
        f"• Last news check: <code>{_safe_html(last_check) or '—'}</code>\n"
        f"• Last news ID: <code>{_safe_html(last_id) or '—'}</code>\n"
    )

def build_export_csv() -> bytes:
    lines = ["user_id,name,username,private_chat_id,first_seen,last_seen,verified,lang"]
    for uid in user_ids_sorted():
        rec = USER_RECORDS.get(str(uid), {}) or {}
        name = str(rec.get("name", "")).replace(",", " ")
        username = str(rec.get("username", "")).replace(",", " ")
        pchat = str(rec.get("private_chat_id", "")).replace(",", " ")
        first_seen = str(rec.get("first_seen", "")).replace(",", " ")
        last_seen = str(rec.get("last_seen", "")).replace(",", " ")
        verified, _, _ = _get_verified_for_uid(uid)
        lang = USER_LANGS.get(str(uid), LANG_AR)
        lines.append(f"{uid},{name},{username},{pchat},{first_seen},{last_seen},{verified},{lang}")
    text = "\n".join(lines)
    return ("\ufeff" + text).encode("utf-8")

# ===================== Language entry =====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    remember_user(update)
    context.user_data.clear()
    msg = update.effective_message
    if not msg:
        return

    lang = get_lang(update)
    await msg.reply_text(tr(lang, "LANG_PICK_TITLE"), reply_markup=kb_language_picker(lang))

async def lang_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not q:
        return
    await q.answer()

    user = update.effective_user
    if not user:
        return

    data = (q.data or "").strip()
    lang = data.split(":", 1)[1] if ":" in data else LANG_AR
    if lang not in SUPPORTED_LANGS:
        lang = LANG_AR
    set_lang_for_uid(user.id, lang)

    # continue entry after language selection
    await enter_after_language(update, context, lang)

async def enter_after_language(update: Update, context: ContextTypes.DEFAULT_TYPE, lang: str) -> None:
    remember_user(update)
    context.user_data.clear()

    msg = update.effective_message
    if not msg:
        return

    service_ok, service_msg = await check_service_status(update)
    if not service_ok:
        await msg.reply_text(service_msg, parse_mode=ParseMode.HTML)
        return

    if is_staff(update):
        await msg.reply_text(tr(lang, "ADMIN_WELCOME"), parse_mode=ParseMode.HTML, reply_markup=kb_home(update, lang))
        return

    chat = update.effective_chat
    if not chat:
        return

    # if verification gate disabled -> direct home
    if not VERIFY_REQUIRED:
        await msg.reply_text(tr(lang, "BOT_INTRO"), parse_mode=ParseMode.HTML, reply_markup=kb_home(update, lang))
        return

    if is_verified_chat(int(chat.id)):
        await msg.reply_text(tr(lang, "BOT_INTRO"), parse_mode=ParseMode.HTML, reply_markup=kb_home(update, lang))
        return

    await msg.reply_text(
        tr(lang, "VERIFY_TITLE") + tr(lang, "VERIFY_BODY"),
        parse_mode=ParseMode.HTML,
        reply_markup=kb_request_contact(lang),
    )

# ===================== Commands (admin) =====================

async def setlog(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_super_admin(update):
        return
    msg = update.effective_message
    chat = update.effective_chat
    lang = get_lang(update)
    if not msg or not chat or chat.type not in ("group", "supergroup"):
        if msg:
            await msg.reply_text(tr(lang, "LOG_GROUP_SET_GROUP_ONLY"))
        return
    CONFIG["log_group_chat_id"] = int(chat.id)
    save_config(CONFIG)
    await msg.reply_text(tr(lang, "LOG_GROUP_SET_OK"))

async def addmod(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_super_admin(update):
        return
    msg = update.effective_message
    if not msg:
        return
    if not context.args:
        await msg.reply_text("Use: /addmod USER_ID")
        return
    uid = parse_possible_user_id(context.args[0])
    if not uid:
        await msg.reply_text("Invalid USER_ID.")
        return
    MODS.add(int(uid))
    save_set_int(MODS_FILE, MODS)
    await msg.reply_text(f"✅ Added admin: {uid}")

async def delmod(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_super_admin(update):
        return
    msg = update.effective_message
    if not msg:
        return
    if not context.args:
        await msg.reply_text("Use: /delmod USER_ID")
        return
    uid = parse_possible_user_id(context.args[0])
    if not uid:
        await msg.reply_text("Invalid USER_ID.")
        return
    if int(uid) in MODS:
        MODS.remove(int(uid))
        save_set_int(MODS_FILE, MODS)
        await msg.reply_text(f"🗑️ Removed admin: {uid}")
    else:
        await msg.reply_text("Not in admin list.")

# ===================== Contact Handler =====================

async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    remember_user(update)
    msg = update.effective_message
    lang = get_lang(update)

    if not msg or not getattr(update.message, "contact", None):
        return

    if not VERIFY_REQUIRED and not is_staff(update):
        await msg.reply_text(tr(lang, "BOT_INTRO"), parse_mode=ParseMode.HTML, reply_markup=kb_home(update, lang))
        return

    chat = update.effective_chat
    user = update.effective_user
    if not chat or not user:
        return

    phone_raw = update.message.contact.phone_number or ""
    phone_digits = normalize_phone(phone_raw)
    masked = mask_phone_digits(phone_digits)

    if update.message.contact.user_id and update.message.contact.user_id != user.id:
        add_attempt(update, status="rejected_not_self", phone_digits=phone_digits, reason="contact not self")
        await send_to_log_group(
            context,
            "⚠️ <b>Contact mismatch</b>\n"
            f"{user_brief_text(update)}\n"
            f"• phone (masked): <code>+{masked}</code>",
        )
        await msg.reply_text(tr(lang, "VERIFY_NOT_SELF"), reply_markup=kb_request_contact(lang))
        return

    if is_qatari_phone(phone_raw):
        VERIFIED_USERS[str(chat.id)] = {
            "phone": phone_digits,
            "ts": now_ts(),
            "name": (user.full_name or "").strip(),
            "username": f"@{user.username}" if user.username else "",
            "verified": True,
            "verified_2026": True,
            "country_code": "QA",
        }
        save_verified(VERIFIED_USERS)

        add_attempt(update, status="accepted_2026", phone_digits=phone_digits, reason="qatari verified")

        await msg.reply_text(
            tr(lang, "VERIFY_OK_WELCOME") + now_ts(),
            parse_mode=ParseMode.HTML,
            reply_markup=kb_home(update, lang),
        )

        await send_to_log_group(
            context,
            f"✅ <b>New verification</b>\n{user_brief_text(update)}\n• phone: <code>+{masked}</code>\n• time: {now_ts()}",
        )
        return

    add_attempt(update, status="rejected_non_qatari_2026", phone_digits=phone_digits, reason="non-qatari")
    await msg.reply_text(tr(lang, "NOT_QATARI_MSG"), parse_mode=ParseMode.HTML, reply_markup=kb_request_contact(lang))

# ===================== CallbackQuery Router =====================

async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not q:
        return
    data = q.data or ""
    if data.startswith("ub_"):
        await user_browser_callback(update, context)
        return

# ===================== Text Handler =====================

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global SERVICE_ENABLED
    global VERIFY_REQUIRED

    remember_user(update)

    msg = update.effective_message
    if not msg or not getattr(update.message, "text", None):
        return
    text = update.message.text.strip()
    lang = get_lang(update)

    service_ok, service_msg = await check_service_status(update)
    if not service_ok:
        await msg.reply_text(service_msg, parse_mode=ParseMode.HTML)
        return

    # Back Home universal
    if is_btn(text, "BTN_BACK_HOME") or text in ("رجوع", "back", "⬅️"):
        context.user_data.clear()
        confirmation_clear(context)
        custom_btn_flow_clear(context)
        ads_flow_clear(context)
        edit_group_flow_clear(context)
        results_flow_clear(context)
        await msg.reply_text(tr(lang, "BACK_HOME_DONE"), reply_markup=kb_home(update, lang))
        return

    # Start screen "Begin"
    if is_btn(text, "BTN_BEGIN"):
        if is_staff(update):
            await msg.reply_text(tr(lang, "BEGIN_OK"), reply_markup=kb_home(update, lang))
            return

        chat = update.effective_chat
        if chat and is_verified_chat(int(chat.id)):
            await msg.reply_text(tr(lang, "WELCOME_BACK"), reply_markup=kb_home(update, lang))
            return

        if VERIFY_REQUIRED:
            add_attempt(update, status="pre_begin", reason="pressed begin before verification")
            await msg.reply_text(
                tr(lang, "VERIFY_TITLE") + tr(lang, "VERIFY_BODY"),
                parse_mode=ParseMode.HTML,
                reply_markup=kb_request_contact(lang),
            )
        else:
            await msg.reply_text(tr(lang, "BOT_INTRO"), parse_mode=ParseMode.HTML, reply_markup=kb_home(update, lang))
        return

    # Admin panel open
    if is_btn(text, "BTN_DEV_PANEL"):
        if not is_staff(update):
            await msg.reply_text(tr(lang, "ONLY_STAFF"), reply_markup=kb_home(update, lang))
            return
        await msg.reply_text(tr(lang, "DEV_TITLE"), parse_mode=ParseMode.HTML, reply_markup=kb_dev_panel(lang))
        return

    # Service control (maintenance)
    if is_btn(text, "BTN_SERVICE_CONTROL"):
        if not is_staff(update):
            await msg.reply_text(tr(lang, "ONLY_STAFF"), reply_markup=kb_home(update, lang))
            return
        status_icon = "🟢" if SERVICE_ENABLED else "🔴"
        status_text = "Enabled" if SERVICE_ENABLED else "Disabled"
        await msg.reply_text(
            tr(lang, "SERVICE_TITLE") + f"Current: {status_icon} <b>{status_text}</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=kb_service_control(lang),
        )
        return

    # Verification gate control (NEW)
    if is_btn(text, "BTN_VERIFY_CONTROL"):
        if not is_staff(update):
            await msg.reply_text(tr(lang, "ONLY_STAFF"), reply_markup=kb_home(update, lang))
            return
        status_icon = "🟢" if VERIFY_REQUIRED else "🔴"
        status_text = "Enabled" if VERIFY_REQUIRED else "Disabled"
        await msg.reply_text(
            tr(lang, "VERIFY_TITLE_PANEL") + f"Current: {status_icon} <b>{status_text}</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=kb_verify_control(lang),
        )
        return

    # Service on/off confirmation
    if is_btn(text, "BTN_SERVICE_ON"):
        if not is_staff(update):
            return
        confirmation_set(context, "enable_service", {"admin_id": update.effective_user.id if update.effective_user else None})
        await msg.reply_text(tr(lang, "SERVICE_CONFIRM_ON"), parse_mode=ParseMode.HTML, reply_markup=kb_confirm_service_start(lang))
        return

    if is_btn(text, "BTN_SERVICE_OFF"):
        if not is_staff(update):
            return
        confirmation_set(context, "disable_service", {"admin_id": update.effective_user.id if update.effective_user else None})
        await msg.reply_text(tr(lang, "SERVICE_CONFIRM_OFF"), parse_mode=ParseMode.HTML, reply_markup=kb_confirm_service_stop(lang))
        return

    # Verify gate on/off confirmation
    if is_btn(text, "BTN_VERIFY_ON"):
        if not is_staff(update):
            return
        confirmation_set(context, "enable_verify", {"admin_id": update.effective_user.id if update.effective_user else None})
        await msg.reply_text(tr(lang, "VERIFY_CONFIRM_ON"), parse_mode=ParseMode.HTML, reply_markup=kb_confirm_service_start(lang))
        return

    if is_btn(text, "BTN_VERIFY_OFF"):
        if not is_staff(update):
            return
        confirmation_set(context, "disable_verify", {"admin_id": update.effective_user.id if update.effective_user else None})
        await msg.reply_text(tr(lang, "VERIFY_CONFIRM_OFF"), parse_mode=ParseMode.HTML, reply_markup=kb_confirm_service_stop(lang))
        return

    # Handle confirmations
    confirm_data = confirmation_get(context)
    if confirm_data:
        action = confirm_data.get("action")

        if action == "enable_service" and is_btn(text, "BTN_YES_START"):
            prev = SERVICE_ENABLED
            SERVICE_ENABLED = True
            save_service_status(True, confirm_data.get("data", {}).get("admin_id"), "enabled via panel", previous_enabled=prev)
            CONFIG["service_enabled_shadow"] = SERVICE_ENABLED
            save_config(CONFIG)
            confirmation_clear(context)
            await msg.reply_text(tr(lang, "SERVICE_ON_DONE"), parse_mode=ParseMode.HTML, reply_markup=kb_service_control(lang))
            await send_to_log_group(context, f"🟢 <b>Service enabled</b>\nBy: {user_brief_text(update)}\nTime: {now_ts()}")
            return

        if action == "disable_service" and is_btn(text, "BTN_YES_STOP"):
            prev = SERVICE_ENABLED
            SERVICE_ENABLED = False
            save_service_status(False, confirm_data.get("data", {}).get("admin_id"), "disabled via panel", previous_enabled=prev)
            CONFIG["service_enabled_shadow"] = SERVICE_ENABLED
            save_config(CONFIG)
            confirmation_clear(context)
            await msg.reply_text(tr(lang, "SERVICE_OFF_DONE"), parse_mode=ParseMode.HTML, reply_markup=kb_service_control(lang))
            await send_to_log_group(context, f"🔴 <b>Service disabled</b>\nBy: {user_brief_text(update)}\nTime: {now_ts()}")
            return

        if action == "enable_verify" and is_btn(text, "BTN_YES_START"):
            prev = VERIFY_REQUIRED
            VERIFY_REQUIRED = True
            save_verify_status(True, confirm_data.get("data", {}).get("admin_id"), "verify enabled via panel", previous_enabled=prev)
            confirmation_clear(context)
            await msg.reply_text(tr(lang, "VERIFY_ON_DONE"), parse_mode=ParseMode.HTML, reply_markup=kb_verify_control(lang))
            await send_to_log_group(context, f"🟢 <b>Verification gate enabled</b>\nBy: {user_brief_text(update)}\nTime: {now_ts()}")
            return

        if action == "disable_verify" and is_btn(text, "BTN_YES_STOP"):
            prev = VERIFY_REQUIRED
            VERIFY_REQUIRED = False
            save_verify_status(False, confirm_data.get("data", {}).get("admin_id"), "verify disabled via panel", previous_enabled=prev)
            confirmation_clear(context)
            await msg.reply_text(tr(lang, "VERIFY_OFF_DONE"), parse_mode=ParseMode.HTML, reply_markup=kb_verify_control(lang))
            await send_to_log_group(context, f"🔴 <b>Verification gate disabled</b>\nBy: {user_brief_text(update)}\nTime: {now_ts()}")
            return

        if is_btn(text, "BTN_NO"):
            confirmation_clear(context)
            await msg.reply_text(tr(lang, "CANCEL_DONE"), reply_markup=kb_home(update, lang))
            return

    # Verify gate (normal users)
    if not await ensure_verified_or_ask(update, context):
        return

    # Flows
    if await edit_group_flow_handle(update, context, text):
        return
    if await results_flow_handle(update, context, text):
        return

    # Help
    if is_btn(text, "BTN_HELP"):
        await msg.reply_text(tr(lang, "HELP"), parse_mode=ParseMode.HTML, reply_markup=kb_home(update, lang))
        return

    # Notifications menu
    if is_btn(text, "BTN_NOTIFICATIONS"):
        await msg.reply_text(tr(lang, "NOTIF_TITLE"), parse_mode=ParseMode.HTML, reply_markup=kb_notifications_menu(lang))
        return

    if is_btn(text, "BTN_SUB_ON"):
        chat = update.effective_chat
        if not chat or chat.type != "private":
            await msg.reply_text(tr(lang, "NOTIF_PRIVATE_ONLY_ON"), reply_markup=kb_home(update, lang))
            return
        SUBS_RESULTS.add(int(chat.id))
        save_subs_results(SUBS_RESULTS)
        await msg.reply_text(tr(lang, "NOTIF_ON_OK"), reply_markup=kb_notifications_menu(lang))
        return

    if is_btn(text, "BTN_SUB_OFF"):
        chat = update.effective_chat
        if not chat or chat.type != "private":
            await msg.reply_text(tr(lang, "NOTIF_PRIVATE_ONLY_OFF"), reply_markup=kb_home(update, lang))
            return
        if int(chat.id) in SUBS_RESULTS:
            SUBS_RESULTS.remove(int(chat.id))
            save_subs_results(SUBS_RESULTS)
        await msg.reply_text(tr(lang, "NOTIF_OFF_OK"), reply_markup=kb_notifications_menu(lang))
        return

    if is_btn(text, "BTN_SUB_SRC"):
        await msg.reply_text(tr(lang, "NOTIF_SOURCES"), reply_markup=kb_notifications_menu(lang))
        return

    if is_btn(text, "BTN_SUB_BACK"):
        await msg.reply_text(tr(lang, "NOTIF_BACK_OK"), reply_markup=kb_home(update, lang))
        return

    # Results
    if is_btn(text, "BTN_RESULTS"):
        await msg.reply_text(tr(lang, "RESULTS_TITLE") + tr(lang, "RESULTS_BODY"), parse_mode=ParseMode.HTML, reply_markup=kb_results_menu(lang))
        return

    if is_btn(text, "BTN_RESULTS_OPEN"):
        await msg.reply_text("Official link:" if lang == LANG_EN else "الرابط الرسمي:", reply_markup=kb_results_menu(lang))
        await msg.reply_text(SECONDARY_RESULTS_URL, reply_markup=results_inline_kb(lang))
        return

    if is_btn(text, "BTN_RESULTS_QUERY"):
        await results_flow_start(update, context)
        return

    if is_btn(text, "BTN_RESULTS_BACK"):
        await msg.reply_text(tr(lang, "NOTIF_BACK_OK"), reply_markup=kb_home(update, lang))
        return

    # Universities main menu
    if is_btn(text, "BTN_UNIS_MENU"):
        await msg.reply_text(tr(lang, "UNI_PICK"), parse_mode=ParseMode.HTML, reply_markup=kb_universities(lang))
        return

    if is_btn(text, "BTN_COLLEGES_MENU"):
        context.user_data["after_select_uni"] = "open_colleges"
        await msg.reply_text(tr(lang, "UNI_PICK"), parse_mode=ParseMode.HTML, reply_markup=kb_universities(lang))
        return

    if is_btn(text, "BTN_ADMISSION_MENU"):
        await msg.reply_text(tr(lang, "UNI_GENERAL_REQ"), parse_mode=ParseMode.HTML, reply_markup=kb_universities(lang))
        return

    if is_btn(text, "BTN_DEADLINES_MENU"):
        await msg.reply_text(tr(lang, "UNI_GENERAL_DEADLINES"), parse_mode=ParseMode.HTML, reply_markup=kb_universities(lang))
        return

    # Select university by label (AR/EN)
    picked_uni = uni_id_from_label(text)
    if picked_uni:
        context.user_data["selected_uni"] = picked_uni

        if context.user_data.get("after_select_uni") == "open_colleges":
            context.user_data["mode"] = "college_list"
            context.user_data.pop("after_select_uni", None)
            await msg.reply_text(
                f"<b>{_safe_html(uni_display_name(picked_uni, lang))}</b>\n{tr(lang, 'UNI_PICK_COLLEGE')}",
                parse_mode=ParseMode.HTML,
                reply_markup=kb_colleges_list(picked_uni, lang),
            )
            return

        context.user_data["mode"] = "uni_menu"
        await msg.reply_text(
            f"<b>{_safe_html(uni_display_name(picked_uni, lang))}</b>\n{tr(lang, 'UNI_WHAT')}",
            parse_mode=ParseMode.HTML,
            reply_markup=kb_uni_menu(lang),
        )
        return

    # Back to universities list
    if is_btn(text, "BTN_BACK_UNIS"):
        context.user_data.pop("selected_uni", None)
        context.user_data.pop("mode", None)
        await msg.reply_text(tr(lang, "UNI_PICK"), parse_mode=ParseMode.HTML, reply_markup=kb_universities(lang))
        return

    uni_id = context.user_data.get("selected_uni")
    if uni_id and uni_id in UNIS:
        uni = UNIS[uni_id]
        mode = context.user_data.get("mode")

        if is_btn(text, "BTN_BACK"):
            context.user_data["mode"] = "uni_menu"
            await msg.reply_text(
                f"<b>{_safe_html(uni_display_name(uni_id, lang))}</b>\n{tr(lang, 'UNI_WHAT')}",
                parse_mode=ParseMode.HTML,
                reply_markup=kb_uni_menu(lang),
            )
            return

        if is_btn(text, "BTN_UNI_ABOUT"):
            about = str(uni.get("about", {}).get(lang) or uni.get("about", {}).get(LANG_AR) or "")
            await msg.reply_text(
                f"<b>{_safe_html(uni_display_name(uni_id, lang))}</b>\n\n{_safe_html(about)}\n\n🌐 {uni['website']}",
                parse_mode=ParseMode.HTML,
                reply_markup=kb_uni_menu(lang),
            )
            return

        if is_btn(text, "BTN_REQUIREMENTS"):
            req = str(uni.get("requirements", {}).get(lang) or uni.get("requirements", {}).get(LANG_AR) or "")
            await msg.reply_text(
                f"<b>{_safe_html(uni_display_name(uni_id, lang))}</b>\n\n📝 {_safe_html(req)}\n\n🌐 {uni['website']}",
                parse_mode=ParseMode.HTML,
                reply_markup=kb_uni_menu(lang),
            )
            return

        if is_btn(text, "BTN_UNI_DEADLINE"):
            deadline = str((uni.get("deadline_2026") or {}).get(lang) or (uni.get("deadline_2026") or {}).get(LANG_AR) or "—")
            await msg.reply_text(
                f"<b>{_safe_html(uni_display_name(uni_id, lang))}</b>\n\n📅 <b>{'Deadlines' if lang==LANG_EN else 'مواعيد التقديم 2026'}:</b>\n{_safe_html(deadline)}\n\n🌐 {uni['website']}",
                parse_mode=ParseMode.HTML,
                reply_markup=kb_uni_menu(lang),
            )
            return

        if is_btn(text, "BTN_UNI_FEES"):
            fees = str((uni.get("fees") or {}).get(lang) or (uni.get("fees") or {}).get(LANG_AR) or "—")
            await msg.reply_text(
                f"<b>{_safe_html(uni_display_name(uni_id, lang))}</b>\n\n💰 <b>{'Tuition' if lang==LANG_EN else 'الرسوم الدراسية'}:</b>\n{_safe_html(fees)}\n\n🌐 {uni['website']}",
                parse_mode=ParseMode.HTML,
                reply_markup=kb_uni_menu(lang),
            )
            return

        if is_btn(text, "BTN_COLLEGES"):
            context.user_data["mode"] = "college_list"
            await msg.reply_text(
                f"<b>{_safe_html(uni_display_name(uni_id, lang))}</b>\n{tr(lang, 'UNI_PICK_COLLEGE')}",
                parse_mode=ParseMode.HTML,
                reply_markup=kb_colleges_list(uni_id, lang),
            )
            return

        if mode == "college_list" and is_college_label(uni_id, text, lang):
            await msg.reply_text(
                f"<b>{_safe_html(uni_display_name(uni_id, lang))}</b>\n<b>{'College' if lang==LANG_EN else 'الكلية'}:</b> {_safe_html(text)}\n\n🌐 {uni['website']}",
                parse_mode=ParseMode.HTML,
                reply_markup=kb_colleges_list(uni_id, lang),
            )
            return

        if is_btn(text, "BTN_GROUPS"):
            context.user_data["mode"] = "group_menu"
            await msg.reply_text(
                f"<b>{_safe_html(uni_display_name(uni_id, lang))}</b>\n{tr(lang, 'GROUP_PICK')}",
                parse_mode=ParseMode.HTML,
                reply_markup=kb_group_menu(update, lang),
            )
            return

        if mode == "group_menu":
            links = get_uni_links(uni_id)
            wa = (links.get("whatsapp") or "").strip()
            tg = (links.get("telegram") or "").strip()

            if is_btn(text, "BTN_GROUP_WA"):
                await msg.reply_text(f"🔗 WhatsApp:\n{wa}" if wa else tr(lang, "GROUP_NONE_WA"), reply_markup=kb_group_menu(update, lang))
                return

            if is_btn(text, "BTN_GROUP_TG"):
                await msg.reply_text(f"🔗 Telegram:\n{tg}" if tg else tr(lang, "GROUP_NONE_TG"), reply_markup=kb_group_menu(update, lang))
                return

            if is_btn(text, "BTN_EDIT_GROUP_LINKS"):
                if not is_staff(update):
                    await msg.reply_text(tr(lang, "ONLY_STAFF"), reply_markup=kb_group_menu(update, lang))
                    return
                context.user_data["mode"] = "group_admin"
                await msg.reply_text(tr(lang, "GROUP_EDIT_TITLE"), reply_markup=kb_group_admin_edit(lang))
                return

        if mode == "group_admin":
            if not is_staff(update):
                context.user_data["mode"] = "group_menu"
                await msg.reply_text(tr(lang, "ONLY_STAFF"), reply_markup=kb_group_menu(update, lang))
                return

            links = get_uni_links(uni_id)
            wa = (links.get("whatsapp") or "").strip()
            tg = (links.get("telegram") or "").strip()

            if is_btn(text, "BTN_VIEW_LINKS"):
                out = (
                    f"<b>{_safe_html(uni_display_name(uni_id, lang))}</b>\n\n"
                    f"• WhatsApp: {(_safe_html(wa) if wa else '—')}\n"
                    f"• Telegram: {(_safe_html(tg) if tg else '—')}"
                )
                await msg.reply_text(out, parse_mode=ParseMode.HTML, reply_markup=kb_group_admin_edit(lang))
                return

            if is_btn(text, "BTN_EDIT_WA"):
                edit_group_flow_set(context, uni=uni_id, kind="whatsapp")
                await msg.reply_text("Send WhatsApp link (https://...) or tap Cancel." if lang == LANG_EN else "✏️ أرسل رابط واتساب (https://...) أو اضغط (❌ إلغاء).", reply_markup=kb_cancel_only(lang))
                return

            if is_btn(text, "BTN_EDIT_TG"):
                edit_group_flow_set(context, uni=uni_id, kind="telegram")
                await msg.reply_text("Send Telegram link (https://...) or tap Cancel." if lang == LANG_EN else "✏️ أرسل رابط تليجرام (https://...) أو اضغط (❌ إلغاء).", reply_markup=kb_cancel_only(lang))
                return

            if is_btn(text, "BTN_DEL_WA"):
                clear_uni_link(uni_id, "whatsapp")
                await msg.reply_text("🗑️ WhatsApp link deleted." if lang == LANG_EN else "🗑️ تم حذف رابط واتساب.", reply_markup=kb_group_admin_edit(lang))
                return

            if is_btn(text, "BTN_DEL_TG"):
                clear_uni_link(uni_id, "telegram")
                await msg.reply_text("🗑️ Telegram link deleted." if lang == LANG_EN else "🗑️ تم حذف رابط تليجرام.", reply_markup=kb_group_admin_edit(lang))
                return

            if is_btn(text, "BTN_BACK_GROUP_MENU"):
                context.user_data["mode"] = "group_menu"
                await msg.reply_text(tr(lang, "NOTIF_BACK_OK"), reply_markup=kb_group_menu(update, lang))
                return

    # Developer panel actions (staff)
    if is_staff(update):
        if is_btn(text, "BTN_BACK_DEV"):
            await msg.reply_text(tr(lang, "NOTIF_BACK_OK"), reply_markup=kb_home(update, lang))
            return

        if is_btn(text, "BTN_STATS"):
            await msg.reply_text(build_stats_text(lang), parse_mode=ParseMode.HTML, reply_markup=kb_dev_panel(lang))
            return

        if is_btn(text, "BTN_EXPORT_USERS"):
            data = build_export_csv()
            bio = io.BytesIO(data)
            bio.name = f"users_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            await msg.reply_text(tr(lang, "EXPORT_SENDING"), reply_markup=kb_dev_panel(lang))
            await msg.reply_document(document=InputFile(bio), filename=bio.name)
            return

        if is_btn(text, "BTN_BROWSE_USERS"):
            await user_browser_start(update, context)
            return

        if is_btn(text, "BTN_MANAGE_BTNS"):
            await msg.reply_text(tr(lang, "CUSTOM_TITLE"), parse_mode=ParseMode.HTML, reply_markup=kb_manage_buttons_menu(lang))
            return

        if is_btn(text, "BTN_BTN_LIST"):
            items = get_custom_buttons()
            if not items:
                await msg.reply_text(tr(lang, "CUSTOM_NONE"), reply_markup=kb_manage_buttons_menu(lang))
                return
            lines = [tr(lang, "CUSTOM_LIST")]
            for i, it in enumerate(items, 1):
                lab = _safe_html(str(it.get("label", "")))
                url = _safe_html(str(it.get("url", "")))
                lines.append(f"{i}) <b>{lab}</b>" + (f"\n   • url: <code>{url}</code>" if url else ""))
            await msg.reply_text("\n".join(lines), parse_mode=ParseMode.HTML, reply_markup=kb_manage_buttons_menu(lang))
            return

        if is_btn(text, "BTN_BTN_ADD"):
            custom_btn_flow_set(context, step="ask_label")
            await msg.reply_text(tr(lang, "CUSTOM_ASK_LABEL"), parse_mode=ParseMode.HTML, reply_markup=kb_cancel_only(lang))
            return

        if is_btn(text, "BTN_BTN_DEL"):
            items = get_custom_buttons()
            if not items:
                await msg.reply_text(tr(lang, "CUSTOM_NONE"), reply_markup=kb_manage_buttons_menu(lang))
                return
            custom_btn_flow_set(context, step="del_wait_label")
            await msg.reply_text(tr(lang, "CUSTOM_ASK_DEL"), parse_mode=ParseMode.HTML, reply_markup=kb_cancel_only(lang))
            return

        if is_btn(text, "BTN_BTN_BACK"):
            await msg.reply_text(tr(lang, "NOTIF_BACK_OK"), reply_markup=kb_dev_panel(lang))
            return

        if is_btn(text, "BTN_ADS"):
            await msg.reply_text(tr(lang, "ADS_TITLE"), parse_mode=ParseMode.HTML, reply_markup=kb_ads_menu(lang))
            return

        if is_btn(text, "BTN_AD_NEW"):
            ads_flow_set(context, step="ask_text")
            await msg.reply_text(tr(lang, "ADS_ASK_TEXT"), parse_mode=ParseMode.HTML, reply_markup=kb_cancel_only(lang))
            return

        if is_btn(text, "BTN_AD_BACK"):
            await msg.reply_text(tr(lang, "NOTIF_BACK_OK"), reply_markup=kb_dev_panel(lang))
            return

        if is_btn(text, "BTN_DEV_NOTIF"):
            await msg.reply_text(tr(lang, "NOTIF_CHECK_NOW"), reply_markup=kb_dev_panel(lang))
            changed, info = await check_results_news_and_notify(context)
            suffix = "✅" if changed else "ℹ️"
            await msg.reply_text(f"{suffix} {info}\n\n" + build_stats_text(lang), parse_mode=ParseMode.HTML, reply_markup=kb_dev_panel(lang))
            return

    # Custom button response
    cb = find_custom_button(text)
    if cb:
        resp = str(cb.get("response", "")).strip()
        url = str(cb.get("url", "")).strip()
        if url:
            await msg.reply_text(resp or "—", reply_markup=custom_button_inline_url(url, lang))
        else:
            await msg.reply_text(resp or "—")
        return

    await msg.reply_text(tr(lang, "CHOOSE_FROM_BTNS"), reply_markup=kb_home(update, lang))

# ===================== Jobs =====================

async def results_news_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        await check_results_news_and_notify(context)
    except Exception as exc:
        log.warning("results_news_job failed: %s", exc)

# ===================== Entrypoint =====================

def main() -> None:
    if not BOT_TOKEN or BOT_TOKEN == "8203961785:AAEnCRyBi2m3pdNzP017hvDel1R3kW7ljDo" or ":" not in BOT_TOKEN:
        raise RuntimeError(
            "❌ BOT_TOKEN غير صحيح.\n"
            "ضع توكن تيليجرام الحقيقي في متغير البيئة BOT_TOKEN أو عدّل BOT_TOKEN داخل الملف.\n"
            "مثال: 123456:ABCDEF..."
        )

    app = Application.builder().token(BOT_TOKEN).build()

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("setlog", setlog))
    app.add_handler(CommandHandler("addmod", addmod))
    app.add_handler(CommandHandler("delmod", delmod))

    # Callbacks
    app.add_handler(CallbackQueryHandler(lang_callback, pattern=r"^lang:(ar|en)$"))
    app.add_handler(CallbackQueryHandler(callback_router, pattern=r"^ub_(p:\d+|u:\d+|close|noop)$"))

    # Messages
    app.add_handler(MessageHandler(filters.CONTACT, handle_contact))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    # Auto-check results news every 10 minutes
    if app.job_queue:
        app.job_queue.run_repeating(results_news_job, interval=600, first=30)

    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""多语言基础层（UI 词典 + 语言选择）。

- 支持 ≥5 种语言：zh(默认)、en、es、fr、ar、ru，另附 de、ja（未翻译条目回退英文，再回退中文）。
- 只提供纯数据与纯函数，不依赖 Qt / board.py，方便 UI 子任务直接 import。
- 用法：
    from i18n import t, set_language, available_languages, is_rtl
    t("en", "status_idle")
"""
from __future__ import annotations

import threading
from typing import Any

DEFAULT_LANG = "zh"
_RTL = {"ar"}

LANGUAGES: list[dict[str, str]] = [
    {"code": "zh", "name_zh": "中文", "native": "中文", "dir": "ltr"},
    {"code": "en", "name_zh": "英语", "native": "English", "dir": "ltr"},
    {"code": "es", "name_zh": "西班牙语", "native": "Español", "dir": "ltr"},
    {"code": "fr", "name_zh": "法语", "native": "Français", "dir": "ltr"},
    {"code": "ar", "name_zh": "阿拉伯语", "native": "العربية", "dir": "rtl"},
    {"code": "ru", "name_zh": "俄语", "native": "Русский", "dir": "ltr"},
    {"code": "de", "name_zh": "德语", "native": "Deutsch", "dir": "ltr"},
    {"code": "ja", "name_zh": "日语", "native": "日本語", "dir": "ltr"},
]

_LANG_CODES = {item["code"] for item in LANGUAGES}

# 全局默认语言（线程安全；UI 可在启动时 set_language 覆盖）
_lock = threading.Lock()
_current_lang = DEFAULT_LANG


def normalize_lang(code: str | None) -> str:
    """把任意大小写/地区标签规范成受支持的 code；不支持时回退 zh。"""
    if not code:
        return DEFAULT_LANG
    c = str(code).strip().lower().replace("_", "-")
    if c in _LANG_CODES:
        return c
    base = c.split("-")[0]
    if base in _LANG_CODES:
        return base
    return DEFAULT_LANG


def set_language(code: str | None) -> str:
    global _current_lang
    with _lock:
        _current_lang = normalize_lang(code)
    return _current_lang


def get_language() -> str:
    with _lock:
        return _current_lang


def is_rtl(code: str | None = None) -> bool:
    return normalize_lang(code or get_language()) in _RTL


def available_languages() -> list[dict[str, str]]:
    return [dict(item) for item in LANGUAGES]


# ---------------------------------------------------------------------------
# UI 词典（~70 个 key；zh/en/es/fr/ar/ru 全量翻译，de/ja 缺省回退）
# ---------------------------------------------------------------------------
UI_STRINGS: dict[str, dict[str, str]] = {
    # 应用与状态机
    "app_title": {
        "zh": "AITutorAir", "en": "AI Tutor", "es": "Tutor IA", "fr": "Tuteur IA",
        "ar": "معلم الذكاء الاصطناعي", "ru": "ИИ-репетитор", "de": "KI-Tutor", "ja": "AIチューター",
    },
    "status_idle": {
        "zh": "待命", "en": "Idle", "es": "En espera", "fr": "Inactif",
        "ar": "جاهز", "ru": "Ожидание", "de": "Bereit", "ja": "待機",
    },
    "status_listening": {
        "zh": "接收中", "en": "Listening", "es": "Escuchando", "fr": "Réception",
        "ar": "يستمع", "ru": "Приём", "de": "Empfang", "ja": "受信中",
    },
    "status_converting": {
        "zh": "转换中", "en": "Converting", "es": "Convirtiendo", "fr": "Conversion",
        "ar": "جارٍ التحويل", "ru": "Преобразование", "de": "Umwandlung", "ja": "変換中",
    },
    "status_processing": {
        "zh": "处理中", "en": "Processing", "es": "Procesando", "fr": "Traitement",
        "ar": "جارٍ المعالجة", "ru": "Обработка", "de": "Verarbeitung", "ja": "処理中",
    },
    "status_delivering": {
        "zh": "下发中", "en": "Delivering", "es": "Enviando", "fr": "Envoi",
        "ar": "جارٍ الإرسال", "ru": "Отправка", "de": "Übermittlung", "ja": "配信中",
    },
    "status_executing": {
        "zh": "执行中", "en": "Executing", "es": "Ejecutando", "fr": "Exécution",
        "ar": "جارٍ التنفيذ", "ru": "Выполнение", "de": "Ausführung", "ja": "実行中",
    },
    "thinking": {
        "zh": "正在思考", "en": "Thinking", "es": "Pensando", "fr": "Réflexion",
        "ar": "يفكر", "ru": "Думаю", "de": "Nachdenken", "ja": "考え中",
    },
    # 控件
    "camera": {
        "zh": "摄像头", "en": "Camera", "es": "Cámara", "fr": "Caméra",
        "ar": "الكاميرا", "ru": "Камера", "de": "Kamera", "ja": "カメラ",
    },
    "pause": {
        "zh": "暂停", "en": "Pause", "es": "Pausa", "fr": "Pause",
        "ar": "إيقاف مؤقت", "ru": "Пауза", "de": "Pause", "ja": "一時停止",
    },
    "resume": {
        "zh": "继续", "en": "Resume", "es": "Continuar", "fr": "Reprendre",
        "ar": "استئناف", "ru": "Продолжить", "de": "Weiter", "ja": "再開",
    },
    "history": {
        "zh": "历史", "en": "History", "es": "Historial", "fr": "Historique",
        "ar": "السجل", "ru": "История", "de": "Verlauf", "ja": "履歴",
    },
    "widgets": {
        "zh": "互动图", "en": "Widgets", "es": "Interactivos", "fr": "Interactifs",
        "ar": "عناصر تفاعلية", "ru": "Виджеты", "de": " interaktiv", "ja": "インタラクト",
    },
    "wake_word": {
        "zh": "唤醒词", "en": "Wake word", "es": "Palabra de activación", "fr": "Mot de réveil",
        "ar": "كلمة التنبيه", "ru": "Слово активации", "de": "Aktivierungswort", "ja": "起動ワード",
    },
    "always_on_top": {
        "zh": "窗口置顶", "en": "Always on top", "es": "Siempre visible", "fr": "Toujours au premier plan",
        "ar": "تثبيت النافذة", "ru": "Поверх окон", "de": "Immer im Vordergrund", "ja": "最前面に固定",
    },
    "language": {
        "zh": "语言", "en": "Language", "es": "Idioma", "fr": "Langue",
        "ar": "اللغة", "ru": "Язык", "de": "Sprache", "ja": "言語",
    },
    "model": {
        "zh": "模型", "en": "Model", "es": "Modelo", "fr": "Modèle",
        "ar": "النموذج", "ru": "Модель", "de": "Modell", "ja": "モデル",
    },
    "provider": {
        "zh": "服务商", "en": "Provider", "es": "Proveedor", "fr": "Fournisseur",
        "ar": "المزود", "ru": "Провайдер", "de": "Anbieter", "ja": "プロバイダ",
    },
    "api_key": {
        "zh": "API Key", "en": "API Key", "es": "Clave API", "fr": "Clé API",
        "ar": "مفتاح API", "ru": "API-ключ", "de": "API-Schlüssel", "ja": "APIキー",
    },
    "base_url": {
        "zh": "Base URL", "en": "Base URL", "es": "URL base", "fr": "URL de base",
        "ar": "عنوان URL الأساسي", "ru": "Базовый URL", "de": "Basis-URL", "ja": "ベースURL",
    },
    "settings": {
        "zh": "设置", "en": "Settings", "es": "Ajustes", "fr": "Réglages",
        "ar": "الإعدادات", "ru": "Настройки", "de": "Einstellungen", "ja": "設定",
    },
    "start": {
        "zh": "开始", "en": "Start", "es": "Iniciar", "fr": "Démarrer",
        "ar": "ابدأ", "ru": "Старт", "de": "Start", "ja": "開始",
    },
    "stop": {
        "zh": "停止", "en": "Stop", "es": "Detener", "fr": "Arrêter",
        "ar": "إيقاف", "ru": "Стоп", "de": "Stopp", "ja": "停止",
    },
    "send": {
        "zh": "发送", "en": "Send", "es": "Enviar", "fr": "Envoyer",
        "ar": "إرسال", "ru": "Отправить", "de": "Senden", "ja": "送信",
    },
    "clear": {
        "zh": "清空", "en": "Clear", "es": "Borrar", "fr": "Effacer",
        "ar": "مسح", "ru": "Очистить", "de": "Leeren", "ja": "クリア",
    },
    "screenshot": {
        "zh": "原始图像", "en": "Screenshot", "es": "Captura", "fr": "Capture",
        "ar": "صورة", "ru": "Снимок", "de": "Bild", "ja": "画像",
    },
    "region": {
        "zh": "题干区域", "en": "Region", "es": "Región", "fr": "Zone",
        "ar": "المنطقة", "ru": "Область", "de": "Bereich", "ja": "問題領域",
    },
    "question": {
        "zh": "题干", "en": "Question", "es": "Enunciado", "fr": "Énoncé",
        "ar": "السؤال", "ru": "Задача", "de": "Aufgabe", "ja": "問題文",
    },
    "hint": {
        "zh": "提示", "en": "Hint", "es": "Pista", "fr": "Indice",
        "ar": "تلميح", "ru": "Подсказка", "de": "Hinweis", "ja": "ヒント",
    },
    # 学科
    "subject_math": {
        "zh": "数学", "en": "Math", "es": "Matemáticas", "fr": "Maths",
        "ar": "الرياضيات", "ru": "Математика", "de": "Mathematik", "ja": "数学",
    },
    "subject_physics": {
        "zh": "物理", "en": "Physics", "es": "Física", "fr": "Physique",
        "ar": "الفيزياء", "ru": "Физика", "de": "Physik", "ja": "物理",
    },
    "subject_chemistry": {
        "zh": "化学", "en": "Chemistry", "es": "Química", "fr": "Chimie",
        "ar": "الكيمياء", "ru": "Химия", "de": "Chemie", "ja": "化学",
    },
    "subject_english": {
        "zh": "英语", "en": "English", "es": "Inglés", "fr": "Anglais",
        "ar": "الإنجليزية", "ru": "Английский", "de": "Englisch", "ja": "英語",
    },
    "subject_chinese": {
        "zh": "语文", "en": "Chinese", "es": "Chino", "fr": "Chinois",
        "ar": "الصينية", "ru": "Китайский", "de": "Chinesisch", "ja": "国語",
    },
    # 提示/状态文案
    "no_question_visible": {
        "zh": "画面中看不到第 {n} 题，请把题移到画面中央、调亮光线后再拍一张。",
        "en": "Question {n} is not visible. Please center it in the frame and brighten the light.",
        "es": "No se ve la pregunta {n}. Céntrala en el encuadre y aclara la luz.",
        "fr": "La question {n} n'est pas visible. Centre-la dans le cadre et éclaire mieux.",
        "ar": "السؤال {n} غير ظاهر. ضعه في المنتصف واضئ الإضاءة.",
        "ru": "Вопрос {n} не виден. Поместите его в центр кадра и усилите освещение.",
    },
    "thinking_placeholder": {
        "zh": "正在按题面准备思路……", "en": "Preparing a hint from the problem…",
        "es": "Preparando la pista…", "fr": "Préparation de l'indice…",
        "ar": "جارٍ تجهيز تلميح…", "ru": "Готовлю подсказку…",
    },
    "api_key_missing": {
        "zh": "未配置 API Key，请在设置中填入你自己的 Key。",
        "en": "No API Key configured. Add your own key in Settings.",
        "es": "Falta la clave API. Añade la tuya en Ajustes.",
        "fr": "Clé API absente. Ajoutez la vôtre dans Réglages.",
        "ar": "مفتاح API غير مُعد. أضف مفتاحك في الإعدادات.",
        "ru": "API-ключ не задан. Добавьте свой ключ в настройках.",
    },
}


def t(lang: str | None, key: str, **kwargs: Any) -> str:
    """取某语言的 UI 文案；缺译回退 en→zh；占位符 {name} 用 kwargs 替换。"""
    code = normalize_lang(lang)
    bundle = UI_STRINGS.get(key)
    if not bundle:
        return key
    text = bundle.get(code) or bundle.get("en") or bundle.get(DEFAULT_LANG) or key
    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, IndexError):
            pass
    return text


# 别名，便于 UI 按习惯调用
def tr(lang: str | None, key: str, **kwargs: Any) -> str:
    return t(lang, key, **kwargs)


def translate(key: str, lang: str | None = None, **kwargs: Any) -> str:
    return t(lang or get_language(), key, **kwargs)

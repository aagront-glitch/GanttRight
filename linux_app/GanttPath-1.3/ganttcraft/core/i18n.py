"""Lightweight JSON-based localization (i18n) for GanttPath™ CLI and PyQt6 GUI.

Zero PyQt6 imports are used so this module runs identically in headless CLI
mode and in the desktop application. All 8 built-in languages are bundled right
inside ``ganttcraft/locales/`` (no network download or separate install step
required), and users may optionally drop additional ``<code>.json`` packs into
``~/.config/ganttcraft/locales/`` (or install them with ``ganttpath lang install``).
"""

from __future__ import annotations

import json
import locale
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Ordered list of built-in languages: (code, native_name, english_name)
SUPPORTED_LANGUAGES: List[Tuple[str, str, str]] = [
    ("en", "English", "English"),
    ("de", "Deutsch", "German"),
    ("es", "Español", "Spanish"),
    ("zh_CN", "简体中文", "Simplified Chinese"),
    ("ja", "日本語", "Japanese"),
    ("pt_BR", "Português (Brasil)", "Brazilian Portuguese"),
    ("fr", "Français", "French"),
    ("ko", "한국어", "Korean"),
]

BUILTIN_LANG_CODES: frozenset[str] = frozenset(code for code, _, _ in SUPPORTED_LANGUAGES)

_ALIAS_MAP: Dict[str, str] = {
    "en": "en",
    "de": "de",
    "es": "es",
    "zh": "zh_CN",
    "zh_cn": "zh_CN",
    "zh_sg": "zh_CN",
    "zh_hans": "zh_CN",
    "ja": "ja",
    "jp": "ja",
    "pt": "pt_BR",
    "pt_br": "pt_BR",
    "pt_pt": "pt_BR",
    "fr": "fr",
    "ko": "ko",
    "kr": "ko",
}

_SAFE_CODE_RE = re.compile(r"^[A-Za-z]{2,3}(?:[_-][A-Za-z0-9]{2,4})?$")

_EN_CACHE: Optional[Dict[str, str]] = None
_ACTIVE_CODE: str = "en"
_ACTIVE_CATALOG: Dict[str, str] = {}
_INITIALIZED: bool = False


def bundled_locales_dir() -> Path:
    """Return the directory holding the built-in JSON translation catalogs."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate = Path(meipass) / "locales"
        if candidate.is_dir():
            return candidate
    return Path(__file__).resolve().parent.parent / "locales"


def user_locales_dir(create: bool = False) -> Path:
    """Return the optional user drop-in directory for custom JSON language packs."""
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    folder = base / "ganttcraft" / "locales"
    if create:
        folder.mkdir(parents=True, exist_ok=True)
    return folder


def _load_json_catalog(path: Path) -> Dict[str, str]:
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return {}
        return {str(k): str(v) for k, v in raw.items() if isinstance(v, (str, int, float))}
    except (OSError, ValueError, TypeError):
        return {}


def _get_en_catalog() -> Dict[str, str]:
    global _EN_CACHE
    if _EN_CACHE is None:
        _EN_CACHE = _load_json_catalog(bundled_locales_dir() / "en.json")
    return _EN_CACHE


def _user_pack_codes() -> List[str]:
    folder = user_locales_dir(create=False)
    if not folder.is_dir():
        return []
    codes: List[str] = []
    for p in sorted(folder.glob("*.json")):
        code = p.stem
        if _SAFE_CODE_RE.match(code) and code not in BUILTIN_LANG_CODES:
            codes.append(code)
    return codes


def available_languages() -> List[Dict[str, str]]:
    """Return metadata for every built-in language plus any user drop-in packs."""
    entries: List[Dict[str, str]] = [
        {"code": code, "native_name": native, "english_name": eng, "source": "builtin"}
        for code, native, eng in SUPPORTED_LANGUAGES
    ]
    folder = user_locales_dir(create=False)
    for code in _user_pack_codes():
        cat = _load_json_catalog(folder / f"{code}.json")
        native = cat.get("meta.native_name", code)
        eng = cat.get("meta.english_name", code)
        entries.append({"code": code, "native_name": native, "english_name": eng, "source": "user"})
    return entries


def _clean_posix_locale(raw: str) -> str:
    val = raw.strip()
    if not val:
        return ""
    for sep in (".", "@"):
        if sep in val:
            val = val.split(sep, 1)[0]
    return val.replace("-", "_")


def normalize_lang_code(raw: Optional[str], allow_unknown: bool = False) -> str:
    """Resolve a user/POSIX locale string to a supported language code."""
    if not raw or raw.strip().lower() in ("auto", "system", "default"):
        return detect_system_language()

    cleaned = _clean_posix_locale(raw)
    if not cleaned:
        return "en"

    # Exact match against built-in or user pack codes (case-insensitive)
    user_codes = {c.lower(): c for c in _user_pack_codes()}
    if cleaned.lower() in user_codes:
        return user_codes[cleaned.lower()]
    for code, _, _ in SUPPORTED_LANGUAGES:
        if cleaned.lower() == code.lower():
            return code

    # Known alias or base language match (e.g. zh_CN -> zh_CN, es_MX -> es, pt_PT -> pt_BR)
    lower = cleaned.lower()
    if lower in _ALIAS_MAP:
        return _ALIAS_MAP[lower]
    base = lower.split("_", 1)[0]
    if base in _ALIAS_MAP:
        return _ALIAS_MAP[base]
    if allow_unknown and _SAFE_CODE_RE.match(cleaned):
        return cleaned
    return "en"


def is_valid_language_setting(raw: str) -> bool:
    """Return True if raw is 'auto' or matches a built-in / installed user pack."""
    if not raw:
        return False
    low = raw.strip().lower()
    if low in ("auto", "system", "default"):
        return True
    cleaned = _clean_posix_locale(raw)
    known = {e["code"].lower() for e in available_languages()}
    if cleaned.lower() in known or cleaned.lower() in _ALIAS_MAP:
        return True
    base = cleaned.lower().split("_", 1)[0]
    return base in _ALIAS_MAP


def detect_system_language() -> str:
    """Detect the preferred language from environment variables or OS locale."""
    for env_key in ("GANTTPATH_LANG", "LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(env_key, "").strip()
        if not val or val.upper() in ("C", "POSIX"):
            continue
        cleaned = _clean_posix_locale(val)
        lower = cleaned.lower()
        user_codes = {c.lower(): c for c in _user_pack_codes()}
        if lower in user_codes:
            return user_codes[lower]
        if lower in _ALIAS_MAP:
            return _ALIAS_MAP[lower]
        base = lower.split("_", 1)[0]
        if base in _ALIAS_MAP:
            return _ALIAS_MAP[base]

    try:
        sys_loc, _ = locale.getlocale()
        if sys_loc:
            cleaned = _clean_posix_locale(sys_loc)
            lower = cleaned.lower()
            if lower in _ALIAS_MAP:
                return _ALIAS_MAP[lower]
            base = lower.split("_", 1)[0]
            if base in _ALIAS_MAP:
                return _ALIAS_MAP[base]
    except Exception:
        pass
    return "en"


def set_language(code: Optional[str]) -> str:
    """Activate a language catalog (with English fallback and user drop-in overlay)."""
    global _ACTIVE_CODE, _ACTIVE_CATALOG, _INITIALIZED
    resolved = normalize_lang_code(code)
    merged = dict(_get_en_catalog())

    if resolved != "en":
        bundled_path = bundled_locales_dir() / f"{resolved}.json"
        if bundled_path.is_file():
            merged.update(_load_json_catalog(bundled_path))

    # User drop-in file overrides bundled strings (or supplies a community language)
    user_path = user_locales_dir(create=False) / f"{resolved}.json"
    if user_path.is_file():
        merged.update(_load_json_catalog(user_path))

    _ACTIVE_CODE = resolved
    _ACTIVE_CATALOG = merged
    _INITIALIZED = True
    return resolved


def get_language() -> str:
    """Return the currently active resolved language code."""
    if not _INITIALIZED:
        set_language("auto")
    return _ACTIVE_CODE


def t(key: str, default: Optional[str] = None, **kwargs: object) -> str:
    """Look up a translated string by key, falling back to English then default/key."""
    if not _INITIALIZED:
        set_language("auto")
    text = _ACTIVE_CATALOG.get(key)
    if text is None:
        text = _get_en_catalog().get(key)
    if text is None:
        text = default if default is not None else key
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, ValueError, IndexError):
            return text
    return text


def tr_command(command_id: str, fallback: Optional[str] = None) -> str:
    return t(f"cmd.{command_id}", default=fallback if fallback is not None else command_id)


def tr_column(col_id: str, fallback: Optional[str] = None) -> str:
    return t(f"col.{col_id}", default=fallback if fallback is not None else col_id)


def tr_tab(tab_id: str, fallback: str) -> str:
    return t(f"tab.{tab_id}", default=fallback)


def tr_group(group_id: str, fallback: str) -> str:
    return t(f"grp.{group_id}", default=fallback)


def install_language_pack(src_path: Path | str, code: Optional[str] = None) -> tuple[str, Path]:
    """Validate and install a community JSON translation pack into user_locales_dir()."""
    src = Path(src_path).expanduser()
    if not src.is_file():
        raise FileNotFoundError(f"Language pack not found: {src}")
    try:
        raw = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Invalid JSON language pack '{src.name}': {exc}") from exc
    if not isinstance(raw, dict) or not raw:
        raise ValueError(f"Language pack '{src.name}' must be a non-empty JSON object.")

    target_code = (code or raw.get("meta.code") or src.stem).strip().replace("-", "_")
    if not _SAFE_CODE_RE.match(str(target_code)):
        raise ValueError(
            f"Invalid language code '{target_code}'. Use codes like 'it', 'pl', 'nl', or 'zh_TW'."
        )
    dest_dir = user_locales_dir(create=True)
    dest = dest_dir / f"{target_code}.json"
    shutil.copyfile(src, dest)
    return str(target_code), dest

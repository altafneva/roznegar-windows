"""Interface language: Persian ("fa") or English ("en")."""
from PySide6.QtCore import Qt

_lang = "fa"


def set_lang(lang: str):
    global _lang
    _lang = "en" if lang == "en" else "fa"


def lang() -> str:
    return _lang


def is_fa() -> bool:
    return _lang == "fa"


def tr(fa: str, en: str) -> str:
    """Pick the text for the current language."""
    return fa if _lang == "fa" else en


def layout_dir():
    return Qt.LayoutDirection.RightToLeft if _lang == "fa" else Qt.LayoutDirection.LeftToRight

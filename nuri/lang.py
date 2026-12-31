"""말 고르기: 컴퓨터의 언어가 한국어면 한국어, 아니면 영어 (뷰어와 같은 법).

환경 변수 NURI_LANG=ko 또는 NURI_LANG=en 으로 바꿀 수 있다.
--help 의 글과 돌릴 때 터미널에 찍히는 글에 쓴다. 기록 파일에 적히는 값 (result.json 의 "extinct" 등)은 언제나 영어다.

Picks the language: Korean if the computer's language is Korean, English otherwise.
Set NURI_LANG=ko or NURI_LANG=en to override. Used for --help text and for messages printed during a run. Values written to files are always in English.
"""

from __future__ import annotations

import locale
import os
import sys


def _pick() -> str:
    v = os.environ.get("NURI_LANG", "").strip().lower()
    if v[:2] in ("ko", "en"):
        return v[:2]
    if sys.platform == "win32":
        try:
            import ctypes

            # 윈도우의 표시 언어. 아래 10비트가 언어 (0x12 = 한국어)
            return "ko" if (ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF) == 0x12 else "en"
        except Exception:
            pass
    for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
        v = os.environ.get(name, "").lower()
        if v:
            return "ko" if v.startswith("ko") else "en"
    try:
        loc = (locale.getlocale()[0] or "").lower()
    except Exception:
        loc = ""
    return "ko" if loc.startswith(("ko", "korean")) else "en"


LANG = _pick()


def T(ko: str, en: str) -> str:
    """한국어와 영어 가운데 지금 말에 맞는 것."""
    return ko if LANG == "ko" else en

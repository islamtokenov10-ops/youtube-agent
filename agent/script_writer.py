"""1-қадам: Claude арқылы сценарий жазу."""
import json
import re

import anthropic

from .config import settings

LANG_NAMES = {"kk": "қазақ", "ru": "орыс", "en": "ағылшын"}

PROMPT = """Сен YouTube-қа арналған видео сценарийін жазатын тәжірибелі сценаристсің.

Тақырып: {topic}
Тіл: {lang_name} тілі
Формат: {fmt_desc}
Сахна саны: {scenes} шамасында

Талаптар:
- Бірінші сахна — көрерменді алғашқы 3 секундта ұстап қалатын мықты «hook».
- Сөйлемдер қысқа, ауызша айтуға ыңғайлы, табиғи {lang_name} тілінде (калькасыз).
- Әр сахнаның мәтіні 1–3 сөйлем.
- Соңғы сахна — жазылуға / пікір қалдыруға шақыру.
- Әр сахнаға Pexels-тен бейне іздеуге арналған ҚЫСҚА АҒЫЛШЫНША сұраныс бер (2–4 сөз).
- Фактілерді ойдан шығарма.

Тек JSON қайтар, басқа мәтінсіз:
{{
  "title": "видео атауы (100 таңбадан аспасын)",
  "description": "YouTube сипаттамасы, 2–4 сөйлем + хэштегтер",
  "tags": ["тег1", "тег2", "..."],
  "scenes": [
    {{"text": "диктор айтатын мәтін", "visual": "english stock footage query"}}
  ]
}}"""


def write_script(topic: str, lang: str = "kk", fmt: str = "shorts", scenes: int | None = None) -> dict:
    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY .env файлында көрсетілмеген")

    scenes = scenes or (6 if fmt == "shorts" else 14)
    fmt_desc = (
        "YouTube Shorts, 9:16, ұзақтығы 40–55 секунд"
        if fmt == "shorts"
        else "кәдімгі YouTube видео, 16:9, ұзақтығы 3–5 минут"
    )

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    msg = client.messages.create(
        model=settings.claude_model,
        max_tokens=4000,
        messages=[{
            "role": "user",
            "content": PROMPT.format(
                topic=topic, lang_name=LANG_NAMES.get(lang, lang),
                fmt_desc=fmt_desc, scenes=scenes,
            ),
        }],
    )
    text = "".join(b.text for b in msg.content if b.type == "text")
    return parse_script(text)


def parse_script(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError(f"Claude жауабынан JSON табылмады:\n{text[:500]}")
    data = json.loads(match.group(0))
    if not data.get("scenes"):
        raise ValueError("Сценарийде сахна жоқ")
    data["title"] = data.get("title", "Видео")[:100]
    data.setdefault("description", "")
    data.setdefault("tags", [])
    return data

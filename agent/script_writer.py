"""1-қадам: сценарий жазу.

GEMINI_API_KEY болса — Google Gemini (тегін), болмаса — Claude.
"""
import json
import re
import time

import requests

from .config import settings

LANG_NAMES = {"kk": "қазақ", "ru": "орыс", "en": "ағылшын"}

PROMPT = """Сен YouTube-қа арналған видео сценарийін жазатын тәжірибелі сценаристсің.

Тақырып: {topic}
Тіл: {lang_name} тілі
Формат: {fmt_desc}
Ұзақтығы: шамамен {duration_desc} (диктор мәтіні барлығы {words} сөз шамасында)
Сахна саны: {scenes} шамасында

Талаптар:
- Бірінші сахна — көрерменді алғашқы 3 секундта ұстап қалатын мықты «hook».
- Сөйлемдер қысқа, ауызша айтуға ыңғайлы, табиғи {lang_name} тілінде (калькасыз).
- Әр сахнаның мәтіні 1–3 сөйлем. Мәтіннің жалпы көлемі көрсетілген ұзақтыққа сай болсын — қысқартпа да, созба да.
- Соңғы сахна — жазылуға / пікір қалдыруға шақыру.
- Әр сахнаға стоктан бейне іздеуге арналған ҚЫСҚА АҒЫЛШЫНША сұраныс бер (2–4 сөз).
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


WORDS_PER_SECOND = 2.0  # диктордың орташа сөйлеу жылдамдығы


def write_script(topic: str, lang: str = "kk", fmt: str = "shorts",
                 scenes: int | None = None, duration: int | None = None) -> dict:
    """duration — видеоның қалаған ұзақтығы, секундпен."""
    if not (settings.gemini_api_key or settings.anthropic_api_key):
        raise RuntimeError("GEMINI_API_KEY немесе ANTHROPIC_API_KEY көрсетілмеген")

    duration = duration or (45 if fmt == "shorts" else 240)
    scenes = scenes or max(4, round(duration / 8))
    fmt_desc = ("YouTube Shorts, тік видео 9:16" if fmt == "shorts"
                else "кәдімгі YouTube видео, көлденең 16:9")
    duration_desc = (f"{duration} секунд" if duration < 90
                     else f"{duration // 60} минут {duration % 60} секунд".replace(" 0 секунд", ""))

    prompt = PROMPT.format(topic=topic, lang_name=LANG_NAMES.get(lang, lang),
                           fmt_desc=fmt_desc, scenes=scenes, duration_desc=duration_desc,
                           words=round(duration * WORDS_PER_SECOND))
    text = _gemini(prompt) if settings.gemini_api_key else _claude(prompt)
    return parse_script(text)


GEMINI_FALLBACKS = ["gemini-flash-latest", "gemini-flash-lite-latest", "gemini-2.5-flash"]
RETRY_CODES = {429, 500, 502, 503, 504}


def _gemini(prompt: str) -> str:
    """Gemini-ді шақыру. Сервер бос болмаса, күтіп қайталайды, сосын басқа модельге ауысады."""
    models = [settings.gemini_model] + [m for m in GEMINI_FALLBACKS if m != settings.gemini_model]
    last_error = ""
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for attempt, wait in enumerate([0, 10, 30]):
            if wait:
                print(f"  … {model} бос емес, {wait} с күтеміз ({attempt + 1}/3)")
                time.sleep(wait)
            try:
                r = requests.post(
                    url,
                    headers={"x-goog-api-key": settings.gemini_api_key},
                    json={
                        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json"},
                    },
                    timeout=180,
                )
            except requests.RequestException as e:
                last_error = str(e)
                continue
            if r.status_code == 200:
                parts = r.json()["candidates"][0]["content"]["parts"]
                return "".join(p.get("text", "") for p in parts if not p.get("thought"))
            last_error = f"{model} {r.status_code}: {r.text[:300]}"
            if r.status_code == 404:
                break  # бұл модель жоқ — келесісіне өтеміз
            if r.status_code not in RETRY_CODES:
                raise RuntimeError(f"Gemini қатесі {last_error}")
        print(f"  ! {model} жауап бермеді, келесі модельге ауысамыз")
    raise RuntimeError(f"Gemini қазір қолжетімсіз, кейінірек қайталаңыз. Соңғы қате: {last_error}")


def _claude(prompt: str) -> str:
    import anthropic

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    msg = client.messages.create(
        model=settings.claude_model, max_tokens=4000,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(b.text for b in msg.content if b.type == "text")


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

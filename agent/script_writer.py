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
- Әр сахнаға стоктан бейне іздеуге арналған АҒЫЛШЫНША сұраныс бер (2–5 сөз). Ол сахнада айтылған НАҚТЫ затты көрсетсін
  және тақырыптың ортасын қоса жазсын (мыс. «golden eagle falconer kazakhstan», «kazakh steppe horse rider», «yurt mountains»).
  Тақырыпқа қатысы жоқ нәрсе (басқа елдің сәулеті, қала, теңіз т.б.) шықпайтындай жаз. Әр сахнада әртүрлі сұраныс болсын.
- Фактілерді ойдан шығарма.

Тек JSON қайтар, басқа мәтінсіз:
{{
  "title": "видео атауы (100 таңбадан аспасын)",
  "description": "YouTube сипаттамасы, 2–4 сөйлем + хэштегтер",
  "tags": ["тег1", "тег2", "..."],
  "visual_context": "бүкіл видеоға ортақ 2–3 ағылшынша сөз, мыс. kazakhstan steppe",
  "scenes": [
    {{"text": "диктор айтатын мәтін", "visual": "english stock footage query"}}
  ]
}}"""


WORDS_PER_SECOND = 2.0  # диктордың орташа сөйлеу жылдамдығы
LONG_THRESHOLD = 600    # 10 минуттан ұзын видео тараулап жазылады
CHAPTER_SECONDS = 600   # бір тарау ≈ 10 минут (тегін Gemini-ге сұраныс аз болсын)
LONG_SCENE_SECONDS = 15 # ұзын видеода бір сахна ≈ 15 секунд

OUTLINE_PROMPT = """Сен YouTube-қа арналған ұзын деректі видеоның сценаристісің.

Тақырып: {topic}
Тіл: {lang_name} тілі
Формат: {fmt_desc}
Жалпы ұзақтығы: шамамен {minutes} минут
Тарау саны: дәл {chapters}

Видеоның жоспарын құр: әр тараудың атауы және онда не айтылатыны (2–3 сөйлем).
Тараулар бір-бірін қайталамасын, логикалық ретпен жүрсін. Фактілерді ойдан шығарма.

Тек JSON қайтар:
{{
  "title": "видео атауы (100 таңбадан аспасын)",
  "description": "YouTube сипаттамасы, 3–5 сөйлем + хэштегтер",
  "tags": ["тег1", "тег2"],
  "visual_context": "бүкіл видеоға ортақ 2–3 ағылшынша сөз, мыс. kazakhstan steppe",
  "chapters": [{{"title": "тарау атауы", "summary": "мазмұны"}}]
}}"""

CHAPTER_PROMPT = """Сен YouTube-қа арналған ұзын деректі видеоның сценаристісің.

Видео: {title}
Тіл: {lang_name} тілі
Бүкіл видеоның жоспары:
{outline}

Қазір {n}-тарауды жаз: «{chapter_title}» — {chapter_summary}
{position}
Талаптар:
- Тараудың диктор мәтіні барлығы {words} сөз шамасында (≈{chapter_minutes} минут), {scenes} сахнаға бөлінсін.
- Әр сахнаның мәтіні 2–4 сөйлем, ауызша айтуға ыңғайлы, табиғи {lang_name} тілінде (калькасыз).
- Басқа тараулардың мазмұнын қайталама. Фактілерді ойдан шығарма.
- Әр сахнаға стоктан бейне іздеуге арналған АҒЫЛШЫНША сұраныс бер (2–5 сөз). Ол сахнада айтылған НАҚТЫ затты көрсетсін
  және тақырыптың ортасын қоса жазсын (мыс. «golden eagle falconer kazakhstan», «kazakh steppe horse rider», «yurt mountains»).
  Тақырыпқа қатысы жоқ нәрсе (басқа елдің сәулеті, қала, теңіз т.б.) шықпайтындай жаз. Әр сахнада әртүрлі сұраныс болсын.
{previous}
Тек JSON қайтар:
{{"scenes": [{{"text": "диктор мәтіні", "visual": "english stock footage query"}}]}}"""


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

    if duration > LONG_THRESHOLD:
        return _write_long(topic, lang, fmt_desc, duration)

    prompt = PROMPT.format(topic=topic, lang_name=LANG_NAMES.get(lang, lang),
                           fmt_desc=fmt_desc, scenes=scenes, duration_desc=duration_desc,
                           words=round(duration * WORDS_PER_SECOND))
    return parse_script(_ask(prompt))


GEMINI_FALLBACKS = ["gemini-flash-latest", "gemini-3.5-flash-lite", "gemini-flash-lite-latest"]
RETRY_CODES = {429, 500, 502, 503, 504}
WAITS = [0, 20, 60, 120]      # бір модельге қайталау аралықтары (секунд)
MIN_INTERVAL = 8              # тегін кілттің минуттық лимитіне сыю үшін сұраныстар арасы
_last_call = 0.0


def _retry_delay(r: requests.Response) -> int:
    """429 жауабындағы «retryDelay» (мыс. "34s") — Google қанша күт десе, сонша күтеміз."""
    m = re.search(r'"retryDelay":\s*"(\d+)', r.text or "")
    return int(m.group(1)) + 2 if m else 0


def _gemini(prompt: str) -> str:
    """Gemini-ді шақыру. Лимит/бос емес болса күтіп қайталайды, сосын басқа модельге ауысады."""
    global _last_call
    models = [settings.gemini_model] + [m for m in GEMINI_FALLBACKS if m != settings.gemini_model]
    last_error = ""
    for round_no in range(2):  # барлық модель жауап бермесе — 3 минут күтіп, тағы бір айналым
        if round_no:
            print("  … барлық модель бос емес, 3 минут күтіп, қайта көреміз")
            time.sleep(180)
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            extra = 0
            for attempt, wait in enumerate(WAITS):
                wait = max(wait, extra) if attempt else 0
                if wait:
                    print(f"  … {model}: {last_error[:40]} — {wait} с күтеміз ({attempt + 1}/{len(WAITS)})")
                    time.sleep(wait)
                gap = MIN_INTERVAL - (time.time() - _last_call)
                if gap > 0:
                    time.sleep(gap)
                _last_call = time.time()
                try:
                    r = requests.post(
                        url,
                        headers={"x-goog-api-key": settings.gemini_api_key},
                        json={
                            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                            "generationConfig": {"responseMimeType": "application/json"},
                        },
                        timeout=300,
                    )
                except requests.RequestException as e:
                    last_error = f"желі қатесі {e}"
                    continue
                if r.status_code == 200:
                    try:
                        parts = r.json()["candidates"][0]["content"]["parts"]
                        return "".join(p.get("text", "") for p in parts if not p.get("thought"))
                    except (KeyError, IndexError, ValueError):
                        last_error = f"{model} бос жауап: {r.text[:200]}"
                        continue
                last_error = f"{model} {r.status_code}"
                if r.status_code in (400, 404):
                    print(f"  ! {model} қолжетімсіз ({r.status_code}), келесі модельге өтеміз")
                    break
                if r.status_code not in RETRY_CODES:
                    raise RuntimeError(f"Gemini қатесі {model} {r.status_code}: {r.text[:300]}")
                extra = _retry_delay(r)
                if extra > 180:
                    # Күндік лимит таусылды (Google сағаттап күт дейді) — күтпей, келесі модельге
                    print(f"  ! {model}: бүгінгі тегін лимит таусылды, келесі модельге өтеміз")
                    break
            else:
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


def _ask(prompt: str) -> str:
    return _gemini(prompt) if settings.gemini_api_key else _claude(prompt)


def _write_long(topic: str, lang: str, fmt_desc: str, duration: int) -> dict:
    """Ұзын видео: алдымен жоспар, сосын әр тарау бөлек жазылады."""
    lang_name = LANG_NAMES.get(lang, lang)
    chapters_n = max(2, round(duration / CHAPTER_SECONDS))
    print(f"  • жоспар жазылуда ({chapters_n} тарау)")
    plan = _parse_json(_ask(OUTLINE_PROMPT.format(
        topic=topic, lang_name=lang_name, fmt_desc=fmt_desc,
        minutes=round(duration / 60), chapters=chapters_n)))
    chapters = plan.get("chapters") or []
    if not chapters:
        raise ValueError("Жоспарда тарау жоқ")
    outline = "\n".join(f"{i + 1}. {c.get('title', '')} — {c.get('summary', '')}"
                         for i, c in enumerate(chapters))

    per_chapter = duration / len(chapters)
    scenes_all: list[dict] = []
    for i, ch in enumerate(chapters):
        print(f"  • {i + 1}/{len(chapters)}-тарау: {ch.get('title', '')}")
        if i == 0:
            position = "Бұл — бірінші тарау: көрерменді алғашқы 10 секундта ұстап қалатын мықты «hook»-пен баста."
        elif i == len(chapters) - 1:
            position = "Бұл — соңғы тарау: қорытынды жаса да, соңғы сахнада жазылуға / пікір қалдыруға шақыр."
        else:
            position = "Бұл — ортаңғы тарау: сәлемдеспе, қорытынды жасама, алдыңғы тараудан жалғастыр."
        previous = ""
        if scenes_all:
            last = " ".join(sc["text"] for sc in scenes_all[-2:])
            previous = f"- Алдыңғы тарау мына сөздермен аяқталды: «{last}». Сол жерден жалғастыр.\n"
        data = _parse_json(_ask(CHAPTER_PROMPT.format(
            title=plan.get("title", topic), lang_name=lang_name, outline=outline, n=i + 1,
            chapter_title=ch.get("title", ""), chapter_summary=ch.get("summary", ""),
            position=position, words=round(per_chapter * WORDS_PER_SECOND),
            chapter_minutes=round(per_chapter / 60),
            scenes=max(4, round(per_chapter / LONG_SCENE_SECONDS)), previous=previous)))
        scenes_all.extend(dict(sc, chapter=i) for sc in data.get("scenes", []) if sc.get("text"))

    plan["scenes"] = scenes_all
    plan["chapters"] = [c.get("title", f"{i + 1}-тарау") for i, c in enumerate(chapters)]
    return parse_script(json.dumps(plan, ensure_ascii=False))


def _parse_json(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError(f"Жауаптан JSON табылмады:\n{text[:500]}")
    return json.loads(match.group(0))


def parse_script(text: str) -> dict:
    data = _parse_json(text)
    if not data.get("scenes"):
        raise ValueError("Сценарийде сахна жоқ")
    data["title"] = data.get("title", "Видео")[:100]
    data.setdefault("description", "")
    data.setdefault("tags", [])
    return data

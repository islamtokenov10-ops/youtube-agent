"""3-қадам: әр сахнаға тегін бейне табу (Pexels немесе Pixabay).

Кілт жоқ болса немесе ештеңе табылмаса — None (видеода түсті фон болады).
"""
import time
from pathlib import Path

import requests

from .config import settings

API = "https://api.pexels.com/videos/search"


def fetch_clip(query: str, out_path: Path, size: tuple[int, int], used: set,
               context: str = "") -> Path | None:
    """Алдымен нақты сұраныс, табылмаса — сұраныстың қысқа нұсқасы + видеоның жалпы контексті."""
    if not query:
        return None
    words = query.split()
    attempts = [query]
    if context:
        attempts.append(" ".join(words[:2] + context.split()[:2]))
        attempts.append(context)
    attempts.append(" ".join(words[:2]))
    seen = set()
    for q in attempts:
        q = q.strip()
        if not q or q in seen:
            continue
        seen.add(q)
        found = _pexels(q, out_path, size, used) or _pixabay(q, out_path, size, used)
        if found:
            return found
    return None


_last_call = 0.0


def _pixabay(query: str, out_path: Path, size: tuple[int, int], used: set) -> Path | None:
    global _last_call
    if not settings.pixabay_api_key:
        return None
    wait = 0.7 - (time.time() - _last_call)  # Pixabay: минутына 100 сұраныстан аспау
    if wait > 0:
        time.sleep(wait)
    _last_call = time.time()
    try:
        r = requests.get(
            "https://pixabay.com/api/videos/",
            params={"key": settings.pixabay_api_key, "q": query[:100],
                    "video_type": "film", "safesearch": "true", "per_page": 10},
            timeout=30,
        )
        r.raise_for_status()
        for hit in r.json().get("hits", []):
            vid = f"pixabay-{hit['id']}"
            if vid in used or _is_green_screen(hit.get("tags", "")):
                continue
            files = hit.get("videos", {})
            order = ("medium", "large", "small") if settings.light_clips else ("large", "medium", "small")
            file = next((files[k] for k in order
                         if files.get(k, {}).get("url")), None)
            if not file:
                continue
            used.add(vid)
            _download(file["url"], out_path)
            return out_path
    except requests.RequestException as e:
        print(f"  ! Pixabay қатесі ({query}): {e}")
    return None


BAD_TAGS = ("green screen", "greenscreen", "chroma", "subscribe", "comment", "like button")


def _is_green_screen(tags: str) -> bool:
    """Жасыл фон, «subscribe/comment» батырмалары сияқты дайын шаблон клиптері."""
    tags = tags.lower()
    return any(t in tags for t in BAD_TAGS)


def _pexels(query: str, out_path: Path, size: tuple[int, int], used: set) -> Path | None:
    if not settings.pexels_api_key:
        return None
    w, h = size
    orientation = "portrait" if h > w else "landscape"
    try:
        r = requests.get(
            API,
            headers={"Authorization": settings.pexels_api_key},
            params={"query": query, "orientation": orientation, "per_page": 10},
            timeout=30,
        )
        r.raise_for_status()
        for video in r.json().get("videos", []):
            if video["id"] in used:
                continue
            file = _best_file(video.get("video_files", []), w, h)
            if not file:
                continue
            used.add(video["id"])
            _download(file["link"], out_path)
            return out_path
    except requests.RequestException as e:
        print(f"  ! Pexels қатесі ({query}): {e}")
    return None


def _best_file(files: list[dict], w: int, h: int) -> dict | None:
    mp4 = [f for f in files if f.get("file_type") == "video/mp4" and f.get("width")]
    if not mp4:
        return None
    target = max(w, h)
    # Ең кемі мақсатты өлшемге жақын, бірақ 4K-дан ауыр емес файл
    good = [f for f in mp4 if max(f["width"], f["height"]) >= target * 0.6]
    pool = good or mp4
    return min(pool, key=lambda f: abs(max(f["width"], f["height"]) - target))


def _download(url: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(out_path, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)

"""3-қадам: әр сахнаға Pexels-тен тегін бейне табу.

Кілт жоқ болса немесе ештеңе табылмаса — None (видеода түсті фон болады).
"""
from pathlib import Path

import requests

from .config import settings

API = "https://api.pexels.com/videos/search"


def fetch_clip(query: str, out_path: Path, size: tuple[int, int], used: set[int]) -> Path | None:
    if not settings.pexels_api_key or not query:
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

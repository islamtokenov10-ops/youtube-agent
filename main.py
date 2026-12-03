"""YouTube агент: тақырып → сценарий → дауыс → видео → YouTube.

Мысалдар:
  python main.py "Алматының тарихы"
  python main.py "Қара тесік деген не?" --format long --upload --privacy unlisted
  python main.py --script output/xxx/script.json --upload
"""
import argparse
import json
import os
import re
import time
from pathlib import Path

from agent.config import FORMATS, settings


def slugify(text: str) -> str:
    s = re.sub(r"[^\w\s-]", "", text.lower(), flags=re.U)
    return re.sub(r"[\s_-]+", "-", s).strip("-")[:50] or "video"


def main() -> None:
    p = argparse.ArgumentParser(description="ЖИ YouTube агенті")
    p.add_argument("topic", nargs="?", help="видео тақырыбы")
    p.add_argument("--script", type=Path, help="дайын script.json (Claude-ды шақырмау)")
    p.add_argument("--lang", default="kk", choices=["kk", "ru", "en"])
    p.add_argument("--format", default="shorts", choices=list(FORMATS))
    p.add_argument("--scenes", type=int, help="сахна саны")
    p.add_argument("--duration", type=int, help="видео ұзақтығы, секундпен (мыс. 60)")
    p.add_argument("--upload", action="store_true", help="YouTube-қа жүктеу")
    p.add_argument("--privacy", default="private", choices=["private", "unlisted", "public"])
    args = p.parse_args()

    if not args.topic and not args.script:
        p.error("тақырып немесе --script керек")

    if args.duration and args.duration > 180 and args.format == "shorts":
        print("ℹ️  3 минуттан ұзын видео Shorts бола алмайды — формат long-қа ауыстырылды")
        args.format = "long"
    if args.duration and args.duration > 600:
        settings.light_clips = True
    size = FORMATS[args.format]
    if args.format == "long" and args.duration and args.duration > 600:
        size = (1280, 720)  # ұзын видео 720p — 2 есе жылдам жасалады

    # 1. Сценарий
    if args.script:
        script = json.loads(args.script.read_text(encoding="utf-8"))
        workdir = args.script.parent
    else:
        from agent.script_writer import write_script
        print(f"✍️  Сценарий жазылуда: {args.topic}")
        script = write_script(args.topic, args.lang, args.format, args.scenes, args.duration)
        workdir = settings.output_dir / f"{time.strftime('%Y%m%d-%H%M')}-{slugify(args.topic)}"
        workdir.mkdir(parents=True, exist_ok=True)
        (workdir / "script.json").write_text(
            json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"   Атауы: {script['title']}  ({len(script['scenes'])} сахна)")

    # 2–3. Дауыс + бейнелер
    from agent.tts import synthesize
    from agent.visuals import fetch_clip

    from concurrent.futures import ThreadPoolExecutor
    import threading

    used: set = set()
    lock = threading.Lock()
    print(f"🎙️  Дауыс пен бейнелер дайындалуда ({len(script['scenes'])} сахна)")

    def prepare(i):
        sc = script["scenes"][i]
        for attempt in range(3):
            try:
                audio = synthesize(sc["text"], workdir / "audio" / f"{i:03d}.mp3", args.lang)
                break
            except Exception as e:  # noqa: BLE001 — желі үзілсе қайталаймыз
                if attempt == 2:
                    raise
                print(f"  ! дауыс қатесі ({e}), қайталаймыз")
                time.sleep(5)
        with lock:  # Pixabay лимиті мен «used» тізімі үшін клиптерді кезекпен іздейміз
            clip = fetch_clip(sc.get("visual", ""), workdir / "clips" / f"{i:03d}.mp4", size, used,
                              script.get("visual_context", ""))
        return {"text": sc["text"], "audio": audio, "clip": clip, "chapter": sc.get("chapter")}

    with ThreadPoolExecutor(max_workers=4) as ex:
        scenes = list(ex.map(prepare, range(len(script["scenes"]))))

    # 4. Видео
    from agent.video import build_video
    print("🎬 Видео құрастырылуда")
    video = build_video(scenes, size, workdir / "video.mp4", workdir / "build")
    print(f"✅ Видео дайын: {video}")

    # Ұзын видеоға YouTube тарауларын (уақыт белгілерін) сипаттамаға қосу
    chapters_text = youtube_chapters(scenes, script.get("chapters") or [])
    if chapters_text:
        script["description"] = f"{script['description']}\n\n{chapters_text}"
        (workdir / "script.json").write_text(
            json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    # 5. Обложка
    thumb = None
    try:
        from agent.thumbnail import make_thumbnail
        thumb = make_thumbnail(video, script["title"], workdir / "thumbnail.jpg")
        print(f"🖼️  Обложка дайын: {thumb}")
    except Exception as e:  # noqa: BLE001
        print(f"  ! Обложка жасалмады: {e}")

    # 6. YouTube
    if args.upload:
        from agent.uploader import set_thumbnail, upload
        print("📤 YouTube-қа жүктелуде")
        url = upload(video, script["title"], script["description"], script["tags"],
                     privacy=args.privacy, shorts=args.format == "shorts")
        print(f"✅ Жүктелді: {url}")
        _summary(f"### ✅ YouTube-қа жүктелді\n{url}\n")
        if thumb and args.format != "shorts":  # Shorts-қа API арқылы обложка қойылмайды
            if set_thumbnail(url, thumb):
                print("✅ Обложка қойылды")

    _summary(f"### 🎬 {script['title']}\n\n" + "\n\n".join(
        f"{i + 1}. {s['text']}" for i, s in enumerate(script["scenes"])) + "\n")


def youtube_chapters(scenes: list[dict], titles: list[str]) -> str:
    """YouTube тараулары: «0:00 Атауы» жолдары (кемінде 3 тарау керек)."""
    if len(titles) < 3:
        return ""
    lines, t, seen = [], 0.0, set()
    for sc in scenes:
        ch = sc.get("chapter")
        if ch is not None and ch not in seen and ch < len(titles):
            seen.add(ch)
            start = 0 if not lines else int(t)
            h, rem = divmod(start, 3600)
            m, sec = divmod(rem, 60)
            stamp = f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"
            lines.append(f"{stamp} {titles[ch]}")
        t += sc.get("duration", 0)
    return "Тараулар:\n" + "\n".join(lines) if len(lines) >= 3 else ""


def _summary(text: str) -> None:
    """GitHub Actions бетінде нәтижені көрсету."""
    path = os.getenv("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()

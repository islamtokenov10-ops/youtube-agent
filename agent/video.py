"""4-қадам: ffmpeg арқылы видео құрастыру (бейне + дауыс + субтитр + музыка)."""
import json
import shutil
import subprocess
from pathlib import Path

from .config import settings

FPS = 30
GRADIENTS = [
    ("0x0f172a", "0x1e40af"), ("0x1e1b4b", "0x7c3aed"), ("0x042f2e", "0x0d9488"),
    ("0x450a0a", "0xb45309"), ("0x172554", "0x0891b2"), ("0x3b0764", "0xdb2777"),
]


def _run(cmd: list[str], cwd: Path | None = None) -> None:
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg қатесі:\n{' '.join(cmd)}\n{res.stderr[-2000:]}")


def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout
    return float(json.loads(out)["format"]["duration"])


def _scene_clip(i: int, sc: dict, size, out: Path, preset: str, crf: str) -> float:
    """Бір сахна: бейне + дауыс + осы сахнаның субтитрі — бір рет кодтаумен."""
    w, h = size
    audio, clip = Path(sc["audio"]), sc.get("clip")
    dur = probe_duration(audio) + 0.3
    ass = out.with_suffix(".ass")
    write_ass([dict(sc, duration=dur)], size, ass)
    sub = f"ass={ass.name}" + (f":fontsdir={settings.fonts_dir}" if settings.fonts_dir else "")
    vf = (f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
          f"setsar=1,fps={FPS},eq=brightness=-0.06:saturation=1.1,{sub},format=yuv420p")
    if clip:
        vin = ["-stream_loop", "-1", "-i", str(clip)]
    else:
        c0, c1 = GRADIENTS[i % len(GRADIENTS)]
        vin = ["-f", "lavfi", "-i",
               f"gradients=s={w}x{h}:c0={c0}:c1={c1}:x0=0:y0=0:x1={w}:y1={h}:speed=0.015:r={FPS}"]
    vin = [str(Path(x).resolve()) if x.endswith((".mp4", ".mov")) else x for x in vin]
    _run([
        "ffmpeg", "-y", *vin, "-i", str(audio.resolve()),
        "-filter:v", vf, "-filter:a", "apad,aresample=48000",
        "-map", "0:v", "-map", "1:a", "-t", f"{dur:.3f}",
        "-c:v", "libx264", "-preset", preset, "-crf", crf, "-threads", "2",
        "-c:a", "aac", "-b:a", "160k", "-ac", "2", out.name,
    ], cwd=out.parent)
    return dur


# ---------- субтитрлер (ASS) ----------

def _ts(t: float) -> str:
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _chunks(text: str, words_per: int) -> list[str]:
    words = text.split()
    return [" ".join(words[i:i + words_per]) for i in range(0, len(words), words_per)]


def write_ass(scenes: list[dict], size, out: Path) -> None:
    w, h = size
    vertical = h > w
    fontsize = int(h * (0.042 if vertical else 0.055))
    align, margin_v = (5, 0) if vertical else (2, int(h * 0.08))
    words_per = 3 if vertical else 7
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{settings.font_name},{fontsize},&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,{max(3, fontsize // 12)},2,{align},{int(w*0.08)},{int(w*0.08)},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    t = 0.0
    for sc in scenes:
        speech = sc["duration"] - 0.3
        parts = _chunks(sc["text"], words_per)
        total_chars = sum(len(p) for p in parts) or 1
        cur = t
        for p in parts:
            d = speech * len(p) / total_chars
            text = p.replace("{", "(").replace("}", ")")
            lines.append(f"Dialogue: 0,{_ts(cur)},{_ts(cur + d)},Main,,0,0,0,,"
                         f"{{\\fad(60,0)}}{text}")
            cur += d
        t += sc["duration"]
    out.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")


# ---------- жинау ----------

def build_video(scenes: list[dict], size, out_path: Path, workdir: Path) -> Path:
    """scenes: [{text, audio: Path, clip: Path|None}] → дайын mp4.

    Әр сахна субтитрімен бірге бір рет кодталады (параллель), сосын қайта кодтаусыз
    біріктіріледі. Ұзын видеода бұл бұрынғыдан 2–3 есе жылдам.
    """
    from concurrent.futures import ThreadPoolExecutor

    workdir.mkdir(parents=True, exist_ok=True)
    long_video = len(scenes) > 40
    preset, crf = ("superfast", "23") if long_video else ("veryfast", "21")
    parts = [workdir / f"part_{i:03d}.mp4" for i in range(len(scenes))]
    done = 0

    def job(i):
        nonlocal done
        scenes[i]["duration"] = _scene_clip(i, scenes[i], size, parts[i], preset, crf)
        done += 1
        if done % 10 == 0 or done == len(scenes):
            print(f"  • сахналар: {done}/{len(scenes)}", flush=True)

    with ThreadPoolExecutor(max_workers=2) as ex:
        list(ex.map(job, range(len(scenes))))

    (workdir / "parts.txt").write_text("".join(f"file '{p.name}'\n" for p in parts))
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "parts.txt",
          "-c", "copy", "joined.mp4"], cwd=workdir)

    music = Path(settings.music_file) if settings.music_file else None
    if music and music.exists():
        # Музыка: тек дыбыс қайта кодталады, бейне көшіріледі
        _run(["ffmpeg", "-y", "-i", "joined.mp4", "-stream_loop", "-1", "-i", str(music.resolve()),
              "-filter_complex", "[1:a]volume=0.12[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
              "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
              "-movflags", "+faststart", "final.mp4"], cwd=workdir)
    else:
        _run(["ffmpeg", "-y", "-i", "joined.mp4", "-c", "copy", "-movflags", "+faststart",
              "final.mp4"], cwd=workdir)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(workdir / "final.mp4"), out_path)
    return out_path

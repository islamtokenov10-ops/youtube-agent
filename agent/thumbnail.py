"""6-қадам: обложка (thumbnail) жасау.

Видеодан ең жарық, анық кадрды алып, үстіне үлкен әріппен атауын жазады.
YouTube обложкасы әрқашан 1280×720 (16:9) болады.
"""
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageStat

from .config import settings

W, H = 1280, 720
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


def _font(size: int) -> ImageFont.FreeTypeFont:
    if settings.fonts_dir:
        FONT_CANDIDATES.insert(0, str(Path(settings.fonts_dir) / "DejaVuSans-Bold.ttf"))
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


def _duration(video: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
        capture_output=True, text=True,
    ).stdout.strip()
    return float(out or 0)


def _best_frame(video: Path, workdir: Path) -> Image.Image:
    """Бірнеше кадр алып, ең контрастысын таңдаймыз (қара/бұлыңғыр кадрларды тастаймыз)."""
    dur = _duration(video)
    best, best_score = None, -1.0
    for i, frac in enumerate((0.08, 0.2, 0.33, 0.5, 0.66)):
        path = workdir / f"thumb_cand_{i}.jpg"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{dur * frac:.2f}", "-i", str(video),
             "-frames:v", "1", "-q:v", "2", str(path)],
            capture_output=True,
        )
        if not path.exists():
            continue
        img = Image.open(path).convert("RGB")
        stat = ImageStat.Stat(img.convert("L"))
        brightness, contrast = stat.mean[0], stat.stddev[0]
        score = contrast - abs(brightness - 120) * 0.5
        if score > best_score:
            best, best_score = img, score
    if best is None:
        best = Image.new("RGB", (W, H), (20, 30, 60))
    return best


def _cover(img: Image.Image) -> Image.Image:
    """Кадрды 16:9-ға кесіп, 1280×720-ға келтіру (тік видеоның ортасынан)."""
    w, h = img.size
    target = W / H
    if w / h > target:
        nw = int(h * target)
        img = img.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = int(w / target)
        top = max(0, (h - nh) // 3)
        img = img.crop((0, top, w, top + nh))
    return img.resize((W, H), Image.LANCZOS)


def make_thumbnail(video: Path, title: str, out: Path) -> Path:
    workdir = out.parent
    clips = sorted((workdir / "clips").glob("*.mp4"))  # субтитрсіз бастапқы клиптер
    candidates = [_best_frame(c, workdir) for c in clips[:6]] if clips else [_best_frame(video, workdir)]
    img = _cover(max(candidates, key=lambda im: ImageStat.Stat(im.convert("L")).stddev[0]))
    img = ImageEnhance.Color(img).enhance(1.35)
    img = ImageEnhance.Contrast(img).enhance(1.15)

    # Мәтін оқылу үшін сол жақтан қараңғы градиент
    shade = Image.new("L", (W, H))
    for x in range(W):
        shade.paste(int(200 * max(0.0, 1 - x / (W * 0.75))), (x, 0, x + 1, H))
    img = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, shade)

    draw = ImageDraw.Draw(img)
    text = title.replace("#shorts", "").replace("#Shorts", "").strip().upper()
    # «Негізгі: түсіндірме» → негізгісі үлкен сары, қалғаны кішірек ақ
    main, _, sub = text.partition(":")
    main, sub = main.strip(), sub.strip()
    if not sub and len(main) > 28:
        words = main.split()
        main, sub = " ".join(words[:3]), " ".join(words[3:])

    def layout(size):
        font, sfont = _font(size), _font(int(size * 0.62))
        mlines = textwrap.wrap(main, width=max(6, int(W * 0.62 / (size * 0.6))))
        slines = textwrap.wrap(sub, width=max(8, int(W * 0.62 / (size * 0.62 * 0.6)))) if sub else []
        rows = [(l, font, size, (255, 214, 0)) for l in mlines] + \
               [(l, sfont, int(size * 0.62), (255, 255, 255)) for l in slines]
        return rows

    for size in range(130, 40, -4):
        rows = layout(size)
        height = sum(int(sz * 1.15) for _, _, sz, _ in rows)
        widest = max(draw.textlength(t, font=f) for t, f, _, _ in rows)
        if widest <= W * 0.68 and height <= H * 0.78:
            break
    y = (H - height) // 2
    for t, f, sz, color in rows:
        draw.text((60, y), t, font=f, fill=color,
                  stroke_width=max(3, sz // 14), stroke_fill=(0, 0, 0))
        y += int(sz * 1.15)

    # Жиегіне жұқа сары жолақ — YouTube-та көзге түседі
    draw.rectangle((0, H - 14, W, H), fill=(255, 214, 0))

    img = img.filter(ImageFilter.UnsharpMask(radius=1, percent=60))
    img.save(out, "JPEG", quality=90, optimize=True)
    return out

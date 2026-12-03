"""Баптаулар: .env файлынан оқылады."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

FORMATS = {
    "shorts": (1080, 1920),  # 9:16 тік видео
    "long": (1920, 1080),    # 16:9 кәдімгі видео
}

EDGE_VOICES = {
    "kk": "kk-KZ-DauletNeural",   # әйел дауысы: kk-KZ-AigulNeural
    "ru": "ru-RU-DmitryNeural",
    "en": "en-US-GuyNeural",
}


@dataclass
class Settings:
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-flash-latest")

    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    claude_model: str = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")

    elevenlabs_api_key: str = os.getenv("ELEVENLABS_API_KEY", "")
    elevenlabs_voice_id: str = os.getenv("ELEVENLABS_VOICE_ID", "")
    elevenlabs_model: str = os.getenv("ELEVENLABS_MODEL", "eleven_v3")
    edge_voice: str = os.getenv("EDGE_VOICE", "")

    pexels_api_key: str = os.getenv("PEXELS_API_KEY", "")
    pixabay_api_key: str = os.getenv("PIXABAY_API_KEY", "")
    light_clips: bool = False  # ұзын видеода жеңілірек (720p) клиптер жүктеу

    youtube_client_secret: Path = ROOT / os.getenv("YOUTUBE_CLIENT_SECRET", "client_secret.json")
    youtube_token: Path = ROOT / os.getenv("YOUTUBE_TOKEN", "token.json")

    font_name: str = os.getenv("SUB_FONT", "DejaVu Sans")
    fonts_dir: str = os.getenv("SUB_FONTS_DIR", "")
    music_file: str = os.getenv("MUSIC_FILE", "")

    output_dir: Path = ROOT / "output"


settings = Settings()

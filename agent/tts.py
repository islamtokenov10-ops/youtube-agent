"""2-қадам: мәтінді дауысқа айналдыру.

ElevenLabs кілті болса — ElevenLabs, болмаса тегін Microsoft edge-tts.
"""
import asyncio
from pathlib import Path

import requests

from .config import EDGE_VOICES, settings


def synthesize(text: str, out_path: Path, lang: str = "kk") -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if settings.elevenlabs_api_key and settings.elevenlabs_voice_id:
        return _elevenlabs(text, out_path)
    return _edge(text, out_path, lang)


def _edge(text: str, out_path: Path, lang: str) -> Path:
    import edge_tts

    voice = settings.edge_voice or EDGE_VOICES.get(lang, EDGE_VOICES["en"])

    async def run():
        await edge_tts.Communicate(text, voice, rate="+5%").save(str(out_path))

    asyncio.run(run())
    return out_path


def _elevenlabs(text: str, out_path: Path) -> Path:
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{settings.elevenlabs_voice_id}"
    r = requests.post(
        url,
        headers={"xi-api-key": settings.elevenlabs_api_key, "Content-Type": "application/json"},
        json={"text": text, "model_id": settings.elevenlabs_model},
        timeout=120,
    )
    r.raise_for_status()
    out_path.write_bytes(r.content)
    return out_path

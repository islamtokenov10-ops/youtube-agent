"""5-қадам: YouTube Data API v3 арқылы видеоны жүктеу."""
import os
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from .config import settings

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def _credentials() -> Credentials:
    # Бұлтта (GitHub Actions) іске қосылғанда: кілттер ортаның айнымалыларынан алынады
    refresh = os.getenv("YOUTUBE_REFRESH_TOKEN")
    if refresh:
        creds = Credentials(
            None, refresh_token=refresh, token_uri="https://oauth2.googleapis.com/token",
            client_id=os.environ["YOUTUBE_CLIENT_ID"],
            client_secret=os.environ["YOUTUBE_CLIENT_SECRET_VALUE"], scopes=SCOPES,
        )
        creds.refresh(Request())
        return creds

    creds = None
    if settings.youtube_token.exists():
        creds = Credentials.from_authorized_user_file(str(settings.youtube_token), SCOPES)
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        if not settings.youtube_client_secret.exists():
            raise RuntimeError(
                f"{settings.youtube_client_secret.name} табылмады. README-дегі "
                "«YouTube API баптау» бөлімін қараңыз."
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(settings.youtube_client_secret), SCOPES)
        creds = flow.run_local_server(port=0)  # браузер ашылады, бір рет кіресіз
    settings.youtube_token.write_text(creds.to_json())
    return creds


def upload(video: Path, title: str, description: str, tags: list[str],
           privacy: str = "private", shorts: bool = True, category: str = "22") -> str:
    if shorts and "#shorts" not in (title + description).lower():
        description = f"{description}\n\n#Shorts"
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags[:30],
            "categoryId": category,  # 22 = People & Blogs, 27 = Education
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,  # ЖИ дауысы бар екенін белгілеу
        },
    }
    youtube = build("youtube", "v3", credentials=_credentials())
    req = youtube.videos().insert(
        part="snippet,status", body=body,
        media_body=MediaFileUpload(str(video), chunksize=8 << 20, resumable=True),
    )
    response = None
    while response is None:
        status, response = req.next_chunk()
        if status and int(status.progress() * 100) // 10 != getattr(upload, "_last", -1):
            upload._last = int(status.progress() * 100) // 10
            print(f"  жүктелуде: {upload._last * 10}%")
    return f"https://youtu.be/{response['id']}"


def set_thumbnail(video_url: str, image: Path) -> bool:
    """Обложканы орнату. Арна расталмаған болса YouTube рұқсат бермейді — видео бәрібір жүктеледі."""
    video_id = video_url.rstrip("/").split("/")[-1]
    try:
        youtube = build("youtube", "v3", credentials=_credentials())
        youtube.thumbnails().set(
            videoId=video_id, media_body=MediaFileUpload(str(image), mimetype="image/jpeg"),
        ).execute()
        return True
    except Exception as e:  # noqa: BLE001 — обложка қатесі видеоны тоқтатпауы керек
        print(f"  ! Обложка қойылмады: {e}")
        print("    Арнаны растаңыз: https://www.youtube.com/verify")
        return False

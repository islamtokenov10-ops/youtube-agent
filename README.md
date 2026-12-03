# youtube-agent

ЖИ YouTube агенті. Бір тақырыптан бастап мына қадамдарды өзі орындайды:

1. ✍️ **Сценарий** жазады (тегін Google Gemini немесе Claude API)
2. 🎙️ **Дауыс** береді (тегін Microsoft edge-tts немесе ElevenLabs)
3. 🎞️ Әр сахнаға **бейне** табады (Pixabay немесе Pexels, тегін)
4. 🎬 **Видео** құрастырады: бейне, дауыс, субтитр, фондық музыка (ffmpeg)
5. 📤 **YouTube-қа жүктейді** (YouTube Data API)

Shorts (9:16) және кәдімгі (16:9) форматтарын жасай алады. Қазақ, орыс және ағылшын тілдерін қолдайды.

## 📱 Тек телефонмен қолдану (GitHub Actions)

Компьютер керек емес. Видеоны GitHub-тың серверлері тегін жасайды.

### 1. Кілттерді GitHub-қа енгізу (бір рет)
Репозиторийдің **Settings → Secrets and variables → Actions → New repository secret** бөліміне кіріп, мына кілттерді қосыңыз:

| Secret атауы | Міндетті ме |
|---|---|
| `GEMINI_API_KEY` (тегін, https://aistudio.google.com/apikey) **немесе** `ANTHROPIC_API_KEY` | иә, біреуі |
| `PIXABAY_API_KEY` (тегін, https://pixabay.com/api/docs/) немесе `PEXELS_API_KEY` | ұсынылады (бос болса фон түсті болады) |
| `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` | YouTube-қа жүктеу үшін ғана |
| `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID` | міндетті емес |

> Телефонда Settings мәзірі көрінбесе, браузер мәзірінен **«Компьютерлік нұсқа» (Desktop site)** режимін қосыңыз.

### 2. YouTube кілттерін телефоннан алу
1. https://console.cloud.google.com сайтында жоба ашыңыз да, **YouTube Data API v3**-ті қосыңыз (Enable).
2. **OAuth consent screen** бөлімінде *External* түрін таңдаңыз да, өз Gmail-іңізді **Test users** тізіміне қосыңыз. Кейін **Publish app** батырмасын басып, қолданбаны **In production** күйіне ауыстырыңыз. Әйтпесе кілт 7 күннен кейін істен шығады.
3. **Credentials → Create credentials → OAuth client ID** жолымен кіріп, түрін **Web application** етіп таңдаңыз. **Authorized redirect URIs** өрісіне мынаны жазыңыз:
   `https://developers.google.com/oauthplayground`
   Шыққан **Client ID** мен **Client secret**-ті көшіріп алыңыз.
4. https://developers.google.com/oauthplayground сайтын ашыңыз. ⚙️ белгісін басып, **Use your own OAuth credentials** дегенді белгілеңіз де, Client ID мен secret-ті қойыңыз.
5. Сол жақтағы өріске `https://www.googleapis.com/auth/youtube.upload` деп жазып, **Authorize APIs** батырмасын басыңыз. Аккаунтыңызды таңдаңыз да, рұқсат беріңіз. «Google hasn't verified this app» деген ескерту шықса, **Advanced → Go to ...** дегенді басыңыз.
6. **Exchange authorization code for tokens** батырмасын басып, шыққан **Refresh token**-ді көшіріп алыңыз.
7. Үшеуін де 1-қадамдағыдай Secrets-ке қосыңыз.

### 3. Видео жасау
1. Репозиторийде **Actions** бөліміне кіріп, сол жақтан **Видео жасау** дегенді таңдаңыз.
2. **Run workflow** батырмасын басыңыз да, тақырыпты жазыңыз. YouTube-қа бірден жүктеу керек болса, **YouTube-қа жүктеу** құсбелгісін қойыңыз.
3. Жасыл **Run workflow** батырмасын басыңыз. 3–6 минуттан кейін видео дайын болады.
4. Іске қосылған жұмысты ашыңыз да, төмендегі **Artifacts → video** сілтемесінен видеоны жүктеп алыңыз. Видео YouTube-қа жүктелсе, оның сілтемесі сол беттің жоғарғы жағында көрсетіледі.

## Орнату (компьютерде)

```bash
git clone https://github.com/islamtokenov10-ops/youtube-agent.git
cd youtube-agent
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # кейін .env ішіне кілттерді жазыңыз
```

Компьютерде **ffmpeg** орнатылған болуы керек:
- Windows: `winget install ffmpeg`
- macOS: `brew install ffmpeg`
- Linux: `sudo apt install ffmpeg`

## Кілттер (.env)

| Кілт | Не үшін | Қайдан алуға болады |
|---|---|---|
| `GEMINI_API_KEY` | сценарий жазу, тегін (**бұл немесе Anthropic кілті міндетті**) | https://aistudio.google.com/apikey |
| `ANTHROPIC_API_KEY` | сценарий жазу, Claude арқылы (ақылы) | https://console.anthropic.com |
| `PIXABAY_API_KEY` | тегін бейнелер (жоқ болса түсті фон қойылады) | https://pixabay.com/api/docs/ |
| `PEXELS_API_KEY` | тегін бейнелер (Pixabay-дің баламасы) | https://www.pexels.com/api/ |
| `ELEVENLABS_API_KEY` + `ELEVENLABS_VOICE_ID` | сапалы дауыс (жоқ болса тегін edge-tts) | https://elevenlabs.io |
| `MUSIC_FILE` | фондық музыка (mp3 файлының жолы) | YouTube Audio Library |

## YouTube API баптау (бір рет қана)

1. https://console.cloud.google.com сайтында жаңа жоба ашыңыз.
2. **APIs & Services → Library** бөлімінен **YouTube Data API v3**-ті тауып, қосыңыз (Enable).
3. **OAuth consent screen** бөлімінде *External* түрін таңдаңыз да, **Test users** тізіміне өз Gmail-іңізді қосыңыз.
4. **Credentials → Create credentials → OAuth client ID** жолымен кіріп, түрін **Desktop app** етіп таңдаңыз.
5. JSON файлын жүктеп алып, жоба қалтасына `client_secret.json` деген атпен салыңыз.

Алғаш жүктегенде браузер ашылады. Сол жерде YouTube аккаунтыңызды таңдайсыз, содан кейін `token.json` сақталады да, браузер қайта сұралмайды.

> ⚠️ Google тексермеген жобадан жүктелген видеолар YouTube-та **private** болып қалуы мүмкін. Видеоны жария ету үшін жобаңызды Google-дың аудитінен өткізу керек.

## Қолдану

```bash
# Shorts жасау (видео output/ қалтасына сақталады)
python main.py "Хан Тәңірі туралы 5 қызық дерек"

# Жасап, бірден YouTube-қа жүктеу (әдепкі түрде private)
python main.py "Қара тесік деген не?" --upload

# Ұзақ видео, unlisted
python main.py "Алтын Орданың тарихы" --format long --upload --privacy unlisted

# Сценарийді қолмен түзеп, қайта құрастыру
python main.py --script output/<видео-қалтасы>/script.json --upload
```

Параметрлер:
- `--lang`: `kk` (әдепкі), `ru` немесе `en`
- `--format`: `shorts` (әдепкі) немесе `long`
- `--scenes`: сахна саны
- `--upload`: YouTube-қа жүктеу
- `--privacy`: `private` (әдепкі), `unlisted` немесе `public`

## Құрылымы

```
main.py                 # CLI: барлық қадамды ретімен іске қосады
agent/config.py         # баптаулар (.env)
agent/script_writer.py  # 1. Claude → script.json
agent/tts.py            # 2. мәтін → дауыс (mp3)
agent/visuals.py        # 3. Pexels бейнелері
agent/video.py          # 4. ffmpeg: сахналар, субтитр, музыка
agent/uploader.py       # 5. YouTube-қа жүктеу
```

Әр видеоның қалтасында `script.json`, `audio/`, `clips/`, `video.mp4` файлдары сақталады.

## Claude скилдері (`skills/`)

Репозиторийде YouTube-қа арналған 11 Claude скилі бар: `yt-ideas`, `yt-research`, `yt-script`, `yt-titles`, `yt-thumbnail`, `yt-seo`, `yt-shorts`, `yt-package`, `yt-channel-audit`, `yt-analytics`, `yt-growth-plan`. Бұл қалта Claude Code плагині ретінде орнатылады (`.claude-plugin/plugin.json`). `scripts/` қалтасында hook, атау және тұмшақты тексеретін шағын Python құралдары бар.

## Ұзын видео (10–40 минут)

**Run workflow** терезесінде **Ұзақтығы** өрісінен `1200`, `1800` немесе `2400` дегенді таңдаңыз (20, 30 және 40 минут). Ондай видео:
- тарауларға бөлініп жазылады: алдымен жоспар, сосын әр 5 минуттық тарау бөлек жазылады;
- YouTube сипаттамасына тараулардың уақыт белгілері (`0:00 ...`) өзі қосылады;
- 30–60 минут ішінде дайын болады.

⚠️ YouTube 15 минуттан ұзын видеоны тек **расталған** арнадан жүктеуге рұқсат береді: https://www.youtube.com/verify

## Ескертпелер

- Видео ЖИ дауысымен жасалатындықтан, YouTube-қа жүктегенде `containsSyntheticMedia` белгісі автоматты түрде қойылады.
- YouTube API-дің тегін квотасы тәулігіне шамамен 6 видео жүктеуге жетеді.
- Субтитр шрифтінде қазақ әріптері (Ә Ғ Қ Ң Ө Ұ Ү Һ І) болуы керек. Әдепкі шрифт — `DejaVu Sans`.

# Tech Shorts Generator

Turn a technical topic into a vertical YouTube Short / Instagram Reel — script, narration, animated diagrams, and YouTube upload — with one click. Built entirely on free, open tools.

> **One topic in. One vertical video out. Optionally uploaded to YouTube.**

| Input | Output |
|---|---|
| `"How HTTPS works"` | A 30-second 1080×1920 MP4 with a hook, a definition card, a 3-step flow diagram, an HTTP-vs-HTTPS comparison, captions burned in, and a YouTube link. |

---

## How it looks

Each video is composed of typed "scenes" rendered with Pillow at 1080×1920, then mux'd with TTS narration and word-synced captions via FFmpeg.

| Definition scene | Flow scene | Compare scene |
|---|---|---|
| Term + plain-English meaning | Numbered steps with arrows | Side-by-side with a "vs" badge |

---

## Features

- **Local script generation** — Ollama runs a llama3.2 model on your machine to draft a structured, scene-aware script (hook, 3-4 typed scenes, CTA).
- **Free TTS with word-level timings** — Microsoft Edge TTS (`edge-tts`) gives natural narration plus word boundaries for precise caption sync.
- **Scene-aware visuals** — Pillow renderers for four scene types: `definition`, `concept`, `flow`, `compare`. One palette per video for visual consistency.
- **Word-synced burned-in captions** — ASS subtitle file driven by TTS word boundaries; FFmpeg burns them into the video.
- **FFmpeg concat** — Per-scene PNGs concatenated with per-scene durations so visuals advance with the narration.
- **One-click YouTube upload** — Google's YouTube Data API v3 via OAuth installed-app flow; refresh token cached locally.
- **Streamlit UI** — Type a topic, click Generate + Upload, watch progress, preview the result inline.

---

## Architecture

```
 topic  ─►  script_writer.py   ─►  tts.py             ─►  visuals.py            ─►  assembler.py     ─►  uploader.py
            (Ollama JSON)          (Edge TTS + words)     (Pillow scenes + ASS)     (FFmpeg concat)      (YouTube API)
                                                                                                              │
                                                                                                              ▼
                                                                                                       https://youtu.be/...
```

Source layout:

```
.
├── app.py               # Streamlit UI
├── main.py              # CLI entrypoint + reusable run() function
├── config.py            # Env-driven paths, voice, video dims
├── src/
│   ├── script_writer.py # Ollama → typed scenes
│   ├── tts.py           # Edge TTS → mp3 + word timings
│   ├── visuals.py       # Pillow scene renderers + ASS captions
│   ├── assembler.py     # FFmpeg concat + ASS burn-in
│   └── uploader.py      # YouTube Data API v3
├── scripts/             # Per-step integration tests
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## Setup (one-time, ~10 minutes)

### 1. Prerequisites
- **Windows 10/11** (paths and font lookup are Windows-specific; Linux/Mac users will need small adjustments)
- **Python 3.11+**
- **Ollama** — https://ollama.com/download

FFmpeg is provided automatically by the `imageio-ffmpeg` Python package — no separate install needed.

### 2. Clone and install

```powershell
git clone https://github.com/<your-username>/tech-shorts-generator.git
cd tech-shorts-generator

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Pull the LLM

```powershell
ollama pull llama3.2
```

> If you have under 8 GB free RAM, use `llama3.2:1b` and set `OLLAMA_MODEL=llama3.2:1b` in `.env`.

### 4. Configure env

```powershell
Copy-Item .env.example .env
```

Open `.env` and tweak if you want a different voice, model, or default privacy.

### 5. Google Cloud OAuth (one-time, for upload)

The YouTube Data API is free. You only need to give the script permission to upload to *your* channel.

1. Open https://console.cloud.google.com/ → create a project (e.g. `video-creator`).
2. Enable **YouTube Data API v3** at https://console.cloud.google.com/apis/library/youtube.googleapis.com
3. **APIs & Services → OAuth consent screen**:
   - User type: **External**
   - App name, support email, developer email: your Gmail
   - Add your Gmail under **Test users**
   - Leave publishing status as **Testing** (production requires Google verification which is unnecessary for personal use)
4. **APIs & Services → Credentials → + Create Credentials → OAuth client ID**
   - Application type: **Desktop app**
   - Click **Download JSON**
5. Rename the downloaded file to `client_secret.json` and place it in the project root.

The first upload will open a browser for consent and cache the token in `token.json`. Subsequent uploads are silent until the token expires (every 7 days in Testing mode).

---

## Usage

### Streamlit UI (recommended)

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```

Open http://localhost:8501, type a topic, pick a privacy, click **Generate + Upload**. Progress bar updates live; the finished MP4 is embedded inline along with the YouTube link.

### CLI

```powershell
# Build only, leave the MP4 on disk
python main.py "How a TLS handshake works"

# Build + upload as public (everyone can watch)
python main.py "How a TLS handshake works" --upload --privacy public

# Build + upload as unlisted (link-only)
python main.py "What is a hash function" --upload --privacy unlisted
```

Outputs end up in:
- `output/scripts/<slug>.json` — the LLM's structured script
- `output/audio/<slug>.mp3` — narration
- `output/frames/<slug>/scene_*.png` — per-scene visuals
- `output/videos/<slug>.mp4` — final vertical video

---

## Configuration

All settings live in `.env` (copy from `.env.example`):

| Variable | Default | Purpose |
|---|---|---|
| `OLLAMA_MODEL` | `llama3.2` | Local model for script generation |
| `TTS_VOICE` | `en-US-GuyNeural` | Any Edge TTS voice (run `edge-tts --list-voices`) |
| `TTS_RATE` | `+0%` | TTS speed, e.g. `+10%` for faster |
| `VIDEO_WIDTH` / `VIDEO_HEIGHT` | `1080` / `1920` | Vertical 9:16 |
| `VIDEO_FPS` | `30` | Frames per second |
| `YOUTUBE_CLIENT_SECRET` | `client_secret.json` | OAuth client JSON path |
| `YOUTUBE_TOKEN_FILE` | `token.json` | Cached OAuth token path |
| `YOUTUBE_PRIVACY` | `public` | Default visibility (`public` / `unlisted` / `private`) |

---

## Tech stack

| Layer | Tool | Why |
|---|---|---|
| Script | [Ollama](https://ollama.com/) + llama3.2 | Free, local, no API key |
| TTS | [`edge-tts`](https://pypi.org/project/edge-tts/) | Free MS neural voices, returns word boundaries |
| Visuals | [Pillow](https://pillow.readthedocs.io/) | Deterministic Python-only rendering |
| Captions | ASS subtitles + libass (via FFmpeg) | Per-word styling, burned in |
| Mux | [FFmpeg](https://ffmpeg.org/) (via `imageio-ffmpeg`) | Industry-standard, bundled binary |
| Upload | YouTube Data API v3 | Official, free (10,000 units/day = ~6 uploads) |
| UI | [Streamlit](https://streamlit.io/) | Single-file local web UI |

---

## Limitations & roadmap

- **Windows-first** — Font lookup hits `C:\Windows\Fonts`. Linux/Mac support needs swapping to bundled TTF files.
- **Low-spec RAM** — llama3.2 (3B) needs ~4 GB free RAM with `num_ctx=2048` (set automatically). On <6 GB systems, switch to `llama3.2:1b`.
- **Daily upload cap** — YouTube Data API v3 allows ~6 uploads per day on a fresh project. Apply for a quota increase if you need more.
- **OAuth re-consent every 7 days** while the app stays in Testing mode. Production verification removes this but is unnecessary for personal use.
- **Static scenes between transitions** — No motion within a scene yet. Ken Burns zoom / slide-in animations are an easy follow-on.
- **No b-roll / stock images** — All visuals are hand-rendered shapes. Could integrate Unsplash/Pexels for hook scenes.

---

## License

MIT — see `LICENSE`.

---

## Acknowledgements

Built with [Ollama](https://ollama.com/), [edge-tts](https://github.com/rany2/edge-tts), [Pillow](https://pillow.readthedocs.io/), [FFmpeg](https://ffmpeg.org/), [Streamlit](https://streamlit.io/), and the [YouTube Data API](https://developers.google.com/youtube/v3).

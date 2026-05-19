import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).parent
OUTPUT = ROOT / "output"
AUDIO_DIR = OUTPUT / "audio"
FRAMES_DIR = OUTPUT / "frames"
VIDEO_DIR = OUTPUT / "videos"
SCRIPT_DIR = OUTPUT / "scripts"
ASSETS = ROOT / "assets"

for d in (AUDIO_DIR, FRAMES_DIR, VIDEO_DIR, SCRIPT_DIR, ASSETS):
    d.mkdir(parents=True, exist_ok=True)

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")

TTS_VOICE = os.getenv("TTS_VOICE", "en-US-GuyNeural")
TTS_RATE = os.getenv("TTS_RATE", "+0%")

VIDEO_WIDTH = int(os.getenv("VIDEO_WIDTH", "1080"))
VIDEO_HEIGHT = int(os.getenv("VIDEO_HEIGHT", "1920"))
VIDEO_FPS = int(os.getenv("VIDEO_FPS", "30"))

YT_CLIENT_SECRET = os.getenv("YOUTUBE_CLIENT_SECRET", "client_secret.json")
YT_TOKEN_FILE = os.getenv("YOUTUBE_TOKEN_FILE", "token.json")
YT_PRIVACY = os.getenv("YOUTUBE_PRIVACY", "unlisted")

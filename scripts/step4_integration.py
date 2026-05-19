"""Step 4 integration: real TTS -> visuals -> assembler. Confirms captions render."""
import json
from pathlib import Path

import config
from src import tts, visuals, assembler

SCRIPT = {
    "title": "How HTTPS works",
    "full_text": "Ever wonder how HTTPS keeps your data safe? It uses encryption. Your browser and the server trade keys. Then no one in between can read your traffic.",
}

slug = "step4-integration"
audio = config.AUDIO_DIR / f"{slug}.mp3"
print("[tts]")
timings = tts.synthesize(SCRIPT["full_text"], audio)
print(f"  duration={timings['duration_s']}s words={len(timings['words'])}")

assets_dir = config.FRAMES_DIR / slug
print("[visuals]")
assets = visuals.build_assets(SCRIPT, timings, assets_dir)
print(f"  bg={assets['background'].name}  captions={assets['captions'].name}")

out = config.VIDEO_DIR / f"{slug}.mp4"
print("[assembler]")
video = assembler.assemble(assets, audio, out)
print(f"  out={video}")

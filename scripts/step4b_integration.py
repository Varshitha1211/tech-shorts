"""Multi-scene integration: real TTS -> typed scenes -> ffmpeg concat."""
import config
from src import tts, visuals, assembler

SCRIPT = {
    "title": "How HTTPS works",
    "hook": "Ever wonder how passwords stay safe online?",
    "scenes": [
        {
            "type": "definition",
            "narration": "HTTPS is the secure version of HTTP.",
            "term": "HTTPS",
            "definition": "Hypertext Transfer Protocol Secure",
        },
        {
            "type": "flow",
            "narration": "Here's how it works in three steps.",
            "steps": [
                {"label": "Request", "sublabel": "Browser asks for the site"},
                {"label": "Handshake", "sublabel": "Trade a secret key"},
                {"label": "Encrypted traffic", "sublabel": "Everything is scrambled"},
            ],
        },
        {
            "type": "compare",
            "narration": "HTTP sends data in plain text. HTTPS encrypts it.",
            "left": {"label": "HTTP", "body": "Plain text"},
            "right": {"label": "HTTPS", "body": "Encrypted"},
        },
    ],
    "cta": "Follow for more tech in 60 seconds.",
}
SCRIPT["full_text"] = " ".join(
    [SCRIPT["hook"]] + [s["narration"] for s in SCRIPT["scenes"]] + [SCRIPT["cta"]]
)

slug = "step4b-integration"
audio = config.AUDIO_DIR / f"{slug}.mp3"
print("[tts]")
timings = tts.synthesize(SCRIPT["full_text"], audio)
print(f"  duration={timings['duration_s']}s words={len(timings['words'])}")

assets_dir = config.FRAMES_DIR / slug
print("[visuals]")
assets = visuals.build_assets(SCRIPT, timings, assets_dir)
for i, s in enumerate(assets["scenes"]):
    print(f"  scene {i}: {s['png'].name}  dur={s['duration']}s")

out = config.VIDEO_DIR / f"{slug}.mp4"
print("[assembler]")
video = assembler.assemble(assets, audio, out)
print(f"  out={video}")

"""One command per topic: python main.py "topic" [--upload] [--privacy ...].

Also importable: `from main import run` returns a dict with paths + url.
"""
from __future__ import annotations
import argparse
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Callable

import config
from src import script_writer, tts, visuals, assembler, uploader


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return s[:60] or "topic"


def run(
    topic: str,
    do_upload: bool = False,
    privacy: str | None = None,
    on_progress: Callable[[str, float], None] | None = None,
) -> dict:
    """Build (and optionally upload) a Short for `topic`.

    Returns: {topic, slug, script, audio, assets_dir, video, url}.
    on_progress(stage, fraction) is called at each stage boundary; fraction in [0,1].
    """
    def step(stage: str, frac: float) -> None:
        if on_progress:
            on_progress(stage, frac)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    slug = f"{stamp}-{slugify(topic)}"

    step("Writing script", 0.05)
    script = script_writer.write_script(topic)

    audio_path = config.AUDIO_DIR / f"{slug}.mp3"
    step("Synthesizing narration", 0.25)
    timings = tts.synthesize(script["full_text"], audio_path)

    assets_dir = config.FRAMES_DIR / slug
    step("Rendering visuals", 0.55)
    assets = visuals.build_assets(script, timings, assets_dir)

    video_path = config.VIDEO_DIR / f"{slug}.mp4"
    step("Assembling video", 0.80)
    assembler.assemble(assets, audio_path, video_path)

    url: str | None = None
    if do_upload:
        step("Uploading to YouTube", 0.90)
        url = uploader.upload(
            video_path,
            title=script["title"],
            description=script.get("description", script["full_text"]),
            tags=script.get("tags", []),
            privacy=privacy,
        )

    step("Done", 1.0)
    return {
        "topic": topic,
        "slug": slug,
        "script": script,
        "audio_path": audio_path,
        "timings": timings,
        "assets": assets,
        "video_path": video_path,
        "url": url,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Topic -> YouTube Short / Reel")
    ap.add_argument("topic", help="Technical topic, e.g. 'How HTTPS works'")
    ap.add_argument("--upload", action="store_true", help="Upload to YouTube after build")
    ap.add_argument("--privacy", choices=["public", "unlisted", "private"], default=None)
    args = ap.parse_args()

    def cli_progress(stage: str, frac: float) -> None:
        print(f"[{int(frac*100):3d}%] {stage}")

    result = run(args.topic, args.upload, args.privacy, on_progress=cli_progress)
    if result["url"]:
        print(f"Uploaded: {result['url']}")
    else:
        print(f"Local file: {result['video_path']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

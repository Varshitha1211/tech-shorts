"""Edge TTS narration with word-level timings for caption sync.

synthesize(text, out_path) -> {
    "audio_path": Path,
    "duration_s": float,
    "words": [{"word": str, "start": float, "end": float}, ...],
}

Edge TTS streams audio chunks plus WordBoundary metadata. We persist the mp3
and convert the boundary offsets (in 100-ns ticks) into seconds.
"""
from __future__ import annotations
import asyncio
from pathlib import Path

import edge_tts

import config

# Edge TTS reports offsets in 100-nanosecond ticks (the SSML/Windows convention).
TICKS_PER_SECOND = 10_000_000


async def _synthesize_async(text: str, out_path: Path, voice: str, rate: str) -> dict:
    communicate = edge_tts.Communicate(text, voice=voice, rate=rate, boundary="WordBoundary")
    words: list[dict] = []
    duration_ticks = 0

    with open(out_path, "wb") as f:
        async for chunk in communicate.stream():
            kind = chunk["type"]
            if kind == "audio":
                f.write(chunk["data"])
            elif kind == "WordBoundary":
                start = chunk["offset"] / TICKS_PER_SECOND
                dur = chunk["duration"] / TICKS_PER_SECOND
                words.append({
                    "word": chunk["text"],
                    "start": round(start, 3),
                    "end": round(start + dur, 3),
                })
                duration_ticks = max(duration_ticks, chunk["offset"] + chunk["duration"])

    return {
        "audio_path": out_path,
        "duration_s": round(duration_ticks / TICKS_PER_SECOND, 3),
        "words": words,
    }


def synthesize(
    text: str,
    out_path: Path,
    voice: str | None = None,
    rate: str | None = None,
) -> dict:
    voice = voice or config.TTS_VOICE
    rate = rate or config.TTS_RATE
    out_path.parent.mkdir(parents=True, exist_ok=True)
    return asyncio.run(_synthesize_async(text, out_path, voice, rate))


if __name__ == "__main__":
    import json
    import sys

    text = " ".join(sys.argv[1:]) or "Hello world. This is a quick TTS test."
    out = config.AUDIO_DIR / "tts_test.mp3"
    result = synthesize(text, out)
    print(json.dumps({
        "audio_path": str(result["audio_path"]),
        "duration_s": result["duration_s"],
        "word_count": len(result["words"]),
        "first_words": result["words"][:5],
        "last_words": result["words"][-3:],
    }, indent=2))

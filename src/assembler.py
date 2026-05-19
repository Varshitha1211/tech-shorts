"""FFmpeg assembly: concat per-scene PNGs + narration + burned-in ASS captions."""
from __future__ import annotations
import subprocess
from pathlib import Path

from imageio_ffmpeg import get_ffmpeg_exe

import config


def _to_ffmpeg_filter_path(p: Path) -> str:
    """libass filter on Windows: forward slashes + escaped drive colon."""
    s = str(p.resolve()).replace("\\", "/")
    if len(s) > 1 and s[1] == ":":
        s = s[0] + "\\:" + s[2:]
    return s


def _write_concat_list(scenes: list[dict], list_path: Path) -> Path:
    """ffmpeg concat demuxer: file '...' / duration N. Last file must be listed twice."""
    lines = []
    for sc in scenes:
        # forward slashes are safe inside single-quotes in concat lists
        p = str(sc["png"].resolve()).replace("\\", "/")
        lines.append(f"file '{p}'\n")
        lines.append(f"duration {sc['duration']:.3f}\n")
    # repeat the final file with no duration so it doesn't get dropped
    last = str(scenes[-1]["png"].resolve()).replace("\\", "/")
    lines.append(f"file '{last}'\n")
    list_path.write_text("".join(lines), encoding="utf-8")
    return list_path


def assemble(assets: dict, audio: Path, out_path: Path) -> Path:
    ffmpeg = get_ffmpeg_exe()
    scenes = assets["scenes"]
    captions = assets["captions"]
    if not scenes:
        raise ValueError("assemble: no scenes provided")

    list_path = scenes[0]["png"].parent / "concat.txt"
    _write_concat_list(scenes, list_path)
    vf = f"ass='{_to_ffmpeg_filter_path(captions)}',fps={config.VIDEO_FPS}"

    cmd = [
        ffmpeg, "-y",
        "-f", "concat", "-safe", "0", "-i", str(list_path),
        "-i", str(audio),
        "-vf", vf,
        "-c:v", "libx264",
        "-tune", "stillimage",
        "-pix_fmt", "yuv420p",
        "-r", str(config.VIDEO_FPS),
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        str(out_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"ffmpeg failed (exit {result.returncode}):\n{result.stderr[-2000:]}"
        )
    return out_path

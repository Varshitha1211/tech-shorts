"""Multi-scene Pillow renderer.

Public:
  build_assets(script, timings, out_dir) -> {
      "scenes":   [{"png": Path, "duration": float}, ...],
      "captions": Path,
      "duration": float,
  }

Renders one PNG per scene (hook card, typed body scenes, cta card) at 1080x1920,
plus an ASS subtitle file with word-chunked captions anchored above the bottom safe zone.
"""
from __future__ import annotations
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import config

# ---------------------------------------------------------------- layout ----
W, H = config.VIDEO_WIDTH, config.VIDEO_HEIGHT
SAFE_TOP = 220        # title bar lives here
BODY_TOP = 360        # scene content starts
BODY_BOTTOM = 1500    # leaves room for caption band + brand
CAPTION_RESERVE = 320 # bottom band reserved for burned-in captions

WINDOWS_FONTS = Path("C:/Windows/Fonts")
F_TITLE_BOLD = WINDOWS_FONTS / "arialbd.ttf"
F_TITLE_BLACK = WINDOWS_FONTS / "ariblk.ttf"
F_BODY = WINDOWS_FONTS / "arial.ttf"
F_BODY_BOLD = WINDOWS_FONTS / "arialbd.ttf"

PALETTES = [
    {"top": (12, 28, 58),   "bot": (78, 24, 138), "accent": (255, 209, 102), "card": (255, 255, 255), "text": (10, 14, 30)},
    {"top": (10, 40, 60),   "bot": (20, 110, 140), "accent": (255, 170, 71), "card": (245, 252, 255), "text": (10, 30, 45)},
    {"top": (35, 12, 60),   "bot": (130, 25, 90), "accent": (255, 200, 87),  "card": (255, 250, 245), "text": (45, 12, 60)},
    {"top": (20, 20, 30),   "bot": (60, 60, 80),  "accent": (120, 220, 232), "card": (245, 247, 250), "text": (20, 22, 28)},
    {"top": (8, 50, 35),    "bot": (16, 110, 80), "accent": (255, 215, 117), "card": (250, 255, 252), "text": (8, 50, 35)},
]


def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def _gradient(palette: dict) -> Image.Image:
    top, bot = palette["top"], palette["bot"]
    img = Image.new("RGB", (W, H), top)
    px = img.load()
    for y in range(H):
        t = y / (H - 1)
        r = int(top[0] + (bot[0] - top[0]) * t)
        g = int(top[1] + (bot[1] - top[1]) * t)
        b = int(top[2] + (bot[2] - top[2]) * t)
        for x in range(W):
            px[x, y] = (r, g, b)
    # subtle vignette so center pops
    overlay = Image.new("L", (W, H), 0)
    od = ImageDraw.Draw(overlay)
    od.ellipse((-W // 2, -H // 4, W + W // 2, H + H // 4), fill=255)
    overlay = overlay.filter(ImageFilter.GaussianBlur(180))
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    img = Image.composite(img, dark, overlay)
    return img


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _draw_centered_lines(draw: ImageDraw.ImageDraw, lines: list[str], font, y_top: int, fill, line_gap: int = 14, shadow: bool = True) -> int:
    """Draws lines centered horizontally starting at y_top. Returns y after last line."""
    bbox = draw.textbbox((0, 0), "Ay", font=font)
    line_h = bbox[3] - bbox[1] + line_gap
    y = y_top
    for line in lines:
        tw = draw.textlength(line, font=font)
        x = (W - tw) // 2
        if shadow:
            draw.text((x + 3, y + 3), line, font=font, fill=(0, 0, 0))
        draw.text((x, y), line, font=font, fill=fill)
        y += line_h
    return y


def _rounded_rect(img: Image.Image, box: tuple[int, int, int, int], radius: int, fill, outline=None, width: int = 0) -> None:
    ImageDraw.Draw(img).rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def _draw_brand(draw: ImageDraw.ImageDraw, palette: dict) -> None:
    font = _font(F_BODY, 38)
    text = "follow for more  •  tech in 60s"
    tw = draw.textlength(text, font=font)
    draw.text(((W - tw) // 2, H - 88), text, font=font, fill=(220, 220, 220))


def _draw_video_title(draw: ImageDraw.ImageDraw, title: str, palette: dict) -> None:
    """Small persistent title at the top of every scene."""
    font = _font(F_TITLE_BOLD, 56)
    lines = _wrap(draw, title.upper(), font, W - 160)
    # cap to 2 lines
    lines = lines[:2]
    y = 90
    for line in lines:
        tw = draw.textlength(line, font=font)
        x = (W - tw) // 2
        draw.text((x + 2, y + 2), line, font=font, fill=(0, 0, 0))
        draw.text((x, y), line, font=font, fill=palette["accent"])
        y += 70


# ---------------------------------------------------------------- scene renderers ----

def _render_hook(img: Image.Image, palette: dict, title: str, hook: str) -> None:
    draw = ImageDraw.Draw(img)
    _draw_video_title(draw, title, palette)
    # big hook in the center
    font = _font(F_TITLE_BLACK, 110)
    lines = _wrap(draw, hook, font, W - 140)
    # vertically center within the body region
    total_h = len(lines) * 130
    y = (BODY_TOP + BODY_BOTTOM - CAPTION_RESERVE) // 2 - total_h // 2
    _draw_centered_lines(draw, lines, font, y, fill=(255, 255, 255), line_gap=24)
    _draw_brand(draw, palette)


def _render_cta(img: Image.Image, palette: dict, title: str, cta: str) -> None:
    draw = ImageDraw.Draw(img)
    _draw_video_title(draw, title, palette)
    font = _font(F_TITLE_BLACK, 96)
    lines = _wrap(draw, cta, font, W - 140)
    total_h = len(lines) * 115
    y = (BODY_TOP + BODY_BOTTOM - CAPTION_RESERVE) // 2 - total_h // 2
    _draw_centered_lines(draw, lines, font, y, fill=palette["accent"], line_gap=22)
    _draw_brand(draw, palette)


def _render_definition(img: Image.Image, palette: dict, title: str, term: str, definition: str) -> None:
    draw = ImageDraw.Draw(img)
    _draw_video_title(draw, title, palette)
    card_x0, card_x1 = 80, W - 80
    card_y0, card_y1 = BODY_TOP + 120, BODY_BOTTOM - CAPTION_RESERVE
    _rounded_rect(img, (card_x0, card_y0, card_x1, card_y1), 48, fill=palette["card"])
    # accent stripe
    _rounded_rect(img, (card_x0, card_y0, card_x0 + 18, card_y1), 12, fill=palette["accent"])
    label_font = _font(F_BODY_BOLD, 44)
    term_font = _font(F_TITLE_BLACK, 130)
    def_font = _font(F_BODY, 60)
    draw.text((card_x0 + 70, card_y0 + 60), "DEFINITION", font=label_font, fill=(120, 120, 130))
    term_lines = _wrap(draw, term, term_font, card_x1 - card_x0 - 140)[:2]
    y = card_y0 + 130
    for line in term_lines:
        draw.text((card_x0 + 70, y), line, font=term_font, fill=palette["text"])
        y += 140
    def_lines = _wrap(draw, definition, def_font, card_x1 - card_x0 - 140)[:4]
    y += 20
    for line in def_lines:
        draw.text((card_x0 + 70, y), line, font=def_font, fill=(60, 60, 70))
        y += 76
    _draw_brand(draw, palette)


def _render_concept(img: Image.Image, palette: dict, title: str, label: str, sublabel: str) -> None:
    draw = ImageDraw.Draw(img)
    _draw_video_title(draw, title, palette)
    # big monogram circle
    cx, cy, r = W // 2, BODY_TOP + 280, 220
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=palette["accent"])
    mono_font = _font(F_TITLE_BLACK, 280)
    mono = (label.strip()[:1] or "?").upper()
    mw = draw.textlength(mono, font=mono_font)
    bbox = draw.textbbox((0, 0), mono, font=mono_font)
    mh = bbox[3] - bbox[1]
    draw.text((cx - mw // 2, cy - mh // 2 - 30), mono, font=mono_font, fill=palette["text"])
    # label + sublabel
    label_font = _font(F_TITLE_BLACK, 100)
    sub_font = _font(F_BODY, 56)
    y = cy + r + 70
    for line in _wrap(draw, label.upper(), label_font, W - 140)[:2]:
        tw = draw.textlength(line, font=label_font)
        draw.text(((W - tw) // 2 + 2, y + 2), line, font=label_font, fill=(0, 0, 0))
        draw.text(((W - tw) // 2, y), line, font=label_font, fill=(255, 255, 255))
        y += 112
    if sublabel:
        y += 10
        for line in _wrap(draw, sublabel, sub_font, W - 200)[:3]:
            tw = draw.textlength(line, font=sub_font)
            draw.text(((W - tw) // 2, y), line, font=sub_font, fill=(230, 230, 230))
            y += 70
    _draw_brand(draw, palette)


def _render_flow(img: Image.Image, palette: dict, title: str, steps: list[dict]) -> None:
    draw = ImageDraw.Draw(img)
    _draw_video_title(draw, title, palette)
    n = min(len(steps), 5)
    avail_top = BODY_TOP + 40
    avail_bot = BODY_BOTTOM - CAPTION_RESERVE
    gap = 32
    box_h = (avail_bot - avail_top - gap * (n - 1)) // n
    box_h = min(box_h, 280)
    arrow_h = gap
    total_h = n * box_h + (n - 1) * gap
    y = avail_top + ((avail_bot - avail_top) - total_h) // 2
    margin_x = 100
    num_font = _font(F_TITLE_BLACK, 96)
    label_font = _font(F_TITLE_BLACK, 56)
    sub_font = _font(F_BODY, 40)
    for i, st in enumerate(steps[:n]):
        x0, x1 = margin_x, W - margin_x
        _rounded_rect(img, (x0, y, x1, y + box_h), 36, fill=palette["card"])
        _rounded_rect(img, (x0, y, x0 + 130, y + box_h), 24, fill=palette["accent"])
        # number
        num = str(i + 1)
        nw = draw.textlength(num, font=num_font)
        nbbox = draw.textbbox((0, 0), num, font=num_font)
        nh = nbbox[3] - nbbox[1]
        draw.text((x0 + 65 - nw // 2, y + box_h // 2 - nh // 2 - 14), num, font=num_font, fill=palette["text"])
        # label
        label_lines = _wrap(draw, st["label"], label_font, x1 - x0 - 200)[:2]
        sub_lines = _wrap(draw, st.get("sublabel", ""), sub_font, x1 - x0 - 200)[:2]
        text_total_h = len(label_lines) * 64 + (len(sub_lines) * 48 if sub_lines else 0)
        ty = y + (box_h - text_total_h) // 2
        for ln in label_lines:
            draw.text((x0 + 170, ty), ln, font=label_font, fill=palette["text"])
            ty += 64
        for ln in sub_lines:
            draw.text((x0 + 170, ty), ln, font=sub_font, fill=(80, 80, 95))
            ty += 48
        # arrow to next
        if i < n - 1:
            ax = W // 2
            ay = y + box_h + 6
            draw.polygon([(ax - 22, ay), (ax + 22, ay), (ax, ay + arrow_h - 12)], fill=palette["accent"])
        y += box_h + gap
    _draw_brand(draw, palette)


def _render_compare(img: Image.Image, palette: dict, title: str, left: dict, right: dict) -> None:
    draw = ImageDraw.Draw(img)
    _draw_video_title(draw, title, palette)
    avail_top = BODY_TOP + 60
    avail_bot = BODY_BOTTOM - CAPTION_RESERVE
    gap_x = 40
    col_w = (W - 160 - gap_x) // 2
    col_h = avail_bot - avail_top
    x_left = 80
    x_right = 80 + col_w + gap_x
    _rounded_rect(img, (x_left, avail_top, x_left + col_w, avail_top + col_h), 40, fill=palette["card"])
    _rounded_rect(img, (x_right, avail_top, x_right + col_w, avail_top + col_h), 40, fill=palette["card"])
    # left header strip
    _rounded_rect(img, (x_left, avail_top, x_left + col_w, avail_top + 140), 40, fill=palette["accent"])
    _rounded_rect(img, (x_left, avail_top + 100, x_left + col_w, avail_top + 145), 0, fill=palette["accent"])
    # right header strip — slightly different shade for contrast
    right_accent = tuple(min(255, c + 30) for c in palette["bot"])
    _rounded_rect(img, (x_right, avail_top, x_right + col_w, avail_top + 140), 40, fill=right_accent)
    _rounded_rect(img, (x_right, avail_top + 100, x_right + col_w, avail_top + 145), 0, fill=right_accent)

    label_font = _font(F_TITLE_BLACK, 72)
    body_font = _font(F_BODY_BOLD, 56)
    for col_x, side in ((x_left, left), (x_right, right)):
        lbl = side.get("label", "")
        lw = draw.textlength(lbl, font=label_font)
        bbox = draw.textbbox((0, 0), lbl, font=label_font)
        lh = bbox[3] - bbox[1]
        draw.text((col_x + (col_w - lw) // 2, avail_top + 70 - lh // 2 - 8), lbl, font=label_font, fill=(20, 20, 30))
        body_lines = _wrap(draw, side.get("body", ""), body_font, col_w - 60)[:6]
        ty = avail_top + 200
        for ln in body_lines:
            bw = draw.textlength(ln, font=body_font)
            draw.text((col_x + (col_w - bw) // 2, ty), ln, font=body_font, fill=palette["text"])
            ty += 76
    # vs in middle
    vs_font = _font(F_TITLE_BLACK, 80)
    vs = "vs"
    vw = draw.textlength(vs, font=vs_font)
    vy = avail_top + col_h // 2 - 50
    cx_mid = x_left + col_w + gap_x // 2
    draw.ellipse((cx_mid - 70, vy, cx_mid + 70, vy + 140), fill=palette["accent"])
    bbox = draw.textbbox((0, 0), vs, font=vs_font)
    vh = bbox[3] - bbox[1]
    draw.text((cx_mid - vw // 2, vy + 70 - vh // 2 - 14), vs, font=vs_font, fill=palette["text"])
    _draw_brand(draw, palette)


# ---------------------------------------------------------------- timing ----

def _assign_scene_timings(narrations: list[str], words: list[dict], audio_duration: float) -> list[tuple[float, float]]:
    """Map each narration to (start_s, end_s) so scenes are back-to-back with no gaps.

    Each scene's end equals the next scene's start, so the entire audio timeline
    is covered. The first scene starts at t=0 and the last ends at audio_duration.
    """
    if not narrations or not words:
        return [(0.0, audio_duration)] * max(1, len(narrations))
    counts = [max(1, len(n.split())) for n in narrations]
    total = sum(counts)
    scale = len(words) / total
    # cumulative scaled start indices for each scene (length = n+1, last is len(words))
    start_idx = [0]
    for c in counts:
        start_idx.append(int(round(start_idx[-1] + c * scale)))
    start_idx[-1] = len(words)  # ensure full coverage
    start_idx = [min(max(0, i), len(words)) for i in start_idx]
    out: list[tuple[float, float]] = []
    for i in range(len(narrations)):
        si = start_idx[i]
        ni = start_idx[i + 1]
        start_t = words[si]["start"] if i > 0 and si < len(words) else 0.0
        if ni < len(words):
            end_t = words[ni]["start"]  # exactly where next scene begins
        else:
            end_t = audio_duration
        if end_t <= start_t:
            end_t = start_t + 0.5
        out.append((start_t, end_t))
    return out


# ---------------------------------------------------------------- captions ----

def _sec_to_ass(t: float) -> str:
    if t < 0:
        t = 0
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    cs = int(round((t - int(t)) * 100))
    if cs == 100:
        cs = 0
        s += 1
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _chunk_words(words: list[dict], group: int = 3) -> list[dict]:
    phrases = []
    for i in range(0, len(words), group):
        bucket = words[i : i + group]
        if not bucket:
            continue
        phrases.append({
            "text": " ".join(w["word"] for w in bucket),
            "start": bucket[0]["start"],
            "end": bucket[-1]["end"],
        })
    for a, b in zip(phrases, phrases[1:]):
        if a["end"] > b["start"]:
            a["end"] = b["start"]
    return phrases


ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Arial Black,84,&H00FFFFFF,&H000000FF,&H00000000,&H78000000,1,0,0,0,100,100,0,0,1,6,0,2,80,80,200,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _render_captions(words: list[dict], out_path: Path, group: int = 3) -> Path:
    phrases = _chunk_words(words, group=group)
    lines = [ASS_HEADER.format(w=W, h=H)]
    for p in phrases:
        text = p["text"].replace("\n", " ").replace(",", "\\,")
        lines.append(
            f"Dialogue: 0,{_sec_to_ass(p['start'])},{_sec_to_ass(p['end'])},Caption,,0,0,0,,{text}\n"
        )
    out_path.write_text("".join(lines), encoding="utf-8")
    return out_path


# ---------------------------------------------------------------- top-level ----

def build_assets(script: dict, timings: dict, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    palette = random.choice(PALETTES)
    title = script["title"]

    # Order: hook_card, *body_scenes, cta_card.
    sequence: list[dict] = []
    sequence.append({"_kind": "hook", "narration": script["hook"]})
    sequence.extend({**s, "_kind": "body"} for s in script["scenes"])
    sequence.append({"_kind": "cta", "narration": script["cta"]})

    # Per-scene durations from word timings.
    narrations = [s["narration"] for s in sequence]
    ranges = _assign_scene_timings(narrations, timings["words"], timings["duration_s"])

    scene_assets: list[dict] = []
    for i, scene in enumerate(sequence):
        img = _gradient(palette)
        kind = scene["_kind"]
        if kind == "hook":
            _render_hook(img, palette, title, scene["narration"])
        elif kind == "cta":
            _render_cta(img, palette, title, scene["narration"])
        else:
            t = scene["type"]
            if t == "definition":
                _render_definition(img, palette, title, scene["term"], scene["definition"])
            elif t == "concept":
                _render_concept(img, palette, title, scene["label"], scene.get("sublabel", ""))
            elif t == "flow":
                _render_flow(img, palette, title, scene["steps"])
            elif t == "compare":
                _render_compare(img, palette, title, scene["left"], scene["right"])
            else:
                _render_hook(img, palette, title, scene["narration"])  # fallback
        png = out_dir / f"scene_{i:02d}.png"
        img.save(png, "PNG")
        start, end = ranges[i]
        scene_assets.append({"png": png, "duration": max(0.5, round(end - start, 3))})

    # Sanity: scene timing already covers full audio (last range ends at duration_s).

    captions = _render_captions(timings["words"], out_dir / "captions.ass")
    return {
        "scenes": scene_assets,
        "captions": captions,
        "duration": timings["duration_s"],
        "palette": palette,
    }


if __name__ == "__main__":
    # Render a sample using a hand-built script + fake timings.
    import json
    sample = {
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
                "narration": "HTTP is plain text. HTTPS is encrypted.",
                "left": {"label": "HTTP", "body": "Plain text. Anyone can read it."},
                "right": {"label": "HTTPS", "body": "Encrypted. Only you and the server."},
            },
        ],
        "cta": "Follow for more tech in 60 seconds.",
    }
    # fake word timings
    text = " ".join([sample["hook"]] + [s["narration"] for s in sample["scenes"]] + [sample["cta"]])
    words = []
    t = 0.0
    for w in text.split():
        words.append({"word": w, "start": round(t, 2), "end": round(t + 0.35, 2)})
        t += 0.4
    timings = {"duration_s": round(t, 2), "words": words}
    out = config.FRAMES_DIR / "visuals_v2_test"
    a = build_assets(sample, timings, out)
    print(json.dumps({
        "captions": str(a["captions"]),
        "duration": a["duration"],
        "scenes": [{"png": str(s["png"]), "duration": s["duration"]} for s in a["scenes"]],
    }, indent=2))

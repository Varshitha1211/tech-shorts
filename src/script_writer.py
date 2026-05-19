"""Generate a short-form, scene-aware script from a technical topic via local Ollama.

Output dict:
  title       — YouTube title (<=70 chars)
  hook        — single attention-grabbing sentence
  scenes      — list of typed scenes (see SCENE TYPES below)
  cta         — closing line
  full_text   — concatenated narration (hook + scenes + cta) for TTS
  description — YouTube description
  tags        — list of search tags

SCENE TYPES (each scene has `type` and `narration`, plus type-specific fields):
  definition : { term, definition }
  concept    : { label, sublabel, icon }            # icon is a single char glyph
  flow       : { steps: [{label, sublabel}, ...] }  # 3-5 sequential steps
  compare    : { left:{label,body}, right:{label,body} }
"""
from __future__ import annotations
import json
import re
import time

import ollama

import config

SYSTEM_PROMPT = """You write structured short-form video scripts (YouTube Shorts) for a layman audience.
Rules:
- Total spoken narration must be 90 to 120 words.
- Open with a 1-sentence hook (<12 words) that creates curiosity.
- Then 3 or 4 scenes that build understanding. Pick the right scene type for each idea:
    * "definition" for a precise term + plain-English definition (use ONCE if a key term needs defining).
    * "concept" for one key idea with a short label and sublabel.
    * "flow" for an ordered process of 3-5 steps. Use this for "how X works".
    * "compare" for before/after or X-vs-Y contrasts.
- Each scene has narration (1-2 sentences a narrator reads while that scene is on screen).
- Close with a 1-sentence CTA.
- Use simple, concrete language. Define jargon the moment you introduce it. No emojis. No markdown.
- Return ONLY valid JSON matching the schema."""

USER_TEMPLATE = """Topic: {topic}

Return JSON with this exact shape (omit fields not used by a scene's type):
{{
  "title": "string, <=70 chars",
  "hook": "string, one sentence, <12 words",
  "scenes": [
    {{
      "type": "definition",
      "narration": "1-2 sentences narrated during this scene",
      "term": "string",
      "definition": "plain English, <=12 words"
    }},
    {{
      "type": "concept",
      "narration": "1-2 sentences",
      "label": "2-4 words",
      "sublabel": "<=8 words"
    }},
    {{
      "type": "flow",
      "narration": "1-2 sentences explaining the steps in order",
      "steps": [
        {{"label": "2-3 word step name", "sublabel": "<=8 words"}},
        {{"label": "...", "sublabel": "..."}},
        {{"label": "...", "sublabel": "..."}}
      ]
    }},
    {{
      "type": "compare",
      "narration": "1-2 sentences",
      "left":  {{"label": "name", "body": "<=10 words"}},
      "right": {{"label": "name", "body": "<=10 words"}}
    }}
  ],
  "cta": "string, one sentence",
  "description": "2-3 sentences for the YouTube description",
  "tags": ["lowercase", "no", "hashes", "5-8 items"]
}}

You must include at least ONE "flow" scene if the topic is about how something works.
Pick 3 or 4 scenes total. Each scene type can appear 0+ times. Use the structure that best fits the topic."""

VALID_TYPES = {"definition", "concept", "flow", "compare"}


def _parse_json(raw: str) -> dict:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE)
    return json.loads(raw)


def _normalize_scene(s: dict) -> dict | None:
    """Drop or fix scenes the LLM mis-shaped. Returns None if unsalvageable."""
    if not isinstance(s, dict):
        return None
    t = s.get("type")
    narr = (s.get("narration") or "").strip()
    if t not in VALID_TYPES or not narr:
        return None
    out = {"type": t, "narration": narr}
    if t == "definition":
        if not s.get("term") or not s.get("definition"):
            return None
        out["term"] = str(s["term"]).strip()
        out["definition"] = str(s["definition"]).strip()
    elif t == "concept":
        if not s.get("label"):
            return None
        out["label"] = str(s["label"]).strip()
        out["sublabel"] = str(s.get("sublabel", "")).strip()
    elif t == "flow":
        steps = s.get("steps") or []
        if not isinstance(steps, list) or len(steps) < 2:
            return None
        out["steps"] = []
        for st in steps[:5]:
            if not isinstance(st, dict) or not st.get("label"):
                continue
            out["steps"].append({
                "label": str(st["label"]).strip(),
                "sublabel": str(st.get("sublabel", "")).strip(),
            })
        if len(out["steps"]) < 2:
            return None
    elif t == "compare":
        L, R = s.get("left"), s.get("right")
        if not isinstance(L, dict) or not isinstance(R, dict):
            return None
        if not L.get("label") or not R.get("label"):
            return None
        out["left"] = {"label": str(L["label"]).strip(), "body": str(L.get("body", "")).strip()}
        out["right"] = {"label": str(R["label"]).strip(), "body": str(R.get("body", "")).strip()}
    return out


def _build_full_text(hook: str, scenes: list[dict], cta: str) -> str:
    parts = [hook] + [sc["narration"] for sc in scenes] + [cta]
    return " ".join(p.strip() for p in parts if p and p.strip())


def write_script(topic: str, model: str | None = None, retries: int = 2) -> dict:
    model = model or config.OLLAMA_MODEL
    last_err: Exception | None = None

    for attempt in range(retries + 1):
        t0 = time.time()
        resp = ollama.chat(
            model=model,
            format="json",
            options={"temperature": 0.7, "num_ctx": 2048, "num_predict": 900},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": USER_TEMPLATE.format(topic=topic)},
            ],
        )
        raw = resp["message"]["content"]
        try:
            data = _parse_json(raw)
            for key in ("title", "hook", "scenes", "cta"):
                if key not in data:
                    raise ValueError(f"missing field: {key}")
            raw_scenes = data["scenes"] if isinstance(data["scenes"], list) else []
            scenes = [s for s in (_normalize_scene(x) for x in raw_scenes) if s]
            if len(scenes) < 2:
                raise ValueError(f"need >=2 valid scenes, got {len(scenes)}")
            data["scenes"] = scenes
            data["title"] = str(data["title"])[:70]
            data["hook"] = str(data["hook"]).strip()
            data["cta"] = str(data["cta"]).strip()
            data["full_text"] = _build_full_text(data["hook"], scenes, data["cta"])
            data.setdefault("description", data["full_text"])
            tags = data.get("tags") or []
            if not isinstance(tags, list):
                tags = []
            data["tags"] = [str(t).lstrip("#").strip().lower() for t in tags if t][:8]
            data["topic"] = topic
            data["model"] = model
            data["latency_s"] = round(time.time() - t0, 2)
            return data
        except (json.JSONDecodeError, ValueError) as e:
            last_err = e
            if attempt == retries:
                raise RuntimeError(
                    f"Ollama returned invalid script JSON after {retries+1} tries: {e}\nRaw: {raw[:600]}"
                ) from e
    raise RuntimeError(f"unreachable: {last_err}")


if __name__ == "__main__":
    import sys
    topic = " ".join(sys.argv[1:]) or "How HTTPS works"
    s = write_script(topic)
    print(json.dumps(s, indent=2))
    out = config.SCRIPT_DIR / f"{re.sub(r'[^a-z0-9]+', '-', topic.lower()).strip('-')[:50]}.json"
    out.write_text(json.dumps(s, indent=2), encoding="utf-8")
    print(f"\nSaved -> {out}")

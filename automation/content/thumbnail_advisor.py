"""
Generates thumbnail concepts and text overlay suggestions.
Creates simple text-based thumbnail mockups using Pillow.
"""
import json
import sys
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import ANTHROPIC_API_KEY, THUMBNAILS_DIR
import anthropic

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

THUMBNAIL_PROMPT = """You are a YouTube thumbnail designer for a finance channel.
Design 3 thumbnail concepts for this video.

Title: {title}
Target Emotion: {emotion}
Thumbnail Text Idea: {thumbnail_text}

Finance thumbnail best practices:
- Bold, high-contrast text (white/yellow on dark, or dark on bright)
- 3 elements max: background image + big number/stat + emotion word
- Faces perform well but this is faceless — use money visuals, charts, or bold typography
- Color psychology: green (money/growth), red (urgency/loss), gold (wealth)

Return ONLY valid JSON array of 3 concepts:
[
  {{
    "concept_name": "Concept A — [style name]",
    "background": "<describe the background image/scene>",
    "main_text": "<large, bold text — 1-4 words max>",
    "sub_text": "<smaller supporting text — optional>",
    "color_scheme": "<primary, secondary, accent colors>",
    "pexels_search_query": "<search query to find this background on Pexels>",
    "emotion_conveyed": "<what emotion this triggers in the viewer>",
    "font_style": "bold | condensed | serif | handwritten",
    "layout": "left-text | right-text | centered | split"
  }}
]"""

# Color palettes for programmatic thumbnail generation
PALETTES = {
    "wealth": {"bg": "#1a1a2e", "primary": "#FFD700", "secondary": "#FFFFFF", "accent": "#00D4AA"},
    "urgency": {"bg": "#C0392B", "primary": "#FFFFFF", "secondary": "#FFD700", "accent": "#FF6B6B"},
    "growth": {"bg": "#0D4F3C", "primary": "#00FF88", "secondary": "#FFFFFF", "accent": "#FFD700"},
    "trust": {"bg": "#1B4F72", "primary": "#FFFFFF", "secondary": "#85C1E9", "accent": "#FFD700"},
}


def generate_thumbnail_concepts(topic: dict) -> list[dict]:
    prompt = THUMBNAIL_PROMPT.format(
        title=topic["title"],
        emotion=topic.get("target_emotion", "curiosity"),
        thumbnail_text=topic.get("thumbnail_text", ""),
    )

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = message.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())


def create_thumbnail_mockup(concept: dict, output_path: Path, video_title: str = "") -> Path:
    """Generate a basic thumbnail mockup image using Pillow."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        import re

        W, H = 1280, 720
        palette_key = "wealth"
        emotion = concept.get("emotion_conveyed", "").lower()
        if "urgent" in emotion or "fear" in emotion:
            palette_key = "urgency"
        elif "growth" in emotion or "success" in emotion:
            palette_key = "growth"
        elif "trust" in emotion or "safe" in emotion:
            palette_key = "trust"
        palette = PALETTES[palette_key]

        img = Image.new("RGB", (W, H), palette["bg"])
        draw = ImageDraw.Draw(img)

        # Gradient overlay (simple)
        for y in range(H):
            alpha = int(40 * (y / H))
            draw.line([(0, y), (W, y)], fill=tuple(
                max(0, c - alpha) for c in _hex_to_rgb(palette["bg"])
            ))

        # Main text
        main_text = concept.get("main_text", "").upper()
        sub_text = concept.get("sub_text", "")

        try:
            main_font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", 120)
            sub_font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", 48)
        except Exception:
            main_font = ImageFont.load_default()
            sub_font = ImageFont.load_default()

        # Shadow + main text
        _draw_text_with_shadow(draw, main_text, main_font, W // 2, H // 2 - 60,
                               palette["primary"], (0, 0, 0))
        if sub_text:
            _draw_text_with_shadow(draw, sub_text, sub_font, W // 2, H // 2 + 80,
                                   palette["secondary"], (0, 0, 0))

        # Channel watermark
        try:
            wm_font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", 28)
        except Exception:
            wm_font = ImageFont.load_default()
        draw.text((20, H - 45), "FINANCE FLOW", font=wm_font, fill=palette["accent"])

        output_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(output_path), "JPEG", quality=95)
        return output_path

    except ImportError:
        output_path.write_text(f"Thumbnail concept: {json.dumps(concept, indent=2)}")
        return output_path


def _hex_to_rgb(hex_color: str) -> tuple:
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def _draw_text_with_shadow(draw, text, font, x, y, color, shadow_color, offset=4):
    try:
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw.text((x - tw // 2 + offset, y - th // 2 + offset), text, font=font, fill=shadow_color)
        draw.text((x - tw // 2, y - th // 2), text, font=font, fill=color)
    except Exception:
        draw.text((x, y), text, font=font, fill=color)


if __name__ == "__main__":
    sample_topic = {
        "title": "7 Passive Income Streams You Can Start With $100",
        "target_emotion": "greed",
        "thumbnail_text": "$100 → $10K",
    }
    concepts = generate_thumbnail_concepts(sample_topic)
    print(json.dumps(concepts, indent=2))

    out = THUMBNAILS_DIR / "test_thumbnail.jpg"
    create_thumbnail_mockup(concepts[0], out, sample_topic["title"])
    print(f"Mockup saved to: {out}")

"""
Writes full YouTube video scripts optimized for retention and watch time.
Structure: Hook → Context → Value Body (3-5 points) → CTA
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import ANTHROPIC_API_KEY, AFFILIATES, AFFILIATE_TRIGGERS
import anthropic

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

SCRIPT_PROMPT = """You are a professional YouTube scriptwriter for a faceless finance channel.
Write a complete, word-for-word video script for the following topic.

Video Title: {title}
Hook: {hook}
Target Emotion: {target_emotion}
Affiliate to naturally include: {affiliate}
Target Duration: 9-11 minutes (approximately 1,350-1,650 words at average speaking pace)

SCRIPT STRUCTURE (follow exactly):

## [HOOK — 0:00-0:20]
Open with a shocking stat, bold claim, or relatable pain point.
Must make the viewer say "wait, I need to watch this."
No intro music mention, no "welcome back" — straight into the hook.

## [PROBLEM/CONTEXT — 0:20-1:30]
Establish why this topic matters RIGHT NOW.
Use specific numbers, current trends, or common mistakes.

## [MAIN VALUE — 1:30-8:00]
Deliver 4-5 actionable points. Each point:
- Has a clear subheading (read aloud)
- Includes a specific example or case study
- Has a B-roll direction cue in [brackets]
- Flows naturally into the next point

## [AFFILIATE MENTION — 7:00-7:30]
Naturally weave in the affiliate in context. Make it feel like a genuine recommendation.
Include: what it is, why it's relevant, the special offer/link (say "link in description").

## [CTA + OUTRO — 8:00-8:30]
- Tease the next video (cliffhanger)
- Ask viewers to subscribe with a specific reason why
- Direct them to a related video

FORMAT RULES:
- Write exactly what the voiceover should say (no stage directions except B-roll in brackets)
- Conversational, not formal — use contractions, rhetorical questions
- Short sentences. Mix in 1-2 word punches. Like this.
- Never say "in this video" or "today I'm going to" — show, don't tell
- Include [B-ROLL: description] cues at least every 45 seconds

Return as JSON:
{{
  "title": "{title}",
  "word_count": <integer>,
  "estimated_duration_mins": <float>,
  "sections": {{
    "hook": "<text>",
    "context": "<text>",
    "main_body": "<text>",
    "affiliate_mention": "<text>",
    "outro": "<text>"
  }},
  "full_script": "<complete script as one string with section markers>",
  "broll_cues": ["<list of all B-roll suggestions>"],
  "key_stats": ["<notable stats mentioned for fact-checking>"]
}}"""


def _detect_affiliate(title: str, hook: str) -> str:
    text = (title + " " + hook).lower()
    for affiliate, triggers in AFFILIATE_TRIGGERS.items():
        if any(t.lower() in text for t in triggers):
            if AFFILIATES.get(affiliate):
                return affiliate
    return "none"


def write_script(topic: dict) -> dict:
    affiliate = topic.get("affiliate_fit") or _detect_affiliate(
        topic.get("title", ""), topic.get("hook", "")
    )

    prompt = SCRIPT_PROMPT.format(
        title=topic["title"],
        hook=topic.get("hook", ""),
        target_emotion=topic.get("target_emotion", "curiosity"),
        affiliate=affiliate,
    )

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=6000,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = message.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]

    script_data = json.loads(raw.strip())
    script_data["affiliate"] = affiliate
    script_data["affiliate_url"] = AFFILIATES.get(affiliate, "")
    return script_data


def save_script(script_data: dict, output_dir: Path) -> Path:
    safe_title = "".join(c if c.isalnum() or c in " -_" else "_" for c in script_data["title"])
    safe_title = safe_title[:60].strip()
    path = output_dir / f"{safe_title}.json"
    path.write_text(json.dumps(script_data, indent=2))
    return path


if __name__ == "__main__":
    sample_topic = {
        "title": "7 Passive Income Streams You Can Start With $100",
        "hook": "What if I told you that you could start earning passive income this week with just $100?",
        "target_emotion": "greed",
        "affiliate_fit": "robinhood",
    }
    script = write_script(sample_topic)
    print(f"Script written: {script['word_count']} words, ~{script['estimated_duration_mins']} mins")
    print(script["full_script"][:500] + "...")

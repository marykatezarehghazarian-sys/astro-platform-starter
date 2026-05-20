"""
Generates trending finance video topics using the Anthropic API.
Combines keyword research, competitor analysis, and audience intent.
"""
import json
import random
from datetime import datetime
import anthropic
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import ANTHROPIC_API_KEY, FINANCE_KEYWORDS


client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

TOPIC_PROMPT = """You are an expert YouTube strategist specializing in personal finance content.
Generate {count} high-potential YouTube video topic ideas for a faceless finance channel targeting 18-35 year olds.

Focus areas: {keywords}
Current date context: {date}

Requirements for each topic:
- High search volume potential
- Strong emotional hook (curiosity, fear of missing out, aspiration)
- Specific and actionable — not generic
- Works well as a short 8-12 minute video
- Affiliate opportunity (note which affiliate fits)

Return ONLY valid JSON array. Each item must have:
{{
  "title": "Exact YouTube video title (under 70 chars, clickbait-optimized)",
  "hook": "Opening 15-second hook sentence",
  "angle": "Unique angle that differentiates this from other finance videos",
  "search_intent": "informational | transactional | navigational",
  "estimated_monthly_searches": "low | medium | high | viral",
  "affiliate_fit": "robinhood | nordvpn | skillshare | coinbase | none",
  "thumbnail_text": "3-5 word bold thumbnail text",
  "target_emotion": "fear | greed | curiosity | inspiration | urgency"
}}"""


def generate_topics(count: int = 10, keywords: list[str] | None = None) -> list[dict]:
    kw = keywords or random.sample(FINANCE_KEYWORDS, min(5, len(FINANCE_KEYWORDS)))
    prompt = TOPIC_PROMPT.format(
        count=count,
        keywords=", ".join(kw),
        date=datetime.now().strftime("%B %Y"),
    )

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = message.content[0].text.strip()
    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())


def generate_weekly_calendar(videos_per_week: int = 5) -> list[dict]:
    """Generate a full week of video topics with posting schedule."""
    topics = generate_topics(count=videos_per_week)
    posting_days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    schedule = []
    for i, topic in enumerate(topics[:videos_per_week]):
        topic["posting_day"] = posting_days[i % len(posting_days)]
        topic["posting_time"] = "09:00 UTC" if i % 2 == 0 else "15:00 UTC"
        schedule.append(topic)
    return schedule


if __name__ == "__main__":
    import json
    topics = generate_topics(5)
    print(json.dumps(topics, indent=2))

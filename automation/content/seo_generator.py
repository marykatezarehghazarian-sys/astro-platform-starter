"""
Generates SEO-optimized titles, descriptions, tags, and metadata for YouTube.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import ANTHROPIC_API_KEY, AFFILIATES, CHANNEL_NAME
import anthropic

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

SEO_PROMPT = """You are a YouTube SEO expert specializing in finance content.
Generate complete SEO metadata for this video.

Title: {title}
Script summary: {script_summary}
Affiliate: {affiliate}
Affiliate URL: {affiliate_url}
Channel name: {channel_name}

Return ONLY valid JSON:
{{
  "titles": [
    "<primary title — best CTR, under 70 chars>",
    "<A/B test variant — different angle, under 70 chars>",
    "<keyword-heavy variant — under 70 chars>"
  ],
  "description": "<full YouTube description, 250-400 words>\\n\\n⏰ TIMESTAMPS\\n0:00 - Intro\\n<add realistic timestamps>\\n\\n🔗 LINKS MENTIONED\\n<affiliate links section>\\n\\n📌 RELATED VIDEOS\\n<placeholder>\\n\\n#finance #personalfinance #money",
  "tags": [
    "<30 tags total — mix of broad, niche, and long-tail keywords>"
  ],
  "hashtags": ["#finance", "#personalfinance", "#money", "<5 more relevant>"],
  "category": "Education",
  "end_screen_suggestion": "<what to show on end screen>",
  "pinned_comment": "<first pinned comment to boost engagement — ask a question or share key stat>",
  "community_post": "<YouTube community post text to promote this video>",
  "chapters": [
    {{"time": "0:00", "title": "Introduction"}},
    {{"time": "0:20", "title": "<chapter title>"}},
    {{"time": "1:30", "title": "<chapter title>"}},
    {{"time": "<time>", "title": "<chapter title>"}},
    {{"time": "<time>", "title": "<chapter title>"}},
    {{"time": "<time>", "title": "Conclusion"}}
  ]
}}"""

AFFILIATE_BLOCK_TEMPLATE = """
━━━━━━━━━━━━━━━━━━━━
💰 TOOLS & RESOURCES
━━━━━━━━━━━━━━━━━━━━
{affiliate_lines}

━━━━━━━━━━━━━━━━━━━━
📬 Subscribe for weekly money tips: https://youtube.com/@{channel}
━━━━━━━━━━━━━━━━━━━━

*Some links above are affiliate links. I may earn a commission at no extra cost to you.
"""


def _build_affiliate_lines(affiliate: str) -> str:
    lines = []
    descriptions = {
        "robinhood": "📈 Start investing commission-free with Robinhood",
        "nordvpn": "🔒 Protect your finances online with NordVPN (67% off)",
        "skillshare": "📚 Learn high-income skills on Skillshare (free trial)",
        "coinbase": "₿ Buy Bitcoin & crypto on Coinbase (get $10 free)",
    }
    if affiliate and affiliate != "none" and AFFILIATES.get(affiliate):
        lines.append(f"{descriptions.get(affiliate, affiliate)}: {AFFILIATES[affiliate]}")
    for aff, url in AFFILIATES.items():
        if aff != affiliate and url:
            lines.append(f"{descriptions.get(aff, aff)}: {url}")
    return "\n".join(lines)


def generate_seo(title: str, script_data: dict) -> dict:
    summary = " ".join(
        [
            script_data.get("sections", {}).get("hook", "")[:200],
            script_data.get("sections", {}).get("context", "")[:200],
        ]
    )
    affiliate = script_data.get("affiliate", "none")
    affiliate_url = script_data.get("affiliate_url", "")

    prompt = SEO_PROMPT.format(
        title=title,
        script_summary=summary,
        affiliate=affiliate,
        affiliate_url=affiliate_url,
        channel_name=CHANNEL_NAME,
    )

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=3000,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = message.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]

    seo = json.loads(raw.strip())

    # Inject affiliate block into description
    aff_block = AFFILIATE_BLOCK_TEMPLATE.format(
        affiliate_lines=_build_affiliate_lines(affiliate),
        channel=CHANNEL_NAME,
    )
    seo["description"] = seo["description"].rstrip() + "\n" + aff_block

    return seo


if __name__ == "__main__":
    sample_script = {
        "sections": {
            "hook": "What if you could replace your salary with passive income in 12 months?",
            "context": "Most people think passive income is a myth. They're wrong.",
        },
        "affiliate": "robinhood",
        "affiliate_url": "https://robinhood.com/ref/example",
    }
    seo = generate_seo("7 Passive Income Streams You Can Start With $100", sample_script)
    print("Primary title:", seo["titles"][0])
    print("Tags count:", len(seo["tags"]))
    print("Description preview:", seo["description"][:300])

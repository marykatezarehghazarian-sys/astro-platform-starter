"""
Auto-generates YouTube community posts and engagement prompts.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import ANTHROPIC_API_KEY, CHANNEL_NAME
import anthropic
import database as db

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

COMMUNITY_PROMPT = """You are a YouTube community manager for a faceless finance channel called "{channel}".
Generate 5 community post ideas for this week.

Recent video topics: {topics}

Types needed: 1 poll, 2 engagement questions, 1 resource share, 1 upcoming video tease.

Return JSON array:
[
  {{
    "type": "poll | question | resource | tease",
    "content": "<post text, max 500 chars>",
    "poll_options": ["<option1>", "<option2>", "<option3>"] // only for polls
  }}
]"""


def generate_community_posts(recent_topics: list[str] | None = None) -> list[dict]:
    if not recent_topics:
        videos = db.list_videos(status="published", limit=5)
        recent_topics = [v.get("title", "") for v in videos if v.get("title")]

    if not recent_topics:
        recent_topics = ["passive income", "budgeting tips", "investing basics"]

    prompt = COMMUNITY_PROMPT.format(
        channel=CHANNEL_NAME,
        topics=", ".join(recent_topics[:5]),
    )

    msg = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1500,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = msg.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]

    posts = json.loads(raw.strip())

    for post in posts:
        db_id = None
        with db.get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO community_posts (content, post_type, status) VALUES (?, ?, 'draft')",
                (post["content"], post["type"]),
            )
            db_id = cur.lastrowid
        post["db_id"] = db_id

    return posts


def post_community_update(youtube_id_or_channel: str, content: str):
    """Post a community update via YouTube Data API."""
    try:
        from publishing.youtube_uploader import get_youtube_client
        youtube = get_youtube_client()
        youtube.activities().insert(
            part="snippet",
            body={
                "snippet": {
                    "type": "bulletin",
                    "bulletin": {"resourceId": {}},
                    "description": content,
                }
            },
        ).execute()
        print("Community post published.")
    except Exception as e:
        print(f"Community post failed (may need channel membership): {e}")


def generate_video_promo_post(video: dict) -> str:
    """Generate a community post promoting a new video."""
    prompt = f"""Write a YouTube community post promoting this new finance video.
Title: {video.get('title', '')}
Keep it under 300 chars, conversational, end with a question to drive comments.
No hashtags. Make it feel human and genuine."""

    msg = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text.strip()


if __name__ == "__main__":
    posts = generate_community_posts()
    for p in posts:
        print(f"\n[{p['type'].upper()}] #{p.get('db_id', '?')}")
        print(p["content"])
        if p.get("poll_options"):
            print("Options:", p["poll_options"])

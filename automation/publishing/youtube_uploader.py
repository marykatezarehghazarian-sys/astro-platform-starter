"""
YouTube Data API v3 uploader.
Handles OAuth2 authentication, video upload, metadata, and thumbnail setting.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import (
    YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REDIRECT_URI,
    YOUTUBE_TOKEN_FILE, YOUTUBE_SCOPES, DEFAULT_CATEGORY_ID, DEFAULT_LANGUAGE,
)

try:
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    GOOGLE_AVAILABLE = True
except ImportError:
    GOOGLE_AVAILABLE = False


def _get_credentials() -> "Credentials":
    if not GOOGLE_AVAILABLE:
        raise RuntimeError("Install: pip install google-api-python-client google-auth-oauthlib")

    creds = None
    if YOUTUBE_TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(YOUTUBE_TOKEN_FILE), YOUTUBE_SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            client_config = {
                "installed": {
                    "client_id": YOUTUBE_CLIENT_ID,
                    "client_secret": YOUTUBE_CLIENT_SECRET,
                    "redirect_uris": [YOUTUBE_REDIRECT_URI],
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            }
            flow = InstalledAppFlow.from_client_config(client_config, YOUTUBE_SCOPES)
            creds = flow.run_local_server(port=8080)

        YOUTUBE_TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        YOUTUBE_TOKEN_FILE.write_text(creds.to_json())

    return creds


def get_youtube_client():
    creds = _get_credentials()
    return build("youtube", "v3", credentials=creds)


def upload_video(
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    category_id: str = DEFAULT_CATEGORY_ID,
    privacy: str = "private",
    thumbnail_path: Path | None = None,
    made_for_kids: bool = False,
) -> dict:
    """
    Upload video to YouTube. Returns {youtube_id, youtube_url}.
    privacy: 'private' | 'unlisted' | 'public'
    """
    youtube = get_youtube_client()

    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags[:500],  # YouTube limit
            "categoryId": category_id,
            "defaultLanguage": DEFAULT_LANGUAGE,
            "defaultAudioLanguage": DEFAULT_LANGUAGE,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": made_for_kids,
        },
    }

    media = MediaFileUpload(
        str(video_path),
        mimetype="video/mp4",
        resumable=True,
        chunksize=10 * 1024 * 1024,  # 10MB chunks
    )

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            pct = int(status.progress() * 100)
            print(f"  Upload progress: {pct}%", end="\r")

    video_id = response["id"]
    youtube_url = f"https://youtube.com/watch?v={video_id}"
    print(f"\n  Uploaded: {youtube_url}")

    # Set thumbnail if provided
    if thumbnail_path and thumbnail_path.exists():
        set_thumbnail(youtube, video_id, thumbnail_path)

    return {"youtube_id": video_id, "youtube_url": youtube_url}


def set_thumbnail(youtube, video_id: str, thumbnail_path: Path):
    media = MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg")
    youtube.thumbnails().set(videoId=video_id, media_body=media).execute()
    print(f"  Thumbnail set for {video_id}")


def schedule_video(youtube_id: str, publish_at: str):
    """
    Move video from private to scheduled public release.
    publish_at: ISO 8601 datetime string e.g. '2024-12-25T09:00:00Z'
    """
    youtube = get_youtube_client()
    youtube.videos().update(
        part="status",
        body={
            "id": youtube_id,
            "status": {
                "privacyStatus": "private",
                "publishAt": publish_at,
            },
        },
    ).execute()
    print(f"  Scheduled {youtube_id} for {publish_at}")


def add_pinned_comment(youtube_id: str, comment: str) -> str:
    youtube = get_youtube_client()
    resp = youtube.commentThreads().insert(
        part="snippet",
        body={
            "snippet": {
                "videoId": youtube_id,
                "topLevelComment": {
                    "snippet": {"textOriginal": comment}
                },
            }
        },
    ).execute()
    comment_id = resp["snippet"]["topLevelComment"]["id"]

    youtube.comments().setModerationStatus(
        id=comment_id, moderationStatus="published", banAuthor=False
    ).execute()
    return comment_id


def get_video_analytics(youtube_id: str) -> dict:
    """Fetch basic video stats from YouTube Data API."""
    youtube = get_youtube_client()
    resp = youtube.videos().list(
        part="statistics,contentDetails",
        id=youtube_id,
    ).execute()

    if not resp.get("items"):
        return {}

    item = resp["items"][0]
    stats = item.get("statistics", {})
    return {
        "views": int(stats.get("viewCount", 0)),
        "likes": int(stats.get("likeCount", 0)),
        "comments": int(stats.get("commentCount", 0)),
        "duration": item.get("contentDetails", {}).get("duration", ""),
    }


if __name__ == "__main__":
    if not YOUTUBE_CLIENT_ID:
        print("Set YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET in .env to use uploader.")
    else:
        print("YouTube uploader ready. Call upload_video() with a video file.")

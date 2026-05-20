"""
Downloads stock footage from Pexels API matched to B-roll cues in scripts.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import PEXELS_API_KEY, FOOTAGE_DIR
import httpx

PEXELS_VIDEO_SEARCH = "https://api.pexels.com/videos/search"
PEXELS_HEADERS = {"Authorization": PEXELS_API_KEY}

# Finance-specific search term mappings
BROLL_MAPPINGS = {
    "stock market": "stock market trading screen",
    "money": "cash money bills",
    "investing": "investment portfolio growth",
    "budget": "budget planning spreadsheet",
    "savings": "piggy bank savings",
    "crypto": "bitcoin cryptocurrency",
    "real estate": "luxury house property",
    "passive income": "money laptop working from home",
    "side hustle": "freelancer laptop coffee shop",
    "debt": "credit card bills debt",
    "retirement": "retirement planning elderly",
    "dividends": "stock dividends income",
    "401k": "retirement savings document",
    "credit score": "credit card financial score",
    "inflation": "grocery store prices inflation",
}


def extract_broll_cues(script: str) -> list[str]:
    return re.findall(r"\[B-ROLL:\s*([^\]]+)\]", script, re.IGNORECASE)


def _map_broll_to_query(cue: str) -> str:
    cue_lower = cue.lower()
    for key, mapped in BROLL_MAPPINGS.items():
        if key in cue_lower:
            return mapped
    return cue


def search_footage(query: str, per_page: int = 5, min_duration: int = 5) -> list[dict]:
    params = {
        "query": _map_broll_to_query(query),
        "per_page": per_page,
        "orientation": "landscape",
        "size": "large",
    }
    resp = httpx.get(PEXELS_VIDEO_SEARCH, headers=PEXELS_HEADERS, params=params, timeout=30)
    resp.raise_for_status()
    videos = resp.json().get("videos", [])
    # Filter by duration and prefer HD
    result = []
    for v in videos:
        files = sorted(
            [f for f in v.get("video_files", []) if f.get("quality") in ("hd", "sd")],
            key=lambda x: x.get("width", 0),
            reverse=True,
        )
        if files and v.get("duration", 0) >= min_duration:
            result.append({
                "id": v["id"],
                "duration": v["duration"],
                "width": files[0]["width"],
                "height": files[0]["height"],
                "download_url": files[0]["link"],
                "photographer": v.get("user", {}).get("name", "Unknown"),
                "pexels_url": v.get("url", ""),
            })
    return result


def download_clip(video_meta: dict, output_dir: Path | None = None) -> Path:
    dest = (output_dir or FOOTAGE_DIR) / f"clip_{video_meta['id']}.mp4"
    if dest.exists():
        return dest

    dest.parent.mkdir(parents=True, exist_ok=True)
    with httpx.stream("GET", video_meta["download_url"], timeout=120, follow_redirects=True) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_bytes(chunk_size=8192):
                f.write(chunk)
    return dest


def fetch_footage_for_script(script: str, clips_per_cue: int = 2) -> list[dict]:
    """
    Extract B-roll cues from script, fetch matching clips.
    Returns list of {cue, path, duration} dicts.
    """
    cues = extract_broll_cues(script)
    if not cues:
        # Fallback generic finance clips
        cues = ["money finance", "investment growth", "laptop work from home"]

    results = []
    seen_ids = set()

    for cue in cues:
        clips = search_footage(cue, per_page=clips_per_cue + 2)
        downloaded = 0
        for clip in clips:
            if clip["id"] in seen_ids:
                continue
            seen_ids.add(clip["id"])
            try:
                path = download_clip(clip)
                results.append({"cue": cue, "path": str(path), "duration": clip["duration"]})
                downloaded += 1
                if downloaded >= clips_per_cue:
                    break
            except Exception as e:
                print(f"  Warning: failed to download clip {clip['id']}: {e}")

    return results


if __name__ == "__main__":
    if not PEXELS_API_KEY:
        print("Set PEXELS_API_KEY to test footage fetching")
    else:
        test_script = """
        [B-ROLL: Stock market ticker]
        Most people have no idea how the stock market actually works.
        [B-ROLL: Money and cash]
        But here's the thing about passive income...
        [B-ROLL: Person working laptop coffee shop]
        """
        clips = fetch_footage_for_script(test_script, clips_per_cue=1)
        print(f"Downloaded {len(clips)} clips:")
        for c in clips:
            print(f"  {c['cue']} -> {c['path']}")

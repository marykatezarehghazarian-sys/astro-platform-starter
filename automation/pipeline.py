"""
Main pipeline orchestrator.
Runs the full content → production → publish flow for a single video.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import SCRIPTS_DIR, AUDIO_DIR, FOOTAGE_DIR, OUTPUT_DIR, THUMBNAILS_DIR
import database as db


def run_content_stage(video_id: int) -> dict:
    """
    Stage 1: Script + SEO + Thumbnail concepts.
    Input: video with status='pending' and title set.
    Output: video updated to status='scripted'.
    """
    video = db.get_video(video_id)
    if not video:
        raise ValueError(f"Video {video_id} not found")

    print(f"\n📝 [Stage 1] Content generation for: {video['title']}")

    from content.script_writer import write_script, save_script
    from content.seo_generator import generate_seo
    from content.thumbnail_advisor import generate_thumbnail_concepts

    topic = {
        "title": video["title"],
        "hook": "",
        "target_emotion": "curiosity",
        "affiliate_fit": "none",
    }

    print("  Writing script...")
    script_data = write_script(topic)

    script_path = save_script(script_data, SCRIPTS_DIR)
    print(f"  Script saved: {script_path.name} ({script_data['word_count']} words)")

    print("  Generating SEO...")
    seo_data = generate_seo(video["title"], script_data)

    print("  Generating thumbnail concepts...")
    thumb_concepts = generate_thumbnail_concepts(topic)

    db.update_video(video_id, {
        "title": seo_data["titles"][0],
        "description": seo_data["description"],
        "tags": json.dumps(seo_data["tags"]),
        "script": script_data["full_script"],
        "script_path": str(script_path),
        "thumbnail_concept": json.dumps(thumb_concepts[0]),
        "affiliate_links": json.dumps({"primary": script_data.get("affiliate", ""), "url": script_data.get("affiliate_url", "")}),
        "status": "scripted",
    })

    print(f"  ✅ Content stage complete. Title: {seo_data['titles'][0][:60]}")
    return {"script_data": script_data, "seo_data": seo_data, "thumb_concepts": thumb_concepts}


def run_production_stage(video_id: int) -> dict:
    """
    Stage 2: TTS → Footage → Subtitles → Video assembly.
    Input: video with status='scripted'.
    Output: video updated to status='produced'.
    """
    video = db.get_video(video_id)
    if not video:
        raise ValueError(f"Video {video_id} not found")

    if video["status"] not in ("scripted", "pending"):
        # Auto-run content stage if needed
        if video["status"] == "pending":
            run_content_stage(video_id)
            video = db.get_video(video_id)

    script = video.get("script", "")
    if not script:
        run_content_stage(video_id)
        video = db.get_video(video_id)
        script = video["script"]

    title = video.get("title", f"video_{video_id}")
    print(f"\n🎬 [Stage 2] Production for: {title[:60]}")

    safe_title = "".join(c if c.isalnum() else "_" for c in title[:40])

    # TTS
    print("  🎙️  Generating voiceover (ElevenLabs)...")
    from production.tts_engine import generate_voiceover
    audio_path = AUDIO_DIR / f"{safe_title}.mp3"
    audio_path = generate_voiceover(script, audio_path)
    print(f"  Audio: {audio_path.name}")

    # Footage
    print("  🎥  Fetching stock footage (Pexels)...")
    from production.footage_fetcher import fetch_footage_for_script
    footage_clips = fetch_footage_for_script(script, clips_per_cue=2)
    print(f"  Footage: {len(footage_clips)} clips")

    # Subtitles
    print("  📄  Generating subtitles...")
    from production.subtitle_generator import generate_subtitles
    srt_path = AUDIO_DIR / f"{safe_title}.srt"
    srt_path = generate_subtitles(script, audio_path, srt_path, use_whisper=True)

    # Thumbnail mockup
    thumb_concept_raw = video.get("thumbnail_concept", "{}")
    thumb_concept = json.loads(thumb_concept_raw) if thumb_concept_raw else {}
    thumb_path = THUMBNAILS_DIR / f"{safe_title}.jpg"
    if thumb_concept:
        from content.thumbnail_advisor import create_thumbnail_mockup
        try:
            create_thumbnail_mockup(thumb_concept, thumb_path, title)
            print(f"  🖼️  Thumbnail: {thumb_path.name}")
        except Exception as e:
            print(f"  Thumbnail generation skipped: {e}")

    # Video assembly
    print("  ⚙️  Assembling video...")
    output_path = OUTPUT_DIR / f"{safe_title}.mp4"
    from production.video_assembler import assemble_video
    output_path = assemble_video(
        audio_path=audio_path,
        footage_clips=footage_clips,
        output_path=output_path,
        subtitle_path=srt_path if srt_path.exists() else None,
        title=title,
    )
    print(f"  ✅ Video assembled: {output_path.name} ({output_path.stat().st_size // (1024*1024)}MB)")

    db.update_video(video_id, {
        "audio_path": str(audio_path),
        "footage_paths": json.dumps([c["path"] for c in footage_clips]),
        "video_path": str(output_path),
        "thumbnail_path": str(thumb_path) if thumb_path.exists() else "",
        "status": "produced",
    })

    return {"video_path": str(output_path), "audio_path": str(audio_path)}


def run_upload_stage(video_id: int, privacy: str = "private") -> dict:
    """
    Stage 3: Upload to YouTube, set thumbnail, pin comment.
    Input: video with status='produced'.
    Output: video updated to status='scheduled' or 'published'.
    """
    video = db.get_video(video_id)
    if not video:
        raise ValueError(f"Video {video_id} not found")

    title = video.get("title", "")
    print(f"\n📤 [Stage 3] Uploading: {title[:60]}")

    video_path = Path(video.get("video_path", ""))
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    thumb_path = Path(video.get("thumbnail_path", "")) if video.get("thumbnail_path") else None
    tags = json.loads(video.get("tags", "[]"))
    description = video.get("description", "")

    from publishing.youtube_uploader import upload_video, add_pinned_comment, schedule_video

    result = upload_video(
        video_path=video_path,
        title=title,
        description=description,
        tags=tags,
        privacy=privacy,
        thumbnail_path=thumb_path if thumb_path and thumb_path.exists() else None,
    )

    youtube_id = result["youtube_id"]

    # Pin a comment
    try:
        from content.seo_generator import generate_seo
        script_data = {}
        if video.get("script_path"):
            sp = Path(video["script_path"])
            if sp.exists():
                script_data = json.loads(sp.read_text())
        seo = generate_seo(title, script_data) if not video.get("description") else {}
        pinned = seo.get("pinned_comment", f"💬 What's your biggest money challenge right now? Drop it below 👇")
        add_pinned_comment(youtube_id, pinned)
    except Exception as e:
        print(f"  Pinned comment skipped: {e}")

    # Schedule if there's a future time set
    scheduled_at = video.get("scheduled_at", "")
    status = "published"
    if scheduled_at and scheduled_at > datetime.utcnow().isoformat():
        try:
            schedule_video(youtube_id, scheduled_at)
            status = "scheduled"
        except Exception as e:
            print(f"  Scheduling skipped: {e}")

    db.update_video(video_id, {
        "youtube_id": youtube_id,
        "youtube_url": result["youtube_url"],
        "status": status,
        "published_at": datetime.utcnow().isoformat() + "Z",
    })

    print(f"  ✅ Upload complete: {result['youtube_url']}")
    return result


def run_full_pipeline(topic: dict | str) -> dict:
    """
    Run all 3 stages for a new video from scratch.
    topic: dict with 'title' key, or a plain title string.
    """
    if isinstance(topic, str):
        topic = {"title": topic}

    video_id = db.upsert_video({
        "topic": topic.get("title", ""),
        "title": topic.get("title", ""),
        "status": "pending",
        "tags": "[]",
    })
    print(f"\n🚀 Starting full pipeline for video #{video_id}: {topic['title']}")

    run_content_stage(video_id)
    run_production_stage(video_id)
    run_upload_stage(video_id, privacy="private")

    return db.get_video(video_id)


if __name__ == "__main__":
    import sys
    title = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "5 Passive Income Ideas for 2025"
    result = run_full_pipeline(title)
    print(f"\n🎉 Done! YouTube: {result.get('youtube_url', 'not uploaded yet')}")

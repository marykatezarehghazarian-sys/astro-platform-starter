"""
Assembles final video from: audio voiceover + stock footage clips + subtitles.
Uses moviepy for composition. Falls back to ffmpeg shell commands.
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import OUTPUT_DIR, FOOTAGE_DIR

# Text overlay style for subtitles burned in
SUBTITLE_STYLE = {
    "fontsize": 52,
    "font": "Liberation-Sans-Bold",
    "color": "white",
    "stroke_color": "black",
    "stroke_width": 2,
    "method": "caption",
    "size": (1280, 100),
    "align": "center",
}


def assemble_with_moviepy(
    audio_path: Path,
    footage_clips: list[dict],
    subtitle_path: Path | None,
    output_path: Path,
    title: str = "",
) -> Path:
    """
    Assemble video using moviepy.
    footage_clips: list of {path, duration} dicts.
    """
    from moviepy.editor import (
        AudioFileClip, VideoFileClip, concatenate_videoclips,
        CompositeVideoClip, TextClip, ColorClip,
    )

    audio = AudioFileClip(str(audio_path))
    total_duration = audio.duration

    # Build footage loop to cover full audio duration
    video_clips = []
    current_time = 0.0

    while current_time < total_duration:
        for clip_info in footage_clips:
            if current_time >= total_duration:
                break
            clip_path = Path(clip_info["path"])
            if not clip_path.exists():
                continue
            clip = VideoFileClip(str(clip_path)).resize((1280, 720))
            clip_dur = min(clip.duration, total_duration - current_time)
            video_clips.append(clip.subclip(0, clip_dur))
            current_time += clip_dur

    if not video_clips:
        # Fallback: black background
        video_clips = [ColorClip(size=(1280, 720), color=(0, 0, 0), duration=total_duration)]

    base_video = concatenate_videoclips(video_clips, method="compose")
    base_video = base_video.subclip(0, total_duration).set_audio(audio)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    base_video.write_videofile(
        str(output_path),
        fps=24,
        codec="libx264",
        audio_codec="aac",
        threads=4,
        preset="fast",
        logger=None,
    )
    audio.close()
    return output_path


def assemble_with_ffmpeg(
    audio_path: Path,
    footage_clips: list[dict],
    subtitle_path: Path | None,
    output_path: Path,
) -> Path:
    """
    Assemble video using ffmpeg CLI. More reliable for long videos.
    Requires ffmpeg installed: apt install ffmpeg
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Create concat list
    concat_file = output_path.parent / "_concat.txt"
    valid_clips = [c for c in footage_clips if Path(c["path"]).exists()]

    if not valid_clips:
        raise ValueError("No valid footage clips found")

    # Write concat list, repeating clips to fill audio duration
    audio_duration = _get_audio_duration(audio_path)
    lines = []
    total = 0.0
    idx = 0
    while total < audio_duration:
        clip = valid_clips[idx % len(valid_clips)]
        lines.append(f"file '{Path(clip['path']).absolute()}'")
        total += clip.get("duration", 10)
        idx += 1

    concat_file.write_text("\n".join(lines))

    temp_video = output_path.parent / "_temp_video.mp4"

    # Step 1: Concatenate footage (video only)
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(concat_file),
        "-t", str(audio_duration),
        "-an", "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        str(temp_video)
    ], check=True, capture_output=True)

    # Step 2: Merge with audio (and optionally burn subtitles)
    vf_filter = "scale=1280:720"
    if subtitle_path and subtitle_path.exists():
        srt_escaped = str(subtitle_path.absolute()).replace(":", "\\:")
        vf_filter += f",subtitles={srt_escaped}:force_style='FontName=Arial,FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Bold=1,Alignment=2'"

    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(temp_video),
        "-i", str(audio_path),
        "-vf", vf_filter,
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(output_path)
    ], check=True, capture_output=True)

    # Cleanup
    temp_video.unlink(missing_ok=True)
    concat_file.unlink(missing_ok=True)
    return output_path


def _get_audio_duration(audio_path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)],
        capture_output=True, text=True,
    )
    try:
        return float(result.stdout.strip())
    except ValueError:
        return 540.0  # 9 min fallback


def assemble_video(
    audio_path: Path,
    footage_clips: list[dict],
    output_path: Path | None = None,
    subtitle_path: Path | None = None,
    title: str = "",
    use_ffmpeg: bool = True,
) -> Path:
    """Main assembly entry point."""
    if output_path is None:
        import hashlib, time
        h = hashlib.md5(f"{title}{time.time()}".encode()).hexdigest()[:8]
        safe_title = "".join(c if c.isalnum() else "_" for c in title[:40])
        output_path = OUTPUT_DIR / f"{safe_title}_{h}.mp4"

    if use_ffmpeg:
        try:
            return assemble_with_ffmpeg(audio_path, footage_clips, subtitle_path, output_path)
        except (subprocess.CalledProcessError, FileNotFoundError):
            pass  # Fall through to moviepy

    try:
        return assemble_with_moviepy(audio_path, footage_clips, subtitle_path, output_path, title)
    except ImportError:
        raise RuntimeError(
            "Neither ffmpeg nor moviepy available.\n"
            "Install ffmpeg: sudo apt install ffmpeg\n"
            "Or: pip install moviepy"
        )


if __name__ == "__main__":
    print("Video assembler ready. Requires audio + footage files to run.")
    print(f"Output directory: {OUTPUT_DIR}")

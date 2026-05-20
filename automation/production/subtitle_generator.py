"""
Generates SRT subtitle files from audio using OpenAI Whisper (local) or
a word-count estimate from the script as fallback.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import AUDIO_DIR


def _seconds_to_srt_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def generate_srt_from_script(script: str, total_duration_secs: float, output_path: Path) -> Path:
    """
    Generate an SRT file from a script by evenly distributing timestamps.
    Used as fallback when Whisper is not available.
    """
    # Clean script
    clean = re.sub(r"\[B-ROLL:[^\]]+\]", "", script)
    clean = re.sub(r"##\s*\[.*?\]", "", clean)
    clean = re.sub(r"##\s*", "", clean)
    clean = re.sub(r"\*\*?([^*]+)\*\*?", r"\1", clean)

    # Split into sentences
    sentences = re.split(r"(?<=[.!?])\s+", clean.strip())
    sentences = [s.strip() for s in sentences if s.strip() and len(s.strip()) > 5]

    if not sentences:
        output_path.write_text("")
        return output_path

    time_per_sentence = total_duration_secs / len(sentences)
    lines = []

    for i, sentence in enumerate(sentences):
        start = i * time_per_sentence
        end = (i + 1) * time_per_sentence
        # Break long sentences into max 80 char subtitle lines
        if len(sentence) > 80:
            words = sentence.split()
            half = len(words) // 2
            sentence = " ".join(words[:half]) + "\n" + " ".join(words[half:])

        lines.append(f"{i + 1}")
        lines.append(f"{_seconds_to_srt_time(start)} --> {_seconds_to_srt_time(end)}")
        lines.append(sentence)
        lines.append("")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path


def transcribe_with_whisper(audio_path: Path, output_path: Path) -> Path:
    """
    Use OpenAI Whisper (local) for accurate subtitle generation.
    Install: pip install openai-whisper
    """
    try:
        import whisper
        model = whisper.load_model("base")
        result = model.transcribe(str(audio_path), verbose=False)
        segments = result.get("segments", [])

        lines = []
        for i, seg in enumerate(segments):
            lines.append(str(i + 1))
            lines.append(
                f"{_seconds_to_srt_time(seg['start'])} --> {_seconds_to_srt_time(seg['end'])}"
            )
            lines.append(seg["text"].strip())
            lines.append("")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path

    except ImportError:
        raise RuntimeError(
            "Whisper not installed. Run: pip install openai-whisper\n"
            "Or use generate_srt_from_script() as fallback."
        )


def generate_subtitles(
    script: str,
    audio_path: Path | None = None,
    output_path: Path | None = None,
    duration_secs: float = 540.0,
    use_whisper: bool = True,
) -> Path:
    """Main entry point — uses Whisper if available, falls back to script-based."""
    if output_path is None:
        import hashlib
        h = hashlib.md5(script[:100].encode()).hexdigest()[:8]
        output_path = AUDIO_DIR / f"subtitles_{h}.srt"

    if use_whisper and audio_path and audio_path.exists():
        try:
            return transcribe_with_whisper(audio_path, output_path)
        except RuntimeError:
            pass  # Fall through to script-based

    return generate_srt_from_script(script, duration_secs, output_path)


if __name__ == "__main__":
    test = """
    What if you could make money while you sleep?
    That's not a fantasy. It's a strategy.
    Today I'm going to show you seven proven passive income streams.
    Let's start with the easiest one — dividend stocks.
    """
    out = Path("/tmp/test_subtitles.srt")
    generate_srt_from_script(test, 60.0, out)
    print(out.read_text())

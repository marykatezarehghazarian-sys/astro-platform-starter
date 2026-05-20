"""
Text-to-speech engine using ElevenLabs API.
Converts video scripts to natural-sounding audio.
"""
import sys
import re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID, ELEVENLABS_MODEL_ID, AUDIO_DIR
import httpx


ELEVENLABS_TTS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
ELEVENLABS_VOICES_URL = "https://api.elevenlabs.io/v1/voices"

VOICE_SETTINGS = {
    "stability": 0.55,
    "similarity_boost": 0.75,
    "style": 0.3,
    "use_speaker_boost": True,
}


def _clean_script_for_tts(script: str) -> str:
    """Remove B-roll cues and section markers, clean for TTS."""
    text = re.sub(r"\[B-ROLL:[^\]]+\]", "", script)
    text = re.sub(r"##\s*\[.*?\]", "", text)
    text = re.sub(r"##\s*", "", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def generate_voiceover(
    script: str,
    output_path: Path | None = None,
    voice_id: str | None = None,
) -> Path:
    """
    Send script to ElevenLabs, save mp3 to output_path.
    Handles scripts over 5000 chars by chunking.
    """
    clean = _clean_script_for_tts(script)
    voice = voice_id or ELEVENLABS_VOICE_ID

    if output_path is None:
        import hashlib
        h = hashlib.md5(clean[:100].encode()).hexdigest()[:8]
        output_path = AUDIO_DIR / f"voiceover_{h}.mp3"

    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Chunk if over 4800 chars (ElevenLabs limit is ~5000)
    chunks = _chunk_text(clean, max_chars=4800)
    audio_parts: list[bytes] = []

    headers = {
        "xi-api-key": ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }

    for chunk in chunks:
        payload = {
            "text": chunk,
            "model_id": ELEVENLABS_MODEL_ID,
            "voice_settings": VOICE_SETTINGS,
        }
        url = ELEVENLABS_TTS_URL.format(voice_id=voice)
        resp = httpx.post(url, json=payload, headers=headers, timeout=60)
        resp.raise_for_status()
        audio_parts.append(resp.content)

    # Concatenate mp3 parts (simple byte concat works for mp3)
    output_path.write_bytes(b"".join(audio_parts))
    return output_path


def _chunk_text(text: str, max_chars: int = 4800) -> list[str]:
    if len(text) <= max_chars:
        return [text]

    chunks = []
    sentences = re.split(r"(?<=[.!?])\s+", text)
    current = ""
    for sentence in sentences:
        if len(current) + len(sentence) + 1 <= max_chars:
            current = (current + " " + sentence).strip()
        else:
            if current:
                chunks.append(current)
            current = sentence
    if current:
        chunks.append(current)
    return chunks


def list_voices() -> list[dict]:
    headers = {"xi-api-key": ELEVENLABS_API_KEY}
    resp = httpx.get(ELEVENLABS_VOICES_URL, headers=headers, timeout=30)
    resp.raise_for_status()
    return resp.json()["voices"]


def get_audio_duration(audio_path: Path) -> float:
    """Return duration in seconds using mutagen or fallback."""
    try:
        from mutagen.mp3 import MP3
        audio = MP3(str(audio_path))
        return audio.info.length
    except ImportError:
        # Rough estimate: ~150 words/min, ~5 chars/word
        size_kb = audio_path.stat().st_size / 1024
        return size_kb * 0.85  # ~85 seconds per MB for ElevenLabs mp3


if __name__ == "__main__":
    test_script = """
    [B-ROLL: Stock market ticker]
    ## [HOOK — 0:00-0:20]
    What if you could make money while you sleep? Not a dream. Not a scam.
    A strategy used by the top 1% for decades — and I'm going to show you exactly how.
    """
    print("Cleaned script:", _clean_script_for_tts(test_script))
    if ELEVENLABS_API_KEY:
        path = generate_voiceover(test_script)
        print(f"Audio saved: {path}")
    else:
        print("Set ELEVENLABS_API_KEY to test audio generation")

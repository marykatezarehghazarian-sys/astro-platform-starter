"""
AI provider abstraction — swap between Gemini (free) and Claude (paid)
by changing AI_PROVIDER in .env. Defaults to Gemini.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import AI_PROVIDER, GEMINI_API_KEY, ANTHROPIC_API_KEY


def generate(prompt: str, max_tokens: int = 4096) -> str:
    """Send a prompt and return the text response."""
    if AI_PROVIDER == "anthropic":
        return _anthropic(prompt, max_tokens)
    return _gemini(prompt, max_tokens)


def _gemini(prompt: str, max_tokens: int) -> str:
    import google.generativeai as genai
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel(
        model_name="gemini-2.0-flash",
        generation_config={"max_output_tokens": max_tokens, "temperature": 0.8},
    )
    response = model.generate_content(prompt)
    return response.text


def _anthropic(prompt: str, max_tokens: int) -> str:
    import anthropic
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    msg = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text

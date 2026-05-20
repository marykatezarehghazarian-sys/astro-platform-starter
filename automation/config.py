import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

# AI provider — 'gemini' (free) or 'anthropic' (paid, better quality)
AI_PROVIDER = os.getenv("AI_PROVIDER", "gemini")

# API keys
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "")

# YouTube OAuth
YOUTUBE_CLIENT_ID = os.getenv("YOUTUBE_CLIENT_ID", "")
YOUTUBE_CLIENT_SECRET = os.getenv("YOUTUBE_CLIENT_SECRET", "")
YOUTUBE_REDIRECT_URI = os.getenv("YOUTUBE_REDIRECT_URI", "http://localhost:8080/oauth2callback")
YOUTUBE_TOKEN_FILE = Path(__file__).parent / os.getenv("YOUTUBE_TOKEN_FILE", "data/youtube_token.json")
YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtubepartner",
]

# Channel settings
CHANNEL_NAME = os.getenv("CHANNEL_NAME", "FinanceFlow")
VIDEOS_PER_WEEK = int(os.getenv("VIDEOS_PER_WEEK", "5"))
DEFAULT_CATEGORY_ID = os.getenv("DEFAULT_CATEGORY_ID", "27")  # Education
DEFAULT_LANGUAGE = os.getenv("DEFAULT_LANGUAGE", "en")
UPLOAD_SCHEDULE = os.getenv("UPLOAD_SCHEDULE", "09:00,15:00").split(",")

# Affiliate links
AFFILIATES = {
    "robinhood": os.getenv("AFFILIATE_ROBINHOOD", ""),
    "nordvpn": os.getenv("AFFILIATE_NORDVPN", ""),
    "skillshare": os.getenv("AFFILIATE_SKILLSHARE", ""),
    "coinbase": os.getenv("AFFILIATE_COINBASE", ""),
}

# ElevenLabs
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
ELEVENLABS_MODEL_ID = os.getenv("ELEVENLABS_MODEL_ID", "eleven_monolingual_v1")

# Paths
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / os.getenv("OUTPUT_DIR", "data/output")
SCRIPTS_DIR = BASE_DIR / os.getenv("SCRIPTS_DIR", "data/scripts")
VIDEOS_DIR = BASE_DIR / os.getenv("VIDEOS_DIR", "data/videos")
THUMBNAILS_DIR = BASE_DIR / os.getenv("THUMBNAILS_DIR", "data/thumbnails")
AUDIO_DIR = BASE_DIR / os.getenv("AUDIO_DIR", "data/audio")
FOOTAGE_DIR = BASE_DIR / os.getenv("FOOTAGE_DIR", "data/footage")
DB_PATH = DATA_DIR / "channel.db"

for _dir in (DATA_DIR, OUTPUT_DIR, SCRIPTS_DIR, VIDEOS_DIR, THUMBNAILS_DIR, AUDIO_DIR, FOOTAGE_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

# Notifications
SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "")
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "")

# Finance niche keywords for topic generation
FINANCE_KEYWORDS = [
    "passive income", "budgeting tips", "investing for beginners",
    "side hustles", "saving money", "financial independence", "FIRE movement",
    "index funds", "dividend investing", "frugal living", "debt payoff",
    "emergency fund", "credit score", "real estate investing", "crypto basics",
    "stock market", "Roth IRA", "401k", "compound interest", "net worth",
    "money mindset", "wealth building", "cash flow", "financial freedom",
]

# Affiliate keyword triggers (when to suggest which affiliate)
AFFILIATE_TRIGGERS = {
    "robinhood": ["stocks", "investing", "trading", "portfolio", "ETF", "shares"],
    "nordvpn": ["online security", "privacy", "remote work", "freelancing"],
    "skillshare": ["skills", "learning", "course", "side hustle", "freelance"],
    "coinbase": ["crypto", "bitcoin", "ethereum", "blockchain", "digital assets"],
}

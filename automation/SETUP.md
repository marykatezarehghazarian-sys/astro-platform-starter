# YouTube Finance Automation — Setup Guide

## Prerequisites

- Python 3.10+
- Node.js 18+ (for Astro dashboard)
- ffmpeg (for video assembly)

```bash
sudo apt install ffmpeg   # Ubuntu/Debian
brew install ffmpeg       # macOS
```

## Step 1 — API Keys

Copy the example and fill in your keys:

```bash
cp automation/.env.example automation/.env
```

Required keys:
| Key | Where to get it |
|-----|----------------|
| `ANTHROPIC_API_KEY` | https://console.anthropic.com |
| `ELEVENLABS_API_KEY` | https://elevenlabs.io/settings |
| `PEXELS_API_KEY` | https://www.pexels.com/api |
| `YOUTUBE_CLIENT_ID` + `YOUTUBE_CLIENT_SECRET` | Google Cloud Console → OAuth 2.0 |

### Google OAuth Setup (YouTube API)
1. Go to https://console.cloud.google.com
2. Create project → Enable **YouTube Data API v3**
3. Create OAuth 2.0 credentials (Desktop app)
4. Download JSON → extract `client_id` and `client_secret` into `.env`
5. First run will open a browser for authorization

## Step 2 — Install Python dependencies

```bash
pip install -r automation/requirements.txt
```

Optional (for accurate Whisper subtitles):
```bash
pip install openai-whisper
```

## Step 3 — Initialize the database

```bash
cd automation
python database.py
```

## Step 4 — Test the pipeline

```bash
# Generate 5 topic ideas
python run.py generate --count 5

# Write a full script
python run.py script "7 Passive Income Streams You Can Start With $100"

# Full pipeline (script + voice + footage + video + upload)
python run.py full "5 Money Habits That Changed My Life"

# Check pipeline status
python run.py status
```

## Step 5 — Launch the dashboard

```bash
npm run dev
# Open http://localhost:4321/dashboard
```

## Step 6 — Start the automation scheduler

Runs topic generation every Monday, production every 6 hours, uploads every 30 minutes:

```bash
python automation/run.py scheduler
```

For production deployment on Railway/Render:
```bash
# Procfile
web: npm run build && node dist/server/entry.mjs
worker: python automation/run.py scheduler
```

## CLI Commands

```
python run.py generate          # Generate 5 topic ideas
python run.py script "title"   # Write a full video script
python run.py produce <id>     # TTS + footage + assemble video
python run.py upload <id>      # Upload to YouTube
python run.py full "title"     # Run complete pipeline
python run.py calendar         # Generate weekly content calendar
python run.py analytics        # Show performance analytics
python run.py revenue          # Show revenue dashboard + projections
python run.py community        # Generate community post ideas
python run.py scheduler        # Start automated background scheduler
python run.py status           # Show pipeline queue
```

## Revenue Targets

| Avg Views/Video | Monthly Revenue | Notes |
|----------------|-----------------|-------|
| 1,000 | ~$290 | Starting out |
| 5,000 | ~$1,450 | 3-6 months |
| 15,000 | ~$4,350 | 6-12 months |
| **20,000** | **~$5,800** | **$5K target hit** |
| 50,000 | ~$14,500 | Established channel |

Revenue sources: AdSense ($8.50 RPM) + Affiliates (Robinhood, NordVPN, Skillshare, Coinbase)

## File Structure

```
automation/
├── config.py              # All configuration + API keys
├── database.py            # SQLite database layer
├── pipeline.py            # Main orchestrator
├── run.py                 # CLI entry point
├── requirements.txt
├── .env.example
├── content/
│   ├── topic_generator.py  # Claude AI topic ideas
│   ├── script_writer.py    # Full video scripts
│   ├── seo_generator.py    # Titles, descriptions, tags
│   └── thumbnail_advisor.py # Thumbnail concepts + mockups
├── production/
│   ├── tts_engine.py       # ElevenLabs TTS
│   ├── footage_fetcher.py  # Pexels stock footage
│   ├── video_assembler.py  # ffmpeg/moviepy assembly
│   └── subtitle_generator.py # Whisper/script subtitles
├── publishing/
│   ├── youtube_uploader.py # YouTube Data API v3
│   ├── content_calendar.py # Schedule management
│   └── scheduler.py        # APScheduler automation
├── growth/
│   ├── analytics_tracker.py # YouTube analytics
│   └── community_manager.py # Community posts
├── monetization/
│   └── revenue_tracker.py  # Revenue dashboard
└── data/                   # SQLite DB + generated files
    ├── channel.db
    ├── scripts/
    ├── audio/
    ├── footage/
    ├── videos/
    ├── thumbnails/
    └── output/
```

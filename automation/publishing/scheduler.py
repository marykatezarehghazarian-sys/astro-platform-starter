"""
APScheduler-based scheduler that runs the full pipeline automatically.
Generates topics on Monday, produces + schedules throughout the week.
"""
import sys
import logging
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import VIDEOS_PER_WEEK

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

try:
    from apscheduler.schedulers.blocking import BlockingScheduler
    from apscheduler.triggers.cron import CronTrigger
    APScheduler_AVAILABLE = True
except ImportError:
    APScheduler_AVAILABLE = False


def job_generate_weekly_topics():
    """Every Monday 06:00 UTC — generate this week's topics and seed DB."""
    log.info("⚙️  Generating weekly topics...")
    from content.topic_generator import generate_weekly_calendar
    from publishing.content_calendar import add_week
    import database as db

    topics = generate_weekly_calendar(VIDEOS_PER_WEEK)
    scheduled = add_week(topics)

    for item in scheduled:
        video_id = db.upsert_video({
            "topic": item["title"],
            "title": item["title"],
            "status": "pending",
            "scheduled_at": item.get("scheduled_at", ""),
            "tags": "[]",
        })
        log.info(f"  Added video #{video_id}: {item['title']}")

    log.info(f"✅ {len(scheduled)} topics seeded for the week.")


def job_produce_next_video():
    """Every 6 hours — pick next pending video and run it through the pipeline."""
    log.info("🎬 Checking for pending videos to produce...")
    import database as db
    pending = db.list_videos(status="pending", limit=1)
    if not pending:
        log.info("  No pending videos.")
        return

    video = pending[0]
    log.info(f"  Producing video #{video['id']}: {video['title']}")

    try:
        from pipeline import run_production_stage
        run_production_stage(video["id"])
    except Exception as e:
        log.error(f"  Production failed for #{video['id']}: {e}")
        db.update_video(video["id"], {"status": "failed"})


def job_upload_scheduled():
    """Every 30 min — upload videos whose scheduled_at time has passed."""
    log.info("📤 Checking for videos ready to upload...")
    import database as db
    now = datetime.utcnow().isoformat() + "Z"
    produced = db.list_videos(status="produced", limit=20)

    for video in produced:
        sched = video.get("scheduled_at", "")
        if sched and sched <= now:
            log.info(f"  Uploading #{video['id']}: {video['title']}")
            try:
                from pipeline import run_upload_stage
                run_upload_stage(video["id"])
            except Exception as e:
                log.error(f"  Upload failed #{video['id']}: {e}")


def job_collect_analytics():
    """Daily 08:00 UTC — fetch stats for all published videos."""
    log.info("📊 Collecting analytics...")
    try:
        from growth.analytics_tracker import refresh_all_analytics
        refresh_all_analytics()
        log.info("  Analytics updated.")
    except Exception as e:
        log.error(f"  Analytics refresh failed: {e}")


def job_weekly_report():
    """Every Sunday 20:00 UTC — print weekly performance report."""
    log.info("📋 Generating weekly report...")
    try:
        from monetization.revenue_tracker import print_weekly_report
        print_weekly_report()
    except Exception as e:
        log.error(f"  Report failed: {e}")


def start_scheduler():
    if not APScheduler_AVAILABLE:
        raise RuntimeError("Install APScheduler: pip install apscheduler")

    scheduler = BlockingScheduler(timezone="UTC")

    # Monday 06:00 UTC — generate topics
    scheduler.add_job(job_generate_weekly_topics, CronTrigger(day_of_week="mon", hour=6, minute=0))

    # Every 6 hours — produce next video
    scheduler.add_job(job_produce_next_video, CronTrigger(hour="*/6", minute=30))

    # Every 30 min — upload ready videos
    scheduler.add_job(job_upload_scheduled, CronTrigger(minute="*/30"))

    # Daily 08:00 — analytics
    scheduler.add_job(job_collect_analytics, CronTrigger(hour=8, minute=0))

    # Sunday 20:00 — weekly report
    scheduler.add_job(job_weekly_report, CronTrigger(day_of_week="sun", hour=20, minute=0))

    log.info("🚀 Scheduler started. Press Ctrl+C to stop.")
    log.info("   Jobs: topic generation (Mon 06:00), production (every 6h), upload (every 30m)")

    try:
        scheduler.start()
    except KeyboardInterrupt:
        log.info("Scheduler stopped.")


if __name__ == "__main__":
    start_scheduler()

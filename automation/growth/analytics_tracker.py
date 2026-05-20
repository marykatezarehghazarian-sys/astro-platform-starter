"""
Fetches YouTube Analytics data, stores snapshots, surfaces weekly reports.
Uses YouTube Analytics API (separate from Data API).
"""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import database as db

# AdSense RPM estimate for finance niche (USD per 1000 views)
FINANCE_RPM_USD = 8.50  # Conservative estimate; finance niche is $7-15 RPM


def estimate_revenue(views: int, watch_time_mins: float = 0) -> float:
    """Rough AdSense revenue estimate based on views and finance RPM."""
    return (views / 1000) * FINANCE_RPM_USD


def refresh_video_analytics(video: dict) -> dict | None:
    """Fetch latest stats for one video from YouTube API."""
    youtube_id = video.get("youtube_id")
    if not youtube_id:
        return None

    try:
        from publishing.youtube_uploader import get_video_analytics
        stats = get_video_analytics(youtube_id)
        if not stats:
            return None

        views = stats.get("views", 0)
        revenue_estimate = estimate_revenue(views)

        db.save_analytics_snapshot(video["id"], {
            "views": views,
            "watch_time": stats.get("watch_time_mins", 0),
            "likes": stats.get("likes", 0),
            "comments": stats.get("comments", 0),
            "ctr": stats.get("ctr", 0),
            "revenue_usd": revenue_estimate,
        })

        db.update_video(video["id"], {
            "views": views,
            "revenue_usd": revenue_estimate,
        })
        return stats

    except Exception as e:
        print(f"  Analytics error for {youtube_id}: {e}")
        return None


def refresh_all_analytics():
    published = db.list_videos(status="published", limit=200)
    for video in published:
        refresh_video_analytics(video)


def get_weekly_summary() -> dict:
    summary = db.get_revenue_summary()
    channel = summary.get("channel", {})

    total_revenue = float(channel.get("total_revenue") or 0)
    total_views = int(channel.get("total_views") or 0)
    total_videos = int(channel.get("total_videos") or 0)
    affiliate_rev = sum(v or 0 for v in summary.get("affiliates", {}).values())

    return {
        "total_videos_published": total_videos,
        "total_views": total_views,
        "estimated_adsense_usd": round(total_revenue, 2),
        "estimated_affiliate_usd": round(affiliate_rev, 2),
        "estimated_total_usd": round(total_revenue + affiliate_rev, 2),
        "avg_ctr_pct": round(float(channel.get("avg_ctr") or 0) * 100, 2),
        "avg_watch_time_mins": round(float(channel.get("avg_watch_time") or 0), 1),
        "rpm_used": FINANCE_RPM_USD,
        "monthly_projection_usd": round((total_revenue + affiliate_rev) * 4.3 / max(total_videos, 1) * FINANCE_RPM_USD / 10, 2),
    }


def flag_underperformers(min_views_threshold: int = 500, days_old: int = 7) -> list[dict]:
    """Return published videos that are underperforming after N days."""
    cutoff = (datetime.utcnow() - timedelta(days=days_old)).isoformat()
    published = db.list_videos(status="published", limit=200)
    underperformers = []
    for v in published:
        pub_date = v.get("published_at", "")
        if pub_date and pub_date < cutoff and v.get("views", 0) < min_views_threshold:
            underperformers.append(v)
    return underperformers


def suggest_ab_tests(video: dict) -> list[dict]:
    """Use Claude to suggest title/thumbnail A/B test variants."""
    from config import ANTHROPIC_API_KEY
    import anthropic

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    prompt = f"""You are a YouTube growth expert. This video is underperforming.

Title: {video.get('title', '')}
Views: {video.get('views', 0)} after 7+ days
CTR: {video.get('ctr', 0):.1%}

Suggest 2 alternative titles and 2 thumbnail concepts that might improve CTR.
Return JSON: {{"title_variants": ["...", "..."], "thumbnail_variants": [{{"text": "...", "color": "..."}}, {{"text": "...", "color": "..."}}]}}"""

    msg = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=800,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = msg.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())


def print_weekly_report():
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table

    console = Console()
    summary = get_weekly_summary()
    underperformers = flag_underperformers()

    console.print(Panel.fit(
        f"[bold green]Weekly Channel Report[/bold green]\n"
        f"[cyan]Total Videos:[/cyan] {summary['total_videos_published']}\n"
        f"[cyan]Total Views:[/cyan] {summary['total_views']:,}\n"
        f"[cyan]AdSense Est.:[/cyan] ${summary['estimated_adsense_usd']:,.2f}\n"
        f"[cyan]Affiliate Est.:[/cyan] ${summary['estimated_affiliate_usd']:,.2f}\n"
        f"[bold yellow]Total Revenue Est.:[/bold yellow] ${summary['estimated_total_usd']:,.2f}\n"
        f"[cyan]Monthly Projection:[/cyan] ${summary['monthly_projection_usd']:,.2f}\n"
        f"[cyan]Avg CTR:[/cyan] {summary['avg_ctr_pct']:.2f}%\n"
        f"[cyan]Avg Watch Time:[/cyan] {summary['avg_watch_time_mins']:.1f} min",
        title="Finance Channel Analytics",
    ))

    if underperformers:
        table = Table(title="⚠️  Underperforming Videos (< 500 views in 7+ days)")
        table.add_column("Title")
        table.add_column("Views")
        table.add_column("CTR")
        for v in underperformers:
            table.add_row(
                (v.get("title") or "")[:50],
                str(v.get("views", 0)),
                f"{v.get('ctr', 0):.1%}",
            )
        console.print(table)


if __name__ == "__main__":
    summary = get_weekly_summary()
    print(json.dumps(summary, indent=2))
    underperformers = flag_underperformers()
    if underperformers:
        print(f"\n⚠️  {len(underperformers)} underperforming videos")

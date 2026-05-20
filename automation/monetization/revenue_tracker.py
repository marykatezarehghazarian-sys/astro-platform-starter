"""
Revenue tracking dashboard — AdSense estimates + affiliate performance.
Projected vs actual monthly revenue with alert thresholds.
"""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import database as db
from config import AFFILIATES

# Monetization benchmarks
MONTHLY_TARGET_USD = 5000.0
ADSENSE_RPM = 8.50          # Finance niche average RPM
AFFILIATE_CVRS = {           # Avg conversion rates & commission
    "robinhood": {"cvr": 0.02, "commission": 5.00},
    "nordvpn": {"cvr": 0.015, "commission": 35.00},
    "skillshare": {"cvr": 0.03, "commission": 7.00},
    "coinbase": {"cvr": 0.025, "commission": 10.00},
}


def project_monthly_revenue(
    avg_views_per_video: int = 5000,
    videos_per_month: int = 20,
    avg_affiliate_clicks_per_video: int = 100,
) -> dict:
    """Forward projection based on current averages."""
    monthly_views = avg_views_per_video * videos_per_month
    adsense = (monthly_views / 1000) * ADSENSE_RPM

    affiliate_total = 0
    affiliate_breakdown = {}
    for aff, meta in AFFILIATE_CVRS.items():
        if AFFILIATES.get(aff):
            monthly_clicks = avg_affiliate_clicks_per_video * videos_per_month * 0.25
            conversions = monthly_clicks * meta["cvr"]
            rev = conversions * meta["commission"]
            affiliate_breakdown[aff] = round(rev, 2)
            affiliate_total += rev

    total = adsense + affiliate_total
    return {
        "monthly_views": monthly_views,
        "adsense_usd": round(adsense, 2),
        "affiliate_usd": round(affiliate_total, 2),
        "affiliate_breakdown": affiliate_breakdown,
        "total_usd": round(total, 2),
        "target_usd": MONTHLY_TARGET_USD,
        "gap_usd": round(MONTHLY_TARGET_USD - total, 2),
        "on_track": total >= MONTHLY_TARGET_USD,
        "progress_pct": round((total / MONTHLY_TARGET_USD) * 100, 1),
    }


def get_actual_revenue_this_month() -> dict:
    """Pull actual revenue from DB for current calendar month."""
    month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0).isoformat()
    with db.get_conn() as conn:
        row = conn.execute(
            """SELECT SUM(revenue_usd) as adsense,
               COUNT(*) as videos,
               SUM(views) as views
               FROM videos
               WHERE status = 'published' AND published_at >= ?""",
            (month_start,),
        ).fetchone()

        aff_rows = conn.execute(
            """SELECT affiliate, SUM(revenue_usd) as rev, SUM(clicks) as clicks
               FROM affiliate_clicks
               WHERE recorded_at >= ?
               GROUP BY affiliate""",
            (month_start,),
        ).fetchall()

    adsense_actual = float(row["adsense"] or 0)
    affiliate_actual = {r["affiliate"]: {"revenue": float(r["rev"] or 0), "clicks": int(r["clicks"] or 0)}
                        for r in aff_rows}
    affiliate_total = sum(v["revenue"] for v in affiliate_actual.values())

    return {
        "month": datetime.utcnow().strftime("%B %Y"),
        "videos_published": int(row["videos"] or 0),
        "total_views": int(row["views"] or 0),
        "adsense_usd": round(adsense_actual, 2),
        "affiliate_usd": round(affiliate_total, 2),
        "affiliate_breakdown": affiliate_actual,
        "total_usd": round(adsense_actual + affiliate_total, 2),
        "target_usd": MONTHLY_TARGET_USD,
        "gap_usd": round(MONTHLY_TARGET_USD - (adsense_actual + affiliate_total), 2),
        "progress_pct": round(((adsense_actual + affiliate_total) / MONTHLY_TARGET_USD) * 100, 1),
    }


def record_affiliate_click(video_id: int, affiliate: str, clicks: int = 1,
                            conversions: int = 0, revenue: float = 0):
    with db.get_conn() as conn:
        conn.execute(
            """INSERT INTO affiliate_clicks (video_id, affiliate, clicks, conversions, revenue_usd)
               VALUES (?, ?, ?, ?, ?)""",
            (video_id, affiliate, clicks, conversions, revenue),
        )


def alert_underperforming_revenue():
    """Return alert if actual revenue is below 60% of pro-rated monthly target."""
    actual = get_actual_revenue_this_month()
    day_of_month = datetime.utcnow().day
    days_in_month = 30
    prorated_target = MONTHLY_TARGET_USD * (day_of_month / days_in_month)

    if actual["total_usd"] < prorated_target * 0.6:
        return {
            "alert": True,
            "message": f"⚠️  Revenue alert: ${actual['total_usd']:.2f} actual vs "
                       f"${prorated_target:.2f} pro-rated target ({day_of_month}/{days_in_month} days)",
            "action": "Review underperforming videos and boost affiliate CTAs in descriptions.",
        }
    return {"alert": False}


def print_weekly_report():
    from rich.console import Console
    from rich.panel import Panel
    from rich.progress import BarColumn, Progress, TextColumn

    console = Console()
    actual = get_actual_revenue_this_month()
    projection = project_monthly_revenue()

    console.print(Panel.fit(
        f"[bold]Month:[/bold] {actual['month']}\n\n"
        f"[green]✅ Actual Revenue[/green]\n"
        f"  AdSense:   ${actual['adsense_usd']:>8,.2f}\n"
        f"  Affiliate: ${actual['affiliate_usd']:>8,.2f}\n"
        f"  [bold]TOTAL:     ${actual['total_usd']:>8,.2f}[/bold]  ({actual['progress_pct']:.1f}% of ${MONTHLY_TARGET_USD:,.0f} target)\n\n"
        f"[cyan]📈 Full-Month Projection[/cyan]\n"
        f"  AdSense:   ${projection['adsense_usd']:>8,.2f}\n"
        f"  Affiliate: ${projection['affiliate_usd']:>8,.2f}\n"
        f"  [bold]TOTAL:     ${projection['total_usd']:>8,.2f}[/bold]  "
        f"({'✅ On track' if projection['on_track'] else '❌ Behind — $' + str(projection['gap_usd']) + ' gap'})",
        title="💰 Revenue Dashboard",
        border_style="green" if actual["progress_pct"] >= 60 else "red",
    ))

    alert = alert_underperforming_revenue()
    if alert.get("alert"):
        console.print(f"\n[bold red]{alert['message']}[/bold red]")
        console.print(f"[yellow]Suggested action: {alert['action']}[/yellow]")


if __name__ == "__main__":
    proj = project_monthly_revenue(avg_views_per_video=5000, videos_per_month=20)
    print("\n📊 Revenue Projection:")
    print(json.dumps(proj, indent=2))

    actual = get_actual_revenue_this_month()
    print("\n💰 Actual This Month:")
    print(json.dumps(actual, indent=2))

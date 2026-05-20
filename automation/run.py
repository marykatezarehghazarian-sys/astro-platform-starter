"""
CLI entry point for the YouTube Finance Automation System.
Usage: python run.py [command] [options]
"""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

try:
    import typer
    from rich.console import Console
    from rich.panel import Panel
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False
    print("Install UI deps: pip install typer rich")
    sys.exit(1)

app = typer.Typer(name="yt-finance", help="YouTube Finance Channel Automation")
console = Console()


@app.command()
def generate(
    count: int = typer.Option(5, "--count", "-n", help="Number of topics to generate"),
    save: bool = typer.Option(False, "--save", help="Save topics to DB"),
):
    """Generate video topic ideas for the finance channel."""
    from content.topic_generator import generate_topics
    console.print("[bold cyan]Generating topics...[/bold cyan]")
    topics = generate_topics(count)

    for i, t in enumerate(topics, 1):
        console.print(Panel(
            f"[bold]{t['title']}[/bold]\n\n"
            f"[cyan]Hook:[/cyan] {t['hook']}\n"
            f"[cyan]Emotion:[/cyan] {t['target_emotion']} | "
            f"[cyan]Volume:[/cyan] {t['estimated_monthly_searches']} | "
            f"[cyan]Affiliate:[/cyan] {t['affiliate_fit']}\n"
            f"[cyan]Thumbnail:[/cyan] {t['thumbnail_text']}",
            title=f"Topic {i}",
        ))

    if save:
        import database as db
        for t in topics:
            db.upsert_video({"topic": t["title"], "title": t["title"], "status": "pending", "tags": "[]"})
        console.print(f"[green]✅ {len(topics)} topics saved to database.[/green]")


@app.command()
def script(
    title: str = typer.Argument(..., help="Video title to write script for"),
    save: bool = typer.Option(True, "--save/--no-save", help="Save script to file"),
):
    """Write a full video script for a given title."""
    from content.script_writer import write_script, save_script
    from config import SCRIPTS_DIR

    console.print(f"[bold cyan]Writing script for:[/bold cyan] {title}")
    topic = {"title": title, "hook": "", "target_emotion": "curiosity"}
    script_data = write_script(topic)

    console.print(f"[green]✅ Script complete:[/green] {script_data['word_count']} words, "
                  f"~{script_data['estimated_duration_mins']:.1f} minutes")
    console.print(f"\n[bold]Hook:[/bold]\n{script_data['sections']['hook'][:300]}\n")

    if save:
        path = save_script(script_data, SCRIPTS_DIR)
        console.print(f"[dim]Saved: {path}[/dim]")


@app.command()
def produce(
    video_id: int = typer.Argument(..., help="Video ID from database"),
):
    """Run production stage (TTS + footage + video assembly) for a video."""
    from pipeline import run_production_stage
    console.print(f"[bold cyan]Producing video #{video_id}...[/bold cyan]")
    result = run_production_stage(video_id)
    console.print(f"[green]✅ Video ready:[/green] {result['video_path']}")


@app.command()
def upload(
    video_id: int = typer.Argument(..., help="Video ID from database"),
    privacy: str = typer.Option("private", "--privacy", "-p", help="private|unlisted|public"),
):
    """Upload a produced video to YouTube."""
    from pipeline import run_upload_stage
    console.print(f"[bold cyan]Uploading video #{video_id}...[/bold cyan]")
    result = run_upload_stage(video_id, privacy=privacy)
    console.print(f"[green]✅ Uploaded:[/green] {result['youtube_url']}")


@app.command()
def full(
    title: str = typer.Argument(..., help="Video title — runs the full pipeline"),
    privacy: str = typer.Option("private", "--privacy", help="YouTube privacy status"),
):
    """Run the complete pipeline for a new video: script → produce → upload."""
    from pipeline import run_full_pipeline
    result = run_full_pipeline({"title": title})
    console.print(f"[bold green]🎉 Pipeline complete![/bold green]")
    console.print(f"YouTube: {result.get('youtube_url', 'not uploaded')}")


@app.command()
def calendar(
    weeks: int = typer.Option(1, "--weeks", "-w", help="Number of weeks to schedule"),
):
    """Generate and display the content calendar."""
    from content.topic_generator import generate_weekly_calendar
    from publishing.content_calendar import add_week, print_calendar
    import database as db

    for _ in range(weeks):
        topics = generate_weekly_calendar()
        scheduled = add_week(topics)
        for t in scheduled:
            db.upsert_video({
                "topic": t["title"], "title": t["title"],
                "status": "pending", "tags": "[]",
                "scheduled_at": t.get("scheduled_at", ""),
            })

    console.print(f"[green]✅ {weeks} week(s) of content scheduled.[/green]\n")
    print_calendar()


@app.command()
def analytics():
    """Show channel analytics and revenue dashboard."""
    from growth.analytics_tracker import print_weekly_report
    from monetization.revenue_tracker import print_weekly_report as rev_report
    print_weekly_report()
    rev_report()


@app.command()
def status():
    """Show current pipeline queue status."""
    from publishing.content_calendar import get_queue_depth, print_calendar
    queue = get_queue_depth()

    console.print(Panel(
        "\n".join([f"  [cyan]{k.ljust(12)}[/cyan] {v}" for k, v in queue.items()]),
        title="Pipeline Queue",
    ))
    print_calendar()


@app.command()
def scheduler():
    """Start the automated background scheduler."""
    from publishing.scheduler import start_scheduler
    console.print("[bold green]Starting scheduler...[/bold green]")
    start_scheduler()


@app.command()
def community():
    """Generate community post ideas for the week."""
    from growth.community_manager import generate_community_posts
    posts = generate_community_posts()
    for p in posts:
        console.print(Panel(
            p["content"] + (f"\n\nOptions: {p['poll_options']}" if p.get("poll_options") else ""),
            title=f"[{p['type'].upper()}] #{p.get('db_id', '?')}",
        ))


@app.command()
def revenue():
    """Show revenue projections and actual earnings."""
    from monetization.revenue_tracker import print_weekly_report, project_monthly_revenue
    print_weekly_report()

    console.print("\n[bold]Projection at scale:[/bold]")
    for avg_views in [1000, 5000, 15000, 50000]:
        proj = project_monthly_revenue(avg_views_per_video=avg_views)
        icon = "✅" if proj["on_track"] else "❌"
        console.print(
            f"  {icon} {avg_views:>6,} views/video → "
            f"${proj['total_usd']:>8,.2f}/month "
            f"({proj['progress_pct']:.0f}% of $5K target)"
        )


if __name__ == "__main__":
    app()

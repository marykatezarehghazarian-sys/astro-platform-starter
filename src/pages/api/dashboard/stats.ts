import type { APIRoute } from 'astro';
import path from 'path';
import Database from 'better-sqlite3';

const DB_PATH = path.join(process.cwd(), 'automation', 'data', 'channel.db');

function getDb() {
  try {
    const db = new Database(DB_PATH, { readonly: true });
    db.pragma('journal_mode = WAL');
    return db;
  } catch {
    return null;
  }
}

const MONTHLY_TARGET = 5000;
const RPM = 8.5;

export const GET: APIRoute = async () => {
  const db = getDb();

  let videos: any[] = [];
  let queue: Record<string, number> = { pending: 0, scripted: 0, produced: 0, scheduled: 0, published: 0, failed: 0 };
  let summary = { total_views: 0, avg_ctr_pct: 0, avg_watch_time_mins: 0, total_videos: 0 };
  let actual = { total_usd: 0, adsense_usd: 0, affiliate_usd: 0, videos_published: 0, progress_pct: 0, total_views: 0, month: '' };
  let projected = { total_usd: 0, adsense_usd: 0, affiliate_usd: 0 };
  let underperformers: any[] = [];

  if (db) {
    try {
      videos = db.prepare('SELECT * FROM videos ORDER BY created_at DESC LIMIT 50').all() as any[];

      for (const s of Object.keys(queue)) {
        const row = db.prepare('SELECT COUNT(*) as n FROM videos WHERE status = ?').get(s) as any;
        queue[s] = row?.n ?? 0;
      }

      const sumRow = db.prepare(`
        SELECT COUNT(*) as total_videos, SUM(views) as total_views,
               AVG(ctr) as avg_ctr, AVG(watch_time_mins) as avg_watch_time
        FROM videos WHERE status = 'published'
      `).get() as any;

      if (sumRow) {
        summary = {
          total_videos: sumRow.total_videos ?? 0,
          total_views: sumRow.total_views ?? 0,
          avg_ctr_pct: ((sumRow.avg_ctr ?? 0) * 100),
          avg_watch_time_mins: sumRow.avg_watch_time ?? 0,
        };
      }

      const monthStart = new Date();
      monthStart.setDate(1);
      monthStart.setHours(0, 0, 0, 0);

      const monthRow = db.prepare(`
        SELECT SUM(revenue_usd) as adsense, COUNT(*) as videos, SUM(views) as views
        FROM videos WHERE status = 'published' AND published_at >= ?
      `).get(monthStart.toISOString()) as any;

      const adsenseActual = monthRow?.adsense ?? 0;
      const videosPublished = monthRow?.videos ?? 0;
      const totalViews = monthRow?.views ?? 0;
      const totalActual = adsenseActual;
      const progress = Math.min((totalActual / MONTHLY_TARGET) * 100, 999);

      actual = {
        month: monthStart.toLocaleDateString('en-US', { month: 'long', year: 'numeric' }),
        total_usd: parseFloat(totalActual.toFixed(2)),
        adsense_usd: parseFloat(adsenseActual.toFixed(2)),
        affiliate_usd: 0,
        videos_published: videosPublished,
        total_views: totalViews,
        progress_pct: parseFloat(progress.toFixed(1)),
      };

      const avgViews = (summary.total_views || 0) / Math.max(summary.total_videos || 1, 1);
      const projAdsense = (avgViews * 20 / 1000) * RPM;
      const projAffiliate = avgViews * 20 * 0.001 * 18;
      projected = {
        adsense_usd: parseFloat(projAdsense.toFixed(2)),
        affiliate_usd: parseFloat(projAffiliate.toFixed(2)),
        total_usd: parseFloat((projAdsense + projAffiliate).toFixed(2)),
      };

      const sevenDaysAgo = new Date(Date.now() - 7 * 24 * 60 * 60 * 1000).toISOString();
      underperformers = db.prepare(`
        SELECT * FROM videos WHERE status = 'published'
        AND published_at < ? AND views < 500
        ORDER BY views ASC LIMIT 10
      `).all(sevenDaysAgo) as any[];

    } catch (e) {
      console.error('DB error:', e);
    } finally {
      db.close();
    }
  }

  return new Response(JSON.stringify({
    videos,
    queue,
    summary,
    actual,
    projected,
    underperformers,
  }), {
    headers: { 'Content-Type': 'application/json' },
  });
};

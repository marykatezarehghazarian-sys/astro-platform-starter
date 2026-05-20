import type { APIRoute } from 'astro';
import { execFile } from 'child_process';
import path from 'path';
import { promisify } from 'util';

const execFileAsync = promisify(execFile);
const AUTOMATION_DIR = path.join(process.cwd(), 'automation');

async function runPython(args: string[]): Promise<{ stdout: string; stderr: string }> {
  try {
    const result = await execFileAsync('python3', [path.join(AUTOMATION_DIR, 'run.py'), ...args], {
      cwd: AUTOMATION_DIR,
      timeout: 120000,
      env: { ...process.env },
    });
    return result;
  } catch (err: any) {
    return { stdout: err.stdout ?? '', stderr: err.stderr ?? String(err) };
  }
}

export const POST: APIRoute = async ({ request }) => {
  let body: any = {};
  try {
    body = await request.json();
  } catch {
    return new Response(JSON.stringify({ error: 'Invalid JSON' }), { status: 400 });
  }

  const { action, video_id, title } = body;

  switch (action) {
    case 'generate': {
      const { stdout, stderr } = await runPython(['generate', '--count', '5', '--save']);
      return new Response(JSON.stringify({
        message: 'Topics generated and saved to queue.',
        output: stdout || stderr,
      }));
    }

    case 'calendar': {
      const { stdout, stderr } = await runPython(['calendar', '--weeks', '1']);
      return new Response(JSON.stringify({
        message: 'Weekly calendar generated.',
        output: stdout || stderr,
      }));
    }

    case 'produce': {
      if (!video_id) return new Response(JSON.stringify({ error: 'video_id required' }), { status: 400 });
      const { stdout, stderr } = await runPython(['produce', String(video_id)]);
      return new Response(JSON.stringify({
        message: `Production started for video #${video_id}`,
        output: stdout || stderr,
      }));
    }

    case 'upload': {
      if (!video_id) return new Response(JSON.stringify({ error: 'video_id required' }), { status: 400 });
      const { stdout, stderr } = await runPython(['upload', String(video_id), '--privacy', 'private']);
      return new Response(JSON.stringify({
        message: `Upload started for video #${video_id}`,
        output: stdout || stderr,
      }));
    }

    case 'add_video': {
      if (!title) return new Response(JSON.stringify({ error: 'title required' }), { status: 400 });
      // Directly insert via sqlite
      try {
        const Database = (await import('better-sqlite3')).default;
        const dbPath = path.join(AUTOMATION_DIR, 'data', 'channel.db');
        const db = new Database(dbPath);
        db.prepare(
          "INSERT INTO videos (topic, title, status, tags) VALUES (?, ?, 'pending', '[]')"
        ).run(title, title);
        db.close();
        return new Response(JSON.stringify({ message: `Video "${title}" added to queue.` }));
      } catch (e) {
        return new Response(JSON.stringify({ error: String(e) }), { status: 500 });
      }
    }

    case 'community': {
      const { stdout, stderr } = await runPython(['community']);
      return new Response(JSON.stringify({
        message: 'Community posts generated.',
        output: stdout || stderr,
      }));
    }

    case 'analytics': {
      const { stdout, stderr } = await runPython(['analytics']);
      return new Response(JSON.stringify({
        message: 'Analytics refreshed.',
        output: stdout || stderr,
      }));
    }

    default:
      return new Response(JSON.stringify({ error: `Unknown action: ${action}` }), { status: 400 });
  }
};

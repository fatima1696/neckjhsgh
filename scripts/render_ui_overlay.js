import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.dirname(__dirname);

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
};

function parseArgs() {
  const args = process.argv.slice(2);
  const out = { timeline: '', outDir: '', quality: 'hd' };
  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--timeline') out.timeline = args[++i];
    else if (args[i] === '--out-dir') out.outDir = args[++i];
    else if (args[i] === '--quality') out.quality = args[++i];
  }
  if (!out.timeline || !out.outDir) {
    throw new Error('Usage: node scripts/render_ui_overlay.js --timeline <path> --out-dir <dir> --quality <preview|hd>');
  }
  return out;
}

function startStaticServer(rootDir) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const urlPath = decodeURIComponent((req.url || '/').split('?')[0]);
      const safePath = path.normalize(path.join(rootDir, urlPath === '/' ? '/index.html' : urlPath));
      if (!safePath.startsWith(rootDir)) {
        res.writeHead(403); res.end('Forbidden'); return;
      }
      fs.readFile(safePath, (err, data) => {
        if (err) { res.writeHead(404); res.end('Not found'); return; }
        res.writeHead(200, { 'Content-Type': MIME[path.extname(safePath)] || 'application/octet-stream' });
        res.end(data);
      });
    });
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => resolve({ server, url: `http://127.0.0.1:${server.address().port}` }));
  });
}

async function pipeFrames(fps, outPath, ffmpegExtraArgs, totalFrames, renderFn, omitBg = false) {
  const ffmpeg = spawn(
    'ffmpeg',
    ['-y', '-f', 'image2pipe', '-vcodec', 'png', '-framerate', String(fps), '-i', '-', ...ffmpegExtraArgs, outPath],
    { stdio: ['pipe', 'inherit', 'inherit'] }
  );
  const done = new Promise((res, rej) => {
    ffmpeg.on('error', rej);
    ffmpeg.on('close', (c) => (c === 0 ? res() : rej(new Error(`FFmpeg exited ${c}`))));
  });

  for (let f = 0; f < totalFrames; f++) {
    const pngBuf = await renderFn(f, omitBg);
    if (!ffmpeg.stdin.write(pngBuf)) {
      await new Promise((r) => ffmpeg.stdin.once('drain', r));
    }
    if (f % 60 === 0 || f === totalFrames - 1) {
      console.log(`[playwright] ${path.basename(outPath)}: ${f + 1}/${totalFrames}`);
    }
  }
  ffmpeg.stdin.end();
  await done;
}

async function main() {
  const { timeline: tlPath, outDir, quality } = parseArgs();
  const tl = JSON.parse(fs.readFileSync(tlPath, 'utf8'));
  const fps = tl.meta.fps;
  const scaleFilter = quality === 'preview' ? ['-vf', 'scale=540:960'] : [];

  fs.mkdirSync(outDir, { recursive: true });
  const { server, url } = await startStaticServer(path.join(ROOT, 'ui'));

  const browser = await chromium.launch({
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--font-render-hinting=none'],
  });

  try {
    const context = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
    const page = await context.newPage();
    await page.goto(`${url}/index.html`, { waitUntil: 'load' });
    await page.evaluate((data) => window.initTimeline(data), tl);
    await page.waitForFunction(() => window.__READY__ === true);

    // 1. Render all dedicated Playwright 2D editorial shots
    for (const sh of tl.shots) {
      if (sh.engine !== 'playwright') continue;
      const shotOut = path.join(outDir, `shot_${String(sh.index).padStart(2, '0')}.mp4`);
      console.log(`[playwright] Rendering 2D shot ${sh.index} (${sh.scene}): ${sh.frame_count} frames`);
      await pipeFrames(
        fps,
        shotOut,
        [...scaleFilter, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-preset', 'veryfast', '-crf', '14', '-g', String(fps), '-movflags', '+faststart'],
        sh.frame_count,
        async (f) => {
          await page.evaluate(
            ([sc, lf, tot, r]) => window.renderShotFrame(sc, lf, tot, r),
            [sh.scene, f, sh.frame_count, fps]
          );
          return page.screenshot({ type: 'png', omitBackground: false });
        }
      );
    }

    // 2. Render transparent RGBA caption + progress + badge overlay across full timeline
    const overlayOut = path.join(outDir, 'ui_overlay.mov');
    console.log(`[playwright] Rendering transparent UI/Caption overlay: ${tl.meta.total_frames} frames`);
    await pipeFrames(
      fps,
      overlayOut,
      [...scaleFilter, '-c:v', 'qtrle', '-pix_fmt', 'argb'],
      tl.meta.total_frames,
      async (f) => {
        await page.evaluate((idx) => window.renderOverlayFrame(idx), f);
        return page.screenshot({ type: 'png', omitBackground: true });
      },
      true
    );
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

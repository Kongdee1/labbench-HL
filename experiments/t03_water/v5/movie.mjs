// Record the actual offline interface, including its feedback and simulated clock.
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { pathToFileURL } from 'node:url';
const browser = await chromium.launch({ channel: 'chrome', args: ['--enable-unsafe-swiftshader'] });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(pathToFileURL('index.html').href);
  const fps = 20,
    speed = 3;
  const ff = spawn(
    'ffmpeg',
    [
      '-hide_banner',
      '-loglevel',
      'error',
      '-n',
      '-f',
      'image2pipe',
      '-vcodec',
      'mjpeg',
      '-r',
      String(fps),
      '-i',
      'pipe:0',
      '-an',
      '-c:v',
      'libx264',
      '-pix_fmt',
      'yuv420p',
      '-crf',
      '16',
      '-movflags',
      '+faststart',
      process.argv[2] || 'transfer.mp4',
    ],
    { stdio: ['pipe', 'inherit', 'inherit'] },
  );
  const done = once(ff, 'close');
  for (const id of [0, 3, 4]) {
    const duration = await page.evaluate((i) => {
      station.choose(i);
      if (i === 4) {
        const fault = document.getElementById('fault');
        fault.value = 'dirty';
        fault.dispatchEvent(new Event('input'));
      }
      document.querySelector('#speed').value = '3×';
      return station.plan.end;
    }, id);
    const n = Math.ceil((duration * fps) / speed);
    for (let k = 0; k <= n; k++) {
      await page.evaluate((t) => station.seek(t), (k * speed) / fps);
      const data = await page.screenshot({ type: 'jpeg', quality: 96 });
      const hold = k === n ? fps * 1.5 : k === 0 ? fps * 0.7 : 1;
      for (let j = 0; j < hold; j++) if (!ff.stdin.write(data)) await once(ff.stdin, 'drain');
      if (k % 80 === 0) console.log({ id, k, n });
    }
  }
  ff.stdin.end();
  if ((await done)[0] !== 0) throw Error('Video export failed');
} finally {
  await browser.close();
}

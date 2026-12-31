// Browser regression checks, followed by a four-view plate of WebGL renders.
import { chromium } from 'playwright';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const browser = await chromium.launch({ channel: 'chrome', args: ['--enable-unsafe-swiftshader'] });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(pathToFileURL('index.html').href);
  await page.waitForFunction(() => window.station !== undefined, null, { timeout: 5000 });
  for (let i = 0; i < 6; i++) {
    await page.locator('#materials button').nth(i).click();
    assert.equal(await page.inputValue('#vessel'), i < 3 ? 'ep' : 'cup');
    for (const step of [0, 1, 2, 3, 4, 5, 6, 7]) {
      await page.locator('#steps button').nth(step).click();
      assert.equal(
        await page.locator('#steps .on').textContent(),
        ['换头', '取样', '转移', '分配', '双称', i < 3 ? '清退' : '关阀', '归位', '核验'][step],
      );
    }
    assert.match(await page.innerText('#audit'), /通过/);
  }
  await page.click('#record');
  assert.match(await page.innerText('#log'), /按净重补加/);
  const download = page.waitForEvent('download');
  await page.click('#export');
  const log = JSON.parse(readFileSync(await (await download).path()));
  assert.equal(log.verified, true);
  assert.equal(log.completed.at(-1).kind, 'finish');
  await page.click('#close');
  for (const fault of ['dirty', 'prior', 'wrong', 'drift', 'blocked', 'fine', 'spill']) {
    await page.selectOption('#fault', fault);
    await page.locator('#steps button').last().click();
    assert.match(await page.innerText('#audit'), /已隔离/);
  }
  for (const fault of ['purge', 'unsealed']) {
    await page.selectOption('#fault', fault);
    await page.locator('#steps button').last().click();
    assert.match(await page.innerText('#audit'), /已隔离/);
  }
  await page.locator('#materials button').nth(2).click();
  await page.locator('#steps button').nth(1).click();
  assert.match(await page.innerText('#process'), /活塞限速/);
  assert.equal(await page.evaluate(() => station.plan.pd), true);
  if (process.env.D) await page.screenshot({ path: process.env.D + '/glycerol.png' });
  await page.click('#pair');
  assert.match(await page.innerText('#info'), /L2 正位移/);
  if (process.env.D) await page.screenshot({ path: process.env.D + '/pair.png' });
  await page.click('#swap');
  assert.equal(await page.evaluate(() => station.plan.slot), 0);
  await page.selectOption('#head', 'pd');
  await page.fill('#target', '100');
  assert.ok(await page.isDisabled('#run'));
  await page.fill('#target', '500');
  await page.selectOption('#fault', 'grip');
  await page.locator('#steps button').last().click();
  assert.match(await page.innerText('#action'), /活塞未夹紧/);
  await page.selectOption('#fault', 'restrict');
  await page.locator('#steps button').last().click();
  assert.match(await page.innerText('#action'), /负压超限/);
  await page.selectOption('#fault', 'blind');
  await page.locator('#steps button').last().click();
  assert.match(await page.innerText('#audit'), /误放行/);
  await page.click('#batch');
  await page.evaluate(() => {
    station.seek(station.plan.end - 0.04);
    document.querySelector('#play').click();
  });
  await page.waitForFunction(() => station.plan.c.id === 1);
  assert.equal(await page.evaluate(() => station.plan.startTips), 1);
  await page.click('#batch');
  await page.click('#spec');
  await page.click('#close');
  await page.locator('#materials button').first().click();
  await page.fill('#target', '1600');
  assert.ok(await page.isDisabled('#run'));
  await page.selectOption('#vessel', 'cup');
  assert.ok(await page.isEnabled('#run'));
  await page.fill('#rho', '1.2');
  await page.fill('#prop', '230');
  assert.equal(await page.evaluate(() => station.plan.c.prop), 230);
  await page.click('#run');
  await page.waitForFunction(() => +document.querySelector('#seek').value > 0.15);
  await page.click('#play');
  await page.click('#reset');
  assert.equal(await page.inputValue('#seek'), '0');
  await page.click('#defaults');
  await page.setViewportSize({ width: 390, height: 844 });
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.locator('#steps button').nth(3).click();
  if (process.env.D) await page.screenshot({ path: process.env.D + '/phone.png', fullPage: true });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.evaluate(() => {
    station.choose(0);
    window.scrollTo(0, 0);
  });
  await page.locator('#steps button').nth(3).click();
  if (process.env.D) await page.screenshot({ path: process.env.D + '/water.png' });
  await page.setViewportSize({ width: 1280, height: 870 });
  const frames = [];
  for (const [i, k, v, heading] of [
    ['air', 1, 'auto', 'L1 空气置换 · 过滤枪头慢吸'],
    ['pd', 1, 'auto', 'L2 正位移 · 活塞与甘油直接接触'],
    ['pd', 0, 'auto', '独立工具位 · 核验身份后锁紧 L2'],
    ['pd', 3, 'auto', '分配至 EP 管 · 固定天平反馈净重'],
  ]) {
    const src = await page.evaluate(
      ([i, k, v]) => {
        station.choose(2);
        const head = document.getElementById('head');
        head.value = i;
        head.dispatchEvent(new Event('input'));
        station.view(v);
        document.querySelectorAll('#steps button')[k].click();
        return document.querySelector('canvas').toDataURL();
      },
      [i, k, v],
    );
    frames.push('<figure><img src="' + src + '"><figcaption>' + heading + '</figcaption></figure>');
  }
  const plate = await browser.newPage({ viewport: { width: 1920, height: 1500 } });
  await plate.setContent(
    '<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#f5f6f9;font:32px "PingFang SC",sans-serif;color:#242633}main{padding:38px;display:grid;grid-template-columns:1fr 1fr;gap:20px}figure{margin:0;position:relative;background:radial-gradient(ellipse at 44% 38%,#fcfdfa,#dce6e9 80%,#cedade);overflow:hidden;border-radius:12px}img{width:100%;display:block}figcaption{padding:18px 24px;font-weight:500;background:white;border-top:1px solid #BDC1CD}header{font:600 45px "Songti SC",serif;grid-column:span 2;padding:0 0 10px}span{float:right;font:30px Menlo,monospace;color:#565e72}b{color:#A6473B;font:30px Menlo,monospace}</style><main><header><span>LabBench-HL　 /　 T03 V5.2</span>甘油双头对照　·　500 mg 仿真</header>' +
      frames.join('') +
      '</main>',
  );
  await plate.locator('main').screenshot({ path: process.argv[2] || 'preview.png' });
  assert.deepEqual(errors, []);
  console.log('All controls, presets, desktop and mobile checks passed.');
} finally {
  await browser.close();
}

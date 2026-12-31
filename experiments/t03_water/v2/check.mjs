// Exercise the offline artifact, including aborts with no transfer or waste phase.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {chromium} from 'playwright';

const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']});
try {
  const page=await browser.newPage({viewport:{width:1440,height:900}});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
  const runs=JSON.parse(readFileSync('traces.json'));
  await page.goto(pathToFileURL('water-station.html').href+'?capture=1');
  const dual='reference' in runs[0].frames[0];
  assert.equal(await page.locator('#profile option').count(),dual?13:9);
  for(const run of runs){
    await page.selectOption('#profile',run.scenario);
    await page.locator('#cases button').filter({hasText:new RegExp('^'+run.rule+' ')}).click();
    const end=run.frames.at(-1);
    if(dual&&run.checks.length){
      await page.locator('#compare').click();
      const first=run.checks[0];
      assert.equal(Number(await page.locator('#seek').inputValue()),first.k);
      assert.equal(await page.locator('#weight').textContent(),(first.main/1000).toLocaleString('en-US'));
      const label=await page.locator('#reference').textContent();
      assert.equal(label,first.ref==null?'信号缺失':'稳定 '+(first.ref/1000).toLocaleString('en-US')+' mg');
    }
    const actual=await page.evaluate(()=>{
      const bar=document.querySelector('#seek');
      for(const b of document.querySelectorAll('#phases button:enabled'))b.click();
      bar.value=bar.max;
      bar.dispatchEvent(new Event('input'));
      return ['step','weight','waste'].map(id=>document.getElementById(id).textContent);
    });
    const title=!run.failures.length?'交付合格':run.decision==='candidate'?'控制器误放行':'交付未通过';
    assert.deepEqual(actual,[title,(end.reading/1000).toLocaleString('en-US'),(end.waste/1000).toFixed(1)+' mg']);
  }
  assert(await page.evaluate(i=>window.seekFrame(0,i),runs.findIndex(r=>r.scenario==='over'&&r.recovery)));
  for(const width of [1440,1024,768,390,320]){
    await page.setViewportSize({width,height:900});
    await page.getByRole('button',{name:'回吸',exact:true}).click();
    await page.locator('#views button').last().click();
    assert.equal(await page.locator('#step').textContent(),'回到 B1 液面');
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),String(width));
  }
  assert.deepEqual(errors,[]);
  console.log('Verified',runs.length,'offline replays, controls and 5 viewport widths.');
} finally {
  await browser.close();
}

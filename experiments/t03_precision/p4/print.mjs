import {execFileSync} from "node:child_process";
import {chromium} from '../../t03_water/node_modules/playwright/index.mjs';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {mkdirSync,existsSync} from 'node:fs';
const browser=await chromium.launch({channel:'chrome'});
try{
 const page=await browser.newPage({viewport:{width:1380,height:960}});
 page.on('pageerror',e=>{throw e});
 await page.goto(pathToFileURL('index.html').href);
 await page.evaluate(async()=>{await document.fonts.ready;await document.querySelector('#rgb').decode();await document.querySelector('#side').decode()});
 const check=await page.evaluate(()=>{
   const items=[...document.querySelectorAll('details')];
   for(const x of items)x.querySelector('summary').click();
   if(items.some(x=>x.open))throw Error("collapse");
   for(const a of document.querySelectorAll('aside a'))a.click();
   if(items.some(x=>!x.open))throw Error("expand");
   const menu=document.querySelector('#menu');
   menu.click();if(!document.body.classList.contains('hide'))throw Error('menu');menu.click();
   return items.length;
 });
 const links=await page.locator('a').evaluateAll(all=>all.map(a=>a.href));
 for(const link of links){
   const url=new URL(link);
   if(!existsSync(fileURLToPath(url)))throw Error(link);
   if(url.hash && !(await page.locator(url.hash).count()))throw Error(link);
 }
 console.log('verified links',links.length);
 let count=0;
 const countCases=await page.locator('#example option').count();
 for(let i=0;i<countCases;i++){
    await page.selectOption('#example',String(i));
    if(await page.locator('#prev').isEnabled()){await page.locator('#prev').click();await page.locator('#next').click()}
    count+=await page.evaluate(async()=>{
      const slider=document.querySelector('#seek');
      for(let i=0;i<=+slider.max;i++){
        slider.value=i;slider.dispatchEvent(new Event("input"));
        await Promise.all(['#rgb','#side','#fine','#ref','#refB'].map(selector=>document.querySelector(selector).decode()));
        if(document.querySelector('#log').innerText.includes('NaN'))throw Error('missing value');
      }
      return +slider.max+1;
    });
 }
 console.log('sections',check,'tested all',countCases,'replays; frames',count);
 await page.selectOption('#example','0');
 await page.evaluate(()=>{document.querySelector('aside a').click();scrollTo(0,0)});
 if(process.env.PREVIEW)await page.screenshot({path:process.env.PREVIEW+'/web.png'});
 await page.setViewportSize({width:390,height:844});await page.reload();
 if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error('mobile overflow');
 await page.setViewportSize({width:1380,height:960});await page.reload();
 await page.evaluate(async()=>{
   await document.fonts.ready;await document.querySelector('#rgb').decode();await document.querySelector('#side').decode();
 });
 mkdirSync('output/pdf',{recursive:true});
 await page.pdf({path:'output/pdf/T03-P4.pdf',preferCSSPageSize:true,printBackground:true,outline:true});
}finally{await browser.close()}
execFileSync(process.env.PDF_PYTHON||'python3',['pdf_links.py'],{stdio:'inherit'});

import {chromium} from '../t03_water/node_modules/playwright/index.mjs';
import {pathToFileURL} from 'node:url';
import {mkdirSync} from 'node:fs';
const browser=await chromium.launch({channel:'chrome'});
try{
 const page=await browser.newPage({viewport:{width:1380,height:960}});
 page.on('pageerror',e=>{throw e});
 await page.goto(pathToFileURL('index.html').href);
 await page.evaluate(async()=>{await document.fonts.ready;await document.querySelector('#rgb').decode()});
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
 for(let i=0;i<14;i++){
    await page.selectOption('#example',String(i));
    await page.locator('#prev').click();await page.locator('#next').click();
    await page.evaluate(()=>document.querySelector('#rgb').decode());
 }
 console.log('sections',check,'tested all 14 replay controls');
 await page.selectOption('#example','5');
 await page.evaluate(()=>{document.querySelector('aside a').click();scrollTo(0,0)});
 if(process.env.PREVIEW)await page.screenshot({path:process.env.PREVIEW+'/web.png'});
 await page.setViewportSize({width:390,height:844});await page.reload();
 if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error('mobile overflow');
 await page.setViewportSize({width:1380,height:960});await page.reload();
 await page.evaluate(async()=>{
   await document.fonts.ready;await document.querySelector('#rgb').decode();
   for(const link of document.querySelectorAll('main a[href]')){
     if(link.protocol==='file:'&&!link.getAttribute('href').startsWith('#'))link.removeAttribute('href')
   }
 });
 mkdirSync('output/pdf',{recursive:true});
 await page.pdf({path:'output/pdf/T03-P1.pdf',preferCSSPageSize:true,printBackground:true,outline:true});
}finally{await browser.close()}

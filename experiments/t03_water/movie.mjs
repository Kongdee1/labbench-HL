// Deterministic export from the same offline file used by the interactive viewer.
import { chromium } from "playwright";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const browser = await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']});
try{
  const page = await browser.newPage({viewport:{width:1440,height:900}});
  const runs = JSON.parse(readFileSync('traces.json'));
  const which = Number(process.argv[2]||0);
  const run = runs[which];
  const file = 'water-'+run.scenario+'.mp4';
  await page.goto(pathToFileURL('water-station.html').href+'?capture=1');
  if(!await page.evaluate(()=>window.seekFrame(0)))throw Error("WebGL unavailable");
  const ff = spawn("ffmpeg",["-hide_banner","-loglevel","error","-n","-f","image2pipe","-vcodec","mjpeg","-r",String(run.hz/2),"-i","pipe:0","-an","-c:v","libx264","-pix_fmt","yuv420p","-crf","16","-movflags","+faststart",file],{stdio:["pipe","inherit","inherit"]});
  const done = once(ff,"close");
  for(let k=0;k<run.frames.length;k+=2) {
    await page.evaluate(([k,i])=>window.seekFrame(k,i),[k,which]);
    const data=await page.screenshot({type:"jpeg",quality:97});
    if(!ff.stdin.write(data))await once(ff.stdin,"drain");
    if(k%200===0)console.log(k,run.frames.length);
  }
  ff.stdin.end();
  if((await done)[0]!==0)throw Error("Export failed");
  console.log(file);
}finally{await browser.close()}

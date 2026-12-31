import {resolve} from 'node:path';
import {build} from 'esbuild';
import {readFileSync,writeFileSync} from 'node:fs';
const read=path=>readFileSync(path,'utf8');
const dual=process.argv.includes('--dual');
const bundle=await build({entryPoints:['../v2/player.js'],bundle:true,minify:true,write:false,
  format:"iife",target:"es2020",plugins:[{
    name:"pack-frames",setup(api){
      api.onResolve({filter:/traces\.json$/},()=>({path:resolve('traces.json')}));
      api.onLoad({filter:/traces\.json$/},({path})=>{
        const runs=JSON.parse(read(path));
        const keys=Object.keys(runs[0].frames[0]);
        for(const run of runs)run.frames=run.frames.map(f=>keys.map(k=>f[k]));
        return {contents:`const keys=${JSON.stringify(keys)},runs=${JSON.stringify(runs)};
          for(const run of runs)run.frames=run.frames.map(a=>Object.fromEntries(keys.map((k,i)=>[k,a[i]])));
          export default runs;`,loader:'js'};
      })
    }
  }]});
const script=bundle.outputFiles[0].text.replace(/[ \t]+$/gm,"").replaceAll('</script','<\\/script');
const license=read('../node_modules/three/LICENSE');
const html=read('../layout.html')
 .replace(/<div class="switch" id="cases">.*?<\/div>/,
   '<div class="choices"><label>场景 <select id="profile" aria-label="水样场景"></select></label><div class="switch" id="cases"></div></div>')
 .replace('</style>',read('../v2/panel.css')+(dual?read('dual.css'):'')+'</style>')
 .replace('T03 · 仿真回放',dual?'T03 / 03　双路复核':'T03 / 02　纯水仿真')
 .replace('净增量 / mg',dual?'<span class="legend">主秤 ━　参照 ┅　mg</span>':'净增量 / mg')
 .replace('<div class="row sub"><span>目标净增量', (dual?`<div class="reference">
  <div class="row"><span>参照净重</span><strong id="reference"></strong></div>
  <div class="row"><span>两路差值</span><strong id="gap"></strong></div></div>`:'')+'<div class="row sub"><span>目标净增量')
 .replace('<select id="rate"', (dual?'<button id="compare">首轮判定</button>':'')+'<select id="rate"')
 .replace('固定电子天平','固定电子天平及 W1 废液缸')
 .replace('<button>称量</button></div>','<button>称量</button><button>排废</button></div>')
 .replace('<div class="stage">',`<div id="signals"><div class="row">液面探测 <b id="level"></b></div>
   <div class="row">相对压差 <b id="pressure"></b></div><canvas id="signal"></canvas></div>
   <div class="stage">`)
 .replace('烧杯内收到','B1 杯内净量')
 .replace('</dl>','<div><dt>W1 废液缸</dt><dd id="waste"></dd></div></dl>')
 .replace('简化水量模型','合成传感信号')
 .replace('/*APP*/',()=> '/* Three.js\n'+license+'*/\n'+script);
writeFileSync('water-station.html',html);

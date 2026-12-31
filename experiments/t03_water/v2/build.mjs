import {build} from 'esbuild';
import {readFileSync,writeFileSync} from 'node:fs';
const read=path=>readFileSync(path,'utf8');
const bundle=await build({entryPoints:['player.js'],bundle:true,minify:true,write:false,
  format:"iife",target:"es2020",plugins:[{
    name:"pack-frames",setup(api){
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
 .replace('</style>',read('panel.css')+'</style>')
 .replace('T03 · 仿真回放','T03 / 02　纯水仿真')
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

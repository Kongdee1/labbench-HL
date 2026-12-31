import {workcell} from '../scene.js';
import runs from './traces.json';
const $=s=>document.getElementById(s);
const names={over:"真实超量",false_over:"偏置造成假超量",normal:"常规取水",slow:"响应慢",vibration:"天平振动",bias:"天平偏置",low:"水位过低",missing:"探测信号缺失",rim:"外壁挂液"};
const rules={A:"固定时序",B:"反馈等待",C:"允许回吸"};
const dual="reference" in runs[0].frames[0];
if(dual){
 Object.assign(names,{negative:"主秤偏低",reference_bias:"参照偏高",offline:"参照中断",common:"两路同时偏高",bias:"主秤偏高 24 mg"});
 Object.assign(rules,{C:"仅主秤",D:"双路复核"});
}
const phases=[
 ["去皮",["weigh","zero"]],["取样",["lower","sample","relax"]],["转移",["lift","transfer","align"]],
 ["分配",["bulk"]],["称量",["settle","confirm"]],["调整",["feedback","trim","recheck","dip","recover","withdraw"]],
 ["排废",["clear","toWaste","dock","dump"]],["检测",["retract","verify","inspect","pass","fail"]]
];
const texts={
 weigh:["空杯称重","来源杯 S1、接收杯 B1 和独立废液缸 W1 已就位。"],
 zero:["天平去皮","扣除空杯质量，确认净增量归零。"],
 lower:["确认来源液面","检查电容和压力两个通道，缺少任一确认就停止取样。"],
 sample:["吸取水样","活塞上移，工具内水柱随气腔压差逐渐上升。"],
 relax:["等待水柱跟上","取样指令已结束。等待相对压差幅值低于 0.03，最长 2 秒。"],
 lift:["抬升移液头","关闭入口，携带水样升至杯口上方。"],
 transfer:["移送水样","从 S1 移至固定天平上的 B1 烧杯。"],
 align:["对准接收杯","工具停在杯口上方，与秤盘保持分离。"],
 bulk:["首轮分配","水滴到达 B1 后，秤读数逐步跟上杯内水量。"],
 settle:["等待称量稳定","等待余滴落下，连续 1 秒的读数跨度不超过 2 mg 后再判断。"],
 confirm:["复核超量",""],
 feedback:["计算补加量",""],
 trim:["小量补加","按稳定读数计算的差额补加，再次称量。"],
 recheck:["复核称量","等待稳定窗口，同时检查烧杯外壁。"],
 dip:["回到 B1 液面",""],
 recover:["从 B1 回吸",""],
 withdraw:["离开接收杯","工具回撤，等天平重新稳定。回吸的水只送至 W1。"],
 clear:["结束给料","关闭出液口，准备处理工具里的余水。"],
 toWaste:["移向废液缸","沿横梁移到橙色标记的 W1，废液不返回来源杯。"],
 dock:["对准 W1","废液缸与秤盘分开，排废不计入 B1 的质量。"],
 dump:["排入废液缸",""],
 retract:["工具回撤","移液头回到上方，等待最终确认。"],
 verify:["离杯复称","再次读取固定天平，确认 B1 最终净增量。"],
 inspect:["交付检测","控制器检查杯号、净质量和外壁。仿真再独立核对水的去向。"],
 pass:["交付合格",""],
 fail:["交付未通过",""]
};
const reasons={conflict:"两路称量不一致，停止调整。仅排出工具余水，本次交付不合格。",no_reference:"参照信号缺失，停止调整并拒绝放行。",over:"杯内超量，已停止给料。",under:"两次补加后仍然不足。",level:"液面未获双通道确认，停止取水。",inspect:"水挂在杯外，秤盘增量不能代表杯内质量。",candidate:"秤读数在容差内，但杯内实际水量不足。",timeout:"取样响应超时。",unstable:"称量未稳定。",disagree:"两次超量判定不一致。"};
let cell;
try{cell=workcell($("lab"),true)}catch(e){
 const fallback=document.createElement("p");fallback.textContent="此浏览器未启用 WebGL 2，请打开配套的 MP4 视频。";fallback.style.cssText="position:absolute;top:40%;left:10%";$("view").append(fallback);
 console.error(e)
}
let run,frames,starts,clock=0,playing=true,view=0,caseId=0,last=0,frameIndex=-1;
const params=new URLSearchParams(location.search),capture=params.has("capture");
const num=(ug,p=0)=>(ug/1000).toLocaleString("en-US",{maximumFractionDigits:p,minimumFractionDigits:p});
const metric=ug=>num(ug,1)+" mg";
const time=t=>t.toFixed(1).padStart(4,"0")+" s";
function setActive(group,i){[...$(group).children].forEach((b,j)=>b.setAttribute("aria-pressed",i===j))}
function icon(){
 $("play").innerHTML='<svg viewBox="0 0 20 20" width="21" height="21" fill="currentColor"><path d="'+(playing?"M5 4h3v12H5zM12 4h3v12h-3z":"M6 3l11 7-11 7z")+'"/></svg>';
 $("play").setAttribute("aria-label",playing?"暂停":"播放")
}
function graph(k){
 const c=$("graph"),w=c.clientWidth,h=c.clientHeight,dpr=2;
 if(c.width!==w*dpr||c.height!==h*dpr){c.width=w*dpr;c.height=h*dpr}
 const ctx=c.getContext("2d");ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);
 const end=Math.round(run.simulation_s*run.hz)-1;k=Math.min(k,end);
 const left=w<220?28:40,X=i=>left+i/end*(w-left-7),Y=m=>h-19-m/1100*(h-30);
 ctx.font=(w<220?9:11)+"px Menlo,monospace";ctx.textAlign="right";
 for (let val of [0,500,1000]){
   ctx.fillStyle=val===1000?"#006f69":"#607687";ctx.fillText(val,left-5,Y(val)+3);
   ctx.strokeStyle=val===1000?"#33988c":"#dce6ea";ctx.setLineDash(val===1000?[4,4]:[]);
   ctx.beginPath();ctx.moveTo(left,Y(val));ctx.lineTo(w-5,Y(val));ctx.stroke()
 }
 ctx.setLineDash([]);ctx.fillStyle="#647787";ctx.textAlign="center";
 for(let s=0;s<end/run.hz-.6;s+=w<310?10:5)ctx.fillText(s+"s",X(s*run.hz),h-3);
 if(!frames[k].tared)return;
 const zero=starts.zero;
 ctx.beginPath();for(let j=zero;j<=k;j++){ctx.lineTo(X(j),Y(frames[j].reading/1000))}
 ctx.strokeStyle="#00736d";ctx.lineJoin="round";ctx.lineWidth=2;ctx.stroke();
 ctx.lineTo(X(k),Y(0));ctx.lineTo(X(zero),Y(0));ctx.closePath();ctx.fillStyle="#008f8111";ctx.fill();
 ctx.fillStyle="#00736d";ctx.beginPath();ctx.arc(X(k),Y(frames[k].reading/1000),3.4,0,7);ctx.fill()
 if(dual){
  ctx.beginPath();ctx.setLineDash([4,4]);ctx.strokeStyle="#7452b1";ctx.lineWidth=1.8;
  for(let j=zero;j<=k;j++){
   const value=frames[j].reference;
   if(value!=null)ctx.lineTo(X(j),Y(value/1000));
  }
  ctx.stroke();ctx.setLineDash([]);
 }
}
function signals(k){
 const f=frames[k];
 $("level").textContent="电容 "+(f.cap?"✓":"–")+"　压力 "+(f.contact==null?"缺失":f.contact?"✓":"–");
 $("pressure").textContent=(Math.abs(f.pressure)<.0005?0:f.pressure).toFixed(3);
 const c=$("signal"),w=c.clientWidth,h=c.clientHeight;
 if(c.width!==2*w||c.height!==2*h){c.width=2*w;c.height=2*h}
 const ctx=c.getContext("2d");ctx.setTransform(2,0,0,2,0,0);ctx.clearRect(0,0,w,h);
 ctx.fillStyle="#b4ccce";ctx.fillRect(0,h/2,w,1);ctx.beginPath();
 for(let j=Math.max(0,k-150);j<=k;j++)ctx.lineTo(w*(1-(k-j)/150),h*(.5-1.8*frames[j].pressure));
 ctx.strokeStyle="#00877c";ctx.lineWidth=1.6;ctx.stroke();
}
function camera(k){
 const v=cell.views;
 if(view)return [null,v.wide,v.source,v.scale,v.waste][view];
 let a=v.wide;
 function transition(b,start,n){
  if(!Number.isFinite(start))return;
  const f=Math.min(1,Math.max(0,(k-start)/n)),s=f*f*(3-2*f);
  a=a.map((x,i)=>x+(b[i]-x)*s)
 }
 transition(v.source,starts.lower-12,73);transition(v.wide,starts.lift+6,66);
 transition(v.scale,starts.align-35,78);
 transition(v.wide,starts.clear-10,58);transition(v.waste,starts.dock-26,64);
 transition(v.front,starts.retract,100);
 return a;
}
function render(k,force=false){
 k=Math.min(frames.length-1,Math.max(0,Math.round(k)));
 if(k===frameIndex&&!force)return;
 frameIndex=k;
 const f=frames[k],s=f.stage,pi=phases.findIndex(([,stages])=>stages.includes(s));
 if(cell)cell.draw(f,camera(k));
 $("weightLabel").textContent=f.tared?"天平净增量":"空杯毛重";
 $("weight").textContent=num(f.reading);
 if(dual){
  const gap=f.reference==null?null:Math.abs(f.reading-f.reference);
  if(f.tared)$("weightLabel").textContent="主秤净增量";
  $("reference").textContent=f.reference==null?(f.tared?"信号缺失":"待去皮"):(f.refStable?"稳定 ":"响应中 ")+num(f.reference)+" mg";
  $("gap").textContent=(gap==null?"—":num(gap)+" mg")+(run.limit_ug==null?" · 仅显示":" / 允许 "+num(run.limit_ug)+" mg");
  $("gap").classList.toggle("warn",!!f.blocked);
 }
 $("stable").textContent=f.stable?"已稳定":s==="recover"?"接触中":"响应中";
 $("stable").style.color=f.stable?"var(--sea)":"var(--warn)";
 const high=f.tared&&f.reading>1010000,done=s==="pass"||s==="fail";
 $("weight").className=high?"warn":"";
 $("outcome").classList.toggle("warn",!f.clean||high||!!f.blocked||s==="fail");
 for(let [id,value] of Object.entries({taken:frames[0].water-f.water,left:f.tool,air:f.flight,inside:f.inside,rim:f.rim,waste:f.waste})) $(id).textContent=metric(value);
 $("rim").className=f.rim?"warn":"";
 $("index").textContent="0"+(pi+1);
 let [title,why]=texts[s];
 if(s==="confirm")why="首轮读数 "+num(run.first)+" mg。工具保持离杯，再等一个完整稳定窗口。";
 if(s==="feedback")why="本次稳定读数 "+num(run.task.target_ug-f.request)+" mg，控制器请求补加 "+num(f.request)+" mg。";
 if(s==="dip")why="两次读数都超过上限。计划回吸 "+num(f.request)+" mg，进入杯内后暂停判定。";
 if(s==="recover")why="计划移出 "+num(f.request)+" mg，已移出 "+metric(f.recovered)+"。接触期间读数不参与判断。";
 if(s==="dump")why=(f.recovered?"回吸水和工具余水一并排入 W1。":"将工具余水排入 W1。")+"已收集 "+metric(f.waste)+"，工具内保留少量水膜。";
 if(f.blocked==="conflict"&&(s==="clear"||s==="settle")){
  title="两路读数冲突";
  why="主秤 "+num(f.reading)+" mg，参照 "+num(f.reference)+" mg。取消调整，保留 B1 杯内的水。";
 }
 if(s==="pass")why="B1 实收 "+num(f.inside,3)+" mg，废液 "+num(f.waste,3)+" mg，工具残留 "+num(f.tool,3)+" mg。";
 if(s==="fail"){why=reasons[run.decision]||"未能确认交付。";if(run.decision==="candidate")title="控制器误放行"}
 $("step").textContent=title;$("message").textContent=why;
 let info=["等待检测","B1 烧杯 · 纯水 · 固定秤盘"];
 if(pi===3||pi===4)info=["称量反馈","等天平稳定后再决定是否调整"];
 if(pi===5)info=[(run.recovery?"回吸":"补加")+"请求 "+num(f.request)+" mg","首轮稳定读数 "+num(run.first)+" mg"];
 if(pi===6||pi===7)info=["已回吸 "+metric(f.recovered),"W1 已接收 "+metric(f.waste)];
 if(!f.clean)info=["外壁检测异常","发现杯外附着，需独立核对"];
 if(f.blocked==="conflict")info=["停止调整 · 称量不一致","保持 B1 原状，余水排入 W1"];
 if(f.blocked==="no_reference")info=["停止调整 · 缺少参照","不使用单路读数决定补加或回吸"];
 if(done)info=[s==="pass"?"检测通过 · B1":run.decision==="candidate"?"控制器通过 · 真值复核失败":"拒绝放行","杯内实际偏差 "+(f.inside>1000000?"+":"")+num(f.inside-1000000,3)+" mg"];
 $("decision").textContent=info[0];$("detail").textContent=info[1];
 $("seek").value=k;$("clock").textContent=time(Math.min(run.simulation_s,k/run.hz))+" / "+time(run.simulation_s);
 [...$("phases").children].forEach((b,i)=>{b.classList.toggle("done",i<pi&&!b.disabled);b.setAttribute("aria-current",i===pi)});
 graph(k);signals(k)
}
function jump(k,play=false){clock=k;playing=play;last=performance.now();icon();render(k,true)}
function load(index){
 caseId=index;run=runs[index];frames=run.frames;starts={};
 frames.forEach((f,k)=>{starts[f.stage]??=k});
 if(dual){
  $("compare").disabled=starts.settle==null;
  $("compare").onclick=()=>{
   const first=frames.findIndex((f,k)=>k>starts.settle&&f.stage!=="settle");
   jump(first-1);
  };
 }
 $("seek").max=frames.length-1;$("phases").replaceChildren();
 phases.forEach(([title,stages],i)=>{
  const b=document.createElement("button");
  const stage=stages.find(x=>x in starts);
  b.textContent=i===5?(run.recovery?"回吸":stage?"补加":"调整"):title;b.disabled=!stage;
  b.onclick=()=>jump(starts[stage],playing);$("phases").append(b)
 });
 $("meta").textContent="开发种子 "+run.seed+"　·　50 Hz　·　仿真 "+run.simulation_s.toFixed(2)+" s，末帧停留 2 s";
 $("profile").value=run.scenario;
 $("cases").replaceChildren();
 runs.forEach((r,i)=>{
  if(r.scenario!==run.scenario)return;
  const b=document.createElement("button");
  const name=r.rule==="B"&&["over","false_over"].includes(r.scenario)?"只排余水":rules[r.rule];
  b.textContent=r.rule+" "+name;
  const result=document.createElement("span");result.className="stat";
  result.textContent=!r.failures.length?"合格":r.decision==="candidate"?"误放行":"拒绝";
  if(r.failures.length)result.classList.add("warn");
  b.append(result);b.setAttribute("aria-pressed",i===index);b.onclick=()=>load(i);
  $("cases").append(b);
 });
 setActive("views",view);jump(0,!capture)
}
for(const id of new Set(runs.map(r=>r.scenario)))$("profile").add(new Option(names[id],id));
$("profile").onchange=e=>load(runs.findIndex(r=>r.scenario===e.target.value));
[...$("views").children].forEach((b,i)=>b.onclick=()=>{view=i;setActive("views",i);render(frameIndex,true)});
$("play").onclick=()=>jump(clock>=frames.length-1?0:clock,!playing);
$("restart").onclick=()=>jump(0,true);
$("seek").oninput=e=>jump(+e.target.value);
window.onkeydown=e=>{if(["BUTTON","INPUT","SELECT"].includes(e.target.tagName))return;
 if(e.code==="Space"){e.preventDefault();$("play").click()}
 if(e.code==="ArrowLeft"||e.code==="ArrowRight"){e.preventDefault();jump(Math.min(frames.length-1,Math.max(0,frameIndex+(e.code==="ArrowLeft"?-25:25))))}
};
window.onresize=()=>render(frameIndex,true);
function tick(now){
 if(playing){
  clock+=Math.max(0,Math.min(120,now-last))/1000*run.hz*+$("rate").value;
  if(clock>=frames.length-1){clock=frames.length-1;playing=false;icon()}
  render(clock)
 }
 last=now;requestAnimationFrame(tick)
}
load(0);
if(capture)window.seekFrame=(k,i=0)=>{if(i!==caseId)load(i);jump(k);return !!cell};
else requestAnimationFrame(tick);

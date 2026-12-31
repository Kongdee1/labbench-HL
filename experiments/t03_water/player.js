import {workcell} from './scene.js';
import runs from './traces.json';
const $=s=>document.getElementById(s);
const phases=[
 ["去皮",["weigh","zero"]],["取样",["lower","sample"]],["转移",["lift","transfer","align"]],
 ["分配",["bulk"]],["称量",["settle"]],["补加",["feedback","trim","recheck"]],["检测",["retract","inspect","pass","fail"]]
];
const texts={
 weigh:["空杯称重","B1 烧杯已就位，等待空杯读数稳定。"],
 zero:["天平去皮","扣除空杯质量，确认净增量归零。"],
 lower:["移液头下降","工具对准 S1 来源杯，进入水面下方。"],
 sample:["吸取水样","来源杯水位下降，透明腔内水柱上升。"],
 lift:["抬升移液头","水样留在工具内，先升到杯口上方。"],
 transfer:["移送水样","从 S1 移至固定天平上的 B1 烧杯。"],
 align:["对准接收杯","移液头在杯口上方停稳，与秤盘保持分离。"],
 bulk:["首轮分配","水滴离开工具后，经过短暂下落才到达烧杯。"],
 settle:["等待称量稳定","停止分配，等待迟到的水滴与天平响应。"],
 feedback:["计算补加量",""],
 trim:["小量补加","按稳定读数计算的差额补加，并再次称量。"],
 recheck:["复核称量","等待稳定窗口，同时检查烧杯外壁。"],
 retract:["工具回撤","移开工具，复核称量与接收位置。"],
 inspect:["交付检测","核对杯号、净质量、在途水量和外壁状态。"],
 pass:["交付合格","水样已进入 B1 烧杯，质量在容差内，未发现挂液。"],
 fail:["交付未通过",""]
};
let cell;
try{cell=workcell($("lab"))}catch(e){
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
 const left=w<220?28:40,X=i=>left+i/(frames.length-1)*(w-left-7),Y=m=>h-19-m/1100*(h-30);
 ctx.font=(w<220?9:11)+"px Menlo,monospace";ctx.textAlign="right";
 for (let val of [0,500,1000]){
   ctx.fillStyle=val===1000?"#006f69":"#607687";ctx.fillText(val,left-5,Y(val)+3);
   ctx.strokeStyle=val===1000?"#33988c":"#dce6ea";ctx.setLineDash(val===1000?[4,4]:[]);
   ctx.beginPath();ctx.moveTo(left,Y(val));ctx.lineTo(w-5,Y(val));ctx.stroke()
 }
 ctx.setLineDash([]);ctx.fillStyle="#647787";ctx.textAlign="center";
 for(let s=0;s<(frames.length-1)/run.hz;s+=w<220?10:5)ctx.fillText(s+"s",X(s*run.hz),h-3);
 if(!frames[k].tared)return;
 const zero=starts.zero;
 ctx.beginPath();for(let j=zero;j<=k;j++){ctx.lineTo(X(j),Y(frames[j].reading/1000))}
 ctx.strokeStyle="#00736d";ctx.lineJoin="round";ctx.lineWidth=2;ctx.stroke();
 ctx.lineTo(X(k),Y(0));ctx.lineTo(X(zero),Y(0));ctx.closePath();ctx.fillStyle="#008f8111";ctx.fill();
 ctx.fillStyle="#00736d";ctx.beginPath();ctx.arc(X(k),Y(frames[k].reading/1000),3.4,0,7);ctx.fill()
}
function camera(k){
 const v=cell.views;
 if(view)return [null,v.wide,v.source,v.scale][view];
 let a=v.wide;
 function transition(b,start,n){
  const f=Math.min(1,Math.max(0,(k-start)/n)),s=f*f*(3-2*f);
  a=a.map((x,i)=>x+(b[i]-x)*s)
 }
 transition(v.source,starts.lower-12,73);transition(v.wide,starts.lift+6,66);
 transition(v.scale,starts.align-35,78);transition(v.front,starts.retract+15,92);
 return a;
}
function render(k,force=false){
 k=Math.min(frames.length-1,Math.max(0,Math.round(k)));
 if(k===frameIndex&&!force)return;
 frameIndex=k;
 const f=frames[k],s=f.stage,pi=phases.findIndex(([,stages])=>stages.includes(s)),over=run.scenario==="over";
 if(cell)cell.draw(f,camera(k));
 $("weightLabel").textContent=f.tared?"天平净增量":"空杯毛重";
 $("weight").textContent=num(f.reading);
 $("stable").textContent=f.stable?"已稳定":"响应中";
 $("stable").style.color=f.stable?"var(--sea)":"var(--warn)";
 $("weight").className=f.tared&&f.reading>1010000?"warn":"";
 const q=$("outcome"),done=s==="pass"||s==="fail";
 q.classList.toggle("warn",!f.clean||(over&&f.tared&&f.reading>1010000));
 for(let [id,value] of Object.entries({taken:frames[0].water-f.water,left:f.tool,air:f.flight,inside:f.inside,rim:f.rim})) $(id).textContent=metric(value);
 $("rim").className=f.rim?"warn":"";
 $("index").textContent="0"+(pi+1);
 $("step").textContent=texts[s][0];
 let why=texts[s][1];
 if(s==="feedback")why="首轮稳定在 "+num(run.first)+" mg，控制器请求补加 "+num(run.corrections[0])+" mg。";
 if(s==="fail")why=over?"称量结果超过上限，已停止分配。":"秤盘增重接近目标，但有水挂在杯外，实际入杯量不足。";
 $("message").textContent=why;
 let info=["检测待完成","B1 烧杯 · 水样 · 固定秤盘"];
 if(pi===3||pi===4)info=["称量反馈","天平读数稳定后再判定是否补加"];
 if(pi===5)info=["控制器请求补加 "+num(run.corrections[0])+" mg","首轮稳定读数 "+num(run.first)+" mg"];
 if(pi===6)info=["正在复核","工具已停止分配"];
 if(!f.clean)info=["外壁检测异常","发现杯外附着，需独立核对"];
 if(done)info=[s==="pass"?"检测通过 · B1":"拒绝放行 · "+(over?"超量":"外壁挂液"),"实际入杯 "+num(f.inside,2)+" mg"];
 $("decision").textContent=info[0];$("detail").textContent=info[1];
 $("seek").value=k;$("clock").textContent=time(k/run.hz)+" / "+time((frames.length-1)/run.hz);
 [...$("phases").children].forEach((b,i)=>{b.classList.toggle("done",i<pi&&!(i===5&&over));b.setAttribute("aria-current",i===pi)});
 graph(k)
}
function jump(k,play=false){clock=k;playing=play;last=performance.now();icon();render(k,true)}
function load(index){
 caseId=index;run=runs[index];frames=run.frames;starts={};
 frames.forEach((f,k)=>{starts[f.stage]??=k});
 $("seek").max=frames.length-1;$("phases").replaceChildren();
 phases.forEach(([title,stages],i)=>{
  const b=document.createElement("button");b.textContent=title;
  if(i===5&&!run.corrections.length){b.textContent="未补加";b.disabled=true;b.style.opacity=.6}
  b.onclick=()=>jump(starts[stages[0]],playing);$("phases").append(b)
 });
 $("meta").textContent="开发种子 "+run.seed+"　·　50 Hz　·　仿真 "+run.simulation_s.toFixed(2)+" s，末帧停留 2 s";
 setActive("cases",index);setActive("views",view);jump(0,!capture)
}
[...$("cases").children].forEach((b,i)=>b.onclick=()=>load(i));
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

import * as T from 'three'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
const $=id=>document.getElementById(id),stage=$('stage'),bar=$('bar')
const scene=new T.Scene(),camera=new T.PerspectiveCamera(31,1,.1,1800)
camera.up.set(0,0,1)
const renderer=new T.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true})
renderer.setPixelRatio(Math.min(devicePixelRatio*1.25,2));stage.prepend(renderer.domElement)
const controls=new OrbitControls(camera,renderer.domElement)
controls.minDistance=8;controls.maxDistance=550
scene.add(new T.HemisphereLight(0xffffff,0xb4c1d0,1.8))
for(const [x,y,z,p] of [[60,-70,120,2.15],[-100,-10,45,1.1],[0,100,40,1.3]]){
 const l=new T.DirectionalLight(0xfff9ef,p);l.position.set(x,y,z);scene.add(l)
}
const mesh={},original={},labels={entry:'侧向进入',open:'解扣与翻盖',clear:'卸去预压',leave:'撤离管口',away:'撬头离开',return:'返回外耳上方',press:'压回管盖',seat:'尝试回扣',release:'撤去压力',check:'松手后检查'}
for(const [name,d] of Object.entries(data.parts)){
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(d.v,3));g.setIndex(d.f);g.computeVertexNormals()
 const m=new T.Mesh(g,new T.MeshStandardMaterial({color:d.color,roughness:.49,metalness:.13,side:T.DoubleSide}))
 mesh[name]=m;scene.add(m)
 if(name==='leaf'){original.v=g.attributes.position.array.slice();continue}
 m.add(new T.LineSegments(new T.EdgesGeometry(g,36),new T.LineBasicMaterial({color:0x173143,opacity:.38,transparent:true})))
}
let frames,result,run=null,view="near",initial=true
const render=()=>renderer.render(scene,camera)
function focus(id){
 view=id
 for(const k of ['near','contact','all','single'])$(k).classList.toggle('on',view===k)
 const [target,dir,dist]=({near:[[0,5,1],[-.42,-1,.5],94],contact:[[5.6,10,9.5],[-.42,-1,.32],34],all:[[-22,0,37],[.55,-1,.34],340],single:[[7,10,-7],[-1,-.67,.28],82]})[id]
 controls.target.set(...target);camera.position.copy(controls.target).add(new T.Vector3(...dir).normalize().multiplyScalar(dist/Math.min(1,camera.aspect*1.14)));controls.update();draw()
}
function draw(){
 const [i,s,x,r,z,a,f,dx,latched]=frames[+bar.value]
 for(const [k,o] of Object.entries(mesh))o.visible=k==='leaf'?$('kind').value==='1':view!=='single'
 const h=data.hinge
 mesh.lid.rotation.x=-a*Math.PI/180
 mesh.lid.position.set(0,h,0).sub(new T.Vector3(0,h,0).applyQuaternion(mesh.lid.quaternion))
 mesh.tool.position.set(x,-r,z)
 const pos=mesh.leaf.geometry.attributes.position
 for(let k=0;k<pos.count;k++){
   const u=T.MathUtils.clamp((original.v[3*k+2]-data.bead[2]+data.span)/data.span,0,1)
   pos.setX(k,original.v[3*k]+dx*u*u*(3-u)/2)
 }
 pos.needsUpdate=true
 $('phase').textContent=labels[s]+(s==='check'?(latched?' · 模型已扣住':' · 重新弹开'):'')
 $('time').textContent=(i*data.dt).toFixed(2)+' s'
 $('ang').textContent='盖角 '+a.toFixed(1)+'°';$('dx').textContent='弹片让位 '+dx.toFixed(3)+' mm';$('load').textContent='撬头载荷 '+f.toFixed(2)+' N'
 document.querySelectorAll('[data-stage]').forEach(b=>b.classList.toggle('on',b.dataset.stage===s))
 render()
}
function pause(){cancelAnimationFrame(run);run=null;$('play').textContent=initial?'从头播放':'播放'}
function jump(s){
 initial=false;pause()
 const pick=frames.map((p,i)=>[p,i]).filter(([p])=>p[1]===s)
 if(s==='open'||s==='press')bar.value=pick.reduce((l,v)=>Math.abs(v[0][5]-96)<Math.abs(l[0][5]-96)?v:l)[1]
 else bar.value=pick[s==='entry'?0:pick.length-1][1]
 draw()
}
function change(){
 const key=frames?frames[+bar.value][1]:'away'
 const clip=data.clips[$('kind').value+$('scenario').value];frames=clip.frames;result=clip.result
 $('single').disabled=$('kind').value==='0'
 $('result').textContent='离开期间最低 '+result.min_away_deg.toFixed(1)+'°。'+(result.held?'保持开度。':'回落至 90° 以下。')+(result.closed?'回盖后保持闭合 1 秒。':'撤去压力后盖子重新弹开。')
 bar.max=frames.length-1
 jump(key);initial=key==='away';pause()
 if(view==='single'&&$('single').disabled)focus('near')
}
$('play').onclick=()=>{
 if(run)return pause()
 if(initial||+bar.value>=+bar.max)bar.value=0
 initial=false;$('play').textContent='暂停'
 const start=performance.now()-frames[+bar.value][0]*data.dt*500
 function tick(now){let i=+bar.value;while(i<+bar.max&&frames[i+1][0]*data.dt*500<=now-start)i++;bar.value=i;draw();if(i<+bar.max)run=requestAnimationFrame(tick);else pause()}
 run=requestAnimationFrame(tick)
}
$('side').hidden=innerWidth<=850
$('close').onclick=$('menu').onclick=()=>{$('side').hidden=!$('side').hidden}
$('scenario').onchange=$('kind').onchange=change
bar.oninput=()=>{initial=false;pause();draw()}
$('reset').onclick=()=>{jump('entry');focus('near')}
for(const b of document.querySelectorAll('[data-stage]'))b.onclick=()=>jump(b.dataset.stage)
for(const v of ['near','contact','all','single'])$(v).onclick=()=>focus(v)
controls.addEventListener('change',render)
change()
new ResizeObserver(()=>{
 const w=stage.clientWidth,h=stage.clientHeight
 if(w&&h){renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();focus(view)}
}).observe(stage)

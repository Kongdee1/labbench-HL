import * as THREE from 'three'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
const by=id=>document.getElementById(id)
const side=by("side"), stage=by("stage"), kind=by("kind"), motion=by("motion"), keep=by("keep"),bar=by("bar")
side.hidden=innerWidth<801
by("close").onclick=by("menu").onclick=()=>{side.hidden=!side.hidden}
for(const row of actions){
 const el=document.createElement("div");el.textContent=row[1]
 const note=document.createElement("p");note.textContent=row[2]+" · "+row[5]+"。"+row[4]
 el.append(note);by("catalog").append(el)
}
const renderer=new THREE.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true})
renderer.setPixelRatio(Math.min(devicePixelRatio*1.35,2))
stage.prepend(renderer.domElement)
const scene=new THREE.Scene()
const camera=new THREE.PerspectiveCamera(32,1,.1,6000)
camera.up.set(0,0,1)
const ctrl=new OrbitControls(camera,renderer.domElement)
ctrl.minDistance=9;ctrl.maxDistance=4000
const sky=new THREE.HemisphereLight(0xffffff,0xa6b3cc,1.85)
sky.position.set(0,0,1);scene.add(sky)
function lamp(x,y,z,i){let l=new THREE.DirectionalLight(0xfff6ed,i);l.position.set(x,y,z);scene.add(l)}
lamp(-130,-90,125,1.95);lamp(90,50,40,1)
let cell,frame,groups={},run=false,t0,view="near"
const render=()=>renderer.render(scene,camera)
const resize=()=>{const w=stage.clientWidth,h=stage.clientHeight;if(!w||!h)return
 renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();setView(view)}
const obs=new ResizeObserver(resize)
function setView(name){
 if(!cell)return
 if(cell.screw && name==="solo")name="near"
 view=name
 const solo=view==="solo"
 for(const [id,o] of Object.entries(groups))o.visible=!solo && (!id.startsWith("keep")||keep.checked)
 if(groups.blade)groups.blade.visible=solo
 for(const id of ["play","bar","readout"])by(id).hidden=solo
 by("hint").textContent=solo?"单件  ·  厚 4 mm  /  端部 R2  /  安装孔位待核":"空件运动学演示　/　不代表实机验证"
 if(solo)pause()
 for(const id of ["solo","near","head","all"])by(id).classList.toggle("on",id===view)
 const full=name=="all",head=name=="head",p=cell.plate,b=cell.screw
 groups.frame.visible=full; groups.bridge.visible=full; groups.guide.visible=full
 let target=full?[0,0,299]:head?[p||b?0:-56,0,cell.z+(b?134:103)]:[0,0,cell.z+(p?26:b?10:4)]
 let dir=full?[-.6,-1,.54]:head?[.66,-1,.25]:p?[.7,-1,.56]:b?[.34,-1,.10]:[1,-.42,.22]
 let dist=(full?2180:head?630:p?357:b?168:76)/Math.min(1,camera.aspect*1.17)
 if(solo){target=[0,0,0];dist=190/Math.min(1,camera.aspect*1.28);dir=[.38,-1,.24]}
 ctrl.target.set(...target)
 camera.position.copy(ctrl.target).add(new THREE.Vector3(...dir).normalize().multiplyScalar(dist))
 ctrl.update();render()
}
function mesh(group,geo,color,guard){
 const mat=new THREE.MeshStandardMaterial({color,metalness:.12,roughness:.57,transparent:guard,opacity:guard?.62:1,depthTest:!guard,depthWrite:!guard})
 const m=new THREE.Mesh(geo,mat)
 if(guard)m.renderOrder=4
 group.add(m)
 if(!guard){
   const line=new THREE.LineSegments(new THREE.EdgesGeometry(geo,37),new THREE.LineBasicMaterial({color:0x172839,transparent:true,opacity:.33}))
   group.add(line)
 }
}
function pose(){
 const [s,m]=frame[+bar.value]
 for(const [g,matrix] of Object.entries(m)){
   const o=groups[g];o.matrixAutoUpdate=false;o.matrix.set(...matrix,0,0,0,1);o.matrixWorldNeedsUpdate=true
 }
 for(const g of ["keep_fixed","keep_moving"])if(groups[g])groups[g].visible=keep.checked && view!=="solo"
 const a=s.angle||0
 by("readout").textContent=cell.plate?"提升 "+(s.lift||0).toFixed(1)+" mm":cell.screw?a+"°  ·  浮动 "+(s.rise||0).toFixed(1)+" mm":a+"°  ·  "+(s.approach?"侧移 "+s.approach+" mm":s.gap?"离耳 "+s.gap.toFixed(1)+" mm":s.closing?"回压":"上托")
 render()
}
function pause(){run=false;by("play").textContent="播放"}
function sequence(){
 pause();frame=cell.clips[motion.selectedIndex];bar.max=frame.length-1;bar.value=0;pose()
}
function change(){
 for(const o of Object.values(groups)){
   scene.remove(o);o.traverse(t=>{t.geometry?.dispose();t.material?.dispose()})
 }
 groups={};cell=models[kind.value]
 for(const part of cell.parts){
   if(!groups[part.g]){groups[part.g]=new THREE.Group();scene.add(groups[part.g])}
   const geom=new THREE.BufferGeometry()
   geom.setAttribute('position',new THREE.Float32BufferAttribute(part.v,3));geom.setIndex(part.f);geom.computeVertexNormals()
   if(part.id==="blade"){
     groups.blade=new THREE.Group();scene.add(groups.blade)
     const isolated=geom.clone();isolated.center()
     mesh(groups.blade,isolated,'#'+part.c,false)
   }
   mesh(groups[part.g],geom,'#'+part.c,part.g.startsWith("keep"))
 }
 if(cell.plate){
   const [nx,ny]=cell.grid
   const a=nx===8?new THREE.CylinderGeometry(3.5,3.5,.08,20).rotateX(Math.PI/2):new THREE.BoxGeometry(3.8,3.8,.08)
   const marks=new THREE.InstancedMesh(a,new THREE.MeshStandardMaterial({color:0x476378}),nx*ny)
   for(let i=0;i<nx;i++)for(let j=0;j<ny;j++)marks.setMatrixAt(i*ny+j,new THREE.Matrix4().makeTranslation((i-(nx-1)/2)*cell.pitch,(j-(ny-1)/2)*cell.pitch,cell.z))
   groups.object.add(marks)
 }
 by("solo").hidden=cell.screw
 keep.disabled=cell.plate
 keep.parentElement.hidden=cell.plate
 const b=cell.screw,p=cell.plate
 by("title").textContent=p?"A  /  板边搬运":b?"B  /  外夹旋盖":"A  /  单片撬盖"
 by("description").textContent=p?"夹持上部侧壁，避让底部裙边。孔位仅供识别。":b?"V 形指接触盖裙。两圈、8 mm 浮动仅为包络示例，零件牙距待测。":"橙色撬片固定在夹爪上，整片只平移。同一圆头从下方托起外耳，侧退后换到上方压回。仅示意平耳管。"
 motion.options[0].text=p?"提起":b?"旋开并提离":"托起外唇"
 motion.options[1].text=p?"放下":b?"回落并旋回":"压回外唇"
 sequence(); setView(view)
}
kind.onchange=change;motion.onchange=()=>{sequence();if(view==="solo")setView("near")};keep.onchange=pose
by("reset").onclick=()=>{sequence();setView(view)}
bar.oninput=()=>{pause();pose()}
for(const name of ["solo","near","head","all"])by(name).onclick=()=>setView(name)
function tick(ts){
 if(!run)return
 const t=Math.min(1,(ts-t0)/6500)
 bar.value=Math.round(t*bar.max);pose()
 if(t<1)requestAnimationFrame(tick);else pause()
}
by("play").onclick=()=>{
 if(run)return pause()
 if(+bar.value>=+bar.max)bar.value=0
 run=true;by("play").textContent="暂停"
 t0=performance.now()-6500*bar.value/bar.max
 requestAnimationFrame(tick)
}
ctrl.addEventListener('change',render)
change();resize();obs.observe(stage)

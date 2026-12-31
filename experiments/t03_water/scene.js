import * as T from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

export function workcell(canvas, withWaste=false) {
  const renderer = new T.WebGLRenderer({canvas, antialias:true,alpha:true,preserveDrawingBuffer:true});
  renderer.setPixelRatio(Math.min(1.75,window.devicePixelRatio));
  renderer.shadowMap.enabled=true;
  renderer.shadowMap.type=T.PCFSoftShadowMap;
  const scene=new T.Scene(), camera=new T.PerspectiveCamera(31,1,1,2000);
  // Millimetres. Three.js Y is the vertical MuJoCo Z, with depth -Y.
  const key=new T.DirectionalLight(0xfffafa,2.1);
  key.position.set(-120,270,120);key.castShadow=true;
  Object.assign(key.shadow.camera,{left:-190,right:190,top:185,bottom:-185,near:1,far:650});
  key.shadow.mapSize.set(1024,1024);key.shadow.normalBias=.22;key.shadow.bias=-.0003;
  scene.add(key,new T.HemisphereLight(0xf4fdff,0xcadbe3,1.85));
  const rim=new T.DirectionalLight(0xd0efff,1.25);
  rim.position.set(120,100,-180);scene.add(rim);
  const mat=(color,metalness=.12,roughness=.5)=>new T.MeshStandardMaterial({color,metalness,roughness});
  const white=mat(0xf6f8fa), alloy=mat(0xb5c7d2,.38), graphite=mat(0x203746),
    edge=mat(0x496471), black=mat(0x10202c), teal=mat(0x00847f), orange=mat(0xf99338);
  const glass=new T.MeshPhongMaterial({color:0xb8e1ee,opacity:.19,transparent:true,
    specular:0xffffff,shininess:60,side:T.DoubleSide,depthWrite:false});
  const lip=mat(0x95bfcb,.1,.2);
  const water=new T.MeshPhongMaterial({color:0x00a1cd,shininess:55,specular:0xacefff,transparent:true,opacity:.82});
  const surface=mat(0x44cce7,.1,.2);
  function mesh(parent,geo,m,x,y,z,shadow=true) {
    const obj=new T.Mesh(geo,m);obj.position.set(x,y,z);parent.add(obj);
    obj.castShadow=shadow&&!m.transparent;obj.receiveShadow=shadow&&!m.transparent;return obj;
  }
  const box=(p,x,y,z,w,h,d,m,r=0)=>mesh(p,r?new RoundedBoxGeometry(w,h,d,2,r):new T.BoxGeometry(w,h,d),m,x,y,z);
  const cyl=(p,x,y,z,r,h,m,open=false)=>mesh(p,new T.CylinderGeometry(r,r,h,64,1,open),m,x,y,z);
  function ring(p,x,y,z,r,w,m) {
    const o=mesh(p,new T.TorusGeometry(r,w,8,64),m,x,y,z,false);o.rotation.x=Math.PI/2;return o;
  }
  function group(x=0,y=0,z=0){const p=new T.Group();p.position.set(x,y,z);scene.add(p);return p}
  function ink(p,x,y,z,w,h,text,fg="#faffff",bg=null,font="bold",tilt=0){
    let c=document.createElement("canvas");c.width=512;c.height=Math.round(c.width*h/w);
    const ctx=c.getContext("2d"), map=new T.CanvasTexture(c);map.colorSpace=T.SRGBColorSpace;map.anisotropy=4;
    const panel=mesh(p,new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({map,transparent:!bg,depthWrite:!!bg}),x,y,z,false);
    panel.rotation.x=tilt;panel.renderOrder=8;
    let old;
    function set(s) {
      if(s===old)return;old=s;
      ctx.clearRect(0,0,c.width,c.height);
      if(bg){ctx.fillStyle=bg;ctx.fillRect(0,0,c.width,c.height)}
      ctx.font=font+" "+Math.floor(.75*c.height)+"px Menlo, monospace";ctx.fillStyle=fg;
      ctx.textAlign="center"; ctx.textBaseline="middle";ctx.fillText(s,256,c.height*.54,490);map.needsUpdate=true;
    }
    set(text);return set;
  }
  // Fixed gantry, linear rails and carriage.
  const floor=mesh(scene,new T.PlaneGeometry(2000,2000),new T.ShadowMaterial({opacity:.12}),0,-12,0);
  floor.rotation.x=-Math.PI/2;
  box(scene,0,-7,0,240,9,128,graphite,3);
  box(scene,0,-2,0,242,5,130,white,2);
  box(scene,0,.38,0,221,.4,111,alloy);
  for(let i=-10;i<=10;i++) box(scene,i*10,.62,0,.15,.03,110,white).castShadow=false;
  for(let i=-5;i<=5;i++) box(scene,0,.62,i*10,220,.03,.15,white).castShadow=false;
  for(let sign of [-1,1]){
    const x=sign*105;
    box(scene,x,77,-41,16,154,21,alloy,1.7);
    box(scene,x,7,-41,24,13,29,graphite,2);
    box(scene,x,76,-30,7,142,1.2,edge,.4);
    box(scene,x,154,-41,17,5,22,graphite,1);
    for(let z of [-58,58]) cyl(scene,x+sign*8,.4,z,1.6,.4,edge);
  }
  box(scene,0,142,-25,224,21,21,white,2);
  box(scene,0,142,-14,213,8,2,graphite,1);
  box(scene,0,142,-12.8,210,2,1,alloy);
  box(scene,0,151,-14,208,1.2,1,teal);
  ink(scene,80,132.95,-14.3,32,4,"LABBENCH   /   T03","#213947");
  const carriage=group(), head=group();
  box(carriage,0,142,-6,32,30,16,graphite,2);
  box(carriage,0,142,3,28,26,9,white,2);
  box(carriage,0,141,7.5,16,6,1,teal,.4);
  ink(carriage,0,141,8.1,12,4,"Z  01");
  const rod=box(head,0,91,-2,9,76,8,alloy,.9);
  const rail=box(head,0,91,2,3,76,.4,edge);
  cyl(head,0,49,0,8,29,white);cyl(head,0,63,0,8.2,3,graphite);
  cyl(head,0,41,0,8.2,5,teal);cyl(head,0,34,0,6.5,4,graphite);
  cyl(head,0,19,0,5,26,glass,true);ring(head,0,6,0,5,.36,lip);
  mesh(head,new T.CylinderGeometry(5,1.1,6,40),glass,0,3,0);
  cyl(head,0,.5,0,1.1,1,edge);
  const piston=cyl(head,0,20,0,4.5,2,graphite);
  const shaft=cyl(head,0,25,0,2.35,12,alloy);
  const tipFill=cyl(head,0,18,0,4.46,1,water);
  const tipNose=mesh(head,new T.CylinderGeometry(4.46,.85,5.7,32),water,0,3.1,0);
  for(let i=0;i<9;i++)box(head,-2,8+i*2.5,4.9,i%2?1.4:2.5,.2,.15,edge).castShadow=false;
  // Recessed source and fixed receiving balance.
  cyl(scene,-52,2.6,0,25,4.4,graphite);cyl(scene,-52,5,0,22,1.1,teal);
  ring(scene,-52,5.6,0,19,.9,alloy);
  box(scene,-52,1.4,34,43,1.6,10,graphite,0.7);
  ink(scene,-52,2.27,34,36,6.4,"S1  /  WATER","#fafcfe",null,"bold",-Math.PI/2);
  box(scene,43,5,4,73,9,77,graphite,3);
  box(scene,43,10,4,74,9,78,white,3);
  cyl(scene,43,15,0,28,1.1,graphite);cyl(scene,43,17,0,26.5,3,alloy);
  cyl(scene,43,18.8,0,25.2,.7,white);
  ring(scene,43,19.2,0,22,.18,alloy);
  box(scene,43,7,42.9,58,10,1.8,graphite,.8);
  const display=ink(scene,40,7.6,43.91,38,8,"0.000 g","#8dffe9","#122631","bold");
  box(scene,66,7.5,44,4,4,1,teal,.65);
  ink(scene,43,14.57,34,38,6.7,"B1  /  BALANCE","#193842",null,"bold",-Math.PI/2);
  function beaker(x,base,top,r){
    const h=top-base;
    cyl(scene,x,base+h/2,0,r+.65,h,glass,true);
    cyl(scene,x,base-1,0,r+.85,2,glass);
    ring(scene,x,base,0,r+.42,.65,lip);ring(scene,x,top,0,r+.65,.62,lip);
    for (let side of [-1,1]) {
      const band=box(scene,x+side*(r+.52),base+h/2,0,.42,h,.42,lip);band.castShadow=false;
      const glare=box(scene,x+side*(r*.77),base+h*.55,r*.69,.63,h*.78,.28,white);glare.castShadow=false;
    }
    for(let i=1;i<h/3.2;i++) {
      const mark=box(scene,x-3,base+i*3.2,r+.74,i%2?2.2:4,.32,.18,edge);
      mark.castShadow=false;
    }
    const body=cyl(scene,x,base,0,r,1,water);
    const cap=cyl(scene,x,base,0,r,.22,surface);
    const edgeRing=ring(scene,x,base,0,r-.15,.2,white);
    return ug=>{
      const height=ug/(1000*Math.PI*r*r);
      body.visible=cap.visible=edgeRing.visible=height>0;
      body.scale.y=Math.max(.01,height);body.position.y=base+height/2;cap.position.y=edgeRing.position.y=base+height;
    }
  }
  const source=beaker(-52,7,44,17),target=beaker(43,21,47,12);
  let waste;
  if(withWaste){
    // W1 is outside the weighing pan. The amber collar marks the isolated drain.
    cyl(scene,-11,1.9,0,14,2.6,graphite);
    cyl(scene,-11,3.4,0,12.5,1.3,orange);
    waste=beaker(-11,5,31,10);
    ring(scene,-11,31,0,10.85,1.1,orange);
    cyl(scene,-11,24,0,11.05,7,graphite,true);
    ink(scene,-11,24,11.2,13,5.6,"W1","#ffbe78","#203746");
    box(scene,-11,1.4,22,29,1.6,9,graphite,.7);
    ink(scene,-11,2.27,22,26,5.6,"WASTE","#ffcf99",null,"bold",-Math.PI/2);
  }
  const beads=Array.from({length:6},()=>mesh(scene,new T.SphereGeometry(1,18,12),mat(0x0293d2,.05,.18),0,0,0,false));
  const stain=mesh(scene,new T.SphereGeometry(1,24,16),orange,56,44,0);
  const views={
    waste:[-11,33,0,.24,-.15,167],
    wide:[0,70,8,0.33,.16,428],
    source:[-52,37,0,.25,-.24,198],
    scale:[43,32,4,.18,.24,211],
    front:[0,72,0,.12,0,403]
  }
  let lastW,lastH;
  function draw(f,v){
    const w=canvas.clientWidth,h=canvas.clientHeight;
    if(w!==lastW||h!==lastH){
      renderer.setSize(w,h,false);lastW=w;lastH=h;camera.aspect=w/h;camera.updateProjectionMatrix();
    }
    const [tx,ty,tz,phi,theta,dist]=v;
    const radius=dist*Math.max(1,1.47/camera.aspect);
    camera.setViewOffset(w,h,0,Math.min(h*0.049,30),w,h);
    camera.position.set(tx+radius*Math.cos(phi)*Math.sin(theta),ty+radius*Math.sin(phi),tz+radius*Math.cos(phi)*Math.cos(theta));
    camera.lookAt(tx,ty,tz);
    head.position.set(f.tip[0],f.tip[2],-f.tip[1]);carriage.position.x=f.tip[0];
    for(const part of [rail,rod]){part.scale.y=(148-f.tip[2]-60)/76;part.position.y=60+part.scale.y*38}
    source(f.water);target(f.inside);if(waste)waste(f.waste);
    let height=f.tool/(1000*Math.PI*4.46**2);
    tipFill.scale.y=Math.max(.01,height);tipFill.position.y=6+height/2;tipFill.visible=tipNose.visible=f.tool>0;
    piston.position.y=7+(f.stroke==null?height:Math.max(height,f.stroke/(1000*Math.PI*4.46**2)));shaft.scale.y=(32-piston.position.y)/12;shaft.position.y=(32+piston.position.y)/2;
    stain.visible=f.rim>0;stain.scale.set(1.45,Math.cbrt(f.rim/1000),1.6);
    beads.forEach((b,i)=>{
      const p=f.drops[i];b.visible=!!p;
      if(p){b.position.set(p[0],p[2],-p[1]);b.scale.setScalar(Math.cbrt(p[3]*.00075/Math.PI))}
    });
    display((f.reading/1e6).toFixed(3)+" g");
    renderer.render(scene,camera);
  }
  return {views,draw};
}

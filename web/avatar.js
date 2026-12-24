import * as T from './three-vrm.js';

const el=id=>document.getElementById(id);
const colors=['hair','iris','skin','coat','scarf'];
const fields=['name','author','usage','ears',...colors];
const themes=[
 ['#343152','#18adba','#ffdbbb','#394861','#33bab4'],
 ['#f5c2d3','#aa588b','#ffdfcf','#6d517e','#e75983'],
 ['#66382e','#95ca44','#d99c77','#294c43','#ff9950']
];
const stage=el('stage');
let scene,camera,renderer,controls,vrm,helper,pose=0,zoom=0,requestId=0;
const loader=new T.GLTFLoader();
loader.register(parser=>new T.VRMLoaderPlugin(parser));

function output(text,error=false){
 el('result').textContent=text;
 el('result').classList.toggle('error',error);
}
function active(group,index){
 [...el(group).children].forEach((b,i)=>b.classList.toggle('active',i===index));
}
function buttons(group,fn){
 [...el(group).children].forEach((b,i)=>b.onclick=()=>{active(group,i);fn(i)});
}
function paint(){
 const values=colors.map(k=>el(k).value);
 active('themes',themes.findIndex(t=>t.every((c,i)=>c===values[i])));
 vrm?.scene.traverse(obj=>{
  const material=obj.material;
  if(material&&colors.includes(material.name))material.color.set(el(material.name).value);
 });
}
function palette(i){
 colors.forEach((k,j)=>el(k).value=themes[i][j]);
 paint();
}
function frame(i){
 zoom=i;
 if(!controls)return;
 const y=i?1.117:.735;
 const dist=(i ? .62 : 1.23)/Math.min(1,camera.aspect*1.08);
 controls.target.set(0,y,0);
 camera.position.set(0,y,dist*1.98);
 controls.update();
}
function resize(){
 if(!renderer)return;
 const {clientWidth:w,clientHeight:h}=stage;
 renderer.setSize(w,h,false);
 camera.aspect=w/h;
 camera.updateProjectionMatrix();
 frame(zoom);
}
async function changeModel(){
 const serial=++requestId;
 el('loading').hidden=false;
 el('loading').textContent='3D 모델을 불러오는 중…';
 try{
  const result=await loader.loadAsync('/avatar-'+el('ears').value+'.vrm');
  if(serial!==requestId)return;
  if(vrm){
   scene.remove(helper,vrm.scene);
   helper.dispose();
   vrm.scene.traverse(o=>{o.geometry?.dispose();o.material?.dispose()});
  }
  vrm=result.userData.vrm;
  scene.add(vrm.scene);
  helper=new T.SkeletonHelper(vrm.scene);
  helper.material.depthTest=false;
  helper.material.transparent=true;
  helper.renderOrder=10;
  helper.visible=el('bones').getAttribute('aria-pressed')==='true';
  scene.add(helper);
  paint();
  el('loading').hidden=true;
 }catch(e){el('loading').textContent='모델 표시 실패 · '+e.message}
}

function animate(t,dt){
 const bone=name=>vrm.humanoid.getNormalizedBoneNode(name);
 const wave=pose===1,walk=pose===2,bind=pose===3;
 const phase=t*4.9;
 const gait=walk?Math.sin(phase):0;
 bone('head').rotation.set(walk ? .036*Math.cos(phase*2):0,+el('yaw').value*Math.PI/180,
   -el('tilt').value*Math.PI/180,'YXZ');
 bone('chest').rotation.set(0,.065*gait,wave?-.04:0);
 bone('hips').rotation.set(0,-.055*gait,walk ? .038*Math.cos(phase):0);
 for(const [side,sign] of [['left',1],['right',-1]]){
  const raised=side==='left'&&wave;
  const arm=bone(side+'UpperArm'),elbow=bone(side+'LowerArm');
  arm.rotation.set(.52*sign*gait,0,bind?0:raised?-.28:-1.18*sign,'XYZ');
  elbow.rotation.set(0,0,raised?1.64+.24*Math.sin(6*t):0);
  bone(side+'Hand').rotation.z=raised ? .24*Math.sin(6*t+.3):0;
  bone(side+'UpperLeg').rotation.x=-.48*sign*gait;
  bone(side+'LowerLeg').rotation.x=walk ? .55*Math.max(0,-sign*Math.cos(phase)):0;
  bone(side+'Foot').rotation.x=walk?-.2*sign*Math.cos(phase):0;
  if(pose===4){
   const value=joint=>Number(el(side+joint).value)*Math.PI/180;
   arm.rotation.z=sign*value('Arm');
   elbow.rotation.z=sign*value('Elbow');
   bone(side+'LowerLeg').rotation.x=value('Knee');
  }
 }
 const expressions=vrm.expressionManager,face=el('face').value,mouth=el('mouth').value;
 expressions.resetValues();
 if(face)expressions.setValue(face,1);
 if(el('auto').checked&&!face)expressions.setValue('blink',Math.max(0,1-Math.abs((t%4.1)-3.8)*9));
 if(mouth==='talk'){
  const vowels=['aa','oh','ih','ee','ou'];
  expressions.setValue(vowels[Math.floor(t*4)%5],Math.pow(Math.sin(t*Math.PI*4),2)*.92);
 }else if(mouth)expressions.setValue(mouth,1);
 vrm.update(dt);
}
function init(){
 scene=new T.Scene();
 camera=new T.PerspectiveCamera(38,1,.02,25);
 renderer=new T.WebGLRenderer({antialias:true,alpha:true,powerPreference:'low-power'});
 renderer.setPixelRatio(Math.min(devicePixelRatio,1.7));
 stage.appendChild(renderer.domElement);
 controls=new T.OrbitControls(camera,renderer.domElement);
 controls.enablePan=false;
 controls.minDistance=.55;
 controls.maxDistance=5;
 controls.minPolarAngle=.46;
 controls.maxPolarAngle=2.38;
 scene.add(new T.HemisphereLight(0xfff9ff,0xffdfed,1.9));
 const key=new T.DirectionalLight(0xfff4e0,1.85);
 key.position.set(-2,4,4);
 const rim=new T.DirectionalLight(0xc4cbff,2.4);
 rim.position.set(1,3,-3);
 scene.add(key,rim);
 const grid=new T.GridHelper(4,24,0x8c81be,0x776fa1);
 grid.material.transparent=true;
 grid.material.opacity=.34;
 scene.add(grid);
 resize();
 new ResizeObserver(resize).observe(stage);
 changeModel();
 let last=0;
 const tick=ms=>{
  requestAnimationFrame(tick);
  if(document.hidden||ms-last<32)return;
  const dt=Math.min(.1,(ms-last)/1000);
  last=ms;
  if(vrm)animate(ms/1000,dt);
  controls.update();
  renderer.render(scene,camera);
 };
 requestAnimationFrame(tick);
}

async function post(url,body){
 const res=await fetch('/api/avatar/'+url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 const data=await res.json();
 if(!res.ok)throw Error(data.error||'저장 오류');
 return data;
}
el('creator').onsubmit=async e=>{
 e.preventDefault();
 const payload=Object.fromEntries(fields.map(k=>[k,el(k).value.trim()]));
 if(!payload.name||!payload.author)return output('이름과 제작자 정보를 입력하세요.',true);
 el('save').disabled=true;
 try{
  const result=await post('export',payload);
  output('저장 완료 · '+Math.round(result.size/1024)+' KiB\n'+result.file);
  el('open').hidden=false;
 }catch(e){output(e.message,true)}
 finally{el('save').disabled=false}
};
el('open').onclick=()=>post('open',{}).catch(e=>output(e.message,true));
el('load').onclick=()=>el('file').click();
el('file').onchange=async e=>{
 const file=e.target.files[0];
 if(!file)return;
 try{
  if(file.size>16384)throw Error();
  const data=JSON.parse(await file.text());
  if(!fields.every(k=>typeof data[k]==='string')||
    !colors.every(k=>/^#[0-9a-f]{6}$/i.test(data[k]))||
    !['human','cat'].includes(data.ears)||!['corporation','personalProfit','personalNonProfit'].includes(data.usage))throw Error();
  fields.forEach(k=>el(k).value=data[k]);
  if(renderer)await changeModel();
  paint();
  output('설정을 불러왔습니다.');
 }catch{output('아바타와 함께 저장된 설정 JSON을 선택하세요.',true)}
 finally{el('file').value=''}
};
buttons('themes',palette);
buttons('poses',i=>{pose=i;el('joints').hidden=i!==4});
buttons('zoom',frame);
colors.forEach(k=>el(k).oninput=paint);
el('ears').onchange=()=>renderer&&changeModel();
el('reset').onclick=()=>palette(0);
el('bones').onclick=()=>{
 if(!helper)return;
 helper.visible=!helper.visible;
 el('bones').setAttribute('aria-pressed',String(helper.visible));
};
const emotes=['happy','relaxed','surprised'];
el('face').onchange=()=>{if(emotes.includes(el('face').value))el('mouth').value=''};
el('mouth').onchange=()=>{if(emotes.includes(el('face').value))el('face').value=''};
el('home').onclick=()=>{
 el('face').value=el('mouth').value='';
 el('yaw').value=el('tilt').value=0;
 el('auto').checked=true;
 el('joints').hidden=true;
 el('joints').querySelectorAll('input').forEach(input=>input.value=input.defaultValue);
 active('poses',pose=0);
 active('zoom',0);frame(0);
};
async function resources(){
 try{
  const data=await (await fetch('/api/resources')).json();
  el('stats').textContent=Number.isFinite(data.gpu)?'GPU '+data.gpu+'%   ·   VRAM 여유 '+(data.vramFree/1073741824).toFixed(1)+' GiB':'';
 }catch{el('stats').textContent='서버 연결 끊김'}
}
resources();setInterval(resources,2000);
try{init()}catch(e){el('loading').textContent='WebGL 미리보기를 시작하지 못했습니다. VRM 저장은 가능합니다. '+e.message}

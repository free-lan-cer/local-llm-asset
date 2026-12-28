import * as T from './three-vrm.js';

// Render on demand so an idle preview doesn't keep a second GPU workload alive.
export function mount(host){
 const scene=new T.Scene(),camera=new T.PerspectiveCamera(35,1,.02,24);
 const renderer=new T.WebGLRenderer({alpha:true,antialias:true,powerPreference:'low-power'});
 renderer.setPixelRatio(Math.min(devicePixelRatio,2));
 const controls=new T.OrbitControls(camera,renderer.domElement);
 controls.enablePan=false;
 controls.minDistance=.6;controls.maxDistance=8;
 const key=new T.DirectionalLight(0xfff6ec,2.1),rim=new T.DirectionalLight(0xc3d9ff,2.4);
 key.position.set(-2,4,4);rim.position.set(2,2,-3);
 scene.add(new T.HemisphereLight(0xfffcff,0xe1dcee,1.85),key,rim);
 const draw=()=>renderer.render(scene,camera);
 let disposed=false,root;
 function resize(){
  const w=host.clientWidth,h=host.clientHeight;
  if(!w||!h||!root)return;
  renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();
  const center=controls.target;
  const d=host.radius/Math.min(1,camera.aspect);
  camera.position.set(0,center.y,d);
  controls.update();draw()
 }
 function release(obj){
  obj.traverse(item=>{item.geometry?.dispose();item.material?.dispose()})
 }
 const observer=new ResizeObserver(resize);
 new T.GLTFLoader().loadAsync('/file/'+host.dataset.model).then(gltf=>{
  if(disposed){release(gltf.scene);return}
  root=gltf.scene;
  scene.add(root);
  let yMin=Infinity,yMax=-Infinity,r=0;
  root.traverse(item=>{
   if(!item.geometry)return;
   item.geometry.computeBoundingBox();
   const {min,max}=item.geometry.boundingBox;
   yMin=Math.min(yMin,min.y);yMax=Math.max(yMax,max.y);
   r=Math.max(r,Math.abs(min.x),Math.abs(max.x),Math.abs(max.z),Math.abs(min.z))
  });
  controls.target.set(0,(yMax+yMin)/2,0);
  host.radius=Math.max((yMax-yMin)*.5,r)*3.95;
  renderer.domElement.setAttribute('aria-label','3D 모델 · 드래그로 회전');
  host.replaceChildren(renderer.domElement);
  controls.addEventListener('change',draw);
  observer.observe(host);resize()
 }).catch(()=>{if(!disposed)host.nextElementSibling.textContent='GLB를 표시하지 못했습니다. 파일을 내려받아 확인하세요.'});
 return ()=>{
  disposed=true;observer.disconnect();controls.dispose();
  if(root)release(root);
  renderer.dispose();renderer.forceContextLoss()
 }
}

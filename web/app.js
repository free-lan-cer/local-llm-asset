const $=id=>document.getElementById(id), val=id=>$(id).value, set=(id,v)=>$(id).value=v??'', show=(id,v)=>$(id).hidden=!v;
const paths={
 studio:'M3 3h7v7H3z M14 14h7v7h-7z M3 14h7v7H3z M17.5 2v9 M13 6.5h9',
 grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 queue:'M9 5h12M9 12h12M9 19h12M3 5h1M3 12h1M3 19h1',
 bookmark:'M6 21V5q0-2 2-2h8q2 0 2 2v16l-6-4z',
 gear:'M10 2h4l.7 2.7 2 .9L19 4.3l2.6 4.2-2.1 2v3l2.1 2-2.6 4.2-2.3-1.3-2 .9L14 22h-4l-.7-2.7-2-.9L5 19.7l-2.6-4.2 2.1-2v-3l-2.1-2L5 4.3l2.3 1.3 2-.9z M15.3 12a3.3 3.3 0 1 0-6.6 0 3.3 3.3 0 1 0 6.6 0',
 image:'M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2z M3 17l5-5 4 4 4-5 5 5 M10 8a1.5 1.5 0 1 0-3 0 1.5 1.5 0 1 0 3 0',
 wave:'M2 10v4 M6 7v10 M10 3v18 M14 8v8 M18 5v14 M22 10v4',
 music:'M9 17V5l12-2v12M9 17a3.5 3 0 1 0-7 0 3.5 3 0 1 0 7 0 M21 15a3.5 3 0 1 0-7 0 3.5 3 0 1 0 7 0 M9 9l12-2',
 folder:'M2 7V5q0-2 2-2h5l3 3h8q2 0 2 2v10q0 2-2 2H4q-2 0-2-2z M2 10h20',
 dice:'M11 3q1-1 2 0l8 8q1 1 0 2l-8 8q-1 1-2 0l-8-8q-1-1 0-2z M12 7h.1 M12 17h.1 M7 12h.1 M17 12h.1 M12 12h.1',
 sliders:'M3 6h4m4 0h10M3 18h10m4 0h4M9 4a2 2 0 1 0 .01 4A2 2 0 0 0 9 4M15 16a2 2 0 1 0 .01 4A2 2 0 0 0 15 16',
 down:'m6 9 6 6 6-6',right:'m9 6 6 6-6 6',close:'M6 6l12 12M18 6 6 18',
 spark:'M10 4q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9z M19 2v6m-3-3h6 M4 3v4M2 5h4',
 zoom:'M3 9V4h5M16 4h5v5M21 15v5h-5M8 20H3v-5',
 redo:'M4 10a8 8 0 1 1 1 7 M4 4v6h6',
 download:'M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4',
 info:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 11v5m0-9v.4'
};
const icon=n=>'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+paths[n]+'"/></svg>';
document.querySelectorAll('[data-i]').forEach(x=>x.outerHTML=icon(x.dataset.i));
const esc=x=>String(x??'').replace(/[&<>"']/g,s=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[s]));
const groups={image:['image','model','background','character','sprite','icon','effect','ui'],sfx:['attack','magic','explosion'],music:['music','theme','battle','boss']};
const typeOf=k=>Object.keys(groups).find(m=>groups[m].includes(k));
const examples={
 image:'은발의 성인 별빛 마법사 한 명, 머리부터 부츠까지 전신. 남색 코트와 금색 브로치, 초승달 지팡이. 섬세한 머릿결과 옷감, 새벽빛이 비치는 천문대.',
 model:'은색 단발머리와 청록색 눈, 남색 로브와 하늘색 목도리, 금색 장식, 초승달 지팡이와 뾰족한 모자를 쓴 SD 마법사',
 music:'High-speed Japanese arcade boss theme, 190 BPM, D minor, cascading acoustic piano runs, bright synth brass lead, melodic electric bass, tight acoustic drums. Alternate the brass melody with piano responses, then build to a full-band climax. Instrumental, seamless loop.',
 background:'해 질 녘 황금빛 구름 아래, 청록색 강이 굽이치는 계곡과 절벽 위의 고대 성. 멀리 보이는 산맥과 들꽃이 핀 언덕.',
 character:'에메랄드색 후드와 금빛 머리띠를 두른 은발의 엘프 궁수, 숲의 아침 햇살',
 sprite:'붉은 목도리와 가죽 장화를 착용한 작은 여우 탐험가, 한 명의 전신 정면 모습',
 icon:'어둠 속에서 붉은 불꽃에 둘러싸인 한 자루의 은검, 대각선 구도',
 effect:'보랏빛 번개가 휘감는 원형 마법 폭발, 푸른 빛의 입자',
 ui:'남색 바탕에 금색 세공과 작은 사파이어로 장식한 가로로 긴 빈 대화창',
 attack:'단검 한 번을 빠르게 휘두르는 날카로운 무기 효과음. 짧은 공기 마찰과 얇은 금속 칼날이 스치는 소리. 단발성, 깨끗한 녹음.',
 magic:'얼음 수정이 공중으로 떠오르며 반짝이는 맑은 종소리와 짧은 잔향',
 explosion:'거대한 운석이 대기를 가르며 떨어진다. 거친 바람, 강렬한 충돌, 돌 파편이 흩어지는 소리, 낮고 깊은 폭발 잔향.',
 theme:'서정적인 판타지 RPG 탐험 음악. 따뜻한 현악기, 피아노, 목관과 하프. 신비롭고 조용한 도입, 기억하기 쉬운 주선율, 중반의 화성 변화, 잔잔한 마무리. 보컬 없는 연주곡.',
 battle:'긴박한 추격전. 빠른 현악 오스티나토와 타악기, 힘 있는 저음, 긴장과 해소가 교차하는 멜로디, 중반의 새로운 악기 구성. 보컬 없는 연주곡.',
 boss:'최종 보스전. 어두운 단조, 강렬한 금관과 현악, 웅장한 타악기. 긴장감 있는 도입부터 급격한 고조와 극적인 클라이맥스, 어두운 여운. 보컬 없는 연주곡.'
};
let state,tab='studio',mode='image',selected,focusJob,lastView='',lastList='',timer,qty=1,loading=false;
const drafts={};
const find=id=>state.jobs.find(j=>j.id===id);
const done=()=>state.jobs.filter(j=>j.status==='done');
const compareIds=new URLSearchParams(location.search).getAll('compare');
function comparisonPair(){
 if(compareIds.length!==2||compareIds[0]===compareIds[1])return [];
 const pair=compareIds.map(find);
 return pair.every(j=>j?.status==='done'&&j.meta.music_plan)?pair:[]
}
function latestByKind(){
 if(mode==='image')return done().filter(j=>typeOf(j.spec.kind)==='image').slice(0,6);
 const seen=new Set();
 return done().filter(j=>{const k=j.spec.kind;if(typeOf(k)!==mode||seen.has(k))return false;seen.add(k);return true})
}
const active=j=>j&&['running','queued'].includes(j.status);
const title=j=>j.title||j.spec.prompt;
const size=j=>j.meta.triangles?j.meta.triangles.toLocaleString()+' 삼각형':j.meta.width?j.meta.width+' × '+j.meta.height:j.meta.seconds+'초';
const ext=j=>j.file.split('.').pop().toUpperCase();
const audioModel=j=>typeOf(j.spec.kind)==='image'?'':j.meta.model?(j.meta.model.includes('xl_sft')?'ACE-Step 1.5 XL SFT':j.meta.model.includes('acestep')?'ACE-Step 1.5 Turbo':j.meta.model.includes('_medium')?'Stable Audio 3 Medium':'Stable Audio 3 Small')+(j.meta.audio_issue?' · 신호 오류, 재생성 필요':''):'기존 합성';
const visualModel=j=>j.spec.kind==='model'?(j.spec.image_reference?'원화 → GLB':'캐릭터 GLB'):
 j.meta.model?.includes('animagine')?'Animagine XL 4.0 Opt':j.meta.base_image||j.spec.render_3d&&j.spec.image_reference?'원화 → 3D 렌더':'SDXL 1.0';
function toast(msg){
 clearTimeout(timer);$('toast').textContent=msg;show('toast',true);timer=setTimeout(()=>show('toast',false),4200)
}
async function api(path,data){
 const res=await fetch('/api/'+path,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{});
 const json=await res.json();if(!res.ok)throw Error(json.error||'요청 실패');return json
}
function dialog(t,html,large=false){
 $('modalTitle').textContent=t;$('modalBody').innerHTML=html;$('modal').classList.toggle('large',large);
 if(!$('modal').open)$('modal').showModal()
}
function opts(values){return values.map(([k,v])=>'<option value="'+esc(k)+'">'+esc(v)+'</option>').join('')}
let song=false;
let musicSettings={};
let variation=1;
const plannerOverride=()=>musicSettings.reference_mode!=='cover'&&song===!!musicSettings.lyrics&&
 val('prompt').trim()===musicSettings.prompt?musicSettings.music_planner:null;
const autoBgm=()=>!song&&!isCover()&&plannerOverride()==null;
function jobSettings(j){
 const s={...j.spec};
 if(!s.image_reference&&s.image_strength===.58&&s.visual_style!=='game')delete s.image_strength;
 // Old dashboard jobs persisted the default as a user choice. A/B jobs really selected it.
 if(s.music_model==='ace_step_15_xl_sft'&&s.ai&&!j.meta.music_plan?.route&&!j.variant_of&&!j.comparison)
  delete s.music_planner;
 return s
}
$('nextVariation').onclick=()=>{variation++;changed()};
$('prevVariation').onclick=()=>{variation--;changed()};
let reference=null,refMode='timbre',refStart=0,uploading=false,refVersion=0;
let render3d=false, guideId='', guideVersion=0, guideBusy=false, guideStrength=null;
let visualStyle='auto', imageSizes={};
const gameArt=()=>visualStyle==='game'&&mode==='image'&&val('kind')==='image'&&!render3d&&
 !/3\s*d|입체 렌더|피규어|\b(PBR|clay render|low poly)\b/i.test(val('prompt'))&&!$('extendOnly').checked;
function attachGuide(id,strength=null){
 guideVersion++;
 guideId=id||'';
 $('extendOnly').checked=false;
 guideStrength=guideId?strength:null;
 if(guideId)$('imageThumb').src='/image-reference/'+guideId;
 else $('imageThumb').removeAttribute('src');
 show('imageSelected',!!guideId)
}
async function addGuide(file,job){
 if(guideBusy||(!file&&!job))return;
 if(file&&(!file.size||file.size>32*1024*1024))return toast('이미지는 32 MB까지 올릴 수 있습니다.');
 const version=guideVersion;
 guideBusy=true;$('imageUpload').disabled=true;$('imageUse').disabled=true;
 try{
  let item;
  if(job)item=await api('image-reference/from-job',{id:job.id});
  else{
   const res=await fetch('/api/image-reference',{method:'POST',body:file,headers:{'Content-Type':'application/octet-stream'}});
   item=await res.json();
   if(!res.ok)throw Error(item.error||'이미지 연결 실패')
  }
  if(mode==='image'&&version===guideVersion){
   attachGuide(item.id);changed();toast('참고 이미지 연결 · '+item.width+' × '+item.height)
  }
 }catch(e){toast(e.message)}
 finally{guideBusy=false;$('imageUpload').disabled=false;guideButton()}
}
function guideButton(){
 const j=find(selected);
 $('imageUse').disabled=guideBusy||!j||j.status!=='done'||typeOf(j.spec.kind)!=='image'||j.spec.kind==='model'
}
$('imageUpload').onclick=()=>$('imageFile').click();
$('imageFile').onchange=e=>{addGuide(e.target.files[0]);e.target.value=''};
$('imageUse').onclick=()=>addGuide(null,find(selected));
$('imageClear').onclick=()=>{attachGuide('');$('autoReference').checked=false;changed()};
$('imageStrength').oninput=()=>{guideStrength=+val('imageStrength')/100};
$('imageReference').ondragover=e=>e.preventDefault();
$('imageReference').ondrop=e=>{e.preventDefault();addGuide(e.dataTransfer.files[0])};
const isCover=()=>!!reference&&refMode==='cover';
const refTime=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0');
function drawReference(){
 show('refSelected',!!reference);
 if(!reference)return;
 $('refName').textContent=reference.name||'참고 음원 없음 · 다시 업로드하거나 해제하세요.';
 $('refName').title=$('refName').textContent;
 show('refControls',!reference.missing);
 if(reference.missing)return;
 for(const b of document.querySelectorAll('[data-ref-mode]')){
  const active=b.dataset.refMode===refMode;
  b.classList.toggle('active',active);b.setAttribute('aria-pressed',active)
 }
 show('refTone',!isCover());
 $('refHelp').textContent=isCover()?
  '원곡의 흐름과 길이('+refTime(reference.seconds)+')에 맞춰 편곡합니다. 원하는 악기와 분위기를 적어 주세요.':
  '선택한 구간의 음색을 참고해 새 곡을 만듭니다. 30초보다 짧은 구간은 반복해서 분석합니다.';
 $('refSpan').textContent=refTime(refStart)+' – '+refTime(Math.min(reference.seconds,refStart+30));
 $('refPercent').textContent=val('refStrength')+'%'
}
function attachReference(item,s={}){
 refVersion++;
 reference=item||null;refMode=s.reference_mode||'timbre';refStart=s.reference_start||0;
 set('refStrength',Math.round(100*(s.reference_strength??.8)));
 const player=$('refPlayer');
 player.pause();player.removeAttribute('src');
 if(reference&&!reference.missing){
  player.src='/music-reference/'+reference.id;
  if(refStart)player.currentTime=refStart
 }else player.load();
 drawReference()
}
async function addReference(file,job){
 if(uploading||(!file&&!job))return;
 if(file&&(!file.size||file.size>256*1024*1024))return toast('음원은 최대 256 MB까지 업로드할 수 있습니다.');
 const version=refVersion;
 uploading=$('refUpload').disabled=true;$('refUpload').textContent='음원 준비 중…';
 try{
  let item;
  if(job)item=await api('music-reference/from-job',{id:job.id});
  else{
   const res=await fetch('/api/music-reference',{method:'POST',body:file,
    headers:{'Content-Type':'application/octet-stream','X-Asset-Name':encodeURIComponent(file.name)}});
   item=await res.json();
   if(!res.ok)throw Error(item.error||'음원 업로드 실패')
  }
  state.references[item.id]=item;
  if(mode==='music'&&refVersion===version){
   attachReference(item);changed();toast('참고 음원을 연결했습니다.')
  }else toast('참고 음원을 보관함에 저장했습니다.')
 }catch(e){toast(e.message)}
 finally{uploading=$('refUpload').disabled=false;$('refUpload').textContent='＋ 참고 음원 업로드'}
}
function referenceLibrary(){
 const rows=Object.values(state.references).map(r=>'<div class="line refEntry"><button data-ref-id="'+esc(r.id)+'"><b class="clip">'+esc(r.name)+'</b><small>'+refTime(r.seconds)+' · 이 음원 사용</small></button><button class="small" data-ref-delete="'+esc(r.id)+'">삭제</button></div>');
 dialog('참고 음원 보관함','<small>이 PC에 저장된 참고용 복사본입니다. 사용 권한이 있는 음원만 올려 주세요. WAV · MP3 · FLAC · OGG, 최대 16분 40초 / 256 MB</small>'+(rows.join('')||'<p>아직 저장한 음원이 없습니다.</p>'))
}
$('refLibrary').onclick=referenceLibrary;
$('refUpload').onclick=()=>$('refFile').click();
$('refFile').onchange=e=>{addReference(e.target.files[0]);e.target.value=''};
$('refClear').onclick=()=>{attachReference(null);changed()};
$('refStrength').oninput=drawReference;
$('refMark').onclick=()=>{
 const t=Math.floor($('refPlayer').currentTime);
 if(t>reference.seconds-1)return toast('끝까지 1초 이상 남는 위치를 골라 주세요.');
 refStart=t;drawReference()
};
$('musicReference').ondragover=e=>{e.preventDefault();e.currentTarget.classList.add('drag')};
$('musicReference').ondragleave=e=>e.currentTarget.classList.remove('drag');
$('musicReference').ondrop=e=>{e.preventDefault();e.currentTarget.classList.remove('drag');addReference(e.dataTransfer.files[0])};
const musicLength=()=>isCover()?reference.seconds:+val('musicSeconds');
function lyricLengthHint(lines,lyrics){
 const prompt=val('prompt').trim(),previous=prompt===musicSettings.prompt?musicSettings:{};
 const tempo=prompt.match(/(\d{2,3})\s*(?:bpm|비피엠|박\/분)|(?:bpm|비피엠|분당)\s*[:=]?\s*(\d{2,3})/i);
 const bpm=previous.bpm||+(tempo?.[1]||tempo?.[2]);
 const meter=previous.meter||prompt.match(/([234])\s*\/\s*4|(6)\s*\/\s*8/)?.[0]?.[0]||'4';
 if(isCover()||lines<12||!(bpm>=30&&bpm<=300)||meter==='6')return 0;
 const breaks=lyrics.match(/\[(?:intro|instrumental|break|outro)\b[^\]\n]*\]\s*(?=\[|$)/gi)||[];
 const seconds=Math.ceil((lines*2+breaks.length*4)*Number(meter)*60/bpm);
 return seconds<=+$('musicSeconds').max&&musicLength()<seconds*.8?seconds:0
}
$('fitLyrics').onclick=()=>{set('musicSeconds',$('fitLyrics').value);changed()};
const planned=j=>j.meta.music_plan?.planner?'음악 기획':'직접 생성';
const meterName=m=>m==='6'?'6/8':m+'/4';
function count(n){
 qty=Math.max(1,Math.min(8,n));$('qty').textContent=qty;
 $('generateText').textContent=mode==='music'?'전체 곡 생성':mode==='image'?(val('kind')==='model'?'3D 모델 생성':val('kind')==='icon'?'스킬 아이콘 생성':render3d?'3D 렌더 생성':'이미지 생성'):'에셋 생성'
}
function changed(){
 const music=mode==='music';
 $('chars').textContent=val('prompt').length+' / '+$('prompt').maxLength;
 $('lyricChars').textContent=val('lyrics').length+' / '+$('lyrics').maxLength;
 if(music&&song){
  const lyrics=val('lyrics').replace(/\\[ \t]*$/gm,'');
  const lines=lyrics.replace(/\[[^\]\n]*\]/g,'').split('\n').filter(line=>line.trim()).length;
  const seconds=musicLength();
  $('lyricPace').textContent=lines&&seconds>0?lines+'행 · 간주 포함 평균 '+(seconds/lines).toFixed(1)+'초/행':'';
  const roomy=lyricLengthHint(lines,lyrics);
  show('fitLyrics',!!roomy);
  $('fitLyrics').value=roomy;
  $('fitLyrics').textContent='한 행에 두 마디씩 여유 있게 · '+refTime(roomy)+'로 변경'
 }
 $('helper').textContent=$('ai').checked?'Gemma로 프롬프트 다듬기':'원문 사용 · 영어 권장';
 const img=mode==='image',mesh=img&&val('kind')==='model',skill=img&&val('kind')==='icon';
 show('imageHeader',img);show('typeRow',mode==='sfx');show('musicHeader',music);show('assetSize',!music);
 show('imageHint',img);
 show('imageReference',img);
 const renderMode=render3d||/3\s*d|입체 렌더|피규어|\b(PBR|clay render|low poly)\b/i.test(val('prompt'));
 show('autoReferenceLabel',img&&(mesh||renderMode)&&!guideId);
 const canExtend=img&&!!guideId&&!mesh&&!render3d&&!skill;
 const extend=canExtend&&$('extendOnly').checked;
 show('visualStyle',img&&!mesh&&!extend&&!skill);
 for(const b of $('visualStyle').querySelectorAll('[data-look]')){
  if(b.dataset.look==='game')b.hidden=renderMode;
  b.setAttribute('aria-pressed',b.dataset.look===(renderMode&&visualStyle==='game'?'auto':visualStyle));
  if(b.dataset.look==='anime')b.textContent=renderMode?'애니 3D':'애니 원화';
  if(b.dataset.look==='painted')b.textContent=renderMode?'반실사 3D':'반실사'
 }
 show('extendOnlyLabel',canExtend);
 set('imageStrength',Math.round((guideStrength??(renderMode ? .46 : gameArt() ? .66 : .58))*100));
 show('imageStrengthLabel',!mesh&&!extend);
 $('alpha').disabled=extend;
 if(extend)$('alpha').checked=false;
 show('modelRefHint',mesh);
 $('imagePercent').textContent=val('imageStrength')+'%';
 $('prompt').required=!(img&&guideId);
 show('modelOptions',mesh);
 $('imageHint').textContent=skill?'한 칸에 들어갈 스킬 하나를 설명하세요. 자동 크기는 256 × 256입니다. 고급 설정에서 배경을 투명하게 만들 수 있어요.':
  extend?'출력 크기를 선택하세요. 인물과 구도는 유지하고 부족한 방향으로 배경을 이어 그립니다.':
  mesh?'원화의 체형·의상·색을 참고해 사람형 부품을 조합한 정적 GLB입니다. 세부 형상은 단순화됩니다.':
  renderMode?'원화에 입체 재질과 조명을 적용한 이미지입니다. 회전하려면 모델 · GLB를 선택하세요.':
  gameArt()?'형태와 재질이 또렷한 게임 원화입니다. 참고 그림을 연결하면 기본 66%로 원본을 유지합니다.':
  '인물은 기본 정면 전신입니다. 원하는 화풍과 비율, 크기까지 적어 보세요. 예) 9:16, 1080×1920';
 for(const b of document.querySelectorAll('[data-output]')){
  const on=b.dataset.output===(mesh?'model':skill?'icon':render3d?'render':'image');
  b.classList.toggle('active',on);b.setAttribute('aria-pressed',on)
 }
 for(const k of ['resolution','imageFields','stepsLabel'])show(k,img&&!mesh);
 show('musicReference',music);
 show('variationTools',music&&!isCover()&&plannerOverride()!==false);
 $('nextVariation').title='공통 편곡을 유지하고 이어지는 멜로디를 바꿉니다';
 $('variationLabel').textContent='변주 '+variation;
 $('prevVariation').disabled=variation<=1;
 $('nextVariation').disabled=variation>=2147483647;
 show('more',!music);show('aiLabel',!music&&!mesh);show('musicLength',music&&!isCover());
 $('musicTime').textContent=music&&+val('musicSeconds')>0?refTime(+val('musicSeconds'))+' / 16:40':'최대 16:40';
 show('lyricsLabel',music&&song);show('loopLabel',music&&!song&&!isCover());
 show('sample',music&&(!isCover()||musicLength()>30));show('sampleNote',!$('sample').hidden);
 $('sampleNote').textContent=isCover()?'30초 시안은 원곡의 처음 30초를 편곡합니다.':
  autoBgm()?'배경음은 주선율과 곡 전개를 먼저 기획합니다. 다른 멜로디를 원하면 다음 변주를 선택하세요.':
  plannerOverride()!==false?'같은 프롬프트와 변주 번호로 기본 편곡을 유지합니다. 다른 멜로디를 원하면 다음 변주를 선택하세요.':
  '음악 기획을 끈 설정입니다. 같은 편곡에서도 시드에 따라 멜로디가 달라집니다.';
 show('writeLyrics',music&&song&&!val('lyrics').trim());
 $('lyrics').required=music&&song;
 $('prompt').placeholder=music?(song?'예) 청량한 한국어 팝, 맑은 여성 보컬, 기타와 드럼, 후렴에서 화음이 겹치는 노래':'예) 185 BPM의 탄막 슈팅 게임 음악. 빠른 피아노 속주에 밝은 신스 브라스가 응답하고 드럼이 몰아치는 전개.'): '만들고 싶은 에셋을 설명해 주세요.';
 document.querySelectorAll('[data-song]').forEach(b=>{
  const active=(b.dataset.song==='yes')===song;
  b.classList.toggle('active',active);b.setAttribute('aria-pressed',active)
 });
 count(qty);
 if(img){
  $('prompt').placeholder=skill?examples.icon:extend?'이어 그릴 풍경을 적거나 비워 두세요.':guideId?'바꾸고 싶은 부분을 적거나 비워 두세요.':mesh?examples.model:'예) 은발 여성 기사의 전신, 청록색 갑옷과 흰 망토. 차가운 아침빛.';
  $('helper').textContent=$('ai').checked?'로컬 Gemma로 구도·번역 확인':
   /[가-힣ぁ-ヿ一-鿿]/.test(val('prompt'))?(gameArt()?'Gemma 번역만 · 구도 검사 끔':'원문 사용 · 번역하려면 켜세요'):'원문 사용 · 영어 권장'
 }
 show('dimensions',img&&!mesh&&val('size')==='custom');
 for(const id of ['width','height','duration','musicSeconds','steps','lyrics'])$(id).disabled=!!$(id).closest('[hidden]')
}
function setup(kind,s={}){
 mode=typeOf(kind);
 const img=mode==='image',music=mode==='music';
 render3d=img&&kind!=='icon'&&!!s.render_3d;
 visualStyle=s.visual_style||(kind==='image'&&!s.prompt?'game':'auto');imageSizes={};
 attachGuide(img?s.image_reference:'',s.image_strength);
 $('extendOnly').checked=!!s.extend_only;
 document.querySelectorAll('[data-mode]').forEach(b=>b.classList.toggle('active',b.dataset.mode===mode));
 $('kind').innerHTML=opts(groups[mode].map(k=>[k,state.kinds[k]]));set('kind',img&&!['model','icon'].includes(kind)?'image':kind);
 show('soundLabel',!img);show('length',mode==='sfx');
 song=!!s.lyrics;
 musicSettings=music?s:{};
 variation=musicSettings.music_variation??1;
 set('lyrics',s.lyrics);
 $('loop').checked=s.loop_mode==='on'||(s.loop_mode!=='off'&&/loop|루프|반복 재생/i.test(s.prompt||''));
 $('prompt').rows=music?5:img?7:4;
 let text=s.prompt??(music||img?'':examples[kind]);
 if(img&&s.style&&s.style!=='판타지 일러스트'&&!text.includes(s.style))text+='\n'+s.style;
 set('prompt',text);set('seed',s.seed);set('negative',s.negative??state.negative);
 set('steps',s.steps??28);set('duration',s.duration??(kind==='attack'?1.2:kind==='explosion'?5:2));
 set('musicSeconds',Math.round(s.music_seconds??120));set('format',s.format??'png');set('sound',s.sound??'wav');
 attachReference(music&&s.reference_id?(state.references[s.reference_id]||{id:s.reference_id,missing:true}):null,s);
 $('ai').checked=s.ai??!music;$('alpha').checked=s.alpha??['sprite','effect'].includes(kind);
 $('imageRefine').checked=s.image_refine??true;
 $('autoReference').checked=s.auto_reference??true;
 if(img){
  const choices=['768x1344','832x1216','1080x1920','1440x2560','2160x3840','1024x1024','2048x2048','1344x768','1280x720','1920x1080','2560x1440','3840x2160','512x512','256x256','128x128','96x96','64x64','48x48','32x32'];
  $('size').innerHTML=opts([['auto','자동 · 프롬프트 우선'],...choices.map(v=>[v,v.replace('x',' × ')]),['custom','직접 입력']]);
  const chosen=s.width+'x'+s.height;
  set('size',!s.width&&!s.height?'auto':choices.includes(chosen)?chosen:'custom');set('width',s.width||1024);set('height',s.height||1024)
 }
 count(s.count||1);changed();
 $('recentTitle').textContent=music?'최근 음악':img?'최근 이미지 및 모델':'최근 효과음';
 lastList='';draw()
}
function spec(){
 let d={kind:val('kind'),prompt:val('prompt').trim(),seed:val('seed')===''?null:+val('seed'),count:qty,ai:$('ai').checked};
 if(mode==='image'){
  d.auto_reference=$('autoReference').checked;
  if(guideId){
   d.image_reference=guideId;
   if(!d.prompt)d.prompt=d.ai?'참고 이미지의 대상, 색상, 구도를 유지해 주세요.':'Preserve the subject, colors and composition of the reference image';
  }
  if(d.kind==='model')return {...d,ai:true};
  if(d.kind!=='icon')d.visual_style=visualStyle==='game'&&!gameArt()?'auto':visualStyle;
  if(gameArt()&&!d.ai&&/[가-힣ぁ-ヿ一-鿿]/.test(d.prompt))d.image_translate=true;
  if(guideId&&!render3d&&d.kind!=='icon'&&$('extendOnly').checked){
   d.extend_only=true
  }
  if(guideId&&guideStrength!=null)d.image_strength=guideStrength;
  Object.assign(d,{render_3d:render3d,image_refine:$('imageRefine').checked,steps:+val('steps'),negative:val('negative'),alpha:$('alpha').checked,format:val('format')});
  if(val('size')!=='auto'){
   const dims=val('size')==='custom'?[val('width'),val('height')]:val('size').split('x');
   Object.assign(d,{width:+dims[0],height:+dims[1]})
  }
 }else if(mode==='music'){
  const previous=musicSettings;
  const lyrics=song?val('lyrics').trim():'';
  Object.assign(d,{kind:'music',count:1,ai:true,lyrics,music_seconds:musicLength(),
   music_model:'ace_step_15_xl_sft',music_master:true,sound:'wav',music_variation:variation,
   loop_mode:!song&&!isCover()&&$('loop').checked?'on':'off'});
  if(reference)Object.assign(d,{reference_id:reference.id,reference_mode:refMode,
   reference_start:isCover()?0:refStart,reference_strength:+val('refStrength')/100});
  if(d.prompt===previous.prompt){
   for(const k of ['bpm','keyscale','meter','structure','music_steps','music_cfg','music_temperature'])if(previous[k]!=null)d[k]=previous[k]
  }
  if(plannerOverride()!=null)d.music_planner=plannerOverride();
  if(autoBgm()&&(variation!==(previous.music_variation??1)||previous.prompt!==d.prompt||previous.lyrics))d.seed=null;
 }else Object.assign(d,{duration:+val('duration'),sound:val('sound')});
 return d
}
function thumb(j){
 const m=typeOf(j.spec.kind);
 return '<span class="thumb '+(j.spec.alpha?'check ':'')+(j.meta.height>j.meta.width||j.spec.kind==='model'?'vertical ':'')+(j.id===selected?'selected ':'')+(m==='image'?'':'audio')+'">'+
 (m==='image'?'<img alt="'+esc(title(j))+'" loading="lazy" src="/thumb/'+j.id+'">':icon(m==='music'?'music':'wave'))+'</span>'
}
function musicResult(j){
 const p=j.meta.music_plan,q=j.meta.quality;
 if(!p)return '';
 const pair=comparisonPair(),index=pair.indexOf(j);
 const other=index>=0?pair[1-index]:done().find(x=>x.id===j.variant_of||x.variant_of===j.id||
  (j.comparison&&x.comparison===j.comparison&&x.id!==j.id));
 const alternate=p.reference?.mode!=='cover'&&(q?.limited_highs||q?.concentrated_pitches||q?.static_tone||q?.phase_issue||q?.stuck_tone||q?.weak_pulse||q?.pulse_drift?.length||q?.tuning_drift?.length)?
  '<button class="secondary" data-action="alternate">같은 시드로 다른 편곡 생성</button>':'';
 const badges=[j.spec.lyrics?'노래':'배경음악','설정 '+p.bpm+' BPM'];
 if(j.processed_from)badges.push('지속음 보정본');
 if(index>=0)badges.unshift(index===0?'버전 A':'버전 B');
 const switchText=index>=0?(index===0?'버전 B 듣기':'버전 A 듣기'):other?planned(other)+' 버전 듣기':'';
 if(j.spec.music_model==='ace_step_15')badges.push('빠른 시안');
 if(q?.crossfade_ms)badges.push('반복 재생');
 if(p.reference)badges.push(p.reference.mode==='cover'?'원곡 편곡':'음색 참고');
 if(p.route==='planned_bgm')badges.push('연주 기획');
 if(p.route==='recovery_bgm')badges.push('반복 감지 · 직접 합성');
 if(p.variation&&(p.planner||p.route==='direct_bgm'))badges.push('변주 '+p.variation);
 return '<div class="musicResult"><div class="line"><div class="tags">'+badges.map(v=>'<span>'+esc(v)+'</span>').join('')+
 '</div><button class="secondary" data-action="useReference">이 곡 참고</button>'+(other?'<button class="secondary" data-switch="'+other.id+'">'+switchText+' '+icon('right')+'</button>':alternate)+
 '</div>'+(j.processed_from&&q?.tone_lock?'<small class="warning">보정 후에도 지속음이 남아 있습니다. 원곡의 연주 패턴은 그대로입니다.</small>':'')+
 (q?.warnings?.length?'<small class="warning">'+esc(q.warnings.join(' · '))+'</small>':'')+'</div>'
}
function musicDetails(data){
 const p=data.details.music_plan,q=data.details.quality;
 if(!p)return '';
 const g=data.details.audio_workflow['5'].inputs;
 const guidance=data.details.audio_workflow['12']?.class_type==='AssetForgeAceAPG'?'APG ':'CFG ';
 const check=p.code_check,r=p.reference;
 const stages=p.movements?.stages;
 const arc=stages?.length?'<h3>배경음 구간별 기획</h3><small>'+esc(stages.map((part,i)=>{
   const start=i?stages[i-1].end/5:0;
   return refTime(start)+' '+part.label;
 }).join(' · '))+'</small>'+
 (q?.movement_levels_db?'<small>도입부터 절정까지 가장 큰 구간을 기준으로 한 평균 신호 레벨<br>'+
 esc(q.movement_levels_db.map((v,i)=>stages[i].label+' '+v+' dB').join(' · '))+'</small>':'')+
 (q?.climax_rise_db!=null?'<small>전환 → 절정 · '+esc(q.climax_rise_db)+' dB · 대역별 에너지 분포 변화 '+esc(q.climax_shift_pct)+'%</small>':'')+
 '<small>시각은 합성 전 기획 기준이며 실제 연주와 다를 수 있습니다.</small>':'';
 const timing=data.details.generation_seconds==null?'':'<h3>음악 생성 시간 · '+esc(data.details.generation_seconds)+'초</h3>'+
   (p.timings||[]).map(({render_seconds,sampling:s},i)=>{
     const detail=s?.reused?'이전 합성 결과 재사용':s?.seconds!=null?
       '소리 합성 '+s.seconds+'초'+(s.fallback?' · 기본 방식으로 재시도':s.preparations?
         ' · 고정 정보 계산 '+s.preparations+'회 · 묶음 처리 '+s.paired+'/'+g.steps+'단계':''):'';
     return '<small>'+esc((i+1)+'차 렌더링 '+render_seconds+'초'+(detail?' · '+detail:''))+'</small>';
   }).join('');
 const concept=p.concept_id&&p.arrangement==='gemma'?'<h3>공통 편곡 · '+esc(p.concept_id.slice(0,8))+'</h3><small>'+
   (p.concept_unsaved?'저장 실패':p.concept_reused?'저장한 편곡 사용':'새 편곡 저장')+(p.planner||p.route==='direct_bgm'?' · 변주 '+p.variation:'')+
   (p.opening?'<br>공통 전주 '+p.opening.codes/5+'초 · '+esc(p.opening.direction):'')+'</small>':'';
 const source=r?'<h3>참고 음원</h3><p>'+esc(r.name)+' · '+(r.mode==='cover'?'원곡 편곡':
  '음색 참고 · '+refTime(r.start)+' – '+refTime(Math.min(r.seconds,r.start+30))+' · '+Math.round(r.strength*100)+'%')+'</p>':'';
 const retry=check?.alternative_pct!=null?'<small>기획 코드 중복률 '+check.primary_pct+'% → '+check.alternative_pct+'%'+
  (check.primary_local!=null?'<br>12초 구간 내 최대 유사도 '+check.primary_local+'% → '+check.alternative_local+'%':'')+
  (check.primary_phrase!=null?'<br>연속 악구의 기획 코드 유사도 '+check.primary_phrase+'% → '+check.alternative_phrase+'%':'')+
  '<br>'+(check.used_alternative?'두 번째':'첫 번째')+' 초안으로 합성했습니다.</small>':'';
 return '<h3>사용한 생성 설정</h3><p>'+esc([p.planner?'1.7B 음악 기획':'직접 생성',p.bpm+' BPM',p.keyscale,meterName(p.timesignature),g.steps+'단계',guidance+g.cfg].join(' · '))+
 '</p><small>연주 시드 '+data.details.render_seed+' · 모델 출력 '+p.render_seconds+'초'+(q?.crossfade_ms?' · 루프 연결 '+q.crossfade_ms+' ms':'')+'</small>'+timing+concept+retry+source+
 arc+'<h3>'+(p.section_cues?'구간별 편곡':'곡 구성')+(data.spec.lyrics?'과 가사':'')+'</h3><p>'+esc(p.lyrics)+'</p>'+
 (q?'<h3>저장 전 신호 검사</h3><small>저음 20~250 Hz '+q.low_pct+'% · 중음 500 Hz~4 kHz '+q.mid_pct+'%'+
 (q.air_pct!=null?'<br>고역 4~20 kHz '+q.high_pct+'% · 8~20 kHz '+q.air_pct+'%'+
 (q.before?.air_pct!=null?' (보정 전 '+q.before.air_pct+'%)':''):'')+
 '<br>전체 가청 대역에서 각 대역이 차지하는 에너지 비중입니다.</small>'+
 (q.stereo_correlation!=null?'<small>좌우 상관계수 '+q.stereo_correlation+' · 음수일 때 모노 재생에서 소리가 약해질 수 있습니다.</small>':'')+
 (p.lead_instrument?'<small>주선율 · '+esc(p.lead_instrument)+'</small>':'')+
 (q.phrase_repeat_pct!=null?'<small>반복 구간의 최대 유사도 '+q.phrase_repeat_pct+'% · 음색과 리듬의 반복을 함께 추정합니다.</small>':'')+
 (q.eq?.band_cuts?.length?'<small>지속음 완화 · '+esc(q.eq.band_cuts.map(x=>x.hz+' Hz (−'+x.cut_db+' dB)').join(' · '))+'</small>':'')+
 (p.signal_retry?.issues?'<small>첫 연주에서 감지한 변화 · '+esc(p.signal_retry.issues.join(' · '))+'<br>'+
   (p.signal_retry.alternative_failed?'두 번째 연주 생성 실패로 첫 연주를 저장했습니다.':p.signal_retry.used_alternative?'비교 후 두 번째 연주를 저장했습니다.':'비교 후 첫 연주를 유지했습니다.')+'</small>':
  p.signal_retry?'<small>첫 생성에서 지속음과 좌우 상쇄가 함께 감지되어 다른 시드로 한 번 더 생성했습니다.</small>':'')+
 (q.pulse_support_pct!=null?'<small>요청한 BPM 부근에서 박동이 뚜렷한 구간 '+q.pulse_support_pct+'% · 처음과 끝을 제외한 10초 단위 추정치</small>':'')+
 (q.eq?.edge_cut_db>0?'<small>3.5~7.5 kHz가 강하게 이어지는 구간을 최대 '+q.eq.edge_cut_db+' dB 낮췄습니다.</small>':'')+
 (q.eq?.harsh_cut_db>0?'<small>2.4~4.7 kHz의 거친 중고역을 최대 '+esc(q.eq.harsh_cut_db)+' dB 낮췄습니다.</small>':'')+
 (q.eq?.treble_cut_db>0?'<small>잡음처럼 이어지는 고역을 최대 '+q.eq.treble_cut_db+' dB 낮췄습니다.</small>':'')+
 (q.eq?.presence_db>0?'<small>보컬이 더 잘 들리도록 중앙 중역을 최대 '+q.eq.presence_db+' dB 높였습니다.</small>':'')+
 (q.pulse_bpms?.length?'<small>오디오에서 검출한 박동 후보 '+esc(q.pulse_bpms.join(' · '))+' BPM<br>반박과 두 배 박자가 함께 잡힐 수 있습니다.</small>':'')+
 (q.section_change_pct!=null?'<small>10초 구간 사이의 대역별 에너지 분포 변화 평균 '+q.section_change_pct+'%<br>세 음높이에 가장 강한 주파수가 모인 구간 '+q.top_three_pitch_pct+'%</small>':'')+
 '<small class="warning">'+esc(q.warnings.join(' · '))+'</small>':'')
}
function preview(j){
 const running=state.jobs.find(x=>x.status==='running')||find(focusJob);
 let msg=running&&running.status!=='done'&&running.status!=='cancelled'?'<div class="status">'+(active(running)?'<i class="spin"></i>':'')+esc(running.stage)+'</div>':'';
 if(!j)return '<div class="stage">'+(msg||'생성한 에셋이 여기에 표시됩니다.')+'</div>';
 const m=typeOf(j.spec.kind),img=m==='image',mesh=j.spec.kind==='model',url='/file/'+j.id;
 const shape=mesh?'modelStage':img&&j.meta.height>j.meta.width?'tallStage':'';
 if(j.meta.warning)msg+='<small class="warning visualWarning">'+esc(j.meta.warning)+'</small>';
 return '<div class="stage '+shape+' '+(img?(j.spec.alpha?'check':''):'audio')+'">'+(mesh?
 '<div class="viewer" data-model="'+j.id+'"><img src="/thumb/'+j.id+'" alt="3D 모델 미리보기"></div><small class="orbitTip">드래그로 회전 · 휠로 확대</small><button class="zoom saveView" data-action="saveView" hidden>현재 각도 PNG 저장</button>':img?
 '<img src="'+url+'" alt="'+esc(title(j))+'"><button class="zoom" title="크게 보기" data-action="zoom">'+icon('zoom')+'</button>':
 '<div class="audioBox">'+icon(m==='music'?'music':'wave')+'<h2 class="clip">'+esc(title(j))+'</h2><audio controls '+(m==='music'&&j.meta.music_plan?.loop!==false?'loop':'')+' src="'+url+'"></audio></div>')+
 '<span class="chip">'+icon(img?'image':m==='music'?'music':'wave')+(img?visualModel(j):state.kinds[j.spec.kind])+'</span></div>'+
 '<div class="infobar"><div class="info"><h2>'+esc(title(j))+'</h2><small>'+size(j)+' &nbsp; · &nbsp; '+ext(j)+' &nbsp; · &nbsp; '+(j.size/1048576<1?Math.ceil(j.size/1024)+' KB':(j.size/1048576).toFixed(2)+' MB')+(audioModel(j)?' · '+audioModel(j):'')+'</small></div>'+
 '<div class="toolset"><button class="use" data-action="load" title="설정 불러오기">'+icon('sliders')+'<span>설정 불러오기</span></button><button data-action="redo" title="새 시드로 재생성">'+icon('redo')+'</button><button data-action="info" title="생성 정보">'+icon('info')+'</button><a href="'+url+'" download="'+esc(j.file.split('\\').pop())+'" title="다운로드">'+icon('download')+'</a></div></div>'+musicResult(j)+msg
}
function gallery(){
 const term=val('search').toLowerCase(),filter=val('filter');
 $('gallery').innerHTML=done().filter(j=>(!filter||typeOf(j.spec.kind)===filter)&&[j.spec.prompt,title(j),state.kinds[j.spec.kind]].join(' ').toLowerCase().includes(term)).map(j=>
 '<button class="tile" data-select="'+j.id+'">'+thumb(j)+'<b>'+esc(title(j))+'</b><small>'+state.kinds[j.spec.kind]+' · '+size(j)+' · '+ext(j)+(audioModel(j)?' · '+audioModel(j):'')+'</small></button>').join('')||'일치하는 에셋이 없습니다.'
}
let releaseViewer;
function mountViewer(){
 releaseViewer?.();releaseViewer=null;
 const viewer=$('preview').querySelector('[data-model]');
 if(!viewer)return;
 import('./model-view.js').then(module=>{
  if(viewer.isConnected)releaseViewer=module.mount(viewer)
 }).catch(()=>{if(viewer.isConnected)viewer.nextElementSibling.textContent='회전 미리보기에 WebGL이 필요합니다.'})
}
function draw(){
 if(!state)return;
 guideButton();
 const h=state.health,n=state.jobs.filter(active).length;
 $('health').innerHTML='<i class="dot '+(h.comfy&&h.gemma?'ok':'')+'"></i>'+esc(h.gpu||'연결 확인 중');
 $('badge').textContent=n||'';
 $('folder').innerHTML=icon('folder')+'<span class="clip">'+esc(state.root.split('\\').pop())+'</span>'+icon('right');$('folder').title=state.root;
 const j=find(selected),r=state.jobs.find(x=>x.status==='running')||find(focusJob),hash=[selected,r?.stage,r?.status,j?.comparison&&done().filter(x=>x.comparison===j.comparison).length].join('|');
 if(hash!==lastView){
  const el=$('preview').querySelector('audio');
  const keep=(el&&el.getAttribute('src')==='/file/'+selected)||
    (selected&&$('preview').querySelector('[data-model]')?.dataset.model===selected);
  const template=document.createElement('template');template.innerHTML=preview(j);
  if(keep){
   template.content.querySelector('.stage').remove();
   while($('preview').children.length>1)$('preview').lastElementChild.remove();
   $('preview').append(template.content)
  }else{$('preview').replaceChildren(template.content);mountViewer()}
  lastView=hash
 }
 const list=state.jobs.map(j=>j.id+j.stage).join('')+selected+mode+JSON.stringify(state.presets);
 if(list===lastList)return;
 lastList=list;
 $('recent').classList.toggle('musicList',mode==='music');
 $('recent').innerHTML=(mode==='music'?done().filter(x=>typeOf(x.spec.kind)==='music').slice(0,6).map(x=>
 '<button class="take '+(x.id===selected?'playing':'')+'" data-select="'+x.id+'" title="'+esc(title(x))+'">'+icon('music')+'<div><b class="clip">'+esc(title(x))+'</b><small>'+esc(x.spec.lyrics?'노래':x.spec.music_model==='ace_step_15'?'빠른 시안':'배경음악')+' · '+size(x)+' · '+esc(x.created.slice(11,16))+'</small></div></button>').join(''):
 latestByKind().map(x=>'<button data-select="'+x.id+'" title="'+esc(title(x))+'">'+thumb(x)+'</button>').join(''))||'<small>생성 기록 없음</small>';
 if(tab==='library')gallery();
 if(tab==='queue')$('other').innerHTML=state.jobs.map(x=>'<div class="entry panel"><div class="info"><h3 class="clip">'+esc(title(x))+'</h3><small>'+state.kinds[x.spec.kind]+' · '+x.created+' · '+esc(x.stage)+'</small></div>'+
 (x.status==='queued'?'<button class="secondary" data-cancel="'+x.id+'">취소</button>':x.status==='done'?'<button class="secondary" data-select="'+x.id+'">열기</button>':x.status==='running'?'<i class="spin"></i>':'<button class="secondary" data-retry="'+x.id+'">다시 시도</button>')+'</div>').join('')||'아직 작업이 없습니다.';
 if(tab==='presets')$('other').innerHTML=Object.entries(state.presets).map(([name,d])=>'<div class="entry panel">'+icon('bookmark')+'<div class="info"><h3>'+esc(name)+'</h3><small class="clip">'+state.kinds[d.kind]+' · '+esc(d.prompt)+'</small></div><button class="secondary" data-preset="'+esc(name)+'">사용</button><button title="삭제" data-remove="'+esc(name)+'">'+icon('close')+'</button></div>').join('')||'생성 버튼 옆의 북마크를 누르면 현재 설정을 저장할 수 있습니다.'
}
function navigate(t){
 tab=t;show('studio',t==='studio');show('other',t!=='studio');
 $('title').textContent={studio:'생성 스튜디오',library:'에셋 보관함',queue:'작업 대기열',presets:'프리셋'}[t];
 document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.tab===t));
 if(t==='library'){
  $('other').innerHTML='<div class="filters"><input id="search" placeholder="에셋 검색" aria-label="에셋 검색"><select id="filter" aria-label="유형"><option value="">모든 유형</option><option value="image">이미지</option><option value="sfx">효과음</option><option value="music">배경음악</option></select></div><div id="gallery" class="gallery"></div>';
  $('search').oninput=$('filter').onchange=gallery
 }
 lastList='';draw()
}
function choose(m,id){
 drafts[mode]=spec();const d=drafts[m];
 selected=id||done().find(j=>typeOf(j.spec.kind)===m)?.id;
 setup(d?.kind||groups[m][0],d);navigate('studio')
}
async function refresh(){
 if(loading)return;
 loading=true;
 try{
  const initial=!state;state=await api('state');
  if(initial){
   const music=location.hash==='#music';
   const asset=find(new URLSearchParams(location.search).get('asset'));
   const audition=music?comparisonPair()[1]:asset?.status==='done'?asset:null;
   selected=audition?.id||done().find(j=>typeOf(j.spec.kind)===(music?'music':'image'))?.id;
   setup(audition?.spec.kind||(music?'music':'image'),audition?jobSettings(audition):undefined);navigate('studio');
  }
  const job=find(focusJob);
  if(job?.status==='done'){
   if(mode===typeOf(job.spec.kind)&&$('preview').querySelector('audio')?.paused!==false)selected=job.id;
   toast('저장 완료 · '+state.kinds[job.spec.kind]);focusJob=null
  }
  draw()
 }catch(e){$('health').textContent='서버 연결 끊김';if(!state)toast('Asset Studio.cmd를 실행해 주세요.')}
 finally{loading=false}
}
async function submit(d){
 if(!d.prompt)throw Error('프롬프트를 입력하세요.');
 const {ids}=await api('jobs',d);focusJob=ids.at(-1);
 toast(ids.length+'개 작업을 대기열에 추가했습니다.');await refresh()
}

function settings(){
 const h=state.health;
 dialog('환경 설정','<div class="line"><b>ComfyUI · SDXL / Animagine</b><small>'+(h.comfy?'연결됨':'준비 중 / 확인 필요')+'</small></div>'+
 '<div class="line"><b>Ollama · Gemma 4 E4B</b><small>'+(h.gemma?'연결됨':'연결 안 됨')+'</small></div>'+
 '<div id="resourceDetails"></div><a class="secondary" href="http://127.0.0.1:8188/" target="_blank" rel="noopener">ComfyUI 열기</a>'+
 '<h3>자동 저장 폴더</h3><div class="line"><input id="root" aria-label="저장 폴더" value="'+esc(state.root)+'"><button data-action="pick" title="찾아보기">'+icon('folder')+'</button></div>'+
 '<small>새 작업부터 적용됩니다. 기존 파일은 이동하지 않습니다.</small><button class="primary" data-action="root">저장 폴더 적용</button><button class="muted" data-action="stop">로컬 스튜디오 종료</button>')
 drawResources(reading)
}
$('writeLyrics').onclick=async()=>{
 const button=$('writeLyrics'),prompt=val('prompt').trim();
 if(!prompt)return toast('먼저 만들 노래를 설명해 주세요.');
 button.disabled=true;button.textContent='작성 중…';
 try{
  const result=await api('lyrics',spec());
  if(mode==='music'&&song&&val('prompt').trim()===prompt&&!val('lyrics').trim())set('lyrics',result.lyrics);
 }catch(err){toast(err.message)}
 finally{button.disabled=false;button.textContent='가사 만들기';changed()}
};
$('editor').onsubmit=async e=>{
 e.preventDefault();$('generate').disabled=$('sample').disabled=true;
 try{
  if(mode==='music'&&uploading)throw Error('참고 음원 준비가 끝난 뒤 생성해 주세요.');
  if(mode==='image'&&guideBusy)throw Error('참고 이미지 준비가 끝난 뒤 생성해 주세요.');
  const data=spec();
  if(data.extend_only&&!data.width)throw Error('배경을 확장할 출력 크기를 선택해 주세요.');
  if(e.submitter===$('sample'))data.music_seconds=isCover()?Math.min(30,musicLength()):30;
  await submit(data)
 }catch(err){toast(err.message)}finally{$('generate').disabled=$('sample').disabled=false}
};
$('kind').onchange=()=>{
 if(mode==='music'){changed();return}
 const p=val('prompt'),isExample=Object.values(examples).includes(p);
 setup(val('kind'),{prompt:isExample?undefined:p,ai:$('ai').checked});
};
$('editor').oninput=changed;
$('editor').addEventListener('paste',e=>{
 const field=e.target;
 if(!['lyrics','prompt'].includes(field.id)||!e.clipboardData)return;
 const pasted=e.clipboardData.getData('text/plain').replace(/\r\n?/g,'\n');
 const remaining=field.maxLength-field.value.length+(field.selectionEnd-field.selectionStart);
 if(pasted.length>remaining)toast((field.id==='lyrics'?'가사':'프롬프트')+'는 '+field.maxLength+'자까지 입력됩니다. 끝부분을 확인해 주세요.')
});
$('health').onclick=()=>state&&settings();
document.addEventListener('click',async e=>{
 const b=e.target.closest('button');if(!b||!state)return;
 const d=b.dataset,j=find(selected),close=()=>$('modal').close();
 try{
  if(d.tab)navigate(d.tab);
  if(d.look){visualStyle=d.look;changed()}
  if(d.output){
   const before=val('kind')==='icon'?'icon':'image',after=d.output==='icon'?'icon':'image';
   if(before!==after){
    imageSizes[before]=[val('size'),val('width'),val('height')];
    const [size,w,h]=imageSizes[after]||['auto',after==='icon'?256:1024,after==='icon'?256:1024];
    set('size',size);set('width',w);set('height',h);
    if(Object.values(examples).includes(val('prompt')))set('prompt','')
   }
   render3d=d.output==='render';set('kind',d.output==='model'?'model':after);changed()
  }
  if(d.song){song=d.song==='yes';changed()}
  if(d.refMode){
   if(d.refMode==='cover'&&reference.seconds<10)throw Error('원곡 편곡은 10초 이상인 음원에서 가능합니다.');
   refMode=d.refMode;drawReference();changed()
  }
  if(d.refId){
   if(!state.references[d.refId])throw Error('삭제된 음원입니다.');
   attachReference(state.references[d.refId]);changed();close()
  }
  if(d.refDelete&&confirm('참고용 복사본을 삭제할까요? 이 음원을 쓴 프리셋과 재생성에는 다시 연결해야 합니다. 원본과 완성된 곡은 유지됩니다.')){
   if(reference?.id===d.refDelete){$('refPlayer').pause();$('refPlayer').removeAttribute('src');$('refPlayer').load()}
   try{await api('music-reference/delete',{id:d.refDelete})}
   catch(e){if(reference?.id===d.refDelete)$('refPlayer').src='/music-reference/'+reference.id;throw e}
   delete state.references[d.refDelete];
   if(reference?.id===d.refDelete){attachReference(null);changed()}
   referenceLibrary()
  }
  if(d.mode&&d.mode!==mode)choose(d.mode);
  if(d.switch){
   const from=$('preview').querySelector('audio'),at=from.currentTime,playing=!from.paused;
   from.pause();selected=d.switch;draw();
   const to=$('preview').querySelector('audio');
   to.volume=from.volume;to.muted=from.muted;to.playbackRate=from.playbackRate;
   to.currentTime=at<find(selected).meta.seconds?at:0;
   if(playing)await to.play();
  }
  if(d.select){
   const x=find(d.select);if(typeOf(x.spec.kind)!==mode)choose(typeOf(x.spec.kind),x.id);
   selected=x.id;navigate('studio');if(innerWidth<741)$('preview').scrollIntoView({behavior:'smooth'})
  }
  if(d.retry){await submit(find(d.retry).spec)}
  if(d.cancel){await api('cancel',{id:d.cancel});await refresh()}
  if(d.preset){const p=state.presets[d.preset];setup(p.kind,p);selected=done().find(x=>x.spec.kind===p.kind)?.id;navigate('studio')}
  if(d.remove&&confirm('프리셋을 삭제할까요?')){await api('preset',{name:d.remove});await refresh()}
  switch(d.action){
   case 'useReference':await addReference(null,j);break;
   case 'minus':count(qty-1);break;
   case 'plus':count(qty+1);break;
   case 'close':close();break;
   case 'example':
    set('prompt',song?'Korean pop rock, bright female vocals, electric guitar, steady drums, 120 BPM':examples[val('kind')]);
    if(song&&!val('lyrics'))set('lyrics','[Verse]\n바람이 불어와\n잠든 거리를 깨워\n[Chorus]\n우리 함께 달려가\n저 하늘 끝까지');
    if(mode==='music'&&!song)$('loop').checked=true;
    changed();break;
   case 'zoom':dialog(title(j),'<img class="check" src="/file/'+j.id+'" alt="'+esc(title(j))+'"><a class="secondary" href="/file/'+j.id+'" target="_blank" rel="noopener">원본 열기 · '+size(j)+'</a>',true);break;
   case 'saveView':{
    const host=b.parentElement.querySelector('[data-model]');
    b.disabled=true;
    try{
     const blob=await host.capture();
     const res=await fetch('/api/model-view/'+host.dataset.model,{method:'POST',body:blob,headers:{'Content-Type':'image/png'}});
     const result=await res.json();
     if(!res.ok)throw Error(result.error||'PNG 저장 실패');
     toast('GLB와 같은 폴더에 저장했습니다. '+result.name)
    }finally{b.disabled=false}
    break}
   case 'info':{
    const data=await api('jobs/'+j.id);
    const applied=data.details.workflow?.['2'].inputs.text||data.details.prompt||
      (typeOf(j.spec.kind)==='sfx'?JSON.stringify(data.details.plan):'');
    const arranged=data.details.music_plan?.arrangement==='gemma';
    const helper=arranged?'Gemma 4 편곡 · ':(data.details.translated??j.spec.ai)?'Gemma 4 · ':'';
    const caption=applied&&applied!==j.spec.prompt?(arranged?'<h3>ACE-Step에 전달한 설명</h3>':'')+'<p>'+esc(applied)+'</p>':'';
    const p=data.details.image_plan;
    const elapsed=data.details.generation_seconds?' · 작업 '+data.details.generation_seconds+'초':'';
    const ref=p?.reference||j.spec.image_reference;
    const guideInfo=ref?'<div class="line"><a class="secondary" href="/image-reference/'+esc(ref)+'" target="_blank" rel="noopener">'+(data.artwork_source?'자동 연결 원화 보기':'기준 원화 보기')+'</a><button class="secondary" data-action="restoreGuide">이 원화 사용</button></div>':'';
    const details=p?'<small>생성 '+p.native.join(' × ')+(p.refined?' → 세부 보정 '+p.refined.join(' × '):'')+
      (p.outpaint?' → '+(p.outpaint.axis==='x'?'좌우':'상하')+' 배경 확장':'')+(p.sharpened?' → 선명도 보정':'')+' → 저장 '+size(j)+'</small>'+
      '<small>'+(p.extend_only?'원화 고정':(p.full?'전신 · ':'')+p.attempts+'회 생성')+' · 최종 시드 '+data.details.render_seed+elapsed+
      (p.brief_reused?' · 설명 재사용':'')+(p.denoise!=null?' · 원본 유지 '+Math.round(100*(1-p.denoise))+'%':'')+
      (p.frame?.includes('traits_only')?' · 원화 비교 대신 외형 설명으로 검사':'')+'</small>'+
      (p.memory_limited?'<small class="warning">그래픽 메모리에 맞춰 보정 해상도를 낮췄습니다.</small>':'')+
      guideInfo:j.spec.kind==='model'?'<small>재질과 입체 형상을 포함한 정적 GLB · '+size(j)+elapsed+'</small>'+guideInfo:'';
    dialog('생성 정보','<h3>'+esc(state.kinds[j.spec.kind])+' · '+j.created+'</h3><p>'+esc(j.spec.prompt)+'</p><small>시드 '+j.spec.seed+' · '+helper+(typeOf(j.spec.kind)==='image'?visualModel(j):audioModel(j))+'</small>'+details+caption+musicDetails(data)+'<small>'+esc(j.file)+'</small><button class="secondary" data-action="reveal">저장 폴더 열기</button>'+(j.meta.music_plan&&j.meta.music_plan.reference?.mode!=='cover'?'<button class="secondary" data-action="alternate">같은 시드로 다른 편곡 생성</button>':''));break}
   case 'alternate':{
    const result=await api('music-variant',{id:j.id});
    focusJob=result.ids[0];if($('modal').open)close();
    toast('같은 시드의 다른 편곡을 대기열에 추가했습니다.');await refresh();break}
   case 'restoreGuide':{
    const id=j.meta.base_image||j.spec.image_reference;
    if(id){close();attachGuide(id);changed();toast('기준 원화를 연결했습니다.')}
    break}
   case 'load':setup(j.spec.kind,jobSettings(j));toast('시드를 포함한 설정을 불러왔습니다.');break;
   case 'redo':{
    const next={...jobSettings(j),seed:null,count:1};
    if(next.music_model==='ace_step_15_xl_sft'&&!next.lyrics&&next.music_planner==null)
     next.seed=crypto.getRandomValues(new Uint32Array(1))[0]>>>1;
    await submit(next);break}
   case 'save':if(mode==='music'&&uploading)throw Error('참고 음원 준비 중입니다.');dialog('프리셋 저장','<input id="name" maxlength="48" placeholder="프리셋 이름"><button class="primary" data-action="store">저장</button>');$('name').focus();break;
   case 'store':{
    const name=val('name').trim();
    if(!name||!spec().prompt)throw Error('프롬프트와 이름을 입력하세요.');
    if(Object.hasOwn(state.presets,name)&&!confirm('같은 이름의 프리셋을 바꿀까요?'))return;
    await api('preset',{name,spec:spec()});close();await refresh();toast('프리셋을 저장했습니다.');break}
   case 'open':await api('open',{});break;
   case 'reveal':await api('open',{id:j.id});break;
   case 'settings':settings();break;
   case 'pick':{const result=await api('pick',{});if(result.path)set('root',result.path);break}
   case 'root':await api('root',{path:val('root')});close();await refresh();toast('저장 폴더를 변경했습니다.');break;
   case 'stop':if(confirm('로컬 스튜디오를 종료할까요?')){await api('stop',{});close();clearInterval(poll);clearInterval(meterTimer);document.body.innerHTML='<main class="wrap heading"><h2>종료되었습니다. Asset Studio.cmd로 다시 시작할 수 있습니다.</h2></main>'}break
  }
 }catch(err){if($('modal').open)alert(err.message);else toast(err.message)}
});
let reading=null,measuring=false;
const gib=bytes=>(bytes/1073741824).toFixed(1);
const metrics=['gpu','vram','cpu','ram'];
function drawResources(r){
 if(!$('gauges'))return;
 const lines=[];
 for(const key of metrics){
  const box=$(key+'Meter'),memory=key.endsWith('ram'),v=r?.[key],total=r?.[key+'Total'],free=r?.[key+'Free'];
  const known=Number.isFinite(v)&&(!memory||total>0);
  const pct=known?(memory?100*(1-free/total):v):0;
  const unit=x=>!Number.isFinite(x)?'—':memory?gib(x)+' GiB':Math.round(x)+'%';
  box.querySelector('strong').textContent=!known?'—':memory?gib(v)+' / '+gib(total)+' GiB':unit(v);
  if(memory)box.querySelector('small').textContent=known?'여유 '+gib(free)+' GiB':'';
  box.style.setProperty('--fill',Math.max(0,Math.min(pct,100))+'%');
  box.classList.toggle('warn',pct>=85&&pct<95);
  box.classList.toggle('high',pct>=95);
  lines.push('<div><b>'+key.toUpperCase()+'</b><span>'+unit(v)+'</span><span>'+unit(r?.peak?.[key])+'</span></div>')
 }
 $('liveQueue').querySelector('span').textContent=r?'실행 '+r.running+'  ·  대기 '+r.queued:'연결 대기';
 $('liveQueue').classList.toggle('busy',!!r?.running);
 if($('resourceDetails')){
  const reserved=r?.vramReserved;
  $('resourceDetails').innerHTML='<div><b>PC 전체</b><small>현재</small><small>최근 60초 최고</small></div>'+lines.join('')+
  '<small>'+(reserved!=null?'GPU 예약 메모리 '+Math.round(reserved/1048576)+' MiB는 사용량과 별도입니다. ':'')+'여러 창의 요청은 하나씩 처리합니다.</small>'
 }
}
async function readResources(){
 if(measuring||!$('gauges'))return;
 measuring=true;
 try{
  const res=await fetch('/api/resources',{signal:AbortSignal.timeout(3500)});
  const data=await res.json();
  reading=res.ok&&data.timestamp&&Math.abs(Date.now()/1000-data.timestamp)<6?data:null
 }catch{reading=null}
 finally{measuring=false;drawResources(reading)}
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&$('gauges')){readResources();refresh()}});
readResources();const meterTimer=setInterval(readResources,1000);
refresh();const poll=setInterval(refresh,2200);



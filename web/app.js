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
const groups={image:['background','character','sprite','icon','effect','ui'],sfx:['attack','magic','explosion'],music:['music','theme','battle','boss']};
const typeOf=k=>Object.keys(groups).find(m=>groups[m].includes(k));
const examples={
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
const sizes={background:[1280,768],character:[832,1152],sprite:[256,256],icon:[256,256],effect:[512,512],ui:[1152,768]};
let state,tab='studio',mode='image',selected,focusJob,lastView='',lastList='',timer,qty=1,loading=false;
const drafts={};
const find=id=>state.jobs.find(j=>j.id===id);
const done=()=>state.jobs.filter(j=>j.status==='done');
function latestByKind(){
 const seen=new Set();
 return done().filter(j=>{const k=j.spec.kind;if(typeOf(k)!==mode||seen.has(k))return false;seen.add(k);return true})
}
const active=j=>j&&['running','queued'].includes(j.status);
const title=j=>j.title||j.spec.prompt;
const size=j=>j.meta.width?j.meta.width+' × '+j.meta.height:j.meta.seconds+'초';
const ext=j=>j.file.split('.').pop().toUpperCase();
const audioModel=j=>j.meta.model?(j.meta.model.includes('xl_sft')?'ACE-Step 1.5 XL SFT':j.meta.model.includes('acestep')?'ACE-Step 1.5 Turbo':j.meta.model.includes('_medium')?'Stable Audio 3 Medium':'Stable Audio 3 Small')+(j.meta.audio_issue?' · 신호 오류, 재생성 필요':''):typeOf(j.spec.kind)!=='image'?'기존 합성':'';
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
const isAce=()=>mode==='music'&&val('musicModel').startsWith('ace_step_15');
const pair=()=>isAce()&&$('compare').checked;
const planned=j=>j.meta.music_plan?.planner?'음악 기획':'직접 생성';
const meterName=m=>m==='6'?'6/8':m+'/4';
const roots=['C','C#','Db','D','D#','Eb','E','F','F#','Gb','G','G#','Ab','A','A#','Bb','B'];
$('keyscale').innerHTML=opts([['','자동'],...['major','minor'].flatMap(t=>roots.map(k=>[k+' '+t,k+' '+t]))]);
let planTimer,planRequest=0;
function previewPlan(){
 clearTimeout(planTimer);
 const request=++planRequest;
 if(!isAce())return;
 $('planTags').textContent='';
 $('planText').textContent=val('prompt').trim()?'설정 확인 중…':'프롬프트를 입력하면 템포, 조성, 박자와 곡 구성을 확인할 수 있습니다.';
 if(!val('prompt').trim())return;
 planTimer=setTimeout(async()=>{
  try{
   const p=await api('music-plan',spec());
   if(request!==planRequest)return;
   const suffix={manual:' · 지정',hint:' · 추정',default:' · 기본',prompt:''};
   const tags=[p.bpm+' BPM'+suffix[p.bpm_source],p.keyscale+suffix[p.key_source],meterName(p.timesignature),p.loop?'루프 연결':'일반 재생'];
   $('planTags').innerHTML=tags.map(s=>'<span>'+esc(s)+'</span>').join('');
   const sections=p.lyrics.split('\n\n').slice(1);
   $('planText').textContent=sections.length?sections.join('  →  '):'연주곡 · 세부 전개는 모델에 맡깁니다.';
  }catch(err){if(request===planRequest)$('planText').textContent=err.message}
 },240)
}
function count(n){
 qty=Math.max(1,Math.min(8,n));$('qty').textContent=qty;
 $('generateText').textContent=mode==='music'?(pair()?'두 버전 생성':'음악 '+qty+'곡 생성'):'에셋 생성'
}
function changed(){
 const music=mode==='music',ace=isAce(),xl=ace&&val('musicModel')==='ace_step_15_xl_sft';
 $('chars').textContent=val('prompt').length+' / 1200';
 $('musicSeconds').max=val('musicModel').startsWith('ace_step_15')?'600':'380';
 $('musicSeconds').title=val('musicModel').startsWith('ace_step_15')?'ACE-Step 1.5 최대 600초':'Stable Audio 3 Medium 최대 380초';
 $('helper').textContent=ace?'동아시아 언어를 영어로 번역 · Gemma':$('ai').checked?'Gemma로 프롬프트 다듬기':'원문 사용 · 영어 권장';
 show('musicOptions',music);show('musicHeader',music);show('typeRow',!music);
 show('promptMode',music);show('aceOptions',ace);show('planPanel',ace);
 show('plannerLabel',!pair());show('temperatureLabel',pair()||val('planner')==='on');
 show('cfgLabel',xl);show('musicStepsLabel',xl);show('compareHelp',pair());
 show('pairLabel',pair());show('qtyLabel',!pair());
 $('promptMode').textContent=ace?($('ai').checked&&/[가-힣ぁ-ヿ一-鿿]/.test(val('prompt'))?'Gemma 번역 후 전달':'원문 그대로 전달'):$('ai').checked?'Gemma 사용':'원문 그대로 전달';
 $('modelBadge').textContent=xl?'ACE-Step 1.5 XL SFT':ace?'ACE-Step 1.5 Turbo':'Stable Audio 3';
 $('bpm').placeholder=ace?'설명에서 추출':'선택';
 count(qty);
 show('custom',mode==='image'&&val('style')==='직접 설정');
 show('dimensions',mode==='image'&&val('size')==='custom');
 for(const id of ['width','height','duration','musicSeconds','bpm','steps','musicCfg','musicSteps','temperature','structure'])$(id).disabled=!!$(id).closest('[hidden]');
 previewPlan()
}
function setup(kind,s={}){
 mode=typeOf(kind);
 const img=mode==='image',music=mode==='music';
 document.querySelectorAll('[data-mode]').forEach(b=>b.classList.toggle('active',b.dataset.mode===mode));
 $('kind').innerHTML=opts(groups[mode].map(k=>[k,state.kinds[k]]));set('kind',kind);
 for(const k of ['styleLabel','resolution','imageFields','stepsLabel']) show(k,img);
 show('soundLabel',!img);show('barLabel',music);show('length',mode==='sfx');show('bpmLabel',music);
 $('kindTitle').textContent=music?'저장 폴더':'에셋 유형';
 if(music){
  $('storage').append($('kindLabel'),$('soundLabel'));$('translator').append($('aiLabel'))
 }else{
  $('typeRow').prepend($('kindLabel'));$('typeRow').append($('soundLabel'));$('promptTools').prepend($('aiLabel'))
 }
 $('prompt').rows=music?6:4;
 $('prompt').placeholder=music?'예) 190 BPM의 탄막 슈팅 연주곡. 피아노 속주로 시작해 신스 브라스가 주선율을 이어받고, 드럼과 베이스가 함께 고조되는 루프.':'만들고 싶은 에셋을 설명해 주세요.';
 set('prompt',s.prompt??(music?'':examples[kind]));set('seed',s.seed);set('negative',s.negative??state.negative);
 set('steps',s.steps??24);set('duration',s.duration??(kind==='attack'?1.2:kind==='explosion'?5:2));set('bpm',s.bpm);
 set('musicSeconds',s.music_seconds??120);set('format',s.format??'png');set('sound',s.sound??'wav');
 set('musicModel',s.music_model??(s.prompt&&kind!=='music'?'stable_audio':'ace_step_15_xl_sft'));
 set('keyscale',s.keyscale);set('meter',s.meter);set('structure',s.structure);set('loopMode',s.loop_mode??'auto');
 set('planner',s.music_planner===false?'off':'on');$('compare').checked=s.music_compare??(music&&!s.prompt);
 set('musicCfg',s.music_cfg??3.5);set('musicSteps',s.music_steps??50);set('temperature',s.music_temperature??.85);
 $('ai').checked=s.ai??!music;$('alpha').checked=s.alpha??['sprite','effect'].includes(kind);
 if(img){
  const style=s.style??(kind==='sprite'?'픽셀 아트':'판타지 일러스트');
  set('style',state.styles.includes(style)?style:'직접 설정');set('custom',state.styles.includes(style)?'':style);
  const [w,h]=sizes[kind],choices=[...new Set([w+'x'+h,'1024x1024','512x512','256x256','128x128','1280x720','1920x1080'])];
  $('size').innerHTML=opts([...choices.map(v=>[v,v.replace('x',' × ')]),['custom','직접 입력']]);
  const chosen=(s.width||w)+'x'+(s.height||h);
  set('size',choices.includes(chosen)?chosen:'custom');set('width',s.width||w);set('height',s.height||h)
 }
 count(s.count||1);changed();
 $('recentTitle').textContent=music?'최근 음악':'유형별 최근 '+(img?'이미지':'효과음');
 lastList='';draw()
}
function spec(){
 let d={kind:val('kind'),prompt:val('prompt').trim(),seed:val('seed')===''?null:+val('seed'),count:qty,ai:$('ai').checked};
 if(mode==='image'){
  const dims=val('size')==='custom'?[val('width'),val('height')]:val('size').split('x');
  Object.assign(d,{style:val('style')==='직접 설정'?val('custom'):val('style'),steps:+val('steps'),negative:val('negative'),alpha:$('alpha').checked,format:val('format'),width:+dims[0],height:+dims[1]})
 }else if(mode==='music'){
  Object.assign(d,{music_seconds:+val('musicSeconds'),music_model:val('musicModel'),sound:val('sound'),bpm:val('bpm')===''?null:+val('bpm')});
  if(isAce()){
   Object.assign(d,{count:pair()?2:qty,music_compare:pair(),music_planner:pair()||val('planner')==='on',
    keyscale:val('keyscale'),meter:val('meter'),structure:val('structure').trim(),loop_mode:val('loopMode')});
   if(d.music_planner)d.music_temperature=+val('temperature');
   if(val('musicModel')==='ace_step_15_xl_sft')Object.assign(d,{music_cfg:+val('musicCfg'),music_steps:+val('musicSteps')})
  }
 }else Object.assign(d,{duration:+val('duration'),sound:val('sound')});
 return d
}
function thumb(j){
 const m=typeOf(j.spec.kind);
 return '<span class="thumb '+(j.spec.alpha?'check ':'')+(j.id===selected?'selected ':'')+(m==='image'?'':'audio')+'">'+
 (m==='image'?'<img alt="'+esc(title(j))+'" loading="lazy" src="/thumb/'+j.id+'">':icon(m==='music'?'music':'wave'))+'</span>'
}
function musicResult(j){
 const p=j.meta.music_plan,q=j.meta.quality;
 if(!p)return '';
 const other=j.comparison&&done().find(x=>x.comparison===j.comparison&&x.id!==j.id);
 const badges=[planned(j),p.bpm+' BPM',p.keyscale,meterName(p.timesignature)];
 if(q?.crossfade_ms)badges.push('루프 '+q.crossfade_ms+' ms');
 return '<div class="musicResult"><div class="line"><div class="tags">'+badges.map(v=>'<span>'+esc(v)+'</span>').join('')+
 '</div>'+(other?'<button class="secondary" data-switch="'+other.id+'">'+planned(other)+' 버전 듣기 '+icon('right')+'</button>':'')+
 '</div>'+(q?.warnings?.length?'<small class="warning">'+esc(q.warnings.join(' · '))+'</small>':'')+'</div>'
}
function musicDetails(data){
 const p=data.details.music_plan,q=data.details.quality;
 if(!p)return '';
 const g=data.details.audio_workflow['5'].inputs;
 return '<h3>사용한 생성 설정</h3><p>'+esc([p.planner?'1.7B 음악 기획':'직접 생성',p.bpm+' BPM',p.keyscale,meterName(p.timesignature),g.steps+'단계','CFG '+g.cfg].join(' · '))+
 '</p><small>실제 시드 '+data.details.render_seed+' · 모델 출력 '+p.render_seconds+'초'+(q?.crossfade_ms?' · 루프 연결 '+q.crossfade_ms+' ms':'')+'</small><p>'+esc(p.lyrics)+'</p>'+
 (q?'<h3>저장 전 신호 검사</h3><small>저음 20~250 Hz '+q.low_pct+'% · 중음 500 Hz~4 kHz '+q.mid_pct+'%<br>전체 가청 대역의 에너지 비중입니다. 음악의 완성도를 평가하지 않습니다.</small><small class="warning">'+esc(q.warnings.join(' · '))+'</small>':'')
}
function preview(j){
 const running=state.jobs.find(x=>x.status==='running')||find(focusJob);
 let msg=running&&running.status!=='done'&&running.status!=='cancelled'?'<div class="status">'+(active(running)?'<i class="spin"></i>':'')+esc(running.stage)+'</div>':'';
 if(!j)return '<div class="stage">'+(msg||'생성한 에셋이 여기에 표시됩니다.')+'</div>';
 const m=typeOf(j.spec.kind),img=m==='image',url='/file/'+j.id;
 return '<div class="stage '+(img?(j.spec.alpha?'check':''):'audio')+'">'+(img?
 '<img src="'+url+'" alt="'+esc(title(j))+'"><button class="zoom" title="크게 보기" data-action="zoom">'+icon('zoom')+'</button>':
 '<div class="audioBox">'+icon(m==='music'?'music':'wave')+'<h2 class="clip">'+esc(title(j))+'</h2><audio controls '+(m==='music'&&j.meta.music_plan?.loop!==false?'loop':'')+' src="'+url+'"></audio></div>')+
 '<span class="chip">'+icon(img?'image':m==='music'?'music':'wave')+state.kinds[j.spec.kind]+'</span></div>'+
 '<div class="infobar"><div class="info"><h2>'+esc(title(j))+'</h2><small>'+size(j)+' &nbsp; · &nbsp; '+ext(j)+' &nbsp; · &nbsp; '+(j.size/1048576<1?Math.ceil(j.size/1024)+' KB':(j.size/1048576).toFixed(2)+' MB')+(audioModel(j)?' · '+audioModel(j):'')+'</small></div>'+
 '<div class="toolset"><button class="use" data-action="load" title="설정 불러오기">'+icon('sliders')+'<span>설정 불러오기</span></button><button data-action="redo" title="새 시드로 재생성">'+icon('redo')+'</button><button data-action="info" title="생성 정보">'+icon('info')+'</button><a href="'+url+'" download="'+esc(j.file.split('\\').pop())+'" title="다운로드">'+icon('download')+'</a></div></div>'+musicResult(j)+msg
}
function gallery(){
 const term=val('search').toLowerCase(),filter=val('filter');
 $('gallery').innerHTML=done().filter(j=>(!filter||typeOf(j.spec.kind)===filter)&&[j.spec.prompt,title(j),state.kinds[j.spec.kind]].join(' ').toLowerCase().includes(term)).map(j=>
 '<button class="tile" data-select="'+j.id+'">'+thumb(j)+'<b>'+esc(title(j))+'</b><small>'+state.kinds[j.spec.kind]+' · '+size(j)+' · '+ext(j)+(audioModel(j)?' · '+audioModel(j):'')+'</small></button>').join('')||'일치하는 에셋이 없습니다.'
}
function draw(){
 if(!state)return;
 const h=state.health,n=state.jobs.filter(active).length;
 $('health').innerHTML='<i class="dot '+(h.comfy&&h.gemma?'ok':'')+'"></i>'+esc(h.gpu||'연결 확인 중');
 $('badge').textContent=n||'';
 $('folder').innerHTML=icon('folder')+'<span class="clip">'+esc(state.root.split('\\').pop())+'</span>'+icon('right');$('folder').title=state.root;
 const j=find(selected),r=state.jobs.find(x=>x.status==='running')||find(focusJob),hash=[selected,r?.stage,r?.status,j?.comparison&&done().filter(x=>x.comparison===j.comparison).length].join('|');
 if(hash!==lastView){
  const el=$('preview').querySelector('audio');
  const keep=el&&el.getAttribute('src')==='/file/'+selected;
  const template=document.createElement('template');template.innerHTML=preview(j);
  if(keep){
   template.content.querySelector('.stage').remove();
   while($('preview').children.length>1)$('preview').lastElementChild.remove();
   $('preview').append(template.content)
  }else $('preview').replaceChildren(template.content);
  lastView=hash
 }
 const list=state.jobs.map(j=>j.id+j.stage).join('')+selected+mode+JSON.stringify(state.presets);
 if(list===lastList)return;
 lastList=list;
 $('recent').classList.toggle('musicList',mode==='music');
 $('recent').innerHTML=(mode==='music'?done().filter(x=>typeOf(x.spec.kind)==='music').slice(0,6).map(x=>
 '<button class="take '+(x.id===selected?'playing':'')+'" data-select="'+x.id+'" title="'+esc(title(x))+'">'+icon('music')+'<div><b class="clip">'+esc(title(x))+'</b><small>'+esc(x.meta.music_plan?planned(x):audioModel(x))+' · '+size(x)+' · '+esc(x.created.slice(11,16))+'</small></div></button>').join(''):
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
   $('style').innerHTML=opts(state.styles.map(s=>[s,s]));
   const music=location.hash==='#music';
   selected=done().find(j=>music?typeOf(j.spec.kind)==='music':j.spec.kind==='background')?.id||(!music?done()[0]?.id:undefined);
   setup(music?'music':'background');navigate('studio');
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
 dialog('환경 설정','<div class="line"><b>ComfyUI · SDXL 1.0</b><small>'+(h.comfy?'연결됨':'준비 중 / 확인 필요')+'</small></div>'+
 '<div class="line"><b>Ollama · Gemma 4 E4B</b><small>'+(h.gemma?'연결됨':'연결 안 됨')+'</small></div>'+
 '<div id="resourceDetails"></div><a class="secondary" href="http://127.0.0.1:8188/" target="_blank" rel="noopener">ComfyUI 열기</a>'+
 '<h3>자동 저장 폴더</h3><div class="line"><input id="root" aria-label="저장 폴더" value="'+esc(state.root)+'"><button data-action="pick" title="찾아보기">'+icon('folder')+'</button></div>'+
 '<small>새 작업부터 적용됩니다. 기존 파일은 이동하지 않습니다.</small><button class="primary" data-action="root">저장 폴더 적용</button><button class="muted" data-action="stop">로컬 스튜디오 종료</button>')
 drawResources(reading)
}
$('editor').onsubmit=async e=>{
 e.preventDefault();$('generate').disabled=true;
 try{await submit(spec())}catch(err){toast(err.message)}finally{$('generate').disabled=false}
};
$('kind').onchange=()=>{
 if(mode==='music'){changed();return}
 const p=val('prompt'),isExample=Object.values(examples).includes(p);
 setup(val('kind'),{prompt:isExample?undefined:p,ai:$('ai').checked});
};
$('editor').oninput=changed;
$('musicModel').onchange=changed;
$('compare').onchange=changed;
$('planner').onchange=changed;
$('health').onclick=()=>state&&settings();
document.addEventListener('click',async e=>{
 const b=e.target.closest('button');if(!b||!state)return;
 const d=b.dataset,j=find(selected),close=()=>$('modal').close();
 try{
  if(d.tab)navigate(d.tab);
  if(d.mode&&d.mode!==mode)choose(d.mode);
  if(d.switch){
   const from=$('preview').querySelector('audio'),at=from.currentTime,playing=!from.paused;
   from.pause();selected=d.switch;draw();
   const to=$('preview').querySelector('audio');to.currentTime=at;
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
   case 'minus':count(qty-1);break;
   case 'plus':count(qty+1);break;
   case 'close':close();break;
   case 'example':set('prompt',examples[val('kind')]);changed();break;
   case 'editPlan':$('more').open=true;$('bpm').focus();break;
   case 'zoom':dialog(title(j),'<img class="check" src="/file/'+j.id+'" alt="'+esc(title(j))+'">',true);break;
   case 'info':{
    const data=await api('jobs/'+j.id);
    const applied=data.details.workflow?.['2'].inputs.text||data.details.prompt||JSON.stringify(data.details.plan);
    dialog('생성 정보','<h3>'+esc(state.kinds[j.spec.kind])+' · '+j.created+'</h3><p>'+esc(j.spec.prompt)+'</p><small>시드 '+j.spec.seed+' · '+((data.details.translated??j.spec.ai)?'Gemma 4 · ':'')+(j.meta.width?'SDXL 1.0':audioModel(j))+'</small>'+(applied&&applied!==j.spec.prompt?'<p>'+esc(applied)+'</p>':'')+musicDetails(data)+'<small>'+esc(j.file)+'</small><button class="secondary" data-action="reveal">저장 폴더 열기</button>');break}
   case 'load':setup(j.spec.kind,j.spec);toast('시드를 포함한 설정을 불러왔습니다.');break;
   case 'redo':await submit({...j.spec,seed:null,count:1});break;
   case 'save':dialog('프리셋 저장','<input id="name" maxlength="48" placeholder="프리셋 이름"><button class="primary" data-action="store">저장</button>');$('name').focus();break;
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



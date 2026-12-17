'use strict';
window.PAGES.equipment = function (main) {
const root = el('div', undefined, 'studio equipment');
root.append(document.getElementById('equipment-template').content.cloneNode(true));
main.append(root);
const $ = id => root.querySelector('#' + id);
const factoryId = PC.factoryId();
const inFactory = url => PC.factoryPath(url, factoryId);
function boardPath(id, options={}) {
  return inFactory('#/studio?'+new URLSearchParams({board:'1',focus:id,...options}));
}
const attachProject = new URLSearchParams(location.hash.split('?')[1]).get('attach');
let active = true;
let boardEntryHandled=false;
let boardEvents;
const roles = {
  'PLC':['랙','CPU','통신 모듈','전원','I/O'], '랙':['CPU','통신 모듈','전원','I/O','확장 랙'],
  '사출기':['사출 유닛','형체 유닛','금형','온도조절기'], 'CNC':['제어기','스핀들','축','매거진','공구'],
  '산업용 로봇':['암','제어기','그리퍼','센서'], 'AGV·AMR':['배터리 모듈','충전기','관제 시스템'],
  '프레스':['슬라이드','구동부','이송기','금형 세트'], '주조라인':['보온로','주조기','냉각 유닛'],
  '확장 랙':['CPU','통신 모듈','전원','I/O'], '암':['그리퍼','센서'], '매거진':['공구'], '금형 세트':['상형','하형']
};
const machines = ['PLC','사출기','CNC','산업용 로봇','AGV·AMR','프레스','주조라인','생산라인'];
const kinds = [...new Set([...machines,'탱크','펌프',...Object.keys(roles),...Object.values(roles).flat(),'네트워크 스위치','일반 자산'])];
const roleFields={'PLC':['firmware'],'랙':['slots'],'확장 랙':['slots'],'CPU':['firmware','ports'],
  'I/O':['channels'],'통신 모듈':['ports','firmware'],'전원':['power'],'네트워크 스위치':['ports'],
  '사출기':['force','volume'],'금형':['tooling'],'CNC':['travel'],'매거진':['slots'],'산업용 로봇':['payload','reach'],
  '그리퍼':['payload'],'AGV·AMR':['payload','map'],'프레스':['force','stroke'],'주조라인':['capacity'],'보온로':['capacity']};
const roleLabels={slots:'확인한 슬롯 · 쉼표로 구분',ports:'포트 이름 · 쉼표로 구분',channels:'채널 종류와 수',
  firmware:'펌웨어 버전',power:'정격 출력',payload:'정격 하중',reach:'도달 거리',travel:'축 이동 범위',force:'정격 힘',
  stroke:'스트로크 길이',capacity:'처리 용량',volume:'사출 용적',tooling:'금형 관리 번호',map:'지도 ID · 개정'};
const labels = {manufacturer:'제조사',model:'형번',serial:'일련번호',location:'현장 위치',spec:'기술 사양',
  document:'문서명 · 확인 근거',protocol:'프로토콜',address:'읽기 주소',datatype:'자료형',unit:'단위',signal:'읽을 신호',target:'값을 받을 항목'};
let db, selected='', tab='구성', query='', filter='', placementFilter='', saving=false;
let readinessFilter='';
const tabs = ['구성','기본 정보','자료·프로그램','통신·신호','이력'];
const collectionOptions = [['','미정'],['target','수집 대상'],['excluded','해당 없음']];
const requiredSignalKeys = ['protocol','address','signal','datatype'];
const basicKeys=['manufacturer','model','serial','location','spec','document'];
const signalKeys=['protocol','address','signal','datatype','unit','target'];
const communicationKinds=new Set(['PLC','CPU','통신 모듈','I/O','사출기','CNC','산업용 로봇','AGV·AMR','프레스','주조라인']);
function reviewStatus(a){
  const basic=['manufacturer','model'].filter(key=>!a.fields[key]?.trim());
  if (factoryId) return {basic, signal:[], relevant:false, scope:'', decision:false};
  const scope = a.fields.collectionScope || '';
  const suggested = communicationKinds.has(a.kind) || signalKeys.some(key=>a.fields[key]?.trim());
  const relevant = scope==='target';
  const signal = relevant ? requiredSignalKeys.filter(key=>!a.fields[key]?.trim()) : [];
  return {basic,signal,relevant,scope,decision:!scope && suggested};
}
const collapsed=new Set();
function el(tag, value, cls) {
  const node=document.createElement(tag);
  if(value!==undefined) node.textContent=value;
  if(cls) node.className=cls;
  return node;
}
function btn(text, action, cls='') {
  const b=el('button',text,cls); b.type='button'; b.onclick=action; return b;
}
function pick(options,value) {
  const s=el('select');
  for(const entry of options){ const [key,title]=Array.isArray(entry)?entry:[entry,entry]; s.add(new Option(title,key)); }
  if(value!==undefined) s.value=value;
  return s;
}
function input(value='',placeholder='') {
  const n=el('input'); n.value=value; n.placeholder=placeholder; n.maxLength=512; return n;
}
function field(label, control) {
  const l=el('label',label,'field'); control.setAttribute('aria-label',label); l.append(control); return l;
}
function asset(key) { return db.assets.find(a=>a.id===key); }
function path(a) {
  const parts=[];
  while(a){ parts.unshift(a.name); a=asset(a.parent); }
  return parts.join(' / ');
}
function identify(a) {return a.name+' · '+a.kind+' · '+(a.fields.serial||a.id.slice(-8))+' · '+(asset(a.parent)?.name||'독립');}
async function api(body,endpoint='workspace') {
  const res=await fetch(inFactory('/api/assets/'+endpoint),body?{method:'POST',headers:{'Content-Type':'application/json','X-Requested-With':'plc-collector'},body:JSON.stringify(body)}:{});
  const data=await res.json();
  if(!res.ok){const error=Error(data.error||'요청을 처리할 수 없습니다.');error.status=res.status;throw error;}
  return data;
}
function openPanel(title) {
  $('dialogtitle').textContent=title; $('form').replaceChildren(); $('form').onsubmit=e=>e.preventDefault();
  if(!$('drawer').open) $('drawer').showModal();
  return $('form');
}
async function collectionPanel(a) {
  const form = openPanel('공정별 수집 준비');
  const loading = el('p', '공정을 불러오는 중…');
  form.append(loading);
  try {
    const { processes } = await PC.api('GET', inFactory('/api/platform/processes'));
    if (!active || !loading.isConnected || !$('drawer').open) return;
    loading.remove();
    if (!processes.length) {
      const link = el('a', '공정 프로젝트 열기', 'btn primary');
      link.href = inFactory('#/processes');
      form.append(el('p', '수집 초안을 저장할 공정 프로젝트를 먼저 등록하세요.'), link);
      return;
    }
    const process = el('select');
    for (const item of processes) {
      const option = el('option', [item.customer, item.factory, item.name].join(' / '));
      option.value = item.id;
      process.append(option);
    }
    form.append(field('공정 프로젝트', process));
    form.append(el('p', '공정별 연결과 신호를 저장합니다. 장치 연결 시험과 수집 시작은 수집 도구에서 실행합니다.', 'muted'));
    submit(form, '수집 초안 열기', async () => {
      const draft = await PC.api('POST', inFactory('/api/platform/assets'), { process_id: process.value, equipment_id: a.id });
      if (active) location.hash = PC.assetLink(draft.id, factoryId);
    });
  } catch (error) {
    if (loading.isConnected) loading.textContent = error.message;
  }
}

function maintenancePanel(a, kind, existing = null) {
  const form = openPanel(existing ? '기록 수정' : kind + ' 추가');
  const name = input(existing?.name || '');
  name.required = true;
  name.maxLength = 200;
  const version = input(existing?.version || '');
  const evidence = el('textarea');
  evidence.value = existing?.evidence || '';
  const date = input(existing?.date || '');
  date.type = 'date';
  const attachment = el('input');
  attachment.type = 'file';
  const targets = db.assets.filter(item => {
    for (let current = item; current; current = asset(current.parent)) {
      if (current.id === a.id) return true;
    }
    return item.id === existing?.target;
  });
  const targetOptions = [['', '미확인'], ...targets.map(item => [item.id, identify(item)])];
  if (existing?.target && !asset(existing.target)) targetOptions.push([existing.target, existing.targetName + ' · 이전 자산']);
  const target = pick(targetOptions, existing?.target || '');
  form.append(field(kind === '현장 변경' ? '변경 내용' : '이름', name));
  if (kind !== '현장 변경') form.append(field('버전 / 개정', version));
  form.append(field('관련 자산', target), field(kind === '프로그램' ? '적용일' : '현장 발생일 / 확인일', date), field('출처 · 확인 근거', evidence));
  if (kind === '문서') {
    form.append(field('파일 첨부 · 최대 512KB', attachment));
    if (existing?.attachment) form.append(el('p', '현재 첨부 · ' + existing.attachment.name, 'muted'));
  }
  submit(form, '저장', async () => {
    const file = attachment.files[0];
    let uploaded;
    if (file) {
      if (file.size > 512 * 1024) throw Error('첨부는 512KB까지 저장할 수 있습니다.');
      const bytes = new Uint8Array(await file.arrayBuffer());
      const chunks = [];
      for (let i=0; i<bytes.length; i+=8192) chunks.push(String.fromCharCode(...bytes.subarray(i, i+8192)));
      uploaded = { name: file.name, type: file.type || 'application/octet-stream', content: btoa(chunks.join('')) };
    }
    await commit({ op: 'maintenance', id: a.id, record: existing?.id, kind, attachment: uploaded,
      name: name.value, version: version.value, target: target.value, date: date.value, evidence: evidence.value
    }, false, kind === '현장 변경' ? '이력' : '자료·프로그램');
  });
  name.focus();
}

function maintenanceRows(panel, a, history = false) {
  const records = (a.maintenance || []).filter(item => (item.kind === '현장 변경') === history);
  const actions = el('div', undefined, 'bar');
  for (const kind of history ? ['현장 변경'] : ['문서', '프로그램']) {
    actions.append(btn(kind + ' 추가', () => maintenancePanel(a, kind)));
  }
  panel.append(actions);
  if (!records.length && !history) panel.append(el('p', '기록된 문서와 프로그램이 없습니다.', 'muted'));
  for (const item of records) {
    const row = el('div', undefined, 'maintenance-row');
    const description = el('div');
    description.append(el('h3', item.name), el('p', [item.kind, item.version, item.date, asset(item.target)?.name || item.targetName].filter(Boolean).join(' · '), 'muted'));
    if (item.evidence) description.append(el('p', item.evidence));
    if (item.attachment) description.append(btn(item.attachment.name + ' 다운로드', async () => {
      try {
        const file = await api(null, 'workspace?attachment=' + encodeURIComponent(item.id));
        download(file.content, file.name, file.type);
      } catch (error) { $('notice').textContent = error.message; }
    }));
    row.append(description, btn('수정', () => maintenancePanel(a, item.kind, item)));
    panel.append(row);
  }
}
function submit(form,title,action) {
  const error=el('p','','error'); error.setAttribute('role','alert');error.tabIndex=-1;
  const save=el('button',title,'primary saving'); save.type='submit'; form.append(error,save);
  form.onsubmit=async e=>{
    e.preventDefault(); if(saving) return; saving=true; save.disabled=true;
    error.textContent='';
    try {await action(e.submitter?.value==='next');} catch(err){error.textContent=err.message;error.focus();} finally{saving=false;save.disabled=false;}
  };
  return save;
}
async function commit(body, again=false, nextTab='구성') {
  const previous=selected;
  db=await api({...body,revision:db.revision});
  if (!active) return;
  $('drawer').close();
  if(body.op==='edit-link' && root.classList.contains('board-workspace')){
    render();
    PC.toast(body.remove?'연결을 해제했습니다.':'연결을 저장했습니다.');
    return;
  }
  show(db.focus||selected,nextTab);
  $('notice').textContent='저장했습니다.';
  if(attachProject && body.op==='create'){
    const id=db.focus;
    try {
      const draft=await PC.api('POST',inFactory('/api/platform/assets'),{process_id:attachProject,equipment_id:id});
      if(active)location.hash=PC.assetLink(draft.id,factoryId);
    } catch(error){
      if(active)$('notice').replaceChildren('설비를 등록했습니다. 프로젝트에 연결하지 못했습니다. '+error.message+' ',
        PC.factoryLink('프로젝트로 돌아가기',inFactory('#/processes?process='+encodeURIComponent(attachProject))));
    }
    return;
  }
  if(again) addPanel(previous);
}
function show(id='', nextTab='구성', navigate=true) {
  selected=asset(id)?id:''; tab=nextTab;
  let current=asset(id);
  while(current){collapsed.delete(current.id);current=asset(current.parent);}
  if(navigate && location.hash!==assetHash(selected,tab)){
    rememberList();
    const step=(history.state?.step||0)+1;
    const listOrigin=route()[0]?history.state?.listOrigin:step;
    history.pushState({step,listOrigin},'',location.pathname+location.search+assetHash(selected,tab));
  }
  render();
  if(selected || !restoreList()) $('title').focus({preventScroll:true});
  if(selected && navigate) window.scrollTo(0,0);
}
function assetHash(id, section='구성'){
  const params = new URLSearchParams();
  if(factoryId) params.set('factory',factoryId);
  if (id) params.set('equipment', id);
  if(id && new URLSearchParams(location.hash.split('?')[1]).has('fromBoard'))params.set('fromBoard','1');
  if (id && section !== '구성') params.set('tab', section);
  return '#/studio' + (params.size ? '?' + params : '');
}
function route(){
  try {
    const params = new URLSearchParams(location.hash.split('?')[1]);
    const id = params.get('equipment') || '', section = params.get('tab');
    return [id,tabs.includes(section)?section:'구성'];
  } catch { return ['','구성']; }
}
function rememberList(){
  if(route()[0]) return;
  const focus = document.activeElement.closest('[data-row-id]');
  history.replaceState({list:{query,filter,placementFilter,readinessFilter,folded:[...listFolded],y:scrollY,row:focus?.dataset.rowId}},'');
}
function restoreList(){
  const state = history.state?.list;
  if(!state) return false;
  window.scrollTo(0,state.y);
  return focusRow(state.row);
}
function focusRow(id){
  const controls = [...root.querySelectorAll('[data-row-id]')].filter(control=>control.dataset.rowId===id);
  const row = controls.find(control=>control.hasAttribute('data-review-action'))||controls[0];
  row?.focus({preventScroll:true});
  return Boolean(row);
}
function restoreRoute(){
  const [id,section] = route();
  const state = history.state?.list;
  if(!id && state){
    ({query,filter,placementFilter,readinessFilter}=state);
    listFolded.clear();
    state.folded.forEach(id=>listFolded.add(id));
  }
  show(id,section,false);
}
function download(content,name,type='application/octet-stream') {
  const blob=new Blob([Uint8Array.from(atob(content),x=>x.charCodeAt(0))],{type});
  const url=URL.createObjectURL(blob), a=el('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
function addPanel(parent='', suggested='', onBoardSave=null) {
  const host=asset(parent), form=openPanel(host?'여기에 추가':'설비 등록');
  let saveButton;
  form.append(el('p',host?path(host):(db.factory?.name||'공장 미지정'),'muted'));
  const mode=pick(['새로 등록','기존 자산 선택']);
  const type=pick([...new Set([...(roles[host?.kind]||machines),...kinds])],suggested||undefined);
  const name=input('','현장에서 부르는 이름'), candidates=pick([]), search=input('','이름 · 형번 · 일련번호');
  const relation=pick(host?['장착','포트 연결','제어 대상','도킹','데이터 매핑','나중에 배치']:['독립 등록']);
  const position=input('','선택 · 예: 02');
  const section=el('div'), relationFields=el('div');
  const optional=el('div');
  const identity = el('div',undefined,'field-grid');
  const basic=el('details'), signal=el('details'), roleGrid=el('div',undefined,'field-grid');
  basic.append(el('summary','추가 기본 정보 · 위치, 일련번호, 사양, 근거'));
  signal.append(el('summary','통신 정보 입력 · 프로토콜, 신호, 주소, 자료형'));
  const scope = pick(collectionOptions,'');
  signal.append(field('수집 대상 여부',scope));
  const controls={manufacturer:input(),model:input()};
  identity.append(field('제조사',controls.manufacturer),field('형번',controls.model));
  const roleControls = {};
  const basicSummary=basic.querySelector('summary');
  type.addEventListener('change',drawRoleFields);
  function drawRoleFields(){
    roleGrid.replaceChildren();
    const keys=roleFields[type.value]||[];
    basicSummary.textContent='추가 기본 정보 · 위치, 일련번호'+(keys.length?', 종류별 사양':' 및 사양');
    for(const key of keys){
      roleControls[key] ??= input();
      roleGrid.append(field(roleLabels[key],roleControls[key]));
    }
  }
  drawRoleFields();
  for(const [group,keys] of [[basic,basicKeys.slice(2)],[signal,signalKeys]]){
    const grid=el('div',undefined,'field-grid');
    for(const key of keys){controls[key]=input();grid.append(field(labels[key],controls[key]));}
    group.append(grid);
  }
  const extra=el('details');
  extra.append(el('summary','제조사·형번 및 추가 정보'),identity,basic);
  if(!factoryId) extra.append(signal);
  optional.append(extra);
  basic.append(roleGrid);
  const start=input('','선택 항목'), end=input('','선택 항목');
  const more=el('input'); more.type='checkbox';const keep=el('label',' 저장 후 계속 추가','check');keep.prepend(more);
  if(host)form.append(field('추가 방법',mode));
  if(host&&!onBoardSave)form.append(section,field('이 자산과의 관계',relation),relationFields,optional,keep);
  else if(host)form.append(section,relationFields,optional);
  else form.append(section,optional);
  function results(){
    candidates.replaceChildren();
    for(const a of db.assets.filter(a=>a.id!==parent && (identify(a)+' '+(a.fields.model||'')).toLowerCase().includes(search.value.toLowerCase())))
      candidates.add(new Option(identify(a),a.id));
    showPlacement();
  }
  const currentLocation=el('p','','muted');
  function showPlacement(){
    const item=asset(candidates.value);
    currentLocation.textContent=item?'현재 위치 · '+(item.parent?path(asset(item.parent)):'독립 · 미배치'):'';
  }
  candidates.onchange=showPlacement;
  function draw(){
    if(saveButton)saveButton.textContent=mode.value==='기존 자산 선택'?'이 자산 연결':
      relation.value==='장착'?'등록하고 장착':'설비 등록';
    section.replaceChildren();
    if(mode.value==='기존 자산 선택'){results(); section.append(field('기존 자산 검색',search),field('연결할 자산',candidates),currentLocation);}
    else section.append(field('종류',type),field('자산 이름',name));
    name.required=mode.value==='새로 등록';
    optional.hidden=mode.value==='기존 자산 선택';
    relationFields.replaceChildren();
    if(relation.value==='장착'&&!(onBoardSave&&window.isProcessLine(host))){
      relationFields.append(field('슬롯 또는 장착 위치',position));
      const slots=(host?.fields.slots||'').split(/[,，]/).map(s=>s.trim()).filter(Boolean);
      if(slots.length){
        const list=el('datalist');list.id='known-slots';
        for(const slot of slots)list.append(new Option(slot,slot));
        position.setAttribute('list',list.id);relationFields.append(list);
      }
    }
    else if(relation.value==='포트 연결') relationFields.append(field('현재 자산 포트',start),field('상대 자산 포트',end));
    else if(relation.value==='데이터 매핑') relationFields.append(field('원본 신호',start),field('대상 속성',end));
  }
  mode.onchange=draw;relation.onchange=draw;search.oninput=results;draw();
  saveButton=submit(form,host?'등록하고 장착':'설비 등록',async()=>{
    const mounting=relation.value==='장착';
    const linked=['포트 연결','제어 대상','도킹','데이터 매핑'].includes(relation.value);
    let body;
    if(mode.value==='기존 자산 선택'){
      if(!candidates.value)throw Error('자산을 선택하세요.');
      if(!linked&&!mounting)throw Error('기존 자산에 적용할 관계를 선택하세요.');
      const a=asset(candidates.value);
      if(mounting && a.parent && a.parent!==parent) {
        if(!confirm(path(a)+'에서 '+path(host)+'로 이동할까요?'))return;
      }
      body=linked?{op:'link',id:parent,other:a.id,relation:relation.value,from:start.value,to:end.value}:
                  {op:'place',id:a.id,parent,slot:position.value};
    }else{
      body={op:'create',name:name.value,kind:type.value,parent:mounting?parent:'',slot:mounting?position.value:''};
        body.fields=Object.fromEntries(Object.entries(controls).map(([key,control])=>[key,control.value]));
      body.fields.collectionScope=scope.value;
      for(const key of roleFields[type.value]||[])body.fields[key]=roleControls[key].value;
      if(linked)Object.assign(body,{related:parent,relation:relation.value,from:start.value,to:end.value});
    }
    if(!onBoardSave)return commit(body,more.checked);
    db=await api({...body,revision:db.revision});
    if(active){$('drawer').close();onBoardSave(db.focus);PC.toast('자산을 등록했습니다.');}
  });
}
function edit(a,group,queue=null) {
  const f=openPanel(a.name+' · '+(group||'정보 보완'));
  const n=input(a.name), k=pick(kinds.includes(a.kind)?kinds:[...kinds,a.kind],a.kind);
  const basic = group!=='통신·신호';
  const communication = group!=='기본 정보';
  const status=reviewStatus(a), controls={};
  const scope=pick(collectionOptions,status.scope);
  if(basic){
    n.required=true;
    const grid = el('div',undefined,'field-grid');
    grid.append(field('이름',n),field('종류',k));
    f.append(grid);
  }
  function addFields(keys){
    const grid=el('div',undefined,'field-grid');
    for(const key of keys){
      controls[key] ??= input(a.fields[key]||'');
      grid.append(field(labels[key]||roleLabels[key],controls[key]));
    }
    f.append(grid);
    return grid;
  }
  if(queue){
    const missing=[...(basic?status.basic:[]),...(communication?status.signal:[])];
    f.append(el('p',missing.length?'보완할 항목 · '+missing.map(key=>labels[key]).join(', '):'입력 상태를 확인하세요.','muted'));
  }
  let activeRoleKeys=[];
  if(basic){
    f.append(el('h3','기본 정보'));
    addFields(basicKeys);
    let roleGrid=addFields([]);
    function updateRoleFields(){
      activeRoleKeys=roleFields[k.value]||[];
      const replacement=addFields(activeRoleKeys);
      roleGrid.replaceWith(replacement);
      roleGrid=replacement;
    }
    updateRoleFields();
    k.onchange=updateRoleFields;
  }
  if(communication){
    f.append(el('h3','통신·신호'),field('수집 대상 여부',scope));
    addFields(signalKeys);
  }
  const save=submit(f,'저장',async next=>{
    const keys=[...(basic?[...basicKeys,...activeRoleKeys]:[]),...(communication?signalKeys:[])];
    const fields=Object.fromEntries(keys.map(key=>[key,controls[key].value]));
    if(communication)fields.collectionScope=scope.value;
    const body={op:'edit',id:a.id,name:n.value,kind:k.value,fields};
    if(!queue)return commit(body,false,group);
    const y=scrollY;
    db=await api({...body,revision:db.revision});
    $('drawer').close();
    render();
    window.scrollTo(0,y);
    const remaining=queue.slice(queue.indexOf(a.id)+1).filter(id=>{
      const candidate=asset(id);
      return candidate && reviewMatches(reviewStatus(candidate),readinessFilter);
    });
    if(!focusRow(a.id) && !focusRow(remaining[0])) $('title').focus({preventScroll:true});
    $('notice').textContent=a.name+' 저장 완료'+(next&&!remaining.length?' · 다음 보완 자산이 없습니다.':'');
    if(next && remaining.length)edit(asset(remaining[0]),group,queue);
  });
  if(queue && queue.indexOf(a.id)<queue.length-1){
    const advance=el('button','저장 후 다음 자산');
    advance.type='submit';
    advance.value='next';
    save.after(advance);
  }
  const first=(basic && status.basic[0])||(communication && status.signal[0]);
  (queue && first ? controls[first] : basic ? n : scope)?.focus();
}
function reviewMatches(status,key){
  if (!key) return true;
  if (key === 'decision') return status.decision;
  return key==='missing' ? status.basic.length || status.signal.length || status.decision : status[key].length;
}
function placement(a,replace=false,target,after) {
  const f=openPanel(replace?'구성품 교체':'장착 위치 변경');
  const options=db.assets.filter(b=>{
    if(replace) return b.id!==a.id && !b.parent;
    for(let p=b;p;p=asset(p.parent)) if(p.id===a.id) return false;
    return true;
  }).map(b=>[b.id,identify(b)]);
  const parent=pick(replace?options:[['','독립 · 미배치'],...options],replace?undefined:target??a.parent);
  const slot=input(parent.value===a.parent?a.slot:'');
  f.append(el('p',path(a),'muted'),field(replace?'교체할 기존 자산':'상위 자산',parent));
  if(!replace){
    const preview=el('p','','board-route');
    const update=()=>preview.textContent=path(a)+' → '+(asset(parent.value)?path(asset(parent.value)):'독립 · 미배치')+
      (parent.value&&slot.value?' · '+slot.value:'')+' / 직속 구성품 '+db.assets.filter(b=>b.parent===a.id).length+'개 함께 이동';
    parent.onchange=()=>{slot.value=parent.value===a.parent?a.slot:'';update();};
    slot.oninput=update;update();
    f.append(field('슬롯 또는 위치',slot),preview);
  }
  submit(f,replace?'교체':'위치 저장',async()=>{
    const payload=replace?{op:'replace',id:a.id,replacement:parent.value}:
      {op:'place',id:a.id,parent:parent.value,slot:parent.value?slot.value:''};
    if(!after)return commit(payload);
    db=await api({...payload,revision:db.revision});
    if(active){$('drawer').close();after();PC.toast('장착 위치를 저장했습니다.');}
  });
}
function linkPanel(a,l){
  const f=openPanel(l.kind+' 편집'), start=input(l.start),end=input(l.end);
  f.append(el('p',asset(l.a).name+' → '+asset(l.b).name),field('시작 지점',start),field('상대 지점',end));
  const remove=el('input');remove.type='checkbox';
  const check=el('label',' 이 연결 해제','check');check.prepend(remove);f.append(check);
  submit(f,'저장',()=>commit({op:'edit-link',id:a.id,index:db.links.indexOf(l),from:start.value,to:end.value,remove:remove.checked}));
}
function importPanel(file) {
  const form=openPanel('가져오기 미리보기');
  form.append(el('p','파일을 확인하고 있습니다.'));
  async function inspect(){
    if(file.size>3*1024*1024)throw Error('3MB 이하 파일을 선택하세요.');
    const content=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=()=>reject(Error('파일을 읽을 수 없습니다.'));reader.readAsDataURL(file);});
    const raw={filename:file.name,content}, info=await api(raw,'preview');
    if(!$('drawer').open||$('dialogtitle').textContent!=='가져오기 미리보기')return;
    form.replaceChildren(el('strong',file.name),el('p','등록 위치 · '+(db.factory?.name||'공장 미지정'),'muted'),
      el('p','등록할 설비를 고르세요. 기존 실물이 일치하면 해당 실물에 원본을 보관합니다.','muted'));
    const checks=[];
    for(const row of info.shells){
      const existing=db.assets.find(a=>a.id===row.asset_id||a.shell===row.id);
      const c=el('input'); c.type='checkbox'; c.checked=!existing||Boolean(db.factory&&row.mapping_count);c.value=row.id;checks.push(c);
      const label=el('label',' '+row.name+' · '+(existing?'기존 실물':row.component?'구성품을 자산으로 등록':'새 자산')+(row.parent?' · 장착 관계 확인':''),'check');label.prepend(c);form.append(label);
    }
    if(db.factory&&info.shells.some(row=>row.mapping_count)){
      form.append(el('p','앱 수집 프로필의 측정값과 읽기 설정을 새 초안 또는 기존 빈 초안에 채웁니다. 설정이 입력된 초안은 유지합니다.','muted'));
    }
    if(info.connections.length)form.append(el('p','설비 연결 '+info.connections.length+'건 · 양쪽 자산을 선택하면 함께 복원합니다.','muted'));
    form.append(el('p','원본 서브모델 · '+(info.submodels.map(s=>s.name).join(', ')||'없음'),'muted'));
    for(const warning of info.warnings)form.append(el('p',warning,'error'));
    submit(form,'선택 항목 등록',()=>commit({...raw,op:'import',selected:checks.filter(c=>c.checked).map(c=>c.value)}));
  }
  inspect().catch(e=>form.replaceChildren(el('p',e.message,'error')));
}
function exportPanel(a) {
  const f=openPanel('AASX 내보내기');f.append(el('p',path(a)),el('p','설비 이름과 식별자, 장착 구조를 파일에 담습니다. 함께 전달할 정보를 선택하세요.','muted'));
  const registration=el('input');registration.type='checkbox';
  const option=el('label',' 종류·형번·위치·사양·문서명·슬롯 포함 (앱 확장)','check');
  option.prepend(registration);f.append(option);
  const included=new Set([a.id]);
  function includeChildren(id){for(const c of db.assets.filter(x=>x.parent===id)){included.add(c.id);includeChildren(c.id);}}
  includeChildren(a.id);
  const preview=el('details');preview.open=included.size<=6;
  preview.append(el('summary','포함 설비 '+included.size+'개 · 상위 설비 제외'));
  for(const id of included)preview.append(el('p',path(asset(id))));
  f.prepend(preview,el('p','설비 정보 전달 · 연결 초안은 제외합니다. 문서명은 원본 파일이 아닙니다. 원본 모델을 추가하면 주소와 첨부가 포함될 수 있습니다.'));
  f.append(el('p', '현재 구성에 포함되는 자산 ' + included.size + '개 · ' +
    (included.size > 1 ? '현재 장착을 IDTA 02011 계층으로 생성합니다.' : '선택한 자산을 단독으로 인계합니다.'), 'muted'));
  if (a.sources.length) {
    f.append(el('p', '가져온 원본은 기본 정보에서 그대로 다운로드할 수 있습니다. 여기서는 현재 구성으로 파일을 생성합니다.', 'muted'));
  }
  const maintenance=el('input');maintenance.type='checkbox';
  if (db.assets.some(item => included.has(item.id) && item.maintenance?.length)) {
    f.append(field('자료·프로그램 및 현장 변경 기록 포함 (앱 확장)', maintenance));
  }
  const connections=el('input');connections.type='checkbox';
  const physical=db.links.filter(l=>l.kind!=='데이터 매핑'&&(included.has(l.a)||included.has(l.b)));
  if(physical.length){
    const label=el('label',' 포트·제어·도킹 연결 '+physical.length+'건 포함 (앱 확장)','check');label.prepend(connections);f.append(label);
    f.append(el('small','양쪽 포트 이름과 연결 상대의 이름·식별자를 함께 전달합니다.','muted'));
  }
  const sources=[...new Set(db.assets.filter(x=>included.has(x.id)).flatMap(x=>x.sources))];
  const source=pick([['','기본 인계'],...sources.map(s=>[s,'가져온 원본 · '+s.slice(0,12)])]), choices=el('div');
  const purposes=[['handover','설비 인계'],['read','읽기 방법 공유'],
    ['mapping','AAS 값 연결 규칙 공유'],['history','이력 공유']];
  const purpose=pick(purposes,'handover');
  f.prepend(field('내보내기 목적',purpose));
  const explanations={
    handover:'설비 식별과 장착 구조를 내보냅니다. 필요한 등록 정보와 문서를 아래에서 고르세요.',
    read:'원본 AID에서 장치와 값을 읽는 방법을 포함합니다.',
    mapping:'원본 AIMC와 참조하는 읽기 방법·대상 모델을 포함합니다.',
    history:'원본 시계열과 참조하는 이력 모델을 포함합니다.'
  };
  const guidance=el('p','','muted');
  purpose.parentElement.after(guidance);
  if(sources.length)f.append(field('원본 서브모델 추가',source));
  f.append(choices);
  const categories={
    read:/AssetInterfacesDescription/i,mapping:/AssetInterfacesMappingConfiguration/i,history:/TimeSeries/i
  };
  let options=[], version=0, loading=false, modelError='', selected=new Set();
  function categoryMatch(o){
    return categories[purpose.value]?.test([o.name,...o.semantic].join(' '));
  }
  function renderChoices(){
    guidance.textContent=explanations[purpose.value];
    choices.replaceChildren();
    if(loading)choices.append(el('p','원본 모델을 확인하는 중…','muted'));
    if(modelError)choices.append(el('p',modelError,'error'));
    if(!source.value&&purpose.value!=='handover')
      choices.append(el('p',sources.length?'해당 모델이 들어 있는 원본을 선택하세요.':'이 자산에 가져온 원본 AASX가 없습니다.','muted'));
    if(source.value&&!loading&&!modelError&&!options.some(o=>purpose.value==='handover'||categoryMatch(o)))
      choices.append(el('p','선택한 목적에 맞는 원본 서브모델이 없습니다.','muted'));
    const required=new Set(options.filter(o=>selected.has(o.id)).flatMap(o=>o.requires));
    for(const o of options){
      const box=el('input');box.type='checkbox';box.value=o.id;
      box.checked=selected.has(o.id)||required.has(o.id);
      box.disabled=Boolean(o.missing.length)||required.has(o.id);
      box.onchange=()=>{
        if(box.checked)selected.add(o.id);else selected.delete(o.id);
        renderChoices();
        [...choices.querySelectorAll('input')].find(input=>input.value===o.id)?.focus();
      };
      const title=el('label',' '+o.name,'check');title.prepend(box);choices.append(title);
      const related=[...o.dependencies,...o.assets];
      if(related.length)choices.append(el('small','함께 포함 · '+related.join(', '),'muted'));
      if(o.missing.length)choices.append(el('small','원본에 없는 참조 · '+o.missing.join(', '),'error'));
    }
  }
  function selectPurposeModels(){
    selected=new Set(options.filter(o=>categoryMatch(o)&&!o.missing.length).map(o=>o.id));
    renderChoices();
  }
  async function loadSource(){
    const request=++version, digest=source.value;
    options=[];selected.clear();modelError='';loading=Boolean(digest);renderChoices();
    if(!digest)return;
    try{
      const data=await api({op:'source-options',id:a.id,source:digest,revision:db.revision,
        registration:registration.checked,connections:connections.checked});
      if(request===version)options=data.options;
    }catch(error){if(request===version)modelError=error.message;}
    finally{if(request===version){loading=false;selectPurposeModels();}}
  }
  source.onchange=loadSource;
  registration.onchange=connections.onchange=()=>{if(source.value)loadSource();};
  purpose.onchange=()=>{
    if(!source.value&&purpose.value!=='handover'&&sources.length===1){source.value=sources[0];loadSource();}
    else selectPurposeModels();
  };
  renderChoices();
  submit(f,'AASX 다운로드',async()=>{
    if(loading||modelError)throw Error(modelError||'원본 모델 확인이 끝난 뒤 다시 다운로드하세요.');
    if(purpose.value!=='handover'&&!options.some(o=>selected.has(o.id)&&categoryMatch(o)))
      throw Error('선택한 목적에 해당하는 원본 모델을 포함하세요.');
    const models=[...selected];
    const data=await api({op:'export',id:a.id,revision:db.revision,registration:registration.checked,connections:connections.checked,maintenance:maintenance.checked,source:source.value,models});
    download(data.content,a.name+'.aasx');$('drawer').close();
  });
}
function processBoard(view,state){
  const {h}=PC, byId=new Map(db.assets.map(a=>[a.id,a])), children=new Map();
  for(const a of db.assets){
    const parent=byId.has(a.parent)?a.parent:'';
    if(!children.has(parent))children.set(parent,[]);
    children.get(parent).push(a);
  }
  const roots=children.get('')||[], params=new URLSearchParams(location.hash.split('?')[1]);
  const preferencesKey='plc-board-view:1:'+factoryId;
  let preferences;
  try{preferences=JSON.parse(localStorage.getItem(preferencesKey));}catch{}
  const modes=['overview','structure','flow','measure','split','list'];
  state.root??=preferences?.root||'';
  if(params.has('root')||params.has('all')){
    state.root=params.get('root')||'';state.id='';state.y=0;state.query=query='';
    if(modes.includes(params.get('view')))state.mode=params.get('view');
    state.fit=true;
    history.replaceState(history.state,'',inFactory('#/studio?board=1'));
  }
  if(!byId.has(state.root))state.root='';
  while(byId.get(state.root)?.parent)state.root=byId.get(state.root).parent;
  state.mode ||= modes.includes(preferences?.mode)?preferences.mode:'overview';
  state.layouts ||= new Map();
  const validIds=ids=>Array.isArray(ids)?ids.filter(id=>byId.has(id)):[];
  state.expanded ||= new Set(validIds(preferences?.expanded));
  state.collapsedSlots ||= new Set(validIds(preferences?.collapsedSlots));
  state.separateSensors ||= new Set(validIds(preferences?.separateSensors));
  const entryAsset=byId.get(params.get('focus'));
  const entryMode=params.get('view');
  const addFromDetail=entryAsset && params.has('addComponent');
  if(entryAsset && !boardEntryHandled){
    state.root=entryAsset.id;
    for(let parent=byId.get(entryAsset.parent);parent;parent=byId.get(parent.parent)){
      state.expanded.add(parent.id);state.collapsedSlots.delete(parent.id);state.root=parent.id;
    }
    state.id=state.center=entryAsset.id;state.value=null;state.query=query='';
    if(modes.includes(entryMode))state.mode=entryMode;
    else if(state.mode==='list')state.mode='flow';
    boardEntryHandled=true;
  }
  function savePreferences(){
    try{localStorage.setItem(preferencesKey,JSON.stringify({root:state.root,mode:state.mode,
      expanded:[...state.expanded],collapsedSlots:[...state.collapsedSlots],
      separateSensors:[...state.separateSensors]}));}
    catch{}
  }
  const q=input(query,'공장 전체에서 설비 · 센서 · 형번 검색');
  q.type='search';q.setAttribute('aria-label','공정판 검색');
  const scope=pick([['','공장 전체'],...roots.map(a=>[a.id,a.name])],state.root);
  scope.setAttribute('aria-label','라인 또는 독립 설비');
  const groups=h('section',{class:'board-groups','aria-label':'설비 구성'});
  const info=h('section',{class:'panel board-info','aria-label':'선택한 설비'});
  const status=h('p',{class:'muted pb-status',role:'status'});
  const viewMode=pick([['overview','한눈에 보기'],['structure','설비 구성'],['flow','공정 흐름'],
    ['measure','통신·측정값'],['split','나란히 보기'],['list','목록으로 보기']],state.mode);
  viewMode.setAttribute('aria-label','공정판 보기');
  const flowButton=btn('흐름 연결',()=>startFlow());
  const layout=h('div',{class:'board-layout pb-layout'},groups,info);
  const results=h('div',{class:'pb-results'});
  const editing=h('div',{class:'pb-editing',role:'status',hidden:true});
  const wide=btn('',()=>setWide(!state.wide),'pb-wide-toggle');
  function setWide(enabled){
    state.wide=Boolean(enabled);
    root.classList.toggle('pb-wide',state.wide);
    wide.title=state.wide?'기본 화면으로 돌아가기 (Esc)':'공정판 넓게 보기';
    wide.setAttribute('aria-label',wide.title);
    wide.setAttribute('aria-pressed',String(state.wide));
    wide.replaceChildren(PC.icon(state.wide?'shrink':'expand',18));
  }
  setWide(state.wide);
  const search=h('div',{class:'pb-search'},PC.icon('search',17),q);
  const toolbar=h('div',{class:'pb-toolbar'},scope,search,viewMode,flowButton,wide);
  root.querySelector('.actions').before(toolbar);
  view.append(editing,results,status,layout);
  let drafts=null,error='',activeValue=state.value,selectedButton=null,graph=null,selectedEdge=null;
  let flowStart=null, linking=false, targetAction=null;
  const records=id=>(drafts||[]).filter(d=>d.equipment_id===id);

  function markLinking(){
    layout.classList.toggle('pb-connecting',linking);
    for(const control of groups.querySelectorAll('[data-equipment]')){
      control.classList.toggle('pb-origin',linking&&control.dataset.equipment===flowStart);
    }
  }
  function stopFlow(){
    linking=false;flowStart=null;targetAction=null;editing.hidden=true;flowButton.setAttribute('aria-pressed','false');
    markLinking();
  }
  function startFlow(id=null){
    if(linking && !id){stopFlow();return;}
    linking=true;flowStart=id;targetAction=null;flowButton.setAttribute('aria-pressed','true');
    editing.hidden=false;
    editing.replaceChildren(el('strong',id?'출발 · '+path(byId.get(id)):'흐름 연결'),
      el('span',id?'도착 설비를 선택하세요.':'출발 설비를 선택하세요.'),
      btn('검색으로 선택',()=>{flowPanel(id);stopFlow();}),btn('취소',stopFlow));
    markLinking();
  }
  function chooseTarget(label,action,origin=null){
    stopFlow();linking=true;targetAction=action;flowStart=origin;
    editing.hidden=false;
    editing.replaceChildren(el('strong',label),el('span','캔버스 또는 검색 결과에서 대상을 선택하세요.'),btn('취소',stopFlow));
    markLinking();
  }
  boardEvents=new AbortController();
  window.addEventListener('keydown',e=>{
    if(e.key!=='Escape'||e.defaultPrevented||document.querySelector('dialog[open],:popover-open')||
      (e.target===q&&q.value))return;
    if(linking)stopFlow();
    else if(state.wide)setWide(false);
  },{signal:boardEvents.signal});

  function selectGraph(id,{center=false, value=null}={}){
    if(linking){
      if(targetAction){if(targetAction(byId.get(id)))stopFlow();return;}
      if(!flowStart){startFlow(id);return;}
      if(flowStart===id){PC.toast('도착 설비는 출발 설비와 달라야 합니다.','bad');return;}
      flowPanel(flowStart,id);stopFlow();return;
    }
    state.id=id;state.value=activeValue=value;selectedEdge=null;
    if(center){
      let p=byId.get(id);
      while(p?.parent){state.expanded.add(p.parent);state.collapsedSlots.delete(p.parent);p=byId.get(p.parent);}
      if(state.root&&p?.id!==state.root)state.root=p?.id||'';
      savePreferences();
      state.center=id;draw();graph?.focus(id);
    }else{
      describe();
      if(!graph&&matchMedia('(max-width:880px)').matches)info.scrollIntoView({block:'nearest'});
    }
  }
  function edgeSelect(edge){
    selectedEdge=edge;
    state.id=edge.kind==='read'?edge.values[0].d.equipment_id:edge.flow?.from||edge.from;
    state.value=activeValue=edge.kind==='read'?edge.values[0].d.id+':'+edge.values[0].i:null;
    describe();
    info.querySelector('.pb-edge-detail')?.focus({preventScroll:true});
  }
  function addOnBoard(parent, point, returnToDetail=false) {
    const board=graph;
    let saved=false;
    addPanel(parent?.id||'', '', id=>{
      saved=true;
      const added=asset(id);
      if(!added)return;
      const independentOutside=state.root&&!added.parent;
      const placed=!query&&!independentOutside&&point&&(!added.parent||window.isProcessLine(parent));
      if(placed)board?.place(id,point);
      if(independentOutside)state.root='';
      if(added.parent){state.expanded.add(added.parent);state.collapsedSlots.delete(added.parent);}
      state.query=query='';state.id=id;state.value=null;state.center=placed?null:id;
      if(returnToDetail)history.replaceState(history.state,'',boardPath(id));
      savePreferences();render();
    });
    if(returnToDetail)$('drawer').addEventListener('close',()=>{
      if(active&&!saved)location.hash=assetHash(parent.id);
    },{once:true});
  }
  function selectParent(a) {
    chooseTarget(a.name+' · 새 상위 설비',b=>{
      for(let p=b;p;p=byId.get(p.parent)){
        if(p.id===a.id){PC.toast('자기 자신이나 하위 설비를 선택할 수 없습니다.','bad');return false;}
      }
      placement(a,false,b.id,()=>refreshPlacement(a.id));return true;
    },a.id);
  }
  function refreshPlacement(id){
    let current=asset(id);
    while(current?.parent){
      state.expanded.add(current.parent);
      state.collapsedSlots.delete(current.parent);
      current=asset(current.parent);
    }
    // A placement edit is not navigation. Keep the current scope and camera.
    state.id=id;state.value=null;
    savePreferences();render();
  }
  function sensorDisplayAction(a){
    return state.separateSensors.has(a.id)?'상위 설비 카드 안에 표시':'공정판에 따로 표시';
  }
  function componentConfirmationAction(a){
    const parent=byId.get(a.parent);
    if(!parent||window.isProcessLine(parent)||window.isProcessLine(a)||a.assetKind==='Type'||machines.includes(a.kind))return null;
    const confirmed=a.confirmed_component_of===parent.id;
    if(!confirmed&&window.isBoardComponent(a,parent))return null;
    const label=confirmed?'장착 구성품 확인 취소':'장착 구성품으로 확인';
    return [label,()=>{
      const form=openPanel(label);
      form.append(el('p',a.name+' · 상위 설비 '+path(parent)));
      form.append(el('p',confirmed?'공정판에서 개별 카드로 다시 표시합니다.':'이 설비에 실제로 장착된 구성품인지 확인하세요. 저장하면 상위 카드 안에 표시됩니다.'));
      submit(form,confirmed?'확인 취소 저장':'장착 구성품 확인 저장',async()=>{
        db=await api({op:'confirm-component',id:a.id,parent:parent.id,confirmed:!confirmed,revision:db.revision});
        if(!active)return;
        $('drawer').close();refreshPlacement(a.id);
      });
    }];
  }
  function toggleSensorDisplay(a){
    if(state.separateSensors.delete(a.id)){
      for(let parent=byId.get(a.parent);parent;parent=byId.get(parent.parent)){
        state.expanded.add(parent.id);state.collapsedSlots.delete(parent.id);
      }
    }else state.separateSensors.add(a.id);
    state.id=a.id;
    selectedEdge=null;
    savePreferences();draw();graph?.focus(a.id);
  }
  async function saveFlow(body,revision) {
    db=await api({...body,revision});
    if(!active)return;
    if(body.from)state.id=body.from;
    $('drawer').close();
    render();
    PC.toast(body.op==='remove-flow'?'생산 흐름을 해제했습니다.':'생산 흐름을 저장했습니다.');
  }
  async function removeFlow(flow) {
    if(!await PC.confirmBox('이 생산 흐름을 해제할까요?',{title:'흐름 해제',ok:'해제'})||!layout.isConnected||saving)return;
    saving=true;
    try{await saveFlow({op:'remove-flow',flow:flow.id},db.revision);}
    catch(error){PC.toast(error.message,'bad');}
    finally{saving=false;}
  }
  async function changeReader({d,v,i},target) {
    const destination=target?path(target):'미지정';
    if(!await PC.confirmBox(PC.measureName(v)+' → '+destination+'. 이 값의 통신·주소·자료형·배율을 초기화합니다. '+
      (d.tags>1?'이 값은 별도 초안으로 분리합니다. ':'')+'수집 설정에 반영하려면 초안을 다시 검토하세요.',
      {title:target?'읽는 장치 변경':'읽는 장치 연결 해제',ok:target?'초안 저장':'연결 해제'})||!layout.isConnected||saving)return;
    saving=true;
    try{
      const result=await PC.api('POST',inFactory('/api/platform/measurement?id='+encodeURIComponent(d.id)),
        {revision:d.revision,index:i,source_id:target?.id||''});
      state.id=d.equipment_id;state.value=activeValue=result.id+':0';
      await load();
      PC.toast(target?'초안 저장됨 · 읽기 설정을 다시 확인하세요.':'읽는 장치 연결을 해제했습니다.');
    }catch(error){await load();PC.toast(error.message,'bad');}
    finally{saving=false;}
  }
  function selectReader(measurement) {
    const {d,v}=measurement;
    chooseTarget(PC.measureName(v)+' · 읽는 장치',b=>{
      if(!b||b.assetKind==='Type'||b.id===d.source_equipment_id){
        PC.toast('다른 장치 인스턴스를 선택하세요.','bad');return false;
      }
      changeReader(measurement,b);return true;
    },d.equipment_id);
  }
  function withMeasurement(values,title,action) {
    if(values.length===1){action(values[0]);return;}
    const form=openPanel(title);
    const choice=pick(values.map(({d,v},i)=>[String(i),path(byId.get(d.equipment_id))+' · '+PC.measureName(v)]));
    form.append(field('측정값',choice));
    form.append(btn('선택',()=>{
      $('drawer').close();action(values[Number(choice.value)]);
    }));
  }
  function contextItems({asset:a,edge,point}) {
    if(edge?.members)return [['연결 목록 보기',()=>edgeSelect(edge)]];
    if(edge?.kind==='flow')return [
      ['흐름 수정',()=>flowPanel(null,null,edge.flow)],['흐름 해제',()=>removeFlow(edge.flow)]
    ];
    if(edge?.kind==='read')return [
      ['읽는 장치 변경',()=>withMeasurement(edge.values,'읽는 장치를 바꿀 측정값',selectReader)],
      ['연결 해제',()=>withMeasurement(edge.values,'연결을 해제할 측정값',value=>changeReader(value,null))]
    ];
    if(edge?.link)return [['연결 편집',()=>linkPanel(byId.get(edge.link.a),edge.link)]];
    if(edge?.kind==='tree')return [['장착 위치 변경',()=>placement(byId.get(edge.to),false,undefined,
      ()=>refreshPlacement(edge.to))]];
    if(!a)return [['설비 추가',()=>addOnBoard(null,point)]];
    const line=window.isProcessLine(a);
    const actions=[[line?'이 라인에 설비 추가':'하위 구성품 추가',()=>addOnBoard(a,point)]];
    const confirmation=componentConfirmationAction(a);
    if(confirmation)actions.push(confirmation);
    if(window.isBoardMountedSensor(a,byId.get(a.parent)))
      actions.push([sensorDisplayAction(a),()=>toggleSensorDisplay(a)]);
    if(!line){
      actions.push(['다음 공정 연결',()=>startFlow(a.id)],['상위 설비 연결',()=>selectParent(a)]);
      const values=records(a.id).flatMap(d=>d.measurements.map((v,i)=>({d,v,i})));
      if(values.length)actions.push(['읽는 장치 지정',()=>withMeasurement(values,'장치를 지정할 측정값',selectReader)]);
    }
    return actions;
  }
  function flowPanel(startId,endId,existing){
    const form=openPanel(existing?'생산 흐름 편집':'생산 흐름 연결');
    const choices=[['','설비 선택'],...db.assets.map(a=>[a.id,path(a)])];
    const start=pick(choices,existing?.from||startId||'');
    const end=pick(choices,existing?.to||endId||'');
    const condition=input(existing?.condition||'','예 · 검사 불합격 시');
    condition.maxLength=120;start.required=end.required=true;
    const filterField=input('','설비 이름 · 형번으로 후보 찾기');
    filterField.oninput=()=>{
      const term=filterField.value.trim().toLowerCase();
      for(const control of [start,end]) for(const option of control.options){
        const a=byId.get(option.value);
        option.hidden=Boolean(a&&option.value!==control.value&&term&&
          !(option.text+' '+a.fields.model).toLowerCase().includes(term));
      }
    };
    const revision=db.revision, preview=el('p','','board-route');
    const allowance=input();allowance.type='checkbox';
    const loop=field('재작업 등 되돌아오는 경로로 연결',allowance);
    const refresh=()=>{
      const a=byId.get(start.value), b=byId.get(end.value);
      preview.textContent=(a?path(a):'출발 설비 선택')+' → '+(b?path(b):'도착 설비 선택')+
        (condition.value.trim()?' · '+condition.value.trim():'');
      const adjacency=new Map();
      for(const f of db.flows||[]){
        if(f.id===existing?.id)continue;
        if(!adjacency.has(f.from))adjacency.set(f.from,[]);
        adjacency.get(f.from).push(f.to);
      }
      const todo=b?[b.id]:[],visited=new Set();
      while(todo.length){
        const id=todo.pop();
        if(visited.has(id))continue;
        visited.add(id);
        for(const to of adjacency.get(id)||[])todo.push(to);
      }
      loop.hidden=!a||a===b||!visited.has(a.id);
      allowance.checked=false;
    };
    start.onchange=end.onchange=()=>{filterField.oninput();refresh();};
    condition.oninput=refresh;
    form.append(field('설비 검색',filterField),field('출발 설비',start),field('도착 설비',end),
      field('분기 조건 · 선택',condition),preview,loop);
    refresh();
    const save=submit(form,'흐름 저장',async()=>{
      if(!loop.hidden&&!allowance.checked)throw Error('되돌아오는 경로를 검토하고 허용 여부를 선택하세요.');
      try{await saveFlow({op:'save-flow',flow:existing?.id,from:start.value,to:end.value,
        condition:condition.value,allow_loop:!loop.hidden&&allowance.checked},revision);}
      catch(e){
        if(e.status===409&&!form.querySelector('.pb-reload')) form.append(btn('최신 공정판 다시 불러오기',async()=>{
          try{db=await api();if(active){$('drawer').close();render();}}
          catch(err){PC.toast(err.message,'bad');}
        },'pb-reload'));
        throw e;
      }
    });
    if(existing){
      const remove=btn('흐름 해제',()=>{if(!save.disabled)removeFlow(existing);});
      form.append(remove);
    }
  }

  function highlight(source){
    graph?.update(state.id,source,selectedEdge);
    for(const b of groups.querySelectorAll('[data-equipment]')){
      b.classList.toggle('board-source',b.dataset.equipment===source);
    }
  }
  function sizeInspector(){
    info.hidden=!byId.has(state.id)&&state.mode!=='list';
    layout.classList.toggle('pb-inspecting',!info.hidden);
  }
  function describe(){
    const a=byId.get(state.id);
    sizeInspector();
    info.replaceChildren();info.scrollTop=0;highlight(null);
    if(!a){info.append(el('h2','설비 정보'),el('p','설비를 선택하면 측정값과 읽는 장치가 표시됩니다.'));return;}
    const back=btn('← 설비 구성',()=>{
      selectedButton?.focus();selectedButton?.scrollIntoView({block:'center'});
    },'board-back');
    if(!graph)info.append(back);
    info.append(h('div',{class:'pb-info-top'},el('small',path(a)),btn('닫기',()=>{
      const id=state.id;
      state.id='';state.value=activeValue=null;selectedEdge=null;describe();graph?.focus(id);
    })),el('h2',a.name));
    if(graph && !graph.contains(a.id)){
      info.append(el('p','현재 보기 밖에 있는 설비입니다.'),
        btn('설비 위치로 이동',()=>{
          state.query=query=q.value='';
          selectGraph(a.id,{center:true});
        }));
    }
    if(selectedEdge){
      const section=h('section',{class:'pb-edge-detail',tabindex:-1},el('h3',selectedEdge.label));
      const endpointLabel=(id,port)=>[path(byId.get(id)),port].filter(Boolean).join(' · ');
      for(const edge of selectedEdge.members||[selectedEdge]){
        const row=h('div',{class:'pb-connection-detail'});
        if(selectedEdge.members)row.append(el('strong',edge.kind==='read'?'읽는 장치':edge.label));
        if(edge.kind==='read'){
          for(const {d,v,i} of edge.values){
            row.append(el('p',endpointLabel(d.equipment_id)+' → '+endpointLabel(d.source_equipment_id)),
              btn(PC.measureName(v),()=>{
                selectGraph(d.equipment_id,{value:d.id+':'+i});
                info.querySelector('[aria-pressed=true]')?.focus();
              }));
          }
        }else{
          const from=edge.flow?.from||edge.link?.a||edge.parentId||edge.from;
          const to=edge.flow?.to||edge.link?.b||edge.to;
          row.append(el('p',endpointLabel(from,edge.link?.start)+' → '+endpointLabel(to,edge.link?.end)));
          if(edge.link)row.append(btn('연결 편집',()=>linkPanel(byId.get(from),edge.link)));
          if(edge.flow)row.append(btn('흐름 편집',()=>flowPanel(null,null,edge.flow)));
          if(edge.kind==='tree')row.append(btn('장착 위치 변경',()=>placement(byId.get(to),false,undefined,()=>refreshPlacement(to))));
        }
        section.append(row);
      }
      info.append(section);
    }
    const usedBy=(drafts||[]).filter(d=>d.source_equipment_id===a.id&&d.measurements.length);
    if(usedBy.length){
      const usage=h('details',{open:true},h('summary',{},'이 장치에서 읽는 값 '+usedBy.reduce((n,d)=>n+d.measurements.length,0)+'개'));
      for(const d of usedBy){
        const owner=byId.get(d.equipment_id);
        if(!owner)continue;
        usage.append(btn(path(owner)+' · '+d.measurements.length+'개',()=>selectGraph(owner.id,{center:true,value:d.id+':0'})));
      }
      info.append(usage);
    }
    const attachedFlows=(db.flows||[]).filter(f=>f.from===a.id||f.to===a.id);
    if(attachedFlows.length){
      const flowList=h('details',null,h('summary',{},'생산 흐름 '+attachedFlows.length+'건'));
      for(const f of attachedFlows)flowList.append(btn(byId.get(f.from).name+' → '+byId.get(f.to).name+
        (f.condition?' · '+f.condition:''),()=>flowPanel(null,null,f)));
      info.append(flowList);
    }
    const detail=PC.factoryLink('설비 상세',assetHash(a.id)+'&fromBoard=1');
    detail.onclick=()=>state.y=scrollY;
    const values=records(a.id).flatMap(d=>d.measurements.map((v,i)=>({d,v,i})));
    const chosen=values.find(x=>x.d.id+':'+x.i===activeValue)||values[0];
    if(!drafts)info.append(el('p',error||'측정값 확인 중…'));
    else if(!chosen)info.append(el('p',(children.get(a.id)||[]).length?'하위 설비를 선택하면 해당 설비의 측정값을 볼 수 있습니다.':'이 설비에 등록한 측정값이 없습니다.'));
    if(chosen){
      const {d,v,i}=chosen, source=byId.get(d.source_equipment_id);
      const choices=h('div',{class:'board-values'});
      for(const x of values){
        const control=btn(PC.measureName(x.v),()=>{
          state.value=activeValue=x.d.id+':'+x.i;describe();info.querySelector('[aria-pressed=true]')?.focus();
        });
        control.setAttribute('aria-pressed',String(x===chosen));choices.append(control);
      }
      info.append(el('h3','측정값 '+values.length+'개'),choices,
        h('div',{class:'board-route'},el('strong',PC.measureName(v)),el('small','↓ 읽는 장치'),
          el('strong',source?path(source):'미지정')),
        el('p',!source?'장치를 지정하세요.':d.config_matches?'설정 적용됨 · 현장 확인 별도':v.address_ready?'설정 검토 필요':'주소·자료형 확인 필요'));
      highlight(source?.id);
      const edit=h('details',null,h('summary',null,'연결 편집'));
      const value=h('div',{class:'drag-value',draggable:true},PC.measureName(v));
      value.ondragstart=e=>e.dataTransfer.setData('application/x-studio-value',d.id+':'+i);
      const targets=h('div',{class:'board-targets'});
      const find=input('','장치 이름 · 형번 검색');find.setAttribute('aria-label','읽을 장치 검색');
      function showTargets(){
        const term=find.value.trim().toLowerCase();
        const list=db.assets.filter(b=>b.assetKind!=='Type').filter(b=>term?(path(b)+' '+identify(b)+' '+b.fields.model).toLowerCase().includes(term):/PLC|CPU|I\/O|통신 모듈/i.test(b.kind)||b.id===source?.id);
        targets.replaceChildren();
        for(const b of list){
          const target=btn(path(b)+(source?.id===b.id?' · 현재 장치':''),()=>changeReader(chosen,b));
          target.disabled=b.id===source?.id;
          target.ondragover=e=>{if(!target.disabled){e.preventDefault();target.classList.add('drop-ready');}};
          target.ondragleave=()=>target.classList.remove('drop-ready');
          target.ondrop=e=>{e.preventDefault();target.classList.remove('drop-ready');
            if(!target.disabled&&e.dataTransfer.getData('application/x-studio-value')===d.id+':'+i)changeReader(chosen,b);};
          targets.append(target);
        }
        if(!list.length)targets.append(el('p','장치 이름으로 공장 전체에서 찾아보세요.'));
      }
      find.oninput=showTargets;showTargets();
      const mapTarget=btn('공정판에서 장치 선택',()=>selectReader(chosen));
      edit.append(mapTarget,el('p','값을 아래 장치로 끌거나 장치 이름을 누르세요.'),value,find,targets);
      info.append(edit);
    }
    const open=btn(chosen?'읽기 설정':drafts?'첫 값 추가':'데이터 연결',async()=>{
      state.y=scrollY;open.disabled=true;
      try{
        if(chosen)location.hash=PC.assetLink(chosen.d.id,factoryId)+'&fromBoard=1&value='+encodeURIComponent(chosen.v.name);
        else await PC.openFactoryConnection(factoryId,a.id,'&fromBoard=1');
      }catch(e){PC.toast(e.message,'bad');}finally{open.disabled=false;}
    },'primary');
    const mountedSensor=window.isBoardMountedSensor(a,byId.get(a.parent));
    const parent=byId.get(a.parent);
    const confirmation=componentConfirmationAction(a);
    if(parent&&!window.isProcessLine(parent))info.append(el('p','장착 · '+path(parent)+(a.slot?' · '+a.slot:''),'muted'));
    const line=window.isProcessLine(a);
    const actions=(title,...items)=>h('section',{class:'pb-action-group'},el('h3',title),h('div',{},items));
    info.append(
      actions('자산 확인·인계',detail,btn(line?'라인 전체 AASX 내보내기':'AASX 내보내기',()=>exportPanel(a))),
      actions('구성·배치',btn(line?'라인에 설비 추가':'구성품 추가',()=>addOnBoard(a,null)),
        confirmation?btn(...confirmation):null,
        mountedSensor?btn(sensorDisplayAction(a),()=>toggleSensorDisplay(a)):null,
        btn('상위 설비 변경',()=>placement(a,false,undefined,()=>refreshPlacement(a.id))),
        btn('공정판에서 상위 선택',()=>selectParent(a))),
      actions('측정값·공정 연결',open,btn('다음 공정 연결',()=>startFlow(a.id))));
  }
  function draw(){
    const term=query.trim().toLowerCase(), visible=new Set();
    const hits=[];
    if(term)for(const a of db.assets){
      if(![a.name,a.kind,a.fields.model,a.fields.serial,a.id].join(' ').toLowerCase().includes(term))continue;
      hits.push(a);let current=a;
      while(current&&!visible.has(current.id)){visible.add(current.id);current=byId.get(current.parent);}
    }
    const shown=a=>!term||visible.has(a.id);
    results.replaceChildren();
    if(term&&hits.length)for(const a of hits.slice(0,50))results.append(btn(path(a),()=>selectGraph(a.id,{center:true})));
    results.hidden=!term||!hits.length;
    scope.value=term?'':state.root;
    state.rootName=byId.get(state.root)?.name||'';
    status.textContent=error||(term?'공장 전체 검색 · '+hits.length+'개 일치':
      (!drafts?'측정값 연결을 불러오는 중…':''));
    status.classList.toggle('pb-loading',!error&&!term&&!drafts);
    layout.classList.toggle('pb-graph',state.mode!=='list');
    sizeInspector();
    if(error)status.append(' ',btn('다시 불러오기',load));
    if(state.mode!=='list'){
      const center=state.center;
      const options={assets:db.assets,flows:db.flows||[],links:db.links||[],drafts,state,
        matches:term?visible:null,factory:factoryId,center,fit:state.fit,path,
        select:selectGraph,edgeSelect,contextItems,collapse(a,closed){
          if(closed){state.expanded.delete(a.id);state.collapsedSlots.add(a.id);}
          else{state.expanded.add(a.id);state.collapsedSlots.delete(a.id);}
          savePreferences();draw();graph?.focus(a.id);
        }};
      layout.classList.toggle('pb-split-layout',state.mode==='split');
      graph=state.mode==='split' ? splitBoard(groups,options) :
        window.ProcessBoardGraph(groups,{...options,mode:state.mode});
      state.center=null;state.fit=false;
      markLinking();describe();return;
    }
    graph=null;layout.classList.remove('pb-split-layout');
    selectedButton=null;
    function node(a,major=false){
      const box=h('div',{class:'board-node'+(major?' branch-root':'')});
      const select=btn('',()=>{
        if(linking){selectGraph(a.id);return;}
        state.id=a.id;state.value=activeValue=null;
        selectedButton?.setAttribute('aria-pressed','false');selectedButton=select;
        select.setAttribute('aria-pressed','true');describe();
        if(matchMedia('(max-width:760px)').matches)info.scrollIntoView({block:'start'});
      });
      const n=records(a.id).reduce((sum,d)=>sum+d.tags,0);
      const dup=(children.get(a.parent||'')||[]).some(b=>b.id!==a.id&&b.name===a.name);
      select.append(el('strong',a.name),el('small',a.kind+(dup?' · '+a.id.slice(-6):'')+(n?' · 측정값 '+n+'개':'')));
      select.dataset.equipment=a.id;
      select.setAttribute('aria-pressed',String(a.id===state.id));
      if(a.id===state.id)selectedButton=select;
      box.append(select);
      const items=(children.get(a.id)||[]).filter(shown);
      const sensor=b=>/센서|sensor/i.test(b.kind);
      for(const [label,subset] of [[major?'설비':'구성품',items.filter(b=>!sensor(b))],['센서',items.filter(sensor)]]){
        if(!subset.length)continue;
        const key=a.id+label, fold=h('details',null,h('summary',null,label+' '+subset.length+'개'),
          h('div',{class:major?'board-grid':'board-children'},subset.map(b=>node(b))));
        state.folds??=new Map();
        fold.open=!!term||(state.folds.get(key)??(major&&label==='설비'));
        fold.ontoggle=()=>{if(!term&&fold.isConnected)state.folds.set(key,fold.open);};
        box.append(fold);
      }
      return box;
    }
    scope.value=term?'':state.root;
    state.rootName=byId.get(state.root)?.name||'';
    const list=roots.filter(a=>term?shown(a):!state.root||state.root===a.id);
    groups.replaceChildren();
    for(const a of list.filter(window.isProcessLine))groups.append(node(a,true));
    const other=list.filter(a=>!window.isProcessLine(a));
    if(other.length)groups.append(el('h3','독립 설비와 자산'),h('div',{class:'board-grid'},other.map(a=>node(a))));
    if(!list.length)groups.append(el('p',term?'검색 결과가 없습니다.':'설비를 등록하거나 AASX를 가져오세요.'));
    markLinking();describe();
  }
  scope.onchange=()=>{
    stopFlow();selectedEdge=null;state.root=scope.value;state.id='';state.query=query=q.value='';state.y=0;
    if(new URLSearchParams(location.hash.split('?')[1]).has('focus'))
      history.replaceState(history.state,'',inFactory('#/studio?board=1'));
    savePreferences();draw();
  };
  viewMode.onchange=()=>{selectedEdge=null;state.mode=viewMode.value;savePreferences();draw();};
  q.oninput=()=>{
    if(!query){state.beforeSearch=state.id;state.beforeSearchRoot=state.root;}
    selectedEdge=null;state.query=query=q.value;
    if(!linking){
      state.id=query?'':state.beforeSearch;
      if(!query)state.root=state.beforeSearchRoot||'';
    }
    state.y=0;draw();
  };
  async function load(){
    try{drafts=(await PC.api('GET',inFactory('/api/platform/processes'))).processes.flatMap(p=>p.assets);error='';selectedEdge=null;}
    catch(e){drafts=null;error='연결 조회 실패 · '+e.message;}
    if(info.isConnected)draw();
  }
  $('add').onclick=()=>addOnBoard(null,null);
  window.addEventListener('resize',()=>graph?.resize(),{signal:boardEvents.signal});
  draw();load().then(()=>{if(state.y&&groups.isConnected)scrollTo(0,state.y);});
  if(addFromDetail&&params.get('focus')===state.id){
    history.replaceState(history.state,'',boardPath(entryAsset.id));
    addOnBoard(entryAsset,null,true);
  }
}
function splitBoard(host,options){
  const {h}=PC;
  const panes=[['flow','공정 흐름'],['measure','통신·측정값']].map(([mode,label])=>({
    mode,label,graphHost:h('div',{})
  }));
  const state=options.state;
  const tabs=h('div',{class:'pb-split-tabs','aria-label':'표시할 공정판'});
  const grid=h('div',{class:'pb-split'});
  host.replaceChildren(tabs,grid);
  const activePane=()=>panes.find(p=>p.mode===state.splitMode);
  for(const pane of panes){
    pane.section=h('section',{class:'pb-split-pane','aria-label':pane.label},h('h2',{},pane.label),pane.graphHost);
    grid.append(pane.section);
    pane.graph=window.ProcessBoardGraph(pane.graphHost,{...options,mode:pane.mode,
      select(id){activate(pane.mode);options.select(id);},
      edgeSelect(edge){activate(pane.mode);options.edgeSelect(edge);},
      contextItems(context){activate(pane.mode);return options.contextItems(context);}});
    pane.control=btn(pane.label,()=>activate(pane.mode));
    tabs.append(pane.control);
  }
  function activate(mode){
    state.splitMode=mode;
    host.parentElement.classList.toggle('inspect-left',mode==='measure');
    for(const pane of panes){
      pane.section.classList.toggle('pb-split-active',pane.mode===mode);
      pane.control.setAttribute('aria-pressed',String(pane.mode===mode));
      if(pane.mode===mode && grid.classList.contains('pb-split-ready'))pane.graph.resize();
    }
  }
  activate(state.splitMode||'flow');
  grid.classList.add('pb-split-ready');
  return {
    resize(){for(const pane of panes)pane.graph.resize();},
    contains(id){return panes.some(p=>p.graph.contains(id));},
    focus(id){activePane().graph.focus(id);},
    place(id,point){activePane().graph.place(id,point);},
    update(...args){for(const pane of panes)pane.graph.update(...args);}
  };
}
function list(view) {
  const panel=el('section',undefined,'panel'), filters=el('div',undefined,'filters'), rows=el('div');
  const q=input(query,'이름 · 형번 · 현장 위치 검색'), kind=pick([['','모든 종류'],...kinds],filter);
  const placed=pick([['','모든 위치'],['root','독립 · 미배치'],['mounted','장착됨'],['unknown','세부 위치 미확인']],placementFilter);
  const readiness=el('div',undefined,'readiness');
  const statuses=new Map(db.assets.map(a=>[a.id,reviewStatus(a)]));
  const options=[['','구성 보기'],['missing','정보 보완'],['basic','기본 정보 보완']];
  if(!factoryId) options.push(['decision','수집 대상 결정'],['signal','통신·신호 보완']);
  for(const [key,label] of options){
    const control=btn(label,()=>{readinessFilter=key;match();rememberList();});
    control.dataset.label=label;
    control.dataset.filter=key;readiness.append(control);
  }
  q.setAttribute('aria-label','자산 검색');kind.setAttribute('aria-label','종류 필터');placed.setAttribute('aria-label','배치 필터');
  function match(){
    query=q.value;filter=kind.value;placementFilter=placed.value;rows.replaceChildren();
    for(const control of readiness.children)control.setAttribute('aria-pressed',String(control.dataset.filter===readinessFilter));
    const scoped=db.assets.filter(a=>(!filter||a.kind===filter)&&
      (!placementFilter || (placementFilter==='root'?!a.parent:a.parent&&(placementFilter==='mounted'||!a.slot)))&&
      (identify(a)+' '+path(a)+' '+(a.fields.location||'')+' '+(a.fields.model||'')).toLowerCase().includes(query.toLowerCase()));
    for(const control of readiness.children){
      const count=scoped.filter(a=>reviewMatches(statuses.get(a.id),control.dataset.filter)).length;
      control.textContent=control.dataset.label+' '+count+'개';
    }
    const items=scoped.filter(a=>reviewMatches(statuses.get(a.id),readinessFilter));
    if(readinessFilter){
      if(query||filter||placementFilter)rows.append(btn('검색 조건 초기화',()=>{
        q.value='';kind.value='';placed.value='';match();q.focus();
      }));
      reviewList(rows,items,statuses);
      return;
    }
    const filtering=Boolean(query||filter||placementFilter);
    const visible=new Set(items.map(a=>a.id));
    for(const item of items){
      let parent=item.parent;
      while(parent&&!visible.has(parent)){visible.add(parent);parent=asset(parent).parent;}
    }
    const groups=new Map();
    for(const a of db.assets.filter(a=>visible.has(a.id))){
      if(!groups.has(a.parent))groups.set(a.parent,[]);
      groups.get(a.parent).push(a);
    }
    const sort=new Intl.Collator('ko',{numeric:true});
    for(const group of groups.values())group.sort((a,b)=>Number(!a.slot)-Number(!b.slot)||sort.compare(a.slot,b.slot)||sort.compare(a.name,b.name));
    const structure=el('ul',undefined,'asset-forest');
    function branch(a,container){
      const li=el('li'), row=el('div',undefined,'forest-row'), children=groups.get(a.id)||[];
      const nested=el('ul');
      if(children.length){
        nested.hidden=!filtering&&listFolded.has(a.id);
        const toggle=btn('',()=>{nested.hidden=!nested.hidden;if(nested.hidden)listFolded.add(a.id);else listFolded.delete(a.id);sync();},'disclosure');
        function sync(){toggle.textContent=nested.hidden?'▸':'▾';toggle.setAttribute('aria-expanded',String(!nested.hidden));toggle.setAttribute('aria-label',a.name+(nested.hidden?' 펼치기':' 접기'));}
        sync();row.append(toggle);
      }else row.append(el('span',undefined,'leaf'));
      const open=btn('',()=>show(a.id),'forest-asset');
      open.append(el('strong',a.name),el('small',[a.kind,a.slot?'장착 위치 '+a.slot:'',children.length?'하위 '+children.length+'개':''].filter(Boolean).join(' · ')));
      row.append(open);
      open.dataset.rowId=a.id;
      const status=statuses.get(a.id);
      const missing=status.basic.length+status.signal.length;
      if(missing)row.append(el('small','보완 '+missing+'개','row-summary'));
      li.append(row);container.append(li);
      if(children.length){li.append(nested);children.forEach(c=>branch(c,nested));}
    }
    (groups.get('')||[]).forEach(a=>branch(a,structure));
    if(!filtering && groups.size>1){
      const controls=el('div',undefined,'forest-controls');
      controls.append(btn('모두 접기',()=>{for(const id of groups.keys())if(id)listFolded.add(id);match();}),
                      btn('모두 펼치기',()=>{listFolded.clear();match();}));
      rows.append(controls);
    }
    if(filtering){rows.append(el('p','검색 결과 '+items.length+'개 · 상위 자산 함께 표시','muted'),btn('필터 초기화',()=>{q.value='';kind.value='';placed.value='';readinessFilter='';match();q.focus();}));}
    rows.append(structure);
    if(!items.length)rows.append(el('p',db.assets.length?'검색 결과가 없습니다.':'등록할 설비 종류를 선택하세요.','detailrow'));
  }
  q.oninput=match;kind.onchange=match;placed.onchange=match;filters.append(q,kind,placed);
  panel.append(readiness,filters,rows);match();
  if(!db.assets.length){const choices=el('div',undefined,'choices');machines.forEach(k=>choices.append(btn(k,()=>addPanel('',k))));panel.append(choices);}
  view.append(panel);
}
function reviewList(container,items,statuses){
  if(!items.length){
    container.append(el('p','현재 범위에 보완할 자산이 없습니다.','detailrow'));
    return;
  }
  const columns=['자산','소속 설비','기본 정보','통신·신호','다음 작업'];
  const table=el('table',undefined,'review-table'), head=table.createTHead().insertRow();
  for(const label of columns){
    const cell=el('th',label);
    cell.scope='col';
    head.append(cell);
  }
  const body=table.createTBody();
  const queue=items.map(a=>a.id);
  for(const a of items){
    const status=statuses.get(a.id);
    const row=body.insertRow();
    const title=el('th');
    title.scope='row';
    const open=btn(a.name,()=>show(a.id),'asset-link');
    open.dataset.rowId=a.id;
    title.append(open,el('small',a.kind));
    row.append(title);
    const added=row.insertCell();
    added.dataset.label=columns[1];
    added.textContent=a.parent?path(asset(a.parent)):'독립 자산';
    const basic=row.insertCell();
    basic.dataset.label=columns[2];
    basic.textContent=status.basic.length?status.basic.map(key=>labels[key]).join('·')+' 미입력':'제조사·형번 입력됨';
    const signal=row.insertCell();
    signal.dataset.label=columns[3];
    const signalStatus=status.signal.length?status.signal.map(key=>labels[key]).join('·')+' 미입력':'입력됨';
    signal.textContent=status.scope==='excluded'?'해당 없음':
      status.relevant?(status.scope?'':'대상 미정 · ')+signalStatus:'대상 미정';
    const key=readinessFilter;
    const missing=key==='basic'?status.basic:key==='signal'?status.signal:[...status.basic,...status.signal];
    const decide=key==='decision'||(!missing.length&&status.decision);
    const group=key==='basic'?'기본 정보':key==='signal'||decide?'통신·신호':'';
    const label=decide?'수집 대상 결정':missing.length===1?labels[missing[0]]+' 입력':missing.length+'개 항목 보완';
    const action=btn(label,()=>edit(a,group,queue),'review-action');
    action.dataset.rowId=a.id;
    action.dataset.reviewAction='';
    action.setAttribute('aria-label',a.name+' '+label);
    row.insertCell().append(action);
  }
  container.append(table);
}
const listFolded=new Set();
function deletePanel(a){
  const form=openPanel('자산 삭제');
  if(!db.capabilities?.includes('delete-asset')){
    form.append(el('p','현재 서버가 삭제 기능을 지원하지 않습니다. 편집기를 실행한 서버를 최신 코드로 다시 시작한 뒤 이 화면을 새로고침하세요.','error'),
      btn('닫기',()=>$('drawer').close()));
    return;
  }
  const children=db.assets.filter(x=>x.parent===a.id).length;
  const links=db.links.filter(l=>l.a===a.id||l.b===a.id).length;
  const flows=(db.flows||[]).filter(l=>l.from===a.id||l.to===a.id).length;
  form.append(el('strong',path(a)),el('p','이 자산과 변경 이력을 삭제합니다. 직속 구성품 '+children+'개는 독립 자산으로 보관하고 연결 '+links+'건과 생산 흐름 '+flows+'건을 해제합니다. 다른 자산이 쓰지 않는 이 자산의 원본 파일도 삭제됩니다.'),
    btn('취소',()=>$('drawer').close()));
  const confirmDelete=submit(form,'자산 삭제 확정',async()=>{
    try{db=await api({op:'delete',id:a.id,revision:db.revision});}
    catch(error){
      if(error.status!==409)throw error;
      const latest=await api();
      db=latest;
      const current=asset(a.id);
      if(!current){$('drawer').close();show();$('notice').textContent='다른 창에서 이미 삭제된 자산입니다.';return;}
      deletePanel(current);
      const message=el('p','목록이 변경되어 삭제 영향을 갱신했습니다. 다시 확인해 주세요.','error');
      message.setAttribute('role','alert');message.tabIndex=-1;form.prepend(message);message.focus();return;
    }
    $('drawer').close();show();$('notice').textContent=a.name+' 삭제 완료';
  });
  confirmDelete.className='danger saving';
}
function tree(container,a){
  const line=el('div',undefined,'branch'), children=db.assets.filter(c=>c.parent===a.id);
  if(children.length){const toggle=btn(collapsed.has(a.id)?'▸':'▾',()=>{if(collapsed.has(a.id))collapsed.delete(a.id);else collapsed.add(a.id);render();});toggle.setAttribute('aria-label',a.name+' 펼치기 또는 접기');toggle.setAttribute('aria-expanded',String(!collapsed.has(a.id)));line.append(toggle);}
  const b=btn(a.name+(a.slot?' · '+a.slot:''),()=>show(a.id),'select'+(selected===a.id?' current':''));line.append(b);container.append(line);
  if(children.length&&!collapsed.has(a.id)){const nest=el('div',undefined,'tree');children.forEach(c=>tree(nest,c));container.append(nest);}
}
function detail(view,a){
  let root=a;while(root.parent)root=asset(root.parent);
  const layout=el('div',undefined,'layout'), aside=el('aside'), outline=el('details');
  outline.open=!matchMedia('(max-width:700px)').matches;
  outline.append(el('summary','구성 트리'));tree(outline,root);aside.append(outline);
  const p=el('section',undefined,'panel'),bar=el('div',undefined,'bar');if(tab==='구성'){
    const add=PC.h('details',{class:'asset-add-options'},PC.h('summary',{},'구성품 추가'),
      PC.h('div',{},btn('여기서 등록',()=>{add.open=false;addPanel(a.id);}),
        PC.factoryLink('공정판에서 추가',boardPath(a.id,{addComponent:'1'}))));
    bar.append(el('h2','구성'),add);
  }
  
  const sections=el('nav',undefined,'tabs');
  sections.setAttribute('aria-label','자산 상세');
  for(const section of tabs){
    const link=assetLink(factoryId && section==='통신·신호'?'측정값·연결':section,a.id,section);
    if(section===tab)link.setAttribute('aria-current','page');
    sections.append(link);
  }
  p.append(sections);
  if(bar.childElementCount)p.append(bar);
  if(tab==='구성'){
    const children=db.assets.filter(c=>c.parent===a.id), links=db.links.filter(l=>l.a===a.id||l.b===a.id);
    const location=el('div',undefined,'section');location.append(el('h3','장착 위치'),el('p',a.parent?path(asset(a.parent))+' · '+(a.slot||'세부 위치 미확인'):'독립 · 미배치','detailrow'),btn('위치 변경',()=>placement(a)));
    if(a.parent)location.append(btn('교체',()=>placement(a,true)));p.append(location,el('h3','구성품 '+children.length+'개'));
    children.forEach(c=>p.append(btn(c.name+' · '+(c.slot||'세부 위치 미확인'),()=>show(c.id),'assetrow')));
    if(!children.length)p.append(el('p','등록된 하위 구성품이 없습니다.','detailrow'));
    p.append(el('h3','별도 연결 '+links.length+'개','detailrow'));
    for(const l of links){const other=asset(l.a===a.id?l.b:l.a), row=el('div',undefined,'bar');
      row.append(btn(l.kind+' · '+asset(l.a).name+' '+l.start+' → '+asset(l.b).name+' '+l.end+(l.review?' · 확인 필요':''),()=>show(other.id)),btn('연결 편집',()=>linkPanel(a,l)));p.append(row);}
  }else if(tab==='자료·프로그램'){
    maintenanceRows(p,a);
  }else if(tab==='이력'){
    maintenanceRows(p,a,true);
    const entries=db.history.filter(h=>h.asset===a.id).reverse();
    if(!entries.length)p.append(el('p','기록된 변경 이력이 없습니다.','detailrow'));
    entries.forEach(h=>p.append(el('p',new Date(h.time).toLocaleString('ko-KR')+' · '+h.message,'detailrow')));
  }else if(factoryId && tab==='통신·신호'){
    p.append(el('h2','측정값·연결'),btn('측정값 열기',async event=>{
      const button=event.currentTarget;
      button.disabled=true;
      try { await PC.openFactoryConnection(factoryId,a.id,location.hash.includes('fromBoard=1')?'&fromBoard=1':''); }
      catch(error) { if(active) $('notice').textContent=error.message; }
      finally { button.disabled=false; }
    },'primary'));
    const historical=signalKeys.filter(key=>a.fields[key]);
    if(historical.length){
      const notes=el('details');
      notes.append(el('summary','기존 통신 조사 기록'),
        ...historical.map(key=>el('p',labels[key]+' · '+a.fields[key],'detailrow')));
      p.append(notes);
    }
  }else{
    p.append(btn(tab+' 수정',()=>edit(a,tab),'primary'));
    if(tab==='통신·신호'){
      const status=reviewStatus(a);
      const scope=collectionOptions.find(([key])=>key===status.scope)[1];
      p.append(el('p','수집 대상 · '+scope+(status.relevant?' · 현장 검증은 수집 도구에서 확인':'') ,'detailrow'));
      if (status.scope !== 'excluded') p.append(btn('공정별 수집 준비',()=>collectionPanel(a),'primary'));
    }
    const keys=tab==='기본 정보'?Object.keys(labels).slice(0,6):Object.keys(labels).slice(6);
    if(tab==='기본 정보')keys.push(...(roleFields[a.kind]||[]));
    for(const key of keys)p.append(el('p',(labels[key]||roleLabels[key])+'　'+(a.fields[key]||'미입력'),'detailrow'));
    if(tab==='기본 정보'){
      p.append(el('small',a.id));
      for(const sha of a.sources)p.append(btn('가져온 원본 다운로드',async()=>{try{const data=await api(null,'workspace?source='+encodeURIComponent(sha));download(data.content,data.filename);}catch(e){$('notice').textContent=e.message;}}));
    }
  }
  layout.append(aside,p);view.append(layout);
}
function assetLink(text,id='',section='구성'){
  const link=el('a',text);
  link.href=location.pathname+location.search+assetHash(id,section);
  link.onclick=event=>{
    if(event.button!==0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)return;
    event.preventDefault();
    if(!id && route()[0] && history.state?.listOrigin){
      history.go(history.state.listOrigin-history.state.step-1);
    }else show(id,section);
  };
  return link;
}
function render(){
  const a=asset(selected),view=$('content'),crumb=$('breadcrumb');
  boardEvents?.abort();
  const top=root.querySelector('.top');
  top.querySelectorAll('.board-modes,.pb-toolbar').forEach(node=>node.remove());
  root.classList.remove('board-workspace','pb-wide');
  view.replaceChildren();
  crumb.replaceChildren();
  crumb.hidden=!a;
  $('title').textContent=a?a.name:'자산 대장';
  $('subtitle').textContent=(db.factory?.name||'공장 미지정')+' · '+(a?a.kind:'등록된 설비 '+db.assets.length+'개');
  $('add').hidden=Boolean(a);
  $('add').onclick=()=>addPanel();
  $('asset-actions').hidden=!a;
  $('asset-actions').open=false;
  $('show-on-board').onclick=()=>{location.hash=boardPath(a.id);};
  $('show-on-measure').onclick=()=>{location.hash=boardPath(a.id,{view:'measure'});};
  $('move-asset').onclick=()=>{$('asset-actions').open=false;placement(a);};
  $('export').hidden=!a;
  $('export').onclick=()=>exportPanel(a);
  $('assign').hidden=!a||Boolean(factoryId);
  $('assign').onclick=()=>assignPanel(a);
  $('delete').onclick=()=>deletePanel(a);
  $('import').hidden=Boolean(a);
  if(a){
    const parents=[];
    for(let parent=asset(a.parent);parent;parent=asset(parent.parent))parents.unshift(parent);
    crumb.append(assetLink('자산 목록'));
    for(const parent of parents)crumb.append(assetLink(parent.name,parent.id));
    detail(view,a);
   } else if(factoryId||new URLSearchParams(location.hash.split('?')[1]).has('board')){
    const board=new URLSearchParams(location.hash.split('?')[1]).has('board');
    let state=PC.boardStates.get(factoryId);
    if(!state)PC.boardStates.set(factoryId,state={query:''});
    if(!history.state?.list) query=state.query;
    const modes=el('nav',undefined,'board-modes');modes.setAttribute('aria-label','자산 보기');
    for(const [mode,label] of [[false,'목록'],[true,'공정판']]){
      const link=PC.factoryLink(label,inFactory('#/studio'+(mode?'?board=1':'')));
      link.prepend(PC.icon(mode?'board':'list',16));
      if(mode===board)link.setAttribute('aria-current','page');
      link.onclick=()=>{state.query=query;};
      modes.append(link);
    }
    top.prepend(modes);
    $('subtitle').textContent='등록 설비 '+db.assets.length+'개';
    root.classList.toggle('board-workspace',board);
    if(board){$('title').textContent='공정판';processBoard(view,state);}else list(view);
  } else list(view);
}
async function assignPanel(a) {
  const form=openPanel('공장 소속 지정');
  form.append(el('p','공장 목록을 불러오는 중…'));
  try {
    const directory=await api(null,'factories?assign='+encodeURIComponent(a.id));
    if(!active||!$('drawer').open) return;
    if(!directory.factories.length){
      form.replaceChildren(el('p','먼저 공장을 등록하세요.'), PC.factoryLink('공장 선택', '#/factories'));
      return;
    }
    const choice=pick([['','공장을 선택하세요'],...directory.factories.map(item=>[item.id,item.company+' / '+item.name])]);
    const members=el('ul');
    members.append(...directory.members.map(item=>el('li',item.name+' · '+item.kind)));
    form.replaceChildren(field('대상 공장',choice),
      el('p','다음 설비 '+directory.members.length+'개가 선택한 공장으로 이동합니다.','muted'), members);
    submit(form,'공장 지정',async()=>{
      const result=await api({op:'assign-factory',id:a.id,target_factory:choice.value,revision:directory.revision},'factories');
      if(active){$('drawer').close(); location.hash=PC.factoryPath('#/studio?equipment='+encodeURIComponent(result.focus),choice.value);}
    });
  } catch(error){ if(active)form.replaceChildren(el('p',error.message,'error')); }
}
$('close').onclick=()=>$('drawer').close();
$('import').onclick=()=>$('file').click();
$('file').onchange=e=>{if(e.target.files[0])importPanel(e.target.files[0]);e.target.value='';};
async function init(){
  try {
    db=await api();
    if(!active)return;
    const [id]=route();
    if(id && !asset(id) && !factoryId){
      const owner=await api(null,'factories?equipment='+encodeURIComponent(id));
      if(!active)return;
      if(owner.factory_id){
        location.replace(PC.factoryPath(location.hash,owner.factory_id));
        return;
      }
    }
    if(id && !asset(id))$('notice').textContent='이 공장에서 설비를 찾을 수 없습니다. 선택한 공장을 확인하세요.';
    const action=new URLSearchParams(location.hash.split('?')[1]).get('action');
    if(action)history.replaceState(null,'',assetHash(''));
    restoreRoute();
    if(asset(id)&&new URLSearchParams(location.hash.split('?')[1]).has('export')){
      exportPanel(asset(id));
      $('drawer').addEventListener('close',()=>{if(active && PC.exportOrigin===location.hash){PC.exportOrigin='';history.back();}},{once:true});
    }
    if(action==='add')addPanel();
    if(action==='import'){
      const form=openPanel('기존 AASX 가져오기');
      form.append(el('p','등록 위치 · '+(db.factory?.name||'공장 미지정')),
        btn('AASX 파일 선택',()=>$('file').click(),'primary'));
    }
  }
  catch(e) { if(active) { $('notice').textContent=e.message; $('content').replaceChildren(btn('다시 불러오기',init)); } }
}
init();
return () => { active = false; boardEvents?.abort(); };
};

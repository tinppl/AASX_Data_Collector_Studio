'use strict';

window.isProcessLine = asset => /(?:라인|line)$/i.test(asset.kind);
const isSensorRole = asset => /(?:센서|\bsensor)$/i.test(asset.kind.trim());
const isModuleRole = asset => /(?:모듈|\bmodule|^CPU|^I\/O|^전원)$/i.test(asset.kind.trim());

function isMountedOnEquipment(asset, parent) {
  return Boolean(parent && asset.parent === parent.id && !window.isProcessLine(parent));
}

window.isBoardMountedSensor = (asset,parent) => isMountedOnEquipment(asset,parent) && isSensorRole(asset);
window.isBoardComponent = (asset,parent) => isMountedOnEquipment(asset,parent) &&
  !window.isProcessLine(asset) &&
  (isModuleRole(asset) || isSensorRole(asset) || asset.confirmed_component_of===parent.id);

function isCompactComponent(asset, parent, separateSensors) {
  return window.isBoardComponent(asset,parent) &&
    !(isSensorRole(asset) && separateSensors.has(asset.id));
}

function bundleBoardConnections(edges, cardOf) {
  const pairs = new Map();
  for (const edge of edges) {
    if (edge.kind==='tree') continue;
    const pair = [cardOf(edge.from),cardOf(edge.to)].sort();
    if (pair[0]===pair[1]) continue;
    const key = JSON.stringify(pair);
    if (!pairs.has(key)) pairs.set(key,[]);
    pairs.get(key).push(edge);
  }
  const bundled = new Map();
  for (const members of pairs.values()) {
    if (members.length<2) continue;
    const first=members[0];
    const keys=[cardOf(first.from),cardOf(first.to)];
    const ends=keys.map(key=>{
      const endpoints=new Set(members.map(edge=>cardOf(edge.from)===key?edge.from:edge.to));
      return endpoints.size===1?[...endpoints][0]:key;
    });
    const edge={kind:'bundle',from:ends[0],to:ends[1],label:'연결 '+members.length+'건',members};
    members.forEach((item,index)=>bundled.set(item,index===0?edge:null));
  }
  return edges.flatMap(edge=>bundled.has(edge)?bundled.get(edge)||[]:edge);
}

window.ProcessBoardGraph = function (host, options) {
  const {h} = PC;
  const {assets, flows, links, drafts, state, mode, matches, path, select, edgeSelect, collapse} = options;
  const width = 216, height = 72, stepX = mode === 'flow' ? 280 : 246, margin = 40;
  const isSmall = a => /(?:CPU|I\/O|센서|sensor|모듈|module|^전원$)/i.test(a.kind);
  const inParentCard = (asset,parent) => isCompactComponent(asset,parent,state.separateSensors);
  const byId = new Map(assets.map(a => [a.id, a]));
  const children = new Map();
  for (const a of assets) {
    const parent = byId.has(a.parent) ? a.parent : '';
    if (!children.has(parent)) children.set(parent, []);
    children.get(parent).push(a);
  }
  for (const items of children.values()) {
    items.sort((a,b) => (a.slot || '\uffff').localeCompare(b.slot || '\uffff', 'ko', {numeric:true}) ||
      a.name.localeCompare(b.name, 'ko'));
  }
  const roots = children.get('') || [];
  const rootOf = new Map();
  for (const a of assets) {
    let root = a;
    while (byId.has(root.parent)) root = byId.get(root.parent);
    rootOf.set(a.id, root.id);
  }
  const key = 'plc-board:3:' + JSON.stringify([options.factory, state.root, mode]);
  let saved = state.layouts.get(key);
  if (!saved) {
    try { saved = JSON.parse(localStorage.getItem(key)); } catch {}
    saved = {positions:saved?.positions || {}, camera:saved?.camera || null, undo:[]};
    state.layouts.set(key, saved);
  }
  let storageWarning = false;
  const announce = h('span', {role:'status', class:'pb-announcement'});
  function save() {
    try { localStorage.setItem(key, JSON.stringify({positions:saved.positions,camera:saved.camera})); }
    catch {
      if (!storageWarning) announce.textContent = '배치는 현재 탭에서 유지됩니다.';
      storageWarning = true;
    }
  }

  const visible = new Set(), compactIn = new Map(), compactChildren = new Map();
  const groups = [];
  function reveal(a, group, host=a.id, exposed=true) {
    if (a.id===host) group.items.push(a);
    if (exposed) visible.add(a.id);
    if (a.id !== host && exposed) compactIn.set(a.id, host);
    const shown = [];
    const direct=children.get(a.id)||[];
    const expanded=exposed && Boolean(matches || state.expanded.has(a.id) ||
      (!state.collapsedSlots.has(a.id) && direct.some(child=>child.slot && inParentCard(child,a))));
    for (const child of direct) {
      if(matches&&!matches.has(child.id)) continue;
      if(inParentCard(child,a)){
        if(expanded)shown.push(child);
        reveal(child,group,host,expanded);
      }else{
        reveal(child,group);
      }
    }
    compactChildren.set(a.id, shown);
  }
  const independent = {root:null,items:[], title:'독립 설비'};
  for (const root of roots.filter(a => matches ? matches.has(a.id) : !state.root || a.id === state.root)) {
    if (window.isProcessLine(root)) {
      visible.add(root.id);
      const items = (children.get(root.id) || []).filter(a=>!matches||matches.has(a.id));
      const group={root,items:[]};
      for (const a of items) reveal(a,group);
      groups.push(group);
    } else {
      reveal(root,independent);
    }
  }
  if (independent.items.length) groups.push(independent);

  function anchor(id) {
    let a = byId.get(id);
    while (a && !visible.has(a.id)) a = byId.get(a.parent);
    return a?.id;
  }
  const external = new Set();
  function endpoint(id) {
    const item=byId.get(id);
    if (!item) return null;
    const inside = anchor(id);
    const parent=byId.get(item.parent);
    if(inside && (!matches || visible.has(id) || inParentCard(item,parent)))return inside;
    external.add(id);
    return id;
  }
  let edges = [];
  const valuesByNode = new Map(), unassigned = new Map();
  const mappings = new Map(), hiddenFlows = new Map(), ownReads = new Map();
  if (mode === 'overview' || mode === 'flow') {
    for (const flow of flows) {
      if (!anchor(flow.from) && !anchor(flow.to)) continue;
      const from = endpoint(flow.from), to = endpoint(flow.to);
      if (!from || !to) continue;
      if (from === to) {
        hiddenFlows.set(from, (hiddenFlows.get(from) || 0) + 1);
        continue;
      }
      edges.push({kind:'flow', from, to, label:flow.condition || '생산 흐름', flow});
    }
  }
  if (['overview','structure'].includes(mode)) {
    for(const child of assets){
      const parent=byId.get(child.parent);
      if(!parent || !visible.has(child.id) ||
        window.isProcessLine(parent) || compactIn.has(child.id)) continue;
      const from=anchor(parent.id);
      if(from)edges.push({kind:'tree',from,to:child.id,parentId:parent.id,label:'장착'});
    }
  }
  if (['overview','measure'].includes(mode)) {
    for(const link of links){
      if(!anchor(link.a) && !anchor(link.b)) continue;
      const from=endpoint(link.a), to=endpoint(link.b);
      if(from && to)edges.push({kind:'link',from,to,label:link.kind,link});
    }
  }
  for (const d of drafts || []) {
    const from = anchor(d.equipment_id);
    if (!from) continue;
    const values = d.measurements.map((v,i) => ({d,v,i}));
    valuesByNode.set(from,(valuesByNode.get(from) || 0) + values.length);
    if (!byId.has(d.source_equipment_id)) {
      unassigned.set(from,(unassigned.get(from) || 0) + values.length);
      continue;
    }
    if (!values.length || !['overview','measure'].includes(mode)) continue;
    const to = endpoint(d.source_equipment_id);
    if (from === to) {
      ownReads.set(from,(ownReads.get(from)||0)+values.length);
      continue;
    }
    const pair = JSON.stringify([from,to]);
    if (!mappings.has(pair)) mappings.set(pair,{kind:'read',from,to,values:[]});
    mappings.get(pair).values.push(...values);
  }
  for (const edge of mappings.values()) {
    edges.push({...edge, label:edge.values.length + '개'});
  }
  // Layout still uses the individual production flows, even when their lines are bundled.
  const flowEdges = edges.filter(edge => edge.kind === 'flow');
  const cardOf = id => compactIn.get(id)||id;
  edges = bundleBoardConnections(edges,cardOf);
  function actualEnds(edge) {
    if(edge.link)return [[edge.link.a,edge.link.start],[edge.link.b,edge.link.end]];
    if(edge.flow)return [[edge.flow.from],[edge.flow.to]];
    if(edge.kind==='tree')return [[edge.parentId],[edge.to]];
    if(edge.kind==='read')return edge.values.flatMap(({d})=>[[d.equipment_id],[d.source_equipment_id]]);
    return [[edge.from],[edge.to]];
  }
  const foldedByCard=new Map(), foldedByEdge=new Map();
  for(const edge of edges){
    if(edge.kind==='tree')continue;
    for(const [id,port] of (edge.members||[edge]).flatMap(actualEnds)){
      const owner=anchor(id);
      if(!owner||owner===id||visible.has(id)||external.has(id))continue;
      const label=[byId.get(id).name,port].filter(Boolean).join(' · ');
      const card=cardOf(owner);
      if(!foldedByCard.has(card))foldedByCard.set(card,new Set());
      if(!foldedByEdge.has(edge))foldedByEdge.set(edge,new Set());
      foldedByCard.get(card).add(label);
      foldedByEdge.get(edge).add(label);
    }
  }
  const edgeText = edge => [edge.label,...(foldedByEdge.get(edge)||[])].join(' · ');
  if (external.size) groups.push({root:null, title:'다른 범위의 장치', items:[...external].map(id => byId.get(id))});

  const layers = new Map();
  const incoming = new Map(), next = new Map();
  for (const edge of flowEdges) {
    incoming.set(edge.to, (incoming.get(edge.to) || 0) + 1);
    if (!next.has(edge.from)) next.set(edge.from, []);
    next.get(edge.from).push(edge.to);
  }
  const ready = [...next.keys()].filter(id => !incoming.has(id));
  for (let i=0; i<ready.length; i++) {
    for (const to of next.get(ready[i]) || []) {
      layers.set(to, Math.max(layers.get(to) || 0, (layers.get(ready[i]) || 0) + 1));
      incoming.set(to, incoming.get(to) - 1);
      if (incoming.get(to) === 0) ready.push(to);
    }
  }
  // Seed any cyclic component in asset order and keep its return edge visible.
  if (mode === 'flow' || mode === 'overview') {
    const seen = new Set(ready);
    for (const a of assets) {
      if (seen.has(a.id) || !next.has(a.id)) continue;
      const queue = [a.id];
      seen.add(a.id);
      for (let i=0; i<queue.length; i++) {
        for (const to of next.get(queue[i]) || []) {
          if (seen.has(to)) continue;
          layers.set(to,(layers.get(queue[i]) || 0) + 1);
          seen.add(to); queue.push(to);
        }
      }
    }
  }
  const positions = new Map(), defaults = new Map(), added = new Set();
  // Only seed new cards. Reordering a flow must not reorder the existing layout.
  const cardGroups = new Map();
  for(const group of groups){
    for(const a of group.items)cardGroups.set(a.id,group.root?.id || group.title);
  }
  const layerOf = id => layers.get(id) ?? (next.has(id) ? 0 : assets.length);
  const firstLayer = group => Math.min(assets.length, ...group.items.map(item=>layerOf(item.id)));
  if(mode==='flow')groups.sort((a,b)=>firstLayer(a)-firstLayer(b));
  const fullFlow = mode==='flow' && !state.root;
  const groupsPerRow = fullFlow && groups.length>=3 && innerWidth>=1000 ? 2 : 1;
  let groupX=margin, groupY=margin+30, nextRow=groupY;
  for (const [index,group] of groups.entries()) {
    if (group.root) initializePosition(group.root.id,{x:groupX,y:groupY});
    const columns = fullFlow && group.items.length>=7 ? 4 : 3;
    const items = mode==='flow' ? [...group.items].sort((a,b)=>layerOf(a.id)-layerOf(b.id)) : group.items;
    let row=groupY, rowHeight=height;
    for (const [i,a] of items.entries()) {
      initializePosition(a.id,{x:groupX+(i%columns)*stepX,y:row});
      rowHeight=Math.max(rowHeight,estimatedHeight(a));
      if (i%columns===columns-1) {row+=rowHeight+34;rowHeight=height;}
    }
    if (!items.length || items.length%columns) row+=rowHeight+34;
    nextRow=Math.max(nextRow,row+64);
    if(index%groupsPerRow===groupsPerRow-1){groupX=margin;groupY=nextRow;}
    else groupX+=Math.max(0,Math.min(columns,items.length)-1)*stepX+width+64;
  }
  function initializePosition(id,base) {
    defaults.set(id,base);
    const changedGroup=saved.groups?.has(id)&&saved.groups.get(id)!==cardGroups.get(id);
    if (!matches && cardGroups.has(id) && saved.groups && (!saved.groups.has(id)||changedGroup)) added.add(id);
    const existing=!changedGroup && Object.hasOwn(saved.positions,id)?saved.positions[id]:null;
    positions.set(id,existing && Number.isFinite(existing.x) && Number.isFinite(existing.y)?existing:base);
  }
  function estimatedHeight(a) {
    const nested=compactChildren.get(a.id)||[];
    const extra=item=>(children.get(item.id)?.length?32:0)+(compactChildren.get(item.id)||[]).reduce((n,b)=>n+32+extra(b),0);
    return (isSmall(a)?44:height)+(children.get(a.id)?.length?32:0)+nested.reduce((n,b)=>n+32+extra(b),0);
  }
  const viewport = h('div',{class:'pb-viewport', tabindex:0, 'aria-label':'공정판 캔버스'});
  const plane = h('div',{class:'pb-plane'});
  const bands = h('div',{class:'pb-bands'});
  const svg = document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('class','pb-lines');
  svg.setAttribute('aria-hidden','true');
  const labels = h('div',{class:'pb-labels'});
  const cards = h('div',{class:'pb-cards'});
  plane.append(bands,svg,labels,cards);
  viewport.append(plane);
  const btn = (name, action, attrs={}) => h('button',{type:'button',onclick:action,...attrs},name);
  const zoomLabel = h('output',{},'100%');
  const mini = h('button',{type:'button',class:'pb-mini',hidden:true,'aria-label':'미니맵 · 전체 맞춤',onclick:()=>fit()});
  let selectedId=state.id;
  const showEdge=edge=>edge.kind!=='tree'||[edge.from,edge.parentId,edge.to].includes(selectedId);
  const connectionCount=h('summary');
  const connectionButtons=edges.map(edge=>btn(byId.get(edge.from).name+' · '+edgeText(edge)+' · '+byId.get(edge.to).name,
    ()=>{connections.open=false;edgeSelect(edge);}));
  const connections = h('details',{class:'pb-links'},connectionCount,h('div',{},connectionButtons));
  // Filtered views have a temporary camera. Clearing search restores the full board.
  if(!matches || saved.search?.query!==state.query) saved.search=null;
  const restored = matches ? saved.search?.camera : saved.camera;
  const frameKey=()=>[innerWidth,state.mode==='split'].join('/');
  const resized=restored?.frame && restored.frame!==frameKey();
  const validCamera = restored && restored.scale>0 && ['x','y','scale'].every(k=>Number.isFinite(restored[k]));
  const camera = validCamera ? {...restored} : {x:0,y:0,scale:1};
  const help = h('details',{class:'pb-help'},h('summary',{'aria-label':'공정판 사용법',title:'공정판 사용법'},'?'),
    h('div',{},h('strong',{},'공정판 사용법'),
      h('p',{},'빈 공간을 끌면 화면이 이동합니다. Ctrl과 마우스 휠로 확대하거나 축소하세요.'),
      h('p',{},'카드와 라인은 끌거나 방향키로 옮깁니다. 우클릭 또는 ⋯로 작업을 선택하세요.'),
      h('p',{},'배치와 배율은 이 브라우저에 저장됩니다.')));
  const legend = h('div',{class:'pb-legend'},h('span',{class:'tree'},'그룹 · 소속'),
      ['flow','overview'].includes(mode)?h('span',{class:'flow'},'생산 흐름 →'):null,
      ['overview','structure'].includes(mode)?h('span',{class:'tree'},'선택한 설비의 장착'):null,
      ['overview','measure'].includes(mode)?h('span',{class:'link'},'등록된 별도 연결'):null,
      ['measure','overview'].includes(mode)?h('span',{class:'read'},'읽는 장치'):null);
  const layoutButtons=()=>[btn('정렬',reset,{class:'pb-reset'}),btn('배치 실행 취소',undo,{class:'pb-undo'})];
  help.lastElementChild.append(legend.cloneNode(true),...layoutButtons());
  const footer = h('div',{class:'pb-footer'},connections,legend,
    h('div',{class:'pb-actions'},btn('−',()=>zoom(0.85),{'aria-label':'축소'}),zoomLabel,
      btn('+',()=>zoom(1.18),{'aria-label':'확대'}),btn('전체 맞춤',()=>fit()),btn('선택 맞춤',()=>fit(state.id)),
      ...layoutButtons(),help));
  for (const popup of [help,connections]) {
    popup.ontoggle=()=>{if(popup.open)(popup===help?connections:help).open=false;};
    popup.onkeydown=e=>{
      if(e.key==='Escape'&&popup.open){
        e.preventDefault();popup.open=false;popup.firstElementChild.focus();
      }
    };
  }
  const stage = h('div',{class:'pb-stage'},viewport,mini);
  const menu = h('div',{class:'pb-menu',popover:'auto',role:'group','aria-label':'공정판 작업'});
  if (!groups.length) viewport.append(h('p',{class:'pb-empty'},matches?'검색 결과가 없습니다.':'빈 공간을 우클릭하거나 설비 등록을 눌러 시작하세요.'));
  host.replaceChildren(stage,footer,announce,menu);
  const nodes = new Map();
  function showMenu(event, context, trigger, pointFromPointer=false) {
    event.preventDefault();
    event.stopPropagation();
    const rect=viewport.getBoundingClientRect();
    const triggerRect=trigger?.getBoundingClientRect();
    const hasPointer=pointFromPointer && (event.clientX||event.clientY);
    const x=hasPointer?event.clientX:triggerRect?.left??rect.left+20;
    const y=hasPointer?event.clientY:triggerRect?.bottom??rect.top+25;
    const point=hasPointer?{x:(x-rect.left-camera.x)/camera.scale,y:(y-rect.top-camera.y)/camera.scale}:null;
    const actions=options.contextItems({...context,point});
    if (!actions.length) return;
    menu.replaceChildren(...actions.map(([label,action])=>btn(label,()=>{
      menu.hidePopover();
      action();
    })));
    menu.showPopover();
    menu.style.left=Math.max(6,Math.min(x,innerWidth-menu.offsetWidth-6))+'px';
    menu.style.top=Math.max(6,Math.min(y,innerHeight-menu.offsetHeight-6))+'px';
    menu.firstElementChild.focus({preventScroll:true});
  }
  function contextFor(control,context) {
    control.oncontextmenu=e=>showMenu(e,context,control,true);
    control.onkeydown=e=>{
      if(e.key==='ContextMenu'||(e.shiftKey&&e.key==='F10'))showMenu(e,context,control);
    };
  }
  function moreButton(a, context) {
    const trigger=btn('⋯',e=>showMenu(e,context,trigger),{class:'pb-more','aria-label':a.name+' 작업 메뉴'});
    contextFor(trigger,context);
    return trigger;
  }
  const edgeNodes = edges.map(edge => {
    const line = document.createElementNS(svg.namespaceURI,'path');
    line.setAttribute('class','pb-line '+edge.kind);
    const hit = document.createElementNS(svg.namespaceURI,'path');
    hit.setAttribute('class','pb-line-hit');
    hit.addEventListener('click',()=>edgeSelect(edge));
    const arrow = document.createElementNS(svg.namespaceURI,'path');
    arrow.setAttribute('class','pb-arrow');
    svg.append(line,arrow,hit);
    const title=byId.get(edge.from).name+' · '+edgeText(edge)+' · '+byId.get(edge.to).name;
    const label = btn(edgeText(edge),()=>edgeSelect(edge),{class:'pb-edge '+edge.kind,title,'aria-label':title});
    contextFor(hit,{edge});
    contextFor(label,{edge});
    labels.append(label);
    return {edge,line,arrow,label,hit};
  });
  function assetControl(a, kind, summary='') {
    const control=btn('',()=>select(a.id),{class:kind,'data-equipment':a.id,title:path(a),
      'aria-pressed':String(a.id===state.id)});
    if (kind==='pb-choose') {
      const parent=byId.get(a.parent);
      const mounted=parent&&!window.isProcessLine(parent)?'장착 · '+parent.name:'';
      const endpoints=[...(foldedByCard.get(a.id)||[])].join(', ');
      const details=[endpoints,summary].filter(Boolean).join(' · ') || a.fields?.model || a.fields?.location || '';
      control.append(h('small',{},mounted|| (external.has(a.id)?a.kind+' · '+byId.get(rootOf.get(a.id)).name:a.kind)),
        h('strong',{},a.name),h('small',{title:details},details));
    } else {
      control.append(h('strong',{},a.name));
      if(kind==='pb-component-label'){
        const location=a.slot ? '장착 위치 '+a.slot : '세부 위치 미기록';
        control.append(h('small',{},location+' · '+a.kind));
      }
    }
    contextFor(control,{asset:a});
    return control;
  }
  function componentPanel(a, card, depth=0) {
    const count=children.get(a.id)?.filter(child=>inParentCard(child,a)).length;
    if (!count || external.has(a.id)) return null;
    const nested=compactChildren.get(a.id)||[];
    const expanded=Boolean(nested.length);
    const toggle=btn((expanded?'▾ ':'▸ ')+'구성품 '+count+'개',()=>collapse(a,expanded),{
      class:'pb-expand','aria-expanded':String(expanded),'aria-label':a.name+' 구성품 '+(expanded?'접기':'펼치기')});
    const section=h('div',{class:'pb-components'},toggle);
    for (const b of nested) {
      const choose=assetControl(b,'pb-component-label');
      const row=h('div',{class:'pb-component'},choose,moreButton(b,{asset:b}));
      const item=h('div',{class:'pb-component-item'},row);
      item.style.setProperty('--pb-depth',String(Math.min(5,depth)));
      const childrenPanel=componentPanel(b,card,depth+1);
      if(childrenPanel)item.append(childrenPanel);
      section.append(item);
      nodes.set(b.id,{card,mark:row,choose});
    }
    return section;
  }
  for (const group of groups) {
    for (const a of group.items) {
      const card = h('div',{class:'pb-card'+(isSmall(a)?' compact':'')+(external.has(a.id)?' external':''),
        'data-asset-id':a.id});
      card.oncontextmenu=e=>showMenu(e,{asset:a},card,true);
      const values = valuesByNode.get(a.id) || 0, missing = unassigned.get(a.id) || 0;
      const summary = [drafts && values ? '값 '+values+'개' : '', missing ? '미지정 '+missing : '',
        ownReads.has(a.id) ? '내부 연결 '+ownReads.get(a.id) : '',
        hiddenFlows.has(a.id) ? '그룹 내부 흐름 '+hiddenFlows.get(a.id) : ''].filter(Boolean).join(' · ');
      const choose=assetControl(a,'pb-choose',summary);
      makeDraggable(choose,[a.id]);
      const header=h('div',{class:'pb-card-head'},choose,moreButton(a,{asset:a}));
      const components=componentPanel(a,card);
      card.append(header);
      if(components)card.append(components);
      cards.append(card);
      nodes.set(a.id,{card,mark:card,choose});
    }
  }
  const groupBands = groups.map(group => {
    const title=group.root?.name || group.title;
    const ids=group.items.map(a=>a.id);
    const box=h('div',{class:'pb-band'+(group.root?' line-group':'')});
    const groupIds=ids.length?ids:[group.root.id];
    const handle=group.root?assetControl(group.root,'pb-group-handle'):btn(title,()=>{},{class:'pb-group-handle'});
    makeDraggable(handle,groupIds);
    const moveHandle=btn('그룹 이동',()=>{},{
      class:'pb-group-handle pb-group-move','aria-label':title+' 그룹 이동',
      'aria-keyshortcuts':'ArrowUp ArrowDown ArrowLeft ArrowRight',
      title:'끌거나 방향키를 눌러 그룹 전체를 이동'
    });
    makeDraggable(moveHandle,groupIds);
    box.onpointerdown=event=>{
      if(!event.target.closest('button')&&!host.closest('.pb-connecting'))drag(event,groupIds);
    };
    const heading=h('div',{class:'pb-group-heading'},handle);
    if (group.root) {
      heading.append(h('span',{},'설비 '+group.items.length+'개'),moreButton(group.root,{asset:group.root,group:true}));
      box.dataset.line=group.root.id;
      nodes.set(group.root.id,{card:box,mark:heading,choose:handle});
    }
    heading.append(moveHandle);
    box.append(heading);
    bands.append(box);
    return {ids:groupIds,box};
  });

  function bounds(ids) {
    const points = ids.filter(id=>positions.has(id)).map(id=>({...positions.get(id),h:cardHeight(id)}));
    if (!points.length) return {x:0,y:0,w:width,h:height};
    const x=Math.min(...points.map(p=>p.x)), y=Math.min(...points.map(p=>p.y));
    return {x,y,w:Math.max(...points.map(p=>p.x))+width-x,h:Math.max(...points.map(p=>p.y+p.h))-y};
  }
  const cardHeight=id=>nodes.get(id)?.card.classList.contains('pb-card')?nodes.get(id).card.offsetHeight:height;
  const intersects=(a,b,gap=0)=>a.x+a.w+gap>b.x && b.x+b.w+gap>a.x &&
    a.y+a.h+gap>b.y && b.y+b.h+gap>a.y;
  function bandRect(ids){
    const b=bounds(ids);
    return {x:b.x-20,y:b.y-46,w:b.w+40,h:b.h+66};
  }
  const boardIds=groupBands.flatMap(group=>group.ids);
  function separateBands(moved=[]){
    const moving=new Set(moved), occupied=[];
    const isMoving=group=>group.ids.some(id=>moving.has(id));
    const ordered=[...groupBands].sort((a,b)=>Number(isMoving(a))-Number(isMoving(b)));
    for(const {ids} of ordered){
      const rect=bandRect(ids), clear=candidate=>occupied.every(other=>!intersects(candidate,other,16));
      const persist=ids.some(id=>moving.has(id));
      let next=rect;
      if(!clear(rect)){
        const candidates=occupied.flatMap(other=>[
          {...rect,x:other.x+other.w+16},{...rect,y:other.y+other.h+16}
        ]);
        const distance=p=>Math.hypot(p.x-rect.x,p.y-rect.y);
        next=candidates.filter(clear).sort((a,b)=>distance(a)-distance(b))[0];
        for(const id of ids){
          const p=positions.get(id);
          const shifted={x:p.x+next.x-rect.x,y:p.y+next.y-rect.y};
          positions.set(id,shifted);
          if(persist)recordPosition(id,shifted);
        }
      }
      occupied.push(next);
    }
  }
  function avoidOverlap(moved=[]){
    const gap=16, moving=new Set(moved), occupied=[];
    const cards=[...positions.keys()].filter(id=>nodes.get(id)?.card.classList.contains('pb-card'));
    cards.sort((a,b)=>Number(moving.has(a))-Number(moving.has(b)));
    for(const id of cards){
      const card=nodes.get(id).card;
      const w=card.offsetWidth, h=card.offsetHeight;
      const original=positions.get(id), x=Math.max(24,original.x), y=Math.max(44,original.y);
      const clear=point=>occupied.every(p=>point.x+w+gap<=p.x || point.x>=p.x+p.w+gap ||
        point.y+h+gap<=p.y || point.y>=p.y+p.h+gap);
      const intended={x,y};
      let point=intended;
      if(!clear(intended)){
        const candidates=occupied.flatMap(p=>[
          {x:p.x+p.w+gap,y},{x:p.x-w-gap,y},{x,y:p.y+p.h+gap},{x,y:p.y-h-gap}
        ]);
        const distance=p=>Math.hypot(p.x-x,p.y-y);
        point=candidates.filter(p=>p.x>=24&&p.y>=44&&clear(p)).sort((a,b)=>distance(a)-distance(b))[0];
      }
      positions.set(id,point);
      occupied.push({...point,w,h});
      if(moving.has(id))recordPosition(id,point);
    }
    separateBands(moved);
  }
  function relativeRect(element) {
    const frame=plane.getBoundingClientRect(), rect=element.getBoundingClientRect();
    const scale=frame.width/(plane.offsetWidth||1)||1;
    return {x:(rect.left-frame.left)/scale,y:(rect.top-frame.top)/scale,w:rect.width/scale,h:rect.height/scale};
  }
  function portRect(id) {
    const owner=compactIn.get(id)||id, node=nodes.get(id);
    if (!node) return null;
    const container=relativeRect(owner===id && node.card.classList.contains('pb-band')?node.mark:node.card);
    const button=relativeRect(node.choose);
    return {...container,centerY:button.y+button.h/2,sideOnly:owner!==id};
  }
  function transform() {
    plane.style.transform = 'translate('+camera.x+'px,'+camera.y+'px) scale('+camera.scale+')';
    zoomLabel.textContent = Math.round(camera.scale*100)+'%';
    const b = bounds(boardIds);
    mini.hidden = camera.x+b.x*camera.scale>=0 && camera.y+b.y*camera.scale>=0 &&
      camera.x+(b.x+b.w)*camera.scale<=viewport.clientWidth && camera.y+(b.y+b.h)*camera.scale<=viewport.clientHeight;
  }
  function fit(id,persist=true) {
    const owner=compactIn.get(id)||id;
    const group=groupBands.find(b=>b.box.dataset.line===owner);
    const all=!group&&!positions.has(owner);
    const b = bounds(group?.ids || (all?boardIds:[owner]));
    if(group||all){b.y-=46;b.h+=66;}
    camera.scale = Math.max(0.12,Math.min(1, (viewport.clientWidth-46)/b.w,(viewport.clientHeight-22)/b.h));
    camera.x = (viewport.clientWidth-b.w*camera.scale)/2-b.x*camera.scale;
    camera.y = (viewport.clientHeight-b.h*camera.scale)/2-b.y*camera.scale;
    transform();
    if(persist)commitCamera();
  }
  function zoom(factor,x=viewport.clientWidth/2,y=viewport.clientHeight/2) {
    const scale = Math.min(2.2,Math.max(0.12,camera.scale*factor));
    camera.x=x-(x-camera.x)*scale/camera.scale;
    camera.y=y-(y-camera.y)*scale/camera.scale;
    camera.scale=scale;
    transform(); commitCamera();
  }
  function commitCamera() {
    camera.frame=frameKey();
    if(matches){saved.search={query:state.query,camera:{...camera}};return;}
    saved.camera={...camera}; save();
  }
  function position(el,p) { el.style.left=p.x+'px'; el.style.top=p.y+'px'; }
  function paint() {
    for (const [id,node] of nodes) {
      if (positions.has(id) && node.card.classList.contains('pb-card')) position(node.card,positions.get(id));
    }
    const all = bounds(boardIds);
    for (const {ids,box} of groupBands) {
      const b = bandRect(ids);
      position(box,b);
      box.style.width=b.w+'px';
      box.style.height=b.h+'px';
    }
    const ports=new Map([...nodes.keys()].map(id=>[id,portRect(id)]));
    const obstacles=[...new Set([...nodes.values()].map(node=>node.card))]
      .filter(card=>card.classList.contains('pb-card')).map(relativeRect);
    const occupiedLabels=[];
    let count=0;
    for (const [index,{edge,line,arrow,label,hit}] of edgeNodes.entries()) {
      const shown=showEdge(edge);
      connectionButtons[index].hidden=!shown;
      if(shown)count++;
      const a=ports.get(edge.from), b=ports.get(edge.to);
      const points=shown&&a&&b&&cardOf(edge.from)!==cardOf(edge.to)?routed(a,b,obstacles,index):[];
      const path=points.map(([x,y],i)=>(i?'L':'M')+x+' '+y).join(' ');
      line.setAttribute('d',path);
      hit.setAttribute('d',path);
      arrow.setAttribute('d',edge.kind==='flow'&&points.length?arrowPath(points):'');
      label.hidden=!points.length;
      const branch=edge.flow?.condition && next.get(edge.from)?.length>1;
      const spot=points.length&&labelPosition(points,label,[...obstacles,...occupiedLabels],branch);
      label.hidden=!spot;
      if(spot){
        position(label,spot);
        occupiedLabels.push({x:spot.x-label.offsetWidth/2,y:spot.y-label.offsetHeight/2,
          w:label.offsetWidth,h:label.offsetHeight});
      }
    }
    connections.hidden=!count;
    connectionCount.textContent='연결 '+count+'건';
    const ratio = Math.min(118/(all.w+20),64/(all.h+20));
    mini.replaceChildren(...boardIds.map(id=>{
      const p=positions.get(id);
      const dot=h('i');
      position(dot,{x:4+(p.x-all.x)*ratio,y:4+(p.y-all.y)*ratio});
      dot.style.width=width*ratio+'px'; dot.style.height=height*ratio+'px';
      return dot;
    }));
    transform();
  }
  function routed(a,b,obstacles,index,lane=10+(index%4)*3){
    function ports(r){
      const y=Math.min(r.y+r.h-6,Math.max(r.y+6,r.centerY+(r.sideOnly?0:(index%5-2)*5)));
      const x=r.x+r.w/2+(index%5-2)*6;
      const sides=[[[r.x,y],[r.x-lane,y]],[[r.x+r.w,y],[r.x+r.w+lane,y]]];
      if(!r.sideOnly)sides.push([[x,r.y],[x,r.y-lane]],[[x,r.y+r.h],[x,r.y+r.h+lane]]);
      return sides;
    }
    function clear([x,y],[u,v],skip){
      return obstacles.every(r=>r===skip || Math.max(x,u)<r.x-4 || Math.min(x,u)>r.x+r.w+4 ||
        Math.max(y,v)<r.y-4 || Math.min(y,v)>r.y+r.h+4);
    }
    const nearby=obstacles.map(r=>({r,distance:Math.hypot(r.x-(a.x+b.x)/2,r.y-(a.y+b.y)/2)}))
      .sort((x,y)=>x.distance-y.distance).slice(0,10).map(item=>item.r);
    const spacing=Math.min(12,lane);
    const xs=nearby.flatMap(r=>[r.x-spacing,r.x+r.w+spacing]);
    const ys=nearby.flatMap(r=>[r.y-spacing,r.y+r.h+spacing]);
    if(obstacles.length){
      xs.push(Math.min(...obstacles.map(r=>r.x))-24,Math.max(...obstacles.map(r=>r.x+r.w))+24);
      ys.push(Math.min(...obstacles.map(r=>r.y))-24,Math.max(...obstacles.map(r=>r.y+r.h))+24);
    }
    let best=[], score=Infinity;
    const aBox=obstacles.find(r=>r.x===a.x&&r.y===a.y&&r.w===a.w&&r.h===a.h);
    const bBox=obstacles.find(r=>r.x===b.x&&r.y===b.y&&r.w===b.w&&r.h===b.h);
    for(const [start,out] of ports(a)){
      if(!clear(start,out,aBox))continue;
      for(const [end,into] of ports(b)){
        if(!clear(end,into,bBox))continue;
        const [x,y]=out,[u,v]=into;
        const candidates=[
          ...[x,u,(x+u)/2,...xs].map(k=>[[k,y],[k,v]]),
          ...[y,v,(y+v)/2,...ys].map(k=>[[x,k],[u,k]])
        ];
        for(const middle of candidates){
          const inner=[out,...middle,into];
          const points=[start,...inner,end].filter((p,i,all)=>!i||p[0]!==all[i-1][0]||p[1]!==all[i-1][1]);
          let cost=0;
          for(let i=1;i<points.length;i++){
            const dx=points[i][0]-points[i-1][0],dy=points[i][1]-points[i-1][1];
            cost+=Math.abs(dx)+Math.abs(dy);
            if(i>1 && (dx!==0)!==(points[i-1][0]!==points[i-2][0]))cost+=18;
          }
          if(cost>=score||!inner.slice(1).every((p,i)=>clear(inner[i],p)))continue;
          best=points;score=cost;
        }
      }
    }
    return best.length||lane===6?best:routed(a,b,obstacles,index,6);
  }
  function arrowPath(points){
    const [x,y]=points.at(-1), [u,v]=points.at(-2);
    const dx=Math.sign(x-u), dy=Math.sign(y-v);
    const backX=x-9*dx, backY=y-9*dy;
    return 'M'+(backX+5*dy)+' '+(backY-5*dx)+'L'+x+' '+y+'L'+(backX-5*dy)+' '+(backY+5*dx);
  }
  function labelPosition(points,label,obstacles,branch){
    const w=label.offsetWidth,h=label.offsetHeight;
    const segments=points.slice(1).map((point,i)=>[points[i],point]);
    const length=([[x,y],[u,v]])=>Math.abs(x-u)+Math.abs(y-v);
    segments.sort((a,b)=>length(b)-length(a));
    for(const offset of branch?[0,-1,1]:[0]){
      for(const [[x,y],[u,v]] of segments){
        for(const ratio of [.5,.33,.67]){
          const point={x:x+(u-x)*ratio+(x===u?offset*(w/2+5):0),
            y:y+(v-y)*ratio+(y===v?offset*(h/2+5):0)};
          const rect={x:point.x-w/2,y:point.y-h/2,w,h};
          if(obstacles.every(r=>!intersects(rect,r,4)))return point;
        }
      }
    }
    return null;
  }
  function remember() {
    saved.undo.push({...saved.positions});
    if (saved.undo.length>20) saved.undo.shift();
  }
  function undo() {
    if (!saved.undo.length) return;
    saved.positions=saved.undo.pop();
    for (const [id,base] of defaults) positions.set(id,saved.positions[id]||base);
    avoidOverlap(); paint(); save();
  }
  async function reset() {
    if (!await PC.confirmBox('이 보기에서 옮긴 카드를 기본 위치로 되돌립니다. 배치 실행 취소로 복원할 수 있습니다.',
      {title:'배치 정렬',ok:'정렬'})) return;
    if (!viewport.isConnected) return;
    remember();
    saved.positions={};
    for (const [id,p] of defaults) positions.set(id,p);
    avoidOverlap(); rememberLayout(); paint(); fit();
  }
  function moveBlock(origins,dx,dy){
    const before=origins.map(([id])=>[id,positions.get(id)]);
    for(const [id,p] of origins)positions.set(id,{x:p.x+dx,y:p.y+dy});
    const bands=groupBands.map(group=>bandRect(group.ids));
    if(bands.some((rect,i)=>bands.slice(i+1).some(other=>intersects(rect,other,16)))){
      for(const [id,p] of before)positions.set(id,p);
      return;
    }
    for(const [id] of origins)recordPosition(id,positions.get(id));
  }
  function recordPosition(id,p) {
    Object.defineProperty(saved.positions,id,{value:p,enumerable:true,configurable:true,writable:true});
  }
  function moveByKey(event,ids) {
    const delta={ArrowLeft:[-16,0],ArrowRight:[16,0],ArrowUp:[0,-16],ArrowDown:[0,16]}[event.key];
    if(!delta)return;
    event.preventDefault(); remember();
    const b=bounds(ids), dx=Math.max(24-b.x,delta[0]), dy=Math.max(44-b.y,delta[1]);
    moveBlock(ids.map(id=>[id,positions.get(id)]),dx,dy);
    avoidOverlap(ids); paint(); save();
  }
  function makeDraggable(control,ids) {
    const contextKey=control.onkeydown;
    control.onkeydown=e=>{
      contextKey?.(e);
      if(!e.defaultPrevented&&!host.closest('.pb-connecting'))moveByKey(e,ids);
    };
    control.onpointerdown=e=>{
      if(!host.closest('.pb-connecting'))drag(e,ids);
    };
  }
  function drag(event,ids) {
    if (event.button!==0) return;
    event.stopPropagation();
    const handle=event.currentTarget, origins=ids.map(id=>[id,positions.get(id)]), box=bounds(ids);
    const {clientX:x,clientY:y,pointerId}=event;
    handle.setPointerCapture(pointerId);
    let moved=false, frame=null;
    handle.onpointermove=e=>{
      const dx=e.clientX-x,dy=e.clientY-y;
      if (!moved && Math.hypot(dx,dy)<4) return;
      if (!moved) remember();
      moved=true;
      const mx=Math.max(24-box.x,dx/camera.scale), my=Math.max(44-box.y,dy/camera.scale);
      moveBlock(origins,mx,my);
      if(frame===null) frame=requestAnimationFrame(()=>{frame=null;paint();});
    };
    handle.onlostpointercapture=()=>{
      handle.onpointermove=null;
      handle.onpointercancel=null;
      if (moved) {
        avoidOverlap(ids); paint();
        save();
        const cancelClick=e=>{e.preventDefault();e.stopImmediatePropagation();};
        handle.addEventListener('click',cancelClick,{capture:true,once:true});
        setTimeout(()=>handle.removeEventListener('click',cancelClick,true),0);
      }
    };
    handle.onpointercancel=()=>{ if (moved) undo(); moved=false; };
    const previousKey=handle.onkeydown;
    handle.onkeydown=e=>{
      if (e.key==='Escape' && handle.hasPointerCapture(pointerId)) {
        if (moved) undo();
        moved=false;
        handle.releasePointerCapture(pointerId);
      }
    };
    handle.addEventListener('lostpointercapture',()=>{handle.onkeydown=previousKey;},{once:true});
  }
  viewport.oncontextmenu=e=>{
    const group=e.target.closest('[data-line]');
    const asset=group?byId.get(group.dataset.line):null;
    showMenu(e,asset?{asset,group:true}:{},viewport,true);
  };
  viewport.onpointerdown=e=>{
    if (e.button!==0 || e.target.closest('button,.pb-card,.pb-line-hit')) return;
    const {clientX:x,clientY:y,pointerId}=e, start={...camera};
    viewport.setPointerCapture(pointerId);
    viewport.onpointermove=ev=>{
      camera.x=start.x+ev.clientX-x; camera.y=start.y+ev.clientY-y; transform();
    };
    viewport.onlostpointercapture=()=>{viewport.onpointermove=null; commitCamera();};
  };
  viewport.addEventListener('wheel',e=>{
    if (!e.ctrlKey) return;
    e.preventDefault();
    const rect=viewport.getBoundingClientRect();
    zoom(e.deltaY>0?0.9:1.11,e.clientX-rect.left,e.clientY-rect.top);
  },{passive:false});
  viewport.onkeydown=e=>{
    if (e.target!==viewport) return;
    if(e.key==='ContextMenu'||(e.shiftKey&&e.key==='F10')){
      showMenu(e,{},viewport);return;
    }
    const delta={ArrowLeft:[40,0],ArrowRight:[-40,0],ArrowUp:[0,40],ArrowDown:[0,-40]}[e.key];
    if (!delta) return;
    e.preventDefault();
    camera.x+=delta[0]; camera.y+=delta[1]; transform(); commitCamera();
  };
  // Prefer a free spot near the former host, inside the visible area. Account
  // for the entire destination band so a new component cannot displace its line.
  function placeReleased(id){
    const owner=saved.owners?.get(id);
    if(!owner||!positions.has(owner)||Object.hasOwn(saved.positions,id))return;
    const home=groupBands.find(group=>group.ids.includes(id));
    const others=groupBands.filter(group=>group!==home).map(group=>bandRect(group.ids));
    const origin=positions.get(owner), h=cardHeight(id);
    const peers=home.ids.filter(key=>key!==id).map(key=>({...positions.get(key),w:width,h:cardHeight(key)}));
    const candidates=peers.flatMap(p=>[
      {x:p.x+stepX,y:p.y},{x:p.x-stepX,y:p.y},{x:p.x,y:p.y+p.h+20},{x:p.x,y:p.y-h-20}
    ]);
    for(const r of others)candidates.push({x:r.x+r.w+36,y:origin.y},{x:origin.x,y:r.y+r.h+62});
    const original=positions.get(id);
    let best=original, cost=Infinity;
    for(const p of candidates){
      if(p.x<24||p.y<46||peers.some(r=>intersects(r,{...p,w:width,h},16)))continue;
      positions.set(id,p);
      const band=bandRect(home.ids);
      if(others.some(other=>intersects(band,other,16)))continue;
      const x=camera.x+p.x*camera.scale, y=camera.y+p.y*camera.scale;
      const visible=x>=0&&y>=0&&x+width*camera.scale<=viewport.clientWidth&&y+h*camera.scale<=viewport.clientHeight;
      const distance=Math.hypot(p.x-origin.x,p.y-origin.y)+(visible?0:10000);
      if(distance<cost){best=p;cost=distance;}
    }
    positions.set(id,best);
  }
  function rememberLayout(){
    if(matches)return;
    saved.groups=cardGroups;
    saved.owners=new Map();
    for(const a of assets){
      let parent=byId.get(a.parent);
      while(parent&&!cardGroups.has(parent.id))parent=byId.get(parent.parent);
      if(parent)saved.owners.set(a.id,parent.id);
    }
    for(const id of boardIds)recordPosition(id,positions.get(id));
  }
  for(const id of added)placeReleased(id);
  avoidOverlap([...added]); paint();
  if(drafts && !matches){
    rememberLayout();
    save();
  }
  if (!validCamera || resized || options.center || options.fit) fit(options.center,Boolean(drafts||options.center||options.fit));
  return {
    resize() {
      if(!viewport.clientWidth)return;
      if(camera.frame!==frameKey())fit();
      else transform();
    },
    contains(id) { return nodes.has(id) || Boolean(anchor(id)); },
    focus(id) { nodes.get(id)?.choose.focus({preventScroll:true}); },
    center(id) { fit(id); },
    place(id,point) {
      if(point){recordPosition(id,{x:Math.max(24,point.x),y:Math.max(44,point.y)});save();}
    },
    update(id, source, selectedEdge) {
      if(selectedId!==id){
        selectedId=id;
        paint();
      }
      const peers=new Set(edges.filter(edge=>edge.from===id||edge.to===id)
        .map(edge=>edge.from===id?edge.to:edge.from));
      for (const [key,{mark,choose}] of nodes) {
        choose.setAttribute('aria-pressed',String(key===id));
        mark.classList.toggle('pb-peer',key===source || peers.has(key) || Boolean(selectedEdge && [selectedEdge.from,selectedEdge.to].includes(key)));
      }
      for (const item of edgeNodes) {
        const related = !id || item.edge.from===id || item.edge.to===id || item.edge===selectedEdge;
        item.line.classList.toggle('faded',!related);
        item.arrow.classList.toggle('faded',!related);
        item.label.classList.toggle('faded',!related);
      }
    }
  };
};

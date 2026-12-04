'use strict';

window.isProcessLine = asset => /(?:라인|line)$/i.test(asset.kind);

window.ProcessBoardGraph = function (host, options) {
  const {h} = PC;
  const {assets, flows, drafts, state, mode, matches, path, select, edgeSelect, collapse} = options;
  const width = 216, height = 72, stepX = 246, margin = 40;
  const isSmall = a => /(?:CPU|I\/O|센서|sensor|모듈|module|^전원$)/i.test(a.kind);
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
  function reveal(a, host) {
    visible.add(a.id);
    if (a.id !== host) compactIn.set(a.id, host);
    const shown = [];
    for (const child of children.get(a.id) || []) {
      if (matches?.has(child.id) || state.expanded.has(a.id)) {
        shown.push(child);
        reveal(child, host);
      }
    }
    compactChildren.set(a.id, shown);
  }
  const independent = {root:null,items:[], title:'독립 설비'};
  for (const root of roots.filter(a => matches ? matches.has(a.id) : !state.root || a.id === state.root)) {
    if (window.isProcessLine(root)) {
      visible.add(root.id);
      const items = (children.get(root.id) || []).filter(a=>!matches||matches.has(a.id));
      for (const a of items) reveal(a, a.id);
      groups.push({root, items});
    } else {
      independent.items.push(root);
      reveal(root, root.id);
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
    if (!byId.has(id)) return null;
    const inside = anchor(id);
    if (inside) return inside;
    external.add(id);
    return id;
  }
  const edges = [], valuesByNode = new Map(), unassigned = new Map();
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
  if (external.size) groups.push({root:null, title:'다른 범위의 장치', items:[...external].map(id => byId.get(id))});

  const layers = new Map();
  const flowEdges = edges.filter(edge => edge.kind === 'flow');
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
  const positions = new Map(), defaults = new Map();
  let row = margin + 30;
  for (const group of groups) {
    if (group.root) initializePosition(group.root.id,{x:margin,y:row});
    const items = mode==='flow' ? [...group.items].sort((a,b)=>(layers.get(a.id)||0)-(layers.get(b.id)||0)) : group.items;
    let rowHeight=height;
    for (const [i,a] of items.entries()) {
      initializePosition(a.id,{x:margin+(i%3)*stepX,y:row});
      rowHeight=Math.max(rowHeight,estimatedHeight(a));
      if (i%3===2) {row+=rowHeight+34;rowHeight=height;}
    }
    if (!items.length || items.length%3) row+=rowHeight+34;
    row+=64;
  }
  function initializePosition(id,base) {
    defaults.set(id,base);
    const existing=Object.hasOwn(saved.positions,id)?saved.positions[id]:null;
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
  const connections = h('details',{class:'pb-links',hidden:!edges.length},
    h('summary',{},'표시된 연결 ' + edges.length + '건'),
    h('div',{},edges.map(edge => btn(byId.get(edge.from).name+' · '+edge.label+' · '+byId.get(edge.to).name,
      () => edgeSelect(edge)))));
  const camera = saved.camera && ['x','y','scale'].every(k=>Number.isFinite(saved.camera[k])) ?
    {...saved.camera} : {x:0,y:0,scale:1};
  const footer = h('div',{class:'pb-footer'},
    h('div',{class:'pb-legend'},h('span',{class:'tree'},'그룹 · 소속'),h('span',{class:'flow'},'생산 흐름 →'),
      h('span',{class:'read'},'읽는 장치')),
    h('div',{class:'pb-actions'},btn('−',()=>zoom(0.85),{'aria-label':'축소'}),zoomLabel,
      btn('+',()=>zoom(1.18),{'aria-label':'확대'}),btn('전체 맞춤',()=>fit()),btn('선택 맞춤',()=>fit(state.id)),
      btn('정렬',reset),btn('배치 실행 취소',undo)));
  const stage = h('div',{class:'pb-stage'},viewport,mini);
  const menu = h('div',{class:'pb-menu',popover:'auto',role:'group','aria-label':'공정판 작업'});
  if (!groups.length) viewport.append(h('p',{class:'pb-empty'},matches?'검색 결과가 없습니다.':'빈 공간을 우클릭하거나 설비 등록을 눌러 시작하세요.'));
  host.replaceChildren(stage,footer,connections,announce,menu);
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
    const label = btn(edge.label,()=>edgeSelect(edge),{class:'pb-edge '+edge.kind,
      'aria-label':byId.get(edge.from).name+' '+edge.label+' '+byId.get(edge.to).name});
    contextFor(hit,{edge});
    contextFor(label,{edge});
    labels.append(label);
    return {edge,line,arrow,label,hit};
  });
  function assetControl(a, kind, summary='') {
    const control=btn('',()=>select(a.id),{class:kind,'data-equipment':a.id,title:path(a),
      'aria-pressed':String(a.id===state.id)});
    if (kind==='pb-choose') {
      control.append(h('small',{},external.has(a.id)?a.kind+' · '+byId.get(rootOf.get(a.id)).name:a.kind),
        h('strong',{},a.name),h('small',{},summary));
    } else {
      control.append(h('strong',{},a.name));
      if(kind==='pb-component-label')control.append(h('small',{},(a.slot?'슬롯 '+a.slot+' · ':'')+a.kind));
    }
    contextFor(control,{asset:a});
    return control;
  }
  function componentPanel(a, card, depth=0) {
    const count=children.get(a.id)?.length;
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
      const card = h('div',{class:'pb-card'+(isSmall(a)?' compact':'')+(external.has(a.id)?' external':'')});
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
    const handle=group.root?assetControl(group.root,'pb-group-handle'):btn(title,()=>{},{class:'pb-group-handle'});
    makeDraggable(handle,ids.length?ids:[group.root.id]);
    const heading=h('div',{class:'pb-group-heading'},handle);
    if (group.root) {
      heading.append(h('span',{},'설비 '+group.items.length+'개'),moreButton(group.root,{asset:group.root,group:true}));
      box.dataset.line=group.root.id;
      nodes.set(group.root.id,{card:box,mark:heading,choose:handle});
    }
    box.append(heading);
    bands.append(box);
    return {ids:ids.length?ids:[group.root.id],box};
  });

  function bounds(ids) {
    const points = ids.filter(id=>positions.has(id)).map(id=>({...positions.get(id),h:cardHeight(id)}));
    if (!points.length) return {x:0,y:0,w:width,h:height};
    const x=Math.min(...points.map(p=>p.x)), y=Math.min(...points.map(p=>p.y));
    return {x,y,w:Math.max(...points.map(p=>p.x))+width-x,h:Math.max(...points.map(p=>p.y+p.h))-y};
  }
  const cardHeight=id=>nodes.get(id)?.card.classList.contains('pb-card')?nodes.get(id).card.offsetHeight:height;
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
    return {...container,centerY:button.y+button.h/2};
  }
  function transform() {
    plane.style.transform = 'translate('+camera.x+'px,'+camera.y+'px) scale('+camera.scale+')';
    zoomLabel.textContent = Math.round(camera.scale*100)+'%';
    const b = bounds([...positions.keys()]);
    mini.hidden = camera.x+b.x*camera.scale>=0 && camera.y+b.y*camera.scale>=0 &&
      camera.x+(b.x+b.w)*camera.scale<=viewport.clientWidth && camera.y+(b.y+b.h)*camera.scale<=viewport.clientHeight;
  }
  function fit(id,persist=true) {
    const owner=compactIn.get(id)||id;
    const group=groupBands.find(b=>b.box.dataset.line===owner);
    const all=!group&&!positions.has(owner);
    const b = bounds(group?.ids || (all?[...positions.keys()]:[owner]));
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
    if(matches)return;
    saved.camera={...camera}; save();
  }
  function position(el,p) { el.style.left=p.x+'px'; el.style.top=p.y+'px'; }
  function paint() {
    for (const [id,node] of nodes) {
      if (positions.has(id) && node.card.classList.contains('pb-card')) position(node.card,positions.get(id));
    }
    const all = bounds([...positions.keys()]);
    for (const {ids,box} of groupBands) {
      const b = bounds(ids);
      position(box,{x:b.x-20,y:b.y-46});
      box.style.width=b.w+40+'px';
      box.style.height=b.h+66+'px';
    }
    const ports=new Map([...nodes.keys()].map(id=>[id,portRect(id)]));
    for (const [index,{edge,line,arrow,label,hit}] of edgeNodes.entries()) {
      const a=ports.get(edge.from), b=ports.get(edge.to);
      const toRight = b.x >= a.x + a.w + 18;
      const toLeft = b.x + b.w + 18 <= a.x;
      const offset=edge.kind==='read'?8:-8;
      const ay=a.centerY+offset, by=b.centerY+offset;
      const start=a.x+(toLeft?0:a.w), end=b.x+(toRight?0:b.w);
      const route = routed(start,ay,end,by,toLeft?-1:1,toRight?-1:1,edge,index);
      const path=route.points.map(([x,y],i)=>(i?'L':'M')+x+' '+y).join(' ');
      line.setAttribute('d',path);hit.setAttribute('d',path);
      arrow.setAttribute('d',edge.kind==='flow'?'M'+(end+(toRight?-9:9))+' '+(by-5)+'L'+end+' '+by+
        'L'+(end+(toRight?-9:9))+' '+(by+5):'');
      position(label,route.label);
    }
    const ratio = Math.min(118/(all.w+20),64/(all.h+20));
    mini.replaceChildren(...[...positions.values()].map(p=>{
      const dot=h('i');
      position(dot,{x:4+(p.x-all.x)*ratio,y:4+(p.y-all.y)*ratio});
      dot.style.width=width*ratio+'px'; dot.style.height=height*ratio+'px';
      return dot;
    }));
    transform();
  }
  function routed(x1,y1,x2,y2,out,into,edge,index) {
    const lane = 16 + (index%5)*4;
    const start=x1+out*lane, end=x2+into*lane;
    const from=compactIn.get(edge.from)||edge.from, to=compactIn.get(edge.to)||edge.to;
    const obstacles=[...positions].filter(([id])=>id!==from&&id!==to&&nodes.get(id)?.card.classList.contains('pb-card'))
      .map(([id,p])=>({...p,h:cardHeight(id)}));
    const clear=(points)=>points.slice(1).every(([x,y],i)=>{
      const [px,py]=points[i];
      return obstacles.every(p=>Math.max(x,px)<p.x-4 || Math.min(x,px)>p.x+width+4 ||
        Math.max(y,py)<p.y-4 || Math.min(y,py)>p.y+p.h+4);
    });
    const xs=[(start+end)/2,start,end];
    const ys=[(y1+y2)/2,Math.min(y1,y2)-44,Math.max(y1,y2)+58];
    const nearby=obstacles.map(p=>({p,distance:Math.abs(p.x-(x1+x2)/2)+Math.abs(p.y-(y1+y2)/2)}))
      .sort((a,b)=>a.distance-b.distance).slice(0,10);
    for (const {p} of nearby) { xs.push(p.x-12,p.x+width+12); ys.push(p.y-12,p.y+p.h+12); }
    let best=null, cost=Infinity;
    function candidate(middle) {
      const points=[[x1,y1],[start,y1],...middle,[end,y2],[x2,y2]];
      const distance=points.slice(1).reduce((sum,[x,y],i)=>sum+Math.abs(x-points[i][0])+Math.abs(y-points[i][1]),0);
      if (distance<cost && clear(points)) { best=points; cost=distance; }
    }
    if (out!==into) {
      for (const x of xs) {
        if (out>0?(x>=start && x<=end):(x<=start && x>=end)) candidate([[x,y1],[x,y2]]);
      }
    }
    for (const y of ys) candidate([[start,y],[end,y]]);
    const y=Math.max(y1,y2)+58;
    const points=best||[[x1,y1],[start,y1],[start,y],[end,y],[end,y2],[x2,y2]];
    const middle=points.slice(1,-1);
    const segment=middle.slice(1).map((p,i)=>[middle[i],p]).sort((a,b)=>
      (Math.abs(b[0][0]-b[1][0])+Math.abs(b[0][1]-b[1][1]))-
      (Math.abs(a[0][0]-a[1][0])+Math.abs(a[0][1]-a[1][1])))[0];
    return {points,label:{x:(segment[0][0]+segment[1][0])/2,y:(segment[0][1]+segment[1][1])/2}};
  }
  function remember() {
    saved.undo.push({...saved.positions});
    if (saved.undo.length>20) saved.undo.shift();
  }
  function undo() {
    if (!saved.undo.length) return;
    saved.positions=saved.undo.pop();
    for (const [id,base] of defaults) positions.set(id,saved.positions[id]||base);
    paint(); save();
  }
  async function reset() {
    if (!await PC.confirmBox('이 보기에서 옮긴 카드를 기본 위치로 되돌립니다. 배치 실행 취소로 복원할 수 있습니다.',
      {title:'배치 정렬',ok:'정렬'})) return;
    if (!viewport.isConnected) return;
    remember();
    saved.positions={};
    for (const [id,p] of defaults) positions.set(id,p);
    paint(); fit();
  }
  function move(id,x,y) {
    const p={x:Math.max(24,Math.min(200000,x)),y:Math.max(44,Math.min(200000,y))};
    positions.set(id,p);
    Object.defineProperty(saved.positions,id,{value:p,enumerable:true,configurable:true,writable:true});
  }
  function moveByKey(event,ids) {
    const delta={ArrowLeft:[-16,0],ArrowRight:[16,0],ArrowUp:[0,-16],ArrowDown:[0,16]}[event.key];
    if(!delta)return;
    event.preventDefault(); remember();
    const b=bounds(ids), dx=Math.max(24-b.x,delta[0]), dy=Math.max(44-b.y,delta[1]);
    for(const id of ids){
      const p=positions.get(id);
      move(id,p.x+dx,p.y+dy);
    }
    paint(); save();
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
      for(const [id,origin] of origins)move(id,origin.x+mx,origin.y+my);
      if(frame===null) frame=requestAnimationFrame(()=>{frame=null;paint();});
    };
    handle.onlostpointercapture=()=>{
      handle.onpointermove=null;
      handle.onpointercancel=null;
      if (moved) {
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
  paint();
  if (!saved.camera || options.center || options.fit || matches) fit(options.center,Boolean(drafts||options.center));
  return {
    focus(id) { nodes.get(id)?.choose.focus({preventScroll:true}); },
    center(id) { fit(id); },
    place(id,point) { if(point){move(id,point.x,point.y);save();} },
    update(id, source, selectedEdge) {
      for (const [key,{mark,choose}] of nodes) {
        choose.setAttribute('aria-pressed',String(key===id));
        mark.classList.toggle('pb-peer',key===source || Boolean(selectedEdge && [selectedEdge.from,selectedEdge.to].includes(key)));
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

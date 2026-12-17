'use strict';
(function () {
  const { h, api, btn, openModal } = PC;
  PC.factoryId = () => new URLSearchParams(location.hash.split('?')[1]).get('factory') || '';
  PC.factoryPath = (path, factory = PC.factoryId()) =>
    factory ? path + (path.includes('?') ? '&' : '?') + 'factory=' + encodeURIComponent(factory) : path;
  PC.factoryLink = (text, href, kind = '') =>
    h('a', { class: 'btn ' + kind, href }, text);
  PC.boardStates = new Map();
  PC.measureName = value => !value.label || /^value_[a-f0-9-]{12,}$/i.test(value.label) ? '이름 미입력' : value.label;
  PC.equipmentOptions = assets => {
    const index = new Map(assets.map(a=>[a.id,a]));
    return assets.map(a=>{
      const parts=[a.name], seen=new Set([a.id]);
      for(let p=index.get(a.parent);p&&!seen.has(p.id);p=index.get(p.parent)){
        parts.unshift(p.name); seen.add(p.id);
      }
      return {a,path:parts.join(' › ')};
    }).sort((x,y)=>x.path.localeCompare(y.path,'ko')).map(({a,path})=>
      h('option',{value:a.id},[path,a.kind,a.fields?.model,a.fields?.location || a.id.slice(-6)].filter(Boolean).join(' · ')));
  };
  PC.optionSearch = (control,label) => {
    const options=Array.from(control.options);
    const result=h('small',{'aria-live':'polite'});
    const input=h('input',{type:'search',placeholder:label,'aria-label':label,oninput:()=>{
      const term=input.value.trim().toLowerCase(), selected=control.value;
      const matches=options.filter(o=>o.value&&o.textContent.toLowerCase().includes(term));
      control.replaceChildren(...options.filter(o=>!o.value||o.value===selected||matches.includes(o)));
      control.value=selected;
      result.textContent=term?'검색 결과 '+matches.length+'개'+(selected?' · 현재 선택 유지':''):'';
    }});
    const selected=h('small',{class:'selected-path'});
    const update=()=>{selected.textContent=control.value?control.selectedOptions[0]?.textContent||'':'';};
    control.addEventListener('change',update);update();
    return h('div',null,input,result,selected);
  };
  PC.openFactoryConnection = async function (factory, equipment, suffix='') {
    const origin = location.hash;
    const result = await api('POST', PC.factoryPath('/api/platform/connection', factory), { equipment_id: equipment });
    if (location.hash !== origin) return;
    if (result.id) {
      location.hash = PC.assetLink(result.id, factory)+suffix;
      return;
    }
    const dialog = openModal({ title: '기존 연결 초안 선택', body: h('ul', { class: 'factory-list' },
      result.choices.map(choice => h('li', null, h('a', { class: 'btn', href: PC.assetLink(choice.id, factory)+suffix,
        onclick: () => dialog.close() }, choice.name + ' · 값 ' + choice.tags + '개')))) });
  };

  PC.factoryBar = function (main, route) {
    const rail = document.querySelector('.rail');
    rail.querySelector('.factory-bar')?.remove();
    const useful = ['factories', 'studio', 'processes', 'connections', 'collection'];
    if (!useful.includes(route)) return;
    const factory = PC.factoryId();
    if (!factory && route === 'factories') return;
    const bar = h('nav', { class: 'factory-bar', 'aria-label': '공장 작업 공간' });
    const scope = PC.factoryLink(factory ? '공장 전환' : '기업·공장 선택', '#/factories');
    bar.append(scope);
    const links = factory ? [['factories','공장 홈'],['studio', '자산 대장'],
      ['connections', '데이터 연결'], ['collection', '수집 현황']] :
      [['studio', '미지정 자산'], ['processes', '미지정 프로젝트']];
    const isDraft = route === 'studio' && new URLSearchParams(location.hash.split('?')[1]).has('asset');
    const sections = factory ? h('div', { class: 'factory-sections' }) : bar;
    if (factory) bar.append(sections);
    for (const [name, label] of links) {
      const link = PC.factoryLink(label, PC.factoryPath('#/' + name, factory));
      if (name === (isDraft ? 'connections' : route)) link.setAttribute('aria-current', 'page');
      sections.append(link);
    }
    if (factory) rail.insertBefore(bar, document.getElementById('nav'));
    else main.append(bar);
    if(factory && new URLSearchParams(location.hash.split('?')[1]).has('fromBoard'))
      main.append(PC.factoryLink('← '+(PC.boardStates.get(factory)?.rootName||'공장 전체')+' 공정판', PC.factoryPath('#/studio?board=1',factory)));
    if (factory) api('GET', '/api/assets/factories').then(({ factories }) => {
      const selected = factories.find(item => item.id === factory);
      if(bar.isConnected && selected)sessionStorage.setItem('homeName',selected.name);
      if (bar.isConnected) {
        scope.title = selected ? selected.company + ' / ' + selected.name + ' · 공장 전환' : '공장 다시 선택';
        if (selected) scope.replaceChildren(h('span', null,
          h('span', { class: 'factory-company' }, selected.company + ' / '), selected.name));
        else scope.textContent = scope.title;
        scope.setAttribute('aria-label', scope.title);
      }
    }).catch(() => {});
  };

  window.PAGES.factories = function (main) {
    const factory = PC.factoryId();
    const page = h('section', { class: 'studio factory-page ' + (factory ? 'factory-home' : 'factory-directory') });
    const body = h('div', null, h('p', { role: 'status' }, '공장 정보를 불러오는 중…'));
    page.append(body); main.append(page);
    let active = true;
    async function load() {
      try {
        if (factory) {
          const [workspace, portfolio] = await Promise.all([
            api('GET', PC.factoryPath('/api/assets/workspace', factory)),
            api('GET', PC.factoryPath('/api/platform/processes', factory))
          ]);
          if (!active) return;
          const assets = PC.factoryPath('#/studio', factory);
          const connections = PC.factoryPath('#/connections', factory);
          const pending = portfolio.processes.flatMap(p => p.assets).filter(a => !a.config_matches);
          body.replaceChildren(
            h('header', { class: 'factory-head' }, h('div', null, h('h1', null, workspace.factory.name),
              h('p', { class: 'studio-hint' }, workspace.factory.company)),
            h('div', { class: 'factory-actions' },
              PC.factoryLink(workspace.assets.length ? '설비 등록' : '첫 설비 등록', PC.factoryPath('#/studio?action=add', factory), 'primary'),
              PC.factoryLink('기존 AASX 가져오기', PC.factoryPath('#/studio?action=import', factory)))),
            h('div', { class: 'factory-overview' },
              overview('공장 구성', workspace.assets.filter(a=>!a.parent).map(a=>({...a,
                reason:a.kind+' · 하위 설비 '+workspace.assets.filter(b=>b.parent===a.id).length+'개'})),
                PC.factoryPath('#/studio?board=1',factory),'등록된 설비가 없습니다.',
                item=>PC.factoryPath('#/studio?board=1&root='+encodeURIComponent(item.id),factory)),
              overview('확인이 필요한 연결', pending, connections, '확인이 필요한 연결 초안이 없습니다.', item => PC.assetLink(item.id, factory))));
        } else {
          const directory = await api('GET', '/api/assets/factories');
          if (!active) return;
          const search = h('input', { type: 'search', 'aria-label': '기업·공장 검색', placeholder: '기업 또는 공장 이름', oninput: render });
          const list = h('ul', { class: 'factory-list' });
          const exampleStatus = h('p', { role: 'alert', hidden: true });
          const example = btn('예시 공장 불러오기', { onclick: async () => {
            example.disabled = true;
            exampleStatus.hidden = true;
            try {
              const result = await api('POST', '/api/assets/factories', { op: 'load-example' });
              if (active) location.hash = PC.factoryPath('#/studio?board=1&all=1&view=flow', result.focus);
            } catch (error) {
              if (!active) return;
              exampleStatus.textContent = error.message;
              exampleStatus.hidden = false;
              example.disabled = false;
            }
          } });
          function render() {
            const rows = directory.factories.filter(item => (item.company + ' ' + item.name).toLowerCase().includes(search.value.trim().toLowerCase()));
            list.replaceChildren(...rows.map(item => h('li', null,
              PC.factoryLink(item.company + ' / ' + item.name, PC.factoryPath('#/factories', item.id)))));
            if (directory.factories.length && !rows.length) list.append(h('li', null, '조건에 맞는 공장이 없습니다.'));
          }
          body.replaceChildren(h('header', { class: 'factory-head' }, h('div', null, h('h1', null, '어느 공장에서 작업할까요?'),
            h('p', { class: 'studio-hint' }, '공장을 열어 설비와 수집할 값을 관리하세요.')),
          h('div', { class: 'factory-actions' }, example, btn('공장 등록', { kind: 'primary', onclick: () => create(directory) }))),
          directory.factories.length ? search : null, list, exampleStatus,
          h('p', { class: 'studio-hint' }, '프레스·조립·검사/포장 라인이 있는 가상 공정판을 체험하거나 ',
            h('a', { href: '/examples/process-board-factory.aasx', download: 'process-board-factory.aasx' }, '예시 AASX를 다운로드'), '할 수 있습니다.'),
          h('div', { class: 'factory-actions' }, PC.factoryLink('공장 미지정 자산 ' + directory.unassigned + '개', '#/studio'),
            PC.factoryLink('공장 미지정 프로젝트', '#/processes')));
          render();
        }
      } catch (error) {
        if (active) body.replaceChildren(h('p', { role: 'alert' }, error.message), btn('다시 시도', { onclick: load }),
          PC.factoryLink('공장 선택', '#/factories'));
      }
    }
    function overview(title, items, href, empty, itemPath) {
      return h('section', null,
        h('div', { class: 'factory-head' }, h('h2', null, title + ' ' + items.length + '개'),
          PC.factoryLink(title === '공장 구성' ? '전체 공정판' : '모든 연결', title==='공장 구성'?href+'&all=1':href)),
        items.length ? h('ul', { class: 'factory-list' },
          items.slice(0, 6).map(item => h('li', null, h('a',{class:'overview-row',href:itemPath(item)},h('strong',null,item.name),h('small',null,item.reason||(!item.tags?'측정값 없음':!item.source_equipment_id?'읽을 장치 미지정':item.can_apply?'설정 적용 확인':'주소·설정 확인')))))) : h('p', { class: 'studio-hint' }, empty));
    }
    function create(directory) {
      const company = h('input', { required: true, maxlength: 200, list: 'company-names' });
      const name = h('input', { required: true, maxlength: 200 });
      const error = h('p', { role: 'alert' });
      const submit = h('button', { class: 'btn primary', type: 'submit' }, '공장 등록하고 열기');
      const form = h('form', { class: 'studio-field', onsubmit: async event => {
        event.preventDefault(); submit.disabled = true; error.textContent = '';
        try {
          const result = await api('POST', '/api/assets/factories', { op: 'create-factory',
            revision: directory.revision, company: company.value, name: name.value });
          modal.close(); location.hash = PC.factoryPath('#/factories', result.focus);
        } catch (e) {
          error.textContent = e.message;
          try { directory = await api('GET', '/api/assets/factories'); } catch {}
          submit.disabled = false;
        }
      } }, h('label', null, '기업 이름', company),
      h('datalist', { id: 'company-names' }, [...new Set(directory.factories.map(item => item.company))].map(value => h('option', { value }))),
      h('label', null, '공장 이름', name), error, submit);
      const modal = openModal({ title: '공장 등록', body: form });
      company.focus();
    }
    load();
    return () => { active = false; };
  };

  function factoryWork(main, collection) {
    const factory = PC.factoryId();
    const page = h('section', { class: 'studio factory-page factory-work ' + (collection ? 'factory-collection' : 'factory-connections') });
    main.append(page);
    if (!factory) {
      page.append(PC.factoryLink('공장 선택', '#/factories'));
      return;
    }
    const heading = collection ? '수집 현황' : '데이터 연결';
    const status = h('p', { role: 'status' }, '공장 정보를 불러오는 중…');
    page.append(h('h1', null, heading), status);
    async function load() {
      try {
        const [workspace, portfolio] = await Promise.all([
          api('GET', PC.factoryPath('/api/assets/workspace', factory)),
          api('GET', PC.factoryPath('/api/platform/processes', factory))
        ]);
        if (!page.isConnected) return;
        const equipment = new Map(workspace.assets.map(a => [a.id, a]));
        const drafts = portfolio.processes.flatMap(p => p.assets.map(a => ({ ...a, context: p.name })));
        if (collection) {
          const ready = drafts.filter(a => a.config_matches && a.job);
          const jobs = new Set(drafts.map(a => a.job).filter(Boolean));
          const stop = btn('이 공장 수집 중지', { onclick: async () => {
            stop.disabled = true;
            try {
              await api('POST', PC.factoryPath('/api/platform/stop', factory));
              await PC.pollNow();
            } catch (error) { status.textContent = error.message; }
            finally { stop.disabled = false; }
          } });
          const start = btn('이 공장 수집 시작', { kind: 'primary', onclick: async () => {
            try { await PC.loadCfg(); if (page.isConnected) PC.openStart(ready.map(a => a.job), factory); }
            catch (error) { status.textContent = error.message; }
          } });
          const results = h('ul', { class: 'factory-list', 'aria-label': '수집 결과' });
          function render(current) {
            const running = current?.running ? current.jobs.filter(job => job.state === 'running') : [];
            const local = running.filter(job => jobs.has(job.name));
            const info = local.length ? '수집 중 · ' + local.length + '개 작업' :
              current?.running ? '다른 수집 작업이 실행 중입니다.' : '대기 중';
            status.textContent = info;
            stop.hidden = !local.length || local.length !== running.length;
            start.hidden = Boolean(current?.running) || !ready.length;
            results.replaceChildren(...(current?.jobs || []).filter(job => jobs.has(job.name)).map(job =>
              h('li', null, drafts.find(a => a.job === job.name)?.name, ' · 기록 ' + job.records + '행',
                job.error ? ' · ' + job.error : null)));
          }
          render(PC.S.status);
          PC.statusListeners.add(render);
          cleanup = () => PC.statusListeners.delete(render);
          page.append(start, stop, results);
          if (!ready.length) page.append(PC.factoryLink('연결 검토하기', PC.factoryPath('#/connections', factory), 'primary'));
          page.append(h('ul', { class: 'factory-list' }, drafts.filter(a => a.tags).map(a =>
            h('li', null, PC.factoryLink(a.name + ' · ' + (a.config_matches ? '설정 적용됨' : '검토 필요'),
              PC.assetLink(a.id, factory))))));
          return;
        }
        status.textContent = '';
        const list = h('ul', { class: 'factory-list connection-list' });
        const search = h('input', { type: 'search', placeholder: '설비, 값 또는 원천 검색', 'aria-label': '연결 검색', oninput: render });
        const filter = h('select', { 'aria-label': '연결 상태 필터', onchange: render },
          h('option', { value: '' }, '모든 상태'), h('option', { value: 'pending' }, '확인 필요'));
        const rows = drafts.flatMap(a => a.measurements.map(value => {
          const source = equipment.get(a.source_equipment_id)?.name;
          const state = !source ? '원천 미지정' : !value.address_ready ? '읽기 설정 확인 필요' :
            a.config_matches ? '설정 적용됨' : '설정 검토 필요';
          return { a, value, source, state };
        }));
        function render() {
          const key = search.value.trim().toLowerCase();
          const visible = rows.filter(({ a, value, source }) =>
            (!filter.value || !a.config_matches) && [a.name, value.label, source].join(' ').toLowerCase().includes(key));
          list.replaceChildren(...visible.map(({ a, value, source, state }) =>
            h('li', null, PC.factoryLink(PC.measureName(value) + ' · ' + a.name,
              PC.assetLink(a.id, factory) + '&value=' + encodeURIComponent(value.name)),
            h('p', { class: 'studio-hint' }, (source || '읽을 장치 미지정') + ' · ' + state))));
          if (!visible.length) list.append(h('li', null, rows.length ? '조건에 맞는 값이 없습니다.' : '등록된 측정값이 없습니다.'));
        }
        const chooser = h('select', { 'aria-label': '값을 추가할 설비' }, h('option', { value: '' }, '설비 선택'),
          PC.equipmentOptions(workspace.assets));
        const open = btn('설비의 측정값 열기', { kind: 'primary', disabled: true, onclick: async () => {
          open.disabled = true;
          try { await PC.openFactoryConnection(factory, chooser.value); }
          catch (error) { status.textContent = error.message; }
          finally { open.disabled = !chooser.value; }
        } });
        chooser.onchange = () => { open.disabled = !chooser.value; };
        page.append(workspace.assets.length ? h('div', { class: 'factory-actions' }, PC.optionSearch(chooser,'설비 경로 · 형번 검색'), chooser, open) :
          PC.factoryLink('첫 설비 등록', PC.factoryPath('#/studio?action=add', factory), 'primary'),
          h('div', { class: 'portfolio-toolbar' }, search, filter), list);
        render();
      } catch (error) {
        status.textContent = error.message;
        page.append(btn('다시 시도', { onclick: event => { event.currentTarget.remove(); load(); } }));
      }
    }
    let cleanup;
    load();
    return () => cleanup?.();
  }
  window.PAGES.connections = main => factoryWork(main, false);
  window.PAGES.collection = main => factoryWork(main, true);
})();

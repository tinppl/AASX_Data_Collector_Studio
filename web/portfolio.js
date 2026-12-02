'use strict';
/* Local multi-factory delivery portfolio. All customer content uses PC.h. */
(function () {
  const { h, btn, api, toast, openModal } = PC;
  const stages = { inquiry: '상담 접수', survey: '현장 조사', design: '연결 설계', commissioning: '현장 검증', operation: '운영', hold: '보류' };
  const link = (label, href, kind = '') => h('a', { href, class: 'btn ' + kind }, label);
  PC.assetLink = (id, factory) => PC.factoryPath('#/studio?asset=' + encodeURIComponent(id), factory);

  window.PAGES.portfolio = function (main, { studioMode = false } = {}) {
    const factoryId = PC.factoryId();
    const scoped = path => PC.factoryPath(path, factoryId);
    let factory = null;
    let active = true, data = null, search = '', stage = '', selected = new URLSearchParams(location.hash.split('?')[1] || '').get('process');
    const root = h('div', { class: 'studio portfolio' });
    const content = h('div');
    const metrics = h('div', { class: 'portfolio-metrics' });
    const searchInput = h('input', { type: 'search', placeholder: '고객 · 공장 · 공정 검색', 'aria-label': '프로젝트 검색', oninput: e => { search = e.target.value; render(); } });
    const stageInput = h('select', { 'aria-label': '진행 단계 필터', onchange: e => { stage = e.target.value; render(); } }, h('option', { value: '' }, '모든 진행 단계'),
      Object.entries(stages).map(([v, l]) => h('option', { value: v }, l)));
    if (factoryId) {
      root.append(h('header', { class: 'factory-head' }, h('h1', null, '기존 연결 기록'),
        link('공장 데이터 연결', scoped('#/connections'), 'primary')),
      h('div', { class: 'portfolio-toolbar' }, searchInput, stageInput), content);
    } else root.append(h('div', { class: 'studio-topline' }, h('span', null, studioMode ? 'AASX STUDIO / ASSET LIBRARY' : 'FACTORY AUTOMATION / PROJECTS'), h('span', { class: 'studio-chip' }, '로컬 작업 공간')),
      h('section', { class: 'portfolio-hero' }, h('div', null, h('span', { class: 'studio-eyebrow' }, studioMode ? '설비별 AASX 작성 · 업로드 · 연결 준비' : '고객의 공정에서, 연결 가능한 설비까지'),
        h('h1', null, studioMode ? 'AASX 스튜디오' : '공장별 자동화 프로젝트'),
        h('p', null, studioMode ? '아래 공정에서 설비를 선택해 AASX를 작성하거나 가져오세요.' : '상담부터 설비 구성, AASX 작성과 수집 준비까지.', h('br'),
          studioMode ? '처음이라면 프로젝트 등록 → 설비 추가 순서로 시작하세요.' : '새 공장의 작업도 독립된 프로젝트로 관리하세요.')),
        h('div', { class: 'portfolio-hero-actions' }, studioMode ? null : link('설비 자산 열기', '#/studio'),
          btn('프로젝트 등록', { kind: studioMode ? 'primary' : '', icon: 'plus', onclick: () => editProcess() }))), metrics,
      h('div', { class: 'portfolio-toolbar' }, searchInput, stageInput, btn('새로고침', { icon: 'refresh', onclick: load })), content,
      h('p', { class: 'portfolio-footnote' }, '프로젝트의 진행 단계는 담당자가 관리합니다. 입력 준비·설정 추가 상태는 실제 장치 연결이나 현장 검증 완료를 뜻하지 않습니다.'));
    main.append(root);

    async function load() {
      try {
        const [result, workspace] = await Promise.all([
          api('GET', scoped('/api/platform/processes')),
          factoryId ? api('GET', scoped('/api/assets/workspace')) : null
        ]);
        if (!active) return;
        factory = workspace?.factory || null; data = result; render();
        const requested = new URLSearchParams(location.hash.split('?')[1]).get('process');
        if (requested && !result.processes.some(item => item.id === requested)) {
          if (!factoryId) {
            const owner = await api('GET', '/api/platform/location?kind=process&id=' + encodeURIComponent(requested)).catch(() => null);
            if (!active) return;
            if (owner?.factory_id) { location.replace(PC.factoryPath(location.hash, owner.factory_id)); return; }
          }
          content.prepend(h('p', { role: 'alert' }, '이 공장에서 지정한 프로젝트를 찾을 수 없습니다.'));
        }
      }
      catch (e) { if (active) content.replaceChildren(h('div', { class: 'studio-note amber', role: 'alert' }, e.message), btn('다시 시도', { onclick: load })); }
    }
    function editProcess(process = null) {
      if (factoryId && !factory) return;
      const fields = {};
      function field(key, label, attrs = {}) {
        const id = 'process-' + key;
        const control = h(key === 'objective' ? 'textarea' : 'input', { id, value: process?.[key] || '', ...attrs });
        fields[key] = control;
        return h('div', { class: 'studio-field' }, h('label', { for: id }, label), control);
      }
      fields.stage = h('select', { id: 'process-stage', value: process?.stage || 'inquiry' }, Object.entries(stages).map(([value, label]) => h('option', { value }, label)));
      const error = h('div', { role: 'alert' });
      const submit = btn(process ? '변경 저장' : '프로젝트 만들기', { kind: 'primary', onclick: async () => {
        submit.disabled = true;
        try {
          const values = Object.fromEntries(Object.entries(fields).map(([key, input]) => [key, input.value]));
          const result = process ? await api('PUT', scoped('/api/platform/process?id=' + encodeURIComponent(process.id)), { process: values, revision: process.revision }) : await api('POST', scoped('/api/platform/processes'), values);
          selected = result.id;
          modal.close();
          if (active) {
            history.replaceState(null, '', scoped('#/processes?process=' + encodeURIComponent(selected)));
            await load(); toast('프로젝트를 저장했습니다.');
          }
        } catch (e) { error.textContent = e.message; submit.disabled = false; }
      } });
      const modal = openModal({ title: process ? '수주 프로젝트 수정' : '새 공정 프로젝트', size: 'wide', body: [
        factory ? h('p', { class: 'studio-hint' }, factory.company + ' / ' + factory.name) : null,
        h('div', { class: 'studio-grid portfolio-form' },
          factory ? null : field('customer', '고객사 *', { maxlength: 200, placeholder: '고객사 이름' }),
          factory ? null : field('factory', '공장 / 사업장 *', { maxlength: 200, placeholder: '예: 안산 2공장' }),
          field('name', '공정 / 프로젝트 이름 *', { maxlength: 200, placeholder: '예: 열처리 라인 온도 모니터링' }), field('owner', '담당자', { maxlength: 200 }), field('due_date', '목표일', { type: 'date' }),
          h('div', { class: 'studio-field' }, h('label', { for: 'process-stage' }, '진행 단계'), fields.stage)),
        field('objective', '요청 사항 / 구축 목표', { rows: 4, maxlength: 2000, placeholder: '수집할 값, 기존 장비, 현장 요구 사항을 기록하세요.' }), error],
        footer: [btn('취소', { onclick: () => modal.close() }), submit] });
    }
    async function addAsset(process) {
      if (factoryId) {
        const list = h('div', null, h('p', { role: 'status' }, '공장 자산을 불러오는 중…'));
        const modal = openModal({ title: '공장 자산에서 선택', body: list });
        try {
          const { assets } = await api('GET', scoped('/api/assets/workspace'));
          if (!list.isConnected || !active) return;
          const error = h('p', { role: 'alert' }), options = h('div', { class: 'factory-list' });
          const search = h('input', { type: 'search', 'aria-label': '공장 자산 검색', placeholder: '설비 이름·종류·위치', oninput: draw });
          async function choose(item, control) {
            list.inert = true; error.textContent = '';
            try {
              const draft = await api('POST', scoped('/api/platform/assets'), { process_id: process.id, equipment_id: item.id });
              modal.close();
              if (active) location.hash = PC.assetLink(draft.id, factoryId);
            } catch (e) { error.textContent = e.message; }
            finally { list.inert = false; if (control.isConnected) control.focus(); }
          }
          function draw() {
            const rows = assets.filter(item => [item.name, item.kind, item.fields.location].join(' ').toLowerCase().includes(search.value.trim().toLowerCase()));
            options.replaceChildren(...rows.map(item => h('p', null, btn([item.name, item.kind, item.fields.location || item.id.slice(-6)].join(' · '),
              { onclick: e => choose(item, e.currentTarget) }))));
            if (!rows.length) options.append(h('p', null, assets.length ? '조건에 맞는 설비가 없습니다.' : '이 공장에 등록된 설비가 없습니다.'));
          }
          list.replaceChildren(assets.length ? search : null, options, error,
            h('a', { class: 'btn', href: scoped('#/studio?action=add&attach=' + encodeURIComponent(process.id)), onclick: () => modal.close() }, '새 설비 등록'));
          draw();
        } catch (e) { list.replaceChildren(h('p', { role: 'alert' }, e.message)); }
        return;
      }
      const name = h('input', { id: 'new-asset-name', placeholder: '예: 열처리로 1호기 PLC', maxlength: 200 });
      const error = h('p', { role: 'alert' });
      const submit = btn('설비 등록 및 AASX 작성', { kind: 'primary', onclick: async () => {
        submit.disabled = true;
        try {
          const asset = await api('POST', '/api/platform/assets', { process_id: process.id, name: name.value });
          modal.close(); location.hash = PC.assetLink(asset.id);
        } catch (e) { error.textContent = e.message; submit.disabled = false; }
      } });
      const modal = openModal({ title: process.name + ' · 설비 추가', body: [h('p', { class: 'studio-hint' }, '설비마다 AASX를 작성하거나 기존 파일을 가져올 수 있습니다.'),
        h('div', { class: 'studio-field' }, h('label', { for: 'new-asset-name' }, '설비 이름 *'), name), error], footer: [btn('취소', { onclick: () => modal.close() }), submit] });
      name.focus();
    }
    async function assignProject(process) {
      const body = h('div', null, h('p', { role: 'status' }, '공장 목록을 불러오는 중…'));
      const modal = openModal({ title: '프로젝트의 공장 지정', body });
      try {
        const { factories } = await api('GET', '/api/assets/factories');
        if (!body.isConnected) return;
        const target = h('select', null, h('option', { value: '' }, '공장을 선택하세요'),
          factories.map(item => h('option', { value: item.id }, item.company + ' / ' + item.name)));
        const error = h('p', { role: 'alert' });
        body.replaceChildren(h('label', { class: 'studio-field' }, '대상 공장', target),
          h('p', { class: 'studio-hint' }, '연결된 자산이 있다면 자산 대장에서 같은 공장을 먼저 지정하세요.'),
          error, btn('공장 지정', { kind: 'primary', onclick: async event => {
            const button = event.currentTarget;
            if (!target.value) { error.textContent = '공장을 선택하세요.'; return; }
            button.disabled = true;
            try {
              await api('POST', '/api/platform/assign?id=' + encodeURIComponent(process.id),
                { target_factory: target.value, revision: process.revision });
              modal.close(); location.hash = PC.factoryPath('#/processes?process=' + encodeURIComponent(process.id), target.value);
            } catch (e) { error.textContent = e.message; button.disabled = false; }
          } }), factories.length ? null : link('공장 등록', '#/factories'));
      } catch (e) { body.replaceChildren(h('p', { role: 'alert' }, e.message)); }
    }
    function render() {
      if (!active || !data) return;
      const processes = data.processes;
      const assets = processes.flatMap(p => p.assets);
      metrics.replaceChildren(...[['전체 프로젝트', processes.length], ['연결 설계·검증', processes.filter(p => ['design', 'commissioning'].includes(p.stage)).length],
        ['등록 설비', assets.length], ['수집 설정 추가', assets.filter(a => a.configured).length]].map(([label, n]) => h('div', null, h('span', null, label), h('strong', null, n))));
      const filtered = processes.filter(p => (!stage || p.stage === stage) && [p.customer, p.factory, p.name].join(' ').toLowerCase().includes(search.toLowerCase()));
      content.replaceChildren();
      if (!filtered.length) {
        if (factoryId) {
          content.append(h('section', { class: 'portfolio-empty compact' },
            h('h2', null, processes.length ? '조건에 맞는 프로젝트가 없습니다' : '등록된 프로젝트가 없습니다'),
            processes.length ? btn('필터 지우기', { onclick: () => {
              search = ''; stage = ''; searchInput.value = ''; stageInput.value = ''; render();
            } }) : link('공장 데이터 연결', scoped('#/connections'), 'primary')));
          return;
        }
        content.append(h('section', { class: 'portfolio-empty' }, h('span', { class: 'studio-eyebrow' }, processes.length ? 'NO MATCHES' : 'YOUR FIRST PROJECT'),
          h('h2', null, processes.length ? '조건에 맞는 프로젝트가 없습니다' : studioMode ? 'AASX를 작성할 공정부터 등록하세요' : '다른 공장의 첫 공정을 등록하세요'),
          h('p', null, '고객·공장·공정을 등록한 뒤 설비를 추가하면, 설비별 AASX와 연결 준비를 관리할 수 있습니다.'),
          btn(processes.length ? '필터 초기화' : '첫 프로젝트 등록', { kind: 'primary', onclick: () => {
            if (processes.length) { search = ''; stage = ''; searchInput.value = ''; stageInput.value = ''; render(); } else editProcess();
          } })));
        return;
      }
      if (!filtered.some(p => p.id === selected)) selected = filtered[0].id;
      const list = h('div', { class: 'portfolio-list', 'aria-label': '프로젝트 목록' });
      filtered.forEach(p => list.append(h('button', { type: 'button', class: 'portfolio-project' + (p.id === selected ? ' selected' : ''), 'aria-pressed': p.id === selected, onclick: () => {
        selected = p.id;
        history.replaceState(null, '', scoped('#/processes?process=' + encodeURIComponent(selected)));
        render();
      } },
        h('span', { class: 'portfolio-project-meta' }, p.customer + ' / ' + p.factory), h('strong', null, p.name),
        h('span', { class: 'portfolio-project-bottom' }, h('span', { class: 'studio-chip' }, stages[p.stage]), h('span', null, `설비 ${p.assets.length}개`)))));
      const process = filtered.find(p => p.id === selected);
      content.append(h('div', { class: 'portfolio-layout' }, list, studioMode ? studioDetail(process) : detail(process)));
    }
    function studioDetail(p) {
      const panel = h('section', { class: 'portfolio-detail' },
        h('div', { class: 'portfolio-detail-head' }, h('div', null, h('p', { class: 'studio-eyebrow' }, p.customer + ' / ' + p.factory), h('h2', null, p.name)),
          btn('설비 추가', { kind: 'primary', icon: 'plus', onclick: () => addAsset(p) })),
        h('p', { class: 'portfolio-objective' }, '설비별로 초안과 업로드 원본이 저장됩니다. 설비를 열면 정보 작성·파일 가져오기·장비 검토·AASX 다운로드를 할 수 있습니다.'));
      if (!p.assets.length) panel.append(h('div', { class: 'portfolio-empty compact' }, h('h3', null, '첫 설비의 AASX를 만들어보세요'),
        h('p', null, '설비를 추가하면 4단계 작성 화면과 파일 업로드 영역이 열립니다.'), btn('설비 추가하고 시작', { kind: 'primary', onclick: () => addAsset(p) })));
      p.assets.forEach(a => panel.append(h('article', { class: 'portfolio-asset' }, h('div', null, h('h3', null, a.name),
        h('p', { class: 'studio-hint' }, a.source ? '보관 원본: ' + a.source.filename : '저장된 설비 초안 · AASX를 만들거나 가져올 수 있습니다.'),
        h('span', { class: 'studio-chip' + (a.can_export ? '' : ' amber') }, a.can_export ? 'AASX 생성 가능' : '설비 정보 작성 중')),
        link('AASX 작성·가져오기 →', PC.assetLink(a.id), 'primary'))));
      return panel;
    }
    function detail(p) {
      const all = p.assets;
      if (factoryId) {
        return h('section', { class: 'portfolio-detail' },
          h('div', { class: 'factory-head' }, h('h2', null, p.name),
            btn('프로젝트 수정', { onclick: () => editProcess(p) })),
          h('div', { class: 'portfolio-facts' }, h('span', null, stages[p.stage]), h('span', null, '담당 ' + (p.owner || '미지정')),
            h('span', null, '목표일 ' + (p.due_date || '미정'))),
          p.objective ? h('p', null, p.objective) : null,
          h('div', { class: 'portfolio-section-head' }, h('h3', null, '저장된 연결')),
          all.length ? all.map(a => h('article', { class: 'portfolio-asset' },
            h('div', null, h('h4', null, a.name),
              h('p', { class: 'studio-hint' }, '수집할 값 ' + a.tags + '개 · ' +
                (a.source_equipment_id ? '읽을 장치 지정됨' : '읽을 장치 미지정')),
              h('p', { class: 'studio-hint' }, (a.configured ? (a.config_matches ? '수집 설정 적용됨' : '수집 설정 재검토') :
                a.can_apply ? '읽기 설정 검토 가능' : '읽기 설정 확인 필요') + ' · 현장 확인 기록 없음')),
            link(a.tags ? '연결 이어가기' : '보고 싶은 값 추가', PC.assetLink(a.id, factoryId)))) :
            h('p', { class: 'studio-hint' }, '이 기록에는 저장된 연결이 없습니다.'));
      }
      const jobs = all.filter(a => a.configured && a.config_matches).map(a => a.job);
      const panel = h('section', { class: 'portfolio-detail' },
        h('div', { class: 'portfolio-detail-head' }, h('div', null, h('p', { class: 'studio-eyebrow' }, p.customer + ' / ' + p.factory), h('h2', null, p.name)),
          h('div', { class: 'factory-actions' }, btn('프로젝트 수정', { size: 'sm', onclick: () => editProcess(p) }),
            btn('공장 소속 지정', { size: 'sm', onclick: () => assignProject(p) }))),
        h('div', { class: 'portfolio-facts' }, h('span', { class: 'studio-chip' }, stages[p.stage]), h('span', null, '담당 ' + (p.owner || '미지정')), h('span', null, '목표일 ' + (p.due_date || '미정'))),
        h('p', { class: 'portfolio-objective' }, p.objective || '프로젝트 수정에서 고객의 요청 사항과 구축 목표를 기록하세요.'),
        h('div', { class: 'portfolio-flow' }, ['수주·현장 조사', '설비·AASX 등록', '장비 구성 검토', '매핑·설정 추가', '현장 검증·수집'].map((name, i) => h('div', null, h('small', null, String(i + 1).padStart(2, '0')), h('span', null, name)))),
        h('div', { class: 'portfolio-section-head' }, h('h3', null, '공정 설비'), btn('설비 추가', { kind: 'primary', icon: 'plus', onclick: () => addAsset(p) })));
      if (!all.length) panel.append(h('div', { class: 'portfolio-empty compact' }, h('h3', null, '연결할 설비를 추가하세요'), h('p', null, '기존 AASX를 가져오거나 서비스에서 새 파일을 작성할 수 있습니다.'), btn('첫 설비 추가', { onclick: () => addAsset(p) })));
      all.forEach(a => panel.append(h('article', { class: 'portfolio-asset' }, h('div', null, h('h4', null, a.name),
        h('p', { class: 'studio-hint' }, `신호 ${a.tags}개 · ` + (a.source ? '업로드 원본 보관됨' : '서비스에서 작성 중')),
        h('div', { class: 'portfolio-asset-states' }, h('span', { class: 'studio-chip' + (a.can_export ? '' : ' amber') }, a.can_export ? '파일 생성 가능' : '기본 정보 필요'),
          h('span', { class: 'studio-chip' + (a.can_apply ? '' : ' amber') }, a.can_apply ? '매핑 입력 준비' : '매핑 확인 필요'),
          a.configured ? h('span', { class: 'studio-chip' + (a.config_matches ? '' : ' amber') }, a.config_matches ? '수집 설정 있음' : '설정과 초안 재검토') : null)),
        link('작성·업로드·검토 →', PC.assetLink(a.id)))));
      const recommendations = h('details', { class: 'portfolio-consult', open: true }, h('summary', null, '프로젝트 장비 컨설팅 · ' + all.length + '개 설비 기준'),
        h('p', { class: 'studio-hint' }, '입력된 신호와 연결 조건에 따른 검토 목록입니다. 설비별 후보 수량이며 공동 사용·최종 견적은 현장 조사 후 결정하세요.'));
      if (!all.length) recommendations.append(h('p', { class: 'studio-hint' }, '설비의 연결 방식과 신호 수를 입력하면 장비 검토 목록을 제공합니다.'));
      all.forEach(a => a.recommendations.forEach(rec => recommendations.append(h('article', { class: 'portfolio-rec' },
        h('div', { class: 'portfolio-section-head' }, h('strong', null, a.name + ' · ' + rec.product), h('span', { class: 'studio-chip amber' }, rec.status)),
        h('p', null, rec.reason), h('ul', null, rec.verify.map(v => h('li', null, v))),
        h('a', { href: rec.source, target: '_blank', rel: 'noopener noreferrer', class: 'studio-link' }, '제조사 자료 ↗')))));
      panel.append(recommendations, h('div', { class: 'portfolio-collector' }, h('div', null, h('h3', null, '현장 수집'),
        h('p', { class: 'studio-hint' }, '이 서버에서 접근 가능한 장치만 연결됩니다. 원격 공장은 현장 네트워크 연결 또는 별도 수집 에이전트가 필요합니다.')),
        h('div', { class: 'portfolio-collector-actions' }, link('장치 연결 확인', '#/devices'), btn('이 공정 수집 준비', { disabled: !jobs.length, onclick: () => PC.openStart(jobs) }))),
        h('p', { class: 'studio-hint' }, '초안과 일치하는 수집 설정이 있는 설비만 시작 창에서 선택됩니다. 연결 테스트와 실제 값 대조는 별도로 진행하세요.'));
      return panel;
    }
    load();
    return () => { active = false; };
  };
})();

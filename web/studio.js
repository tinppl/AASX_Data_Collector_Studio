'use strict';
/* A guided local workspace. All imported text is rendered through PC.h. */
(function () {
  const { h, btn, icon, api, toast, confirmBox, openModal, loadCfg } = PC;
  const steps = ['설비 정보', '연결 방식', '수집할 신호', '검토·활용'];
  const protocols = { unknown: '아직 모르겠어요', modbus_tcp: 'Modbus TCP', xgt: 'LS XGT 전용 (FEnet)', serial: '시리얼 (RS-232/485)', opcua: 'OPC UA' };
  let rememberedStep = 0;

  window.PAGES.studio = function (main) {
    const assetId = new URLSearchParams(location.hash.split('?')[1] || '').get('asset');
    if (!assetId) {
      return window.PAGES.equipment(main);
    }
    const factory = PC.factoryId();
    const scoped = path => PC.factoryPath(path, factory);
    const scopedPath = name => scoped('/api/platform/' + name + '?id=' + encodeURIComponent(assetId));
    const labels = factory ? ['설비 정보', '읽을 장치', '보고 싶은 값', '검토·활용'] : steps;
    let processInfo = null, sourceInfo = null, equipmentId = null, sources = [], sourceId = '';
    let active = true, project, revision, saving = null, timer, step = rememberedStep;
    let importResult = null, importEpoch = 0, report = null, reportEpoch = 0;
    let dirty = false;
    const saveText = h('span', { class: 'studio-save', role: 'status' }, '초안 불러오는 중…');
    const body = h('div', { class: 'studio-body' });
    const workspace = h('section', { class: 'studio-card' }, body);
    const aside = h('aside', { class: 'studio-aside', 'aria-label': '설비 요약과 도움말' });
    const stepper = h('nav', { class: 'studio-steps', 'aria-label': '설비 등록 단계' });
    const root = h('div', { class: 'studio' + (factory ? ' studio-factory-connection' : '') });
    main.append(root);

    function note(text, kind = '') { return h('div', { class: 'studio-note ' + kind }, text); }
    function title(kicker, name, description) {
      return h('div', { class: 'studio-section-head' }, factory ? null : h('span', { class: 'studio-eyebrow' }, kicker), h('h2', { tabindex: '-1' }, name), h('p', null, description));
    }
    function changed() {
      dirty = true; report = null; reportEpoch++;
      body.querySelectorAll('.studio-reading').forEach(node => { node.textContent = ''; });
      saveText.textContent = '변경 사항 저장 대기';
      clearTimeout(timer);
      timer = setTimeout(() => save().catch(() => {}), 700);
      renderAside();
    }
    async function save() {
      clearTimeout(timer);
      if (saving) { await saving; if (dirty) return save(); return; }
      if (!dirty) return;
      const snapshot = JSON.stringify({ project, ...(factory ? { source_equipment_id: sourceId } : {}) });
      saveText.textContent = '저장 중…';
      saving = api('PUT', scopedPath('asset'), { ...JSON.parse(snapshot), revision }).then(doc => {
        revision = doc.revision;
        dirty = JSON.stringify({ project, ...(factory ? { source_equipment_id: sourceId } : {}) }) !== snapshot;
        if (active) saveText.textContent = dirty ? '변경 사항 저장 대기' : '이 PC에 자동 저장됨';
      }).catch(e => {
        if (active) { saveText.textContent = '저장 실패 · 다시 저장을 눌러주세요'; toast(e.message, 'bad'); }
        throw e;
      }).finally(() => { saving = null; });
      await saving;
      if (dirty) return save();
    }
    function input(group, key, label, hint, options = {}) {
      const id = 'aas-' + key;
      const attrs = { id, value: project[group][key], ...options, oninput: e => {
        project[group][key] = options.type === 'number' ? (e.target.value === '' ? null : Number(e.target.value)) : e.target.value;
        changed();
      } };
      const control = h('input', attrs);
      if (hint) control.setAttribute('aria-describedby', id + '-hint');
      return h('div', { class: 'studio-field' }, h('label', { for: id }, label), control,
        hint ? h('p', { id: id + '-hint', class: 'studio-hint' }, hint) : null);
    }
    function select(key, label, choices, hint) {
      const control = h('select', { id: 'aas-' + key, value: project.connection[key], onchange: e => {
        const prev = project.connection[key];
        project.connection[key] = e.target.value;
        if (key === 'protocol' && prev !== e.target.value) {
          project.connection.port = e.target.value === 'xgt' ? 2004 : 502;
          // Existing signal addresses require a deliberate review after a protocol change.
          if (e.target.value === 'xgt') project.tags.forEach(t => { t.word_order = 'little'; });
          changed(); render();
        } else changed();
      } }, Object.entries(choices).map(([value, name]) => h('option', { value }, name)));
      return h('div', { class: 'studio-field' }, h('label', { for: 'aas-' + key }, label), control, hint ? h('p', { class: 'studio-hint' }, hint) : null);
    }
    function go(next) {
      history.replaceState({...history.state,studioStep:next},''); step = next; rememberedStep = next; render();
      body.querySelector('h2')?.focus();
    }
    function renderAside() {
      if (!project || !active) return;
      const c = project.connection, a = project.asset;
      aside.replaceChildren(
        h('div', { class: 'studio-mini-head' }, h('span', { class: 'studio-eyebrow' }, 'ASSET PREVIEW'), h('span', { class: 'studio-chip' }, '초안')),
        h('div', { class: 'studio-asset-icon' }, icon('devices', 28), h('span', null, 'AAS')),
        h('h3', null, a.name || '새로운 설비'),
        h('p', { class: 'studio-meta' }, [a.manufacturer, a.model].filter(Boolean).join(' / ') || '설비 정보를 채워주세요'),
        h('dl', { class: 'studio-summary' },
          h('div', null, h('dt', null, factory ? '읽을 장치' : '연결'), h('dd', null, factory ? (sources.find(item => item.id === sourceId)?.name || '미지정') : (protocols[c.protocol] || '미확인'))),
          h('div', null, h('dt', null, '신호'), h('dd', null, project.tags.length + '개')),
          h('div', null, h('dt', null, '저장 주기'), h('dd', null, c.period_ms + ' ms')),
          h('div', null, h('dt', null, '현장 검증'), h('dd', { class: 'studio-amber' }, '진행 전'))),
        h('div', { class: 'studio-boundary' }, h('strong', null, '어디까지 자동화되나요?'),
          h('p', null, '입력한 정보를 파일과 수집 설정으로 연결합니다. 실제 주소·배선·값은 현장에서 한 번 확인해야 합니다.')),
        h('a', { href: '#/devices', class: 'studio-link' }, '기존 장치 확인하기 ', '↗'));
    }
    function footer() {
      const sequence = factory ? [0, 2, 1, 3] : [0, 1, 2, 3];
      const index = sequence.indexOf(step);
      const next = sequence[index + 1];
      return h('div', { class: 'studio-footer' }, index ? btn('이전', { onclick: () => go(sequence[index - 1]) }) : h('span'),
        h('span', { class: 'studio-hint' }, `${index + 1} / 4 단계`),
        next !== undefined ? btn(labels[next], { kind: 'primary', onclick: () => go(next) }) : null);
    }
    function render() {
      if (!active || !project) return;
      root.classList.toggle('studio-working', step > 0 || !!project.asset.name);
      stepper.replaceChildren(...(factory ? [0, 2, 1, 3] : [0, 1, 2, 3]).map((i, index) => h('button', {
        type: 'button', class: 'studio-step' + (i === step ? ' current' : ''),
        'aria-current': i === step ? 'step' : null, onclick: () => go(i)
      }, h('span', { class: 'studio-step-num' }, String(index + 1).padStart(2, '0')), h('span', null, labels[i]))));
      body.replaceChildren();
      if (step === 0) renderIdentity();
      if (step === 1) renderConnection();
      if (step === 2) renderSignals();
      if (step === 3) renderReview();
      body.append(footer()); renderAside();
    }
    function renderIdentity() {
      if (equipmentId) {
        body.append(title('', project.asset.name, '설비 기본 정보는 설비 자산에서 관리합니다. 이 공정의 연결 방식과 신호를 입력하세요.'),
          h('a', { href: scoped('#/studio?equipment=' + encodeURIComponent(equipmentId) + '&tab=' + encodeURIComponent('기본 정보')), class: 'btn' }, '설비 기본 정보 열기'));
        return;
      }
      body.append(title('01 / IDENTIFY', '어떤 설비를 연결할까요?', '명판에 있는 정보부터 시작하세요. 어려운 AAS 구조는 서비스가 정리합니다.'),
        h('div', { class: 'studio-grid' },
          input('asset', 'name', '설비 이름 *', '현장에서 부르는 이름을 사용해도 좋습니다.', { placeholder: '예: 1라인 냉각수 유량계', maxlength: 120 }),
          input('asset', 'location', '설치 위치', null, { placeholder: '예: A동 / 생산 1라인' }),
          input('asset', 'manufacturer', '제조사 *', null, { placeholder: '예: LS ELECTRIC' }),
          input('asset', 'model', '모델명 *', '명판에 적힌 정확한 형번을 입력하세요.', { placeholder: '장비·CPU 모델명' }),
          input('asset', 'serial', '일련번호', '같은 모델의 다른 설비를 구분하는 번호입니다.', { placeholder: '예: SN-2026-001' }),
          input('asset', 'purpose', '활용 목적', null, { placeholder: '예: 유량 이상 감지, 가동률 분석' })),
        h('details', { class: 'studio-details' }, h('summary', null, '고유 식별자 · 자동 생성됨'),
          h('p', { class: 'studio-hint' }, '한 설비의 식별자는 계속 유지하세요. 외부 시스템의 식별자가 있다면 바꿀 수 있습니다.'),
          input('asset', 'asset_id', '설비 ID', null), input('asset', 'aas_id', 'AAS ID', null)),
        note('✦ 필수 정보가 준비되면 연결 설정을 모두 마치기 전에도 AASX를 만들 수 있습니다.'));
      renderExtensions();
    }
    function renderExtensions() {
      const ext = project.extensions || (project.extensions = {});
      const groups = {
        technical: ['기술 사양', { name: '항목명', value: '값', value_type: '자료형', unit: '단위', semantic_id: '의미 IRI', definition: '정의' }],
        concepts: ['개념 설명', { id: '고유 IRI', name: '개념명', definition: '정의', unit: '단위' }],
        relations: ['공정·설비 관계', { name: '관계명', source: '출발 설비 IRI', target: '도착 설비 IRI', kind: '관계 종류 (예: feeds)' }],
        operations: ['운영·제어 기능 설명', { name: '기능명', kind: '종류 (interval/event/cycle/control)', trigger: '조건·신호', description: '상세 설명 · 실행되지 않음' }],
        consultation: ['장비 컨설팅 기록', { equipment: '장비 후보', quantity: '검토 수량', reason: '필요 이유', evidence: '제조사 출처·근거', status: '검토 상태' }]
      };
      body.append(h('div', { class: 'studio-divider' }), h('h3', null, 'AASX에 담을 추가 정보'),
        note('기술 사양·문서·관계·컨설팅은 앱 정의 서브모델로 내보냅니다. 기능 설명을 입력해도 장치를 제어하지 않습니다.'));
      const plate = ext.nameplate || {};
      const plateBody = h('div', { class: 'studio-grid' });
      Object.entries({manufacturer_name:'제조사 명칭',product_designation:'제품 명칭',order_code:'제조사 주문 코드',street:'제조사 도로명 주소',city:'도시',country:'국가',zip_code:'우편번호'}).forEach(([k,label]) => {
        plateBody.append(h('div', {class:'studio-field'},h('label',null,label),h('input',{value:plate[k] || '', 'aria-label':label,oninput:e=>{ext.nameplate=plate;plate[k]=e.target.value;changed();}})));
      });
      body.append(h('details',{class:'studio-details'},h('summary',null,'명판 확장 초안'),
        h('p',{class:'studio-hint'},'IDTA 02006-3-0의 추가 필수 정보를 수집하는 초안입니다. 공식 AddressInformation 드롭인과 카디널리티 검증은 아직 완료되지 않았습니다.'),plateBody));
      Object.entries(groups).forEach(([section, [label, fields]]) => {
        const box = h('details', {class:'studio-details'}, h('summary',null,label));
        (ext[section] || []).forEach((row,i) => {
          const grid = h('div',{class:'studio-grid studio-signal'});
          Object.entries(fields).forEach(([key, title]) => {
            const control = key === 'value_type' ? h('select', {value:row[key] || 'xs:string','aria-label':label+' '+title,onchange:e=>{row[key]=e.target.value;changed();}}, ['xs:string','xs:double','xs:integer','xs:boolean','xs:anyURI'].map(v=>h('option',{value:v},v))) :
              h('input',{value:row[key] || '',maxlength:2000,'aria-label':label+' '+title,oninput:e=>{row[key]=e.target.value;changed();}});
            grid.append(h('div',{class:'studio-field'},h('label',null,title),control));
          });
          grid.append(btn('항목 삭제',{onclick:()=>{ext[section].splice(i,1);changed();render();}})); box.append(grid);
        });
        box.append(btn(label+' 추가',{disabled:(ext[section] || []).length>=50,onclick:()=>{
          (ext[section] || (ext[section]=[])).push(Object.fromEntries(Object.keys(fields).map(k=>[k,k==='value_type'?'xs:string':''])));changed();render();
        }}));body.append(box);
      });
      const documents = h('details',{class:'studio-details'},h('summary',null,'첨부 문서 · 합계 512KB'));
      (ext.documents || []).forEach((d,i)=>documents.append(h('div',{class:'studio-actions'},h('span',null,d.name),btn('첨부 삭제',{onclick:()=>{ext.documents.splice(i,1);changed();render();}}))));
      documents.append(h('input',{type:'file',accept:'.pdf,.png,.jpg,.jpeg,.txt,.csv,.json','aria-label':'AASX에 포함할 문서 선택',onchange:async e=>{
        const file=e.target.files[0];if(!file)return;
        if(file.size>512*1024)return toast('첨부 문서는 합계 512KB 이하여야 합니다.','bad');
        const types={pdf:'application/pdf',png:'image/png',jpg:'image/jpeg',jpeg:'image/jpeg',txt:'text/plain',csv:'text/csv',json:'application/json'};
        const type=types[file.name.split('.').pop().toLowerCase()];if(!type)return toast('지원하지 않는 첨부 형식입니다.','bad');
        const content=await new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(String(r.result).split(',')[1]);r.onerror=reject;r.readAsDataURL(file);});
        if(!active)return;
        if((ext.documents || []).reduce((sum,d)=>sum+atob(d.content).length,0)+file.size>512*1024)return toast('첨부 합계는 512KB 이하여야 합니다.','bad');
        (ext.documents || (ext.documents=[])).push({name:file.name,content_type:type,content});changed();render();
      }})); body.append(documents);
    }
    function renderConnection() {
      if (factory) {
        const control = h('select', { id: 'aas-source', value: sourceId, onchange: async event => {
          const selection = event.currentTarget.value;
          const hasMapping = project.connection.host || project.tags.some(tag => tag.address);
          if (hasMapping && !await confirmBox('읽을 장치를 바꾸면 기존 IP·읽기 주소와 자료형을 다시 확인해야 합니다. 값 이름과 단위는 유지합니다.',
            { title: '읽을 장치 바꾸기', ok: '장치 바꾸기' })) {
            control.value = sourceId; render(); return;
          }
          if (!active) return;
          sourceId = selection;
          if (hasMapping) {
            project.connection = { ...project.connection, host: '', protocol: 'unknown', ethernet: 'unknown' };
            project.tags.forEach(tag => { tag.address = ''; tag.type = ''; tag.factor = 1; tag.offset = 0; });
          }
          changed(); render();
          body.querySelector('#aas-source')?.focus();
        } }, h('option', { value: '' }, '아직 모름'),
        sourceId && !sources.some(item => item.id === sourceId)
          ? h('option', { value: sourceId, disabled: true }, '등록 장치를 다시 선택하세요') : null,
        PC.equipmentOptions(sources));
        body.append(title('02 / CONNECT', '어디에서 읽나요?', '이 설비의 값을 읽어오는 장치를 고르세요. 현장 확인 전에는 미지정으로 저장할 수 있습니다.'),
          h('div', { class: 'studio-field' }, h('label', { for: 'aas-source' }, '읽을 장치'), PC.optionSearch(control,'장치 경로 · 형번 검색'), control));
        if (!sources.some(item => item.id === sourceId)) return;
      }
      if (!factory) body.append(title('02 / CONNECT', '데이터가 오는 경로를 정해요',
        '확실하지 않은 항목은 ‘아직 모르겠어요’로 두세요. 필요한 확인 사항을 정리해드립니다.'));
      body.append(h('div', { class: 'studio-grid' },
          select('protocol', '장치 통신 방식', protocols, '현재 수집 지원: Modbus TCP, LS XGT 전용 프로토콜'),
          select('ethernet', '장치에 사용할 Ethernet 연결이 있나요?', { unknown: '확인 필요', yes: '있어요', no: '없어요' }),
          input('connection', 'host', '장치 IP / 호스트 주소', '파일을 올리거나 저장해도 장치에 자동으로 접속하지 않습니다.', { placeholder: '예: 192.168.0.10', spellcheck: 'false' }),
          input('connection', 'port', '포트', 'Modbus TCP 기본 502 · LS XGT 기본 2004', { type: 'number', min: 1, max: 65535, step: 1 }),
          factory && project.connection.protocol !== 'modbus_tcp' ? null :
            input('connection', 'unit', 'Modbus 국번 (Unit ID)', '현장 장치 설정을 확인하세요.', { type: 'number', min: 0, max: 255, step: 1 }),
          input('connection', 'period_ms', '수집 주기 (ms)', '1000ms = 1초. 실제 성능은 장치와 신호 수에 따라 달라집니다.', { type: 'number', min: 100, max: 3600000, step: 100 })),
        h('div', { class: 'studio-divider' }), h('h3', null, '추가 장비가 필요한지도 살펴볼게요'),
        h('p', { class: 'studio-hint', style: { margin: '8px 0 18px' } }, '이미 PLC에 들어오는 값은 기존 장치를 먼저 활용합니다. 센서를 직접 연결할 때만 입력 모듈을 검토하세요.'),
        h('div', { class: 'studio-grid' },
          select('signal', '현장에서 확보할 신호', { unknown: '확인 필요', plc: 'PLC 내부 값', '4-20ma': '4–20mA 전류', '0-10v': '0–10V 전압', rtd: 'RTD 온도 센서', thermocouple: '열전대 온도 센서', digital: '디지털 접점 / 펄스' }),
          input('connection', 'channels', '직접 연결할 신호 수', '모듈의 최소 입력 채널 수를 산정하는 데 사용합니다.', { type: 'number', min: 1, max: 1024, step: 1 })),
        note('통신 방식을 바꾸면 기본 포트가 바뀝니다. 이미 입력한 신호 주소와 워드 순서도 함께 확인하세요.', 'amber'));
    }
    function newTag() {
      if (factory) return { name: 'Value_' + crypto.randomUUID().replaceAll('-', ''), label: '', address: '', type: '', unit: '',
        area: 'holding', word_order: project.connection.protocol === 'xgt' ? 'little' : 'big', factor: 1, offset: 0, semantic_id: '' };
      return { name: '', address: '', type: 'u16', unit: '', area: 'holding', word_order: project.connection.protocol === 'xgt' ? 'little' : 'big', factor: 1, offset: 0, semantic_id: '' };
    }
    function renderSignals() {
      body.append(title('03 / MAP', factory ? '어떤 값을 보고 싶나요?' : '읽을 신호를 매핑하세요',
        factory ? '설비에서 보고 싶은 값을 먼저 기록하세요. 주소와 자료형은 나중에 확인해도 됩니다.' : '주소와 자료형은 장비 매뉴얼을 확인한 뒤 입력하세요.'));
      const xgt = project.connection.protocol === 'xgt';
      const hasSource = !factory || sources.some(item => item.id === sourceId);
      if (!factory) body.append(note(xgt ? '주소 예: %DW100 = D영역 100번 워드 · %MX10 = M영역 비트. 32비트 값은 워드 2개를 사용합니다.' :
        '주소 예: 40001 = Holding 0번. 원시 주소 0을 입력할 때는 영역을 지정하세요. 32비트 값은 워드 2개를 사용합니다.'));
      const list = h('div', { class: 'studio-signals' });
      project.tags.forEach((t, i) => {
        function signalInput(key, label, attrs = {}) {
          const id = `signal-${i}-${key}`;
          return h('div', { class: 'studio-field' }, h('label', { for: id }, label), h('input', { id, value: t[key], ...attrs, oninput: e => {
            t[key] = attrs.type === 'number' ? (e.target.value === '' ? null : Number(e.target.value)) : e.target.value; changed();
          } }));
        }
        function signalSelect(key, label, choices) {
          const id = `signal-${i}-${key}`;
          return h('div', { class: 'studio-field' }, h('label', { for: id }, label), h('select', { id, value: t[key], onchange: e => { t[key] = e.target.value; changed(); } },
            (factory && key === 'type' ? [['', '아직 모름']] : []).concat(Object.entries(choices)).map(([value, name]) => h('option', { value }, name))));
        }
        const reading = h('p', { role: 'status', class: 'studio-reading studio-hint' });
        list.append(h('section', { class: 'studio-signal', 'data-value': t.name },
          h('div', { class: 'studio-signal-head' }, h('h3', null, t.label || t.name || '새 값'),
            btn('삭제', { size: 'sm', icon: 'trash', onclick: () => { project.tags.splice(i, 1); changed(); render(); } })),
          h('div', { class: 'studio-grid signal-grid' }, signalInput(factory && 'label' in t ? 'label' : 'name', factory && 'label' in t ? '값 이름' : '신호 이름 *',
            { placeholder: factory ? '예: 온도' : '예: FlowRate', maxlength: factory ? 100 : 64 }),
            hasSource ? signalInput('address', '읽기 주소', { placeholder: xgt ? '예: %DW100' : '예: 40001' }) : null,
            hasSource ? signalSelect('type', '자료형', { u16: 'u16 · 16비트 양의 정수', i16: 'i16 · 16비트 정수', u32: 'u32 · 32비트 양의 정수', i32: 'i32 · 32비트 정수', f32: 'f32 · 실수', bool: 'bool · 켜짐/꺼짐' }) : null,
            signalInput('unit', '단위', { placeholder: '예: L/min, °C' })),
          hasSource ? h('details', { class: 'studio-details' }, h('summary', null, '주소 영역 · 워드 순서 · 스케일 · 의미 식별자'),
            h('div', { class: 'studio-grid' }, signalSelect('area', 'Modbus 영역 (원시 주소용)', { holding: 'Holding register', input: 'Input register', coil: 'Coil', discrete: 'Discrete input' }),
              signalSelect('word_order', '32비트 워드 순서', { big: '상위 워드 먼저 (big)', little: '하위 워드 먼저 (little)' }),
              signalInput('factor', '배율 (공학값 = 원시값 × 배율 + 보정)', { type: 'number', step: 'any' }), signalInput('offset', '보정값', { type: 'number', step: 'any' })),
            signalInput('semantic_id', '의미 식별자 (IRI, 선택)', { placeholder: '관리하는 urn:… / https://… 식별자' })) : null,
          factory && hasSource && t.address && t.type ? h('div', { class: 'factory-actions' },
            btn('이 값 한 번 읽기', { onclick: async event => {
              const button = event.currentTarget;
              button.disabled = true;
              reading.textContent = '값을 읽는 중…';
              try {
                await save();
                const readRevision = revision;
                const result = await api('POST', scopedPath('read'), { revision: readRevision, tag: t.name });
                if (dirty || readRevision !== revision) return;
                reading.textContent = result.ok ?
                  [result.value, t.unit, '· 품질 ' + result.quality, '· ' + new Date().toLocaleTimeString('ko-KR')].filter(Boolean).join(' ') :
                  '읽기 실패 · ' + result.message;
              } catch (error) { reading.textContent = error.message; }
              finally { button.disabled = false; }
            } }), reading) : null));
      });
      body.append(list);
      if (!project.tags.length) body.append(h('p', { class: 'studio-hint' }, '예를 들어 온도, 유량, 가동 상태를 기록할 수 있습니다.'));
      body.append(btn(factory ? '보고 싶은 값 추가' : '신호 추가', { icon: 'plus', disabled: project.tags.length >= 100, onclick: () => {
        project.tags.push(newTag()); changed(); render(); body.querySelector(`#signal-${project.tags.length - 1}-${factory ? 'label' : 'name'}`)?.focus();
      } }), factory ? null : h('p', { class: 'studio-hint', style: { marginTop: '12px' } }, '신호 이름은 영문자로 시작하는 영문·숫자·밑줄 조합입니다. 한 번에 최대 100개를 등록합니다.'));
    }
    function renderReview() {
      body.append(title('04 / REVIEW', '확인하고, 다음 단계로 연결하세요', '파일 생성과 현장 수집 준비를 따로 점검합니다. 누락된 정보는 정확히 짚어드립니다.'));
      const results = h('div', { 'aria-live': 'polite' }, note('설비 정보와 매핑을 점검하고 있습니다…'));
      body.append(results);
      body.append(btn('AASX 내부 JSON 구조 보기', {icon:'eye',onclick:async()=>{
        try { includeProjectContext(); const model=await api('POST','/api/aas/model',{project});
          const modal=openModal({title:'현재 AASX의 AAS · 서브모델 · 개념 설명',size:'wide',body:[h('p',null,'문서 원본은 패키지 안에 별도 파일로 저장됩니다. 아래는 AAS 모델입니다.'),h('pre',{class:'studio-code',tabindex:0},JSON.stringify(model,null,2))],footer:[btn('닫기',{onclick:()=>modal.close()})]});
        }catch(e){toast(e.message,'bad');}
      }}));
      const epoch = ++reportEpoch;
      api('POST', '/api/aas/assess', { project }).then(data => {
        if (!active || step !== 3 || epoch !== reportEpoch) return;
        report = data;
        results.replaceChildren(...[
          factory && !sources.some(item => item.id === sourceId) ? h('p', null, '읽을 장치 확인 필요 ',
            btn('장치 선택', { onclick: () => { go(1); body.querySelector('#aas-source')?.focus(); } })) : null,
          h('div', { class: 'studio-checks' }, data.checks.map(c => h('div', { class: 'studio-check' + (c.ok ? ' ok' : '') },
            h('span', null, c.ok ? '✓' : '○'), h('strong', null, c.label), h('small', null, c.ok ? '입력 확인' : '확인 필요')))),
          data.issues.length ? h('section', { class: 'studio-issues' }, h('h3', null, '완성도를 높이려면'), ...data.issues.map(issue => {
            const target = issue.field.startsWith('asset.') ? 0 : issue.field.startsWith('connection.') ? 1 : 2;
            return h('div', { class: 'studio-issue' }, h('span', { class: 'studio-chip ' + (issue.level === 'error' ? 'red' : 'amber') }, { error: '파일 필수', blocker: '수집 필수', warning: '권장' }[issue.level]),
              h('div', null, h('strong', null, issue.message), h('p', null, issue.action)), btn('수정', { size: 'sm', onclick: () => {
                go(target);
                const [, tagIndex, key] = issue.field.split('.');
                const field = key === 'name' && factory && project.tags[tagIndex]?.label !== undefined ? 'label' : key || 'address';
                const id = issue.field.startsWith('tags.') ? '#signal-' + tagIndex + '-' + field : '#aas-' + tagIndex;
                body.querySelector(id)?.focus();
              } }));
          })) : note('입력과 수집 매핑이 준비되었습니다. 실제 장비의 연결과 값은 적용 후 테스트하세요.'),
          h('section', { class: 'studio-recommendations' }, h('h3', null, '장비 구성 제안'), h('p', { class: 'studio-hint' }, '조건에 따른 검토 후보입니다. 구매 가능 여부와 가격은 제공하지 않습니다.'),
            btn('현재 제안을 AASX 컨설팅 기록에 추가', {onclick:()=>{
              const ext=project.extensions || (project.extensions={});const rows=ext.consultation || (ext.consultation=[]);
              data.recommendations.forEach(r=>{const row={equipment:r.product,quantity:r.quantity===undefined?'':String(r.quantity),reason:r.reason,evidence:r.source,status:r.status};
                if(rows.length<50&&!rows.some(old=>JSON.stringify(old)===JSON.stringify(row)))rows.push(row);});
              changed();toast('컨설팅 기록에 추가했습니다. 설비 정보 단계에서 수정할 수 있습니다.');
            }}),
            ...data.recommendations.map(rec => h('article', { class: 'studio-recommendation' },
              h('div', { class: 'studio-signal-head' }, h('span', { class: 'studio-eyebrow' }, rec.title), h('span', { class: 'studio-chip amber' }, rec.status)),
              h('h4', null, rec.product), h('p', null, rec.reason), h('ul', null, rec.verify.map(t => h('li', null, t))),
              h('a', { href: rec.source, target: '_blank', rel: 'noopener noreferrer', class: 'studio-link' }, '제조사 자료 확인 ↗')))),
          h('div', { class: 'studio-actions' },
            h('div', null, h('strong', null, 'AASX 파일 만들기'), h('p', { class: 'studio-hint' }, data.can_export ? '설비 정보 전달과 내부 연결 초안 백업을 구분해 선택하세요.' : '설비 기본 정보의 오류를 먼저 수정하세요.')),
            h('div',null,
              equipmentId ? h('a',{class:'btn primary',href:scoped('#/studio?equipment='+encodeURIComponent(equipmentId)+'&export=1'),onclick:e=>{PC.exportOrigin=e.currentTarget.hash;}},'AASX 내보내기') : null,
              h('details',null,h('summary',null,'내부용 · 연결 초안 백업'),
                h('p',null,'IP, 신호 주소, 고객 정보와 첨부를 포함한 초안 전체를 담습니다. 외부 전달 전에 확인하세요.'),
                btn('연결 초안 다운로드 (AASX)', { disabled: !data.can_export, onclick: download })))),
          h('div', { class: 'studio-actions' },
            h('div', null, h('strong', null, '이 수집기에 설정 추가'), h('p', { class: 'studio-hint' },
              data.can_apply ? '장치 1개와 신호·주기 작업을 미리 확인합니다.' : '위의 수집 필수 항목과 입력 오류를 확인하세요.')),
            btn('적용 내용 미리보기', { icon: 'eye', disabled: !data.can_apply ||
              (factory && !sources.some(item => item.id === sourceId)), onclick: previewApply })),
          h('p', { class: 'studio-validation' }, data.notice, ' 파일은 앱 정의 서브모델을 사용합니다.')].filter(Boolean));
      }).catch(e => { if (active && epoch === reportEpoch) results.replaceChildren(note(e.message, 'amber'), btn('입력 수정하기', { onclick: () => go(0) })); });
    }
    async function download(e) {
      const button = e.currentTarget; button.disabled = true;
      try {
        includeProjectContext();
        await save();
        const res = await fetch('/api/aas/export', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'plc-collector' }, body: JSON.stringify({ project }) });
        if (!res.ok) throw new Error((await res.json()).error || '파일을 만들지 못했습니다.');
        const url = URL.createObjectURL(await res.blob());
        const a = h('a', { href: url, download: (project.asset.name.replace(/[^\w가-힣.-]/g, '_') || 'asset') + '.aasx' });
        document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 10000);
        toast('AASX 파일을 만들었습니다. 다운로드 폴더를 확인하세요.');
      } catch (err) { toast(err.message, 'bad'); }
      finally { button.disabled = false; }
    }
    function includeProjectContext() {
      if (!processInfo) return;
      const ext = project.extensions || (project.extensions = {});
      const context = {customer:processInfo.customer,factory:processInfo.factory,process:processInfo.name,
        owner:processInfo.owner,due_date:processInfo.due_date,stage:processInfo.stage,objective:processInfo.objective};
      if (JSON.stringify(ext.project) !== JSON.stringify(context)) { ext.project=context; changed(); }
    }
    async function previewApply() {
      try {
        await save();
        const snapshot = JSON.parse(JSON.stringify(project));
        const plannedRevision = revision;
        const plan = await api('POST', scopedPath('plan'), { revision: plannedRevision });
        const errors = h('div', { role: 'alert' });
        const apply = btn('설정 추가', { kind: 'primary', disabled: !plan.can_apply, onclick: async () => {
          apply.disabled = true;
          try {
            await api('POST', scopedPath('apply'), { revision: plannedRevision, config_revision: plan.config_revision });
            await loadCfg(); modal.close();
            const success = openModal({ title: '수집 설정을 적용했습니다',
              body: h('p', null, factory ? '측정값에서 한 번 읽고 결과를 확인하세요.' : '장치와 변수에서 값을 확인하세요.'),
              footer: [factory ? btn('측정값에서 확인', { kind: 'primary', onclick: () => { success.close(); go(2); } }) :
                h('a', { href: '#/devices', class: 'btn primary', onclick: () => success.close() }, '장치 확인하기')] });
          } catch (err) { errors.replaceChildren(note(err.message, 'amber')); apply.disabled = false; }
        } });
        const modal = openModal({ title: '수집 설정 추가 미리보기', size: 'wide', body: [
          note('설정 저장만 수행합니다. 연결 테스트와 수집 시작은 별도로 실행하세요.'),
          h('p', { style: { margin: '16px 0' } }, `장치 ${plan.summary.devices}개 · 신호 ${plan.summary.tags}개 · 작업 ${plan.summary.jobs}개 추가`),
          plan.conflicts.length ? note('이미 같은 설비의 항목이 있습니다. 중복 적용할 수 없습니다: ' + plan.conflicts.join(', '), 'amber') : null,
          h('dl', { class: 'studio-summary' },
            h('div', null, h('dt', null, '읽을 장치'), h('dd', null, sources.find(item => item.id === sourceId)?.name || snapshot.asset.name)),
            h('div', null, h('dt', null, '접속 경로'), h('dd', null, `${protocols[snapshot.connection.protocol]} · ${snapshot.connection.host}:${snapshot.connection.port}`)),
            h('div', null, h('dt', null, '수집 주기'), h('dd', null, snapshot.connection.period_ms + ' ms'))),
          h('ul', { class: 'studio-plan-signals' }, snapshot.tags.map(t => h('li', null, h('strong', null, t.label || t.name), h('span', null, `${t.address} · ${t.type} · ${t.unit || '단위 없음'}`)))),
          h('details', { class: 'studio-details' }, h('summary', null, '생성될 설정 원문 보기'),
            h('pre', { class: 'studio-code', tabindex: 0 }, JSON.stringify(plan.additions, null, 2))), errors],
          footer: [btn('닫기', { onclick: () => modal.close() }), apply] });
      } catch (e) { toast(e.message, 'bad'); }
    }
    const importBox = h('div', { class: 'studio-import-result', 'aria-live': 'polite' });
    const fileInput = h('input', { type: 'file', accept: '.aasx,.json', id: 'aas-upload', class: 'studio-file-input', onchange: e => inspectFile(e.target.files[0]) });
    async function inspectFile(file) {
      if (!file) return;
      const epoch = ++importEpoch; importResult = null;
      if (file.size > 3 * 1024 * 1024) { importBox.replaceChildren(note('파일 크기는 3MB 이하여야 합니다.', 'amber')); return; }
      importBox.replaceChildren(note('패키지 구조와 수집 프로필을 읽고 있습니다…'));
      try {
        const content = await new Promise((resolve, reject) => {
          const reader = new FileReader(); reader.onload = () => resolve(String(reader.result).split(',')[1]); reader.onerror = () => reject(new Error('파일을 읽지 못했습니다.')); reader.readAsDataURL(file);
        });
        const result = await api('POST', '/api/aas/import', { filename: file.name, content });
        if (!active || epoch !== importEpoch) return;
        importResult = result;
        const shellChoice = h('select', { 'aria-label': '매핑할 설비 선택' }, result.shells.map(s => h('option', { value: s.id }, s.name)));
        importBox.replaceChildren(h('div', { class: 'studio-import-heading' }, h('strong', null, result.filename),
          h('span', { class: 'studio-chip' }, 'AAS ' + result.shells.length + ' · 서브모델 ' + result.submodels.length)),
          h('p', null, result.message), h('p', { class: 'studio-hint' }, result.validation),
          h('details', { class: 'studio-details' }, h('summary', null, '파일 구성과 SHA-256 확인'),
            h('ul', null, result.submodels.map(s => h('li', null, s.name))), h('code', { class: 'studio-hash' }, result.sha256)),
          result.project ? btn('매핑을 초안으로 가져오기', { icon: 'upload', onclick: async () => {
            if (await confirmBox('현재 초안을 업로드한 설비 정보와 매핑으로 바꿉니다. 적용 전 검토 화면에서 수정할 수 있습니다.', { title: '초안 가져오기', ok: '가져오기' })) {
              await acceptImport(file.name, content, null, 3);
            }
          } }) : h('div', { class: 'studio-manual-import' }, shellChoice, btn('선택한 설비 직접 매핑', { onclick: async () => {
            if (!await confirmBox('선택한 AAS의 고유 식별자와 이름을 초안으로 가져옵니다. 제조사·모델·통신 주소는 직접 입력해야 합니다. 현재 초안을 바꿉니다.', { title: '외부 설비 가져오기', ok: '매핑 시작' })) return;
            await acceptImport(file.name, content, shellChoice.value, 0);
          } })));
      } catch (e) { if (active && epoch === importEpoch) importBox.replaceChildren(note(e.message, 'amber')); }
      finally { fileInput.value = ''; }
    }
    async function acceptImport(filename, content, shellId, nextStep) {
      root.inert = true;
      try {
        await save();
        const doc = await api('POST', scopedPath('import'), { filename, content, shell_id: shellId, revision });
        if (!active) return;
        project = doc.project; revision = doc.revision; sourceInfo = doc.source; dirty = false;
        importBox.replaceChildren(note('원본 파일과 설비 초안을 저장했습니다. 매핑을 검토하세요.'));
        saveText.textContent = '파일과 초안 저장됨'; renderContext(); go(nextStep);
      } catch (e) { toast(e.message, 'bad'); }
      finally { root.inert = false; }
    }
    const context = h('section', { class: 'portfolio-context', 'aria-label': '현재 공정과 원본 파일' });
    function renderContext() {
      if (!processInfo) return;
      const children = [h('div', null,
        equipmentId ? h('a', { href: scoped('#/studio?equipment=' + encodeURIComponent(equipmentId) + '&tab=' + encodeURIComponent('통신·신호')), class: 'studio-link' }, '← 설비 상세 · ' + project.asset.name) : null,
        h('a', { href: factory ? scoped('#/connections') : scoped('#/processes?process=' + encodeURIComponent(processInfo.id)), class: 'studio-link' },
          factory ? '← 공장 데이터 연결' : '← ' + processInfo.name),
        sourceInfo ? h('p', null, '보관 원본 · ' + sourceInfo.filename) : null),
        sourceInfo ? h('a', { href: scopedPath('source'), class: 'btn', download: sourceInfo.filename }, '업로드 원본 다운로드') : null];
      context.replaceChildren(...children.filter(Boolean));
    }
    async function example() {
      if (dirty || project.asset.name || project.tags.length) {
        if (!await confirmBox('현재 초안을 가상 FC-5000 예제로 바꿉니다. 필요한 초안은 AASX로 다운로드한 뒤 진행하세요.', { title: '예제 불러오기', ok: '예제 사용' })) return;
      }
      const uuid = () => 'urn:uuid:' + crypto.randomUUID();
      project = { schema_version: 1,
        asset: { name: '1라인 냉각수 유량계', manufacturer: '데모 제조사', model: 'FC-5000 (가상)', serial: 'DEMO-001', location: 'A동 · 생산 1라인', purpose: '냉각수 유량 모니터링', asset_id: uuid(), aas_id: uuid() },
        connection: { protocol: 'modbus_tcp', host: '127.0.0.1', port: 5023, unit: 1, ethernet: 'yes', signal: 'plc', channels: 1, period_ms: 1000 },
        tags: [{ name: 'FlowRate', address: '40001', type: 'f32', unit: 'L/min', area: 'holding', word_order: 'big', factor: 1, offset: 0, semantic_id: '' }] };
      changed(); go(0); toast('가상 장치 예제입니다. 수집하려면 대시보드에서 데모 장치를 켜세요.');
    }
    async function start() {
      try {
        const [doc, assetDirectory] = await Promise.all([api('GET', scopedPath('asset')),
          factory ? api('GET', scoped('/api/assets/workspace')) : null]);
        if (!active) return;
        project = doc.project; revision = doc.revision;
        equipmentId = doc.equipment_id;
        if (equipmentId) step = history.state?.studioStep ?? (factory ? 2 : 1);
        sources = assetDirectory?.assets || []; sourceId = doc.source_equipment_id || '';
        processInfo = doc.process; sourceInfo = doc.source; renderContext();
        if (doc.equipment_missing) {
          root.append(context, note('연결된 설비 자산을 찾을 수 없습니다. 수집 초안은 저장소에 보관되어 있습니다.', 'amber'));
          return;
        }
        saveText.textContent = doc.updated_at ? '이 PC에 저장된 초안 복원됨' : '새 초안 · 입력하면 자동 저장';
        const upload = h('label', { for: 'aas-upload', class: 'studio-upload-label' }, icon('upload', 17), h('strong', null, 'AASX 파일 가져오기'), h('span', null, '또는 여기에 놓으세요 · AASX / JSON · 최대 3MB'));
        const drop = h('section', { class: 'studio-upload', 'aria-label': '기존 AASX 파일 업로드',
          ondragover: e => { e.preventDefault(); drop.classList.add('dragging'); }, ondragleave: () => drop.classList.remove('dragging'),
          ondrop: e => { e.preventDefault(); drop.classList.remove('dragging'); if (e.dataTransfer.files.length !== 1) { importBox.replaceChildren(note('파일을 한 개씩 올려주세요.', 'amber')); return; } inspectFile(e.dataTransfer.files[0]); }
        }, fileInput, upload, importBox);
        root.append(...[context, h('div', { class: 'studio-topline' }, h('span', null, equipmentId ? '' : 'WORKSPACE / DIGITAL TWIN'), h('div', { class: 'studio-save-group' }, saveText,
          btn('다시 저장', { size: 'sm', onclick: () => { dirty = true; save().catch(() => {}); } }))),
          equipmentId ? h('section', { class: 'studio-workspace-head' }, h('h1', null, project.asset.name + ' · 측정값·연결')) :
          h('section', { class: 'studio-hero' }, h('div', null, h('span', { class: 'studio-eyebrow' }, '현장의 설비를, 활용할 수 있는 데이터로'),
            h('h1', null, '설비의 디지털 전환, ', h('br'), h('span', null, 'AASX 하나로 시작하세요.')),
            h('p', null, '복잡한 구조 대신 익숙한 설비 정보부터.', h('br'), '파일 생성부터 수집 준비까지 한 흐름으로 연결합니다.'),
            h('div', { class: 'studio-hero-actions' }, btn('예제로 둘러보기', { onclick: example }), h('span', null, '프로그램 설치 추가 없이 · 로컬 작업 공간'))),
            h('div', { class: 'studio-hero-diagram', 'aria-label': '설비 정보를 AASX로 정리하고 수집에 연결하는 흐름' },
              h('div', { class: 'studio-schema-top' }, h('span', null, 'YOUR ASSET'), h('small', null, '01')),
              h('div', { class: 'studio-schema-block' }, icon('plug', 21), h('span', null, '현장의 설비'), h('small', null, 'PLC · SENSOR · I/O')),
              h('div', { class: 'studio-schema-line' }),
              h('div', { class: 'studio-schema-file' }, h('span', null, 'AASX'), h('small', null, '설비 정보 + 수집 프로필'), icon('check', 19)),
              h('div', { class: 'studio-schema-line' }), h('div', { class: 'studio-schema-end' }, h('span', null, '데이터 수집'), h('span', null, '구성 제안')))),
          equipmentId ? null : drop, factory && equipmentId ? null :
            h('div', { class: 'studio-workspace-head' }, h('h2', null, equipmentId ? '공정별 연결과 신호' : '설비 등록 워크스페이스'), h('span', null, '입력한 내용은 이 PC에 자동 저장됩니다')),
          stepper, h('div', { class: 'studio-layout' }, workspace, aside),
          h('div', { class: 'studio-bottomline' }, h('span', null, 'AASX STUDIO / v0.5'), h('span', null, '파일 생성 → 매핑 점검 → 현장 검증 → 수집'))].filter(Boolean));
        render();
        const selectedValue = new URLSearchParams(location.hash.split('?')[1]).get('value');
        if (selectedValue) {
          const row = [...body.querySelectorAll('[data-value]')].find(node => node.dataset.value === selectedValue);
          row?.querySelector('input')?.focus();
        }
      } catch (e) {
        if (!active) return;
        if (!factory) {
          const owner = await api('GET', '/api/platform/location?id=' + encodeURIComponent(assetId)).catch(() => null);
          if (!active) return;
          if (owner?.factory_id) { location.replace(PC.factoryPath(location.hash, owner.factory_id)); return; }
        }
        root.append(note(e.message, 'amber'), btn('다시 불러오기', { onclick: () => { root.replaceChildren(); start(); } }));
      }
    }
    const beforeUnload = e => { if (dirty) { e.preventDefault(); e.returnValue = ''; } };
    const beforeRoute = () => save();
    PC.beforeRoute = beforeRoute;
    window.addEventListener('beforeunload', beforeUnload);
    start();
    return () => { active = false; importEpoch++; reportEpoch++; clearTimeout(timer); if (PC.beforeRoute === beforeRoute) PC.beforeRoute = null; window.removeEventListener('beforeunload', beforeUnload); };
  };
})();

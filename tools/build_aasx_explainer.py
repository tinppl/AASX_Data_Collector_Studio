"""Build an offline HTML guide from the actual nine-asset AASX package."""
import base64
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'data' / 'template02-examples'
PACKAGE = FOLDER / '03_DataMapping_9_Assets.aasx'


def extract():
    with zipfile.ZipFile(PACKAGE) as archive:
        env = json.loads(archive.read('aasx/data.json'))
    shells = env['assetAdministrationShells']
    models = {s['id']: s for s in env['submodels']}
    objects = {s['id']: s for s in shells + env['submodels']}
    owners = {r['keys'][0]['value']: a for a in shells for r in a['submodels']}
    relations = []

    def endpoint(reference):
        keys = reference['keys']
        current = objects[keys[0]['value']]
        owner = current if current['modelType'] == 'AssetAdministrationShell' else owners[current['id']]
        path = [owner['idShort']]
        if current != owner:
            path.append(current['idShort'])
        for key in keys[1:]:
            if current['modelType'] == 'SubmodelElementList':
                current = current['value'][int(key['value'])]
                path[-1] += '[' + key['value'] + ']'
            else:
                current = next(e for e in current.get('submodelElements', current.get('value', []))
                               if e.get('idShort') == key['value'])
                path.append(key['value'])
        return dict(asset=owner['idShort'], path=' → '.join(path),
                    keys=keys, target=current, aasId=owner['id'])

    def add(kind, title, note, source, target, location, raw):
        relations.append(dict(kind=kind, title=title, note=note, source=endpoint(source),
                              target=endpoint(target), location=location, raw=raw))

    for identity, model in models.items():
        owner = owners[identity]
        base = owner['idShort'] + ' → ' + model['idShort']
        items = {e['idShort']: e for e in model['submodelElements']}
        if model['idShort'] == 'AssemblyStructure':
            for i, item in enumerate(items['Mountings']['value']):
                values = {e['idShort']: e for e in item['value']}
                source, target = values['AssemblyReference']['value'], values['ComponentReference']['value']
                add('assembly', 'PLC 세트에 속한 ' + endpoint(target)['asset'],
                    'ComponentReference가 별도 실물 AAS를 가리킵니다. 형번은 이 목록에 복제하지 않습니다. '
                    'ParentMountingReference가 있으면 랙의 장착 기록을 가리킵니다.', source, target,
                    base + f' → Mountings[{i}] → ComponentReference', item)
        if model['idShort'] == 'AssetRelations':
            if 'ControlsMachine' in items:
                obj = items['ControlsMachine']
                add('control', 'CPU가 생산 기계 제어에 참여',
                    '제어 관계입니다. 물리 배선이나 생산 카운터 매핑과 다르며 고장 시 정지를 확정하지 않습니다.',
                    obj['first'], obj['second'], base + ' → ControlsMachine', obj)
            if 'NetworkLinks' in items:
                for i, item in enumerate(items['NetworkLinks']['value']):
                    obj = next(e for e in item['value'] if e['idShort'] == 'ConnectedPorts')
                    add('physical', '포트 연결 ' + str(i + 1),
                        'ConnectedPorts의 first와 second가 각 자산의 특정 포트 요소를 가리킵니다. '
                        '이 선만으로 통신 성공이나 데이터 반영을 뜻하지 않습니다.',
                        obj['first'], obj['second'], base + f' → NetworkLinks[{i}] → ConnectedPorts', obj)
        if model['idShort'] == 'AssetInterfacesMappingConfiguration':
            for i, item in enumerate(items['MappingConfigurations']['value']):
                vals = {e['idShort']: e for e in item['value']}
                target = endpoint(vals['Sink']['value'])
                signal = target['keys'][-2]['value']
                add('mapping', signal + ' → ' + owner['idShort'],
                    'Source는 CPU AID의 읽기 정의, Sink는 대상 자산 OperationalData의 Value입니다. '
                    'Value는 미수집이라 비어 있고 IllustrativeValue만 설명용 값입니다.',
                    vals['Source']['value'], vals['Sink']['value'],
                    base + f' → MappingConfigurations[{i}]', item)
    return dict(assets=[dict(short=a['idShort'], name=a['displayName'][0]['text'], id=a['id'],
                            assetId=a['assetInformation']['globalAssetId'],
                            models=[models[r['keys'][0]['value']]['idShort'] for r in a['submodels']]) for a in shells],
                relations=relations, package=PACKAGE.name,
                sha256=hashlib.sha256(PACKAGE.read_bytes()).hexdigest(),
                packageBase64=base64.b64encode(PACKAGE.read_bytes()).decode())


HTML = r'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PLC AASX 연결 안내 — 전체 9개 자산</title>
<style>
:root{font-family:"Malgun Gothic","Segoe UI",sans-serif;color:#182a32;background:#f5f6f3;line-height:1.65;--accent:#075d62;--muted:#52636b;--line:#ccd5d5}*{box-sizing:border-box}body{margin:0}button,a{touch-action:manipulation}button{font:inherit;cursor:pointer;color:inherit}button:focus-visible,a:focus-visible,summary:focus-visible{outline:3px solid #bf6b12;outline-offset:4px}::selection{background:#cce6df}a{color:var(--accent);text-underline-offset:4px}header,main,footer{max-width:1280px;margin:auto;padding:30px}header{padding-top:48px;border-bottom:1px solid var(--line)}h1{font-size:2rem;line-height:1.3;margin:0 0 14px;letter-spacing:-.025em}h2{font-size:1.3rem;line-height:1.4;margin:0 0 14px}h3{font-size:1rem;margin:23px 0 8px}p{max-width:76ch;margin:8px 0 16px}.muted{color:var(--muted)}.top{display:flex;justify-content:space-between;gap:28px;align-items:flex-start}.download{background:var(--accent);color:white;border:0;border-radius:6px;padding:11px 18px;white-space:nowrap}.download:hover{background:#03484c}.facts{font-size:.88rem;color:var(--muted)}nav{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:22px}nav button{background:transparent;border:1px solid var(--line);border-radius:5px;padding:9px 16px}nav button:hover{background:#e7edeb}nav button[aria-pressed=true]{background:#183c42;color:white;border-color:#183c42}.workspace{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);gap:30px}.diagram{background:#fff;padding:20px;border:1px solid var(--line);border-radius:12px}.legend{font-size:.85rem;margin-bottom:10px;color:var(--muted)}svg{width:100%;height:auto;display:block}svg text{font:15px "Malgun Gothic",sans-serif;fill:#182a32}svg .sub{font-size:11px;fill:#52636b}.node rect{fill:#f2f5f4;stroke:#ccd5d5;stroke-width:1}.node.source rect{fill:#d8eeeb;stroke:#075d62;stroke-width:2}.node.target rect{fill:#fff1d7;stroke:#97600f;stroke-width:2}.node.source.target rect{fill:#d8eeeb;stroke:#97600f;stroke-width:3}#edge{stroke:#075d62;stroke-width:3;fill:none}.list{margin-top:20px;border-top:1px solid var(--line)}.list button{display:block;text-align:left;width:100%;padding:12px 10px;background:transparent;border:0;border-bottom:1px solid var(--line);font-size:.9rem}.list button:hover{background:#eaf1ef}.list button[aria-pressed=true]{background:#d8eeeb;font-weight:bold}.detail{min-width:0}.detail>p{font-size:.94rem}.path{display:block;padding:12px;background:#e9edeb;overflow-wrap:anywhere;line-height:1.8;font-size:.84rem;white-space:pre-wrap}.label{display:block;font-size:.8rem;color:var(--muted);margin:14px 0 5px}.flow{padding:16px 0;border-bottom:1px solid var(--line)}.flow strong{font-size:1rem}pre{overflow:auto;max-height:320px;background:#182a32;color:#ebf4f3;padding:16px;font-size:.8rem;line-height:1.7}details{margin-top:20px}summary{cursor:pointer;color:var(--accent);padding:5px 0}section.reference{margin-top:40px;padding-top:28px;border-top:1px solid var(--line)}.tablewrap{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:.88rem}th,td{padding:12px 10px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}th{background:#e9edeb}td code{overflow-wrap:anywhere}footer{font-size:.82rem;color:var(--muted);padding-top:0}.note{background:#eee9dc;padding:15px 18px;margin-top:25px;font-size:.87rem}.asset-name{font-weight:bold}.asset-id{font-size:.73rem;color:var(--muted);overflow-wrap:anywhere}noscript{display:block;padding:20px}button.assetlink{padding:0;border:0;text-decoration:underline;text-underline-offset:4px;color:var(--accent);background:transparent}.selectedasset{background:#d8eeeb}@media(max-width:850px){.workspace{grid-template-columns:1fr}.top{display:block}.download{margin:10px 0}.diagram{padding:12px}header,main,footer{padding:22px}h1{font-size:1.6rem}}@media print{nav,.download,.list,details{display:none}.workspace{grid-template-columns:1fr}body{background:white}.diagram{break-inside:avoid}}
</style></head><body>
<header><div class="top"><div><h1>PLC AASX, 어디서 연결을 볼까?</h1><p>전체 9개 파일 하나면 앞 단계의 구성을 모두 볼 수 있습니다.<br>아래에서 관계를 선택하고, 오른쪽 경로를 AASX 뷰어에서 펼쳐보세요.</p></div><button class="download" id="download">전체 9개 AASX 받기</button></div><div class="facts">03_DataMapping_9_Assets.aasx · 9개 AAS · 34개 서브모델 · 오프라인 안내</div></header>
<main><noscript>아래 설명은 JavaScript를 켜야 탐색할 수 있습니다. AASX에서 PLC_Set → AssemblyStructure, NetworkSwitch_A → AssetRelations, Machine_A → AssetInterfacesMappingConfiguration을 확인하세요.</noscript>
<nav aria-label="연결 종류"><button data-kind="assembly" aria-pressed="false">장착 관계</button><button data-kind="physical" aria-pressed="false">물리 연결</button><button data-kind="control" aria-pressed="false">제어 관계</button><button data-kind="mapping" aria-pressed="true">데이터 매핑</button></nav>
<div class="workspace"><div><div class="diagram"><h2 id="mapTitle">선택한 연결</h2><div class="legend">초록: 원천 · 황토색: 대상 · 회색: 나머지 자산</div><svg viewBox="0 0 620 370" role="img" aria-labelledby="svgTitle svgDesc"><title id="svgTitle">9개 AAS의 연결</title><desc id="svgDesc">관계를 선택하면 해당하는 두 자산이 강조됩니다.</desc><defs><marker id="arrow" markerWidth="9" markerHeight="9" refX="8" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8" fill="#075d62"/></marker></defs><path id="edge" marker-end="url(#arrow)"/><g id="nodes"></g></svg></div><div class="list" id="relations" aria-label="관계 예제 목록"></div></div>
<article class="detail" aria-live="polite"><h2 id="relationTitle"></h2><p id="explanation"></p><span class="label">AASX에서 이 위치를 펼치세요</span><code class="path" id="location"></code><div class="flow"><span class="label" id="fromLabel">원천</span><strong id="sourceAsset"></strong><code class="path" id="sourcePath"></code><span class="label" id="toLabel">대상</span><strong id="targetAsset"></strong><code class="path" id="targetPath"></code></div><h3>실제 참조를 확인하는 법</h3><p class="muted">같은 이름이 적혀 있어서 연결된 것이 아닙니다. 참조의 <code>keys</code> 안에 있는 ID와 요소 경로가 대상에 일치합니다. 아래에서 파일에 저장된 참조를 직접 확인하세요.</p><details><summary>선택한 관계의 실제 JSON 보기</summary><pre id="raw"></pre></details><details><summary>원천·대상 참조 ID와 경로 보기</summary><pre id="keys"></pre></details><p class="muted" style="font-size:.82rem;margin-top:16px">[0]은 첫 항목입니다. 뷰어에 따라 목록 항목의 표시 이름은 다를 수 있습니다. 위 영문 요소명과 참조 ID를 기준으로 확인하세요.</p></article></div>
<section class="reference"><h2>9개 AAS의 역할</h2><p>이 예제에서 ‘설비’는 생산 기계입니다. 데이터의 대상은 기계뿐 아니라 CPU·I/O·전원·PLC 세트가 될 수 있습니다. 자산 이름을 누르면 해당 자산이 관여하는 관계를 보여줍니다.</p><div class="tablewrap"><table><thead><tr><th>자산</th><th>역할</th><th>주요 서브모델</th></tr></thead><tbody id="assets"></tbody></table></div><p id="assetFeedback" role="status"></p></section>
<section class="reference"><h2>이 예제에서 구분한 것</h2><div class="tablewrap"><table><thead><tr><th>찾는 정보</th><th>볼 위치</th><th>의미</th></tr></thead><tbody><tr><td>CPU 서비스의 실제 통신 경로</td><td>CPU_A → AssetInterfacesDescription → PLCDataService → TransportPortReference</td><td>통신 모듈의 포트를 참조합니다. 물리 포트와 논리 서비스가 구분됩니다.</td></tr><tr><td>수집기를 실행할 호스트</td><td>CollectorGateway_A → CollectorExecutionPlan → MappingReferences</td><td>실행할 매핑들을 참조합니다. 상태는 미실행입니다.</td></tr><tr><td>실제 값과 예시 값</td><td>각 대상 → OperationalData → 신호</td><td>Value는 미수집이라 비어 있습니다. IllustrativeValue는 설명용입니다.</td></tr><tr><td>프로그램 정의와 적용</td><td>CPU_A → SoftwareConfiguration</td><td>SoftwareItems와 Deployments를 따로 관리합니다.</td></tr><tr><td>안내 문서 첨부</td><td>PLC_Set → AssetDocumentation → Documents[0] → Attachment</td><td>패키지 내부에 실제로 들어 있는 안내 TXT입니다.</td></tr></tbody></table></div><div class="note">모든 자산·주소·관계는 가상입니다. AID·AIMC는 개념 설명용 앱 프로필이며 공식 IDTA 템플릿 적합성·실기기 동작은 검증하지 않았습니다. 이 HTML은 AASX의 복사 데이터를 읽어 보여주며, 장치 접속이나 수집을 실행하지 않습니다.</div></section>
</main><footer>원본 AASX SHA-256: <span id="hash"></span><br>동봉한 AASX와 이 안내의 원본 데이터가 일치하는지 확인할 때 사용할 수 있습니다.</footer>
<script id="data" type="application/json">__DATA__</script>
<script>
'use strict';
const D=JSON.parse(document.getElementById('data').textContent), $=id=>document.getElementById(id);
const positions={PLC_Set:[20,20],Rack_A:[225,20],CPU_A:[430,20],CommunicationModule_A:[20,145],InputModule_A:[225,145],PowerModule_A:[430,145],NetworkSwitch_A:[20,270],CollectorGateway_A:[225,270],Machine_A:[430,270]};
const labels={PLC_Set:'PLC 세트',Rack_A:'랙',CPU_A:'CPU',CommunicationModule_A:'통신 모듈',InputModule_A:'I/O 모듈',PowerModule_A:'전원 모듈',NetworkSwitch_A:'스위치',CollectorGateway_A:'수집 게이트웨이',Machine_A:'생산 기계'};
const roles={PLC_Set:'구성·장착 관계 원본, 세트 상태의 대상',Rack_A:'모듈이 장착되는 구조',CPU_A:'프로그램 실행·데이터 서비스 제공·제어',CommunicationModule_A:'서비스가 사용하는 물리 포트',InputModule_A:'CPU를 통해 읽는 채널 상태의 대상',PowerModule_A:'CPU를 통해 읽는 전원 상태의 대상',NetworkSwitch_A:'물리 네트워크 연결 기록 원본',CollectorGateway_A:'읽기·매핑을 수행할 실행기의 호스트',Machine_A:'CPU가 제어하는 기계, 생산량 데이터의 대상'};
const names={assembly:'장착 관계',physical:'물리 연결',control:'제어 관계',mapping:'데이터 매핑'};
const svgNS='http://www.w3.org/2000/svg';
for(const a of D.assets){const [x,y]=positions[a.short],g=document.createElementNS(svgNS,'g');g.setAttribute('class','node');g.dataset.asset=a.short;g.setAttribute('transform',`translate(${x},${y})`);const rect=document.createElementNS(svgNS,'rect');for(const [k,v] of Object.entries({width:170,height:72,rx:7}))rect.setAttribute(k,v);g.append(rect);for(const [text,dy,cls] of [[labels[a.short],28,''],[a.short,50,'sub']]){const t=document.createElementNS(svgNS,'text');t.setAttribute('x',12);t.setAttribute('y',dy);if(cls)t.setAttribute('class',cls);t.textContent=text;g.append(t);}$('nodes').append(g);}
function select(index){const e=D.relations[index];$('relationTitle').textContent=e.title;$('explanation').textContent=e.note;$('location').textContent=e.location;$('sourceAsset').textContent=labels[e.source.asset];$('targetAsset').textContent=labels[e.target.asset];$('sourcePath').textContent=e.source.path;$('targetPath').textContent=e.target.path;$('raw').textContent=JSON.stringify(e.raw,null,2);$('keys').textContent=JSON.stringify({source:e.source.keys,target:e.target.keys},null,2);$('mapTitle').textContent=names[e.kind];$('svgDesc').textContent=labels[e.source.asset]+' 연결 '+labels[e.target.asset];$('fromLabel').textContent=e.kind==='physical'?'포트 A':e.kind==='assembly'?'조립체':'원천';$('toLabel').textContent=e.kind==='physical'?'포트 B':e.kind==='assembly'?'장착된 실물':'대상';document.querySelectorAll('.node').forEach(n=>{n.classList.toggle('source',n.dataset.asset===e.source.asset);n.classList.toggle('target',n.dataset.asset===e.target.asset);});document.querySelectorAll('#relations button').forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.index)===index)));let [ax,ay]=positions[e.source.asset], [bx,by]=positions[e.target.asset];ax+=85;ay+=36;bx+=85;by+=36;let path;if(e.source.asset===e.target.asset){path=`M ${ax-50} ${ay+36} C ${ax-70} ${ay+95},${ax+70} ${ay+95},${ax+50} ${ay+36}`;}else{const dx=bx-ax,dy=by-ay,len=Math.hypot(dx,dy),sx=ax+dx/len*57,sy=ay+dy/len*39,tx=bx-dx/len*65,ty=by-dy/len*43;path=`M ${sx} ${sy} L ${tx} ${ty}`;}$('edge').setAttribute('d',path);}
function showKind(kind,preferred){document.querySelectorAll('nav button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.kind===kind)));$('relations').replaceChildren();let first=-1;D.relations.forEach((e,i)=>{if(e.kind!==kind)return;if(first<0)first=i;const b=document.createElement('button');b.type='button';b.textContent=e.title;b.dataset.index=i;b.setAttribute('aria-pressed','false');b.onclick=()=>select(i);$('relations').append(b);});select(preferred??first);}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>showKind(b.dataset.kind));
for(const a of D.assets){const tr=document.createElement('tr');tr.dataset.asset=a.short;const td=document.createElement('td'),b=document.createElement('button');b.className='assetlink';b.textContent=labels[a.short];b.onclick=()=>{const index=D.relations.findIndex(e=>e.source.asset===a.short||e.target.asset===a.short);if(index<0){$('assetFeedback').textContent=labels[a.short]+'는 상위 랙으로 참조됩니다. PLC_Set → AssemblyStructure → Mountings[0]을 확인하세요.';return;}$('assetFeedback').textContent=labels[a.short]+'가 연결된 '+names[D.relations[index].kind]+'를 표시했습니다.';showKind(D.relations[index].kind,index);document.querySelector('nav').scrollIntoView({behavior:'auto'});};td.append(b);const id=document.createElement('div');id.className='asset-id';id.textContent=a.short;td.append(id);tr.append(td);for(const text of [roles[a.short],a.models.join(' · ')]){const cell=document.createElement('td');cell.textContent=text;tr.append(cell);}$('assets').append(tr);}
$('hash').textContent=D.sha256;
$('download').onclick=()=>{const bytes=Uint8Array.from(atob(D.packageBase64),c=>c.charCodeAt(0)),url=URL.createObjectURL(new Blob([bytes],{type:'application/octet-stream'})),a=document.createElement('a');a.href=url;a.download=D.package;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);};
showKind('mapping');
</script></body></html>'''


def main():
    data = extract()
    payload = json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')
    output = FOLDER / 'PLC_AASX_Connection_Guide.html'
    output.write_text(HTML.replace('__DATA__', payload), encoding='utf-8')
    print(json.dumps({'file': str(output), 'relations': len(data['relations']),
                      'assets': len(data['assets'])}, ensure_ascii=True))


if __name__ == '__main__':
    main()

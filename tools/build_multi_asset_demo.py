"""Build a synthetic multi-AAS inspection package based on the user's profile.

No customer inputs, device access, or executable collector profile are included.
Run: python tools/build_multi_asset_demo.py
"""
from pathlib import Path
import copy
import hashlib
import json
import uuid
import zipfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'multi-asset-demo'
SOURCE = 'https://app.notion.com/p/40fd527ed71981609df7d9fda8e0142e'
NS = uuid.UUID('2f084fd7-8fbb-4f28-9fc0-f8ecc743bd57')
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
AR = 'http://admin-shell.io/aasx/relationships/'
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'


def uid(name):
    return 'urn:uuid:' + str(uuid.uuid5(NS, name))


def prop(name, value, datatype='xs:string'):
    return dict(modelType='Property', idShort=name, valueType=datatype, value=str(value))


def coll(name, children):
    e = dict(modelType='SubmodelElementCollection', value=children)
    if name:
        e['idShort'] = name
    return e


def seq(name, children):
    return dict(modelType='SubmodelElementList', idShort=name,
                typeValueListElement='SubmodelElementCollection', orderRelevant=False, value=children)


def ref(kind, identity, *path):
    return dict(type='ModelReference', keys=[dict(type=kind, value=identity)] +
                [dict(type=t, value=str(v)) for t, v in path])


def relem(name, target):
    return dict(modelType='ReferenceElement', idShort=name, value=target)


def rel(name, first, second):
    return dict(modelType='RelationshipElement', idShort=name, first=first, second=second,
                description=[dict(language='ko', text='가상 시나리오의 관계. 실기기 배선·동작 확인 결과가 아님.')])


def build():
    env = dict(assetAdministrationShells=[], submodels=[])
    shells, models = {}, {}
    names = dict(PLC_Set_A='가상 PLC 세트 A', CommunicationModule_A='가상 통신 모듈 A',
                 NetworkSwitch_A='가상 네트워크 스위치 A', EdgeGateway_A='가상 수집 게이트웨이 A',
                 RemoteIO_A='가상 원격 I/O A', Machine_A='가상 제어 대상 설비 A')
    for key, name in names.items():
        a = dict(modelType='AssetAdministrationShell', id=uid(key + ':aas'), idShort=key,
                 displayName=[dict(language='ko', text=name)],
                 description=[dict(language='ko', text='사용자 템플릿 기반 가상 연결 예제. 실제 제조사·설비·호환성을 나타내지 않음.')],
                 assetInformation=dict(assetKind='Instance', globalAssetId=uid(key + ':asset')), submodels=[])
        shells[key] = a
        env['assetAdministrationShells'].append(a)

    def sm(owner, name, items):
        s = dict(modelType='Submodel', id=uid(owner + ':' + name), idShort=name, kind='Instance',
                 semanticId=dict(type='ExternalReference', keys=[dict(type='GlobalReference',
                     value='urn:plc-collector:demo-profile:0.1:' + name)]), submodelElements=items)
        env['submodels'].append(s)
        shells[owner]['submodels'].append(ref('Submodel', s['id']))
        models[(owner, name)] = s
        return s

    def aref(key):
        return ref('AssetAdministrationShell', shells[key]['id'])

    def ports(owner, ids):
        return sm(owner, 'CommunicationEquipmentDetails', [prop('ProfileVersion', '0.1-demo'),
            prop('ManufacturerStatus', '미확인'), prop('ModelStatus', '미확인'),
            prop('SpecificationStatus', '미조사'), prop('FirmwareStatus', '미확인'),
            seq('Ports', [coll(None, [prop('PortRecordId', uid(owner + ':port:' + p)),
                prop('PortName', p), prop('PhysicalSpecificationStatus', '미확인'),
                prop('SupportedProtocolStatus', '미확인'), prop('ActivationStatus', '미확인'),
                prop('EndpointStatus', '미확인')]) for p in ids])])

    for owner in names:
        sm(owner, 'PLCAssetManagement' if owner == 'PLC_Set_A' else 'AssetManagement', [
            prop('ProfileVersion', '0.1-demo'), prop('AssetName', names[owner]),
            prop('IsSyntheticExample', 'true', 'xs:boolean'), prop('OperationalStatus', '미확인'),
            prop('InstallationStatus', '미확인'), prop('HardwareSurveyStatus', '일부 조사'),
            prop('SoftwareSurveyStatus', '미조사'), prop('DocumentationSurveyStatus', '일부 조사'),
            prop('ProfileRevision', '1', 'xs:integer'), prop('TemplateSource', SOURCE),
            prop('AssemblyScope', 'CPU·통신 모듈·전원·DI·AI·베이스 포함; 외부 스위치·게이트웨이·원격 I/O·설비 제외'
                 if owner == 'PLC_Set_A' else '별도 관리 가상 자산')])

    component_specs = [('Base', '베이스', '베이스·랙'), ('CPU', 'CPU', 'CPU'),
                       ('Communication', '통신 모듈', '통신'), ('Power', '전원', '전원'),
                       ('DI', '디지털 입력', 'DI'), ('AI', '아날로그 입력', 'AI')]
    components = []
    comp_sm_id = uid('PLC_Set_A:PLCComponentDetails')
    def cref(i):
        return ref('Submodel', comp_sm_id, ('SubmodelElementList', 'Components'),
                   ('SubmodelElementCollection', i))

    for i, (key, name, role) in enumerate(component_specs):
        items = [prop('ComponentRecordId', uid('PLC_Set_A:component:' + key)),
                 prop('ComponentName', name + ' (가상)'), coll('Roles', [prop('Role1', role)]),
                 coll('ProductIdentification', [prop('ManufacturerStatus', '미확인'),
                     prop('ModelStatus', '미확인'), prop('SerialStatus', '미확인')]),
                 coll('Mounting', [prop('State', '미확인'), prop('SlotStatus', '미확인'),
                     prop('InstallationPeriodStatus', '미확인')]),
                 prop('BuiltInFeaturesSurveyStatus', '미조사'),
                 coll('TypeSpecificDetails', [prop('SpecificationStatus', '미확인'),
                     prop('CompatibilityStatus', '미검토')])]
        if i:
            items.append(relem('ParentComponentReference', cref(0)))
        if key == 'Communication':
            items.append(relem('IndependentAssetReference', aref('CommunicationModule_A')))
        components.append(coll(None, items))
    sm('PLC_Set_A', 'PLCComponentDetails', [prop('ProfileVersion', '0.1-demo'), seq('Components', components)])

    for owner, pp in [('CommunicationModule_A', ['ETH1']), ('NetworkSwitch_A', ['P1', 'P2', 'P3']),
                      ('EdgeGateway_A', ['LAN1']), ('RemoteIO_A', ['NET1'])]:
        ports(owner, pp)
    sm('CommunicationModule_A', 'ComponentMembership', [relem('ParentPLC', aref('PLC_Set_A')),
        relem('ComponentRecord', cref(2)), prop('IdentityRule', 'PLC 구성품 기록과 동일한 가상 실물을 독립 관리하는 예제')])

    def pref(owner, index):
        return ref('Submodel', models[(owner, 'CommunicationEquipmentDetails')]['id'],
                   ('SubmodelElementList', 'Ports'), ('SubmodelElementCollection', index))

    links = []
    for i, (a, ai, b, bi) in enumerate([
            ('CommunicationModule_A', 0, 'NetworkSwitch_A', 0),
            ('EdgeGateway_A', 0, 'NetworkSwitch_A', 1),
            ('RemoteIO_A', 0, 'NetworkSwitch_A', 2)]):
        links.append(coll(None, [prop('ConnectionRecordId', uid('link:' + str(i))),
            prop('ConnectionKind', 'physical-network-link'), rel('ConnectedPorts', pref(a, ai), pref(b, bi)),
            prop('ScenarioStatus', '가상 설계 예제'), prop('CableStatus', '미확인'),
            prop('PhysicalVerificationStatus', '미확인')]))
    topology = sm('PLC_Set_A', 'SystemTopology', [prop('ProfileVersion', '0.1-demo'),
        prop('RelationshipVocabulary', '앱 정의 관계; 공식 IDTA 계층/인터페이스 템플릿 아님'),
        seq('NetworkLinks', links),
        rel('PLCControlsMachine', aref('PLC_Set_A'), aref('Machine_A')),
        rel('PLCHasRemoteIOConnection', aref('PLC_Set_A'), aref('RemoteIO_A')),
        prop('ControlRelationshipStatus', '가상 설계 예제 / 현장 미확인')])
    for owner in names:
        if owner != 'PLC_Set_A':
            # One shared submodel, referenced by every participating AAS.
            shells[owner]['submodels'].append(ref('Submodel', topology['id']))
    sm('EdgeGateway_A', 'CollectionIntent', [prop('ExecutionStatus', '설명만 / 실행 설정 없음'),
        relem('IntendedPLC', aref('PLC_Set_A')), relem('IntendedModule', aref('CommunicationModule_A')),
        prop('IntendedDirection', '게이트웨이에서 PLC 데이터 읽기'), prop('ProtocolStatus', '미확인'),
        prop('TagMappingStatus', '미작성'), prop('CommunicationTestStatus', '미실시')])
    sm('RemoteIO_A', 'RemoteIOConfiguration', [prop('ManagementBoundary', 'PLC 세트 외부의 독립 관리 자산'),
        prop('ChannelSurveyStatus', '미조사'), prop('SignalTypeStatus', '미확인')])

    # Reuse the user's actual AID 1.1 / AIMC 2.0 structure, not an invented lookalike.
    # Copy only the interface/mapping and time-series metadata; no recorded samples.
    source = next((ROOT / 'data' / 'plc-template-examples').glob('02*.aasx'))
    with zipfile.ZipFile(source) as archive:
        original = json.loads(archive.read('aasx/data.json'))
    wanted = {'AssetInterfacesDescription': 'CommunicationModule_A',
              'AssetInterfacesMappingConfiguration': 'Machine_A', 'TimeSeries': 'Machine_A'}
    selected = [copy.deepcopy(s) for s in original['submodels'] if s.get('idShort') in wanted]
    assert len(selected) == 3
    idmap = {s['id']: uid('demo:template:' + s['idShort']) for s in selected}
    def rewrite(obj):
        if isinstance(obj, dict):
            for key, value in list(obj.items()):
                if isinstance(value, str) and value in idmap:
                    obj[key] = idmap[value]
                elif key == 'description':
                    # Original path/evidence text would be misleading after relocation.
                    obj.pop(key)
                else:
                    rewrite(value)
        elif isinstance(obj, list):
            for item in obj:
                rewrite(item)
    for s in selected:
        rewrite(s)
        owner = wanted[s['idShort']]
        if s['idShort'] == 'TimeSeries':
            s['submodelElements'] = [x for x in s['submodelElements'] if x.get('idShort') == 'Metadata']
        s['description'] = [dict(language='ko', text=
            '사용자 예제 템플릿에서 구조·semanticId를 재사용한 가상 예제. 새 ID 및 참조로 연결. '
            '주소·프로토콜·매핑은 설명용이며 현장 설정이 아님. 측정 샘플은 제외. 공식 템플릿 적합성 미검증.')]
        env['submodels'].append(s)
        shells[owner]['submodels'].append(ref('Submodel', s['id']))
        models[(owner, s['idShort'])] = s
    aid = models[('CommunicationModule_A', 'AssetInterfacesDescription')]
    # The source example uses the documentation-only 192.0.2.32 endpoint.
    interface = aid['submodelElements'][0]
    endpoint = next(x for x in interface['value'] if x['idShort'] == 'EndpointMetadata')
    base = next(x for x in endpoint['value'] if x['idShort'] == 'base')
    base['value'] = 'modbus+tcp://192.0.2.32:502'
    sm('CommunicationModule_A', 'InterfaceBinding', [
        relem('InterfaceDescription', ref('Submodel', aid['id'])),
        relem('PhysicalPort', pref('CommunicationModule_A', 0)),
        prop('BindingStatus', '가상 시나리오 전용 / 제품 지원·현장 활성화 미확인')])
    sm('PLC_Set_A', 'PLCSoftwareConfiguration', [prop('ProfileVersion', '0.1-demo'),
        seq('SoftwareItems', [coll(None, [prop('SoftwareRecordId', uid('demo:software')),
            prop('SoftwareKind', '제어 프로그램'), prop('SoftwareName', '가상 제어 프로그램'),
            prop('VersionStatus', '미확인')])]),
        prop('DeploymentSurveyStatus', '미조사 / 현재 실행본 판단 불가')])
    sm('PLC_Set_A', 'PLCChangeAndEvidence', [prop('ProfileVersion', '0.1-demo'),
        prop('EvidenceSurveyStatus', '실기기 확인 기록 없음'), seq('ChangeRecords', [coll(None, [
            prop('ChangeRecordId', uid('demo:creation')), prop('ChangeKind', '가상 예제 생성'),
            prop('RecordedAt', '2026-11-05', 'xs:date'), prop('EffectiveAtStatus', '해당 없음'),
            prop('Reason', '다중 AAS 및 구성품·포트 간 참조 구조 검토')])])])
    guide = ('PLC 다중 자산 연결 예제\n'
        '기준: Notion PLC AASX 템플릿 14·15절\n' + SOURCE + '\n\n'
        '6개 AAS / PLC 내부 구성품 6개. 모든 데이터는 가상이다.\n'
        'PLC_Set_A > PLCComponentDetails > Components[2] > IndependentAssetReference\n'
        '  -> CommunicationModule_A (동일 실물의 별도 관리 AAS)\n'
        'CommunicationModule_A > ComponentMembership > ComponentRecord\n'
        '  -> PLC_Set_A의 Components[2] (상호 참조)\n'
        '각 AAS > SystemTopology (같은 서브모델 ID를 공유)\n'
        '  > NetworkLinks > ConnectedPorts: 통신 모듈 ETH1 -- 스위치 P1\n'
        '  > NetworkLinks > ConnectedPorts: 게이트웨이 LAN1 -- 스위치 P2\n'
        '  > NetworkLinks > ConnectedPorts: 원격 I/O NET1 -- 스위치 P3\n'
        '  > PLCControlsMachine: PLC -- 제어 대상 설비\n'
        '  > PLCHasRemoteIOConnection: PLC -- 원격 I/O (통신 관계, 소유 관계 아님)\n'
        'EdgeGateway_A > CollectionIntent: 읽으려는 대상 설명; 실행 프로필 없음\n\n'
        '데이터 연결 (사용자 원본 AID 1.1 / AIMC 2.0 구조 재사용):\n'
        'CommunicationModule_A > AssetInterfacesDescription: Modbus 읽기 항목 6개\n'
        'Machine_A > AssetInterfacesMappingConfiguration > MappingConfigurations:\n'
        '  Sources > Source -> 통신 모듈 AAS의 AID 데이터 항목\n'
        '  Sinks > Sink -> 설비 AAS의 TimeSeries > Metadata > Record > 대응 항목\n'
        '  예: CycleEndCount -> CycleEndCount (다른 AAS 간 데이터 매핑)\n'
        'CommunicationModule_A > InterfaceBinding: AID와 실제 포트 기록을 연결\n'
        'AID의 192.0.2.32와 주소 0..5는 설명용 설정이며 현장 값이 아니다.\n'
        '원본 측정 Segments는 제외했다. TimeSeries는 대상 메타데이터만 포함한다.\n\n'
        'SubmodelElementList의 자식은 idShort 없이 인덱스로 참조한다. 영구 기록 ID는 별도 보존한다.\n'
        '참조는 이름 문자열이 아니라 ModelReference의 키 경로로 저장했다.\n'
        '형번/IP/프로토콜/배선/호환/현장 상태는 미확인이다. 외부 요청과 장치 접속은 없다.\n'
        '공식 IDTA 템플릿 적합성/Package Explorer 표시/실기기 검증은 수행하지 않았다.\n'
        '기존 /plc.html의 JSON 백업 형식과 다르므로 편집 복원용 파일이 아니다.\n')
    payload = guide.encode('utf-8')
    sm('PLC_Set_A', 'PLCAssetDocumentation', [prop('ProfileVersion', '0.1-demo'),
        seq('Documents', [coll(None, [prop('DocumentRecordId', uid('demo:guide')),
            prop('Title', '가상 연결 구조와 탐색 안내'), prop('DocumentKind', '구성도 설명'),
            relem('TargetReference', aref('PLC_Set_A')), prop('Source', SOURCE),
            prop('SHA256', hashlib.sha256(payload).hexdigest()),
            dict(modelType='File', idShort='Attachment', contentType='text/plain',
                 value='/aasx/documents/connection-guide.txt')])])])
    return env, payload


def verify(env):
    """Resolve every ModelReference, including list indices and exact element types."""
    objects = {o['id']: o for k in ('assetAdministrationShells', 'submodels') for o in env[k]}
    assert len(objects) == sum(len(env[k]) for k in ('assetAdministrationShells', 'submodels'))
    count = 0
    def walk(node):
        nonlocal count
        if isinstance(node, dict):
            if node.get('type') == 'ModelReference':
                keys = node['keys']
                current = objects[keys[0]['value']]
                assert current['modelType'] == keys[0]['type']
                for key in keys[1:]:
                    if current['modelType'] == 'SubmodelElementList':
                        current = current['value'][int(key['value'])]
                    else:
                        current = next(e for e in current.get('submodelElements', current.get('value', []))
                                       if e.get('idShort') == key['value'])
                    assert current['modelType'] == key['type']
                count += 1
            if node.get('modelType') == 'SubmodelElementList':
                assert all('idShort' not in e for e in node['value'])
            children = node.get('submodelElements', node.get('value', []))
            if isinstance(children, list) and node.get('modelType') != 'SubmodelElementList':
                names = [e['idShort'] for e in children if isinstance(e, dict) and 'idShort' in e]
                assert len(names) == len(set(names))
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(env)
    return count


def relationships(items):
    root = ET.Element('Relationships', xmlns=REL)
    for i, (kind, target) in enumerate(items):
        ET.SubElement(root, 'Relationship', Id='r' + str(i), Type=AR + kind, Target=target)
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    env, guide = build()
    count = verify(env)
    raw = json.dumps(env, ensure_ascii=False, indent=2).encode('utf-8')
    (OUT / 'PLC_Connected_Assets.json').write_bytes(raw)
    (OUT / 'connection-guide.txt').write_bytes(guide)
    types = ET.Element('Types', xmlns=CT)
    for ext, mime in [('rels', 'application/vnd.openxmlformats-package.relationships+xml'),
                      ('json', 'application/json'), ('txt', 'text/plain')]:
        ET.SubElement(types, 'Default', Extension=ext, ContentType=mime)
    ET.SubElement(types, 'Override', PartName='/aasx/aasx-origin', ContentType='text/plain')
    dest = OUT / 'PLC_Connected_Assets.aasx'
    with zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', ET.tostring(types, encoding='utf-8', xml_declaration=True))
        z.writestr('_rels/.rels', relationships([('aasx-origin', '/aasx/aasx-origin')]))
        z.writestr('aasx/aasx-origin', '')
        z.writestr('aasx/_rels/aasx-origin.rels', relationships([('aas-spec', '/aasx/data.json')]))
        z.writestr('aasx/data.json', raw)
        z.writestr('aasx/documents/connection-guide.txt', guide)
        z.writestr('aasx/_rels/data.json.rels', relationships([
            ('aas-suppl', '/aasx/documents/connection-guide.txt')]))
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        assert json.loads(z.read('aasx/data.json')) == env
        for n in z.namelist():
            if n.endswith(('.xml', '.rels')):
                ET.fromstring(z.read(n))
        assert z.read('aasx/documents/connection-guide.txt') == guide
    print(json.dumps(dict(aas=len(env['assetAdministrationShells']), submodels=len(env['submodels']),
                         resolved_references=count, package_bytes=dest.stat().st_size), indent=2))


if __name__ == '__main__':
    main()

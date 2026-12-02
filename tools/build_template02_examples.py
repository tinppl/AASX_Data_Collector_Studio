"""Create staged, synthetic learning AASX files from the Notion 0.2 design.

Standard-library authoring; no previous example AASX or customer data is read.
AID/AIMC are educational application profiles, not certified IDTA instances.
"""
from pathlib import Path
import copy
import hashlib
import json
import uuid
import zipfile
import xml.etree.ElementTree as ET

from build_multi_asset_demo import verify, relationships, CT

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'template02-examples'
SOURCE = 'https://app.notion.com/p/40fd527ed71981f79148dfc7d5b8e35b'
NAMESPACE = uuid.UUID('66d7d920-6005-4927-9ab7-5fc88301c4e8')
ASSETS = {
    'PLC': ('PLC_Set', '가상 PLC 세트 A', 'PLC 세트'),
    'CPU': ('CPU_A', '가상 CPU A', 'CPU'),
    'COMM': ('CommunicationModule_A', '가상 통신 모듈 A', '통신 모듈'),
    'MACHINE': ('Machine_A', '가상 생산 기계 A', '제어 대상 기계'),
    'RACK': ('Rack_A', '가상 랙 A', '랙'),
    'IO': ('InputModule_A', '가상 입력 모듈 A', 'I/O 모듈'),
    'POWER': ('PowerModule_A', '가상 전원 모듈 A', '전원 모듈'),
    'SWITCH': ('NetworkSwitch_A', '가상 스위치 A', '네트워크 스위치'),
    'GATEWAY': ('CollectorGateway_A', '가상 수집 게이트웨이 A', '수집 실행기 호스트'),
}


def uid(key):
    return 'urn:uuid:' + str(uuid.uuid5(NAMESPACE, key))


def semantic(key):
    return {'type': 'ExternalReference', 'keys': [
        {'type': 'GlobalReference', 'value': 'urn:plc-collector:learning:0.2:' + key}]}


def describe(e, text):
    e['description'] = [{'language': 'ko', 'text': text}]
    return e


def p(name, value=None, datatype='xs:string', note=None):
    e = dict(modelType='Property', idShort=name, valueType=datatype)
    if value is not None:
        e['value'] = str(value)
    return describe(e, note) if note else e


def c(name, items, note=None):
    e = dict(modelType='SubmodelElementCollection', value=items)
    if name is not None:
        e['idShort'] = name
    return describe(e, note) if note else e


def listing(name, items):
    assert items
    return dict(modelType='SubmodelElementList', idShort=name,
                typeValueListElement='SubmodelElementCollection', orderRelevant=False, value=items)


def modelref(kind, identity, *path):
    return dict(type='ModelReference', keys=[dict(type=kind, value=identity)] +
                [dict(type=t, value=str(v)) for t, v in path])


def r(name, target, note=None):
    e = dict(modelType='ReferenceElement', idShort=name, value=target)
    return describe(e, note) if note else e


def relation(name, kind, first, second, note):
    return describe(dict(modelType='RelationshipElement', idShort=name,
                         semanticId=semantic(kind), first=first, second=second), note)


class Example:
    def __init__(self, stage):
        self.stage = stage
        self.env = dict(assetAdministrationShells=[], submodels=[])
        self.shells = {}
        self.models = {}
        keys = list(ASSETS)[:(4 if stage == 1 else 7 if stage == 2 else 9)]
        for key in keys:
            short, label, kind = ASSETS[key]
            a = describe(dict(modelType='AssetAdministrationShell', id=uid(key + ':aas'),
                idShort=short, displayName=[dict(language='ko', text=label)],
                assetInformation=dict(assetKind='Instance', globalAssetId=uid(key + ':asset')),
                submodels=[]), '가상 학습용 자산. 실제 제품·배선·호환·통신 검증 결과가 아닙니다.')
            self.shells[key] = a
            self.env['assetAdministrationShells'].append(a)
            self.sm(key, 'AssetManagement', [p('ProfileVersion', '0.2-learning'),
                p('AssetCategory', kind), p('OperationalStatus', '미확인'),
                p('SurveyStatus', '일부 조사' if stage > 1 else '미조사'),
                p('Revision', '1', 'xs:integer'), p('IsSyntheticExample', 'true', 'xs:boolean'),
                p('TemplateSource', SOURCE), p('NameSource', 'AAS.displayName'),
                p('InstallationStatus', '미확인')], '최소 공통 정보. 관리 이름의 원본은 AAS.displayName입니다.')

    def sm(self, owner, name, items, note):
        obj = describe(dict(modelType='Submodel', id=uid(owner + ':' + name), idShort=name,
                            kind='Instance', semanticId=semantic(name), submodelElements=items), note)
        self.models[(owner, name)] = obj
        self.env['submodels'].append(obj)
        self.shells[owner]['submodels'].append(modelref('Submodel', obj['id']))
        return obj

    def a(self, key):
        return modelref('AssetAdministrationShell', self.shells[key]['id'])

    def at(self, owner, sm, *path):
        return modelref('Submodel', self.models[(owner, sm)]['id'], *path)

    def port(self, owner, i):
        return self.at(owner, 'ProductInformation', ('SubmodelElementList', 'Ports'),
                       ('SubmodelElementCollection', i))

    def products(self):
        for owner in self.shells:
            if owner in ('PLC', 'MACHINE'):
                continue
            items = [p('ManufacturerStatus', '미확인'), p('ModelStatus', '미확인'),
                     p('SerialNumberStatus', '미확인'), p('SpecificationStatus', '미확인'),
                     p('CompatibilityStatus', '미검토')]
            ports = {'COMM': ['ETH1'], 'SWITCH': ['P1', 'P2'], 'GATEWAY': ['LAN1']}.get(owner)
            if ports:
                items += [listing('Ports', [c(None, [p('PortRecordId', uid(owner + ':port:' + name)),
                    p('PortName', name), p('PhysicalSpecificationStatus', '미확인')]) for name in ports]),
                    p('SupportedProtocolsStatus', '제품 지원 사양 미확인')]
            if owner == 'CPU':
                items.append(p('BuiltInFeaturesSurveyStatus', '미조사 / 가짜 내장 모듈 생성 안 함'))
            if owner == 'IO':
                items.append(listing('Channels', [c(None, [p('ChannelRecordId', uid('IO:channel:0')),
                    p('ChannelLabel', 'IN0 (가상)'), p('ElectricalSpecificationStatus', '미확인')])]))
            self.sm(owner, 'ProductInformation', items,
                    '해당 실물의 제품 정보 원본. PLC 세트의 장착 목록에 형번·일련번호를 복사하지 않습니다.')

    def assembly(self):
        keys = ['CPU', 'COMM'] if self.stage == 1 else ['RACK', 'CPU', 'COMM', 'IO', 'POWER']
        mounts = []
        for key in keys:
            vals = [p('MountingRecordId', uid('mount:' + key)), r('AssemblyReference', self.a('PLC')),
                r('ComponentReference', self.a(key)), p('Role', ASSETS[key][2]),
                p('MountingState', '가상 시나리오 / 현장 미확인'),
                p('SlotLabel', '미확인'), p('ValidFromStatus', '미확인'), p('ValidToStatus', '미확인')]
            if self.stage > 1 and key != 'RACK':
                vals.append(r('ParentMountingReference', modelref('Submodel', uid('PLC:AssemblyStructure'),
                    ('SubmodelElementList', 'Mountings'), ('SubmodelElementCollection', 0))))
            mounts.append(c(None, vals, '실물 ID와 장착 기록 ID를 구분합니다. 실제 발생일은 추정하지 않습니다.'))
        self.sm('PLC', 'AssemblyStructure', [p('ProfileVersion', '0.2-learning'), listing('Mountings', mounts)],
            '장착 관계의 편집 원천. 스위치·게이트웨이·기계는 PLC 세트의 소유 구성품에 넣지 않습니다.')
        self.sm('CPU', 'AssetRelations', [relation('ControlsMachine', 'controls', self.a('CPU'),
            self.a('MACHINE'), '가상 제어 관계. 장착·물리 연결·데이터 매핑과 별개입니다.'),
            p('ControlScope', '가상 생산 기계의 생산 제어 참여'),
            p('VerificationStatus', '현장 미확인')], '제어 관계 원본. 고장 시 설비 정지를 자동 확정하지 않습니다.')

    def software(self):
        self.sm('CPU', 'SoftwareConfiguration', [listing('SoftwareItems', [c(None, [
            p('SoftwareRecordId', uid('program:demo')), p('Kind', '제어 프로그램'),
            p('Name', '가상 생산 제어 프로그램'), p('VersionStatus', '미확인')])]),
            listing('Deployments', [c(None, [p('DeploymentRecordId', uid('deployment:demo')),
                r('SoftwareReference', modelref('Submodel', uid('CPU:SoftwareConfiguration'),
                    ('SubmodelElementList', 'SoftwareItems'), ('SubmodelElementCollection', 0))),
                r('TargetReference', self.a('CPU')), p('ApplicationStatus', '현재 적용 여부 미확인'),
                p('AppliedAtStatus', '미확인')])])],
            '프로그램 정의와 CPU 적용 기록을 구분합니다. 파일 확보와 실제 실행본 일치는 별개입니다.')
        self.sm('PLC', 'ChangeAndEvidence', [listing('ChangeRecords', [c(None, [
            p('ChangeRecordId', uid('change:creation')), p('ChangeKind', '가상 구성 예제 생성'),
            r('TargetReference', self.a('PLC')), p('RecordedDate', '2026-11-05', 'xs:date'),
            p('EffectiveAtStatus', '해당 없음 / 실장 작업 아님')])]),
            p('EvidenceStatus', '실기기 확인 기록 없음')],
            '기록일과 실제 작업일을 구분합니다. 예제 생성은 현장 검증이 아닙니다.')

    def communications(self):
        self.sm('SWITCH', 'AssetRelations', [listing('NetworkLinks', [c(None, [
            p('ConnectionRecordId', uid('cable:' + owner)), relation('ConnectedPorts', 'physical-link',
                self.port(owner, 0), self.port('SWITCH', i),
                '가상 물리 연결. 이 선 자체가 생산 데이터 매핑을 뜻하지 않습니다.'),
            p('VerificationStatus', '현장 미확인')]) for i, owner in enumerate(['COMM', 'GATEWAY'])])],
            '포트 연결 기록 원본. COMM ETH1—SWITCH P1, GATEWAY LAN1—SWITCH P2.')
        definitions = [('ProductionCount', '생산 카운터', 'xs:unsignedInt', '0', '120'),
                       ('CpuRunning', 'CPU 운전 상태', 'xs:boolean', '1', 'true'),
                       ('Input0', '입력 모듈 IN0 상태', 'xs:boolean', '2', 'false'),
                       ('PowerFault', '전원 이상 상태', 'xs:boolean', '3', 'false'),
                       ('SetFault', 'PLC 세트 이상 상태', 'xs:boolean', '4', 'false')]
        self.sm('CPU', 'AssetInterfacesDescription', [
            p('ProfileNotice', '교육용 앱 프로필 AID. 공식 IDTA AID 적합성 미검증.'),
            c('PLCDataService', [p('ServiceRecordId', uid('CPU:service')),
                c('EndpointMetadata', [p('Protocol', 'Modbus TCP (가상)'),
                    p('Base', 'modbus+tcp://192.0.2.10:502', 'xs:anyURI'),
                    p('AddressStatus', '문서용 가상 주소 / 현장 설정 아님'),
                    p('ActivationStatus', '가상 설계 / 실제 활성화 미확인')]),
                r('TransportPortReference', self.port('COMM', 0)),
                c('InteractionMetadata', [c('Properties', [c(key, [
                    p('DatapointId', uid('signal:' + key)), p('Title', label),
                    p('DataType', datatype), p('ReadFunction', 'readInputRegisters (가상)'),
                    p('ZeroBasedRegisterAddress', addr, 'xs:unsignedInt'),
                    p('AccessMode', 'read-only'), p('VerificationStatus', '미확인')
                ], '주소·형식·의미는 학습용 가상 정의이며 어떤 실물 제품의 레지스터 맵도 아닙니다.')
                    for key, label, datatype, addr, sample in definitions])])])],
            'AID는 논리 데이터 서비스를 제공하는 CPU에 둡니다. 케이블은 통신 모듈 포트를 사용합니다.')
        mappings = []
        targets = ['MACHINE', 'CPU', 'IO', 'POWER', 'PLC']
        for owner, (key, label, datatype, addr, sample) in zip(targets, definitions):
            obs = self.sm(owner, 'OperationalData', [c(key, [p('Value', datatype=datatype,
                note='아직 수집하지 않아 value 속성을 생략했습니다. 0·false와 다릅니다.'),
                p('Quality', '미수집'), p('SourceTimestampStatus', '미확인'),
                p('ReceivedTimestampStatus', '미확인'), p('StalenessStatus', '판단 불가'),
                p('IllustrativeValue', sample, datatype, '설명용 값입니다. 수집값이 아니며 매핑 대상도 아닙니다.')])],
                '대상 자산 자신의 관측값. 예시 값과 실제 Value는 분리합니다.')
            src = self.at('CPU', 'AssetInterfacesDescription',
                ('SubmodelElementCollection', 'PLCDataService'),
                ('SubmodelElementCollection', 'InteractionMetadata'),
                ('SubmodelElementCollection', 'Properties'), ('SubmodelElementCollection', key))
            sink = modelref('Submodel', obs['id'], ('SubmodelElementCollection', key), ('Property', 'Value'))
            cfg = self.sm(owner, 'AssetInterfacesMappingConfiguration', [
                p('ProfileNotice', '교육용 앱 프로필 AIMC. 공식 IDTA AIMC 적합성 미검증.'),
                listing('MappingConfigurations', [c(None, [p('MappingRecordId', uid('mapping:' + key)),
                    r('Source', src, 'CPU AAS의 AID 원천 항목'),
                    r('Sink', sink, '해당 대상 AAS의 실제 Value 요소'),
                    p('Direction', 'asset-to-aas / read-only'),
                    p('TransformationStatus', '형식 변환·비트 추출·배율은 현장 미확인'),
                    p('ExecutionState', '미실행'), p('IllustrationOnly', 'true', 'xs:boolean')])])],
                '우리 기본 규칙: 대상 데이터 자산에 AIMC를 둡니다. 장착 관계와 다릅니다.')
            mappings.append(modelref('Submodel', cfg['id']))
        self.sm('GATEWAY', 'CollectorExecutionPlan', [p('ExecutionStatus', '설명용 계획 / 미실행'),
            p('RuntimeProfile', '본 앱 교육용 프로필을 실행기가 지원하는지 미검증'),
            p('AccessMode', 'read-only'), p('PollingIntervalStatus', '미정'),
            c('MappingReferences', [r('Mapping' + str(i + 1), value) for i, value in enumerate(mappings)])],
            '게이트웨이는 데이터를 읽고 매핑을 수행할 실행기의 호스트입니다. 파일을 열어도 실행되지 않습니다.')

    def document(self):
        guide = make_guide(self.stage)
        data = guide.encode('utf-8')
        self.sm('PLC', 'AssetDocumentation', [listing('Documents', [c(None, [
            p('DocumentRecordId', uid('guide:stage:' + str(self.stage))),
            p('Title', '가상 예제 탐색 안내 — 단계 ' + str(self.stage)),
            p('DocumentKind', '학습용 구성·참조 안내'), r('TargetReference', self.a('PLC')),
            p('SHA256', hashlib.sha256(data).hexdigest()),
            dict(modelType='File', idShort='Attachment', contentType='text/plain',
                 value='/aasx/documents/guide.txt')])])],
            '패키지에 실제로 포함된 문서입니다. 외부 자료를 자동 요청하지 않습니다.')
        return data

    def build(self):
        if self.stage > 1:
            self.products()
            self.software()
        self.assembly()
        if self.stage == 3:
            self.communications()
        guide = self.document()
        return self.env, guide


def make_guide(stage):
    return f'''Notion PLC 템플릿 0.2 — 단계 {stage} 탐색 안내
설계 원본: {SOURCE}

모든 자산·관계·주소·값은 학습용 가상 예제입니다. 실제 제조사 호환성이나 현장 확인 결과가 아닙니다.
AID/AIMC는 역할을 설명하는 앱 정의 프로필입니다. 공식 IDTA 템플릿 인스턴스로 인증하거나 실행기 호환성을 주장하지 않습니다.
01: PLC_Set / CPU_A / CommunicationModule_A / Machine_A — 핵심 4개 AAS
02: 위 4개 + Rack_A / InputModule_A / PowerModule_A — 7개 AAS
03: 위 7개 + NetworkSwitch_A / CollectorGateway_A — 9개 AAS
각 파일은 같은 가상 자산을 단계적으로 확장한 것입니다. 단계별 파일을 새 실물 목록으로 중복 병합하지 마세요.

1. 각 AAS의 AssetManagement와 AAS.displayName: 관리 이름의 원본은 한 곳입니다.
2. PLC_Set > AssemblyStructure > Mountings: ComponentReference가 실물 AAS를 가리킵니다.
   슬롯은 관계의 속성입니다. MountingRecordId와 실물 globalAssetId는 별개입니다.
3. 단계 2부터: 각 모듈의 ProductInformation에만 제조사·형번·일련번호 상태가 있습니다.
   미확인을 0이나 예시 제품 형번으로 저장하지 않았습니다. PLC 구성 목록에는 이 사양을 복제하지 않습니다.
4. CPU_A > SoftwareConfiguration: SoftwareItems(정의)와 Deployments(적용)를 구분합니다.
5. CPU_A > AssetRelations > ControlsMachine: 제어 관계이며 고장 영향 자동 판정이 아닙니다.
6. PLC_Set > AssetDocumentation > Documents > Attachment: 이 안내 파일이 실제 첨부돼 있습니다.
7. PLC_Set > ChangeAndEvidence: 예제 생성 기록이며 현장 확인 원장은 아닙니다.

단계 3에서 볼 핵심:
8. NetworkSwitch_A > AssetRelations > NetworkLinks > ConnectedPorts:
   통신 모듈 ETH1—스위치 P1 / 게이트웨이 LAN1—스위치 P2. 물리 포트 사이의 관계입니다.
9. CPU_A > AssetInterfacesDescription > PLCDataService:
   EndpointMetadata는 가상 Modbus 설정, TransportPortReference는 통신 모듈의 물리 포트를 가리킵니다.
   CPU의 데이터 서비스와 통신 모듈의 물리 경로를 구분합니다.
10. 각 대상 AAS > AssetInterfacesMappingConfiguration > MappingConfigurations:
   Source -> CPU AID의 원천 항목; Sink -> 해당 자산의 OperationalData > 신호 > Value.
   ProductionCount -> Machine_A (생산 기계)
   CpuRunning      -> CPU_A (CPU 자기 상태)
   Input0          -> InputModule_A (일반 I/O의 상태)
   PowerFault      -> PowerModule_A (전원 상태)
   SetFault        -> PLC_Set (세트 상태)
   AIMC의 대상은 반드시 기계가 아닙니다. 데이터를 보관할 자산에 둡니다.
11. OperationalData의 Value는 미수집이므로 비어 있습니다.
    IllustrativeValue는 별도의 설명용 값이며 Source/Sink가 가리키는 실제 Value가 아닙니다.
12. CollectorGateway_A > CollectorExecutionPlan: 실행할 매핑을 참조하지만 상태는 미실행입니다.
    일반 I/O·전원에는 독립 IP나 AID를 만들지 않았습니다.

통신 모듈이 독립 진단·게이트웨이 서비스를 제공하면 그 서비스 AID를 모듈 AAS에 추가할 수 있습니다.
CPU 내장 기능은 CPU 자체에 기록하며 가짜 독립 모듈로 만들지 않습니다.
일반 I/O와 별도로 독립 네트워크 서비스가 있는 원격 I/O는 추가 예제로 확장할 수 있습니다.
문서용 IP 192.0.2.10 및 레지스터 0~4는 현장 설정으로 사용하면 안 됩니다.
실제 수집/쓰기/장치 접속/외부 자료 요청 없음. /plc.html JSON 편집 백업 형식이 아닙니다.
'''


def package(path, env, guide):
    raw = json.dumps(env, ensure_ascii=False, indent=2).encode('utf-8')
    types = ET.Element('Types', xmlns=CT)
    for ext, mime in [('rels', 'application/vnd.openxmlformats-package.relationships+xml'),
                      ('json', 'application/json'), ('txt', 'text/plain')]:
        ET.SubElement(types, 'Default', Extension=ext, ContentType=mime)
    ET.SubElement(types, 'Override', PartName='/aasx/aasx-origin', ContentType='text/plain')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', ET.tostring(types, encoding='utf-8', xml_declaration=True))
        z.writestr('_rels/.rels', relationships([('aasx-origin', '/aasx/aasx-origin')]))
        z.writestr('aasx/aasx-origin', '')
        z.writestr('aasx/_rels/aasx-origin.rels', relationships([('aas-spec', '/aasx/data.json')]))
        z.writestr('aasx/data.json', raw)
        z.writestr('aasx/documents/guide.txt', guide)
        z.writestr('aasx/_rels/data.json.rels', relationships([('aas-suppl', '/aasx/documents/guide.txt')]))
    path.with_suffix('.json').write_bytes(raw)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    filenames = ['01_Core_4_Assets', '02_Assembly_7_Assets', '03_DataMapping_9_Assets']
    reports = []
    for stage, name in enumerate(filenames, 1):
        env, guide = Example(stage).build()
        count = verify(env)
        package(OUT / (name + '.aasx'), env, guide)
        reports.append(dict(file=name + '.aasx', aas=len(env['assetAdministrationShells']),
                            submodels=len(env['submodels']), resolved_references=count))
    print(json.dumps(reports, indent=2))


if __name__ == '__main__':
    main()

"""Build the fully populated fictional PLC rack example with the previous data flow."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Optional
from zipfile import ZipFile

from build_multi_asset_demo import coll, prop, relem
from build_plc_idta_asset_example import (
    RELEASE_DATE, build as build_assets, children, element, fields, load_template,
    semantic, submodel, text,
)
from build_plc_idta_example import TEMPLATE_ROOT, write_package
from build_plc_idta_operations_example import OUTPUT as OPERATIONS_OUTPUT, app_model, attach, build as build_operations
from build_template02_examples import ROOT, modelref, uid


OUTPUT = ROOT / 'data' / 'plc-idta-max-example'
BASE = OPERATIONS_OUTPUT / 'PLC_Set_IDTA_Operations_Example.aasx'
NS = 'urn:plc-collector:example:hardware:'


@dataclass(frozen=True)
class Part:
    name: str
    label: str
    code: str
    specs: tuple = ()
    slot: Optional[int] = None


RACKS = (
    (Part('MainRack_A', '메인 랙', 'RK12', (('SlotCapacity', 12),)), (
        Part('MainBackplane_A', '메인 백플레인', 'BP12', (('SlotCapacity', 12),)),
        Part('PowerModule_A', '메인 전원 모듈', 'PS60', (('RatedPower', 60),), 0),
        Part('CPU_A', 'CPU', 'CPU', (('ProgramMemory', 512),), 1),
        Part('CommunicationModule_A', 'Ethernet 통신 모듈', 'ETH2', (('PortCount', 2),), 2),
        Part('InputModule_A', '디지털 입력', 'DI16', (('InputChannels', 16), ('SignalType', '24 V DC')), 3),
        Part('DigitalOutput_A', '디지털 출력', 'DO16', (('OutputChannels', 16), ('SignalType', '24 V DC')), 4),
        Part('AnalogInput_A', '아날로그 입력', 'AI8', (('InputChannels', 8), ('SignalType', '4–20 mA')), 5),
        Part('AnalogOutput_A', '아날로그 출력', 'AO4', (('OutputChannels', 4), ('SignalType', '4–20 mA')), 6),
        Part('HighSpeedCounter_A', '고속 카운터', 'HSC2', (('InputChannels', 2),), 7),
        Part('MotionModule_A', '모션 모듈', 'MOT2', (('AxisCount', 2),), 8),
        Part('ExpansionTx_A', '랙 확장 송신 인터페이스', 'EXP-TX', (('PortCount', 1),), 9),
        Part('SerialModule_A', '직렬 통신 모듈', 'SER2', (('PortCount', 2), ('SignalType', 'RS-485')), 10),
        Part('WeighingInput_A', '로드셀 계량 모듈', 'WT2', (('InputChannels', 2), ('SignalType', 'Load cell mV/V')), 11),
    )),
    (Part('ExpansionRack_A', '확장 랙', 'RK12', (('SlotCapacity', 12),)), (
        Part('ExpansionBackplane_A', '확장 백플레인', 'BP12', (('SlotCapacity', 12),)),
        Part('ExpansionPower_A', '확장 전원 모듈', 'PS60', (('RatedPower', 60),), 0),
        Part('ExpansionRx_A', '랙 확장 수신 인터페이스', 'EXP-RX', (('PortCount', 1),), 1),
        Part('DigitalInput_B', '확장 디지털 입력', 'DI16', (('InputChannels', 16), ('SignalType', '24 V DC')), 2),
        Part('RelayOutput_A', '릴레이 출력', 'RO8', (('OutputChannels', 8), ('SignalType', 'Dry contact')), 3),
        Part('RtdInput_A', 'RTD 온도 입력', 'RTD4', (('InputChannels', 4), ('SignalType', 'Pt100')), 4),
        Part('ThermocoupleInput_A', '열전대 입력', 'TC4', (('InputChannels', 4), ('SignalType', 'Type K')), 5),
        Part('MixedAnalog_A', '복합 아날로그 I/O', 'MIX4', (('InputChannels', 2), ('OutputChannels', 2), ('SignalType', '0–10 V')), 6),
        Part('SafetyInput_A', '안전 입력 모듈 예시', 'F-DI8', (('InputChannels', 8),), 7),
        Part('SafetyOutput_A', '안전 출력 모듈 예시', 'F-DO4', (('OutputChannels', 4),), 8),
        Part('IoLinkMaster_A', 'IO-Link 마스터 모듈', 'IOL4', (('PortCount', 4),), 9),
        Part('EncoderInput_A', '엔코더 입력 모듈', 'ENC2', (('InputChannels', 2), ('SignalType', 'SSI')), 10),
        Part('EnergyMetering_A', '전력 계측 모듈', 'EM3', (('InputChannels', 3), ('SignalType', 'Three-phase metering')), 11),
    )),
    (Part('RemoteIoRack_A', '원격 I/O 스테이션', 'RIO8', (('SlotCapacity', 8),)), (
        Part('RemoteBackplane_A', '원격 I/O 백플레인', 'RBP8', (('SlotCapacity', 8),)),
        Part('RemotePower_A', '원격 I/O 전원 모듈', 'PS30', (('RatedPower', 30),), 0),
        Part('RemoteCoupler_A', '원격 I/O 버스 커플러', 'COUP', (('PortCount', 1),), 1),
        Part('RemoteDigitalInput_A', '원격 디지털 입력', 'DI16', (('InputChannels', 16), ('SignalType', '24 V DC')), 2),
        Part('RemoteDigitalOutput_A', '원격 디지털 출력', 'DO16', (('OutputChannels', 16), ('SignalType', '24 V DC')), 3),
        Part('RemoteAnalogInput_A', '원격 아날로그 입력', 'AI8', (('InputChannels', 8), ('SignalType', '4–20 mA')), 4),
        Part('RemoteAnalogOutput_A', '원격 아날로그 출력', 'AO4', (('OutputChannels', 4), ('SignalType', '4–20 mA')), 5),
        Part('RemoteDiagnostics_A', '원격 I/O 진단 모듈', 'DGN', (('SignalType', 'Station diagnostics'),), 6),
        Part('RemoteEndModule_A', '원격 I/O 종단 모듈', 'END', (('SignalType', 'Backplane termination'),), 7),
    )),
)
SWITCH = Part('NetworkSwitch_A', '제어반 Ethernet 스위치', 'SW8', (('PortCount', 8),))
SPARE = Part('SpareEthernet_A', '예비 Ethernet 모듈', 'ETH2', (('PortCount', 2),))
REMOVED = Part('FormerCommunicationModule', '철거 통신 모듈', 'ETH2', (('PortCount', 2),))
SPECS = {
    'SlotCapacity': ('Rack slot capacity', 'xs:unsignedInt', 'INTEGER_COUNT', ''),
    'RatedPower': ('Rated power', 'xs:decimal', 'REAL_MEASURE', 'W'),
    'ProgramMemory': ('Program memory', 'xs:unsignedInt', 'INTEGER_MEASURE', 'KiB'),
    'PortCount': ('Physical port count', 'xs:unsignedInt', 'INTEGER_COUNT', ''),
    'InputChannels': ('Input channel count', 'xs:unsignedInt', 'INTEGER_COUNT', ''),
    'OutputChannels': ('Output channel count', 'xs:unsignedInt', 'INTEGER_COUNT', ''),
    'AxisCount': ('Motion axis count', 'xs:unsignedInt', 'INTEGER_COUNT', ''),
    'SignalType': ('Nominal signal type', 'xs:string', 'STRING', ''),
}
LINKS = (
    ('CpuEthernet', 'CPU_A', 'ETH0', 'NetworkSwitch_A', 'P01', 'Ethernet'),
    ('ModuleEthernet', 'CommunicationModule_A', 'ETH0', 'NetworkSwitch_A', 'P02', 'Ethernet'),
    ('RemoteIoUplink', 'RemoteCoupler_A', 'ETH0', 'NetworkSwitch_A', 'P03', 'Ethernet'),
    ('ExpansionBus', 'ExpansionTx_A', 'EXP_OUT', 'ExpansionRx_A', 'EXP_IN', 'Rack expansion bus'),
    ('MainBackplanePower', 'PowerModule_A', 'DC_OUT', 'MainBackplane_A', 'DC_IN', 'Backplane power'),
    ('ExpansionBackplanePower', 'ExpansionPower_A', 'DC_OUT', 'ExpansionBackplane_A', 'DC_IN', 'Backplane power'),
    ('RemoteBackplanePower', 'RemotePower_A', 'DC_OUT', 'RemoteBackplane_A', 'DC_IN', 'Backplane power'),
)


def shell_reference(shell):
    return modelref('AssetAdministrationShell', shell['id'])


def specification(name, value):
    label, dtype, _, unit = SPECS[name]
    return dict(prop(name, value, dtype), semanticId=semantic(NS + name),
                displayName=text(f'{label} ({unit})' if unit else label))


def concepts():
    for name, (label, _, data_type, unit) in SPECS.items():
        content = dict(modelType='DataSpecificationIec61360', preferredName=text(label), dataType=data_type)
        if unit:
            content['unit'] = unit
        yield dict(modelType='ConceptDescription', id=NS + name, idShort=name, embeddedDataSpecifications=[{
            'dataSpecification': semantic('https://admin-shell.io/DataSpecificationTemplates/DataSpecificationIec61360/3/0'),
            'dataSpecificationContent': content,
        }])


def add_part(env, part, templates, address, index):
    asset = 'https://example.com/plc-demo/assets/' + part.name.lower()
    shell = dict(modelType='AssetAdministrationShell', idShort=part.name, id=uid(NS + part.name),
                 displayName=text(part.label, 'ko'),
                 assetInformation=dict(assetKind='Instance', globalAssetId=asset))
    plate_fields = {
        'URIOfTheProduct': asset, 'ManufacturerName': text('Example Controls'),
        'ManufacturerProductDesignation': text('Example ' + part.code),
        'AddressInformation': address, 'OrderCodeOfManufacturer': 'EX-' + part.code,
        'ProductArticleNumberOfManufacturer': 'PN-' + part.code,
        'SerialNumber': f'EX-HW-{index:04d}', 'HardwareVersion': 'A1',
    }
    plate = submodel(templates['nameplate'], fields(templates['nameplate'], plate_fields))
    tech_def = templates['technical']
    definitions = children(tech_def)
    general = fields(definitions['GeneralInformation'], {
        'ManufacturerName': plate_fields['ManufacturerName'][0]['text'],
        'ManufacturerProductDesignation': plate_fields['ManufacturerProductDesignation'],
        'ManufacturerArticleNumber': plate_fields['ProductArticleNumberOfManufacturer'],
        'ManufacturerOrderCode': plate_fields['OrderCodeOfManufacturer'],
    })
    tech = submodel(tech_def, fields(tech_def, {
        'GeneralInformation': general,
        'TechnicalPropertyAreas': [element(definitions['TechnicalPropertyAreas']['value'][0], [
            specification(name, value) for name, value in part.specs
        ])],
        'FurtherInformation': fields(definitions['FurtherInformation'], {
            'TextStatement': text('Fictional hardware; model values are for training.'),
            'ValidDate': RELEASE_DATE,
        }),
    }))
    for sm in (plate, tech):
        sm['id'] = uid(NS + part.name + ':' + sm['idShort'])
    env['assetAdministrationShells'].append(shell)
    attach(env, shell, plate, tech)
    return shell


def add_ports(env, shells, links=LINKS):
    ports = {
        'NetworkSwitch_A': {f'P{i:02d}': 'Ethernet' for i in range(1, 9)},
    }
    if 'CommunicationModule_A' in shells:
        ports['CommunicationModule_A'] = {'ETH1': 'Ethernet'}
    connected = set()
    for _, first, a, second, b, medium in links:
        ports.setdefault(first, {})[a] = medium
        ports.setdefault(second, {})[b] = medium
        connected.update(((first, a), (second, b)))
    models = {}
    for name, definitions in ports.items():
        model = app_model('PhysicalPorts', [
            coll(port, [prop('Medium', medium), prop('ConnectionState',
                 'Connected' if (name, port) in connected else 'Unassigned')])
            for port, medium in sorted(definitions.items())
        ])
        model['id'] = uid(NS + name + ':PhysicalPorts')
        attach(env, shells[name], model)
        models[name] = model

    def port_ref(name, port):
        return modelref('Submodel', models[name]['id'], ('SubmodelElementCollection', port))

    return app_model('PhysicalConnections', [
        coll(label, [
            relem('PortA', port_ref(first, a)), relem('PortB', port_ref(second, b)),
            prop('Medium', medium), prop('EvidenceState', 'SyntheticExample'),
        ]) for label, first, a, second, b, medium in links
    ])


def build(source, env, *, racks=RACKS, links=LINKS, external_parts=(),
          lifecycle_parts=(SPARE, REMOVED, 'CommunicationModule_A')):
    spare, removed, replacement = lifecycle_parts
    templates = {name: load_template(source, name) for name in ('nameplate', 'technical')}
    shells = {s['idShort']: s for s in env['assetAdministrationShells']}
    cpu_models = {ref['keys'][0]['value'] for ref in shells['CPU_A']['submodels']}
    cpu_plate = next(sm for sm in env['submodels'] if sm['id'] in cpu_models and sm['idShort'] == 'Nameplate')
    address = children(cpu_plate)['AddressInformation']['value']
    plc = shells['PLC_Set']
    base_hierarchy = next(sm for sm in env['submodels'] if sm['idShort'] == 'HierarchicalStructures')
    entry = children(base_hierarchy)['EntryNode']
    node_semantic = next(e['semanticId'] for e in entry['statements'] if e['modelType'] == 'Entity')
    edge_semantic = next(e['semanticId'] for e in entry['statements'] if e['modelType'] == 'RelationshipElement')
    all_parts = [p for rack, parts in racks for p in (rack, *parts)]
    all_parts.extend(p for p in (SWITCH, spare, removed, *external_parts) if p is not None)
    for index, part in enumerate(all_parts, 1):
        if part.name != 'CPU_A':
            shells[part.name] = add_part(env, part, templates, address, index)
    cpu_tech = next(sm for sm in env['submodels'] if sm['id'] in cpu_models and sm['idShort'] == 'TechnicalData')
    children(cpu_tech)['TechnicalPropertyAreas']['value'][0]['value'].append(specification('ProgramMemory', 512))

    def node(part):
        return dict(modelType='Entity', idShort=part.name, entityType='SelfManagedEntity',
                    globalAssetId=shells[part.name]['assetInformation']['globalAssetId'],
                    semanticId=node_semantic, displayName=text(part.label, 'ko'))

    def ref(path):
        return modelref('Submodel', base_hierarchy['id'], *[('Entity', n) for n in ('EntryNode', *path)])

    def edge(parent, name):
        return dict(modelType='RelationshipElement', idShort='HasPart_' + name,
                    semanticId=edge_semantic,
                    first=ref(parent), second=ref((*parent, name)))

    def mounting(part, parent, location):
        values = [
            relem('Component', shell_reference(shells[part.name])),
            relem('Parent', shell_reference(shells[parent])),
            prop('Location', location), prop('Status', 'Installed'),
            prop('InstalledOn', RELEASE_DATE, 'xs:date'),
        ]
        if part.slot is not None:
            values.append(prop('Slot', part.slot, 'xs:unsignedInt'))
        return coll(part.name, values)

    entry['statements'] = []
    rack_records, mountings = [], []
    for rack, parts in racks:
        rack_node = node(rack)
        rack_node['statements'] = [node(p) for p in parts] + [edge((rack.name,), p.name) for p in parts]
        entry['statements'].extend([rack_node, edge((), rack.name)])
        mountings.append(mounting(rack, 'PLC_Set', 'Panel assembly'))
        mountings.extend(mounting(p, rack.name, 'Rack slot' if p.slot is not None else 'Rack backplane') for p in parts)
        occupied = {p.slot for p in parts if p.slot is not None}
        capacity = dict(rack.specs)['SlotCapacity']
        rack_records.append(coll(rack.name, [
            relem('Rack', shell_reference(shells[rack.name])),
            prop('SlotCapacity', capacity, 'xs:unsignedInt'),
            prop('OccupiedSlotCount', len(occupied), 'xs:unsignedInt'),
            prop('EmptySlotCount', capacity - len(occupied), 'xs:unsignedInt'),
        ]))
    entry['statements'].extend([node(SWITCH), edge((), SWITCH.name)])
    mountings.append(mounting(SWITCH, 'PLC_Set', 'Panel DIN rail'))
    replacement_slot = next(part.slot for _, parts in racks for part in parts if part.name == replacement)
    lifecycle = []
    if spare:
        lifecycle.append(coll(spare.name, [relem('Component', shell_reference(shells[spare.name])),
                                           prop('Status', 'Spare'), prop('Location', 'Spare inventory')]))
    lifecycle.append(
        coll(removed.name, [relem('Component', shell_reference(shells[removed.name])),
                            relem('FormerRack', shell_reference(shells['MainRack_A'])),
                            prop('FormerSlot', replacement_slot, 'xs:unsignedInt'), prop('Status', 'Removed'),
                            prop('RemovedOn', RELEASE_DATE, 'xs:date'),
                            relem('Replacement', shell_reference(shells[replacement]))]),
    )
    attach(env, plc, app_model('HardwareConfiguration', [
        prop('DataOrigin', 'SyntheticExample'),
        coll('Racks', rack_records), coll('Mountings', mountings), coll('Lifecycle', lifecycle),
    ]), add_ports(env, shells, links))
    env.setdefault('conceptDescriptions', []).extend(concepts())
    handover = next(sm for sm in env['submodels'] if sm['idShort'] == 'HandoverDocumentation')
    handover['description'] = text(
        '기존 1.0 개념도와 매뉴얼. 이 확장 예제의 슬롯 및 포트는 HardwareConfiguration과 PhysicalConnections에서 확인합니다.', 'ko')
    return env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--templates', type=Path, default=TEMPLATE_ROOT)
    parser.add_argument('--base-package', type=Path, default=BASE)
    parser.add_argument('--out', type=Path, default=OUTPUT)
    args = parser.parse_args()
    env = build_operations(args.templates, build_assets(args.templates))
    with ZipFile(args.base_package) as archive:
        if json.loads(archive.read('aasx/data.json')) != env:
            raise ValueError('Expected the matching PLC operations example as the base package.')
        files = [(p['value'].lstrip('/'), p['contentType']) for p in find_files(env)]
        attachments = [(path, mime, archive.read(path)) for path, mime in files]
    output = args.out / 'PLC_Set_IDTA_Max_Example.aasx'
    write_package(output, build(args.templates, env), attachments)
    print(output)


def find_files(node):
    if isinstance(node, dict):
        if node.get('modelType') == 'File':
            yield node
        for child in node.values():
            yield from find_files(child)
    elif isinstance(node, list):
        for child in node:
            yield from find_files(child)


if __name__ == '__main__':
    main()

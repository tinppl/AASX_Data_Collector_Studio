"""Build a PLC AASX with one representative of each modeled connection pattern."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from build_multi_asset_demo import coll, prop, relem
from build_plc_idta_asset_example import build as build_assets, semantic, text
from build_plc_idta_example import TEMPLATE_ROOT, write_package
from build_plc_idta_max_example import BASE, LINKS, NS, RACKS, Part, build as build_hardware, find_files
from build_plc_idta_operations_example import app_model, attach, build as build_operations
from build_template02_examples import ROOT, modelref, uid


OUTPUT = ROOT / 'data' / 'plc-idta-patterns-example'
REPRESENTATIVES = {
    'MainRack_A': {'MainBackplane_A', 'PowerModule_A', 'CPU_A', 'AnalogInput_A',
                   'ExpansionTx_A', 'SerialModule_A'},
    'ExpansionRack_A': {'ExpansionRx_A', 'RelayOutput_A', 'RtdInput_A',
                        'ThermocoupleInput_A', 'IoLinkMaster_A'},
    'RemoteIoRack_A': {'RemoteCoupler_A', 'RemoteDigitalInput_A'},
}
PATTERN_LINKS = tuple(link for link in LINKS if link[0] in {
    'CpuEthernet', 'RemoteIoUplink', 'ExpansionBus', 'MainBackplanePower',
}) + (
    ('SerialBus', 'SerialModule_A', 'RS485_A', 'SerialMeter_A', 'RS485_A', 'RS-485'),
)
SERIAL_METER = Part('SerialMeter_A', '독립 직렬 계측기', 'MTR485', (('PortCount', 1),))
FORMER_SERIAL = Part('FormerSerialModule_A', '철거 후 예비품으로 보관된 직렬 모듈', 'SER2',
                     (('PortCount', 2), ('SignalType', 'RS-485')))


def signal_port_ref(model, channel):
    return modelref('Submodel', model['id'], ('SubmodelElementCollection', channel))


def add_signal_patterns(env, shells):
    # Each channel has a different data shape. Labels and values alone do not
    # justify a separate module example.
    channel_specs = (
        ('RemoteDigitalInput_A', 'DI00', 'DigitalContact',
         [prop('NormallyOpen', 'true', 'xs:boolean')]),
        ('AnalogInput_A', 'AI00', 'CurrentLoop', [
            dict(modelType='Range', idShort='CurrentMilliamp', valueType='xs:decimal', min='4', max='20'),
            dict(modelType='Range', idShort='EngineeringBar', valueType='xs:decimal', min='0', max='10'),
        ]),
        ('RtdInput_A', 'RTD00', 'ResistanceTemperature', [
            prop('SensorCurve', 'Pt100'),
            coll('LeadRoles', [prop('Lead1', 'Excitation'), prop('Lead2', 'Sense'),
                              prop('Lead3', 'Common')]),
        ]),
        ('ThermocoupleInput_A', 'TC00', 'Thermocouple', [
            prop('ThermocoupleType', 'K'), prop('PositiveTerminal', 'T1'),
            prop('NegativeTerminal', 'T2'), prop('ColdJunctionCompensation', 'Module'),
        ]),
        ('RelayOutput_A', 'DO00', 'RelayContact', [
            prop('ContactForm', 'NormallyOpen'), prop('CommonTerminal', 'COM'),
        ]),
        ('IoLinkMaster_A', 'Port01', 'IoLinkPointToPoint', [
            prop('PortMode', 'IO-Link'),
            coll('DeviceParameter', [prop('Index', 32, 'xs:unsignedShort'),
                                     prop('Subindex', 0, 'xs:unsignedByte'),
                                     prop('Access', 'ReadOnlyExample')]),
        ]),
    )
    channel_models = {}
    for asset, channel, signal, elements in channel_specs:
        model = app_model('SignalChannels', [coll(channel, [prop('SignalKind', signal), *elements])])
        model['id'] = uid(NS + asset + ':SignalChannels')
        attach(env, shells[asset], model)
        channel_models[asset] = signal_port_ref(model, channel)

    device_ports = (
        ('PanelTerminal_A', 'SwitchedSignal', 'PassThrough'),
        ('PressureTransmitter_A', 'CurrentOutput', 'Transmitter'),
        ('RtdSensor_A', 'ResistanceSignal', 'PassiveSensor'),
        ('ThermocoupleSensor_A', 'MillivoltSignal', 'PassiveSensor'),
        ('Indicator_A', 'ContactInput', 'Load'),
        ('IoLinkSensor_A', 'IoLinkPort', 'Device'),
    )
    wiring = app_model('FieldSignalBindings', [])

    def peer_ref(device, port):
        return modelref('Submodel', wiring['id'],
                        ('SubmodelElementCollection', 'FieldEndpoints'),
                        ('Entity', device), ('SubmodelElementCollection', port))

    endpoints = [
        dict(modelType='Entity', idShort=device, entityType='CoManagedEntity',
             statements=[coll(port, [prop('SignalRole', role)])])
        for device, port, role in device_ports
    ]
    bindings = []
    for (asset, _, signal, _), (device, port, _) in zip(channel_specs, device_ports):
        module_port = channel_models[asset]
        field_port = peer_ref(device, port)
        first, second = (module_port, field_port) if signal == 'RelayContact' else (field_port, module_port)
        bindings.append(dict(modelType='RelationshipElement', idShort=signal,
                             semanticId=semantic(NS + signal), first=first, second=second))
    wiring['submodelElements'] = [
        prop('DataOrigin', 'SyntheticExample'), coll('FieldEndpoints', endpoints), *bindings,
    ]
    attach(env, shells['PLC_Set'], wiring)
    return wiring


def add_terminal_node(hierarchy, wiring):
    entry = next(x for x in hierarchy['submodelElements'] if x['idShort'] == 'EntryNode')
    prefix = ('Entity', 'EntryNode')
    name = 'TerminalBlock_A'
    terminal = modelref('Submodel', hierarchy['id'], prefix, ('Entity', name))
    detailed = modelref('Submodel', wiring['id'], ('SubmodelElementCollection', 'FieldEndpoints'),
                        ('Entity', 'PanelTerminal_A'))
    prefix_semantic = 'https://admin-shell.io/idta/HierarchicalStructures/'
    entry['statements'].extend([
        dict(modelType='Entity', idShort=name, entityType='CoManagedEntity',
             semanticId=semantic(prefix_semantic + 'Node/1/0'), displayName=text('제어반 단자대', 'ko'),
             statements=[dict(modelType='RelationshipElement', idShort='SameAsFieldEndpoint',
                              semanticId=semantic(prefix_semantic + 'SameAs/1/0'),
                              first=terminal, second=detailed)]),
        dict(modelType='RelationshipElement', idShort='HasPart_' + name,
             semanticId=semantic(prefix_semantic + 'HasPart/1/0'),
             first=modelref('Submodel', hierarchy['id'], prefix), second=terminal),
    ])
    return terminal


def build(source, env):
    racks = tuple((rack, tuple(p for p in parts if p.name in REPRESENTATIVES[rack.name]))
                  for rack, parts in RACKS)
    build_hardware(source, env, racks=racks, links=PATTERN_LINKS, external_parts=(SERIAL_METER,),
                   lifecycle_parts=(None, FORMER_SERIAL, 'SerialModule_A'))
    shells = {x['idShort']: x for x in env['assetAdministrationShells']}
    plc = shells['PLC_Set']
    serial = app_model('SerialInterface', [
        prop('DataOrigin', 'SyntheticExample'),
        relem('LocalPort', modelref('Submodel', uid(NS + 'SerialModule_A:PhysicalPorts'),
                                   ('SubmodelElementCollection', 'RS485_A'))),
        relem('RemoteDevice', modelref('AssetAdministrationShell', shells[SERIAL_METER.name]['id'])),
        prop('PhysicalMode', 'TwoWireRS485'), prop('ProtocolExample', 'Modbus RTU'),
        prop('BaudRate', 9600, 'xs:unsignedInt'), prop('Parity', 'Even'),
        prop('DataBits', 8, 'xs:unsignedByte'), prop('StopBits', 1, 'xs:unsignedByte'),
        prop('UnitId', 7, 'xs:unsignedByte'),
    ])
    attach(env, shells['SerialModule_A'], serial)
    wiring = add_signal_patterns(env, shells)
    models = {x['idShort']: x for x in env['submodels'] if x['id'] in {
        r['keys'][0]['value'] for r in plc['submodels']
    }}
    terminal = add_terminal_node(models['HierarchicalStructures'], wiring)
    hardware = {e['idShort']: e for e in models['HardwareConfiguration']['submodelElements']}
    hardware['Mountings']['value'].append(coll('TerminalBlock_A', [
        relem('Component', terminal),
        relem('Parent', modelref('AssetAdministrationShell', plc['id'])),
        prop('Location', 'Panel DIN rail'), prop('Status', 'Installed'),
    ]))
    lifecycle = hardware['Lifecycle']
    lifecycle['value'].append(coll('FormerSerialReturnedToStock', [
        relem('Component', modelref('AssetAdministrationShell', shells[FORMER_SERIAL.name]['id'])),
        prop('Status', 'Spare'), prop('Location', 'Spare inventory'),
        prop('StoredOn', '2026-11-10', 'xs:date'),
    ]))
    # Preserve the actual nesting of the chassis, while identifying this file
    # as a selection of cases rather than a complete installation.
    plc['description'] = text('가상 연결·참조 패턴의 대표 예제입니다. 슬롯 배치는 사례 확인을 위한 발췌입니다.', 'ko')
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
        files = [(part['value'].lstrip('/'), part['contentType']) for part in find_files(env)]
        attachments = [(path, mime, archive.read(path)) for path, mime in files]
    out = args.out / 'PLC_Set_IDTA_Patterns_Example.aasx'
    write_package(out, build(args.templates, env), attachments)
    print(out)


if __name__ == '__main__':
    main()

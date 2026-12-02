"""Build the fictional PLC software and read-only data-flow AASX example."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from build_multi_asset_demo import prop, relem
from build_plc_idta_asset_example import (
    DOCUMENTS, MAKER, OUTPUT as ASSET_OUTPUT, RELEASE_DATE,
    build as build_assets, children, element, fields, load_template, semantic, submodel, text,
)
from build_plc_idta_example import TEMPLATE_ROOT, write_package
from build_template02_examples import ROOT, modelref, uid


OUTPUT = ROOT / 'data' / 'plc-idta-operations-example'
BASE_PACKAGE = ASSET_OUTPUT / 'PLC_Set_IDTA_Asset_Example.aasx'
TEMPLATES = {
    'software': ('Software Nameplate/1/0/3/IDTA 02007-1-0-3_Template_Software Nameplate.json',
                 'f676308f954a3d7845a9fa6a1648a5d67807534b9e887c27e32d3f50b4142b46'),
    'aid': ('Asset Interfaces Description/1/2/1/IDTA 02017_Template_Asset Interfaces Description.json',
            '93de448801671646b9a0cd3a7a5895160f470b15c12212d7e77919cc96f0a782'),
    'aimc': ('Asset Interfaces Mapping Configuration/2/0/1/IDTA 02027_Template_AIMC.json',
             '2d6699e52f002ed98eee26a9313e43d57bddff62d30263e944d636912a711c8b'),
    'history': ('Time Series Data/1/1/3/IDTA 02008-1-1-3_Template_TimeSeriesData.json',
                '1e20b966d04e723a8f0619b069ef9556963db4b692679782bc87971c62fd8f3d'),
}
APP_NAMESPACE = 'urn:plc-collector:example:operations:'
TAG = 'CompletedCycles'
TAG_SEMANTIC = semantic(APP_NAMESPACE + TAG)
TAG_TYPE = 'xs:unsignedShort'
REGISTER = 20
PERIOD_S = 1
ENDPOINT = 'modbus+tcp://192.0.2.32:502/1/'
SAMPLES = (
    ('2026-11-09T07:00:00Z', '120'),
    ('2026-11-09T07:00:01Z', '121'),
    ('2026-11-09T07:00:02Z', '122'),
)
PROGRAM_PATH = 'aasx/software/demo-cycle-counter.st'
PROGRAM_VERSION = '1.2.0'
PROGRAM_SOURCE = b"""(* Fictional example source. I/O mapping and deployment are illustrative. *)
PROGRAM DemoCycleCounter
VAR
    CycleComplete : BOOL;
    PreviousComplete : BOOL;
    CompletedCycles : UINT;
END_VAR

IF CycleComplete AND NOT PreviousComplete THEN
    IF CompletedCycles = UINT#65535 THEN
        CompletedCycles := UINT#0;
    ELSE
        CompletedCycles := CompletedCycles + UINT#1;
    END_IF;
END_IF;
PreviousComplete := CycleComplete;
END_PROGRAM
"""


def attach(env, shell, *models):
    env['submodels'].extend(models)
    shell.setdefault('submodels', []).extend(modelref('Submodel', sm['id']) for sm in models)


def app_model(name, elements):
    return submodel({'idShort': name, 'semanticId': semantic(APP_NAMESPACE + name)}, elements)


def add_software(env, cpu, template):
    definitions = children(template)
    product_uri = 'https://example.com/plc-demo/software/cycle-counter/releases/1.2.0'
    installation_uri = 'https://example.com/plc-demo/software/installations/cpu-a-0001'
    product_model = submodel(template, fields(template, {
        'SoftwareNameplateType': fields(definitions['SoftwareNameplateType'], {
            'URIOfTheProduct': product_uri, 'ManufacturerName': text(MAKER),
            'ManufacturerProductDesignation': text('Demo Cycle Counter'),
            'ManufacturerProductDescription': text('Fictional PLC counter source for the AASX example.'),
            'Version': PROGRAM_VERSION, 'ReleaseDate': RELEASE_DATE, 'BuildDate': RELEASE_DATE,
        }),
    }))
    installation_model = submodel(template, fields(template, {
        'SoftwareNameplateInstance': fields(definitions['SoftwareNameplateInstance'], {
            'InstanceName': 'Cycle Counter on CPU A', 'InstalledVersion': PROGRAM_VERSION,
            'InstallationDate': RELEASE_DATE,
        }),
    }))
    product_model['id'] = uid(APP_NAMESPACE + 'software-type-nameplate')
    installation_model['id'] = uid(APP_NAMESPACE + 'software-instance-nameplate')
    product = dict(modelType='AssetAdministrationShell', idShort='CycleCounterType',
                   id=uid(APP_NAMESPACE + 'software-type'),
                   assetInformation=dict(assetKind='Type', globalAssetId=product_uri))
    installation = dict(modelType='AssetAdministrationShell', idShort='CycleCounterInstallation',
                        id=uid(APP_NAMESPACE + 'software-instance'),
                        assetInformation=dict(assetKind='Instance', globalAssetId=installation_uri),
                        derivedFrom=modelref('AssetAdministrationShell', product['id']))
    env['assetAdministrationShells'].extend([product, installation])
    attach(env, product, product_model)
    attach(env, installation, installation_model)
    attach(env, cpu, app_model('SoftwareDeployment', [
        relem('SoftwareInstance', modelref('AssetAdministrationShell', installation['id'])),
        prop('DeploymentState', 'SyntheticExample'),
        dict(modelType='File', idShort='ProgramSource', contentType='text/plain', value='/' + PROGRAM_PATH),
        prop('SourceSHA256', hashlib.sha256(PROGRAM_SOURCE).hexdigest()),
    ]))


def aid(template):
    sm = submodel(template, [])
    interface_name = 'ModbusReadOnly'
    interface = children(template)['InterfaceTemplateForMODBUS']
    endpoint = children(interface)['EndpointMetadata']
    endpoint_fields = children(endpoint)
    security_name = 'nosec_sc'
    security_ref = modelref(
        'Submodel', sm['id'], ('SubmodelElementCollection', interface_name),
        ('SubmodelElementCollection', 'EndpointMetadata'),
        ('SubmodelElementCollection', 'securityDefinitions'),
        ('SubmodelElementCollection', security_name),
    )
    security_defs = endpoint_fields['securityDefinitions']
    nosec = children(security_defs)[security_name]
    endpoint_values = fields(endpoint, {
        'base': ENDPOINT,
        'security': [element(endpoint_fields['security']['value'][0], security_ref)],
        'securityDefinitions': [element(nosec, fields(nosec, {'scheme': 'nosec'}))],
    })
    interaction = children(interface)['InteractionMetadata']
    properties = children(interaction)['properties']
    definition = children(properties)['property_name']
    form = children(definition)['forms']
    values = fields(definition, {
        'title': 'Fictional completed cycle counter', 'type': 'integer',
        'valueSemantics': TAG_SEMANTIC,
        'forms': fields(form, {
            'href': f'{REGISTER}?quantity=1', 'modv_function': 'readInputRegisters',
            'modv_entity': 'InputRegister', 'modv_zeroBasedAddressing': 'true',
            'modv_type': 'xsd:unsignedShort', 'modv_mostSignificantByte': 'true',
        }),
    })
    sm['submodelElements'] = [element(interface, fields(interface, {
        'title': 'Fictional CPU Modbus TCP read interface',
        'EndpointMetadata': endpoint_values,
        'InteractionMetadata': fields(interaction, {
            'properties': [element(definition, values, idShort=TAG)],
        }),
    }), idShort=interface_name)]
    source = modelref('Submodel', sm['id'], *[
        ('SubmodelElementCollection', name)
        for name in (interface_name, 'InteractionMetadata', 'properties', TAG)
    ])
    return sm, source


def aimc(template, source, sink):
    configs = children(template)['MappingConfigurations']
    config = configs['value'][0]
    lists = children(config)
    source_item = lists['Sources']['value'][0]
    sink_item = lists['Sinks']['value'][0]
    values = fields(config, {
        'DefaultPollingInterval': str(PERIOD_S),
        'Sources': [element(source_item, fields(source_item, {'Source': source, 'SourceId': TAG}))],
        'Sinks': [element(sink_item, fields(sink_item, {'Sink': sink, 'SinkId': TAG}))],
    })
    return submodel(template, [element(configs, [element(config, values)])])


def time_series(template):
    defs = children(template)
    metadata = defs['Metadata']
    segment = children(defs['Segments'])['InternalSegment']
    records = children(segment)['Records']
    record = children(records)['Record']
    timestamp = dict(modelType='Property', idShort='UtcTime', valueType='xs:dateTime',
                     semanticId=semantic('https://admin-shell.io/idta/TimeSeries/UtcTime/1/1'))
    measure = dict(modelType='Property', idShort=TAG, valueType=TAG_TYPE, semanticId=TAG_SEMANTIC)
    return submodel(template, fields(template, {
        'Metadata': fields(metadata, {
            'Name': text('Fictional completed cycle count'),
            'Description': text('Synthetic UTC snapshots of the PLC_Set OperationalData counter.'),
            'Record': [timestamp, measure],
        }),
        'Segments': [element(segment, fields(segment, {
            'Name': text('Synthetic run 01'), 'RecordCount': str(len(SAMPLES)),
            'StartTime': SAMPLES[0][0], 'EndTime': SAMPLES[-1][0],
            'SamplingInterval': str(PERIOD_S), 'State': 'completed',
            'Records': [element(record, [
                dict(timestamp, value=instant), dict(measure, value=value),
            ], idShort=f'Record{i:02d}') for i, (instant, value) in enumerate(SAMPLES, 1)],
        }))],
    }))


def build(source, env):
    plc, cpu = env['assetAdministrationShells']
    templates = {name: load_template(source, name, TEMPLATES) for name in TEMPLATES}
    add_software(env, cpu, templates['software'])
    interface, source_ref = aid(templates['aid'])
    attach(env, cpu, interface)
    history = time_series(templates['history'])
    operational = app_model('OperationalData', [
        dict(prop(TAG, SAMPLES[-1][1], TAG_TYPE), semanticId=TAG_SEMANTIC),
        prop('LastObservationUtc', SAMPLES[-1][0], 'xs:dateTime'),
        prop('DataOrigin', 'SyntheticExample'),
        relem('History', modelref('Submodel', history['id'])),
    ])
    sink_ref = modelref('Submodel', operational['id'], ('Property', TAG))
    attach(env, plc, operational, aimc(templates['aimc'], source_ref, sink_ref), history)
    return env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--templates', type=Path, default=TEMPLATE_ROOT)
    parser.add_argument('--base-package', type=Path, default=BASE_PACKAGE)
    parser.add_argument('--out', type=Path, default=OUTPUT)
    args = parser.parse_args()
    env = build_assets(args.templates)
    with ZipFile(args.base_package) as archive:
        if json.loads(archive.read('aasx/data.json')) != env:
            raise ValueError('Expected the matching PLC asset example as the base package.')
        pdfs = [(f'aasx/documents/{name}', 'application/pdf', archive.read(f'aasx/documents/{name}'))
                for _, _, _, _, _, name, _ in DOCUMENTS]
    path = args.out / 'PLC_Set_IDTA_Operations_Example.aasx'
    write_package(path, build(args.templates, env), [*pdfs, (PROGRAM_PATH, 'text/plain', PROGRAM_SOURCE)])
    print(path)


if __name__ == '__main__':
    main()

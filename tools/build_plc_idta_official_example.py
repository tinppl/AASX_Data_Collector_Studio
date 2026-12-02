"""Create the official-submodel subset of the fictional PLC pattern package."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from build_plc_idta_asset_example import text
from build_plc_idta_example import write_package
from build_plc_idta_max_example import find_files
from build_plc_idta_patterns_example import OUTPUT as PATTERN_OUTPUT
from build_template02_examples import ROOT


SOURCE = PATTERN_OUTPUT / 'PLC_Set_IDTA_Patterns_Example.aasx'
OUTPUT = ROOT / 'data' / 'plc-idta-official-example' / 'PLC_Set_IDTA_Official_Example.aasx'
OFFICIAL = {
    'HierarchicalStructures': 'https://admin-shell.io/idta/HierarchicalStructures/1/1/Submodel',
    'HandoverDocumentation': '0173-1#01-AHF578#003',
    'Nameplate': 'https://admin-shell.io/idta/nameplate/3/0/Nameplate',
    'TechnicalData': '0173-1#01-AHX837#002',
    'SoftwareNameplate': 'https://admin-shell.io/idta/SoftwareNameplate/1/0',
    'AssetInterfacesDescription': 'https://admin-shell.io/idta/AssetInterfacesDescription/1/2/Submodel',
    'TimeSeries': 'https://admin-shell.io/idta/TimeSeries/1/1',
}


def element_named(elements, name):
    return next(e for e in elements if e.get('idShort') == name)


def official_subset(env):
    # AIMC is official, but this particular instance has an app-defined sink.
    env['submodels'] = [
        sm for sm in env['submodels']
        if sm['idShort'] in OFFICIAL
        and sm['semanticId']['keys'][0]['value'] == OFFICIAL[sm['idShort']]
    ]
    kept = {sm['id'] for sm in env['submodels']}
    for shell in env['assetAdministrationShells']:
        shell['submodels'] = [r for r in shell['submodels'] if r['keys'][0]['value'] in kept]

    hierarchy = element_named(env['submodels'], 'HierarchicalStructures')
    entry = element_named(hierarchy['submodelElements'], 'EntryNode')
    terminal = element_named(entry['statements'], 'TerminalBlock_A')
    # The co-managed terminal remains in the BOM. Its secondary app record is omitted.
    terminal.pop('statements')

    history = element_named(env['submodels'], 'TimeSeries')
    metadata = element_named(history['submodelElements'], 'Metadata')
    element_named(metadata['value'], 'Description')['value'] = text(
        'Synthetic UTC snapshots of the PLC cycle counter.')
    docs = element_named(env['submodels'], 'HandoverDocumentation')
    docs['description'] = text('가상 PLC의 초기 개념도와 학습용 매뉴얼입니다.', 'ko')
    plc = element_named(env['assetAdministrationShells'], 'PLC_Set')
    plc['description'] = text('공식 IDTA 서브모델 중심의 가상 PLC 서비스 초기 예제입니다.', 'ko')
    return env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=SOURCE)
    parser.add_argument('--out', type=Path, default=OUTPUT)
    args = parser.parse_args()
    with ZipFile(args.source) as source:
        env = official_subset(json.loads(source.read('aasx/data.json')))
        attachments = [
            (path, part['contentType'], source.read(path))
            for part in find_files(env) for path in [part['value'].lstrip('/')]
        ]
    write_package(args.out, env, attachments)
    print(args.out)


if __name__ == '__main__':
    main()

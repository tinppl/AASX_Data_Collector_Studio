"""Build four PLC AASX examples for distinct handover purposes."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
from zipfile import ZipFile

from build_plc_idta_asset_example import children, text
from build_plc_idta_example import write_package
from build_plc_idta_max_example import find_files
from build_plc_idta_operations_example import OUTPUT as OPERATIONS_OUTPUT
from build_template02_examples import ROOT


SOURCE = OPERATIONS_OUTPUT / 'PLC_Set_IDTA_Operations_Example.aasx'
OUTPUT = ROOT / 'data' / 'plc-idta-export-examples'
CORE = {'HierarchicalStructures', 'Nameplate', 'TechnicalData', 'HandoverDocumentation'}
EXAMPLES = {
    '01_Asset_Handover': (),
    '02_Read_Interface': ('AssetInterfacesDescription',),
    '03_AAS_Value_Mapping': ('AssetInterfacesDescription', 'AssetInterfacesMappingConfiguration', 'OperationalData'),
    '04_Handover_With_History': ('TimeSeries',),
}


def select_models(source, extra):
    selected = CORE.union(extra)
    models = [deepcopy(sm) for sm in source['submodels'] if sm['idShort'] in selected]
    kept = {sm['id'] for sm in models}
    shells = [
        deepcopy(shell) for shell in source['assetAdministrationShells']
        if shell['idShort'] in ('PLC_Set', 'CPU_A')
    ]
    for shell in shells:
        shell['submodels'] = [ref for ref in shell['submodels'] if ref['keys'][0]['value'] in kept]
    for sm in models:
        if sm['idShort'] == 'OperationalData':
            target = children(sm)['CompletedCycles']
            target.pop('value')
            sm['submodelElements'] = [target]
            sm['description'] = text('가상 AIMC가 값을 보낼 앱 정의 속성입니다. 수집 전이라 값은 비어 있습니다.', 'ko')
        elif sm['idShort'] == 'TimeSeries':
            meta = children(sm)['Metadata']
            children(meta)['Description']['value'] = text('Three synthetic UTC observations of completed cycles.')
    return {'assetAdministrationShells': shells, 'submodels': models}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=SOURCE)
    parser.add_argument('--out', type=Path, default=OUTPUT)
    args = parser.parse_args()
    with ZipFile(args.source) as archive:
        source = json.loads(archive.read('aasx/data.json'))
        for name, extra in EXAMPLES.items():
            env = select_models(source, extra)
            attachments = []
            for part in find_files(env):
                path = part['value'].lstrip('/')
                attachments.append((path, part['contentType'], archive.read(path)))
            write_package(args.out / (name + '.aasx'), env, attachments)
            print(args.out / (name + '.aasx'))


if __name__ == '__main__':
    main()

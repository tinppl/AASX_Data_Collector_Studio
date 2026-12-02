"""Build a synthetic PLC assembly using the published IDTA 02011 1.1.4 template."""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

from build_multi_asset_demo import CT, relationships
from build_template02_examples import ROOT, modelref, uid


TEMPLATE_ROOT = ROOT / 'data' / 'plc-idta-references-2026-11-09' / 'idta'
HIERARCHY_TEMPLATE = (
    Path('Hierarchical Structures enabling Bills of Material') / '1' / '1' / '4'
    / 'IDTA 02011-1-1-4_Template_HSEBoM.json'
)
TEMPLATE = TEMPLATE_ROOT / HIERARCHY_TEMPLATE
TEMPLATE_SHA256 = '9037bd2b50c7b850aa614c91727c4022e702b849e7e193b200481448bc774c82'
OUTPUT = ROOT / 'data' / 'plc-idta-example'

# Fictional mounting records. Only currently installed parts enter the hierarchy.
MOUNTINGS = (
    ('CPU_A', 'CPU', True),
    ('PowerModule_A', '전원 모듈', True),
    ('CommunicationModule_A', '통신 모듈', True),
    ('InputModule_A', '입력 모듈', True),
    ('FormerCommunicationModule', '철거한 통신 모듈', False),
)


def build_environment(template_path):
    raw = template_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != TEMPLATE_SHA256:
        raise ValueError('Expected the pinned IDTA 02011 1.1.4 JSON template.')
    template, = json.loads(raw)['submodels']
    definitions = {e['idShort']: e for e in template['submodelElements']}
    entry = definitions['EntryNode']
    parts = {e['idShort']: e for e in entry['statements']}
    archetype = definitions['ArcheType']

    shell_id = uid('idta-plc-example:shell')
    asset_id = uid('idta-plc-example:asset')
    submodel_id = uid('idta-plc-example:hierarchy')
    entry_path = ('Entity', 'EntryNode')
    entry_ref = modelref('Submodel', submodel_id, entry_path)
    nodes = [
        dict(modelType='Entity', idShort=name, entityType='CoManagedEntity',
             semanticId=parts['Node']['semanticId'], displayName=[dict(language='ko', text=role)])
        for name, role, installed in MOUNTINGS if installed
    ]
    edges = [
        dict(modelType='RelationshipElement', idShort='HasPart_' + node['idShort'],
             semanticId=parts['HasPart']['semanticId'], first=entry_ref,
             second=modelref('Submodel', submodel_id, entry_path, ('Entity', node['idShort'])))
        for node in nodes
    ]
    hierarchy = dict(
        modelType='Submodel', id=submodel_id, idShort='HierarchicalStructures',
        kind='Instance', semanticId=template['semanticId'],
        submodelElements=[
            dict(modelType='Entity', idShort='EntryNode', entityType='SelfManagedEntity',
                 semanticId=entry['semanticId'], globalAssetId=asset_id, statements=nodes + edges),
            dict(modelType='Property', idShort='ArcheType', valueType=archetype['valueType'],
                 semanticId=archetype['semanticId'], value='Full'),
        ],
    )
    shell = dict(
        modelType='AssetAdministrationShell', id=shell_id, idShort='PLC_Set',
        displayName=[dict(language='ko', text='가상 PLC 세트 A')],
        description=[dict(language='ko', text='IDTA 구성 계층 실습용 가상 자산입니다.')],
        assetInformation=dict(assetKind='Instance', globalAssetId=asset_id),
        submodels=[modelref('Submodel', submodel_id)],
    )
    return dict(assetAdministrationShells=[shell], submodels=[hierarchy])


def write_package(path, env, attachments=()):
    raw = (json.dumps(env, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    path.parent.mkdir(parents=True, exist_ok=True)
    types = ET.Element('Types', xmlns=CT)
    ET.SubElement(types, 'Default', Extension='rels',
                  ContentType='application/vnd.openxmlformats-package.relationships+xml')
    ET.SubElement(types, 'Default', Extension='json', ContentType='application/json')
    ET.SubElement(types, 'Override', PartName='/aasx/aasx-origin', ContentType='text/plain')
    for name, content_type, _ in attachments:
        ET.SubElement(types, 'Override', PartName='/' + name, ContentType=content_type)
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml', ET.tostring(types, encoding='utf-8', xml_declaration=True))
        archive.writestr('_rels/.rels', relationships([('aasx-origin', '/aasx/aasx-origin')]))
        archive.writestr('aasx/aasx-origin', '')
        archive.writestr('aasx/_rels/aasx-origin.rels', relationships([('aas-spec', '/aasx/data.json')]))
        archive.writestr('aasx/data.json', raw)
        if attachments:
            archive.writestr('aasx/_rels/data.json.rels', relationships([
                ('aas-suppl', '/' + name) for name, _, _ in attachments
            ]))
            for name, _, payload in attachments:
                archive.writestr(name, payload)
    path.with_suffix('.json').write_bytes(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--template', type=Path, default=TEMPLATE)
    parser.add_argument('--out', type=Path, default=OUTPUT)
    args = parser.parse_args()
    path = args.out / 'PLC_Set_IDTA_02011.aasx'
    write_package(path, build_environment(args.template))
    print(path)


if __name__ == '__main__':
    main()

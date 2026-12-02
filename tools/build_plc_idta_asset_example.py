"""Expand the PLC hierarchy example with an independent CPU and handover documents."""
import argparse
import hashlib
import json
from pathlib import Path

from build_plc_idta_example import HIERARCHY_TEMPLATE, TEMPLATE_ROOT, build_environment, write_package
from build_template02_examples import ROOT, modelref, uid


OUTPUT = ROOT / 'data' / 'plc-idta-asset-example'
CPU_ASSET = 'https://example.com/plc-demo/assets/cpu-a-0001'
MAKER = 'Example Controls'
PRODUCT = 'Example CPU A'
ORDER_CODE = 'EX-CPU-A-01'
ARTICLE = 'EX-1001'
RELEASE_DATE = '2026-11-09'
TEMPLATES = {
    'nameplate': ('Digital nameplate/3/0/3/IDTA 02006-3-0-3_Template_Digital Nameplate.json',
                  '79dd7e957964411925e5a3119def8c08fed775b6d942133c664b77304e50a217'),
    'contact': ('Contact Information/1/0/4/IDTA 02002-1-0-4_Template_ContactInformation.json',
                '9b5ceca6c1566ea26f71e02a8622fa3ee922e49f958c1a50fd5f9ee7365f5aa9'),
    'technical': ('Technical_Data/2/0/4/IDTA 02003_2-0-4_Template_TechnicalData.json',
                  'e4b08344b587053dff4dc5095966b1d32ba91b5f97a0769d4cb59e8f48631327'),
    'handover': ('Handover Documentation/2/0/4/IDTA 02004-2-0-4_Template_HandoverDocumentation.json',
                 '8f70b43b78d2401780b644827b497f50c57e703cd019f509f70733670c18f686'),
}
DOCUMENTS = (
    ('PLC-A-W01', 'Wiring overview', '02-02', 'Drawings, plans',
     'Functional paths between the fictional modules.', 'wiring-overview.pdf', True),
    ('PLC-A-M01', 'Operator handbook', '03-02', 'Operation',
     'How to navigate and interpret the fictional PLC set in the AASX.', 'operator-handbook.pdf', False),
)


def load_template(source, name, templates=TEMPLATES):
    path, expected_hash = templates[name]
    raw = (source / path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_hash:
        raise ValueError(f'Unexpected IDTA template bytes: {path}')
    template, = json.loads(raw)['submodels']
    return template


def children(definition):
    return {e['idShort']: e for e in definition.get('submodelElements', definition.get('value', []))}


def text(value, language='en'):
    return [{'language': language, 'text': value}]


def semantic(value):
    return {'type': 'ExternalReference', 'keys': [{'type': 'GlobalReference', 'value': value}]}


def element(definition, value, **updates):
    keys = ('modelType', 'idShort', 'semanticId', 'supplementalSemanticIds', 'valueType',
            'typeValueListElement', 'valueTypeListElement', 'semanticIdListElement',
            'orderRelevant', 'contentType')
    fields = {key: definition[key] for key in keys if key in definition}
    return {**fields, 'value': value, **updates}


def fields(definition, values):
    definitions = children(definition)
    return [element(definitions[name], value) for name, value in values.items()]


def submodel(definition, elements):
    return {
        'modelType': 'Submodel', 'kind': 'Instance', 'idShort': definition['idShort'],
        'id': uid('idta-plc-asset-example:' + definition['idShort']),
        'semanticId': definition['semanticId'], 'submodelElements': elements,
    }


def nameplate(template, contact):
    address = children(template)['AddressInformation']
    entries = fields(children(contact)['ContactInformation'], {
        'Street': text('100 Example Road'), 'Zipcode': text('00000'),
        'CityTown': text('Example City'), 'NationalCode': text('KR'),
    })
    return submodel(template, fields(template, {
        'URIOfTheProduct': CPU_ASSET, 'ManufacturerName': text(MAKER),
        'ManufacturerProductDesignation': text(PRODUCT), 'AddressInformation': entries,
        'ManufacturerProductFamily': text('Example modular PLC'),
        'ManufacturerProductType': 'Programmable logic controller CPU',
        'OrderCodeOfManufacturer': ORDER_CODE, 'ProductArticleNumberOfManufacturer': ARTICLE,
        'SerialNumber': 'EX-CPU-A-0001', 'DateOfManufacture': '2026-10-01',
        'HardwareVersion': 'A1', 'FirmwareVersion': '1.4.0',
    }))


def technical_data(template):
    definitions = children(template)
    general = fields(definitions['GeneralInformation'], {
        'ManufacturerName': MAKER, 'ManufacturerProductDesignation': text(PRODUCT),
        'ManufacturerArticleNumber': ARTICLE, 'ManufacturerOrderCode': ORDER_CODE,
    })
    area_template = definitions['TechnicalPropertyAreas']['value'][0]
    # Property semantics and voltage-type code from the pinned official 02003 sample.
    temperature = dict(modelType='Property', idShort='MaximumAmbientTemperature',
                       valueType='xs:long', value='55', semanticId=semantic('0173-1#02-BAA039#012'),
                       displayName=text('Maximum ambient temperature (°C)'))
    voltage = dict(modelType='Property', idShort='OperatingVoltageType', valueType='xs:string',
                   value='DC', semanticId=semantic('0173-1#02-BAC064#011'),
                   valueId=semantic('0173-1#07-BAA318#005'))
    return submodel(template, fields(template, {
        'GeneralInformation': general,
        'TechnicalPropertyAreas': [element(area_template, [temperature, voltage])],
        'FurtherInformation': fields(definitions['FurtherInformation'], {
            'TextStatement': text('Synthetic specifications for the training asset.'),
            'ValidDate': RELEASE_DATE,
        }),
    }))


def handover(template, documents):
    listing = children(template)['Documents']
    doc_definition = listing['value'][0]
    defs = children(doc_definition)
    id_entry = defs['DocumentIds']['value'][0]
    class_entry = defs['DocumentClassifications']['value'][0]
    version_entry = defs['DocumentVersions']['value'][0]
    version_fields = children(version_entry)
    records = []
    for doc_id, title, class_id, class_name, description, filename, _ in documents:
        version = element(version_entry, fields(version_entry, {
            'Language': [element(version_fields['Language']['value'][0], 'en')],
            'Version': '1.0', 'Title': text(title), 'Description': text(description),
            'StatusSetDate': RELEASE_DATE, 'StatusValue': 'Released',
            'OrganizationShortName': MAKER, 'OrganizationOfficialName': MAKER,
            'DigitalFiles': [element(version_fields['DigitalFiles']['value'][0],
                                     '/aasx/documents/' + filename)],
        }))
        records.append(element(doc_definition, fields(doc_definition, {
            'DocumentIds': [element(id_entry, fields(id_entry, {
                'DocumentDomainId': 'https://example.com/plc-demo/documents',
                'DocumentIdentifier': doc_id, 'DocumentIsPrimary': 'true',
            }))],
            'DocumentClassifications': [element(class_entry, fields(class_entry, {
                'ClassId': class_id, 'ClassName': text(class_name),
                'ClassificationSystem': 'VDI 2770 Blatt 1:2020',
            }))],
            'DocumentVersions': [version],
        })))
    return submodel(template, [element(listing, records)])


def build(source):
    env = build_environment(source / HIERARCHY_TEMPLATE)
    entry = env['submodels'][0]['submodelElements'][0]
    cpu_node = next(node for node in entry['statements'] if node['idShort'] == 'CPU_A')
    cpu_node.update(entityType='SelfManagedEntity', globalAssetId=CPU_ASSET)

    models = {name: load_template(source, name) for name in TEMPLATES}
    cpu_models = [nameplate(models['nameplate'], models['contact']), technical_data(models['technical'])]
    doc_model = handover(models['handover'], DOCUMENTS)
    env['assetAdministrationShells'][0]['submodels'].append(modelref('Submodel', doc_model['id']))
    env['assetAdministrationShells'].append({
        'modelType': 'AssetAdministrationShell', 'idShort': 'CPU_A',
        'id': uid('idta-plc-asset-example:cpu-shell'),
        'displayName': text('가상 CPU A', 'ko'),
        'description': text('명판과 기술 사양을 독립적으로 교환하는 가상 CPU입니다.', 'ko'),
        'assetInformation': {'assetKind': 'Instance', 'globalAssetId': CPU_ASSET},
        'submodels': [modelref('Submodel', sm['id']) for sm in cpu_models],
    })
    env['submodels'].extend([doc_model, *cpu_models])
    return env


def main():
    from build_plc_idta_handover import handover_pdf

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--templates', type=Path, default=TEMPLATE_ROOT)
    parser.add_argument('--out', type=Path, default=OUTPUT)
    args = parser.parse_args()
    env = build(args.templates)
    pdfs = [(f'aasx/documents/{filename}', 'application/pdf', handover_pdf(title, doc_id, wiring))
            for doc_id, title, _, _, _, filename, wiring in DOCUMENTS]
    path = args.out / 'PLC_Set_IDTA_Asset_Example.aasx'
    write_package(path, env, pdfs)
    for name, _, data in pdfs:
        (args.out / Path(name).name).write_bytes(data)
    print(path)


if __name__ == '__main__':
    main()

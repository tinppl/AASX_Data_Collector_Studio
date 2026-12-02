"""Bounded optional authoring sections. No network or device execution."""
import base64
import copy
import json
import re

SECTIONS = ('technical', 'documents', 'relations', 'concepts', 'operations', 'consultation')
FIELDS = {
 'technical': ('name', 'value', 'value_type', 'unit', 'semantic_id', 'definition'),
 'documents': ('name', 'content_type', 'content'),
 'relations': ('name', 'source', 'target', 'kind'),
 'concepts': ('id', 'name', 'definition', 'unit'),
 'operations': ('name', 'kind', 'trigger', 'description'),
 'consultation': ('equipment', 'quantity', 'reason', 'evidence', 'status'),
}
PROJECT_FIELDS = ('customer', 'factory', 'process', 'owner', 'due_date', 'stage', 'objective')
NAMEPLATE_FIELDS = ('manufacturer_name', 'product_designation', 'order_code', 'street', 'city', 'country', 'zip_code')
TYPES = ('xs:string', 'xs:double', 'xs:integer', 'xs:boolean', 'xs:anyURI')


def iri(value):
    return bool(re.fullmatch(r'[A-Za-z][A-Za-z0-9+.-]*:\S+', value))


def normalize(raw):
    if not isinstance(raw, dict):
        raise ValueError('확장 정보는 객체여야 합니다.')
    result = {}
    if set(raw) - set(SECTIONS) - {'project', 'nameplate', 'external'}:
        raise ValueError('지원하지 않는 확장 항목이 있습니다. 원본을 유지하고 지원 여부를 확인하세요.')
    def text(value, limit=2000):
        if not isinstance(value, str) or len(value) > limit or any(ord(c) < 32 and c not in '\n\t' or 0xD800 <= ord(c) <= 0xDFFF for c in value):
            raise ValueError('확장 정보의 텍스트 형식/길이를 확인하세요.')
        return value.strip()
    for section in ('project', 'nameplate'):
        if section not in raw:
            continue
        if not isinstance(raw[section], dict):
            raise ValueError(section + ': 객체 형식이 필요합니다.')
        fields = PROJECT_FIELDS if section == 'project' else NAMEPLATE_FIELDS
        result[section] = {k: text(raw[section].get(k, '')) for k in fields}
    size = 0
    for section in SECTIONS:
        if section not in raw:
            continue
        rows = raw[section]
        if not isinstance(rows, list) or len(rows) > 50:
            raise ValueError(section + ': 최대 50개까지 입력하세요.')
        result[section] = []
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError(section + ': 행은 객체여야 합니다.')
            clean = {k: text(row.get(k, ''), 800000 if k == 'content' else 2000) for k in FIELDS[section]}
            if section == 'technical':
                clean['value_type'] = clean['value_type'] or 'xs:string'
                if clean['value_type'] not in TYPES:
                    raise ValueError('기술 사양의 자료형을 확인하세요.')
                v = clean['value']
                if clean['value_type'] == 'xs:integer' and not re.fullmatch(r'[+-]?\d+', v):
                    raise ValueError('정수 사양의 값을 확인하세요.')
                if clean['value_type'] == 'xs:double':
                    import math
                    if not math.isfinite(float(v)):
                        raise ValueError('실수 사양은 유한한 숫자여야 합니다.')
                if clean['value_type'] == 'xs:boolean' and v not in ('true', 'false'):
                    raise ValueError('논리 사양은 true 또는 false입니다.')
                if clean['value_type'] == 'xs:anyURI' and not iri(v):
                    raise ValueError('URI 사양은 IRI로 입력하세요.')
                if clean['semantic_id'] and not iri(clean['semantic_id']):
                    raise ValueError('기술 사양 의미 식별자는 IRI로 입력하세요.')
            if section == 'relations' and not all(iri(clean[k]) for k in ('source', 'target')):
                raise ValueError('관계의 출발·도착 설비 ID는 IRI로 입력하세요.')
            if section == 'documents':
                if clean['content_type'] not in ('application/pdf', 'image/png', 'image/jpeg', 'text/plain', 'text/csv', 'application/json'):
                    raise ValueError('첨부 문서 형식을 확인하세요. PDF/PNG/JPEG/TXT/CSV/JSON만 지원합니다.')
                data = base64.b64decode(clean['content'], validate=True)
                size += len(data)
                if size > 512 * 1024:
                    raise ValueError('첨부 문서 합계는 512KB 이하여야 합니다.')
            result[section].append(clean)
    for row in result.get('concepts', []):
        if not re.match(r'^[A-Za-z][A-Za-z0-9+.-]*:\S+$', row['id']):
            raise ValueError('개념 설명 ID는 고유 IRI로 입력하세요.')
    ids = [r['id'] for r in result.get('concepts', [])]
    if len(ids) != len(set(ids)):
        raise ValueError('개념 설명 ID가 중복됩니다.')
    if 'external' in raw:
        external = raw['external']
        if not isinstance(external, dict) or set(external) != {'environment', 'parts'}:
            raise ValueError('외부 모델 보존 정보 형식을 확인하세요.')
        env, parts = external['environment'], external['parts']
        if not isinstance(env, dict) or not isinstance(parts, dict) or len(parts) > 100:
            raise ValueError('외부 모델 보존 범위를 초과했습니다.')
        if len(json.dumps(env, ensure_ascii=True, allow_nan=False)) > 700000:
            raise ValueError('보존할 외부 모델이 너무 큽니다.')
        for key in ('assetAdministrationShells', 'submodels', 'conceptDescriptions'):
            if key in env and (not isinstance(env[key], list) or any(not isinstance(r, dict) or not isinstance(r.get('id'), str) for r in env[key])):
                raise ValueError('외부 모델 목록 형식을 확인하세요.')
        total = 0
        for path, content in parts.items():
            if not isinstance(path, str) or not re.fullmatch(r'aasx/retained/[A-Za-z0-9_-]+', path):
                raise ValueError('보존 파일 경로 형식을 확인하세요.')
            total += len(base64.b64decode(content, validate=True))
        if total > 512 * 1024:
            raise ValueError('외부 첨부 보존은 합계 512KB까지 지원합니다. 원본 파일을 사용하세요.')
        result['external'] = copy.deepcopy(external)
    return result


def reference(value):
    return {'type': 'ExternalReference', 'keys': [{'type': 'GlobalReference', 'value': value}]}


def sections(ext, subid):
    """Application profiles are explicitly named; no claim of IDTA conformity."""
    models, concepts, parts = [], [], {}
    def prop(name, value, dtype='xs:string'):
        return {'modelType': 'Property', 'idShort': name, 'valueType': dtype, 'value': value}
    def model(name, elements):
        models.append({'modelType': 'Submodel', 'id': subid(name), 'idShort': name, 'kind': 'Instance',
          'semanticId': reference('urn:plc-collector:submodel:' + name + ':1'), 'submodelElements': elements})
    for section, title in (('technical', 'TechnicalSpecifications'), ('relations', 'ProcessRelations'),
                           ('operations', 'OperationDescriptions'), ('consultation', 'EngineeringReview')):
        elements = []
        for i, row in enumerate(ext.get(section, [])):
            if section == 'technical':
                value = prop('Value', row['value'], row['value_type'])
                if row['semantic_id']:
                    value['semanticId'] = reference(row['semantic_id'])
                children = [prop('Name', row['name']), value, prop('Unit', row['unit']), prop('Definition', row['definition'])]
            elif section == 'relations':
                children = [prop('Name', row['name']), prop('Kind', row['kind']),
                    {'modelType': 'RelationshipElement', 'idShort': 'Link', 'first': reference(row['source']), 'second': reference(row['target'])}]
            else:
                children = [prop(k.title().replace('_', ''), row[k]) for k in FIELDS[section]]
            elements.append({'modelType': 'SubmodelElementCollection', 'idShort': 'Item' + str(i + 1), 'value': children})
        if elements:
            model(title, elements)
    if ext.get('project'):
        model('ProjectContext', [prop(k.title().replace('_', ''), v) for k, v in ext['project'].items()])
    if ext.get('nameplate'):
        # Authoring draft only: official AddressInformation drop-in validation is pending.
        model('NameplateDraft', [prop(k.title().replace('_', ''), v) for k, v in ext['nameplate'].items()])
    docs = []
    for i, row in enumerate(ext.get('documents', [])):
        path = 'aasx/documents/document_' + str(i + 1)
        parts[path] = base64.b64decode(row['content'], validate=True)
        docs.append({'modelType': 'SubmodelElementCollection', 'idShort': 'Document' + str(i + 1), 'value': [prop('Title', row['name']),
          {'modelType': 'File', 'idShort': 'DigitalFile', 'contentType': row['content_type'], 'value': '/' + path}]})
    if docs:
        model('Documentation', docs)
    for i, row in enumerate(ext.get('concepts', [])):
        concepts.append({'modelType': 'ConceptDescription', 'id': row['id'], 'idShort': 'Concept' + str(i + 1),
          'displayName': [{'language': 'ko', 'text': row['name'] or row['id']}],
          'description': [{'language': 'ko', 'text': row['definition'] + (' / 단위: ' + row['unit'] if row['unit'] else '')}]})
    return models, concepts, parts

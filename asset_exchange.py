"""Select existing source submodels for a workspace handover, without contacting assets."""
import base64
from urllib.parse import urlsplit

import aas_service as aas

CONNECTIONS = 'urn:aasx-studio:asset-connections:1'
EQUIPMENT_RELATIONS = ('포트 연결', '제어 대상', '도킹')


def dictionaries(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from dictionaries(child)
    elif isinstance(value, list):
        for child in value:
            yield from dictionaries(child)


def references(sm, key_type):
    return {keys[0]['value'] for ref in dictionaries(sm)
            if ref.get('type') == 'ModelReference' and (keys := ref.get('keys'))
            and keys[0].get('type') == key_type}


def source_options(db, state, env, digest):
    shells = {s['id']:s for s in env['assetAdministrationShells']}
    allowed = {sha for a in state['assets'] if a['shell'] in shells for sha in a['sources']}
    if digest not in allowed:
        raise ValueError('선택 자산의 원본을 확인하세요.')
    filename, content = db.execute('SELECT filename, content FROM sources WHERE sha=?', (digest,)).fetchone()
    src = aas.inspect_upload(filename, content, preserve_all=True)['preserved']
    original = src.get('environment', {})
    models = {m['id']:m for m in original.get('submodels', [])}
    options, owners = {}, {}
    for shell in original.get('assetAdministrationShells', []):
        if shell['id'] not in shells:
            continue
        for ref in shell.get('submodels', []):
            keys = ref.get('keys', [])
            m = models.get(keys[0]['value']) if len(keys) == 1 else None
            if m is None:
                continue
            identifier = m['id']
            semantic = [k.get('value','') for k in (m.get('semanticId') or {}).get('keys', [])]
            if any(value in semantic for value in ('https://admin-shell.io/idta/HierarchicalStructures/1/1/Submodel',
                                                   'urn:aasx-studio:asset-registration:1', CONNECTIONS)):
                continue
            owners.setdefault(identifier, []).append(shell['id'])
            options[identifier] = dict(id=identifier, name=m.get('idShort') or identifier,
                                       semantic=semantic, requires=sorted(references(m,'Submodel')-{identifier}))
    return src, models, owners, list(options.values())


def append_models(db, state, env, digest, selected):
    src, models, owners, options = source_options(db,state,env,digest)
    allowed = {o['id'] for o in options}
    if not isinstance(selected,list) or not all(isinstance(x,str) and x in allowed for x in selected):
        raise ValueError('내보낼 원본 항목을 다시 선택하세요.')
    selected = set(selected)
    known = {m['id'] for m in env['submodels']}
    shell_ids = {s['id'] for s in env['assetAdministrationShells']}
    parts, mime, concepts = {}, {}, set()
    original_cds = {c['id']:c for c in src['environment'].get('conceptDescriptions', [])}
    for ident in sorted(selected):
        m = models[ident]
        if ident in known:
            raise ValueError('생성한 모델과 원본 모델의 ID가 겹칩니다.')
        missing = references(m,'Submodel') - selected
        if missing or references(m,'AssetAdministrationShell') - shell_ids:
            raise ValueError('참조 대상도 포함하세요. ' + (m.get('idShort') or ident) + ' → ' +
                             ', '.join(models.get(k,{}).get('idShort',k) for k in sorted(missing)))
        for n in dictionaries(m):
            if n.get('type') in ('ExternalReference','ModelReference'):
                concepts.update(k.get('value') for k in n.get('keys',[]) if k.get('value') in original_cds)
            if n.get('modelType') == 'File' and n.get('value'):
                path = n['value'].lstrip('/')
                if path in src['parts']:
                    parts[path] = base64.b64decode(src['parts'][path],validate=True)
                    mime[path] = n['contentType']
                elif not urlsplit(n['value']).scheme:
                    raise ValueError('원본 첨부를 찾을 수 없습니다. ' + n['value'])
        env['submodels'].append(m)
        for s in env['assetAdministrationShells']:
            if s['id'] in owners[ident]:
                s.setdefault('submodels',[]).append(dict(type='ModelReference', keys=[dict(type='Submodel',value=ident)]))
    if concepts:
        env['conceptDescriptions'] = [original_cds[c] for c in sorted(concepts)]
    return parts,mime

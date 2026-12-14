"""Select existing source submodels for a workspace handover, without contacting assets."""
import base64
from copy import deepcopy
from urllib.parse import urlsplit

import aas_service as aas

CONNECTIONS = 'urn:aasx-studio:asset-connections:1'
EQUIPMENT_RELATIONS = ('포트 연결', '제어 대상', '도킹')
GENERATED_MODELS = ('https://admin-shell.io/idta/HierarchicalStructures/1/1/Submodel',
                    'urn:aasx-studio:asset-registration:1', CONNECTIONS)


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


def dependency_set(selected, models, shells, owners, known_models, known_shells):
    included, extra_shells, missing = set(), set(), set()
    pending = list(selected)
    while pending:
        key = pending.pop()
        if key in included or key in known_models:
            continue
        model = models.get(key)
        if not model:
            missing.add(key)
            continue
        included.add(key)
        pending.extend(references(model, 'Submodel') - included)
        for shell in references(model, 'AssetAdministrationShell') - known_shells:
            (extra_shells if shell in shells else missing).add(shell)
        holders = owners.get(key, set())
        if holders and holders.isdisjoint(known_shells):
            extra_shells.update(holders)
    return included, extra_shells, missing


def source_options(db, state, env, digest):
    shells = {s['id']:s for s in env['assetAdministrationShells']}
    allowed = {sha for a in state['assets'] if a['shell'] in shells for sha in a['sources']}
    if digest not in allowed:
        raise ValueError('선택 자산의 원본을 확인하세요.')
    filename, content = db.execute('SELECT filename, content FROM sources WHERE sha=?', (digest,)).fetchone()
    src = aas.inspect_upload(filename, content, preserve_all=True)['preserved']
    original = src.get('environment', {})
    models = {m['id']:m for m in original.get('submodels', [])}
    original_shells = {s['id']:s for s in original.get('assetAdministrationShells', [])}
    known_models = {m['id'] for m in env['submodels']}
    options, owners = {}, {}
    for shell in original_shells.values():
        for identifier in references(shell.get('submodels', []), 'Submodel') & models.keys():
            owners.setdefault(identifier, set()).add(shell['id'])
    for shell in original.get('assetAdministrationShells', []):
        for ref in shell.get('submodels', []):
            keys = ref.get('keys', [])
            m = models.get(keys[0]['value']) if len(keys) == 1 else None
            if m is None:
                continue
            identifier = m['id']
            semantic = [k.get('value','') for k in (m.get('semanticId') or {}).get('keys', [])]
            if shell['id'] not in shells or any(value in semantic for value in GENERATED_MODELS):
                continue
            related, assets, missing = dependency_set([identifier],models,original_shells,owners,known_models,shells.keys())
            options[identifier] = dict(id=identifier, name=m.get('idShort') or identifier,
                                       semantic=semantic, requires=sorted(related-{identifier}),
                                       dependencies=[models[k].get('idShort') or k for k in sorted(related-{identifier})],
                                       assets=[original_shells[k].get('idShort') or k for k in sorted(assets)],
                                       missing=sorted(missing))
    return src, models, owners, list(options.values())


def append_models(db, state, env, digest, selected):
    src, models, owners, options = source_options(db,state,env,digest)
    allowed = {o['id'] for o in options}
    if not isinstance(selected,list) or not all(isinstance(x,str) and x in allowed for x in selected):
        raise ValueError('내보낼 원본 항목을 다시 선택하세요.')
    known = {m['id'] for m in env['submodels']}
    shell_ids = {s['id'] for s in env['assetAdministrationShells']}
    original_shells = {s['id']:s for s in src['environment'].get('assetAdministrationShells', [])}
    selected, extra_shells, missing = dependency_set(selected,models,original_shells,owners,known,shell_ids)
    if missing:
        raise ValueError('원본에서 참조 대상을 찾을 수 없습니다. ' + ', '.join(sorted(missing)))
    for key in sorted(extra_shells):
        shell = deepcopy(original_shells[key])
        shell.pop('submodels', None)
        env['assetAdministrationShells'].append(shell)
    parts, mime, concepts = {}, {}, set()
    original_cds = {c['id']:c for c in src['environment'].get('conceptDescriptions', [])}
    for ident in sorted(selected):
        m = models[ident]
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
            if s['id'] in owners.get(ident, ()):
                s.setdefault('submodels',[]).append(dict(type='ModelReference', keys=[dict(type='Submodel',value=ident)]))
    if concepts:
        env['conceptDescriptions'] = [original_cds[c] for c in sorted(concepts)]
    return parts,mime

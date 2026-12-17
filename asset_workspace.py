"""Local equipment register. All edits and their history commit together."""
import base64
import hashlib
import json
import re
import sqlite3
import uuid
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path

import aas_service as aas
import asset_exchange
from platform_service import Portfolio

FIELDS = ('manufacturer', 'model', 'serial', 'location', 'spec', 'document', 'protocol',
          'address', 'datatype', 'unit', 'signal', 'target', 'collectionScope')
HS = 'https://admin-shell.io/idta/HierarchicalStructures/'
REGISTER = 'urn:aasx-studio:asset-registration:1'
ROLE_FIELDS = ('slots', 'ports', 'channels', 'firmware', 'power', 'payload', 'reach',
               'travel', 'force', 'stroke', 'capacity', 'volume', 'tooling', 'map')
PUBLIC_FIELDS = ('manufacturer', 'model', 'serial', 'location', 'spec', 'document') + ROLE_FIELDS
EXAMPLE_FILE = Path(__file__).resolve().parent / 'examples' / 'process-board-factory.json'


def required(value, label, limit=512):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(label + ' 값을 확인하세요.')
    return value.strip()


class WorkspaceConflict(ValueError):
    """The requested change was based on an older workspace."""


def asset_fields(body):
    fields = body.get('fields', {})
    if not isinstance(fields, dict) or any(
        key not in FIELDS + ROLE_FIELDS or not isinstance(value, str) or len(value) > 4096
        for key, value in fields.items()
    ):
        raise ValueError('상세 입력을 확인하세요.')
    normalized = {key: value.strip() for key, value in fields.items()}
    if normalized.get('collectionScope', '') not in ('', 'target', 'excluded'):
        raise ValueError('수집 대상 여부를 확인하세요.')
    return normalized


def uid():
    return 'urn:uuid:' + str(uuid.uuid4())


def make_asset(name, kind, global_id='', shell_id=''):
    return dict(id=global_id or uid(), shell=shell_id or uid(), name=required(name, '이름'),
                kind=required(kind, '종류'), parent='', slot='', fields={}, sources=[])


def asset(state, key):
    found = next((a for a in state['assets'] if a['id'] == key), None)
    if not found:
        raise ValueError('자산을 다시 선택하세요.')
    return found


def record(state, item, message):
    state['history'].append(dict(asset=item['id'], time=datetime.now(timezone.utc).isoformat(), message=message))


def place(state, item, parent, slot):
    if not isinstance(slot, str) or len(slot) > 100:
        raise ValueError('장착 위치를 확인하세요.')
    slot = slot.strip()
    if slot.isdecimal():
        slot = str(int(slot)).zfill(2)
    if slot and not parent:
        raise ValueError('슬롯을 지정할 랙을 선택하세요.')
    ancestor = parent
    while ancestor:
        if ancestor == item['id']:
            raise ValueError('자기 자신이나 그 하위에 장착할 수 없습니다.')
        ancestor = asset(state, ancestor)['parent']
    if parent and slot and any(a['id'] != item['id'] and a['parent'] == parent
                               and a['slot'].casefold() == slot.casefold() for a in state['assets']):
        raise ValueError('사용 중인 장착 위치입니다. 다른 위치를 선택하세요.')
    old = asset(state, item['parent'])['name'] if item['parent'] else '독립'
    dest = asset(state, parent)['name'] if parent else '독립'
    if (item['parent'], item['slot']) != (parent, slot):
        if item['parent'] != parent:
            item.pop('confirmed_component_of', None)
        record(state, item, f"{old} {item['slot']} → {dest} {slot}".strip())
        for link in state['links']:
            if item['id'] in (link['a'], link['b']):
                link['review'] = True
        item.update(parent=parent, slot=slot)


def meaning(node):
    ref = node.get('semanticId')
    return [k.get('value') for k in ref.get('keys', []) if isinstance(k, dict)] if isinstance(ref, dict) else []


def display_name(node, fallback):
    labels = [v for v in node.get('displayName') or [] if isinstance(v, dict) and isinstance(v.get('text'),str)]
    return next((v['text'] for v in labels if v.get('language')=='ko'), labels[0]['text'] if labels else fallback)


def model_ref(keys):
    return dict(type='ModelReference', keys=[dict(type=t, value=v) for t, v in keys])


def semantic(suffix):
    return dict(type='ExternalReference', keys=[dict(type='GlobalReference', value=HS + suffix)])


def shell_for(item):
    return dict(modelType='AssetAdministrationShell', id=item['shell'],
                idShort='Asset_' + uuid.uuid5(uuid.NAMESPACE_URL, item['id']).hex,
                displayName=[dict(language='ko', text=item['name'])],
                assetInformation=dict(assetKind=item.get('assetKind', 'Instance'), globalAssetId=item['id']))


def add_connections(state, start, shells, models):
    included = {s['assetInformation']['globalAssetId'] for s in shells}
    primary = included.copy()
    elements = []
    for link in state['links']:
        if link['kind'] not in asset_exchange.EQUIPMENT_RELATIONS or primary.isdisjoint((link['a'], link['b'])):
            continue
        ends = []
        for key in ('a', 'b'):
            item = asset(state, link[key])
            if item['id'] not in included:
                shells.append(shell_for(item))
                included.add(item['id'])
            ends.append(model_ref([('AssetAdministrationShell', item['shell'])]))
        attributes = dict(kind=link['kind'], start=link['start'], end=link['end'],
                          review='true' if link['review'] else 'false')
        elements.append(dict(modelType='AnnotatedRelationshipElement', idShort=f'Connection_{len(elements)+1}',
                             first=ends[0], second=ends[1],
                             annotations=[aas.property_(key, val) for key, val in attributes.items() if val]))
    if elements:
        ident = 'urn:uuid:' + str(uuid.uuid5(uuid.NAMESPACE_URL, start['shell'] + '/connections'))
        models.append(dict(id=ident, idShort='AssetConnections', modelType='Submodel', kind='Instance',
                           semanticId=dict(type='ExternalReference', keys=[dict(type='GlobalReference',
                                           value=asset_exchange.CONNECTIONS)]), submodelElements=elements))
        shells[0].setdefault('submodels', []).append(model_ref([('Submodel', ident)]))


def environment(state, root, registration=False, connections=False):
    shells, models = [], []
    start = asset(state, root)
    sub_id = 'urn:uuid:' + str(uuid.uuid5(uuid.NAMESPACE_URL, start['shell'] + '/structure'))
    def node(item, name, path):
        shell = shell_for(item)
        shells.append(shell)
        if registration:
            profile_id = 'urn:uuid:' + str(uuid.uuid5(uuid.NAMESPACE_URL, item['shell'] + '/registration'))
            values = {'kind': item['kind'], **{k:v for k,v in item['fields'].items() if k in PUBLIC_FIELDS}}
            if path and item['slot']:
                values['slot'] = item['slot']
            models.append(dict(id=profile_id, idShort='AssetRegistration', modelType='Submodel',
                               kind='Instance', semanticId=dict(type='ExternalReference', keys=[
                                   dict(type='GlobalReference', value=REGISTER)]),
                               submodelElements=[aas.property_(k,v) for k,v in values.items() if v]))
            shell['submodels'] = [model_ref([('Submodel', profile_id)])]
        entry = dict(modelType='Entity', idShort=name, entityType='SelfManagedEntity',
                     globalAssetId=item['id'], displayName=shell['displayName'],
                     semanticId=semantic(('EntryNode' if not path else 'Node') + '/1/0'))
        keys = (path or [('Submodel', sub_id)]) + [('Entity', name)]
        statements = []
        for index, child in enumerate(a for a in state['assets'] if a['parent'] == item['id']):
            short = f'Component_{index+1}'
            statements.append(node(child, short, keys))
            statements.append(dict(modelType='RelationshipElement', idShort='HasPart_' + short,
                                   semanticId=semantic('HasPart/1/0'), first=model_ref(keys),
                                   second=model_ref(keys + [('Entity', short)])))
        if statements:
            entry['statements'] = statements
        return entry
    entry = node(start, 'EntryNode', [])
    if entry.get('statements'):
        shells[0].setdefault('submodels', []).append(model_ref([('Submodel', sub_id)]))
        models.append(dict(id=sub_id, idShort='HierarchicalStructures', modelType='Submodel',
                           kind='Instance', semanticId=semantic('1/1/Submodel'), submodelElements=[
                               entry, dict(modelType='Property', idShort='ArcheType', valueType='xs:string',
                                           value='Full', semanticId=semantic('ArcheType/1/0'))]))
    if connections:
        add_connections(state, start, shells, models)
    return dict(assetAdministrationShells=shells, submodels=models)


def maintenance_models(state, env):
    parts, mime = {}, {}
    for shell in env['assetAdministrationShells']:
        item = asset(state, shell['assetInformation']['globalAssetId'])
        records = item.get('maintenance', [])
        if not records:
            continue
        elements = []
        for index, entry in enumerate(records, 1):
            fields = ('kind', 'name', 'version', 'date', 'target', 'targetName', 'evidence')
            values = [aas.property_(key, entry[key]) for key in fields if entry.get(key)]
            attachment = entry.get('attachment')
            if attachment:
                path = 'aasx/maintenance/' + entry['id'].split(':')[-1]
                parts[path] = base64.b64decode(attachment['content'], validate=True)
                mime[path] = attachment['type']
                values.extend([aas.property_('FileName', attachment['name']),
                               dict(modelType='File', idShort='Attachment', value='/' + path,
                                    contentType=attachment['type'])])
            elements.append(dict(modelType='SubmodelElementCollection', idShort=f'Record_{index}', value=values))
        digest = hashlib.sha256(json.dumps(records, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
        ident = 'urn:uuid:' + str(uuid.uuid5(uuid.NAMESPACE_URL, item['shell'] + '/maintenance/' + digest))
        env['submodels'].append(dict(modelType='Submodel', id=ident, idShort='MaintenanceRecords',
                                     kind='Instance', semanticId=dict(type='ExternalReference', keys=[
                                         dict(type='GlobalReference', value='urn:aasx-studio:maintenance:1')]),
                                     submodelElements=elements))
        shell.setdefault('submodels', []).append(model_ref([('Submodel', ident)]))
    return parts, mime


def read_plc_example(env, by_id, shell_ids, connections, warnings):
    namespace = 'urn:plc-collector:example:operations:'
    models = {sm['id']:sm for sm in env.get('submodels', [])}
    ports = {}
    for shell in env.get('assetAdministrationShells', []):
        for ref in shell.get('submodels', []):
            keys = ref.get('keys', [])
            sm = models.get(keys[0].get('value'), {}) if len(keys)==1 else {}
            if namespace + 'PhysicalPorts' in meaning(sm):
                for port in sm.get('submodelElements', []):
                    if port.get('modelType') == 'SubmodelElementCollection':
                        ports.setdefault((sm['id'], port['idShort']), set()).add(shell_ids[shell['id']])

    def values(elements):
        return {e.get('idShort'):e.get('value') for e in elements if isinstance(e, dict)}

    def ref_path(value, types):
        keys = value.get('keys', []) if isinstance(value, dict) and value.get('type') == 'ModelReference' else []
        if [k.get('type') for k in keys] == types:
            return tuple(k.get('value') for k in keys)
        return ()

    for sm in models.values():
        if namespace + 'HardwareConfiguration' in meaning(sm):
            for mount in values(sm.get('submodelElements', [])).get('Mountings', []):
                entry = values(mount.get('value', []))
                slot = entry.get('Slot')
                child = ref_path(entry.get('Component'), ['AssetAdministrationShell'])
                parent = ref_path(entry.get('Parent'), ['AssetAdministrationShell'])
                if entry.get('Status') != 'Installed' or not isinstance(slot,str) or not child or not parent:
                    continue
                row = by_id.get(shell_ids.get(child[0]))
                if row and row.get('parent') and row['parent'] == shell_ids.get(parent[0]):
                    row.setdefault('registration', {})['slot'] = slot
        if namespace + 'PhysicalConnections' in meaning(sm):
            for group in sm.get('submodelElements', []):
                entry = values(group.get('value', []))
                ends = [ref_path(entry.get(side), ['Submodel','SubmodelElementCollection']) for side in ('PortA','PortB')]
                owners = [ports.get(end,set()) for end in ends]
                if all(len(candidates)==1 and all(candidates) for candidates in owners):
                    connections.append(dict(kind='포트 연결', a=next(iter(owners[0])), b=next(iter(owners[1])),
                                            start=ends[0][1], end=ends[1][1], review=False))
                else:
                    warnings.append('포트 연결 끝점 확인 필요 · ' + group.get('idShort',''))


def preview(body, include_project=False):
    info = aas.inspect_upload(body.get('filename'), body.get('content'), preserve_all=True)
    env = (info['preserved'] or {}).get('environment', {})
    rows = info['shells']
    by_id = {r['asset_id']: r for r in rows if r['asset_id']}
    profiles = {m['id']: m for m in env.get('submodels', []) if REGISTER in meaning(m)}
    project = info['project']
    for shell, row in zip(env.get('assetAdministrationShells', []), rows):
        row['assetKind'] = shell['assetInformation'].get('assetKind', 'Instance')
        row['name'] = display_name(shell, row['name'])
        for ref in shell.get('submodels', []):
            keys = ref.get('keys', [])
            if len(keys) == 1 and keys[0].get('value') in profiles:
                elements = profiles[keys[0]['value']].get('submodelElements', [])
                row['registration'] = {e['idShort']: e['value'] for e in elements
                                       if e.get('modelType') == 'Property'
                                       and e.get('idShort') in (*PUBLIC_FIELDS, 'kind', 'slot')
                                       and isinstance(e.get('value'), str) and len(e['value']) <= 4096}
        if project and project['asset']['aas_id'] == row['id']:
            identity = project['asset']
            row['fallback_name'] = row['name']
            row['name'] = identity['name'] or row['name']
            fields = {key: identity[key] for key in ('manufacturer', 'model', 'serial', 'location')
                      if identity[key]}
            row['registration'] = {**fields, **row.get('registration', {})}
            if row['assetKind'] == 'Instance':
                row['mapping_count'] = len(project['tags'])
                if include_project and project['tags']:
                    row['project'] = project
    warnings = []
    for sm in env.get('submodels', []):
        if HS + '1/1/Submodel' not in meaning(sm):
            continue
        nodes, edges = {}, []
        def walk(elements, path):
            for e in elements:
                key = path + (e.get('idShort'),)
                if e.get('modelType') == 'Entity':
                    identity = e.get('globalAssetId')
                    if not identity and e.get('entityType') == 'CoManagedEntity' and HS+'Node/1/0' in meaning(e):
                        seed = json.dumps(key, ensure_ascii=True)
                        identity = 'urn:uuid:' + str(uuid.uuid5(uuid.NAMESPACE_URL, 'part:' + seed))
                        if identity not in by_id:
                            child = dict(id='urn:uuid:' + str(uuid.uuid5(uuid.NAMESPACE_URL, 'aas:' + seed)),
                                         asset_id=identity, name=display_name(e, e.get('idShort') or '구성품'), component=True)
                            by_id[identity] = child
                            rows.append(child)
                    nodes[key] = identity
                    walk(e.get('statements', []), key)
                elif HS + 'HasPart/1/0' in meaning(e):
                    edges.append(e)
        walk(sm.get('submodelElements', []), (sm['id'],))
        for e in edges:
            ends = [nodes.get(tuple(k.get('value') for k in e.get(end, {}).get('keys', [])))
                    for end in ('first', 'second')]
            if all(v in by_id for v in ends):
                child = by_id[ends[1]]
                if 'parent' in child and child['parent'] != ends[0]:
                    child['parent'] = ''
                    warnings.append(child['name'] + ' · 복수의 상위 후보, 배치 확인 필요')
                else:
                    child['parent'] = ends[0]
            else:
                warnings.append(sm.get('idShort','구성 계층') + ' · 장착 관계 끝점 확인 필요')
    connections = []
    shell_ids = {row['id']:row['asset_id'] for row in rows}
    read_plc_example(env, by_id, shell_ids, connections, warnings)
    for sm in env.get('submodels', []):
        if asset_exchange.CONNECTIONS not in meaning(sm):
            continue
        for e in sm.get('submodelElements', []):
            if e.get('modelType') != 'AnnotatedRelationshipElement':
                continue
            ends = []
            for side in ('first', 'second'):
                keys = (e.get(side) or {}).get('keys', [])
                ends.append(shell_ids.get(keys[0].get('value')) if len(keys)==1 else None)
            attrs = {v.get('idShort'):v['value'] for v in e.get('annotations', [])
                     if v.get('modelType') == 'Property' and isinstance(v.get('value'), str)}
            if all(ends) and ends[0] != ends[1] and attrs.get('kind') in asset_exchange.EQUIPMENT_RELATIONS:
                connections.append(dict(a=ends[0], b=ends[1], kind=attrs['kind'], start=attrs.get('start',''),
                                        end=attrs.get('end',''), review=attrs.get('review')=='true'))
    return dict(shells=rows, submodels=info['submodels'], connections=connections, warnings=warnings, sha=info['sha256'])


def update(state, body, db, import_info=None):
    op = body.get('op')
    if op == 'import':
        info = import_info if import_info is not None else preview(body)
        chosen = body.get('selected', [])
        rows = [r for r in info['shells'] if r['id'] in chosen]
        if not rows:
            raise ValueError('가져올 자산을 선택하세요.')
        created = []
        for row in rows:
            matches = [a for a in state['assets'] if a['shell'] == row['id'] or
                       (row['asset_id'] and a['id'] == row['asset_id'])]
            if len(matches) > 1 or (matches and row['asset_id'] and matches[0]['id'] != row['asset_id']):
                raise ValueError('기존 AAS와 자산 식별자가 충돌합니다.')
            if matches:
                item = matches[0]
                if 'fallback_name' in row:
                    if info['sha'] in item['sources'] and item['name'] == row['fallback_name']:
                        item['name'] = row['name']
                    for key in ('manufacturer', 'model', 'serial', 'location'):
                        value = row['registration'].get(key)
                        if value and not item['fields'].get(key):
                            item['fields'][key] = value
            else:
                profile = row.get('registration', {})
                item = make_asset(row['name'] or '가져온 자산', profile.get('kind') or '일반 자산',
                                  row['asset_id'], row['id'])
                item['assetKind'] = row.get('assetKind', 'Instance')
                item['fields'] = {k:v for k,v in profile.items() if k in PUBLIC_FIELDS}
                created.append((row, item))
                state['assets'].append(item)
            if info['sha'] not in item['sources']:
                item['sources'].append(info['sha'])
                record(state, item, 'AASX/JSON 원본 등록')
        selected_ids = {s['asset_id'] for s in rows}
        for row, item in created:
            if row.get('parent') in selected_ids and row.get('parent'):
                place(state, item, row['parent'], row.get('registration', {}).get('slot', ''))
        for link in info['connections']:
            if {link['a'], link['b']} <= selected_ids and not any(
                    all(old[k] == link[k] for k in ('a','b','kind','start','end')) for old in state['links']):
                state['links'].append(link)
                record(state, asset(state, link['a']), link['kind'] + ' 가져오기')
        db.execute('INSERT OR IGNORE INTO sources VALUES(?,?,?)',
                   (info['sha'], body['filename'], body['content']))
        return item['id']
    if op == 'create':
        item = make_asset(body.get('name'), body.get('kind'))
        item['fields'] = asset_fields(body)
        state['assets'].append(item)
        record(state, item, '자산 등록')
        place(state, item, body.get('parent',''), body.get('slot',''))
        if body.get('related'):
            update(state, dict(body, op='link', id=body['related'], other=item['id']), db)
        return item['id']
    item = asset(state, body.get('id'))
    if op == 'delete':
        for child in state['assets']:
            if child['parent'] == item['id']:
                place(state, child, '', '')
        for link in state['links'][:]:
            if item['id'] in (link['a'], link['b']):
                peer = link['b'] if link['a'] == item['id'] else link['a']
                record(state, asset(state, peer), item['name'] + ' 삭제 · ' + link['kind'] + ' 해제')
                state['links'].remove(link)
        state['assets'].remove(item)
        if 'flows' in state:
            state['flows'] = [flow for flow in state['flows'] if item['id'] not in (flow['from'], flow['to'])]
        state['history'] = [h for h in state['history'] if h['asset'] != item['id']]
        for sha in item['sources']:
            if not any(sha in a['sources'] for a in state['assets']):
                db.execute('DELETE FROM sources WHERE sha=?', (sha,))
        return ''
    if op == 'edit':
        item.update(name=required(body.get('name'), '이름'), kind=required(body.get('kind'), '종류'))
        item['fields'].update(asset_fields(body))
        record(state, item, '상세 정보 수정')
    elif op == 'maintenance':
        kind = body.get('kind')
        if kind not in ('문서', '프로그램', '현장 변경'):
            raise ValueError('기록 종류를 확인하세요.')
        records = item.setdefault('maintenance', [])
        entry = next((r for r in records if r['id'] == body.get('record')), None)
        if body.get('record') and entry is None:
            raise ValueError('수정할 기록을 찾을 수 없습니다.')
        when = body.get('date') or ''
        if when:
            when = date.fromisoformat(when).isoformat()
        target = body.get('target') or ''
        previous_target = entry and target == entry.get('target')
        linked = next((candidate for candidate in state['assets'] if candidate['id'] == target), None)
        if target and not linked and not previous_target:
            raise ValueError('관련 자산을 다시 선택하세요.')
        values = dict(kind=kind, name=required(body.get('name'), '이름', 200),
                      version=required(body['version'], '버전', 200) if body.get('version') else '',
                      evidence=required(body['evidence'], '근거', 4096) if body.get('evidence') else '',
                      date=when, target=target, targetName=linked['name'] if linked else
                      entry.get('targetName', '') if previous_target else '')
        attachment = body.get('attachment')
        if attachment is not None:
            if kind != '문서' or not isinstance(attachment, dict):
                raise ValueError('문서 첨부를 확인하세요.')
            content = required(attachment.get('content'), '첨부 파일', 700_000)
            if len(base64.b64decode(content, validate=True)) > 512 * 1024:
                raise ValueError('첨부는 512KB까지 저장할 수 있습니다.')
            mime = required(attachment.get('type'), '파일 형식', 120)
            if not re.fullmatch(r'[\w.+-]+/[\w.+-]+', mime, re.ASCII):
                raise ValueError('첨부 파일 형식을 확인하세요.')
            values['attachment'] = dict(name=required(attachment.get('name'), '파일 이름', 250),
                                        type=mime, content=content)
        if entry is None:
            records.append(dict(values, id=uid()))
        else:
            entry.update(values)
        record(state, item, kind + ' · ' + values['name'])
    elif op == 'place':
        place(state, item, body.get('parent',''), body.get('slot',''))
    elif op == 'confirm-component':
        parent = item['parent']
        confirmed = body.get('confirmed')
        if not parent or parent != body.get('parent') or type(confirmed) is not bool:
            raise ValueError('현재 상위 설비와 장착 관계를 다시 확인하세요.')
        if confirmed:
            item['confirmed_component_of'] = parent
        else:
            item.pop('confirmed_component_of', None)
        record(state, item, '장착 구성품 확인' if confirmed else '장착 구성품 확인 취소')
    elif op == 'replace':
        other = asset(state, body.get('replacement'))
        if other == item or not item['parent'] or other['parent']:
            raise ValueError('미배치 교체품을 선택하세요.')
        target, slot = item['parent'], item['slot']
        place(state, item, '', '')
        place(state, other, target, slot)
        return other['id']
    elif op == 'edit-link':
        index = body.get('index')
        if type(index) != int or not 0 <= index < len(state['links']):
            raise ValueError('연결을 다시 선택하세요.')
        old = state['links'][index]
        if item['id'] not in (old['a'], old['b']):
            raise ValueError('이 자산의 연결을 선택하세요.')
        state['links'].pop(index)
        if body.get('remove') is True:
            record(state, item, old['kind'] + ' 해제')
        else:
            update(state, dict(body, op='link', id=old['a'], other=old['b'],
                               relation=old['kind']), db)
    elif op == 'link':
        other = asset(state, body.get('other'))
        kind = body.get('relation')
        if other == item or kind not in ('포트 연결','제어 대상','도킹','데이터 매핑'):
            raise ValueError('다른 자산과 관계 종류를 선택하세요.')
        a_port, b_port = [str(body.get(k,'')).strip()[:256] for k in ('from','to')]
        link = dict(a=item['id'], b=other['id'], kind=kind, start=a_port, end=b_port)
        for old in state['links']:
            if all(old[k] == v for k,v in link.items()):
                old['review'] = not (a_port and b_port) if kind in ('포트 연결','데이터 매핑') else False
                return item['id']
        link['review'] = kind in ('포트 연결','데이터 매핑') and not (a_port and b_port)
        state['links'].append(link)
        record(state, item, kind + ' · ' + other['name'])
    else:
        raise ValueError('지원하지 않는 변경입니다.')
    return item['id']


def in_factory(state, factory_id):
    assets = [item for item in state['assets'] if item.get('factory_id', '') == factory_id]
    ids = {item['id'] for item in assets}
    return dict(assets=assets, links=[link for link in state['links']
                                     if link['a'] in ids and link['b'] in ids],
                flows=[flow for flow in state.get('flows', [])
                       if flow['from'] in ids and flow['to'] in ids],
                history=[entry for entry in state['history'] if entry['asset'] in ids])


def factory_info(state, factory_id):
    info = next((item for item in state.get('factories', []) if item['id'] == factory_id), None)
    if factory_id and not info:
        raise ValueError('선택한 공장을 찾을 수 없습니다.')
    return info


def change_factory(state, body):
    if body['op'] == 'create-factory':
        company = required(body.get('company'), '기업 이름', 200)
        name = required(body.get('name'), '공장 이름', 200)
        companies = state.setdefault('companies', [])
        match = next((item for item in companies if item['name'] == company), None)
        if match is None:
            match = dict(id=uid(), name=company)
            companies.append(match)
        factories = state.setdefault('factories', [])
        if any(item['company_id'] == match['id'] and item['name'] == name for item in factories):
            raise ValueError('이미 등록된 공장입니다. 공장 목록에서 선택하세요.')
        info = dict(id=uid(), company_id=match['id'], company=company, name=name)
        factories.append(info)
        return info['id']
    if body.get('op') != 'assign-factory':
        raise ValueError('지원하지 않는 공장 변경입니다.')
    target = body.get('target_factory')
    if not target:
        raise ValueError('지정할 공장을 선택하세요.')
    factory_info(state, target)
    members = assignment_group(state, body.get('id'))
    for item in members:
        item['factory_id'] = target
        record(state, item, '공장 소속 지정')
    return body['id']


def assignment_group(state, root):
    asset(in_factory(state, ''), root)
    group = {root}
    active = {item['id'] for item in state['assets']}
    pairs = [(item['id'], item['parent']) for item in state['assets'] if item['parent']]
    pairs.extend((link['a'], link['b']) for link in state['links'])
    pairs.extend((flow['from'], flow['to']) for flow in state.get('flows', []))
    pairs.extend((item['id'], entry['target']) for item in state['assets']
                 for entry in item.get('maintenance', []) if entry.get('target') in active)
    size = 0
    while size != len(group):
        size = len(group)
        for left, right in pairs:
            if left in group or right in group:
                group.update((left, right))
    members = [item for item in state['assets'] if item['id'] in group]
    if any(item.get('factory_id') for item in members):
        raise ValueError('이미 공장에 배정된 관련 설비가 있습니다.')
    return members


def change_flow(state, view, body):
    flows = state.setdefault('flows', [])
    key = body.get('flow')
    existing = next((flow for flow in view['flows'] if flow['id'] == key), None)
    if key and not existing:
        raise ValueError('이 공정판에서 흐름을 다시 선택하세요.')
    if body['op'] == 'remove-flow':
        if not existing:
            raise ValueError('해제할 흐름을 선택하세요.')
        flows.remove(existing)
        return existing['from']
    start = asset(view, body.get('from'))
    end = asset(view, body.get('to'))
    condition = body.get('condition', '')
    if not isinstance(condition, str) or len(condition) > 120:
        raise ValueError('분기 조건은 120자 이내로 입력하세요.')
    condition = condition.strip()
    if start['id'] == end['id'] or any(
        item is not existing and (item['from'], item['to'], item['condition'].casefold()) ==
        (start['id'], end['id'], condition.casefold()) for item in view['flows']
    ):
        raise ValueError('같은 설비 또는 동일한 경로와 조건을 연결할 수 없습니다.')
    # Reachability includes all branches. An explicitly reviewed loop is allowed.
    adjacency = {}
    for item in view['flows']:
        if item is not existing:
            adjacency.setdefault(item['from'], []).append(item['to'])
    todo, seen = [end['id']], set()
    while todo:
        current = todo.pop()
        if current == start['id'] and body.get('allow_loop') is not True:
            raise ValueError('되돌아오는 경로입니다. 흐름을 검토하고 순환을 허용하세요.')
        if current not in seen:
            seen.add(current)
            todo.extend(adjacency.get(current, []))
    if existing is None:
        if len(view['flows']) >= 2000:
            raise ValueError('공장당 생산 흐름은 2,000건까지 등록할 수 있습니다.')
        existing = dict(id=uid())
        flows.append(existing)
    existing.update({'from': start['id'], 'to': end['id'], 'condition': condition})
    return start['id']


def example_workspace(namespace=None):
    spec = json.loads(EXAMPLE_FILE.read_text(encoding='utf-8'))
    namespace = namespace or uuid.uuid4()
    sample = dict(assets=[], links=[], history=[], flows=[])
    ids = {}
    for key, row in spec['assets'].items():
        item = make_asset(row['name'], row['kind'],
                          f'urn:uuid:{uuid.uuid5(namespace, "asset:" + key)}',
                          f'urn:uuid:{uuid.uuid5(namespace, "aas:" + key)}')
        ids[key] = item['id']
        sample['assets'].append(item)
        record(sample, item, '가상 예시 자산 등록')
    for key, row in spec['assets'].items():
        if 'parent' in row:
            place(sample, asset(sample, ids[key]), ids[row['parent']], row.get('slot', ''))
    for link in spec['connections']:
        update(sample, dict(link, op='link', id=ids[link['id']], other=ids[link['other']]), None)
    for flow in spec['flows']:
        change_flow(sample, sample, dict(flow, op='save-flow',
                                       **{'from': ids[flow['from']], 'to': ids[flow['to']]}))
    return spec['company'], spec['name'], sample


def load_example_factory(state):
    company, base_name, sample = example_workspace()
    names = {item['name'] for item in state.get('factories', []) if item['company'] == company}
    name, index = base_name, 1
    while name in names:
        index += 1
        name = f'{base_name} ({index})'
    factory_id = change_factory(state, dict(op='create-factory', company=company, name=name))
    factory_info(state, factory_id)['example'] = True
    for item in sample['assets']:
        item['factory_id'] = factory_id
    for key in ('assets', 'history', 'links', 'flows'):
        state.setdefault(key, []).extend(sample[key])
    return factory_id


def change_assets(state, view, body, db, factory_id, import_info=None):
    op = body.get('op')
    if op in ('save-flow', 'remove-flow'):
        return change_flow(state, view, body)
    for key in ('id', 'parent', 'related', 'replacement', 'other', 'target'):
        if body.get(key) and (key != 'target' or op == 'maintenance'):
            # An old maintenance record may reference a deleted asset.
            if key == 'target' and any(
                    entry['id'] == body.get('record') and entry.get('target') == body[key]
                    for entry in asset(view, body.get('id')).get('maintenance', [])):
                continue
            asset(view, body[key])
    if op == 'edit-link':
        index = body.get('index')
        if type(index) != int or not 0 <= index < len(view['links']):
            raise ValueError('연결을 다시 선택하세요.')
        body = dict(body, index=next(i for i, link in enumerate(state['links'])
                                    if link is view['links'][index]))
    info = None
    if op == 'import':
        info = import_info
        chosen = body.get('selected', [])
        for row in info['shells']:
            if row['id'] in chosen and any(
                    item.get('factory_id', '') != factory_id and
                    (item['shell'] == row['id'] or item['id'] == row['asset_id'])
                    for item in state['assets']):
                raise ValueError('이미 다른 공장에 등록된 식별자가 있습니다. 대상 공장을 확인하세요.')
    before = len(state['assets'])
    focus = update(state, body, db, info)
    if factory_id and op in ('create', 'import'):
        for item in state['assets'][before:]:
            item['factory_id'] = factory_id
    return focus


def request(data, method, body, source=None, attachment=None, factory_id='', directory=False,
            assignment=None, equipment=None):
    folder = Path(data) / 'asset-workspace'
    folder.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(folder / 'workspace.sqlite')) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS workspace (key INTEGER PRIMARY KEY, revision INTEGER, state TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS sources (sha TEXT PRIMARY KEY, filename TEXT, content TEXT)')
        db.execute('BEGIN IMMEDIATE' if method == 'POST' else 'BEGIN')
        row = db.execute('SELECT revision, state FROM workspace WHERE key=1').fetchone()
        revision, state = (row[0], json.loads(row[1])) if row else (0, dict(assets=[], links=[], history=[]))
        factory = factory_info(state, factory_id)
        view = in_factory(state, factory_id)
        if directory and method == 'GET':
            if equipment and not factory_id:
                return dict(factory_id=asset(state, equipment).get('factory_id', ''))
            if assignment:
                return dict(factories=state.get('factories', []), revision=revision,
                            members=[dict(name=item['name'], kind=item['kind']) for item in assignment_group(state, assignment)])
            return dict(factories=state.get('factories', []), revision=revision,
                        unassigned=len(in_factory(state, '')['assets']))
        if source:
            if not any(source in item['sources'] for item in view['assets']):
                raise ValueError('원본을 찾을 수 없습니다.')
            row = db.execute('SELECT filename, content FROM sources WHERE sha=?', (source,)).fetchone()
            if not row:
                raise ValueError('원본을 찾을 수 없습니다.')
            return dict(filename=row[0], content=row[1])
        if attachment:
            for item in view['assets']:
                for entry in item.get('maintenance', []):
                    if entry['id'] == attachment and entry.get('attachment'):
                        return entry['attachment']
            raise ValueError('첨부를 찾을 수 없습니다.')
        focus = ''
        if method == 'POST':
            load_example = directory and body.get('op') == 'load-example'
            if load_example:
                if factory_id:
                    raise ValueError('공장 선택 화면에서 예시 공장을 불러오세요.')
                factories = state.get('factories', [])
                example = next((item for item in factories if item.get('example')), None)
                if example:
                    return dict(factories=factories, focus=example['id'], revision=revision)
            elif body.get('revision') != revision:
                raise WorkspaceConflict('다른 창에서 자산 목록이 변경되었습니다. 최신 상태를 확인하세요.')
            if not directory and body.get('op') in ('export', 'source-options'):
                env = environment(view, body.get('id'), body.get('registration') is True,
                                  body.get('connections') is True)
                if body['op'] == 'source-options':
                    return dict(options=asset_exchange.source_options(db,view,env,body.get('source'))[-1])
                parts, mime = {}, {}
                if body.get('models'):
                    parts, mime = asset_exchange.append_models(db,view,env,body.get('source'),body['models'])
                if body.get('maintenance') is True:
                    extra, extra_mime = maintenance_models(view, env)
                    if set(parts) & set(extra):
                        raise ValueError('원본 첨부와 새 첨부의 경로가 겹칩니다.')
                    parts.update(extra)
                    mime.update(extra_mime)
                return dict(content=base64.b64encode(aas.pack_environment(env, parts, mime)).decode('ascii'))
            intake = (preview(body, include_project=True)
                      if not directory and body.get('op') == 'import' else None)
            if load_example:
                focus = load_example_factory(state)
            elif directory:
                focus = change_factory(state, body)
            else:
                focus = change_assets(state, view, body, db, factory_id, intake)
            revision += 1
            db.execute('INSERT OR REPLACE INTO workspace VALUES(1,?,?)',
                       (revision, json.dumps(state, ensure_ascii=False)))
            if factory and intake:
                mapped = [row for row in intake['shells']
                          if row['id'] in body['selected'] and row.get('project')]
                if mapped:
                    # A draft must reference an asset already committed to this factory.
                    db.commit()
                    store = Portfolio(data)
                    for row in mapped:
                        store.factory_connection(factory, asset(state, row['asset_id']), row['project'])
        if directory:
            return dict(factories=state.get('factories', []), focus=focus, revision=revision)
        view = in_factory(state, factory_id)
        for item in view['assets']:
            for entry in item.get('maintenance', []):
                if entry.get('attachment'):
                    entry['attachment'].pop('content', None)
        return dict(**view, revision=revision, focus=focus, factory=factory, capabilities=['delete-asset'])

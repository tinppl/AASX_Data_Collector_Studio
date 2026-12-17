import base64
import io
import json
import tempfile
import unittest
import zipfile

import asset_workspace as workspace
import aas_service as aas
from tools.build_process_board_example import OUTPUT, example_environment


class AssetWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = workspace.request(self.temp.name, 'GET', {})

    def change(self, op, **args):
        self.state = workspace.request(self.temp.name, 'POST', dict(op=op, revision=self.state['revision'], **args))
        return self.state['focus']

    def test_example_factory_loads_once_and_preserves_edits(self):
        original = workspace.request(self.temp.name, 'POST', dict(
            op='create-factory', company='가상 제조', name='예시 공장', revision=0), directory=True)
        loaded = workspace.request(self.temp.name, 'POST', dict(op='load-example'), directory=True)
        factory = loaded['focus']
        self.assertNotEqual(factory, original['focus'])
        state = workspace.request(self.temp.name, 'GET', {}, factory_id=factory)
        self.assertEqual({a['name'] for a in state['assets'] if not a['parent']},
                         {'프레스 라인', '조립 라인', '검사/포장 라인'})
        by_name = {a['name']: a for a in state['assets']}
        cpu = by_name['프레스 CPU']
        self.assertEqual((cpu['parent'], cpu['slot']), (by_name['프레스 제어반']['id'], '01'))
        self.assertEqual(len(state['links']), 7)
        self.assertEqual(len(state['flows']), 13)
        vision_id = by_name['비전 검사기']['id']
        self.assertEqual({(f['condition'], f['to']) for f in state['flows'] if f['from'] == vision_id},
                         {('합격', by_name['자동 포장기']['id']), ('불합격', by_name['재작업대']['id'])})
        changed = workspace.request(self.temp.name, 'POST', dict(
            op='edit', id=vision_id, name='검사기 수정', kind='검사기', revision=state['revision']), factory_id=factory)
        repeated = workspace.request(self.temp.name, 'POST', dict(op='load-example'), directory=True)
        self.assertEqual((repeated['focus'], repeated['revision']), (factory, changed['revision']))
        self.assertEqual(len(repeated['factories']), 2)
        state = workspace.request(self.temp.name, 'GET', {}, factory_id=factory)
        self.assertEqual(workspace.asset(state, vision_id)['name'], '검사기 수정')
        self.assertEqual(workspace.request(self.temp.name, 'GET', {}, factory_id=original['focus'])['assets'], [])

    def test_bundled_aasx_imports_alongside_the_example_factory(self):
        with zipfile.ZipFile(OUTPUT) as archive:
            self.assertEqual(json.loads(archive.read('aasx/data.json')), example_environment())
        raw = dict(filename=OUTPUT.name, content=base64.b64encode(OUTPUT.read_bytes()).decode('ascii'))
        report = workspace.preview(raw, include_project=True)
        self.assertEqual(report['warnings'], [])
        self.assertEqual(len(report['shells']), 28)
        self.assertFalse(any(row.get('project') for row in report['shells']))
        loaded = workspace.request(self.temp.name, 'POST', dict(op='load-example'), directory=True)
        factory = workspace.request(self.temp.name, 'POST', dict(op='create-factory',
            company='가상 제조', name='교환 확인', revision=loaded['revision']), directory=True)
        state = workspace.request(self.temp.name, 'POST', dict(raw, op='import', revision=factory['revision'],
            selected=[row['id'] for row in report['shells']]), factory_id=factory['focus'])
        self.assertEqual(len(state['assets']), 28)
        self.assertEqual(len(state['links']), 7)
        self.assertEqual(state['flows'], [])
        by_name = {a['name']: a for a in state['assets']}
        self.assertEqual(by_name['비전 센서']['parent'], by_name['비전 검사기']['id'])

    def test_component_confirmation_is_bound_to_the_current_parent(self):
        original = self.change('create', name='설비 A', kind='PLC')
        other = self.change('create', name='설비 B', kind='PLC')
        child = self.change('create', name='장착 부품', kind='일반 자산', parent=original)
        self.change('confirm-component', id=child, parent=original, confirmed=True)
        saved = workspace.request(self.temp.name, 'GET', {})
        self.assertEqual(workspace.asset(saved, child)['confirmed_component_of'], original)
        self.assertEqual(workspace.asset(saved, child)['kind'], '일반 자산')
        self.change('confirm-component', id=child, parent=original, confirmed=False)
        self.assertNotIn('confirmed_component_of', workspace.asset(self.state, child))
        self.change('confirm-component', id=child, parent=original, confirmed=True)
        self.change('place', id=child, parent=other)
        self.assertNotIn('confirmed_component_of', workspace.asset(self.state, child))
        with self.assertRaisesRegex(ValueError, '상위 설비'):
            self.change('confirm-component', id=child, parent=original, confirmed=True)

    def test_production_flow_crud_loop_review_and_asset_deletion(self):
        start = self.change('create', name='가열기', kind='설비')
        end = self.change('create', name='검사기', kind='설비')
        self.change('save-flow', **{'from': start, 'to': end}, condition='검사')
        first, = self.state['flows']
        stale = self.state['revision'] - 1
        with self.assertRaises(workspace.WorkspaceConflict):
            workspace.request(self.temp.name, 'POST', dict(op='remove-flow', flow=first['id'], revision=stale))
        with self.assertRaises(ValueError):
            self.change('save-flow', **{'from': start, 'to': end}, condition=' 검사 ')
        with self.assertRaises(ValueError):
            self.change('save-flow', **{'from': end, 'to': start})
        self.change('save-flow', **{'from': end, 'to': start}, allow_loop=True, condition='재작업')
        reverse = self.state['flows'][1]
        self.change('save-flow', flow=reverse['id'], **{'from': end, 'to': start},
                    allow_loop=True, condition='재검사')
        self.assertEqual(self.state['flows'][1]['condition'], '재검사')
        self.change('remove-flow', flow=first['id'])
        self.assertEqual(len(self.state['flows']), 1)
        self.change('delete', id=end)
        self.assertEqual(self.state['flows'], [])

    def test_production_flows_require_local_equipment_and_stay_out_of_aas(self):
        start = self.change('create', name='가열기', kind='설비')
        end = self.change('create', name='검사기', kind='설비')
        self.change('save-flow', **{'from': start, 'to': end}, condition='가상 분기 조건')
        env = workspace.environment(self.state, start, connections=True)
        self.assertNotIn('가상 분기 조건', json.dumps(env, ensure_ascii=False))
        factory = workspace.request(self.temp.name, 'POST', dict(
            op='create-factory', company='가상 기업', name='가상 공장',
            revision=self.state['revision']), directory=True)['focus']
        state = workspace.request(self.temp.name, 'GET', {}, factory_id=factory)
        self.assertEqual(state['flows'], [])
        with self.assertRaises(ValueError):
            workspace.request(self.temp.name, 'POST', {
                'op': 'save-flow', 'from': start, 'to': end, 'revision': state['revision']
            }, factory_id=factory)

    def test_handover_keeps_old_cpu_evidence_and_attachment(self):
        rack = self.change('create', name='가상 랙', kind='랙')
        old = self.change('create', name='이전 CPU', kind='CPU', parent=rack, slot='01')
        new = self.change('create', name='교체 CPU', kind='CPU')
        payload = base64.b64encode(b'virtual manual').decode()
        self.change('maintenance', id=rack, kind='문서', name='이전 CPU 매뉴얼', date='2026-11-26',
                    target=old, evidence='가상 정비 기록',
                    attachment=dict(name='manual.txt', type='text/plain', content=payload))
        self.change('replace', id=old, replacement=new)
        entry = next(item['maintenance'][0] for item in self.state['assets'] if item['id'] == rack)
        self.assertNotIn('content', entry['attachment'])
        self.assertEqual(workspace.request(self.temp.name, 'GET', {}, attachment=entry['id'])['content'], payload)
        exported = workspace.request(self.temp.name, 'POST', dict(op='export', revision=self.state['revision'],
                                                                 id=rack, maintenance=True))
        inspected = aas.inspect_upload('handover.aasx', exported['content'])['preserved']
        shell_ids = {s['assetInformation']['globalAssetId'] for s in inspected['environment']['assetAdministrationShells']}
        self.assertEqual(shell_ids, {rack, new})
        model = next(m for m in inspected['environment']['submodels'] if m['idShort'] == 'MaintenanceRecords')
        values = {v['idShort']: v['value'] for v in model['submodelElements'][0]['value']}
        self.assertEqual(values['target'], old)
        self.assertEqual(inspected['parts'][values['Attachment'].lstrip('/')], payload)

    def test_atomic_placement_move_replace_and_connections(self):
        rack = self.change('create', name='R', kind='랙')
        cpu = self.change('create', name='C', kind='CPU', parent=rack, slot='01')
        with self.assertRaises(ValueError):
            self.change('create', name='X', kind='CPU', parent=rack, slot='1')
        with self.assertRaises(ValueError):
            self.change('place', id=rack, parent=cpu)
        spare = self.change('create', name='Spare', kind='CPU')
        switch = self.change('create', name='Switch', kind='스위치', related=cpu,
                             relation='포트 연결', **{'from':'ETH','to':'P01'})
        self.change('replace', id=cpu, replacement=spare)
        self.assertEqual(len(self.state['assets']), 4)
        self.assertFalse(workspace.asset(self.state, switch)['parent'])
        self.assertTrue(self.state['links'][0]['review'])
        self.assertEqual(workspace.asset(self.state, spare)['slot'], '01')
        with self.assertRaises(ValueError):
            workspace.request(self.temp.name, 'POST', dict(op='edit', id=rack, revision=0))

    def test_exchange_registration_is_optional_and_preserves_source(self):
        rack = self.change('create', name='메인 랙', kind='랙')
        child = self.change('create', name='통신', kind='통신 모듈', parent=rack, slot='2')
        self.change('edit', id=child, name='통신', kind='통신 모듈', fields={'model':'Sample','address':'private-address'})
        for include in (False, True):
            payload = workspace.request(self.temp.name,'POST',dict(op='export', revision=self.state['revision'],
                                        id=rack,registration=include))['content']
            with zipfile.ZipFile(io.BytesIO(base64.b64decode(payload))) as z:
                env = json.loads(z.read('aasx/data.json'))
            self.assertNotIn('private-address',str(env))
            self.assertEqual('Sample' in str(env), include)
            raw = dict(filename='test.aasx', content=payload)
            report = workspace.preview(raw)
            rows = report['shells']
            self.assertEqual(rows[1]['parent'],rack)
            with tempfile.TemporaryDirectory() as folder:
                opts = dict(op='import', selected=[r['id'] for r in rows], **raw)
                state = workspace.request(folder,'POST',dict(opts,revision=0))
                state = workspace.request(folder,'POST',dict(opts,revision=1))
                self.assertEqual(len(state['assets']),2)
                actual = workspace.asset(state,child)
                self.assertEqual(actual['parent'],rack)
                self.assertEqual(actual['slot'],'02' if include else '')
                self.assertEqual(workspace.request(folder,'GET',{},report['sha'])['content'], payload)

    def test_optional_connections_keep_external_switch_independent(self):
        rack = self.change('create', name='Rack', kind='Rack')
        cpu = self.change('create', name='CPU', kind='CPU', parent=rack, slot='01')
        switch = self.change('create', name='Switch', kind='Switch', related=cpu,
                             relation='포트 연결', **{'from':'Ethernet', 'to':'P01'})
        for enabled in (False, True):
            result = workspace.request(self.temp.name, 'POST', dict(op='export', id=rack,
                                       revision=self.state['revision'], connections=enabled))
            raw = dict(filename='unit.aasx', content=result['content'])
            report = workspace.preview(raw)
            self.assertEqual(len(report['shells']), 3 if enabled else 2)
            with tempfile.TemporaryDirectory() as folder:
                selection = [s['id'] for s in report['shells']]
                state = workspace.request(folder, 'POST', dict(op='import', revision=0, selected=selection, **raw))
                self.assertEqual(len(state['links']), int(enabled))
                if enabled:
                    self.assertFalse(workspace.asset(state, switch)['parent'])
                    self.assertEqual(state['links'][0], self.state['links'][0])

    def test_import_comanaged_component_and_selected_source_models(self):
        root = self.change('create', name='Rack', kind='Rack')
        self.change('create', name='Module', kind='Module', parent=root)
        env = workspace.environment(self.state, root)
        env['assetAdministrationShells'].pop()
        node = env['submodels'][0]['submodelElements'][0]['statements'][0]
        node.pop('globalAssetId')
        node['entityType'] = 'CoManagedEntity'
        source = dict(id='urn:example:source', modelType='Submodel', idShort='Source')
        mapping = dict(id='urn:example:mapping', modelType='Submodel', idShort='Mapping',
                       submodelElements=[dict(idShort='Target', modelType='ReferenceElement',
                                              value=workspace.model_ref([('Submodel', source['id'])]))])
        software = workspace.make_asset('Software', 'Software')
        software_shell = workspace.shell_for(software)
        env['assetAdministrationShells'].append(software_shell)
        deployment = dict(id='urn:example:deployment', modelType='Submodel', idShort='SoftwareDeployment',
                          submodelElements=[dict(idShort='Software', modelType='ReferenceElement',
                            value=workspace.model_ref([('AssetAdministrationShell', software['shell'])]))])
        broken = dict(id='urn:example:broken', modelType='Submodel', idShort='Broken',
                      submodelElements=[dict(idShort='Target', modelType='ReferenceElement',
                        value=workspace.model_ref([('AssetAdministrationShell','urn:example:unavailable')]))])
        for model in (source, mapping, deployment, broken):
            env['submodels'].append(model)
            env['assetAdministrationShells'][0]['submodels'].append(workspace.model_ref([('Submodel',model['id'])]))
        raw = dict(filename='fixture.aasx', content=base64.b64encode(aas.pack_environment(env,{},{})).decode())
        preview = workspace.preview(raw)
        rows = [row for row in preview['shells'] if row['id'] != software['shell']]
        self.assertTrue(rows[1]['component'])
        self.assertEqual(rows[1]['parent'],root)
        with tempfile.TemporaryDirectory() as folder:
            opts = dict(op='import', selected=[r['id'] for r in rows], **raw)
            workspace.request(folder,'POST',dict(opts, revision=0))
            state = workspace.request(folder,'POST',dict(opts, revision=1))
            self.assertEqual(len(state['assets']), 2)
            args = dict(revision=2, id=root, source=preview['sha'])
            options = workspace.request(folder,'POST',dict(args, op='source-options'))['options']
            by_id = {m['id']: m for m in options}
            self.assertEqual(by_id[mapping['id']]['dependencies'], ['Source'])
            self.assertEqual(by_id[deployment['id']]['assets'], [software_shell['idShort']])
            self.assertEqual(by_id[broken['id']]['missing'], ['urn:example:unavailable'])
            with self.assertRaisesRegex(ValueError, 'urn:example:unavailable'):
                workspace.request(folder,'POST',dict(args, op='export', models=[broken['id']]))
            result = workspace.request(folder,'POST',dict(args, op='export',
                                          models=[mapping['id'], deployment['id']]))
            restored = workspace.preview(dict(filename='out.aasx', content=result['content']))
            self.assertEqual(len(restored['submodels']), 4)
            self.assertIn(software['shell'], {row['id'] for row in restored['shells']})

import base64
import io
import json
import unittest
import zipfile
import aas_service as aas
from test_aas_service import project, upload


class ExtendedPackageTests(unittest.TestCase):
    def fixture(self):
        p = project()
        p['extensions'] = {
            'technical': [{'name':'Voltage','value':'24','value_type':'xs:double','unit':'V','semantic_id':'urn:test:voltage','definition':'정격 전압'}],
            'documents': [{'name':'매뉴얼.txt','content_type':'text/plain','content':base64.b64encode('가상 문서'.encode()).decode()}],
            'relations': [{'name':'공정 흐름','source':'urn:test:source','target':'urn:test:target','kind':'feeds'}],
            'concepts': [{'id':'urn:test:voltage','name':'전압','definition':'정격 공급 전압','unit':'V'}],
            'operations': [{'name':'주기 수집','kind':'interval','trigger':'1000ms','description':'설명만 보관'}],
            'consultation': [{'equipment':'가상 I/O','quantity':'1','reason':'입력 확장','evidence':'urn:test:manual','status':'검토 중'}],
            'project': {'customer':'가상 고객','factory':'가상 공장','process':'가상 공정'},
        }
        return p

    def test_extended_roundtrip_and_document_bytes(self):
        p = self.fixture()
        data = aas.package(p)
        self.assertEqual(upload(data)['project'], aas.normalize(p))
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertEqual(z.read('aasx/documents/document_1'), '가상 문서'.encode())
            self.assertIn('aasx/_rels/data.json.rels', z.namelist())
        env = aas.environment(p)
        self.assertEqual(len(env['conceptDescriptions']), 1)
        self.assertIn('TechnicalSpecifications', [s['idShort'] for s in env['submodels']])
        signal = env['submodels'][2]['submodelElements'][0]['value']
        self.assertTrue({'Factor','Offset','Area'}.issubset({e['idShort'] for e in signal}))

    def test_invalid_document_and_nonfinite_spec_rejected(self):
        p=self.fixture()
        p['extensions']['documents'][0]['content_type']='text/html'
        with self.assertRaises(aas.AasError): aas.package(p)
        p=self.fixture()
        p['extensions']['technical'][0]['value']='nan'
        with self.assertRaises(aas.AasError): aas.package(p)

    def test_unknown_extension_does_not_silently_disappear(self):
        p=self.fixture(); p['extensions']['unknown']={}
        with self.assertRaises(aas.AasError): aas.normalize(p)

    def test_external_submodel_and_document_survive_reexport(self):
        p=self.fixture(); env=aas.environment(p)
        env['submodels']=[s for s in env['submodels'] if s['idShort']=='Documentation']
        env['assetAdministrationShells'][0]['submodels']=[{'type':'ModelReference','keys':[{'type':'Submodel','value':env['submodels'][0]['id']}]}]
        buf=io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(aas.package(p))) as original, zipfile.ZipFile(buf,'w') as dest:
            for name in original.namelist():
                dest.writestr(name,json.dumps(env).encode() if name=='aasx/data.json' else original.read(name))
        result=upload(buf.getvalue())
        fresh=project(); fresh['asset']=p['asset']; fresh['extensions']={'external': result['preserved']}
        exported=aas.environment(fresh)
        self.assertIn(env['submodels'][0]['id'], [s['id'] for s in exported['submodels']])
        restored=upload(aas.package(fresh))['project']
        self.assertEqual(restored, aas.normalize(fresh))
        with zipfile.ZipFile(io.BytesIO(aas.package(fresh))) as z:
            self.assertTrue(any(z.read(name)=='가상 문서'.encode() for name in z.namelist() if name.startswith('aasx/retained/')))

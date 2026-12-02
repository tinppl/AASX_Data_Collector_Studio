"""Checks browser-generated asset AASX with independent Python ZIP/XML readers."""
import base64
import io
import json
from pathlib import Path
import shutil
import subprocess
import unittest
import zipfile
import xml.etree.ElementTree as ET


@unittest.skipUnless(shutil.which('node'), 'Node is needed for browser asset exporter checks')
class PLCAssetProfileTests(unittest.TestCase):
    def test_asset_export_zip_relationships_documents_and_identity(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(['node', 'tools/test_plc_profile.js'], cwd=root,
                                capture_output=True, check=True)
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(result.stdout))) as archive:
            self.assertIsNone(archive.testzip())
            env = json.loads(archive.read('aasx/data.json'))
            self.assertEqual(len(env['submodels']), 5)
            self.assertEqual(archive.read('aasx/documents/0.bin'), b'sample evidence')
            for name in archive.namelist():
                if name.endswith('.xml') or name.endswith('.rels'):
                    ET.fromstring(archive.read(name))
            refs = env['assetAdministrationShells'][0]['submodels']
            self.assertEqual([r['keys'][0]['value'] for r in refs],
                             [s['id'] for s in env['submodels']])

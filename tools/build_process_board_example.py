"""Build the portable AASX for the bundled fictional process board."""
from pathlib import Path
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import aas_service
import asset_workspace

OUTPUT = ROOT / 'web' / 'examples' / 'process-board-factory.aasx'
NAMESPACE = uuid.UUID('34ac0438-c6a0-43ba-8dd4-2b5112c20d1f')


def example_environment():
    _, _, state = asset_workspace.example_workspace(NAMESPACE)
    env = dict(assetAdministrationShells=[], submodels=[])
    shells = {}
    for root in (item for item in state['assets'] if not item['parent']):
        line = asset_workspace.environment(state, root['id'], registration=True, connections=True)
        env['submodels'].extend(line['submodels'])
        for shell in line['assetAdministrationShells']:
            if shell['id'] not in shells or shell.get('submodels'):
                shells[shell['id']] = shell
    for shell in shells.values():
        shell['description'] = [dict(language='ko', text='공정판 체험용 가상 자산입니다.')]
    env['assetAdministrationShells'] = list(shells.values())
    return env


if __name__ == '__main__':
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(aas_service.pack_environment(example_environment(), {}, {}))
    print(OUTPUT.relative_to(ROOT))

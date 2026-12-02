"""Build a single-shell PLC example with internally managed components."""
from build_template02_examples import OUT, c, describe, modelref, p, package, r, semantic, uid
from build_multi_asset_demo import verify


def component(name, role, state):
    return describe({
        'modelType': 'Entity',
        'idShort': name,
        'entityType': 'CoManagedEntity',
        'statements': [
            p('ComponentRecordId', uid('single-plc:' + name)),
            p('Role', role),
            p('MountingState', state),
            p('SlotStatus', '미확인'),
            p('ManufacturerStatus', '미확인'),
            p('ModelStatus', '미확인'),
            p('SerialNumberStatus', '미확인'),
        ],
    }, 'PLC 세트 내부에서 관리하는 가상 구성품입니다.')


def main():
    shell_id = uid('single-plc:aas')
    structure_id = uid('single-plc:structure')
    components = [
        component('CPU_A', 'CPU', '장착 예시'),
        component('CommunicationModule_A', '통신 모듈', '장착 예시'),
        component('InputModule_A', '입력 모듈', '장착 예시'),
        component('PowerModule_A', '전원 모듈', '장착 예시'),
        component('FormerCommunicationModule', '통신 모듈', '장착 종료 예시'),
    ]
    submodels = [
        describe(dict(modelType='Submodel', id=structure_id,
                      idShort='AssemblyStructure', kind='Instance',
                      semanticId=semantic('SinglePLCAssembly'),
                      submodelElements=[c('Components', components)]),
                 '실물 구성품을 PLC 세트 안의 Entity로 기록하는 앱 학습용 구조입니다.'),
        describe(dict(modelType='Submodel', id=uid('single-plc:history'),
                      idShort='ChangeAndEvidence', kind='Instance',
                      submodelElements=[c('CommunicationModuleReplacement', [
                          r('PreviousComponent', modelref('Submodel', structure_id,
                            ('SubmodelElementCollection', 'Components'), ('Entity', 'FormerCommunicationModule'))),
                          r('NewComponent', modelref('Submodel', structure_id,
                            ('SubmodelElementCollection', 'Components'), ('Entity', 'CommunicationModule_A'))),
                          p('EffectiveDateStatus', '미확인'),
                      ])]), 'PLC 세트 ID를 유지하며 교체 전후의 구성품 기록을 참조합니다.'),
        dict(modelType='Submodel', id=uid('single-plc:documentation'),
             idShort='AssetDocumentation', kind='Instance',
             submodelElements=[dict(modelType='File', idShort='Guide', contentType='text/plain',
                                    value='/aasx/documents/guide.txt')]),
    ]
    env = dict(assetAdministrationShells=[describe(dict(
        modelType='AssetAdministrationShell', id=shell_id, idShort='PLC_Set',
        displayName=[dict(language='ko', text='가상 PLC 세트')],
        assetInformation=dict(assetKind='Instance', globalAssetId=uid('single-plc:asset')),
        submodels=[modelref('Submodel', sm['id']) for sm in submodels]),
        '구성품을 내부에서 관리하는 가상 PLC 세트 비교 예제입니다.')], submodels=submodels)
    verify(env)
    guide = (
        '단일 PLC AAS 학습용 예제\n\n'
        'PLC_Set → AssemblyStructure → Components에서 CPU·통신·I/O·전원을 확인합니다.\n'
        '각 구성품은 CoManagedEntity이며 이 파일의 AAS는 PLC_Set 하나입니다.\n'
        'ChangeAndEvidence에서 이전 통신 모듈과 새 모듈을 참조합니다.\n'
        '모든 관계는 가상입니다. 구성 서브모델은 앱 학습용 양식입니다.\n'
    ).encode('utf-8')
    OUT.mkdir(parents=True, exist_ok=True)
    package(OUT / '04_Single_PLC_Internal_Components.aasx', env, guide)


if __name__ == '__main__':
    main()

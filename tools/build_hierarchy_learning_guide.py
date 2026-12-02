"""Render every element of the nine-AAS file as an annotated learning tree."""
import hashlib
import html
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / 'data' / 'template02-examples'
NOTES = {
 'ProfileVersion':'앱 자산 정보 양식의 버전입니다. 공식 IDTA 템플릿 버전·PLC 펌웨어 버전과 다릅니다.',
 'AssetCategory':'이 자산의 역할입니다. PLC 세트·CPU·통신·I/O·전원·기계 등을 구분합니다.',
 'OperationalStatus':'실물의 사용·보관·수리 등 운영 상태입니다. 데이터 수집 성공 여부가 아닙니다.',
 'SurveyStatus':'정보 조사 진행 상태입니다. 입력이 있어도 장착·통신 검증을 완료한 것은 아닙니다.',
 'Revision':'이 자산 기록의 수정 리비전입니다. 제품의 하드웨어 리비전이나 프로그램 버전이 아닙니다.',
 'IsSyntheticExample':'가상 학습용 자산이라는 표시입니다. 현장 실물의 사실로 사용하지 않습니다.',
 'TemplateSource':'이 파일의 구조를 설계한 Notion 템플릿 출처입니다. 자료를 자동으로 요청하지 않습니다.',
 'NameSource':'관리 이름의 원본 위치입니다. 이 예제는 AAS.displayName에서 이름을 관리합니다.',
 'InstallationStatus':'실제 설치 위치의 확인 상태입니다. IP 주소를 설치 위치로 해석하지 않습니다.',
 'ManufacturerStatus':'실물 제조사를 확인했는지 나타냅니다. 예시 제조사를 실제 업체로 채워 넣지 않았습니다.',
 'ModelStatus':'정확한 주문 형번·모델의 확인 상태입니다. 제품군 이름만으로 호환을 판단하지 않습니다.',
 'SerialNumberStatus':'실물 일련번호의 확인 상태입니다. 동일 형번이라도 서로 다른 실물일 수 있습니다.',
 'SpecificationStatus':'제품 기술 사양의 확인 상태입니다. 모르는 수치를 0으로 확정하지 않습니다.',
 'CompatibilityStatus':'CPU·베이스·모듈의 적용 조건 대조 상태입니다. 가상 구성에 포함됐다고 호환되는 것은 아닙니다.',
 'MountingRecordId':'장착 관계 한 건의 고유 ID입니다. 실물의 자산 ID·슬롯 번호와 구분합니다.',
 'Role':'이 조립체에서 구성품이 수행하는 역할입니다. 실물 제품 사양과 장착 맥락을 구분합니다.',
 'MountingState':'장착 사실의 상태입니다. 이 예제의 구성은 실제 장착 확인 결과가 아닙니다.',
 'SlotLabel':'랙의 슬롯 위치 표기입니다. 같은 슬롯에 다른 실물을 교체해도 슬롯명은 같을 수 있습니다.',
 'ValidFromStatus':'장착 관계 시작 시점의 확인 상태입니다. 모르면 오늘 날짜로 대체하지 않습니다.',
 'ValidToStatus':'장착 관계 종료 시점의 확인 상태입니다. 철거·이동 이력을 보존하는 데 사용합니다.',
 'PortRecordId':'물리 포트의 안정된 기록 ID입니다. 포트 표시 이름과 구분합니다.',
 'PortName':'현장에서 포트를 구분하는 표시입니다. ETH1·LAN1·P1 등은 이 예제의 가상 표기입니다.',
 'PhysicalSpecificationStatus':'물리 포트의 매체·커넥터·속도 등 제품 사양을 확인했는지 표시합니다.',
 'SupportedProtocolsStatus':'제품이 지원하는 통신 규약의 조사 상태입니다. 현장 활성 서비스와 구분합니다.',
 'BuiltInFeaturesSurveyStatus':'CPU 내장 포트·I/O 등의 조사 상태입니다. 내장 기능을 별도 실물 모듈로 만들지 않습니다.',
 'ChannelRecordId':'I/O 채널의 고유 기록 ID입니다. PLC 메모리 주소와 동일하지 않습니다.',
 'ChannelLabel':'모듈 안에서 채널을 구분하는 표시입니다. 이 예제는 IN0를 사용합니다.',
 'ElectricalSpecificationStatus':'채널 전압·입력 방식 등 전기적 조건의 확인 상태입니다. 호환을 추측하지 않습니다.',
 'SoftwareRecordId':'소프트웨어 정의를 식별하는 ID입니다. CPU에 적용한 기록의 ID와 구분합니다.',
 'Kind':'소프트웨어 종류입니다. 여기서는 제어 프로그램을 뜻합니다.',
 'Name':'프로그램을 구분하는 이름입니다. 이름이 같다고 현재 실행본과 일치하는 것은 아닙니다.',
 'VersionStatus':'프로그램 버전의 확인 상태입니다. 미확인을 임의 버전으로 채우지 않습니다.',
 'DeploymentRecordId':'소프트웨어를 특정 CPU에 적용한 기록의 ID입니다. 프로그램 정의와 분리합니다.',
 'ApplicationStatus':'현재 CPU에 적용돼 있는지의 확인 상태입니다. 백업 확보만으로 현재 적용을 확정하지 않습니다.',
 'AppliedAtStatus':'실제 적용 시점의 확인 상태입니다. 문서 등록일과 다릅니다.',
 'ChangeRecordId':'변경 기록의 고유 ID입니다. 실물 자산 ID와 구분합니다.',
 'ChangeKind':'기록한 변경의 종류입니다. 예제 생성은 실제 장착·제어 작업이 아닙니다.',
 'RecordedDate':'이 변경 사실을 기록한 날짜입니다. 실제 발생일을 모르면 이 날짜로 대신하지 않습니다.',
 'EffectiveAtStatus':'실제 작업 발생 시점의 상태입니다. 이 예제는 실장 작업이 아니므로 해당 없음입니다.',
 'EvidenceStatus':'확인 근거의 확보 상태입니다. 실기기 확인 기록이 없음을 명시합니다.',
 'ControlScope':'CPU가 참여하는 제어 범위 설명입니다. 고장 시 전체 설비 정지 여부를 자동 판정하지 않습니다.',
 'VerificationStatus':'해당 사실의 확인 상태입니다. 가상 예시 정의는 현장 검증이 아닙니다.',
 'ConnectionRecordId':'포트 사이 연결 한 건의 ID입니다. 장착 관계·데이터 매핑 ID와 다릅니다.',
 'ProfileNotice':'이 AID/AIMC가 공식 템플릿 검증본이 아닌 앱 교육용 구조임을 알립니다.',
 'ServiceRecordId':'CPU가 제공하는 논리 데이터 서비스의 ID입니다. 사용하는 물리 포트 ID와 다릅니다.',
 'Protocol':'서비스에서 사용하는 통신 규약입니다. 여기의 Modbus TCP는 가상 설계이며 제품 지원 근거가 아닙니다.',
 'Base':'서비스의 접속 기본 주소입니다. 192.0.2.10은 문서용 가상 주소로 실제 PLC 설정이 아닙니다.',
 'AddressStatus':'접속 주소가 실제 현장 주소인지 구분합니다. 이 파일의 주소는 설명용입니다.',
 'ActivationStatus':'현장에서 해당 서비스가 활성화돼 있는지의 상태입니다. 제품 지원 능력과 다릅니다.',
 'DatapointId':'원천 데이터 항목의 고유 ID입니다. 사람이 읽는 제목·레지스터 주소와 구분합니다.',
 'DataType':'원천 값 해석을 위한 자료형입니다. 주소만 알아서는 값의 의미를 확정할 수 없습니다.',
 'ReadFunction':'원천 값을 읽는 통신 기능입니다. 이 예제는 가상의 입력 레지스터 읽기를 설명합니다.',
 'ZeroBasedRegisterAddress':'0부터 세는 가상 레지스터 주소입니다. 현장 주소표나 4xxxx 주소 표기와 혼동하지 않습니다.',
 'AccessMode':'접근 방향입니다. 이 예제는 읽기 전용이며 PLC 쓰기 동작을 실행하지 않습니다.',
 'MappingRecordId':'원천 항목과 대상 항목을 연결하는 매핑의 고유 ID입니다.',
 'Direction':'실물에서 읽은 값을 AAS에 반영하는 방향입니다. 파일을 열면 자동 실행된다는 뜻은 아닙니다.',
 'TransformationStatus':'형식 변환·비트 추출·배율 등의 확인 상태입니다. 미확인 변환을 검증된 설정으로 쓰지 않습니다.',
 'ExecutionState':'이 매핑의 실행 상태입니다. 현재 미실행이며 데이터가 들어오는 것을 보장하지 않습니다.',
 'IllustrationOnly':'학습용 정의라는 표시입니다. 실제 실행 설정으로 승인된 항목이 아닙니다.',
 'Value':'데이터를 실제로 반영할 목적지입니다. 아직 수집하지 않아 value가 없습니다. 0이나 false와 다릅니다.',
 'Quality':'값의 수집·유효 상태입니다. 이 예제는 미수집입니다.',
 'SourceTimestampStatus':'원천 장치에서 값이 만들어진 시각의 확인 상태입니다.',
 'ReceivedTimestampStatus':'수집기가 값을 받은 시각의 확인 상태입니다. 원천 시각과 다릅니다.',
 'StalenessStatus':'값이 너무 오래됐는지의 판단 상태입니다. 수집 전에는 정상 최신값으로 표시하지 않습니다.',
 'IllustrativeValue':'설명용 가상 값입니다. 실제 수집값이 아니며 Sink가 가리키는 목적지도 아닙니다.',
 'ExecutionStatus':'수집 실행기의 계획 상태입니다. 이 파일의 계획은 실행되지 않습니다.',
 'RuntimeProfile':'실행기가 이 교육용 프로필을 해석할 수 있는지의 상태입니다. 자동 호환을 보장하지 않습니다.',
 'PollingIntervalStatus':'주기적으로 읽을 간격의 결정 상태입니다. 임의 주기를 현장 설정으로 확정하지 않습니다.',
 'DocumentRecordId':'문서 기록의 고유 ID입니다. 파일명이나 파일 바이트 해시와 다릅니다.',
 'DocumentKind':'문서의 용도 분류입니다. 매뉴얼·구성 안내 등의 목적을 구분합니다.',
 'SHA256':'첨부 파일 바이트의 해시입니다. 파일 동일성 근거이며 PLC 실행본 일치 증거는 아닙니다.',
 'AssemblyReference':'이 구성품이 속하는 PLC 세트 AAS를 가리킵니다.',
 'ComponentReference':'장착된 실물의 개별 AAS를 가리킵니다. 이 참조가 세트와 구성품을 연결합니다.',
 'ParentMountingReference':'상위 랙의 장착 기록을 가리킵니다. 실물 AAS가 아닌 장착 관계 요소 참조입니다.',
 'SoftwareReference':'적용한 소프트웨어의 정의 레코드를 가리킵니다.',
 'TargetReference':'이 적용·문서·변경 기록이 어떤 자산에 관한 것인지 가리킵니다.',
 'TransportPortReference':'CPU의 논리 데이터 서비스가 사용하는 통신 모듈의 물리 포트를 가리킵니다.',
 'Source':'읽어올 데이터의 정의를 가리킵니다. 이 예제는 CPU AAS 안의 AID 원천 항목입니다.',
 'Sink':'읽은 값을 넣을 대상 요소를 가리킵니다. OperationalData의 실제 Value가 목적지입니다.',
 'ConnectedPorts':'first와 second가 서로 연결된 두 포트를 가리킵니다. 배선 관계이며 데이터 매핑과 다릅니다.',
 'ControlsMachine':'CPU가 제어에 참여하는 기계와의 관계입니다. 장착·배선·매핑 관계와 구분합니다.',
 'Attachment':'AASX 패키지 내부의 실제 첨부 문서를 가리키는 File 요소입니다.',
}
GROUPS = {
 'Mountings':'장착 관계 목록입니다. #00부터 세는 순번은 참조 경로이며 영구 실물 ID가 아닙니다.',
 'Ports':'이 실물의 물리 포트 목록입니다. 접속 서비스 정의인 AID와 구분합니다.',
 'Channels':'이 I/O 모듈의 채널 기록 목록입니다.',
 'SoftwareItems':'소프트웨어 정의 목록입니다. CPU 적용 기록과 분리합니다.',
 'Deployments':'소프트웨어를 어떤 CPU에 적용했는지의 기록 목록입니다.',
 'ChangeRecords':'변경 기록 목록입니다. 실제 발생일·기록일을 구분합니다.',
 'Documents':'자료 기록 목록입니다. 대상·출처·첨부를 함께 확인합니다.',
 'NetworkLinks':'물리 포트 사이의 연결 기록 목록입니다.',
 'MappingConfigurations':'데이터 연결 목록입니다. 각 항목의 Source와 Sink를 함께 봅니다.',
 'PLCDataService':'CPU가 제공하는 데이터 서비스 묶음입니다. CPU의 서비스와 통신 모듈의 포트가 참조로 연결됩니다.',
 'EndpointMetadata':'서비스의 접속 주소·프로토콜·활성 상태를 묶습니다.',
 'InteractionMetadata':'서비스를 통해 읽을 수 있는 데이터 항목의 정의입니다.',
 'Properties':'CPU에서 읽는 신호 정의들을 묶습니다. 실제 측정값을 보관하는 곳이 아닙니다.',
 'MappingReferences':'게이트웨이가 처리할 대상으로 삼은 AIMC 서브모델 참조 목록입니다. 실행되었다는 증거는 아닙니다.',
 'ProductionCount':'생산 카운터입니다. AID에서는 읽는 정의, OperationalData에서는 값을 반영할 항목입니다.',
 'CpuRunning':'CPU 운전 상태입니다. 읽기 원천과 대상 값의 위치를 구분합니다.',
 'Input0':'일반 I/O의 IN0 상태입니다. 독립 IP 없이 CPU 서비스를 통해 반영하는 예시입니다.',
 'PowerFault':'전원 이상 상태입니다. 전원 AAS가 대상이며 CPU AID가 원천입니다.',
 'SetFault':'PLC 세트 이상 상태입니다. 기계가 아닌 PLC 세트도 데이터의 대상이 될 수 있습니다.',
}



SUBMODEL_HELP = {
 'AssetManagement': '자산의 관리 정보를 모아 놓은 영역입니다. 사람으로 비유하면 기본 관리대장입니다.\n들어가는 정보: 자산 분류, 운영 상태, 위치, 담당, 조사 진행, 기록 버전.\n언제 사용하나: 통신 여부와 관계없이 자산을 등록하고 관리할 때 사용합니다.\n구분: 제조사 제품 사양이나 실제 측정값은 다른 영역에서 관리합니다.',
 'ProductInformation': '자산 자체가 어떤 제품이며 어떤 사양을 갖는지 설명하는 영역입니다.\n들어가는 정보: 제조사, 정확한 형번, 일련번호, 정격·용량·지원 기능·포트·채널 사양과 출처.\n언제 사용하나: 제품 식별, 교체품 검토, 제조사 문서 대조에 사용합니다.\n구분: 제품이 지원하는 기능과 현장에서 실제로 켠 설정은 다릅니다. 모르면 미확인으로 둡니다.',
 'AssemblyStructure': '여러 자산을 어떤 구성으로 조립하거나 장착했는지 기록하는 영역입니다.\n들어가는 정보: 조립체 참조, 구성품 참조, 상위 장착 위치, 역할, 장착 기간, 상태, 근거.\n언제 사용하나: 구성품 목록, 위치 이동, 교체 전후 구성을 확인할 때 사용합니다.\n구분: 각 구성품의 제품 정보는 해당 자산에서 관리합니다. 배선이나 데이터 흐름을 뜻하지 않습니다.',
 'SoftwareConfiguration': '어떤 소프트웨어를 어느 자산에 적용했는지 관리하는 영역입니다.\n들어가는 정보: 프로그램·펌웨어 이름, 버전, 정의 기록, 적용 대상, 적용 상태, 적용·종료 시점, 관련 자료.\n언제 사용하나: 버전 변경, 백업 대조, 교체 후 복구를 준비할 때 사용합니다.\n구분: 소프트웨어 자체의 정의와 특정 장치에 적용한 기록을 나눕니다. 백업 파일이 있다고 현재 실행본과 일치하는 것은 아닙니다.',
 'OperationalData': '그 자산에 대해 관측하거나 계산한 상태·수치를 담는 영역입니다. 쉽게 말해 자산의 상태표입니다. 특정 공정이나 기계에 한정되지 않습니다.\n들어가는 정보: 항목 이름과 의미, 값, 자료형, 필요한 단위, 값이 만들어진 시각과 수신 시각, 품질·오래됨 상태, 원천 참조 등입니다. 이 예제는 그중 값과 상태·시각 확인 정보를 보여줍니다.\n언제 사용하나: 상태 표시, 수치 모니터링, 다른 시스템에 최신 정보를 제공할 때 사용합니다. 상태 신호·전력·횟수 등 자산에 맞는 항목을 선택합니다.\n구분: 정격 사양은 ProductInformation, 읽는 방법은 AID, 값을 어디에 넣을지는 AIMC입니다. 장기 이력을 모두 여기에 쌓아야 하는 것은 아닙니다.\n이 파일 읽는 법: SetFault는 공통 필수 항목이 아니라 세트 이상 상태를 보여주는 가상 예시입니다. Value가 없으면 미수집이며 0·false가 아닙니다. IllustrativeValue는 이해를 돕는 별도 예시 값입니다.',
 'AssetInterfacesDescription': '자산이나 관련 서비스에서 데이터를 어떤 방식으로 얻는지 설명하는 영역입니다. 약칭은 AID입니다. 쉽게 말해 데이터를 읽는 안내서입니다.\n들어가는 정보: 서비스 주소, 통신 방식, 필요한 접근 조건, 읽을 항목의 식별자·주소·자료형·읽기 동작 등입니다. 이 파일은 가상 접속 정보와 읽기 항목을 보여줍니다.\n언제 사용하나: 수집기가 어떤 서비스에 접근해 무엇을 읽어야 하는지 정리할 때 사용합니다.\n구분: 물리 포트가 어디 있는지와 논리 데이터 서비스를 누가 제공하는지는 다를 수 있습니다. AID 자체가 통신을 실행하지 않습니다.',
 'AssetInterfacesMappingConfiguration': '읽어온 원천 데이터를 어느 AAS 항목에 반영할지 설명하는 연결표입니다. 약칭은 AIMC입니다.\n들어가는 정보: 매핑 기록 ID, Source(원천 항목 참조), Sink(대상 항목 참조), 방향, 필요한 변환 조건, 실행 상태 등입니다.\n언제 사용하나: 한 장치에서 읽은 정보를 자기 자산 또는 다른 자산의 상태·수치 항목에 연결할 때 사용합니다. 대상은 기계뿐 아니라 장치·모듈·조립체 등 어느 자산이든 될 수 있습니다.\n구분: AID는 어디서 어떻게 읽는지, OperationalData는 대상 값, AIMC는 두 항목의 연결입니다. 이 연결이 있다고 실제 데이터가 이미 수집된 것은 아닙니다.\n이 파일 읽는 법: MappingConfigurations 안의 각 기록에서 Source와 Sink를 함께 확인합니다. 대상 자산에 AIMC를 두는 것은 이 설계의 관리 규칙이지 모든 AAS에 강제되는 규칙이 아닙니다.',
 'AssetDocumentation': '자산과 관련된 자료를 찾고 이해하기 위한 문서 목록입니다. 쉽게 말해 자산의 자료함입니다.\n들어가는 정보: 문서 제목, 종류, 버전, 관련 자산·소프트웨어 참조, 발행처·출처, 적용 범위, 첨부 파일 또는 외부 주소, 파일 해시 등입니다. 이 예제에는 안내 문서와 관련 대상·첨부 경로·해시가 있습니다.\n언제 사용하나: 매뉴얼, 도면, 구성 안내, 사진, 백업, 점검 결과 등을 자산과 연결할 때 사용합니다.\n구분: Documents는 문서 목록이고 각 항목은 문서 한 건의 기록입니다. Attachment는 실제 파일의 위치를 가리킵니다. 문서 제목이나 링크가 있다는 사실만으로 최신성·정확성·현장 적용성을 보장하지 않습니다. 외부 주소를 자동 다운로드하지 않습니다.',
 'ChangeAndEvidence': '무엇이 바뀌었고 어떤 근거로 확인했는지 남기는 영역입니다.\n들어가는 정보: 대상, 변경 전후, 변경 이유, 실제 발생 시점, 기록 시점, 확인 방법·결과, 자료 참조.\n언제 사용하나: 교체·이동·설정 변경·점검 결과를 나중에 추적할 때 사용합니다.\n구분: 변경 기록과 확인 근거는 다릅니다. 이 파일의 예제 생성 기록은 실제 장착 확인이나 통신 시험 기록이 아닙니다.',
 'AssetRelations': '자산 또는 자산의 특정 부분 사이의 관계를 설명하는 영역입니다.\n들어가는 정보: 관계 종류, 양쪽 대상 참조, 관계의 범위·조건·기간·확인 근거.\n언제 사용하나: 포트 간 연결, 제어 참여, 다른 자산과의 연관을 찾을 때 사용합니다.\n구분: 같은 관계표 안에서도 물리 연결과 제어 관계의 의미는 다릅니다. 이름만 연결하지 않고 대상 ID·요소 경로를 참조합니다.',
 'CollectorExecutionPlan': '데이터를 수집하는 실행기가 어떤 매핑을 처리할지 설명하는 계획입니다.\n들어가는 정보: 실행 상태, 지원 프로필·버전 확인, 읽기 전용 여부, 수집 주기, 처리할 매핑 참조.\n언제 사용하나: 정의된 데이터 연결을 실제 실행기에 적용하기 전에 검토할 때 사용합니다.\n구분: AID·AIMC는 정보 모델이며 실행기가 아닙니다. 이 파일은 실행 계획을 설명할 뿐 수집을 시작하지 않습니다.'
}

def main():
    with zipfile.ZipFile(DIR / '03_DataMapping_9_Assets.aasx') as z:
        env = json.loads(z.read('aasx/data.json'))
    objects = {o['id']: o for k in ('assetAdministrationShells','submodels') for o in env[k]}
    models = {s['id']: s for s in env['submodels']}
    paths, anchors = {}, {}
    def anchor(keys):
        return 'n-' + hashlib.sha256(json.dumps(keys).encode()).hexdigest()[:16]
    def index(obj, keys, path):
        tag = anchor(keys)
        anchors[tuple(keys)] = tag
        paths[tuple(keys)] = path
        children = obj.get('submodelElements', obj.get('value', []))
        if isinstance(children, list):
            for i, child in enumerate(children):
                if not isinstance(child, dict) or 'modelType' not in child:continue
                part = str(i) if obj['modelType']=='SubmodelElementList' else child['idShort']
                index(child, keys+[part], path+('/#'+part.zfill(2) if obj['modelType']=='SubmodelElementList' else '/'+part))
    for a in env['assetAdministrationShells']:
        index(a,[a['id']],'/'+a['idShort'])
        for ref in a['submodels']:
            s=models[ref['keys'][0]['value']]
            index(s,[s['id']],'/'+a['idShort']+'/'+s['idShort'])
    esc=lambda s:html.escape(str(s),quote=True)
    refs=[]
    def reference(ref):
        keys=[k['value'] for k in ref['keys']]
        target=anchors.get(tuple(keys))
        refs.append(target)
        label=paths.get(tuple(keys),'미해결 참조')
        rows='\n'.join(k['type']+': '+k['value'] for k in ref['keys'])
        return '<p><b>연결 대상:</b> '+(f'<a href="#{target}">{esc(label)}</a>' if target else esc(label))+'</p><pre>'+esc(rows)+'</pre>'
    def render(obj, keys, path, label=None):
        kind=obj['modelType'];name=label or obj.get('idShort','목록 항목')
        text=SUBMODEL_HELP.get(name,'') if kind=='Submodel' else NOTES.get(name,GROUPS.get(name,''))
        if name=='Title':text='이 문서의 제목입니다.' if 'Documents' in path else '이 신호의 표시 제목입니다.'
        if name.startswith('Mapping') and kind=='ReferenceElement':text='수집 게이트웨이의 실행 계획이 참조하는 AIMC입니다. 참조가 있어도 수집은 미실행입니다.'
        if kind=='SubmodelElementCollection' and not obj.get('idShort'):text='목록 안의 한 기록입니다. 순번과 별도로 기록 ID를 유지하며 하위 값·참조를 함께 확인합니다.'
        desc='\n'.join(d['text'] for d in obj.get('description',[]) if d.get('language')=='ko')
        if not text:text=desc
        if not text and kind=='AssetAdministrationShell':text='독립적으로 식별하는 자산의 정보철입니다. 자산 ID와 AAS ID를 구분합니다.'
        if not text:raise ValueError('Missing teaching note: '+path)
        body=[f'<details open id="{anchor(keys)}"><summary>{esc(name)} <small>({kind})</small></summary>']
        if 'id' in obj:body.append('<pre>AAS/서브모델 ID: '+esc(obj['id'])+'</pre>')
        if kind=='AssetAdministrationShell':
            labeltext=' / '.join(n['text'] for n in obj.get('displayName',[]))
            body.append('<pre>관리 이름: '+esc(labeltext)+'\n자산 ID: '+esc(obj['assetInformation']['globalAssetId'])+'</pre>')
        if kind=='Property':
            value=json.dumps(obj['value'],ensure_ascii=False) if 'value' in obj else '없음 — 아직 미수집 / 미입력 (0 또는 false가 아님)'
            body.append('<pre>자료형: '+esc(obj['valueType'])+'\n값: '+esc(value)+'</pre>')
        if kind=='ReferenceElement':body.append(reference(obj['value']))
        if kind=='RelationshipElement':
            body.append('<b>first — 관계의 첫 대상</b>'+reference(obj['first'])+'<b>second — 관계의 둘째 대상</b>'+reference(obj['second']))
        if kind=='File':body.append('<pre>파일 경로: '+esc(obj['value'])+'\n형식: '+esc(obj['contentType'])+'</pre>')
        if desc and desc!=text and kind!='Submodel':text+='\n파일에 있는 설명: '+desc
        classification='시스템 생성 식별자' if name.endswith('RecordId') or name in ('DatapointId','SHA256','Revision','ProfileVersion') else '가상 예제 / 현장 미검증'
        if name=='Value':classification='미수집 — 실제 값 없음'
        elif name=='IllustrativeValue':classification='설명용 값 — 수집값 아님'
        body.append('<pre>'+esc(text)+'\n\n계층 위치: '+esc(path)+'\n정보 구분: '+esc(classification)+'</pre>')
        if kind=='AssetAdministrationShell':
            for ref in obj['submodels']:
                s=models[ref['keys'][0]['value']]
                body.append(render(s,[s['id']],path+'/'+s['idShort']))
        else:
            children=obj.get('submodelElements',obj.get('value',[]))
            if isinstance(children,list):
                for i,ch in enumerate(children):
                    part=str(i) if kind=='SubmodelElementList' else ch['idShort']
                    display='#'+str(i).zfill(2) if kind=='SubmodelElementList' else None
                    body.append(render(ch,keys+[part],path+'/'+(display or part),display))
        body.append('</details>')
        return '\n'.join(body)
    trees=[render(a,[a['id']],'/'+a['idShort']) for a in env['assetAdministrationShells']]
    assert all(refs), 'unresolved model references'
    nav=' · '.join(f'<a href="#{anchor([a["id"]])}">{esc(a["idShort"])}</a>' for a in env['assetAdministrationShells'])
    content='''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>전체 9개 AASX — 계층별 학습 설명</title><style>
body{font:15px/1.85 system-ui,"Malgun Gothic",sans-serif;margin:36px auto;padding:0 24px;max-width:1150px;color:#18382f;background:#fff}details{margin:12px 0 12px 20px;border-top:1px solid #dce6e0;padding-top:9px}summary{cursor:pointer;font-weight:650;overflow-wrap:anywhere}pre{font:inherit;white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f5f3;padding:12px;margin:10px 0}small{color:#4b635b}h1{font-size:28px;line-height:1.4}h2{font-size:20px;margin-top:32px}a{color:#075f59;text-underline-offset:4px;overflow-wrap:anywhere}button{font:inherit;background:#f1f5f3;border:1px solid #a7bcb1;padding:7px 13px;margin:8px 8px 10px 0;cursor:pointer}a:focus-visible,summary:focus-visible,button:focus-visible{outline:3px solid #ad6615;outline-offset:3px}:target{border:2px solid #397d63;padding:12px;scroll-margin:24px}nav{line-height:2.2}@media(max-width:650px){body{padding:0 14px;margin:24px auto}details{margin-left:10px}h1{font-size:23px}}@media print{button{display:none}}
</style></head><body><h1>전체 9개 AASX — 계층별 학습 설명</h1><p>Package Explorer의 트리를 따라 <b>요소 이름 → 실제 값 → 의미 → 계층 위치 → 정보 구분</b> 순서로 읽는 학습용 문서입니다. 전체 9개 파일 하나로 앞 단계의 내용을 모두 살펴볼 수 있습니다.</p><p>대상: <b>03_DataMapping_9_Assets.aasx</b> · Notion 설계 0.2 기반 · 9 AAS / 34 서브모델. 모든 값·관계는 가상입니다. AID/AIMC는 앱 교육용 프로필이며 공식 템플릿 적합성·실기기 검증본이 아닙니다.</p>
<h2>먼저 알아둘 말</h2><pre>서브모델(Submodel): 자산 정보철 안에서 같은 목적의 정보를 모은 분류입니다. 예를 들어 관리대장, 상태표, 자료함처럼 역할을 나눕니다.\nSMC: 관련 항목을 묶은 한 묶음입니다.\nSML: 같은 종류의 기록을 여러 개 담는 목록입니다.\nProperty: 값 하나를 담는 항목입니다.\nReferenceElement: 다른 자산이나 항목을 가리키는 참조입니다.\nAAS/서브모델 ID: 정보철과 정보 묶음을 구분하는 식별자입니다. 제품 형번·일련번호·IP 주소가 아닙니다.\n\n교육용 앱 프로필이라는 말: 개념을 설명하려고 이 앱에서 정한 정보 구조라는 뜻입니다.\nAID·AIMC 자체는 공식 템플릿이 있는 개념이지만, 이 예제는 그 공식 구조를 완전히 구현·검증한 파일이 아닙니다.\n따라서 같은 서브모델 이름이 보인다는 이유로 다른 수집기가 곧바로 이해하거나 실행할 수 있다고 보면 안 됩니다.\n이 문서의 일반 설명과 실제 예제에 들어 있는 필드는 구분해서 읽으세요.</pre><h2>연결을 먼저 찾아보기</h2><pre>장착: PLC_Set / AssemblyStructure / Mountings / #02 / ComponentReference
배선: NetworkSwitch_A / AssetRelations / NetworkLinks / #00 / ConnectedPorts
매핑: Machine_A / AssetInterfacesMappingConfiguration / MappingConfigurations / #00
  Source → CPU의 AID / PLCDataService / InteractionMetadata / Properties / ProductionCount
  Sink   → Machine_A / OperationalData / ProductionCount / Value

Ref를 선택해 오른쪽 value를 확인하고 Jump를 누르면 참조 대상으로 이동합니다.
이 HTML에서는 ‘연결 대상’ 링크를 누르면 해당 요소로 이동합니다.
#00은 첫 번째 목록 항목, #02는 세 번째 항목입니다.
파일의 관계 정의와 실제 장착·통신 성공은 다릅니다.</pre>
<nav>__NAV__</nav><button id="expand" type="button">모두 펼치기</button><button id="collapse" type="button">모두 접기</button>
__TREES__
<script>document.getElementById('expand').onclick=()=>document.querySelectorAll('details').forEach(e=>e.open=true);document.getElementById('collapse').onclick=()=>document.querySelectorAll('details').forEach(e=>e.open=false);function reveal(){const e=document.getElementById(location.hash.slice(1));if(!e)return;for(let p=e;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;e.scrollIntoView();}window.addEventListener('hashchange',reveal);reveal();</script></body></html>'''.replace('__NAV__',nav).replace('__TREES__','\n'.join(trees))
    out=DIR/'03_전체9개AAS_계층설명_학습용.html'
    out.write_text(content,encoding='utf-8')
    print(json.dumps({'file':str(out),'annotated_elements':len(anchors),'resolved_links':len(refs)},ensure_ascii=True))


if __name__=='__main__':main()

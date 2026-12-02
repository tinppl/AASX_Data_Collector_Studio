# 다음 PC / 다음 Codex를 위한 인계

## 2026-12-02 / 공장 중심 화면과 연결 진입 통합

공장의 주 메뉴를 공장 홈·자산 대장·데이터 연결·수집 현황으로 정리했다. 설비의 측정값·연결에서 기존 초안을 바로 열며, 초안이 여러 개면 선택하고 없으면 공장 연결 묶음에 만들도록 했다. 기존 프로젝트 URL은 연결 기록으로 열 수 있다. 자산의 기존 통신 조사 필드는 상세에서 조회할 수 있다.

데이터 연결 목록의 측정값 링크는 같은 초안을 열고 값으로 이동한다. 적용된 설정이 현재 초안과 일치할 때 값 행에서 단발 읽기가 가능하다. 공장 수집 화면은 현재 설정과 일치하는 공장 작업만 시작하며, 실행 중인 작업이 모두 그 공장 소속일 때 중지할 수 있다.

Python 회귀 50개와 Python·JS 구문 검사를 통과했다. Chrome에서 가상 공장 등록, AASX 다운로드·중복 미리보기, 동일 초안 복귀, 모바일 화면, Modbus 27°C 단발 읽기, 공장 수집 시작·중지를 검증했다. 후속 범위는 값별 복수 원천, 공유 PLC 설정 통합, 기존 조사 필드 채택과 AASX 속성 후보 편집, 현장 검증 기록 보존이다.

## 2026-12-02 / 공장 단위 프로젝트로 사용자 의도 정정

사용자가 말한 프로젝트는 한 공장의 작업 공간이다. 공장 아래 자동화 프로젝트를 별도로 만드는 기존 흐름이 설비 등록과 통신 연결을 갈라놓는 문제를 검토했다. [화면 이동과 기능 통합 개선 보고서](https://app.notion.com/p/42ad527ed71981f7a9adf7ea212bddf1)에 화면별 버튼 조치, 동일 연결 편집기로의 진입, 기존 복수 초안 보존과 출시 판정 과제를 기록했다. 구현 전 제안이며 실행 중인 Studio는 기존 구조를 사용한다.

## Aivill 가상 생산 셀 데모

기본 데이터 폴더를 사용하는 8765번 Studio에서 가상 자산 7개와 생산 횟수 프로젝트를 등록했다. 가져오기 파일은 Git 제외 경로 `data/aivill-demo/Aivill_Cycle_Counter.aasx`에 있다. 로컬 시뮬레이터 재시작은 `python data/aivill-demo/virtual_plc.py`다. FC04 입력 주소 20에서 126·127회, 품질 OK를 확인했다. 주기 수집은 시작하지 않았다. [상세 검증 보고서](https://app.notion.com/p/428d527ed71981e4b087fd961547f5c2).

## 2026-11-30 / 공장별 Studio 1차 구현

`/#/factories`에서 기업·공장을 등록하거나 선택한다. 공장 홈의 첫 설비 등록은 이름·유형으로 시작하며 등록 후 설비 상세에서 AASX를 받는다. 기존 파일 가져오기 미리보기는 대상 공장과 기존 실물 여부를 표시한다. 프로젝트에서 공장 자산을 선택하면 같은 실물을 참조하는 초안이 열리고, 한국어로 값을 기록한 뒤 읽을 장치를 고르고 설정을 미리볼 수 있다.

공장 미지정 자산을 열어 자산 작업의 공장 소속 지정을 사용한다. 함께 배정될 설비 목록을 먼저 확인한다. 그 후 미지정 프로젝트에 동일 공장을 지정한다. 공장 지정은 기존 자산 ID, AAS ID, 관계, 초안 ID를 보존한다. 운영 DB에서 일괄 이전을 수행하기 전에 SQLite와 JSON 포트폴리오를 한 쌍으로 백업한다.

로컬 가상 데이터 실행 예시는 `python server.py --no-browser --port 8792 --data-dir data/qa-factory-studio`다. 브라우저에서 `http://127.0.0.1:8792/#/factories`를 연다. Python 회귀 50개, Python·JS 구문, 고정 IDTA AAS 3.2 스키마, Chrome 1280px·360px을 확인했다. Chrome에서는 가상 설비 등록, AASX 다운로드와 중복 미리보기, 프로젝트 자산 선택, 한글 값 저장·새로고침, 읽을 장치 선택 및 읽기 설정 미리보기를 검증했다.

다음 작업은 여러 설비가 같은 PLC를 사용할 때 실행 설정의 장치 중복을 해소하는 작업, 설비당 복수 원천, 기존 AASX 속성에서 값 후보를 제안하는 화면, 현장 확인 근거 기록 및 실사용자 관찰이다. 사전 설계와 합격 조건은 [1~3단계 상세 인수인계](FACTORY_STUDIO_HANDOFF.md)에 있다.

## 2026-11-30 / 기업·공장 선택과 공정 연결 설계 제안

다음 구현 AI의 시작 문서는 [공장별 Studio 1~3단계 상세 인수인계](FACTORY_STUDIO_HANDOFF.md)다. 두 저장소의 파일·함수·라우트를 확인해 데이터 이전, 공장 홈·등록·AASX 교환, 프로젝트 값과 원천 연결의 구현 순서 및 UI·UX 합격 조건을 작성했다. 이번 산출물은 개발 명세이며 구현·브라우저 검증·현장 사용자 평가는 다음 작업이다.

두 저장소의 현행 모델과 화면 코드를 대조해 [공장별 Studio 개발 순서와 완료 기준](PLATFORM.md)에 기록했다. 공장 소속 자산을 프로젝트가 참조하고, DX 방식의 값·원천 매핑을 기존 Studio에서 제공하는 제안이다. 이번 변경 범위는 문서다. 다음 구현 후보는 공장 ID와 기존 자산·프로젝트의 소속 이전 및 범위 검증이다.

## 8791 가상 설비 미리보기

메인 작업 폴더에서 `python server.py --assets --port 8791 --data-dir data/preview-8791`로 실행한다. 화면 진입점은 `http://127.0.0.1:8791/#/studio`다. 05c3의 전용 데이터 폴더를 메인 폴더로 복사하고 파일 해시, SQLite 무결성, 이전과 동일한 자산 API 상태를 확인했다. 현재 SQLite는 메인 폴더의 `data/preview-8791/asset-workspace/workspace.sqlite`다. DBeaver 연결의 파일 경로도 새 위치로 바꾼다. 05c3 사본은 복구용이다.

갱신일: 2026-11-27 (Asia/Seoul)

## 2026-11-27 / AASX 스튜디오 통합

기본 화면 `/#/studio`에서 SQLite 설비 등록·계층·누락 보완·AASX 가져오기와 인계를 제공한다. `/assets.html`은 자산·탭 링크를 보존해 이동한다. 스튜디오의 공통 메뉴와 명암 테마를 사용한다. PLC의 문서·첨부, 프로그램 버전·적용 대상, 현장 발생일 기록은 자산 상세에 추가했다. 현재 AASX에는 자료를 앱 정의 `MaintenanceRecords`로 선택 출력한다. 기존 PLC 브라우저 기록은 `/plc.html`에서 백업하거나 AASX로 내보낼 수 있다. 기존 공정 초안과 브라우저 백업의 자동 병합은 후속이다.

설비 상세에서 공정을 선택하면 같은 실물 ID와 AAS ID를 참조하는 공정별 수집 초안을 연다. 같은 설비와 공정의 재진입은 기존 초안을 복원한다. 연결 설정과 다중 신호는 공정별로 저장한다. 미리보기 후 기본 식별 정보가 바뀌면 적용을 다시 검토한다. 가져오기·초안 저장·미리보기는 장치 접속 없이 처리한다.

기존 작업 트리의 SQLite는 읽기 전용으로 열어 현재 로컬 작업 공간에 24개 자산의 사본을 만들었다. 무결성 검사 통과. 원본과 사본은 별도 파일이다. 가상 DB로 Chrome 1264px·360px 등록/복원, 문서·프로그램 기록 복원, 공정 없음 상태, 동일 자산 수집 화면 왕복, 충돌 시 입력 유지와 다크 테마를 확인했다. 48개 Python 회귀, Python·JS 구문 검사와 고정 AAS 3.2 JSON 스키마 검사를 통과했다. 외부 AAS 뷰어와 실기기 검증은 후속이다.

2026-11-27 · [Notion PLC AASX 템플릿 32절](https://app.notion.com/p/40fd527ed71981609df7d9fda8e0142e)에 세 자산 화면의 통합 제안과 전환 기준을 기록하고 재조회했다. 최신 `/assets.html`은 연결된 `05c3` 작업트리에 있어 그 사본의 세 화면을 비교했다. 설비 자산 관리의 등록·연속 보완을 유지하고 PLC의 프로그램·근거·교체 이력, 스튜디오의 공정별 복수 신호·명시적 설정 적용을 같은 자산에서 여는 제안이다. 가상 입력과 메모리 DB로 등록 확장에 통신 필드가 빠지는 점, 공동 관리 모듈을 재출력하면 독립 AAS가 되며 저장 원본 바이트는 유지되는 점을 확인했다. 제품 구현·현장 사용자 비교·실기기 검증은 후속이다. 첫 구현 후보는 가상 PLC 한 대의 등록→CPU 교체→근거 문서 인계이고, 이어 같은 자산을 참조하는 공정별 수집 초안을 검증한다.

2026-11-18: [Notion 29절](https://app.notion.com/p/40fd527ed71981609df7d9fda8e0142e)에 사출기 작성·내보내기 v1 설계안을 추가하고 저장을 확인했다. PLC의 네 가지 출력 목적을 재사용하며, 장착 시점의 02011 계층과 독립 금형을 다룬다. 다음은 가상 사출기·금형으로 인계 및 이력 파일을 먼저 만들고 표준 구조, 참조, 금형 탈착 전후, MDX 재가져오기를 검증하는 일이다. 파일 생성과 실기기 검증은 후속이다.

2026-11-18: 개인 MDX 검토 화면의 Structure에서 랙의 `여기에 장착`과 `포트 연결`을 제공한다. 브라우저에서 기등록 DI를 랙 슬롯 3에 장착하고 HMI를 Ethernet 통신으로 기록했으며, 미확인 포트에서만 연결 종류가 표시되는 것을 확인했다. 타입 검사와 변경 파일 린트가 통과했다. 포트는 가상 항목이며 실제 장치 통신, 공용 DB, AASX 연동은 후속이다.

2026-11-18: 개인 MDX 사본의 PLC 구성품 화면에 `기존 자산 연결`을 추가했다. 가상 자산 목록에서 DI를 장착 위치 미정으로, HMI를 별도 통신 상대로 연결하는 흐름을 브라우저에서 확인했다. 검토 서버는 5180 포트다. 저장은 검토 탭 메모리 범위이며 실제 관계 API와 AASX 출력 연결은 후속이다.

2026-11-18: 개인 MDX 사본의 기존 Asset Management → 자산 추가와 Structure에 PLC 구성품 검토 화면을 연결했다. 가상 데이터로 전원·통신 모듈 선등록, 랙 후등록, 슬롯 중복 오류, 두 모듈 일괄 배치를 브라우저에서 확인했다. 검토 주소는 `http://127.0.0.1:5179/app/asset-management?asset=1&settings_view=graph`다. 구성 배치는 페이지 메모리에 저장한다. 공용 DB 저장, 기존 자산 관계 API 연동, AASX 내보내기는 후속이다.

2026-11-11: [Notion 28절](https://app.notion.com/p/40fd527ed71981609df7d9fda8e0142e)에 PLC 작성·내보내기 템플릿 v1을 정리했다. 설비 인계, 읽기 방법 전달, AAS 값 매핑, 이력 공유의 네 AASX와 동일 JSON을 `data/plc-idta-export-examples/`에 생성했다. `python tools/build_plc_idta_export_examples.py`로 운영 예제 AASX에서 재생성한다. 각각 공식 서브모델 구성과 예제용 앱 대상 속성을 선택하며, 매핑을 제외한 이력 파일에서 AID·AIMC 없이 기록을 보존했다. 네 파일의 AAS 3.2 스키마·내부 참조·첨부·앱 가져오기 검사를 통과했다. 실제 장치 수집과 외부 실행기의 AIMC 적용은 미검증이다.

2026-11-10: MDX 개인 작업 사본에서 기존 `Asset Management → 자산 추가`에 PLC 직접 작성, 기존 일반 자산 양식, 기존 AASX 등록 진입을 연결했다. PLC는 장비(DEVICE)·PLC 유형으로 기존 자산 API를 사용하고, 이름만으로 등록하거나 기본 AAS 생성을 선택할 수 있다. 성공하면 생성한 자산의 기본 정보가 열린다. Windows 빌드를 막던 플랫폼 메뉴 파일명의 대소문자 충돌은 개인 사본에서만 파일명을 구분해 해결했다. 타입 검사·Platform 빌드·변경 파일 린트·기존 테스트 18개 통과. 로컬 가상 API로 브라우저에서 필수 이름, 등록 후 상세 이동, 중복 번호 오류와 입력 보존, 기본 AAS 선택, 기존 AASX 등록 화면 진입을 확인했다. 개인 검토 서버는 `web/frontend`에서 `node scripts/plc-review.mjs`로 시작하며 5178 포트와 가상 메모리 데이터를 사용한다. 실제 DB와 AASX 저장·출력 검증은 후속이다.

2026-11-10: MDX 프런트엔드 개인 사본의 `web/frontend/plc-draft-preview.html`에 DB 없이 열 수 있는 PLC 초안 검토 화면을 만들었다. 직접 작성과 예제 데이터 가져오기가 같은 기본 정보·구성품·자료 양식으로 이어지고, 수집 설정은 선택으로 열 수 있다. 브라우저 저장은 검토용 자산 한 건에 한한다. Node에서 필수값 검사, 수집 없는 저장, 복원, 예제 채움, 수집 초안 상태를 확인했다. 프런트 패키지 다운로드와 자동 브라우저의 로컬 파일 열기가 제한되어 실제 MDX 앱 통합과 화면 렌더링은 미검증이다. 다음은 기존 MDX 등록 경로로 고유한 가상 자산 한 건을 추가해 저장·재조회·AASX 출력을 확인하는 일이다. DB 구조 변경이 필요한 경우 팀과 적용 범위를 먼저 확인한다.

2026-11-10: [Notion PLC AASX 템플릿 27.1절](https://app.notion.com/p/40fd527ed71981609df7d9fda8e0142e)에 업체 참여형 MDX 제품 콘셉트를 검토용 제안으로 정리했다. 직접 작성과 AASX 가져오기를 같은 자산 초안에 모으고, 업체 제출과 운영자 승인, 설비 인계용과 수집 설정 이전용을 구분한다. MDX 로컬 문서·내보내기 화면과 IDTA 공식 문서를 대조하고 Notion 반영을 재조회했다. 다음은 PLC 작성 양식 하나로 두 등록 경로, 외부 AAS 도구의 인계용 열기, 다른 MDX의 읽기 태그 하나 적용을 검증하는 일이다. 배포 환경과 실기기는 이번 작업에서 확인하지 않았다.

2026-11-10: 초기 서비스용 공식 서브모델 AASX를 `data/plc-idta-official-example/PLC_Set_IDTA_Official_Example.aasx`로 만들었다. `python tools/build_plc_idta_official_example.py`는 대표 패턴 원본을 읽어 앱 전용 모델 21개와 대상이 끊기는 공식 AIMC 1개를 제외하고, 단자대 SameAs 및 ST 첨부를 정리한다. 22 AAS·44 서브모델·82개 ModelReference·PDF 2개, AAS 3.2 스키마, 앱 가져오기와 보존을 검증했다. [학습 페이지 상단](https://app.notion.com/p/097d527ed71983b8976881cef98150cb)에 포함·제외 기준을 기록했다.

2026-11-10: [Notion 계층별 학습 페이지](https://app.notion.com/p/097d527ed71983b8976881cef98150cb) 상단에 대표 패턴 AASX의 22 AAS·66 서브모델·905개 요소 설명을 추가했다. AASX 내부 JSON에서 값·참조 경로를 읽고, 기존 9개 자산 설명 본문과 첨부 블록이 그대로 아래에 있는지 재조회해 대조했다.

2026-11-10: [Notion 25절](https://app.notion.com/p/40fd527ed71981609df7d9fda8e0142e)에 대표 패턴 AASX의 학습 순서와 새 모듈의 패턴 재사용 판정 실습을 정리했다.

2026-11-10: MAX는 슬롯 충전이 아니라 서로 다른 연결·참조·요소 구조를 각각 보여주는 기준으로 정정했다. [Notion 24절](https://app.notion.com/p/40fd527ed71981609df7d9fda8e0142e)과 `data/plc-idta-patterns-example/PLC_Set_IDTA_Patterns_Example.aasx` 및 동일 JSON에 반영했다. 전원·백플레인 연결을 1건으로 줄이고, 랙 확장·원격 I/O·RS-485·6개 채널 결선·CoManaged/SameAs·철거→예비 패턴을 명시했다. 기존 CPU의 소프트웨어·AID/AIMC/시계열·첨부를 보존했다. `python tools/build_plc_idta_patterns_example.py`는 고정 IDTA 원본과 22절 운영 예제 AASX가 필요하다.

검증: 22 AAS/66 서브모델, AAS 3.2 JSON 스키마, 177개 내부 참조, 5개 물리 포트 연결·6개 신호 패턴, 첨부 3개, 앱 가져오기 및 보존, 회귀 42개와 구문 검사 통과. 기존 MAX 생성기의 기본 Environment가 이전 파일과 일치했다. 실기기·외부 뷰어 검증은 미확인이다.

2026-11-09: 사용자의 하드웨어 MAX 요구에 따라 `data/plc-idta-max-example/PLC_Set_IDTA_Max_Example.aasx` 및 동일 JSON을 생성했다. 메인 12·확장 12·원격 I/O 8 슬롯을 모두 채웠으며, 백플레인 3개·스위치·예비·철거품도 별도 자산으로 모델링했다. 02011 1.1.4의 중첩 `Full` 계층에서 장착 자산 39개를 연결하고, 예비·철거 2개는 앱 이력으로 관리한다. 구성품별 02006/02003과 앱의 슬롯·물리 포트 모델을 포함한다. 기존 소프트웨어, AID/AIMC/시계열, 첨부 3개는 보존했다. 이전 개념도·매뉴얼의 적용 범위를 표시했고 현재 슬롯 배치는 [Notion 23절](https://app.notion.com/p/40fd527ed71981609df7d9fda8e0142e)에 정리했다.

`python tools/build_plc_idta_max_example.py`로 재생성한다. 고정 IDTA 원본과 22절 AASX가 필요하다. 검증은 AAS 3.2 JSON 스키마, 44 AAS/105 서브모델, 288개 내부 참조, 슬롯 32개·포트 연결 7개, ZIP/OPC 및 원본 첨부 일치, 앱 가져오기와 외부 모델 보존을 포함했다. 회귀 테스트 42개와 Python/JS 구문 검사를 통과했다. 실제 조합의 전원·버스·안전 등급과 외부 뷰어 왕복은 후속 검증 대상이다.

2026-11-09: [Notion 22절](https://app.notion.com/p/40fd527ed71981609df7d9fda8e0142e)에 소프트웨어·읽기 전용 데이터 확장 예제를 기록했다. `data/plc-idta-operations-example/PLC_Set_IDTA_Operations_Example.aasx`와 동일 JSON은 이전 PLC 세트·CPU 및 PDF 2개를 유지하고 소프트웨어 Type/Instance AAS, 02007 1.0.3 명판, CPU의 02017 1.2.1 Modbus AID, 세트의 02027 2.0.1 AIMC와 02008 1.1.3 시계열을 추가했다. AAS 4개, 서브모델 11개, 첨부 3개. 앱 정의 SoftwareDeployment에 가상 ST 소스와 SHA-256, 앱 정의 OperationalData에 합성 최신값과 이력 참조가 있다. FC04·입력 주소 20·1워드·1초와 합성 120/121/122는 가상 시나리오다.

재생성은 `python tools/build_plc_idta_operations_example.py`이며 고정 IDTA 원본과 첫 확장 AASX를 사용한다. AAS 3.2 스키마, 내부 참조 25개, 소스 해시·원천/대상·샘플 일치, ZIP/OPC, 앱 업로드 보존 및 회귀 42개를 확인했다. AID 1.2.1과 AIMC 2.0.1의 실행기 호환, 외부 뷰어 왕복, ST 컴파일 및 장치 검증은 후속이다.

2026-11-09: [Notion 21절](https://app.notion.com/p/40fd527ed71981609df7d9fda8e0142e)에 복제 가능한 PLC 최대 입력 양식 17개 입력 묶음과 첫 확장 예제 탐색 경로를 작성했다. `data/plc-idta-asset-example/PLC_Set_IDTA_Asset_Example.aasx`는 가상 PLC 세트와 독립 CPU AAS 2개, 02011 1.1.4·02006 3.0.3(02002 1.0.4 주소)·02003 2.0.4·02004 2.0.4의 서브모델 4개, 배선 개요·매뉴얼 PDF 2개를 담는다. 세트·계층 ID를 재사용하고 CPU Node와 독립 AAS의 자산 ID를 연결했다. 02011 단독 예제와 확장 예제는 별도 파일이다. `python tools/build_plc_idta_asset_example.py`는 고정 원본 및 ReportLab·Pillow·pypdf가 있는 개발 환경에서 실행한다.

검증: AAS 3.2 JSON 스키마와 선택한 공식 템플릿 요소·타입·semanticId, 내부 ModelReference 12개, CPU 자산 ID 일치, ZIP/OPC 및 첨부 2개 바이트, 앱 가져오기 보존과 회귀 42개 통과. PDF 2쪽 렌더링을 확인했고 PDF/A-2b 메타데이터·색상 프로필·글꼴 내장을 점검했다. 독립 PDF/A 검사와 확장 파일의 Explorer 왕복은 미확인이다. 다음은 양식의 소프트웨어 적용 기록과 AID/AIMC/시계열을 같은 가상 구성에 연결하는 작업이다.

2026-11-09: 사용자는 02011 계층 예제에서 나아가 적용 가능한 PLC 입력을 최대 범위로 펼친 템플릿을 원한다. [Notion 20.5절](https://app.notion.com/p/40fd527ed71981609df7d9fda8e0142e)에 전체 입력 양식과 값·첨부·참조를 채운 가상 예제의 두 산출물 제안 및 추가 범위를 기록했다. 다음 구현 후보는 독립 CPU의 02006/02003과 세트의 02004이며, 02017/02027/02008을 이용한 읽기 데이터 흐름은 그다음 단계다.

2026-11-09: 가상 PLC 세트의 공식 IDTA 02011 1.1.4 계층 예제를 `data/plc-idta-example/PLC_Set_IDTA_02011.aasx`와 동일 Environment JSON으로 생성했다. `python tools/build_plc_idta_example.py`로 재생성한다. 생성기는 19절 조사에서 받은 고정 공식 JSON을 SHA-256으로 확인하고 해당 semanticId를 사용한다. `Full` 계층에서 세트의 `EntryNode`가 AAS와 같은 자산 ID를 사용하고, 장착 중인 CPU·전원·통신·입력 모듈을 `CoManagedEntity` 및 `HasPart` 4개로 표현한다. 철거된 가상 통신 모듈은 장착 기록에서만 보존한다.

검증은 IDTA AAS 3.2 JSON 스키마, 고정 02011 구조·semanticId, 9개 ModelReference와 깨진 대상 거부, ZIP CRC와 OPC 관계, 앱의 업로드 분석과 Environment 보존을 포함한다. 기존 회귀 42개는 샌드박스의 임시 파일·로컬 소켓 권한 오류를 피해 정상 권한에서 통과했다. Python 컴파일·기존 3개 JS 구문·확장 출력 스키마 검사도 통과했다. [Notion 20절](https://app.notion.com/p/40fd527ed71981609df7d9fda8e0142e)에 02006/02003/02004 필드 대응표와 조건부 출력 기준을 저장했다. 다음은 자료가 준비된 구성품의 독립 AAS와 명판·기술 데이터·인계 문서 인스턴스를 작성하고 외부 뷰어에서 확인하는 일이다.

2026-11-09: PLC 공식 표준 템플릿 조사를 [Notion PLC AASX 템플릿 19절](https://app.notion.com/p/40fd527ed71981609df7d9fda8e0142e)에 정리했다. Git 제외 폴더 `data/plc-idta-references-2026-11-09/`에 공개 원본 94개, 원본 URL·SHA-256 색인과 AASX 45개 구조 목록이 있다. Festo ZIP의 AASX 10개는 개별 사본도 제공한다. 외부 샘플 17개는 AAS 2.0 XML이며 Siemens는 공식 매뉴얼만 확보했다. 별도 샘플 배포 페이지는 HTTP 403이었다. ZIP CRC, 원본 SHA-256 대조, Environment 파싱으로 확인했으며 공식 템플릿 적합성은 후속이다. 다음은 가상 PLC 세트의 IDTA 02011 1.1.4 계층과 02006 3.0.3/02003 2.0.4/02004 2.0.4의 조건부 출력 대응표를 작성하는 일이다.

2026-11-09: 사용자 결정에 따라 프로젝트의 AAS/AASX 추천 및 설계에 공식 표준 우선 기준을 적용한다. `AGENTS.md`, `docs/DECISIONS.md`와 Notion PLC AASX 템플릿 18절에 기준을 기록했다. 구현 시 IDTA 02011 계층 출력의 버전·카디널리티·참조 규칙을 확인하고 기존 장착 기록에서 생성하는 경로를 검증한다.

2026-11-09: [Notion PLC AASX 템플릿](https://app.notion.com/p/40fd527ed71981609df7d9fda8e0142e) 18절에 PLC·주조라인·프레스 공통 최대 입력 템플릿 0.1을 작성하고 저장 내용을 재조회했다. 등록 필수·조건부 필수·선택, 유형별 예시, 작성용 빈 양식을 포함한다. 장착 기록에서 `HierarchicalStructures`를 생성하는 설계 초안이며, 다음 구현 단계에서는 공식 템플릿 버전과 출력 필드 대응을 확정하고 AASX 참조 및 Explorer 탐색을 검증한다.

2026-11-09: 단일 PLC 비교 예제 `04_Single_PLC_Internal_Components.aasx`를 `data/template02-examples/`에 생성했다. `tools/build_single_plc_example.py`로 재생성한다. PLC 세트 AAS 하나에 CPU·통신·I/O·전원 및 이전 통신 모듈을 CoManagedEntity로 기록하고 교체 전후 기록을 참조한다. 가상 앱 학습용 구조이며 AAS JSON 스키마, ZIP 무결성, 내부 참조 5개 검사 통과. 다음 확인은 Package Explorer에서 Components와 교체 이력 탐색이다.

## 전체 9개 AASX의 HTML 탐색 안내 (2026-11-06)

학습용 계층 설명 추가(2026-11-06): 사용자가 기존 `02_전체항목_예시포함_계층설명.html`의 형식을 요청했다. `tools/build_hierarchy_learning_guide.py`로 전체9개 AASX 자체에서 425개 요소를 추출하여 `data/template02-examples/03_전체9개AAS_계층설명_학습용.html` 생성. 자산 아래 서브모델·목록·필드를 중첩하고 실제 값/자료형·한국어 의미·전체 경로·정보 구분을 표시한다. 40개 요소 참조와9개 자산 목차의 내부 링크 검증,425개 계층 설명·고유 앵커·미수집 값 구분 확인. 모두 펼치기/접기와 참조 대상의 상위 트리 펼침을 제공한다. 기존 예제 HTML·AASX는 수정하지 않았다. 실제 브라우저 렌더링 검증은 미실시.

사용자가 전체9개 파일에서 관계를 어디서 확인하는지 예시 설명과 HTML 안내를 요청했다. `tools/build_aasx_explainer.py`가 실제 03_DataMapping_9_Assets.aasx의 aasx/data.json에서 9개 자산과13개 관계(장착5/물리2/제어1/매핑5)를 추출해 `data/template02-examples/PLC_AASX_Connection_Guide.html`을 생성한다. 관계 선택→원천/대상·실제 펼칠 경로·참조 keys·원본 JSON 표시, 9개 자산 선택, 전체 AASX 내장 다운로드 지원. HTML은 외부 요청 없는 단일 파일이며 내려받는 AASX 바이트와 SHA-256이 원본과 일치한다. 03번이01/02의 개념을 포함하므로 전체9개 하나로 살펴볼 수 있다.

예: Machine_A → AssetInterfacesMappingConfiguration → MappingConfigurations[0]의 Source는 CPU_A → AssetInterfacesDescription → PLCDataService → InteractionMetadata → Properties → ProductionCount, Sink는 Machine_A → OperationalData → ProductionCount → Value. 장착은 PLC_Set → AssemblyStructure → Mountings[2] → ComponentReference가 통신 모듈 AAS를 참조. 물리는 NetworkSwitch_A → AssetRelations → NetworkLinks[0] → ConnectedPorts의 first/second가 통신 모듈 ETH1/스위치 P1의 요소를 참조한다.

검증: Node VM의 최소 DOM 대역으로4개 관계 종류/13개 관계 버튼/9개 자산 버튼, Source/Sink 경로, 다운로드 바이트·해시를 확인. html-validation.json 기록. 내장 브라우저가 file: URL을 보안 정책으로 차단했으므로 실제 브라우저 렌더링/반응형 시각 검증은 미실시이며 다른 경로로 우회하지 않았다. HTML+AASX+검증 결과는 PLC_AASX_HTML_Guide.zip으로 묶었다. 기존 UI/엔진·AASX 내용 변경 없음.

## Notion 0.2 학습용 AASX 3종 (2026-11-05 / 최신 파일)

사용자가 최신 Notion ‘한눈에 보기’를 바탕으로 개별 AAS·관계·AID/AIMC·대상 자산 개념을 설명하는 파일들을 요청했다. `tools/build_template02_examples.py`는 이전 로컬 AASX를 읽지 않고 01 핵심4개 / 02 구성7개 / 03 데이터매핑9개 파일을 `data/template02-examples/`에 생성한다. 내부 참조 검증·OPC XML 생성 도우미만 기존 build_multi_asset_demo.py에서 재사용한다. 세트/CPU/통신/기계 + 랙/I/O/전원 + 스위치/수집 게이트웨이로 확장하며 단계 간 자산 ID 유지. 프로그램 정의/적용, 실물 사양/장착 관계, 포트 연결/제어/매핑, 미수집 Value/설명용 IllustrativeValue를 분리했다. CPU AID → 기계/CPU/I/O/전원/PLC 세트 AIMC 5개 → 각 OperationalData.Value 참조다. 일반 I/O·전원에 가짜 독립 AID를 만들지 않았다.

AID/AIMC는 앱 소유 semanticId의 교육용 프로필이며 공식 IDTA AID/AIMC 인스턴스로 표시하지 않는다. 01은4 AAS/7 SM/14 ModelReference, 02는7/17/37, 03은9/34/74. 고정 IDTA AAS 3.2 JSON 스키마(blob 4aaed6e9e2f00a21e6e50390fc19335250b6f7c2), ZIP/XML/OPC 대상·첨부/문서 해시, 단계 간 자산 ID, 일반 I/O·전원 AID 부재, 실제 관측 Value 부재 검사가 통과했다. 깨진 원천과 틀린 참조 요소 타입을 거부하는 음성 대조도 통과. data/template02-examples/validation.json 기록. 공식 서브모델 적합성·외부 뷰어·실기기 시험은 미실시. 기존 UI/엔진 수정 없음. 생성기 재실행은 AASX/JSON만 재생성하며 validation.json과 ZIP 묶음은 별도 검증/패키징한 산출물이다.

3개 AASX 및 검증 결과를 PLC_Template02_Learning_Set.zip으로 묶어 기존 Notion ‘한눈에 보기’ 페이지(40fd527ed71981f79148dfc7d5b8e35b)에 첨부했다. 각 AASX의 PLC.AssetDocumentation에도 단계별 탐색 안내 TXT가 있다. 이전 다중 AAS 예제보다 이 파일들이 최신 Notion 분리 구조에 맞는다. 독립 서비스 있는 원격 I/O·추가 CPU·모듈 독립 진단 서비스는 이 9개 자산 예제에 포함하지 않은 확장 사례다.

## 다중 AAS 연결 검토 파일 (2026-11-05)

사용자 요청: 본인 템플릿을 바탕으로 PLC·통신장비 등의 AAS를 하나의 AASX에서 연결해 확인. `tools/build_multi_asset_demo.py`로 `data/multi-asset-demo/PLC_Connected_Assets.aasx` 및 동일 Environment JSON·탐색 안내를 생성했다. 출력과 입력 예제는 data 아래이며 Git 대상이 아니다. 생성기는 기존 로컬 `data/plc-template-examples/02*.aasx`가 필요하다.

6개 AAS(PLC 세트/독립 관리 통신 모듈/외부 스위치/게이트웨이/원격 I/O/제어 대상 설비), 22개 서브모델. PLC 내부 6개 구성품 중 통신 모듈은 IndependentAssetReference로 독립 AAS에 연결하고 상호 참조한다. 포트 간 장비 연결과 제어 관계는 앱 정의 SystemTopology에 분리했다. 공유 SystemTopology를 각 AAS에서 참조한다.

사용자가 AID/AIMC 필요성을 질문하여, 원본 예제의 AID 1.1·AIMC 2.0·TimeSeries 메타데이터 구조/semanticId를 재사용했다. 새 ID로 재발급하고 내부 참조를 재연결했다. 통신 모듈 AAS에 AID, 설비 AAS에 AIMC/TimeSeries를 배치해 6개 Source→Sink 매핑의 AAS 간 참조를 확인할 수 있다. 원본 측정 Segments 제외. 접속 주소는 문서용 192.0.2.32이며 주소·프로토콜은 가상 시나리오, 제품 지원 및 현장 활성화는 미확인이다. 일반 자산 등록에는 선택이나 데이터 연결 검토에는 필요한 정보다.

검증: 생성 후 ZIP 무결성·XML 파싱·OPC 대상·첨부 File 경로 확인, 69개 ModelReference의 실제 대상 및 요소 타입 해석 통과. 고정 IDTA AAS 3.2 JSON 스키마(blob 4aaed6e9e2f00a21e6e50390fc19335250b6f7c2) 구조 검사 통과. validation.json 기록. 최초 스키마 다운로드는 제한 환경 DNS 실패, 공개 스키마를 정상 다운로드한 후 검사했다. 공식 AID/AIMC 템플릿 카디널리티/의미 검증·Package Explorer 표시·실기기 검증은 미실시. 플랫폼 런타임/화면 변경 없음, /plc.html JSON 백업 복원용 형식이 아니다. 다음은 사용자가 외부 뷰어에서 관계/Source/Sink 탐색을 확인한 피드백에 따른다.


## PLC 자산 관리 프로토타입 (2026-11-05 / 최신)

최신 사용자 범위 조정: 완벽한 구현이나 플랫폼 사후관리 검증은 진행하지 않으며, 현재는 프로토타입의 입력·저장 경험만으로 충분하다. 추가 검증/운영 준비 작업을 멈추고 실제 화면 피드백에 따라 다음 작업을 정한다. 수행 완료된 검증 기록은 아래에 사실로만 보존한다. 최종 화면 검토에서 지적한 복원 트랜잭션·업로드 초점·탭 초점·1000개 이상 이력 복원 문제는 수정했고 재검토는 로컬 프로토타입 범위 ship으로 종료했다. 추가 디자인 문서화/후속 검증은 사용자 범위 조정으로 생략한다.

사용자 확인: 자산 관리 전체 흐름 우선, 통신은 선택 확장. /plc.html을 PLC 세트 자산 목록→상세 탭(기본 정보·구성품·프로그램·문서·변경 이력·내보내기)으로 재구축했다. 아래 이전 4단계 도우미 설명은 역사이며 현행 화면 설명이 아니다. 이전 브라우저 키 plc-authoring-v1은 삭제하거나 이전하지 않았으며 새 키 plc-assets-v1을 사용한다.

구현: 이름만 입력하는 초안, 안정된 세트/AAS/5개 서브모델 식별자, CPU 교체 시 기존 구성품 철거 보존과 새 구성품 ID, 소프트웨어 정의와 적용 기록 분리, 파일 첨부(자산별 합계512KB)/외부 자료 주소, 실제 발생일과 기록 시각을 나눈 이력, 전체 JSON 백업·검증 후 복원, 브라우저 저장 실패/다른 창 revision 충돌 안내. 서버 저장/다중 사용자 동기화는 없다. 통신 화면은 기존 도구로 이동하며 자산 기록을 실행 설정에 자동 연결하지 않는다.

내보내기: 브라우저에서 의존성 없이 OPC ZIP AASX를 생성한다. PLCAssetManagement / PLCComponentDetails / PLCSoftwareConfiguration / PLCAssetDocumentation / PLCChangeAndEvidence는 앱 프로필0.1이다. 문서 포함/변경 이력 포함을 선택하고 JSON 구조를 미리 볼 수 있다. 공식 IDTA 서브모델 적합성을 주장하지 않는다. 외부 링크 자동 요청·장치 접속·수집 시작 없음. 전체 편집 복원은 JSON 백업만 지원하며 AASX 재가져오기/왕복 편집은 후속이다.

검증: 기존41개 회귀 + 새 브라우저 exporter 검사(Python 독립 ZIP/XML 파서·문서 바이트/관계 참조, Node 식별자 안정성·중복ID·첨부 거부). 실제 Chrome에서 가상 예제 생성→새로고침 복원→CPU 교체→문서 기록 편집→AASX 다운로드 확인. 다운로드 파일의5개 서브모델/3개 구성품, ZIP 무결성과 고정 공식 IDTA3.2 JSON 스키마 구조 통과. 기존 export 스키마 검사도 통과. 모바일 좁은 폭에서 문서 가로 넘침 없음. Impeccable detector의 단일 경고는 radius0인 선택 탭 하단선에 대한 오탐으로 별도 검토한다.

실행: python server.py --port 8881 --no-browser 로 localhost:8881에서 제공 중(수집 미시작). 정상 재실행은 start.bat 또는 python server.py 후 /plc.html. 브라우저 저장은 주소/포트에 종속되므로 주소 변경 전 전체 백업이 필요하다.

한계/다음 작업: 공식 템플릿 매핑·외부 AAS 도구 교환·AASX 가져오기, 구조화된 자산 관계/독립 근거 레코드/역할별 세부 조사 상태, 구성품 유효기간/내장 기능, 사용자 권한/중앙 저장은 후속이다. 현재 기본 프로필로 제한하며 전체 Notion 설계안이 모두 구현된 것으로 설명하지 않는다. 구성품 기록/변경 이력은 편집 가능한 현장 기록이며 변조 방지 감사 로그가 아니다.

## PLC AASX 작성 도우미 (2026-11-05)

목적: 초보자가 PLC 기본 정보→통신→태그→검토 4단계로 앱 프로필 AASX를 작성하도록 /plc.html 전용 페이지를 추가했다. web/plc.js·plc.css는 buildless이며 기존 API assess/export를 재사용한다. 첫 화면 상단에 진입 링크를 추가했다. 기존 엔진·API·설비 초안은 변경하지 않는다.

기능: 필드별 도움말, CPU/통신 조건별 확인 제안, CSV/TSV 붙여넣기(인용부호 처리·열 수 오류), 태그 복제·제거, 브라우저 자동 저장, JSON 백업/복원, 가상 예제, 읽기 전용 입력 점검, JSON 미리보기·AASX 다운로드. 기술 사양으로 펌웨어/모듈/근거를 기록하고 전체 작성 초안을 PLC-authoring-draft.json 첨부로 보존한다. 미확인 태그는 실행 프로필에서 제외한다. 주소·자료형 등 수정 시 확인 해제, CPU/펌웨어/모듈/프로토콜 변경 시 모든 태그 확인 해제. 포트 또는 Modbus 국번 미확인이면 실행 프로토콜을 unknown으로 내보낸다.

검증: 기존 41개 회귀 통과(Windows 임시 폴더 권한 오류 후 정상 권한 재실행), Python compileall, studio/portfolio/main/plc JS 구문 검사. 별도 localhost:8879에서 기본 입력→CSV 태그 추가→새로고침 복원→미확인 태그 제외 AASX 다운로드→import 왕복 확인. 실행 태그 0개·연결 unknown, 첨부 초안에는 원래 태그 1개와 confirmed=false 보존 확인. 확인 태그의 주소 수정 시 확인 해제 후 재확인·assess 설정 생성 가능 표시 확인. CSV 인용부호 오류 표시와 화면 육안 검토 완료. 실제 장치 접속/수집 미실시.

한계: 공식 AID/AIMC 출력, 기종 호환 카탈로그, OPC UA 수집, 이벤트·사이클 엔진 적용은 미구현. 순수 브라우저 로컬 저장이며 사용자/서버 간 동기화 없음. JSON 백업 복원은 지원하지만 AASX의 작성 첨부를 이 화면으로 직접 복원하는 기능은 후속. 공정별 자산으로 저장하려면 기존 스튜디오에서 AASX 가져오기를 사용한다. 문서는 기존 앱 전용 프로필이며 전체 표준 적합성으로 표시하지 않는다. 검증용 8878/8879 서버는 종료했다. 8765에 기존 실행 서버가 없음을 확인한 뒤 python server.py --no-browser로 실제 로컬 앱을 실행했다(수집 미시작). /plc.html을 바로 사용할 수 있다.

## AASX 확장 작성 (2026-11-04)

사용자가 이전에 설명한 누락 항목을 모두 적용하도록 요청했다. 구현된 범위: `aas_extensions.py`에서 기술 사양(값/자료형/단위/의미 IRI/정의), 문서(PDF/PNG/JPEG/TXT/CSV/JSON, 합계 512KB), 공정·설비 관계, 개념 설명, 운영/제어 기능 설명, 컨설팅 기록, 프로젝트 문맥, 명판 확장 초안을 정규화하고 별도 앱 정의 서브모델로 내보낸다. 통신 설정·주소 영역·배율·보정도 Blob 밖에 개별 속성으로 노출한다. 설비 정보 단계에 입력 UI와 첨부 기능, 검토 단계에 내부 JSON 미리보기를 추가했다. 다운로드 때 현재 소속 프로젝트 정보를 포함한다.

외부 단일 JSON 모델 AASX는 모델/첨부를 보존하여 새 파일에 병합하는 경로를 추가했다. 파일은 압축을 디스크에 풀지 않고 보존 경로로 재패키징하며 File 참조를 갱신한다. 모델 700,000자, 첨부 512KB 제한을 초과하면 명시적 오류다. 모든 OPC 사용자 관계·서명·미지원 직렬화까지 보존하는 무손실 편집기는 아니다. 자체 프로필의 첨부와 실제 패키지 파일은 바이트 일치를 확인한다.

검증: 기존 회귀 + 확장 패키지/원본 문서/외부 모델 보존 검사, 고정 IDTA 3.2 JSON 스키마(확장 예제 포함), Python 컴파일·JS 구문 검사. 테스트용 localhost:8876과 `data/extension-preview/`에서 기술 사양 24→48 수정/저장/새로고침 복원, 내부 JSON 미리보기와 브라우저 오류/경고 없음을 확인했다. 개발 검증 의존성은 `data/dev-libs/`에만 설치했다(런타임 의존성 없음).

중요한 미완료: 공식 명판의 AddressInformation drop-in 및 전체 카디널리티·의미 검증, 공식 Asset Interfaces 템플릿, IEC 61360 DataSpecification, 실제 이벤트/사이클 작업 설정의 엔진 적용, 수집 이력/CSV 선택 내보내기, XML/다중 JSON·서명 패키지의 완전 보존. 명판은 `NameplateDraft` 앱 프로필로 출력하며 공식 적합성 완료로 표현하지 않는다. `operations`는 설명만 보관하며 PLC 쓰기/제어를 실행하지 않는다. 사용자 요청 전체가 완료된 것은 아니다. 다음 작업은 공식 명판 drop-in을 고정 버전으로 해석하고 필수 필드·타입·카디널리티를 검증한 뒤 실제 표준 명판 인스턴스로 출력하는 것이다.

## 현재 작업: 여러 공장·공정의 수주/연결 플랫폼 v0.5

진입 화면 보완(2026-11-02): 사용자가 start 재실행 후 AASX 부분이 보이지 않는다고 보고했다. 기존 `#/studio`는 설비 ID가 없으면 안내와 프로젝트 이동 링크만 보여주는 구조였다. 상단 메뉴에서 바로 공정별 설비 목록을 보여주고 기존 초안 열기/프로젝트 등록/설비 추가를 할 수 있는 AASX 라이브러리 화면으로 교체했다. 첫 화면에도 `AASX 작성·업로드` 버튼을 추가했다. 별도 테스트 서버에서 첫 화면 버튼→라이브러리→설비 작성·업로드 진입과 새로고침 복원, 브라우저 오류/경고 없음을 확인했다. studio/portfolio JS 구문 검사와 diff 검사를 통과했다.

사용자가 단일 공정 수집 화면을 여러 공장의 공정 수주, AASX 작성/업로드, 장비 구성 상담, 수집 연결을 관리하는 플랫폼으로 확장하도록 요청했다. 최신 범위는 `PLATFORM.md`와 `PRODUCT.md`를 따른다. 아래 2026-11-01 검증 기록은 이전 버전의 이력이다.

이번 변경:

- 첫 화면이 `web/portfolio.js` / `portfolio.css`의 공정 프로젝트 목록. 고객/공장/공정/담당자/목표일/요구 사항/진행 단계를 등록·수정하고 검색/필터/전환.
- 프로젝트 아래 설비 여러 개. `platform_service.py`가 `data/aas/portfolio.json`에 독립 초안을 저장. 기존 단일 초안을 최초 한 번 복사 이전하고 원본 유지.
- `#/studio?asset=<UUID>`와 `/api/platform/asset?id=<UUID>`로 대상 명시. 전역 활성 설비 없음. 설비·프로젝트별 revision 충돌 감지. 저장 실패 시 SPA 이동 차단.
- 설비별 AASX 가져오기 확정 시 원본을 `data/aas/sources/<SHA256>`에 보관. 외부 AAS는 선택 후 기본 식별자를 가져오고 직접 매핑. 원본 다운로드와 수정된 초안 내보내기를 구별.
- 저장된 초안과 revision으로 설정 계획/적용. 로컬 설비 ID 기반 이름으로 같은 템플릿의 공정 간 충돌 방지. 이전 초안은 기존 수집 설정 이름 유지.
- 공정별 장비 검토 목록에 기존 조건부 후보/채널 수 기준 최소 수량/확인 질문/제조사 근거 표시. 초안과 적용 설정 차이는 재검토로 표시. 공정별 수집 준비는 일치하는 작업만 선택.
- 기존 엔진과 장치/변수/작업/결과 화면 유지. Python 표준 라이브러리·buildless JS 유지.

검증: Windows Python 3.12에서 기존 28개 + 신규 9개 = 37개 회귀 검사 통과. 공장/설비 분리, 재시작 복원, 이전 초안 이전, 오래된 저장/설정 미리보기 차단, 원본 보존/HTTP 다운로드, 외부 AAS 선택, 중복/수집 중 적용 차단을 포함한다. Python 컴파일과 studio/portfolio/main JS 구문 검사 통과. Windows 샌드박스가 임시 폴더 교체/정리를 차단하여 정상 권한으로 재실행했고 통과했다. 이번 변경은 AAS Environment/OPC 출력 구조를 바꾸지 않았다.

브라우저 검증은 별도 포트 8876, `data/platform-preview/`의 가상 데이터로 진행했다. 프로젝트 두 개/설비 두 개를 등록하고 첫 설비 AASX 업로드→원본 보관→매핑 검토→설정 추가, 두 번째 설비 신호 종류/채널 입력→공정별 컨설팅 표시를 확인했다. 원본은 HTTP 회귀 테스트에서 바이트 단위 동일성을 확인했다. 잘못된 채널 입력 때 저장/화면 이동 차단→수정 후 이동, 새로고침 복원, 모바일 가로 넘침 없음, 브라우저 오류/경고 없음도 확인했다. 새 UI로 실제 장비 연결·수집은 실행하지 않았다.

실제 포트 8765에는 사용자의 기존 서버가 수집 중이어서 중지하거나 설정을 바꾸지 않았다. 실행 중인 서버는 Python 코드를 다시 읽지 않으므로 사용자가 수집을 종료한 뒤 서버를 재시작해야 새 API가 반영된다. 별도 테스트 서버는 검증 후 종료했다. 테스트 데이터는 Git에서 제외된다. 이번 변경은 로컬 작업이며 GitHub 커밋/푸시는 아직 수행하지 않았다.

한계/다음 작업: 로컬 단일 서버이며 고객별 계정·권한·감사/버전 이력·DB·현장 에이전트·원격 전송은 미구현. 장비 컨설팅은 기존 규칙의 집계이며 구매 호환/견적 확정이 아님. 초안/설정 준비도를 현장 검증으로 표시하지 않음. 우선 외부 AAS 도구/실설비 한 곳에서 검증 근거를 확보하고, `PLATFORM.md`의 현장 에이전트와 고객 격리 단계로 확장한다. 원본 blob 정리/보존 정책과 고객/공장 마스터는 후속 작업.

## 먼저 알아야 하는 목적

사용자는 기존 PLC 수집기를 ‘쉽게 AASX를 작성·업로드하고 DX 구축과 수집으로 연결하는 서비스’로 확장하고 싶다. 장비 구성이 부족하면 PLC 통신 모듈 또는 ADAM 등의 조건부 구성 제안을 원한다. 접근성·실수 방지·이어하기가 중요하다. 상세 방향은 `PRODUCT.md`, 이유는 `DECISIONS.md`에 있다.

## 저장소와 실행

- 원격: `https://github.com/tinppl/PLC_collector`
- 현재 개발 브랜치: `codex/aasx-dx-studio`
- 출발점: `f74342e` (main, 오류 판별 수정 적용 1)
- `python server.py` 또는 Windows `start.bat`. 첫 화면이 공정 프로젝트다. 설비를 선택하면 AASX 스튜디오로 이동하고 기존 수집 화면은 상단 메뉴로 이동한다.
- 기본 접속: `http://127.0.0.1:8765`; 점유 중이면 실행 로그의 포트를 사용한다.

## 구현된 것

- 설비/연결/신호/검토 4단계, 새 설비, 가상 FC-5000 예제, 자동 저장과 복원, 창 간 revision 충돌 감지.
- 식별자 유지, 자료형/주소/워드 순서/배율/보정/단위/선택적 의미 식별자.
- OPC AASX ZIP 생성과 관계 기반 JSON 가져오기. 앱 프로필이 있으면 수집 매핑 복원. 외부 AAS의 식별자 선택 후 직접 매핑 시작.
- 입력/수집 준비 검사, 누락 수정 이동, 증거 수준에 따른 하드웨어 검토 후보와 제조사 자료 링크.
- 수집 설정 미리보기와 명시적 추가. 기존 설정/작업 유지, 백업, 중복·설정 변경 충돌·수집 중 적용 차단.
- 크기/경로/중복 ZIP/외부 참조/NaN·Infinity/프로필 ID 불일치 검사. 업로드로 자동 네트워크 접속하지 않음.
- Python stdlib 회귀 검사, 독립된 공식 JSON 스키마 검사 도구, GitHub Actions 검사 정의.

## 코드 지도

| 경로 | 역할 |
|---|---|
| `platform_service.py` | 다중 공정/설비 저장·이전·원본 보관·준비 상태 집계 |
| `web/portfolio.js`, `web/portfolio.css` | 수주 프로젝트 목록/상세/장비 검토/공정별 수집 준비 |
| `tests/test_platform.py` | 다중 공정/설비 격리·이전·원본·명시적 설정 적용 검증 |
| `aas_service.py` | 프로젝트 계약, 준비 검사, 추천 규칙, AAS Environment/OPC 내보내기, 업로드 분석, 설정 생성, 로컬 초안 저장 |
| `server.py` | `/api/aas/project`, `assess`, `import`, `export`, `plan`, `apply`; 기존 엔진 통합 |
| `web/studio.js`, `web/studio.css` | 스튜디오 화면과 상태 흐름 |
| `tests/test_aas_service.py` | 왕복/불량 입력/설정 보존/충돌 등의 회귀 검사 |
| `tools/validate_aas_schema.py` | 고정 IDTA 3.2 JSON 스키마로 생성된 Environment 검사 |

## 이전 검증 기록 (2026-11-01 / v0.4)

Windows Python 3.12에서 회귀 28개 통과(HTTP 파일 왕복/요청 차단 및 잘못된 Unicode 검사 포함), Python 컴파일과 JavaScript 구문 검사 통과. 부분 입력/Modbus/XGT 예제의 생성 결과가 고정 IDTA 3.2 JSON 스키마의 구조 검사에 통과했다.

브라우저에서 예제 생성 → 자동 저장 → 새로고침 복원 → 검토 → 미리보기 → 설정 추가 → 기존 3장치 보존 확인 → AASX 다운로드 → 재업로드로 AAS 1개/서브모델 3개/수집 프로필 인식을 확인했다. 모바일 폭에서 문서 가로 넘침이 없었고, 데스크톱 화면의 브라우저 오류/경고 로그도 없었다.

생성된 AAS 수집 작업 1개를 가상 FC-5000(루프백)에서 500ms 주기/3초로 실행했다. 7행을 저장했고 전체 품질이 `OK`, 작업 오류는 없었다. 검증 종료 후 데모 장치와 수집은 중지했다. 샘플 초안/설정/CSV는 로컬 `data/`에만 남고 Git에 포함하지 않는다.

공식 스키마 직접 다운로드는 이 PC의 Python 인증서 체인 오류로 막혔다. GitHub 커넥터로 가져온 동일 원문의 Git blob digest를 확인하고 `--schema`로 검증했다. TLS 검증을 끄지 않았다. 다른 PC의 네트워크 제한이 있으면 같은 오프라인 경로를 사용한다.

첫 GitHub 실행에서 Windows/Linux × Python 3.9/3.12 회귀 4종은 모두 통과했다. 스키마 다운로드는 공유 실행 환경의 무인증 GitHub API 한도(403)에 걸려, 다운로드를 **고정 커밋 raw URL + Git blob digest 대조**로 변경했다. 따라서 API 토큰을 추가할 필요가 없다.

최종 코드 커밋 `c68268ed32ac669618a7eb91fa3082a02974fe60`은 [GitHub Checks 실행 41295880773](https://github.com/tinppl/PLC_collector/actions/runs/41295880773)에서 **5개 작업 모두 통과**했다: Windows/Linux × Python 3.9/3.12 회귀 4개와 독립 AAS 스키마 검사 1개. 이 결과를 기록한 마지막 커밋은 문서만 바꾸며 CI 재실행을 생략한다. 테스트 서버와 브라우저 탭은 종료했으므로 확인하려면 `start.bat` 또는 `python server.py`로 실행한다.

Windows 관리 샌드박스에서는 소켓과 `os.replace()`가 차단될 수 있다. 실제 권한 환경에서 파일 저장/백업 검사는 통과했으므로 이를 제품 저장 실패로 오인하지 않는다. 다른 환경에서도 재검증한다. CI 통과 여부는 GitHub의 실제 결과로 확인한다.

## 명확한 미완료 사항

1. 외부 AAS 도구(AASX Package Explorer / BaSyx 등)와의 교환 검증, XML 직렬화 가져오기, AAS 2.x 마이그레이션.
2. IDTA Digital Nameplate / Asset Interfaces 공식 템플릿과 의미/카디널리티 검증. 현재 앱 전용 서브모델을 공식 템플릿으로 부르지 않는다.
3. 실제 PLC·ADAM 연결 검증. 기존 README의 XGT 실기기 미검증 주의도 여전히 유효하다.
4. 프로젝트/다중 설비 라이브러리는 2026-11-02에 구현. 전체 버전 이력·복구는 미구현. 설정은 추가 전용이며 파일 교환으로 다른 PC에 설비 초안을 옮길 수 있다.
5. CPU/모듈/펌웨어 호환 카탈로그, 장비 견적/발주, 신뢰할 수 있는 주소 템플릿.
6. 다중 사용자·다중 고객 인증/권한/이력·파일 저장소·현장 에이전트 분리. 현재는 로컬 파일럿 서비스다.

## 다른 데스크톱에서 이어가는 절차

처음 받는 PC:

```text
git clone https://github.com/tinppl/PLC_collector.git
cd PLC_collector
git switch codex/aasx-dx-studio
python -m unittest discover -s tests -v
python server.py
```

이미 받은 PC는 먼저 `git status`로 로컬 변경을 확인한 뒤 `git fetch origin`, 해당 브랜치 전환, `git pull --ff-only`를 수행한다. 로컬 변경이 있으면 보관/커밋한 다음 동기화한다. 강제 초기화로 덮어쓰지 않는다.

Codex에서 **clone한 저장소 폴더 자체**를 프로젝트로 열고 다음 문장을 전달하면 된다:

> AGENTS.md와 docs/PRODUCT.md, docs/DECISIONS.md, docs/HANDOFF.md를 읽고 현재 Git 상태와 검증 결과를 확인해. 이 프로젝트의 의도를 유지하면서 다음 미완료 항목을 구현하고, 작업을 끝낼 때 인계 문서도 갱신해.

코드와 문서는 Git으로 이어간다. 대화 자동 동기화가 프로젝트 인계를 대신한다고 가정하지 않는다. 운영 초안·수집 설정·CSV는 `data/` 아래에 있고 Git에서 제외된다. 같은 초안을 다른 PC에서 쓰려면 AASX로 내보내고 그 PC에서 가져온다. 실제 고객 데이터는 별도의 승인된 비공개 보관 경로를 사용한다.

## 다음 작업 권장 순서

먼저 외부 AAS 도구와 교환 검증을 하여 파일 호환성 근거를 확보한다. 그다음 고정 버전 IDTA 명판 템플릿과 필드별 의미 검증을 추가한다. 실설비 1종을 선정해 통신·스케일·단위와 측정값을 현장에서 대조한 뒤 해당 장비용 검증된 매핑 템플릿을 만든다. 임의의 신규 기능을 늘리기보다 이 순서를 우선한다.


2026-11-05 내비게이션 보완: 자산 화면과 기존 통신·수집 화면에 공통 AASX Studio 상단 작업 공간 내비게이션(platform-nav.css)을 추가했다. 두 작업 공간 전환/자산 관리 복귀를 항상 제공한다. 기존 통신 화면 브랜드도 통일했다. 사용자 요청대로 사후관리·확대 검증은 진행하지 않았다.


2026-11-05 사용자 제공 AASX의 PLC를 현재 템플릿에 옮긴 비교 파일을 data/plc-template-examples/에 생성했다. 원본 기반 최소보충/전체항목 예시포함 2개 AASX, 계층별 한글 설명 HTML, 브라우저 템플릿 복원 JSON을 제공한다. 원본3개 서브모델 보존+앱5개, 각 모델 요소 description에 한글 설명/출처 수준을 기록한다. 원본과 실제 식별자·첨부는 data/에만 보관한다. 이는 일회성 학습 산출물이며 웹 서비스 가져오기 기능을 구현한 것은 아니다. 플랫폼 사후관리 검증은 확장하지 않았다.


2026-11-05 Package Explorer 열기 실패 신고: 일회성 예제 생성기와 web/plc.js의 관계 Type URI에 www가 포함되어 원본과 달랐다. http://admin-shell.io/aasx/relationships/ 로 맞추고 예제2개를 재생성했다. 관계 파일의 표기를 확인했다. GUI 확인은 Windows 조작이 다른 창/오래된 상태를 반환하여 완료하지 못했으므로 열기 성공을 확인했다고 설명하지 않는다. 같은 문제가 계속되면 Package Explorer의 실제 오류 메시지를 받아 후속 원인을 확인해야 한다.

2026-11-05 후속: 설치된 AasCore3.0/3.1 JSON reader에서 예제 JSON 파싱 성공, AdminShellNS.AdminShellPackageFileBasedEnv 실제 AASX 로더에서 두 파일 모두8개 서브모델 읽기 성공. data/plc-ready/에 영문 이름 복사본을 생성해 같은 로더로 재확인했다. GUI 열기 성공으로 과장하지 않는다. 라이브러리 단독 SaveAs Json은 호스트 초기화 차이로 PascalCase 출력 후 재읽기 실패해 최종 산출물에는 사용하지 않았고 검증된 원본 생성 패키지 복사본으로 덮어썼다. 채팅 파일 보기 클릭의 다운로드와 네이티브 File Open을 구분해 안내한다.

2026-11-05 최소 구조 학습 요청: data/plc-ready/PLC_Minimal_Raw.aasx 생성. 원본 PLC 이름/AAS ID/자산 ID 유지. 관리 서브모델 1개(ProfileVersion/AssetName/OperationalStatus/SurveyStatus)만 남기고 나머지 선택 서브모델·첨부·원본 통신/시계열 모두 제외. 앱의 기존 기본출력5개를 변경한 것은 아니며 이해용 축약 파일이다. 사용자 입력 필수인 이름과 시스템 기본 상태·식별자를 구분해 설명한다.

학습용 HTML 설명 보완(2026-11-06): 11종 서브모델, 전체34개 인스턴스의 설명을 목적/포함 정보/사용 시점/다른 정보와의 구분으로 확장. 특정 공정에 치우치지 않은 공통 설명과 실제 예제 필드를 구분했다. 앱 교육용 프로필은 공식 AID/AIMC를 완전 구현·검증한 파일이 아니라는 뜻임을 풀어 썼고 ID·SMC·SML·Property·ReferenceElement 용어 설명을 추가했다. 기존425개 요소 경로 유지 확인.

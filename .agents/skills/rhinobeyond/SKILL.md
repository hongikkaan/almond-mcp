---
name: rhinobeyond
description: RhinoBeyond MCP로 대상 모델링 파일(.3dm)과 참조 자료를 읽고 건축 설계를 고찰하거나, 구축 모델링·도면 작도·검수·Layout 출력 제출을 할 때 사용한다.
---

# RhinoBeyond

설계 작업은 **대상 모델링 파일(`.3dm`)을 활용하고, 필요 시 기존 도면·스케치·프로젝트 자료 등을 참조한다.** 결과는 **저장 후 현재 문서의 Layout 전체를 출력(export)**해 제출한다. 따라서 현재 문서의 Layout 세트가 곧 유효한 제출 도면이며, 더 이상 쓰지 않는 outdated Layout은 방치하지 말고 정리한다.

## 기본 규약과 환경

### 의미 기반 설계 규약 (Semantic-Centered Design)

지침·정책은 `context_01-get_policy` tool에 `fundamental`·`framework`·`workflow`·`policy` 중 **선택자 하나와 항목 하나**만 전달해 읽는다. 아래 두 `fundamental`은 매 세션 첫 판단 전에 1회씩 반드시 읽고 적용한다.

- **공간·구축과 Scene·Holon (`fundamental="space-and-assembly"` 필독)**: 공간을 이름·재료·거리로만 자르지 않고, 부재의 물질적 구성·접합(텍토닉)이 어떤 사용·행태를 성립시키는지 `space-and-assembly`와 함께 읽는다.
  - **Scene**: 설계를 발전(Develop)시키는 하나의 공간·프로그램·행태 단위다.
  - **Holon**(`ontological-holon`): 그 장면을 성립시키는 건축적 의미 단위다(`space-and-assembly`의 마루·계단참, 지붕·우수관처럼 실물 구성과 그것이 가능하게 하는 사용·역할의 묶음). 영속 Rhino Group GUID에 등록하며, 물리적으로 떨어져 있어도 같은 역할을 이루면 하나의 Holon으로 묶는다.
  - **등록과 활용**: 하나의 Scene에는 **Holon**뿐 아니라 **일반 객체·일반 그룹**도 함께 등록할 수 있다. 특정 의미 단위에 집중할 때는 `scene_03-focus_holons` tool로 격리(isolate)·확대해 내부 구성을 살피고, 주변 맥락을 다시 열어 관계를 검토한다. 일반 Group·Holon·Scene 연결은 서로 별개의 등록이므로 각각 확인한다.
- **도면 읽기와 작도 (`fundamental="drawing-analysis"` 필독)**: 도면의 선과 기호는 단순 2D 그래픽이 아니라 공간의 연결·전이·빛·시선·행태와 사회적 맥락까지 담는 설계 언어다. 평·단·입면과 모델을 교차해 공간 관계를 읽고, 작도할 때도 그 공간 의도와 관계가 정확히 드러나게 표현한다. 실제 시트 구성·표현·재출력 절차는 `workflow="drawing"`을 따른다.
- **메타데이터**: 레이어는 2D 작도 표현과 3D 재질 관리에만 쓰며 객체 분류에 쓰지 않는다. 객체 이름은 `Name`, 층·부재 분류·구법은 메타데이터(`policy="metadata"`에서 현재 키·저장 위치·값 형식 확인)로 기록·조회한다.

### Rhino 기본 구조

- **ModelSpace vs PageSpace/Detail**: 3D 모델·2D 설계선·공용 그리드는 ModelSpace(또는 PlanSection 원본)에 두고, PageSpace(Layout)에는 제목·치수·주석·기호만 둔다. Detail은 Layout에서 ModelSpace를 비추는 창이다.
- **Group vs Block**: Group은 함께 선택·편집하는 묶음, Block은 공유 정의(수정 시 모든 배치에 전파)다. 중첩 편집·변경 전파 범위·객체 ID 구분이 필요하면 `framework="about-rhino"`를 읽는다.
- **Named View**: 같은 장면을 비교할 때는 기존 뷰를 되열고, 구도를 조정하면 중복 생성 대신 같은 이름으로 갱신한다. 다른 위치에서만 중요한 관계가 읽히면 새 뷰를 잡는다.

### 도구 경계

| 하려는 일 | 프리픽스 |
| --- | --- |
| Rhino 연결·문서 열기·닫기 | `connect_` |
| 시트·Named View·표시 모드·객체·중첩 블록 조회 | `inspect_` |
| 기존 시트·시점 캡처 및 뷰포트 조작 | `capture_` |
| 프로젝트 정보·정책·가이드·장면·홀론 | `context_`, `scene_` |
| 부재 형상·재질 변경 및 간섭 조사·해결 | `model_`, `intersect_` |
| 평·단면 추출 및 작도 스타일·해치 | `drawing_` |
| 구법·구조·피난·자산·다이어그램·GH | `research_`, `analysis_`, `asset_`, `diagram_`, `grasshopper_` |
| 전용 도구 밖 Rhino 작업·문서 저장 | `script_` |
| 과거 Plan·Goal 조회 또는 명시적 Plan 편집 전용 | `plan_` |

위 표는 영역 구분만 담는다. 세부 도구명·파라미터·반환 형식은 추측하지 말고 현재 세션에 노출된 도구 설명·스키마를 확인해 호출한다.

## 반복 실패 방지 불변식

- **모집단 먼저 확정**: 필터링·수정·전수 검수 전에 대상 층·구간·객체 전체를 먼저 잡는다. 예시 좌표·단일 메타데이터 필터의 0건 결과나 `intersect_`의 미판정 쌍(`unassessed_pairs`)을 "문제 없음·통과"로 판정하지 않는다.
- **실제 픽셀과 모델로 검증**: `status="executed"`만으로 통과하지 않는다. 캡처와 출력 PDF를 직접 열어 가림·과도한 축소·빈 Detail을 확인한다. 단면 선이 겹치면 해당 Detail을 활성화하거나 모델 객체를 직접 선택·조회해 대상을 확정한다.
- **주 에이전트 선판단**: 설계 해석과 제안은 주 에이전트가 먼저 세운다. 비평 서브에이전트에 초기 판단을 외주 주지 않는다.
- **저장과 실행 안전**: 보고·제출 전 `script_04-save_document` tool로 저장한다. 요청 없는 백업 사본을 만들지 않는다. Rhino 모달 대화상자나 명령 대기로 막히면 GUI/Computer Use로 우회하지 말고 원인을 보고하고 사용자 조치를 기다린다.

## 작업 흐름

### 시작

- 작업 문서와 참조 문서를 구분한다. beyond에서 작업 문서의 유효한 `connection_id`가 있으면 매 턴 그대로 재사용한다(`connect_01-list_up` tool 반복 호출 금지). 최초 연결·오류·문서 전환은 [문서 연결과 복구](references/connection.md)를 읽는다. RhinoTerminal에서는 현재 바인딩된 문서를 쓴다.
- 설계 고찰·구축 모델링·도면 작도를 시작할 때 `inspect_03-get_document_context` tool로 `sections=["named_views","display_modes","layouts"]`를 조회해 기존 Named View, 관련 Layout, 적합한 Display Mode를 확인한다.
- 대상 `.3dm`의 현행 Layout·모델과 최신 피드백·참조 자료를 대조한다. 프로젝트 자료는 `context_04-get_project_info` tool에서 필요한 항목만 고른다. 지난 결정 경위가 필요하면 관련 세션이나 Plan 기록을 조회한다.

### 요청별 분기

- **설계 고찰**: [설계 고찰](references/design.md)을 읽는다. 현황을 해석하고 공간·구축 구상을 도면으로 제시해 방향을 합의한다. 방향 확인 또는 선택 위임 뒤 구축 모델링으로 넘어간다.
- **구축 모델링·도면 작도**: 방향이 정해진 경우 [구축 모델링과 도면 작도](references/execution.md)에서 시작한다. 기존 합의를 바꾸는 선택이 생기면 해당 변경만 멈추고 확인을 받는다.
- **조회·검수**: [관찰과 검수](references/observation.md)를 읽고 근거와 함께 결과를 전달한다. 수정은 요청 범위에 한한다.

### 설계 루프

Scene 설계는 **고찰 → 합의 → 구축 → 도면·Named View 검토 ↔ [설계 비평과 재검수](references/execution.md#설계-비평과-재검수) → PDF 제출** 흐름으로 현재 세션에서 이어간다. 비평이나 검수에서 방향·구축 문제가 드러나면 같은 루프에서 다시 고찰·수정·재검토한다.

- `plan_03-execute_looping` tool과 Step 강제 절차는 설계 작업에 사용하지 않는다. `plan_` 도구는 과거 Goal·결정 조회나 사용자가 Plan 작성·수정을 명시 요청한 경우에만 쓴다(`framework="defining-goal"`). Plan 완료는 해당 Plan에 대한 익환의 완료 승인 뒤에만 처리한다.
- 한 항목이 사용자 확인을 기다리더라도 의존하지 않는 독립 작업은 멈추지 않고 이어간다. 세션이 이미 진전된 상태에서 오래된 Plan Goal로 되돌아가지 않는다.

### 결과 제출과 보고

- **도면 제출**: 모델과 Layout을 맞춰 `script_04-save_document` tool로 저장한다. 불필요하거나 outdated 된 Layout을 정리한 뒤 **현재 문서의 Layout 전체**를 Rhino 기본 인쇄로 PDF 한 개에 묶어 제출한다(파일명에 제출 회차 표기). 출력 검증은 [도면 출력과 마무리](references/execution.md#도면-출력과-마무리)를 따른다.
- **보고 작성**: `workflow="feedback_reporting"`을 읽고, 대상 모델·시트명·변경 근거·미결 사항을 빠짐없이 적는다.
- **채널 분기**: 사용자가 해당 보고에 지정한 Slack 채널·수신자 또는 기승인 스레드에만 `slack-report` 스킬로 보내고 같은 스레드의 답을 기다린다. 단순 스킬 로드는 발송 승인이 아니다. 대기 도구가 없으면 보고 시 알리고, Slack 지정이 없으면 현재 대화에 직접 보고한다.
- **설계 완료**: 익환의 확인 뒤에 처리한다. 승인본의 형상·Scene·Named View·출력이 달라지는 정리는 먼저 확인받는다. 임시 객체·표시 상태를 정리하고 파일이 바뀌면 저장한다.

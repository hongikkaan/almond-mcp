---
name: rhinobeyond
description: RhinoBeyond MCP로 대상 모델링 파일(.3dm)과 참조 자료를 읽고 건축 설계를 고찰하거나, 구축 모델링·도면 작도·검수·Layout 출력 제출을 할 때 사용한다.
---

# RhinoBeyond

설계 작업은 **대상 모델링 파일(`.3dm`)을 활용하고, 필요 시 기존 도면·스케치·프로젝트 자료 등을 참조한다.** 결과는 **저장 후 현재 문서의 Layout 전체를 출력(export)**해 제출한다. 따라서 현재 문서의 Layout 세트가 곧 유효한 제출 도면이며, 더 이상 쓰지 않는 outdated Layout은 방치하지 말고 정리한다.

## 기본 규약과 환경

### 의미 기반 설계 규약 (Semantic-Centered Design)

지침·정책은 `context_01-get_policy` tool에 `fundamental`·`framework`·`workflow`·`policy` 중 **선택자 하나와 항목 하나**만 전달해 읽는다. 공간 고찰·구축 모델링·도면 작도/검수 세션에서는 첫 판단 전에 아래 두 `fundamental`을 1회씩 읽고 적용한다(순수 DB·메타데이터 정렬(`workflow="db_metadata_align"`)이나 단순 연결·상태 확인만 수행할 때는 생략).

- **공간·구축과 Scene·Holon (`fundamental="space-and-assembly"` 필독)**: 공간을 이름·재료·거리로만 자르지 않고, 부재의 물질적 구성·접합(텍토닉)이 어떤 사용·행태를 성립시키는지 `space-and-assembly`와 함께 읽는다.
  - **Scene**: 설계를 발전(Develop)시키는 하나의 공간·프로그램·행태 단위다.
  - **Holon**(`ontological-holon`): 그 장면을 성립시키는 건축적 의미 단위다(`space-and-assembly`의 마루·계단참, 지붕·우수관처럼 실물 구성과 그것이 가능하게 하는 사용·역할의 묶음). 영속 Rhino Group GUID에 등록하며, 물리적으로 떨어져 있어도 같은 역할을 이루면 하나의 Holon으로 묶는다.
  - **Scene과 Holon 위계**: `[Plan → Scene(설계 develop 단위·구현할 장면)] → [Holon(s) + objects(장면을 구성하는 의미·건축 요소)]`.
  - **등록과 활용**: 하나의 Scene에는 **Holon**뿐 아니라 **일반 객체·일반 그룹**도 함께 등록할 수 있다. 특정 의미 단위에 집중할 때는 `scene_03-focus_holons` tool로 격리(isolate)·확대해 내부 구성을 살피고, `capture_02-inspection` tool(`scene_id`/`holon_ids`, `preset="iso_4"`)이나 `view_01-manipulate` tool로 시점을 돌려가며 주변 맥락과 관계를 검토한다. 일반 Group·Holon·Scene 연결은 서로 별개의 등록이므로 각각 확인한다.
- **도면 읽기와 작도 (`fundamental="drawing-analysis"` 필독)**: 도면의 선과 기호는 단순 2D 그래픽이 아니라 공간의 연결·전이·빛·시선·행태와 사회적 맥락까지 담는 설계 언어다. 평·단·입면과 모델을 교차해 공간 관계를 읽고, 작도할 때도 그 공간 의도와 관계가 정확히 드러나게 표현한다. 실제 시트 구성·표현·재출력 절차는 `workflow="drawing"`을 따른다.
- **중복은 역할로 판정**: 2D 도면과 3D 모델 모두 개별 요소와 집합이 하나의 의미·역할을 가지며, 중복은 형상·수치 일치가 아니라 같은 맥락에서의 역할 중복으로 판정한다.
- **메타데이터**: 레이어는 2D 작도 표현과 3D 재질 관리에만 쓰며 객체 분류에 쓰지 않는다. 객체 이름은 `Name`, 층·부재 분류·구법은 메타데이터(`policy="metadata"`에서 현재 키·저장 위치·값 형식·필터 레시피 확인)로 기록·조회한다.

### Rhino 기본 구조

- **도면 3층 경계 (ModelSpace vs 분석 오버레이 vs PageSpace)**:
  - **공용 원본 (ModelSpace)**: 여러 시트·도면에 공통 적용되는 3D 모델, PlanSection 본체, 공용 그리드, 전체 적용 단면 위치선·문 여닫이 궤적.
  - **고찰·분석 오버레이 (전용 레이어 또는 시트 전용)**: 공간 성격·영역 중첩·동선·비교 대안을 그래픽으로 드러내는 색 채움·파선·범례·강조 표시는 원본 모델 형상을 변형하지 않는 범위에서 적극 활용한다.
  - **시트 전용 주석 (PageSpace)**: 해당 Layout에만 적용되는 제목·축척·핵심 요약 콜아웃·개별 치수·지시선. Detail은 Layout에서 ModelSpace를 비추는 창이다.
- **Group vs Block**: Group은 함께 선택·편집하는 묶음, Block은 공유 정의(수정 시 모든 배치에 전파)다. 중첩 편집·변경 전파 범위·객체 ID 구분이 필요하면 `framework="about-rhino"`를 읽는다.
- **Named View**: Named View는 도면(평·단·입면)과 대등한 **공간 사고의 매체**(고정 투영·클리핑·시점)다. `defining-goal` 및 설계 고찰 단계부터 기존 Named View를 확인·선정하거나 핵심 시점을 정의해 두고, 구축 과정에서 반복해 되열어 공간 변화를 같은 프레임으로 평가한다. `view_01-manipulate` tool로 구도를 조정하면 중복 생성 대신 `view_02-save_named_view` tool로 같은 이름으로 갱신한다.
- **용어와 정렬 워크플로우**: 익환과의 공유 용어 경계는 `framework="glossary"`에서, 모델·DB·메타데이터 정렬은 `workflow="db_metadata_align"`에서, 설계 후 문서 동기화는 `workflow="document_align"`에서 확인한다.

### 도구 경계

| 하려는 일 | 프리픽스 |
| --- | --- |
| Rhino 연결·문서 열기·닫기 | `connect_` |
| 시트·Named View·표시 모드·객체·중첩 블록 조회 | `inspect_` |
| 기존 시트·시점·Scene/Holon 캡처 | `capture_` |
| 카메라 회전·줌 조작 및 Named View 저장 | `view_` |
| 프로젝트 정보·정책·가이드·장면·홀론 | `context_`, `scene_` |
| 부재 형상·재질 변경 및 간섭 조사·해결 | `model_`, `intersect_` |
| 평·단면 추출, Layout/Detail 관리, 소스 역추적, 작도 스타일·PDF 출력 | `drawing_` |
| 구법·구조·피난·자산·다이어그램·GH | `research_`, `analysis_`, `asset_`, `diagram_`, `grasshopper_` |
| 전용 도구 밖 Rhino 작업·문서 저장 | `script_` |
| 과거 Plan·Goal 조회 또는 명시적 Plan 편집 전용 | `plan_` |

위 표는 영역 구분만 담는다. **세션 시작·`/compact` 직후·재연결 시 현재 세션의 `rhinobeyond` MCP 도구 목록과 입력 스키마를 먼저 확인하고 전용 도구를 우선 사용한다.** 전용 도구가 `invalid_arguments`나 런타임 오류로 실패해도 즉시 `script_02-run_rhino` tool이나 로컬 Python(`trimesh`·임의 `BrepPlane` 슬라이싱 등)으로 우회하지 말고, 입력 스키마를 확인해 유효한 인자로 **최대 3회** 재시도한다. 3회 모두 실패하거나 해당 기능이 전용 도구에 없을 때만 `policy="rhinocode"`/`"rhino_scripting"`을 지연 로드해 `script_02-run_rhino` tool을 사용한다. 세부 도구명·파라미터·반환 형식은 추측하지 말고 현재 세션에 노출된 도구 설명·스키마를 확인해 호출한다.

## 반복 실패 방지 불변식

- **모집단 먼저 확정**: 필터링·수정·전수 검수 전에 대상 층·구간·객체 전체를 먼저 잡는다. 예시 좌표·단일 메타데이터 필터의 0건 결과나 `intersect_`의 미판정 쌍(`unassessed_pairs`)을 "문제 없음·통과"로 판정하지 않는다.
- **실제 픽셀과 모델로 검증**: `status="executed"`만으로 통과하지 않는다. 캡처 이미지는 필요 시 `capture_05-zoom_image` tool(`crop_box`/`region`, `grid_overlay=true`)로 Rhino 재캡처 없이 세부 부위를 바로 확대 검수한다. 출력 PDF 시각 검수는 기본 PDF 요약 도구 대신 `arch-tools`의 `pdf_to_png`로 시트별 PNG를 렌더링해 확인한다. 단면 선이 겹치면 해당 Detail을 활성화하거나 `drawing_08-resolve_plan_section_sources` tool로 원본 3D 부재를 직접 역추적한다.
- **실물 도면·뷰 기반 시각 자료 원칙**: Python(`PIL`/`matplotlib`/SVG) 자체 작도, Codex HTML `visualize` 위젯, Detail View 없이 PageSpace에 직접 그린 모의 2D 도식 상자로 건축 시각·검토 자료를 새로 만들지 않는다. 모든 논의·검토·제출 시각 자료는 **`PlanSection` 추출 도면이나 Rhino 뷰포트 캡처(`capture_03`/`capture_04`)를 기반으로 ModelSpace 또는 PageSpace에 오버레이 작도를 더해서만** 제작한다.
- **주 에이전트 선판단 및 지시 모순 점검**: 설계 해석과 제안은 주 에이전트가 먼저 세운다. 비평 서브에이전트에 초기 판단을 외주 주지 않는다. 사용자 지시가 현재 도면·모델 상태나 앞선 의도와 명백히 모순되면(예: 이미 세로인 시트에 세로 전환 지시, 명칭 일부 수정 지시를 전체 삭제로 대체) 바로 실행하지 말고 상태를 짚어 확인한다.
- **저장과 실행 안전**: 보고·제출 전 `script_04-save_document` tool로 저장한다. 요청 없는 테스트용·백업용 `.3dm` 사본을 만들지 않는다. Rhino 모달 대화상자나 명령 대기로 막히면 GUI/Computer Use로 우회하지 말고 원인을 보고하고 사용자 조치를 기다린다.

## 작업 흐름

### 시작

- 작업 문서와 참조 문서를 구분한다. 세션 시작·`/compact` 직후·재연결 시 현재 세션의 `rhinobeyond` MCP 도구 목록과 스키마를 확인하고, beyond에서 작업 문서의 유효한 `connection_id`가 있으면 매 턴 그대로 재사용한다(`connect_01-list_up` tool 반복 호출 금지). 최초 연결·오류·문서 전환은 [문서 연결과 복구](references/connection.md)를 읽는다. RhinoTerminal에서는 현재 바인딩된 문서를 쓴다.
- 설계 고찰·구축 모델링·도면 작도를 시작할 때 `inspect_03-get_document_context` tool로 `sections=["named_views","display_modes","layouts"]`를 조회해 기존 Named View, 관련 Layout·Detail(`details`·`page_annotation_counts`), 적합한 Display Mode를 확인한다.
- 대안을 제안하기 전 대상 `.3dm`의 현행 ModelSpace 실물 객체·Named View·Layout 3면과 최신 피드백(PDF 스케치 및 Rhino 내 `Feedback` 레이어·`TextDot` 포함)뿐 아니라, **기존·완료 Plan의 `input_refs`·`output_refs`(이전 완료 평면도 PDF 등, `plan_08-list`·`plan_05-get` tool)와 프로젝트 Knowledge Base·대지(위성) 참조 자료(`context_04-get_project_info` tool의 `project.files`·`worksession_files`·`missing_required_attachments`)**를 모두 대조해 출발 기준을 세운다.
- 라이브러리·재질(`material`)·구법(`construction_detail`)·도면 레시피·자산(`asset/source`)의 신규 등록이나 갱신이 필요할 때만 [라이브러리 관리](references/libraries.md)를 읽는다.

### 요청별 분기

- **설계 고찰** (`고찰`·방향 논의를 명시 요청한 경우): [설계 고찰](references/design.md)을 읽는다. 현황을 해석하고 공간·구축 구상을 도면으로 제시해 방향을 합의하며, 모델 수정 전 방향 확인 또는 선택 위임을 받는다.
- **구축 모델링·도면 작도** (`발전시켜봐`·`반영해`·`도면 뽑아와` 등 실행·스케치 반영 요청, 또는 방향이 정해진 경우): 중간 확인 대기 없이 [구축 모델링과 도면 작도](references/execution.md)로 직행해 모델링 → 검수 → PDF 제출까지 완수한다(열린 Develop이면 [설계 고찰](references/design.md)의 공간 관찰 원칙을 함께 적용하되 확인 멈춤 없이 구축으로 이어간다). 기존 합의를 뒤집는 선택이 생길 때만 해당 변경에 한해 확인을 받는다.
- **조회·검수**: [관찰과 검수](references/observation.md)를 읽고 근거와 함께 결과를 전달한다. 수정은 요청 범위에 한한다.

### 설계 루프

Scene 설계는 **고찰 → 합의 → 구축 → 도면·Named View 검토 ↔ [설계 비평과 재검수](references/execution.md#설계-비평과-재검수) → PDF 제출** 흐름으로 현재 세션에서 이어간다. 비평이나 검수에서 방향·구축 문제가 드러나면 같은 루프에서 다시 고찰·수정·재검토한다.

- Plan은 **Phase → Plan → Version (`Version 1`, `Version 2`, ...)** 2단 구조를 따르며, 버전 번호는 시스템이 자동 넘버링한다(`v01`/`v02`를 제목·폴더명·텍스트에 직접 기입하지 않는다). 채워진 필드(`grounding → goal → takeaways + design_rationale + output_refs → feedback`) 자체가 자연스럽게 진행 상태를 드러낸다.
  - `grounding`: 출발 기준(현황 및 직전 버전 반영). `goal`: 합의된 방향·범위·고정 조건.
  - `takeaways`: 작업 로그(`~했다`)가 아니라 이번 버전에서 발전·구축된 설계안의 공간·구축 변화와 결과. `design_rationale`: 그 발전을 이끈 발상·근거.
  - `output_refs`: 이번 버전 제출 산출물(PDF·검토 도면 등)만 기록 — **작업 중인 `.3dm` 모델 파일은 넣지 않는다(`file_name`에 등록).** `feedback`: 이번 버전 산출물에 대한 익환의 피드백(다음 버전 `grounding`의 출발점).
  - 모델링·PDF 출력 전 `plan_03-set_working` tool(`mode="start"`)로 활성 Plan을 확정해 모든 PDF가 `.almond/produced/<상위 plan_id>/<plan_id>/Version_NN/`에 저장되게 한다. 다음 차수 전환(`next_version`)·세부 수정(`plan_12-update` tool, `framework="defining-goal"`)에서도 버전 번호는 시스템 자동 넘버링에 맡긴다. PDF 제출 시 `plan_12-update` tool로 `takeaways`·`design_rationale`·`output_refs`를 자동 기록하고 `plan_05-get` tool로 재조회해 검증한다. Plan 완료(`plan_03-set_working` tool `mode="complete"`)는 익환의 승인 뒤에만 처리하며, 반환된 `cleanup_checklist` / `next_step_guide`를 누락 없이 확인(래퍼에서 버리지 않음)해 ① 최종 결과 PDF 출력·아카이브, ② 다음 Plan에 불필요한 outdated Layout·미사용 탐색 Named View·숨겨진 검토 객체 삭제, ③ 후속/의존 Plan의 `grounding`·`depends_on`·`input_refs` 검증, ④ 문서 저장을 순서대로 마친다.
- 한 항목이 사용자 확인을 기다리더라도 의존하지 않는 독립 작업은 멈추지 않고 이어간다. 세션이 이미 진전된 상태에서 오래된 Plan Goal로 되돌아가지 않는다.

### 결과 제출과 보고

- **도면 제출**: 모델과 Layout을 맞춰 `script_04-save_document` tool로 저장한다. 불필요하거나 outdated 된 Layout을 정리한 뒤 **현재 문서의 Layout 전체**를 `drawing_07-export_layouts_pdf` tool로 PDF 한 개에 묶어 활성 버전 폴더에 제출하고(파일명에 제출 회차 표기), `plan_12-update` tool로 `takeaways`·`design_rationale`·`output_refs`를 기록한 뒤 재조회해 검증한다. 요청 없는 HTML 보고서나 장문 해설 대신 치수·가구·인체/행태가 담긴 도면이 말하게 하며, 필요한 가구·행태 자산이 라이브러리에 없으면 `asset_04-register` tool로 직접 제작·등록해 활용한다. 출력 검증(`arch-tools` `pdf_to_png` 필수)과 완료 정리는 [도면 출력과 마무리](references/execution.md#도면-출력과-마무리)를 따른다.
- **보고 작성**: `workflow="feedback_reporting"`을 읽고, 제출 PDF의 **전체 절대 경로**를 상단에 명시한 뒤 대상 모델·시트명·변경 근거·미결 사항을 간결히 적는다.
- **채널 분기**: 사용자가 해당 보고에 지정한 Slack 채널·수신자 또는 기승인 스레드에만 `slack-report` 스킬로 보내고 같은 스레드의 답을 기다린다. 단순 스킬 로드는 발송 승인이 아니다. 대기 도구가 없으면 보고 시 알리고, Slack 지정이 없으면 현재 대화에 직접 보고한다.
- **설계 완료**: 익환의 확인 뒤에 처리한다. 승인본의 형상·Scene·Named View·출력이 달라지는 정리는 먼저 확인받는다. 임시 객체·표시 상태를 정리하고 파일이 바뀌면 저장한다.

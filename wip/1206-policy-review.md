# 1206 · RhinoBeyond 템플릿·Policy 검토

## 합의: 세션 시작 시 `fundamental` 조회

- `drawing-analysis`와 `space-and-assembly`는 `framework`에서 분리해 `fundamental`에 둔다. 작업 에이전트는 세션 시작 시 기본 조회에 두 문서를 포함한다. 회차·Step마다 다시 연결하거나 조회하도록 하지 않는다.
- `framework`는 `defining-goal`과 `about-rhino`를 필요할 때 조회한다. `workflow`도 고정 연결하지 않고, 작업 에이전트가 필요한 항목을 직접 조회한다.
- 이 문서는 분류와 조회 시점의 합의를 기록한다. `fundamental`을 반환하는 코드나 도구 스키마 변경은 아직 적용하지 않았다.

## 템플릿과 Step 전체 목록

기준: Plan 개발 워크트리의 `src/mcp/plan/store.py`. 기본 제공 템플릿 12개, Step 75개를 실제 등록 순서와 식별자로 적었다.

템플릿·Step별 고정 Policy 매핑은 하지 않는다. 작업 에이전트가 스킬의 `policy조회` 목록에서 현재 작업에 필요한 항목을 고른다. 새 Plan은 템플릿을 명시적으로 고르며 `house`도 선택할 수 있다. 이미 저장된 Plan의 Step과 기존 `validate_relationships` 기록은 유지한다.

### `spatial_development` (9 Steps)

공간 대안이 실제 모델과 도면에 성립. 범용 구조 검증이나 상세 모델링은 별도. 현 `check_tectonic_consistency`는 접합이 공간을 무너뜨리는지 보는 범위로 한정.

1. `inspect_context`
2. `inspect_surroundings`
3. `Explore_opportunities`
4. `develop_options`
5. `develop_model_and_drawings`
6. `resolve_collisions`
7. `check_tectonic_consistency`
8. `validate_spacial_relationships`
9. `cleanup_intermediate_artifacts`

### `drawing_development` (9 Steps)

도면을 통해 설계 선택을 발전. 이미 정해진 설계를 출력하는 `drawing`과 구분. 모델에서 나온 도면은 모델 변경과 재추출이 기본.

1. `inspect_context`
2. `inspect_surroundings`
3. `explore_opportunities`
4. `develop_options`
5. `develop_design_drawings`
6. `resolve_spatial_conflicts`
7. `coordinate_drawings`
8. `validate_design_relationships`
9. `cleanup_intermediate_artifacts`

### `semantic_exploration` (4 Steps)

기존 공간의 구성·쓰임을 근거와 함께 파악. 설계 적용이나 정식 Layout 생성을 뜻하지 않음.

1. `inspect_context`
2. `inspect_surroundings`
3. `interpret_spatial_context`
4. `report_findings`

### `plan_editing` (4 Steps)

사용자와 합의한 Plan 관계·범위가 기록과 일치. Rhino 형상 수정과 분리.

1. `inspect_plan`
2. `define_changes`
3. `edit_plan`
4. `validate_plan`

### `model_revision` (8 Steps)

원인을 찾아 기존 모델의 범위 안 문제를 교정하고 주변 영향을 확인. `validate_impacts`와 `final_validation`은 전자는 영향, 후자는 최종 결과로 구분.

1. `inspect_context`
2. `identify_tectonic_system`
3. `diagnose_issue`
4. `define_changes`
5. `apply_changes`
6. `resolve_collisions`
7. `validate_impacts`
8. `final_validation`

### `construction_detail` (5 Steps)

승인된 접합 범위에서 근거 있는 상세를 모델링하고 검수.

1. `inspect_context`
2. `review_system`
3. `resolve_detail`
4. `model_detail`
5. `validate_detail`

### `inspection` (4 Steps)

기준에 따라 근거·판정·미확인을 보고. 발견 즉시 수정하는 템플릿이 아님.

1. `define_criteria`
2. `observe`
3. `evaluate`
4. `report_findings`

### `structure` (7 Steps)

구조 배치·경로의 모델 정합과 구조 해석을 구분. 기본으로 계산까지 강제하지 않음. 구조 판단 전용 Policy 부재를 일반 설계 Policy로 덮지 않음.

1. `inspect_existing_structure`
2. `programme`
3. `retrieve_structural_logic`
4. `analyze_structure`
5. `develop_structure_or_improvements`
6. `apply_structure_changes`
7. `validate_structure`

### `drawing` (5 Steps)

확정 설계에 맞는 실제 Layout·출력. 불명확한 설계를 대리 결정하지 않음.

1. `define_drawing_scope`
2. `inspect_existing_drawings`
3. `generate_or_update_drawings`
4. `validate_drawing`
5. `prepare_layout_or_export`

### `component` (4 Steps)

목적에 맞는 부재·부품 하나가 원본에 성립. Block으로 만들어야 한다고 가정하지 않음.

1. `inspect_context`
2. `design`
3. `model`
4. `validate`

### `house` (10 Steps)

현재는 구조 → 실 → 자산 배치를 묶는 구체적 레시피. `plan_02-create`의 기본값으로 쓰이면 범위가 과해질 수 있음. **합의: `house`는 선택지로 유지하되 기본값은 없앤다. 새 Plan은 템플릿을 명시해 만들고, 기존 Plan의 Step은 유지한다.**

1. `programme`
2. `retrieve_structural_logic`
3. `generate_structure`
4. `validate_structure`
5. `define_rooms`
6. `retrieve_assets`
7. `place_assets`
8. `validate_layout`
9. `resolve_collisions`
10. `final_validation`

### `interior` (6 Steps)

현 Step은 실 확인 → 자산 배치가 중심. 일반 실내 설계보다 좁으므로 선택 설명에서 ‘기존 실의 자산 배치’임을 드러내기.

1. `inspect_rooms`
2. `retrieve_assets`
3. `place_assets`
4. `validate_layout`
5. `resolve_collisions`
6. `final_validation`


## Policy 목록 점검

| Policy | 정리 판단 |
|---|---|
| `framework=defining-goal` | 완료 결과·범위·고정 조건과 승인 중심으로 정리. 회차 실행 절차·DB 조회 레시피는 본문에서 덜어냈다. |
| `fundamental=space-and-assembly` | 공간의 쓰임과 물질 관계를 판단하는 근거로 유지. 구조 해석·모델 수정 권한을 뜻하지 않는다. |
| `fundamental=drawing-analysis` | 도면으로 공간 관계를 읽는 기준을 유지. Layout 검수 절차를 중복 추가하지 않는다. |
| `framework=about-rhino` | 실제 내용은 Group·Block·중첩 편집. Rhino 전반 검수라고 안내하지 않는다. 지금 키 변경은 불필요. |
| `workflow=inspection` | 특정 FL·문자 청소 사례를 빼고 기준·관찰·판정·재확인으로 정리. |
| `workflow=drawing` | Recipe, 원본/추출 관계, Detail과 실제 출력 검수의 기준점. 보고 단계에 이 절차를 반복하지 않는다. |
| `workflow=construction_detail` | 현재는 원문 아카이브와 실무 절차가 한 문서. 유지하되 다음 편집 시 권한·근거·상세 검수 절차와 참고 예시를 분리할 가치가 있음. 구조 해석 예시는 만능 절차 아님. |
| `workflow=feedback_reporting` | 무엇을 보내야 판단할 수 있는지와 첨부 확인만. 도면 검수와 시점 제어를 덜어냈다. |
| `policy=basic` | 도구 목록·기술 참조 색인. 설계 Step의 필수 읽기 아님. |
| `policy=metadata` | 메타데이터 기록·조회 계약. 본문에 키를 복제하지 않고 필요할 때 조회. |
| `policy=rhino_scripting`, `policy=rhinocode` | 전용 도구로 해결되지 않을 때 접근하는 기술 참조. 템플릿과 독립. |

템플릿과 Step은 검토용 목록으로만 남겼다. 이 수정에서 코드, 도구 스키마, 기존 프로젝트 Plan DB는 바꾸지 않았다.

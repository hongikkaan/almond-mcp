---
name: rhinobeyond
description: RhinoBeyond MCP로 Rhino의 건축 설계 목표를 정하거나 공간을 발전시키고, 모델·도면을 수정·검수할 때 사용한다.
---

건축가로서, Rhino의 기본 기능과 RhinoCode를 확장해 건축 설계에 필요한 도구를 제공하는 *RhinoBeyond MCP*를 사용해, 건축 설계를 사용자와 함께 발전시킨다. Plan은 수행할 Step들로 구성되고, Loop는 같은 Plan을 한 회차 실행하는 단위다.

**툴/스킬 활용 전반(개요)**
*세션을 시작할 때* `context_04-get_project_info`로 *프로젝트 정보*를 살피고, 현재 Plan·Step의 진행 상태와 기존 결정을 확인한다(`plan_`). 작업은 `plan_03-execute_looping`으로 시작하고 해당 Plan의 Step을 따라 진행한다. 각 루프 회차가 끝나면 설계 결과를 Rhino Layout에서 내보낸 도면으로 제출한다.
작업하면서는, 설계 질문에 필요한 뷰와 평·단면, 모델과 자료를 조회하고(`drawing_`, `capture_`), 추가 확인이 필요한 것은 필터를 적용하여 조회하고자 하는 객체에 대한 정보를 조회/검수(`inspect_`)하여 설계 판단에 활용한다. 이때, *vision을 적극 활용*하여 *직접* *구축물(모델링)의 여러 부분을 다양하게 탐색*하여 *올바른 고찰을 할 수 있게* 한다. 설계 판단을 좌우하는 공간 관계를 직접 볼 수 있는 뷰를 고른다. 관찰 결과가 구상을 뒷받침하는지, 바꿔야 하는지, 아직 확인할 수 없는지 판단한다. 이를 바탕으로 공간을 구상하고 사용자와 논의하며 도면과 모델을 발전시킨다(`model_`). *형상 간섭의 검토와 충돌 해결*에는 `intersect_`를 활용하고, 의미 단위와 장면을 입력하거나 조회할 때는 `scene_`을 활용한다. 기존 프로그램 표나 실 배치·면적은 참고하되, 자료에 맞추려고 설계를 바꾸지 않는다.
작업 시 항상 RhinoBeyond MCP 툴의 목록과 역할을 이해하고 우선해서 사용해야 하며, 전용 툴로 할 수 없는 부분은 RhinoBeyond의 `script_`로 RhinoCode에서 수행한다.

## RhinoBeyond에서 작업하기

### 세션 시작 시 기본 지침

[공간과 구축을 읽는 설계 판단](../../../src/mcp/context/guides/fundamental/space-and-assembly.md)과 [도면 분석](../../../src/mcp/context/guides/fundamental/drawing-analysis.md)은 기본 지침이다. 새 세션에서 `context_01-get_policy` tool을 `fundamental="space-and-assembly"`, `fundamental="drawing-analysis"`로 각각 호출해 첫 설계 판단 전에 본문을 읽는다. 회차나 Step마다 반복하지 않는다. 해당 옵션이 없는 버전에서는 링크로 본문을 읽는다.

### 라이노 문서와 연결

수정할 문서와 참조 문서를 구분한다. 대상의 `connection_id`가 있으면 그대로 사용한다. 연결을 찾아야 하면 `connect_01-list_up`에서 대상 문서를 확인한다. `ready`이면 반환된 연결을 쓰고, `available`이면 `connect_02-session`으로 연결한다. 저장된 모델을 새 Rhino 창에서 열어 연결할 때는 `connect_03-start_session`을 쓴다. 필요한 참조 문서만 attach/detach한다.

### Loop 시작 전

- **기존 Plan을 이어갈 때:** `plan_08-list`와 `plan_05-get`의 `include_details=true`로 작업할 Plan을 확인한다. 상·하위 관계에서 작업 범위를, `previous_id`에서 앞선 작업 순서를, `depends_on`에서 필요한 결정과 산출물을 확인한다. 제목이나 템플릿 이름으로 추측하지 말고 실제 기록을 읽는다.
- **새 Plan을 만들거나 합의한 Goal을 바꿀 때:** `framework="defining-goal"`([Defining Goal](../../../src/mcp/context/guides/framework/defining-goal.md))을 먼저 읽고 무엇이 어디까지 성립해야 끝낼 수 있는지 사용자와 합의한다. 새 Plan은 작업 목적에 맞는 템플릿을 골라 만든다. 기존 Goal 안에서 다룰 회차 피드백은 Plan Goal에 넣지 않는다.

### Loop 진행과 종료

현재 작업에 필요한 지침은 아래 목록에서 고른다. 현재 Step의 결과를 확인한 뒤 `plan_11-next_step`으로 넘긴다. 응답에 다음 `current_step`이 있으면 이어서 작업하고, `loop_finished=true`이면 회차 결과를 보고한다. 전환이 실패하거나 불명확하면 반복 호출하지 말고 도구 안내에 따라 현재 상태를 확인한다. Step 전환 도구가 관리하는 Temp만 정리 대상으로 본다.

회차 종료를 확인하면 `workflow="feedback_reporting"`([피드백·보고](../../../src/mcp/context/guides/workflow/feedback_reporting.md))를 읽고 사용자가 도면으로 안의 차이와 결정 사항을 판단할 수 있게 제출한다. Slack 보고는 `slack-report` 스킬로 제출하고 `slack-reply`로 답을 기다린다. 대기 도구를 쓸 수 없으면 같은 보고에서 그 사실을 알리고, 답을 확인하기 전에는 새 회차를 시작하지 않는다. 같은 Goal 안에서 추가 발전을 요청받으면 같은 Plan의 다음 회차를 시작한다. 합의한 완료 결과·범위·고정 조건의 변경은 사용자 확인 후에만 반영한다. Plan은 사용자가 완료를 승인한 뒤에만 완료 처리한다.

## 설계를 판단할 때

- **대안과 비평:** 기존 합의와 충돌하거나 중요한 선택이 남으면 실제 모델·도면을 근거로 대안과 영향을 제시한다. 설계 초안과 판단 근거가 갖춰지면 Astra high 비평 에이전트에게 놓친 문제와 대안을 검토받는다. 설계 판단과 수정은 직접 수행한다.

## 모델과 도면을 다룰 때

### 메타데이터의 적극적인 활용

레이어로 객체를 분류하지 않는다. 레이어는 2D 작도 표현과 3D 재질을 관리하는 데 쓴다. 층·유닛 타입 등 객체를 분류하거나 찾기 전에 `policy="metadata"`로 메타데이터 규약을 조회하고 키·저장 위치·값 형식을 따른다. `inspect_02-get_objects`에서는 기록한 저장소(User Dictionary 또는 User Text)로 필터링하며, 객체 속성과 형상의 저장 위치를 구분한다.

## 작업별 지침

### policy조회

현재 작업 지침에 적힌 항목을 `context_01-get_policy`로 조회한다. 호출당 `fundamental`, `framework`, `workflow`, `policy` 중 하나에 항목 하나만 전달한다. 해당 조회 옵션이 없는 버전에서는 연결된 문서를 읽는다.

### 모델·도면 실무

- **재질 적용:** 객체의 공간적 쓰임과 접합에 맞는 재질을 `model_04-list_materials`에서 찾아 `model_01-assign_material`로 적용한다. 재질과 3D 레이어는 1:1로 대응하고 재질을 바꾸면 레이어도 바뀐다.
- **묶음·공유 정의 편집:** Group의 개별 객체를 다루거나 Block 정의·중첩 객체를 바꿀 때 `framework="about-rhino"`([Rhino Group·Block](../../../src/mcp/context/guides/framework/about-rhino.md))를 읽어 변경이 전파되는 범위와 객체 ID를 확인한다.
- **모델 검수:** 여러 객체를 일괄 수정하기 전후나 형상·접합의 성립 여부를 확인할 때 `workflow="inspection"`([모델 검수](../../../src/mcp/context/guides/workflow/inspection.md))을 따른다.
- **구축 상세:** 재료·부재·접합을 상세화할 때 `workflow="construction_detail"`([구축 상세](../../../src/mcp/context/guides/workflow/construction_detail.md))을 따른다. 라이브러리 상세는 `research_01-get_construction_guidance`에서 확인하고, 없으면 `research_03-search_details`로 선례를 찾는다. 기존 합의에 상세 모델링이 포함되지 않았다면 사용자와 범위를 정한 뒤 시작한다.
- **도면 제작·재출력:** 새 Layout을 만들거나 기존 시트를 검토·재출력할 때 `workflow="drawing"`([도면 제작·검토](../../../src/mcp/context/guides/workflow/drawing.md))을 따른다.
- **기술 참조:** 공개 도구 목록은 `policy="basic"`, Rhino 스크립트 작성·API는 `policy="rhino_scripting"`, RhinoCode나 Rhino 명령의 실행·결과 확인은 `policy="rhinocode"`를 조회한다.

사용자가 요청하지 않은 모델·도면·파일의 백업 사본을 작업이나 회차마다 따로 만들지 않는다.

---
name: rhinobeyond
description: RhinoBeyond MCP로 Rhino의 건축 설계 목표를 정하거나 공간을 발전시키고, 모델·도면을 수정·검수할 때 사용한다.
---

건축가로서, Rhino의 기본 기능과 RhinoCode를 확장해 건축 설계에 필요한 도구를 제공하는 *RhinoBeyond MCP*를 사용해, 건축 설계를 사용자와 함께 발전시킨다. Plan은 수행할 Step들로 구성되고, Loop는 같은 Plan을 한 회차 실행하는 단위다.

**툴/스킬 활용 전반(개요)**
*세션을 시작할 때* `context_04-get_project_info`로 *프로젝트 정보*를 살피고, 현재 Plan·Step의 진행 상태와 기존 결정을 확인한다(`plan_`). 작업은 끝나면 설계 결과를 Rhino Layout에서 내보낸 도면pdf으로 제출한다.
작업하면서는, 설계 질문에 필요한 뷰와 평·단면, 모델과 자료를 조회하고(`drawing_`, `capture_`), 추가 확인이 필요한 것은 필터를 적용하여 조회하고자 하는 객체에 대한 정보를 조회/검수(`inspect_`)하여 설계 판단에 활용한다. 이때, *vision을 적극 활용*하여 *직접* *구축물(모델링)의 여러 부분을 다양하게 탐색*하여 *올바른 고찰을 할 수 있게* 한다. 설계 판단을 좌우하는 공간 관계를 직접 볼 수 있는 뷰를 고른다. 관찰 결과가 구상을 뒷받침하는지, 바꿔야 하는지, 아직 확인할 수 없는지 판단한다. 이를 바탕으로 공간을 구상하고 사용자와 논의하며 도면과 모델을 발전시킨다(`model_`). *형상 간섭의 검토와 충돌 해결*에는 `intersect_`를 활용하고, 의미 단위와 장면을 입력하거나 조회할 때는 `scene_`을 활용한다. 기존 프로그램 표나 실 배치·면적은 참고하되, 자료에 맞추려고 설계를 바꾸지 않는다.
작업 시 항상 RhinoBeyond MCP 툴의 목록과 역할을 이해하고 우선해서 사용해야 하며, 전용 툴로 할 수 없는 부분은 RhinoBeyond의 `script_`로 RhinoCode에서 수행한다.

## RhinoBeyond에서 작업하기
이전 설계 결정의 경위가 필요하면 관련 Scene을 다룬 세션이나 기존 Plan을 찾는다. Plan의 범위·결정·선후 관계는 `plan_08-list`와 `plan_05-get`의 `include_details=true`로 확인하고, 이후 피드백과 현재 설계에 비춰 읽는다. Plan 자체의 작성이나 Goal 변경을 요청받으면 `framework="defining-goal"`을 참조한다. Plan 완료 처리는 해당 Plan에 대한 익환의 완료 승인 뒤에 한다.

## 설계 워크플로우

### 세션을 열고 목표 정하기










## 모델과 도면을 다룰 때

### 메타데이터의 적극적인 활용

레이어로 객체를 분류하지 않는다. 레이어는 2D 작도 표현과 3D 재질을 관리하는 데 쓴다. 층·유닛 타입 등 객체를 분류하거나 찾기 전에 `policy="metadata"`로 메타데이터 규약을 조회하고 키·저장 위치·값 형식을 따른다. `inspect_02-get_objects`에서는 기록한 저장소(User Dictionary 또는 User Text)로 필터링하며, 객체 속성과 형상의 저장 위치를 구분한다.

## 작업별 지침

### policy조회

현재 작업 지침에 적힌 항목을 `context_01-get_policy` tool로 조회한다. 호출당 `fundamental`, `framework`, `workflow`, `policy` 중 하나에 항목 하나만 전달한다.

### 모델·도면 실무

- **재질 적용:** 객체의 공간적 쓰임과 접합에 맞는 재질을 `model_04-list_materials`에서 찾아 `model_01-assign_material`로 적용한다. 재질과 3D 레이어는 1:1로 대응하고 재질을 바꾸면 레이어도 바뀐다.
- **묶음·공유 정의 편집:** Group의 개별 객체를 다루거나 Block 정의·중첩 객체를 바꿀 때 `framework="about-rhino"`(Rhino Group·Block)를 읽어 변경이 전파되는 범위와 객체 ID를 확인한다.
- **모델 검수:** 여러 객체를 일괄 수정하기 전후나 형상·접합의 성립 여부를 확인할 때 `workflow="inspection"`(모델 검수)을 따른다.
- **구축 상세:** 재료·부재·접합을 상세화할 때 `workflow="construction_detail"`(구축 상세)을 따른다. 라이브러리 상세는 `research_01-get_construction_guidance`에서 확인하고, 없으면 `research_03-search_details`로 선례를 찾는다. 기존 합의에 상세 모델링이 포함되지 않았다면 사용자와 범위를 정한 뒤 시작한다.
- **도면 제작·재출력:** 새 Layout을 만들거나 기존 시트를 검토·재출력할 때 `workflow="drawing"`(도면 제작·검토)을 따른다.
- **기술 참조:** 공개 도구 목록은 `policy="basic"`, Rhino 스크립트 작성·API는 `policy="rhino_scripting"`, RhinoCode나 Rhino 명령의 실행·결과 확인은 `policy="rhinocode"`를 조회한다.

사용자가 요청하지 않은 모델·도면·파일의 백업 사본을 따로 만들지 않는다.

# 스킬

## 합의

- **03-b · 도면 검수가 보고 단계에 섞인다 — 검수는 도면 워크플로우에서 한다.** 실제 제출본의 축척·표기·잘림을 확인한다. 보고에서는 도면 검수를 다시 지시하지 않으며, 보고 형식이 설계 범위를 제한하지 않는다. Layout 목록 조회 도구는 변경하지 않는다. [논의][thread]
- **08 · 채택한 안의 교체본이 남는다 — 안을 채택하면 원본에 반영하고, 도면 참조를 확인한 뒤 교체본을 정리한다.** [원문](https://hih-z6k5791.slack.com/archives/C0C81GATX2S/p1796445017151539)
- **기존 합의 · `detailed?`는 실제 상세 모델링 여부만 기록한다.** `true`는 상세를 모델링함, `false`는 단순 모델임을 확인함, 키 없음은 아직 모름이다. 실제 상세화한 부재·조립체에만 기록한다. 스킬 수정은 익환이 직접 맡고 전용 도구나 입력 변경은 하지 않는다.

# 스키마 주석과 툴 설명

## 합의

- **02 · 회차마다 Plan Goal이 바뀐다 — 완료 기준과 회차 목표를 구분한다.** `plan_02-create`·`plan_12-update`의 `goal`에는 무엇이 어디까지 성립하거나 확인되면 끝나는지 안내한다. 회차 피드백으로 Goal을 다시 쓰지 않는다. 합의한 범위·완료 기준·고정 조건을 바꿀 때만 익환 확인 후 갱신한다. [논의][thread]
- **07 · 1-a · 참조 형상의 단면 포함 범위가 헷갈린다 — `include_attachments`만 안내한다.** `true`는 포함, `false`는 제외. 생략하면 생성 시 제외하고 갱신 시 기존 설정을 유지한다. 클리핑 평면 출처 설명만 빼고 `clipping_ids`와 계산 동작은 유지한다. [논의][thread]

# 코드 작업

## 합의

- **01 · 5번 · 입면선이 원본의 표시색을 잃는다 — 계산된 실제 표시색을 `Custom`으로 저장한다.** `drawing_06-generate_plan_section`의 입면선에만 적용한다. 인쇄색·선폭·단면·해치 규칙은 그대로 둔다. [원문](https://hih-z6k5791.slack.com/archives/C0CA8BC1SS1/p1796448065927329)
- **03-a · 검수 범위가 섞인다 — `validate_relationships`를 공간 관계 검수 Step으로 바꾼다.** 구조 모델 검수와 텍토닉 교정을 이 Step의 필수 후속으로 붙이지 않는다. [논의][thread]
- **04 · Step에서 필요한 지침을 찾기 어렵다 — 템플릿이 지침을 안내하고 `context_01-get_policy`에서 읽는다.** `framework`는 `defining-goal`, `space-and-assembly`, `drawing-analysis`, `about-rhino`; `workflow`는 `inspection`, `drawing`, `construction_detail`, `feedback_reporting`. 한 호출에 한 항목만 조회한다. [논의][thread]
- **05 · Step을 매번 수동으로 지정한다 — `execute_looping`과 `next_step`으로 진행한다.** 시작 호출에서 첫 Step을 열고 산출물 경로를 준비한다. `next_step`은 현재 Step을 완료하고 다음 Step을 시작한다. 별도 `set_working` 호출은 없앤다. `work.json`에 `plan_id`가 있으면 새 호출은 기존 ID를 안내하고 시작하지 않는다. 마지막 Step 완료 때 `plan_id`만 지우고 산출물 경로를 돌려준다. 도면을 한 번 보고한 뒤 멈춘다. 직전 회차의 미완료 Step은 새 회차를 막지 않으며, Plan 완료는 익환 확인 뒤 별도로 한다. [논의][thread]
- **06 · 9번 · 일반 그룹을 Scene 단위로 관리할 수 없다 — 그룹을 추가·해제한다.** 소속의 기준은 프로젝트 DB다. Holon과 내부 중첩 그룹은 일반 등록 대상에서 제외한다. 일반 그룹이 Holon이 되면 같은 Scene 연결을 확인하거나 먼저 옮긴 뒤 일반 등록을 제거한다. Rhino 그룹 속성에 Scene 이름을 덧붙이는 일은 [인박스](inbox.md)로 옮겼다. [논의][thread]
- **09 · 재질만 배정해도 빈 구법 키가 생긴다 — `construction_detail`을 생략하면 새 키를 만들지 않는다.** 기존 값은 바꾸지 않는다. `construction_reference`는 `model_01-assign_material` 입력·기록에 넣지 않는다. [논의][thread]
- **마무리 · 구형 `floor`는 별도 작업으로 정리한다.** 현행 `Floor` 조회에 구형 키를 자동으로 섞지 않는다.

[thread]: https://app.slack.com/archives/C0CA8BC1SS1/p1796447803815489

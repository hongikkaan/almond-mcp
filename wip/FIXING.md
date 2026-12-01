# 중정 주택 · Almond Evolving 개선 검토안

[기존 합의](to-do.md#almond-evolving--plan-loop) · [보류 사항](inbox.md#중정-주택-실사용-검수--evolving)

**조사 범위:** 보드 `almond-mcp`의 종합 카드 `t_3d938d75`에서 저장 공간(첨부 #5), 성공 표기·후속 안내(#6), MCP 실행 오류(#7)를 대조했다. `9718d6d`의 고유 공개 도구 72개를 확인했다. 격리 stdio의 Beyond 72개·RhinoTerminal 67개는 실제 목록이고, 아래 중정 주택 로그의 시트는 과거 **A3**다. 현재 Rhino나 **A4**에서 72개를 다시 실행한 결과는 아니다. 아래 내용은 협의안이며 기존 투두를 덮어쓰지 않는다.

## 스킬 개선

### 24 · 안 보이는 객체의 위치와 화면 상태가 헷갈림 : 저장 위치와 숨김을 먼저 확인

**문제상황 1 : 배치한 객체가 모델 조회에 나오지 않음.** 가로막이 생성과 재질 지정은 성공했지만 `inspect_02-get_objects(scope="document", object_ids=[…])`가 모델 객체가 아닌 ID를 거절했다. 같은 ID `766111af-bcc4-467a-bcee-85bd752f72ca`의 실제 `Space`는 `PageSpace`였다. 새로 만들지 않고 모델로 옮긴 후 같은 ID가 조회됐다. [생성](../data/live-house-audit/loop2-calls.jsonl#L164) · [재질](../data/live-house-audit/loop2-calls.jsonl#L167) · [조회 실패](../data/live-house-audit/loop2-calls.jsonl#L168) · [소속 확인](../data/live-house-audit/loop2-calls.jsonl#L185) · [이동 후 조회](../data/live-house-audit/loop2-calls.jsonl#L196)

**문제상황 2 : 모델에는 있지만 현재 편집에 실패함.** 보만 격리한 상태에서 철물에 `model_03-edit_planar_faces`로 `face_index: 1`, `translation: [4,0,0]`을 보내자 `face_edit_batch_replace_failed`·`mutation_state: "not_started"`였다. 문서 조회는 같은 객체를 찾았고 철물을 다시 보이게 한 뒤 같은 편집이 적용됐다. 격리만이 실패 원인이었는지는 확인되지 않았다. [격리](../data/live-house-audit/tool-calls.jsonl#L156) · [실패·조회](../data/live-house-audit/tool-calls.jsonl#L205) · [표시 후 편집](../data/live-house-audit/tool-calls.jsonl#L251)

**제안:** 합의대로 Rhino 스크립팅에서는 **현재 화면과 객체가 저장될 공간을 따로 다룬다.** `Views.ActiveView`는 모델 뷰나 Layout을 가리킨다. Layout이면 `PageIsActive`로 종이 영역과 활성 Detail을 구분한다. `MainViewport`는 Layout 페이지이며, `ActiveViewport`는 그 안의 Detail일 수 있다. 화면 전환으로 객체의 소속을 지정하지 않는다. [활성 뷰 판별 예제](https://developer.rhino3d.com/en/samples/rhinocommon/determine-active-viewport/) · [객체 속성](https://developer.rhino3d.com/api/rhinocommon/type/rhino.docobjects.objectattributes/)

스크립트로 일반 모델 객체를 만들 때는 `Space=ModelSpace`, 특정 뷰에 제한하지 않으면 `ViewportId=Guid.Empty`를 명시한다. 시트 전용 객체는 `Space=PageSpace`, `ViewportId=대상 Layout.MainViewport.Id`를 지정한다(Detail ID가 아니다). 반환 ID의 실제 두 속성을 다시 읽는다. 빈 `ViewportId`는 특정 뷰로 제한하지 않는다는 뜻이지 눈에 보인다는 뜻이 아니다. 소속이 맞는데 안 보이면 격리·숨김·레이어와 Detail 표시를, 편집이 안 되면 잠금과 편집 상태도 확인한다. PlanSection 갱신은 모델에 둔 원본과 기존 A4의 출력 둘 다 확인한다. [RhinoCode 실행 지침](../src/mcp/features/modeling/rhino3d-scripts/INTEGRATION.md)과 [도면 작업 지침](../.agents/skills/rhinobeyond/mini_workflow/drawing.md)에 넣을 내용이다. 공개 Place의 실행 변경은 24-1번, 공개 조회·캡처 설명은 24-2번이다.

### 25 · 검토를 끝내도 설계는 미통과일 수 있음 : Step과 Plan의 완료 기준을 나눔

진입로 폭과 미확인 조건을 기록하고 그 Step을 마쳤지만, Plan 전체는 여전히 미완료(`pending`)였다. 별도 구조 검토에서는 서까래 처짐이 기준을 넘겼다. 이 경우 **이번 회차의 구조 검토는 끝났지만 구조 설계는 아직 통과하지 못했다.** [Step과 Plan 상태](../data/live-house-audit/loop2-calls.jsonl#L113) · [시험의 처짐 결과](../data/live-house-audit/LOOP2-AUDIT.md#L12)

**제안:** Step은 이번 회차에서 얻은 결과와 남은 일을 기록하고 닫는다. 구조 검토에 실패했으면 이유와 다음 회차에서 보강할 내용을 남긴다. Plan은 약속한 필수 기준을 모두 충족했을 때 완료한다. 도구가 없거나 모델이 아직 덜 만들어져 필수 검사를 못 했다면 통과가 아니라 미확인이다. 익환과 가구 배치나 특정 검사를 이번 범위에서 제외하기로 한 경우에는 그 결정을 기록하고, 나머지 필수 기준으로 완료 여부를 판단한다. 이 기준은 스킬에 적고, Plan 완료를 코드에서 강제하는 범위는 이번 안에 넣지 않는다. 다음 Step에 앞 기록을 전달하는 코드 변경은 25-1번이다.

## Tool description/schema 주석 개선

### 24-2 · 도구마다 ‘현재 화면’의 의미가 달라 잘못 조회함 : 실제로 뷰를 쓰는 곳만 설명

`inspect_02-get_objects(scope="document", object_ids=[…])`는 현재 탭과 관계없이 **최상위 모델 객체**만 찾고 PageSpace나 블록 정의 내부는 찾지 않는다. 화면 범위를 쓰는 조회는 활성 모델 뷰나 모델 Detail을 볼 수 있지만, `capture_03-current_view`는 현행 코드에서 Layout 탭 자체를 거절한다(활성 Detail도 포함). `capture_04-defined_view`는 대상 Layout을 직접 지정할 수 있다. `capture_05-manipulate_view`에는 이미 선택 입력 `expected_viewport_id`와 결과 `viewport_id`가 있다. [모델 조회 규칙](../src/mcp/rhino/OBSERVATION-SPEC.md#L66) · [현재 뷰 캡처](../src/mcp/features/context/native/ViewCaptureTools.cs#L50) · [공개 스키마](../tests/integration/tool_schemas.json)

**제안:** 합의대로 이 차이가 사용에 영향을 주는 도구의 설명에만 한 줄씩 보강한다. 현재 뷰는 지금 보고 있거나 조작할 화면이고, 실제 저장 공간은 객체가 속한 ModelSpace 또는 특정 Layout의 PageSpace다. 예를 들어 모델 조회에는 종이 객체가 나오지 않고, 시트 캡처는 Layout을 직접 지정한다고 각 도구에 적는다. 이 안건에서는 실행 동작·입력·응답 필드를 바꾸지 않는다. 화면과 객체 소속 확인 지침은 24번, 별도 Place 계약은 24-1번이다.

### 26 · 목록에 나온 이름만으로는 배치할 수 없음 : 상세 조회에서 배치로 넘길 값을 안내

**문제상황 1 : 등록 목록의 이름과 실제 배치에 필요한 값이 다름.** 일반 자산 목록은 `assets[].name`을, 상세는 `asset.asset_id`와 원본 준비 여부를 돌려준다. 다이어그램은 별도 라이브러리이고 `.pat` 해치는 배치 대신 가져오기 도구를 쓴다. [목록 응답](../data/live-house-audit/tool-calls.jsonl#L22) · [자산 흐름 격리 시험](../tests/integration/test_stdio_contract.py#L201) · [다이어그램](../src/mcp/features/diagrams/tools.py#L65) · [해치](../src/mcp/features/drawings/tools.py#L113)

**문제상황 2 : 반환 ID를 받아도 잘못된 조회로 연결하면 성공한 배치를 놓침.** 두 번째 수목의 `object_guid`를 모델 전용 조회에 넣자 거절됐다. 같은 ID를 문서에서 직접 읽어 보니 해당 A3 페이지에 있었다. 모델 조회의 실패는 배치 실패가 아니다. [같은 ID의 조회 거절](../data/live-house-audit/tool-calls.jsonl#L247) · [실제 소속](../data/live-house-audit/tool-calls.jsonl#L397)

**제안:** 후속 안내에는 실제 다음 도구, 넘길 값, 아직 정해야 할 조건을 적는다. 자산은 목록 이름 → `asset_01-get tool`의 `name` → 상세의 `asset_id`를 `asset_02-place tool`에 전달한다. 다이어그램은 목록의 `asset_id` → `diagram_01-get tool` → `diagram_03-place tool`이다. 원본이 없으면 배치를 안내하지 않고 등록 목록에서는 항목을 유지한다. 24-1의 목적지 계약이 적용되면 요청에서 알 수 있는 공간은 채우고, 모호하면 먼저 확인한다.

배치 확인이 필요하면 `asset_02-place`의 `rhino_guid` 또는 `diagram_03-place`의 `object_guid`를 사용한다. **최상위 ModelSpace가 확인된 경우** 같은 문서의 `inspect_02-get_objects tool`에 `scope: "document"`, `object_ids: [반환 ID]`를 넘긴다. **PageSpace이거나 소속이 미확인인 경우** 허용된 읽기 전용 RhinoCode의 `FindId`로 같은 ID의 `Space`·`ViewportId`를 확인한다. 이 조회가 불가능하면 미확인으로 남긴다. 재배치나 객체 이동을 안내하지 않는다.

다른 응답도 같은 기준을 쓴다. 재질을 적용한 최상위 모델 객체를 확인할 때만 `applied_guids`를 `inspect_02-get_objects tool`의 `object_ids`에 넘긴다. 이것은 속성값으로 검색하는 20번과 다르다. `plan_03-execute_looping`의 `plan_id`, `loop_no`, 비어 있지 않은 `next_step_id`는 `plan_10-set_working tool`의 `plan_id`, `loop_no`, `step_id`로 넘긴다. 스크립트가 대기 중이면 같은 `request_id`로 `script_03-get_execution tool`을 조회한다. Beyond에서는 같은 문서의 연결을 사용한다. 동기화는 등록을 바꿀 수 있으므로 실제 Rhino 그룹부터 확인한다. 폴더가 없으면 이름 변경을 반복하지 않는다. [Step 인계](../data/live-house-audit/loop2-calls.jsonl#L84) · [그룹 불일치](../data/live-house-audit/loop2-calls.jsonl#L1726) · [폴더 없음](../data/live-house-audit/tool-calls.jsonl#L597)

호출할 다음 작업이나 새 정보가 없으면 `next_step_guide`를 되풀이하지 않는다. 동일한 안내를 별도 사람용 문장으로도 출력하지 않는다. 기존 `message`의 고유한 오류 이유와 구조화된 안내 형식은 보존한다. 원본 누락을 오류로 알려 주는 동작은 26-1번이다.

## 코드 개발

### 19 · 직전 Step을 끝내지 않아도 뒤 Step이 열림 : 기존 직전 Step 완료 규칙을 유지

현재 `plan_10-set_working`은 요청한 Step이 그 Plan에 있는지 확인하지만, 직전 Step이 완료됐는지는 확인하지 않는다. 같은 회차에서 1번이 미완료여도 다른 조건이 맞으면 2번을 선택할 수 있는 코드다. 실제 Rhino에서 다시 실행하지는 않았다. [선택 코드](../src/mcp/runtime/workspace.py#L121)

**제안:** [기존 투두](to-do.md#almond-evolving--plan-loop)를 그대로 유지한다. 같은 Plan·같은 최신 Loop에서 직전 Step이 완료되기 전에는 다음 Step을 선택·시작·완료하지 못한다. 첫 Step과 읽기·이력 조회는 기존 합의대로 둔다. 앞의 모든 Step을 검사하는 방식으로 확대하지 않는다.

### 20 · 시공 상세가 비어 있어도 검색에 나옴 : 항목 존재와 값이 채워진 경우를 구분

시공 상세가 달린 부재를 찾으니 64개가 나왔고, 그 안에는 값이 빈 부재 29개가 포함돼 있었다. 검색이 `construction_detail`이라는 **항목이 있는지**만 확인했기 때문이다. [항목 존재 검색](../data/live-house-audit/tool-calls.jsonl#L136) · [빈 값 검색](../data/live-house-audit/tool-calls.jsonl#L137)

**제안:** 합의대로 `inspect_02-get_objects`의 기존 조회에 상태 필터 하나를 추가한다. 시공 상세의 공백 길이·조합을 `any_of`에 일일이 쓰지 않고 다음 세 상태를 구분한다.

- **항목 없음:** 키 자체가 없다.
- **빈값:** 키는 있고, 값이 빈 문자열이거나 공백·탭·줄바꿈으로만 이루어져 있다.
- **값 있음:** 공백이 아닌 문자가 하나라도 있다. `" 볼트 M16 "`도 값 있음이다.

조회할 때만 판정하고 저장된 값은 바꾸지 않는다. 기존 ‘항목 있음’은 빈값과 값 있음을 모두 포함하며, `any_of`는 앞뒤 공백까지 포함해 정확히 일치하는 값만 찾는 동작을 유지한다. 키 없음·`""`·공백/탭/줄바꿈 조합·`" 볼트 M16 "`을 대조하고, 기존 키·저장 위치와 재질 지정 규칙을 보존한다. [기존 합의](to-do.md#fixed-to-do-list) · [현재 키 목록](../src/mcp/metadata_library.json)

### 21 · 절삭은 됐는데 오류가 뜸 : 편집 반영 여부와 후속 검사 결과를 따로 반환

겹친 프레임과 유리를 절삭하자 도구가 오류를 반환했다. 하지만 `previous_result.edited: true`였고 형상도 바뀌었다. 실패한 것은 **절삭 후에 같은 두 객체의 겹침을 판정하는 검사**였다(`intersection_recheck_failed`). 현재 코드도 절삭이 확인되면 두 객체를 다시 찾아 자동으로 검사하지만, Rhino가 값을 돌려주지 못하면 사용자에게 별도 조회를 안내한다. [시험 응답](../data/live-house-audit/loop2-calls.jsonl#L422) · [자동 재검사](../src/mcp/features/components/native/IntersectionTools.cs#L248) · [미판정 처리](../src/mcp/features/components/intersection_workflow.py#L37)

**제안:** 절삭 직후, 도구가 절삭 결과의 실제 객체 GUID(`keep_id`, `trim_id`)로 같은 쌍을 다시 검사하고 그 결과를 반환한다. 블록 내부 대상은 해당 경로까지 맞춘다. 사용자에게 별도 조회를 안내하거나 같은 절삭을 다시 하지 않는다. [자동 재검사 코드](../src/mcp/features/components/native/IntersectionTools.cs#L248)

### 22 · Karamba가 실행되지 않아도 통과가 뜸 : 실제 계산 방법과 판정을 함께 표시

목재 보에 3.0 kN 하중을 지정해 Karamba로 검사해 달라고 했는데 결과 첫 줄이 `pass`였다. 실제로는 Karamba를 쓸 수 없어 간이 규칙(`rule_based`)으로 검사했고, 신뢰도도 낮다고 표시됐다. [실제 응답](../data/live-house-audit/tool-calls.jsonl#L693)

**제안:** 합의대로 실제 사용한 계산 방법을 결과에 표시한다. 요청과 다르면 `요청: Karamba / 실제: 간이 검사 / 간이 판정: 통과`처럼 구분한다. 계산 방식·대체 실행 조건·판정 기준과 하중 보호는 이번에 변경하지 않는다.

### 23 · 해치를 가져왔지만 단면에 나타나지 않음 : 패턴 등록과 해치 생성을 구분해 확인

철망 패턴 `wire-mesh`를 Rhino에 가져왔고 패턴 이름도 확인했다. 하지만 저장한 시험 모델에는 해치 객체가 하나도 없었다. 이 파일에는 위치나 스케일을 확인할 해치 ID 자체가 없으므로, 안 보인 이유를 스케일로 볼 수 없다. [패턴 가져오기](../data/live-house-audit/tool-calls.jsonl#L337) · [Rhino 패턴 재조회](../data/live-house-audit/tool-calls.jsonl#L339) · [시험 파일](../data/live-house-audit/house.3dm) · [당시 도면 검수](../data/live-house-audit/REVIEW.md#L32)

**제안:** 이번에는 별도 조치 없이 넘어간다. 패턴 등록과 해치 생성이 다른 결과라는 관찰만 남긴다.

### 24-1 · 같은 배치 입력이 서로 다른 공간에 들어감 : 목적지를 명시하고 실제 소속을 반환

**입력:** `diagram_03-place(asset_id="diagram-courtyard-tree-plan", x=33450, y=6200, z=0, scale=0.3)`를 서로 다른 두 연결에서 호출했다. **응답:** 둘 다 `status: "success"`와 `object_guid`를 줬지만 소속은 없었다. 같은 정의의 두 인스턴스를 따로 조회하니 `b80bf74f-1e98-4687-843a-ba8cd3ad9be1`은 `PageSpace`였고 `5d74155d-f681-40df-9624-c0ab778c2fa2`는 `ModelSpace`였다. 현재 공용 삽입 코드도 소속을 명시하지 않는다. 첫 배치보다 앞서 A3 종이를 활성화했지만, 호출 직전의 탭과 Detail 상태를 같이 기록하지 않았다. 나중 조회의 `Perspective`도 배치 순간의 화면이 아니다. 따라서 실제 두 소속은 확인됐지만 화면 상태가 각 배치 경로의 소속을 결정한다는 인과는 미확인이다. [A3 종이 활성화](../data/live-house-audit/tool-calls.jsonl#L188) · [첫 배치](../data/live-house-audit/tool-calls.jsonl#L197) · [PageSpace 확인](../data/live-house-audit/tool-calls.jsonl#L397) · [같은 좌표 재배치](../data/live-house-audit/tool-calls.jsonl#L400) · [ModelSpace 확인](../data/live-house-audit/tool-calls.jsonl#L404) · [실제 삽입 코드](../src/mcp/features/assets/native/FurnitureAssetManager.cs#L193) · [삽입 속성](../src/mcp/features/assets/native/FurnitureAssetManager.cs#L580)

**제안:** 합의대로 `asset_02-place`와 `diagram_03-place`에 `space`(`"ModelSpace"` 또는 `"PageSpace"`)를 매번 입력하고, `PageSpace`일 때만 `layout_id`(GUID 문자열)를 입력한다. 페이지는 `Layout.MainViewport.Id`로 지정한다(Detail ID나 현재 탭이 아니다). 목적지가 없거나 해당 페이지를 찾지 못하면 import, 블록 정의 갱신, 객체 생성 전에 거절한다. 성공 응답에는 기존 객체 ID와 함께 같은 ID의 객체에서 다시 읽은 `space`, `PageSpace`일 때만 그 객체가 실제 속한 `layout_id`를 돌려준다. 요청값을 그대로 복사하거나 현재 화면 정보를 반환하지 않는다.

3D 자산은 합의대로 ModelSpace 전용이다. Layout 지정 시 생성 전 거절하고, Layout에서는 Detail로 모델을 보여 준다. 2D 자산과 다이어그램은 둘 다 지원한다. 기존 3D 자산의 `floor` 규칙은 유지하고, 2D·다이어그램에 추가하지 않는다. [기존 Floor 합의](to-do.md#L30)

현행 공개 입력인 `asset_id`, 삽입점 `x/y/z`, 회전과 배율, 자산 도구의 `floor`와 출력의 `rhino_guid` / `object_guid`는 유지한다. 양쪽 선언·예제·호출부에 `space`와 `layout_id`의 조건을 같은 의미로 적용한다. 목적지를 안 보내는 기존 호출에 기본값을 채워 성공시키지 않는다. [공개 입출력 스키마](../tests/integration/tool_schemas.json) · [변경 검수 규칙](../AGENTS.md#L101)

검수는 같은 문서의 모델 탭, A4의 종이 영역, 그 시트의 활성 Detail을 대조하고, 페이지를 둘 이상 둬 잘못된 페이지에 놓이는 경우도 잡는다. 2D 자산·다이어그램의 첫 import/정의 재사용, 3D 모델 배치와 잘못된 Layout 거절을 나눈다. 배치 직전 화면과 배치 후 동일 ID의 `Space`·`ViewportId`를 기록한다. 잘못된 요청에는 인스턴스·정의·레이어·임시 import가 남지 않아야 한다. 기존 Detail·축척·시트 주석은 보존한다. PlanSection은 이미 생성물을 ModelSpace로 지정하므로 이번에 같은 변경을 중복 적용하지 않는다. [PlanSection 생성·검증](../src/mcp/features/modeling/PlanSection/PlanSection.py#L1375)

### 24-3 · 모델 좌표와 종이 좌표를 혼용할 수 있음 : 지정한 공간의 좌표와 단위를 사용

현행 Place의 `x/y/z: number`는 명시적 공간·단위 변환 없이 삽입 위치로 전달된다. 링크된 3D 자산의 형상 단위를 바꾸는 것과 **삽입점** 좌표는 다르다. 같은 숫자가 모델의 미터와 A4 종이의 밀리미터를 동시에 뜻할 수 없다. 과거 수목 비교는 서로 같은 수치를 사용했을 뿐, 모델↔종이 좌표 변환이나 종이에서의 `z`를 검증하지 않았다. [삽입 변환 코드](../src/mcp/features/assets/native/FurnitureAssetManager.cs#L193)

**제안:** 합의대로 ModelSpace는 기존 모델 좌표·단위를, Layout은 Rhino의 기존 PageSpace 기본 좌표계와 문서의 페이지 단위를 그대로 쓴다. 별도 좌표계, 좌표 모드 입력, Detail을 통한 자동 좌표 변환은 추가하지 않는다. A4 검수에서는 입력한 점이 지정한 페이지의 같은 좌표에 놓이는지만 확인한다.

### 25-1 · 다음 Step을 열어도 직전 기록을 못 봄 : 같은 회차의 두 메모를 응답에 포함

진입로 검토 Step을 닫으며 `takeaways`와 `design_rationale`을 저장했다. 다음 구조자료 검토 Step을 열자 Step ID와 회차, 산출물 경로는 받았지만 두 메모는 없었다. 기존 `plan_12-update` 입력 설명과 예시는 `takeaways`에 다음 작업에 넘길 결론과 확인 사항, `design_rationale`에 설계 결정의 이유를 쓰게 안내한다. 두 필드는 선택이며, `plan_05-get`에서 해당 Step을 상세 조회(`include_details: true`)하면 저장값을 읽을 수 있다. [다음 Step을 연 응답](../data/live-house-audit/loop2-calls.jsonl#L124) · [선택 응답 코드](../src/mcp/runtime/workspace.py#L149) · [입력 스키마](../src/mcp/features/planning/requests.py#L93) · [기존 작성 예시](../src/mcp/features/planning/README.md#L240) · [Step 상세 응답](../src/mcp/features/planning/output.py#L70)

**제안:** 합의대로 다음 Step을 열 때 `plan_10-set_working` 응답에 같은 Plan·같은 회차의 직전 Step에 기록된 결론(`takeaways`)과 판단 이유(`design_rationale`)를 그대로 넘긴다. 첫 Step이나 저장된 값이 없는 경우 만들어 넣지 않는다. `plan_12-update`의 작성 입력은 유지한다.

### 26-1 · 목록에 들어온 등록 항목이 실제로 배치되지 않음 : 해당 목록에 등록 항목을 추가하는 로직을 제거

낙엽수 `diagram-tree-deciduous-1`은 등록돼 있었지만 SVG 원본이 없었다. 두 클라이언트의 격리 stdio에서 `diagram_01-get(asset_id=…)`은 `file_available: false`를 포함해 정상 조회됐다. 반면 `diagram_03-place(asset_id=…)`는 생성 전에 멈추고 `isError: false`, 본문 `status: "error"`와 `message`를 반환했다(`error_code` 없음). 같은 도구에서 필수 `asset_id`를 빼면 `isError: true`, 본문 `status: "error"`, `error_code: "invalid_arguments"`가 왔다. 두 본문이 모두 스키마를 통과했다. `outputSchema`는 본문 형식을 검사할 뿐 바깥 `isError`를 설정하지 않는다. [과거 실제 응답](../data/live-house-audit/tool-calls.jsonl#L178) · [원본 확인 코드](../src/mcp/features/diagrams/tools.py#L76) · [응답 래퍼](../src/mcp/tool_declarations.py#L150) · [MCP `CallToolResult`](https://modelcontextprotocol.io/specification/2025-11-25/schema#calltoolresult)

**제안:** 등록 항목을 해당 다이어그램 목록에 추가하는 로직 자체를 제거한다. 목록 응답에 추가해 놓고 원본 유무로 걸러 내는 방식으로 대신하지 않는다. 직접 배치 경로에서 실제 원본 누락이 발생하면 생성 전에 중단하고 `isError: true`와 누락 이유를 반환한다. 이 검사는 목록 구성 변경과 분리한다. [현재 목록 조회](../src/mcp/features/diagrams/tools.py#L30) · [등록 항목 색인 입력](../src/mcp/startup.py#L76)

검수에서는 해당 등록 항목이 목록에 추가되는 경로가 제거됐는지와 직접 호출의 원본 누락 결과를 따로 확인한다. 정상 다이어그램의 실제 배치·ModelSpace의 `z` 비영점과 생략(`0`) 확인은 별도 라이브 검수이며, 기존 누락 사례로는 검증되지 않았다. [다이어그램 등록](../asset/diagram/DiagramAssetfiles/manifest.json#L115) · [등록/파일 분리](../src/mcp/features/assets/library_index.py#L62)

### 26-2 · 실행 실패와 작업 결과가 섞여 같은 수정을 다시 할 수 있음 : 오류 표시와 변경 증거를 분리

**문제상황 1 : 같은 실패라도 호출마다 오류가 다르게 표시됨.** 공백 스크립트는 양쪽 격리 stdio에서 `isError: false`, 본문 `status: "error"`, `error_code: "invalid_arguments"`였다. 과거 해치의 미등록 ID, Holon 구성원 불일치, 부분 상태의 스크립트도 바깥은 `false`인데 본문은 `error`였다. 반대로 Plan 폴더가 없으면 바깥은 `true`였지만 구조화 본문 없이 텍스트만 왔다. [해치](../data/live-house-audit/tool-calls.jsonl#L184) · [Holon](../data/live-house-audit/loop2-calls.jsonl#L1726) · [스크립트](../data/live-house-audit/loop2-calls.jsonl#L2835) · [Plan 폴더](../data/live-house-audit/tool-calls.jsonl#L597)

**문제상황 2 : 오류 표시만 보고 객체 변경 여부를 알 수 없음.** 절삭 후 재검사는 `isError: true`·`intersection_recheck_failed`였지만 `previous_result.edited: true`였다. 반대로 구조 계산은 `execution_status: "completed"`, `review_status: "fail"`이면서 `isError: false`였다. 정상 스크립트의 사용자 `result.status: "error"`도 격리 시험에서 바깥 `isError: false`, `status: "executed"`와 함께 그대로 보존됐다. [절삭 후 재검사](../data/live-house-audit/loop2-calls.jsonl#L422) · [계산 완료·기준 미달](../data/live-house-audit/loop2-calls.jsonl#L1357)

**제안:** 기존 오류 전수조사(`#7`, `t_df00e5cf`)의 도구별 경로를 실제 공개 응답과 대조한다. 호출의 실행 오류와 실제 변경 여부를 혼동하거나 변경 근거를 잃는 도구를 특정해 그 경로만 수정한다. 실패는 도구가 판정하는 곳에서 표시하고 필요한 실패 이유와 변경 근거를 따로 보존한다. 정상 계산의 기준 미달, 과거 실행 기록, 사용자 데이터의 임의 `status`는 현재 호출의 오류로 분류하지 않는다. 공용 래퍼 일괄 치환은 하지 않는다. [현재 투영](../src/mcp/tool_declarations.py#L150) · [Beyond 호스트 결과](../src/beyond/execution_invocation.py#L24) · [MCP 오류 경계](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#error-handling)

부분 반영·결과 불명에서는 받은 `request_id`와 변경 증거를 보존하고 같은 문서·객체를 먼저 확인한다. `isError`만으로 미반영·롤백·재시도를 판단하지 않는다. 절삭 후 판정은 21번, 공통 `mutation_state` 규약은 기존 카드 `t_443dfffc` 범위를 유지한다. 개발 검수에서는 정상 도메인 불합격, 업무 실패, 이전 요청 조회, 부분 반영 각 사례에서 플래그·본문·실제 변경 증거를 따로 비교한다.

### 27 · 같은 실행 완료가 `success`와 `executed`로 섞임 : 실제 완료 성공의 공개 표기만 맞춤

`plan_10-set_working`과 `diagram_03-place`에는 공개 `status: "success"` 경로가 남아 있지만, `asset_02-place`는 내부 삽입의 `success`를 공개 `executed`로 변환한다. 첫 주택 로그의 40개는 당시 `success`가 한 번 이상 관찰된 도구 수다. 이번에는 현재 공개 72개의 상태 경로를 모두 분류했지만 모든 상태 분기를 실행하지는 않았다. [Step 응답](../data/live-house-audit/loop2-calls.jsonl#L124) · [수목 응답](../data/live-house-audit/tool-calls.jsonl#L181) · [자산 stdio 대조](../tests/integration/test_stdio_contract.py#L225) · [리포 응답 규칙](../AGENTS.md#L99)

**제안:** 합의대로 작업이 실제로 끝났다는 뜻의 공개 `success`를 빠짐없이 `executed`로 맞춘다. 기존 성공 전수표(`#6`, `t_262d3f3b`)를 시작점으로 사용하되 변경판의 공개 목록과 모든 도구 행을 다시 대조한다. 각 공개 반환 경로를 변경 또는 제외 근거로 분류하고, 완료 경로가 `executed`인지 해당되는 양쪽 stdio에서 읽어 검수한다. Rhino 내부 `success`, 판정 `pass`·`fail`, 조회된 상태, 일부 적용·대기, `updated`/`no_change`는 치환하지 않는다. 기존 ID·증거·이미지와 응답 외형을 보존한다. 순수 조회의 공통 성공 표기 제거는 27-1번이다.

### 27-1 · 성공한 조회에도 수행 완료로 읽힐 표기가 붙음 : 공통 조회 상태만 제거

`diagram_01-get`은 조회 성공에 `status: "success"`를 붙이고 `context_04-get_project_info`에도 `executed` 경로가 있다. 반면 `plan_05-get`이나 `script_03-get_execution`에서 읽는 `status`는 조회 대상인 작업이나 실행 기록의 상태 자체다. [다이어그램 상세 코드](../src/mcp/features/diagrams/tools.py#L65) · [프로젝트 조회 stdio 검수](../tests/integration/test_bound_workspace.py#L93) · [실행 기록 조회](../src/mcp/runtime/mcp_server.py#L79)

**제안:** 이번 범위에서 제외하고 [인박스 27-1](inbox.md#27-1--순수-조회-성공-표기-정리)에 둔다.

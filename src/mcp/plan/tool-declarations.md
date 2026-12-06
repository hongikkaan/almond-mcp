## plan

### plan_02-create

Phase 또는 Plan을 만든다. Plan은 scope에 맞는 Step과 회차 0에서 시작한다.

```ts
type PlanningStatus = "pending" | "running" | "paused" | "completed" | "failed" | "blocked";
type PlanningStep = { step_id: string; name: string; step_type: string; status: PlanningStatus };

declare const tools: {
  mcp__rhino__plan_02_create(args: {
    connection_id: string;
    request: {
      target: "phase";
      // 공백만 있는 이름은 거부.
      name: string;
      // 같은 종류의 ID 형식만 검사. 대상 존재·순환·작업 순서는 확인하거나 강제하지 않음.
      depends_on?: string[] | null;
      description?: string;
      // Phase ID 형식만 검사. 참조 대상의 존재는 확인하지 않음.
      previous_id?: string | null;
      // 기본값 "pending"
      status?: PlanningStatus;
    } | {
      target: "plan";
      // 이 Plan에서 무엇이 어디까지 성립하거나 확인되면 끝낼 수 있는지 적는다. 회차 질문은 별도로 둔다.
      goal: string;
      // 공백만 있는 제목은 거부.
      title: string;
      // 하위 Plan의 존재를 검사하거나 상대 Plan을 자동 수정하지 않음.
      child_plan?: string[] | null;
      // 결과나 결정에 의존하는 관련 Plan. 같은 종류의 ID 형식만 검사. 대상 존재·순환·작업 순서는 확인하거나 강제하지 않음.
      depends_on?: string[] | null;
      // context_04-get_project_info tool의 `project.files`에 등록된 파일명 배열. 입력 순서를 유지하며 생략하면 연결 없이 시작.
      file_name?: string[];
      holon_ids?: string[] | null;
      // 상위 Plan의 존재를 검사하거나 상대 Plan을 자동 수정하지 않음.
      parent_plan?: string[] | null;
      phase_id?: string;
      // 작업 순서상 직전 Plan. Plan ID 형식만 검사. 참조 대상의 존재는 확인하지 않음.
      previous_id?: string | null;
      scene_ids?: string[] | null;
      // Step 템플릿. 기본 제공 키는 `spatial_development`, `drawing_development`, `semantic_exploration`, `plan_editing`, `model_revision`, `inspection`, `structure`, `construction_detail`, `drawing`, `component`, `house`, `interior`. 등록된 사용자 템플릿도 사용 가능. · 기본값 "house"
      scope?: string;
    };
  }): Promise<JsonResult<{
    error_code?: string;
    message?: string;
    phase?: {
      phase_id?: string;
    };
    plan?: {
      loop_no?: Integer;
      plan_id?: string;
      // 수정 시 `loop_no`와 함께 `expected_revision`으로 사용 가능.
      revision?: Integer;
    };
    status?: string;
  }>>;
};
```

### plan_03-execute_looping

새 회차의 첫 Step 또는 `resume=true`인 최신 회차의 첫 미완료 Step을 시작하고 산출물 경로를 반환한다. 연결에 활성 Plan이 있으면 해당 `plan_id`를 안내하고 변경하지 않는다. 직전 회차의 미완료 기록은 새 회차를 막지 않는다. 필요한 지침은 context_01-get_policy tool에서 고른다.

저장된 시작 선택이 현재 회차·판본 또는 실행 Step과 맞지 않으면 `stale_loop`로 거절하며 선택을 쓰거나 새 회차를 시작하지 않는다. 이전 경로는 plan_05-get tool에 `loop_no`와 `include_details=true`를 지정해 조회한다. 최신 기록을 확인하고 Rhino 변경·Temp 정리의 미확정 상태를 해결한 뒤, 남은 작업이 있을 때만 새 연결에서 `resume=true`로 명시적으로 재개한다.

```ts
type LoopStep = PlanningStep & {
  kind?: string;
  loop_no?: Integer; position?: Integer;
  depends_on?: string[]; input_refs?: string[]; output_refs?: string[];
  design_rationale?: string; takeaways?: string;
};

declare const tools: {
  mcp__rhino__plan_03_execute_looping(args: {
    connection_id: string;
    // plan_02-create tool 또는 plan_08-list tool에서 얻은 ID.
    plan_id: string;
    // 최초 산출물 폴더명. 생략하면 목표에서 정하고 `YYMMDD_` 접두사를 붙임. 기존 폴더는 재사용.
    artifact_name?: string;
    // 재개 시 생략하거나 비우면 이전 피드백 유지.
    feedback?: string;
    // `true`면 최신 회차 재개, `false`면 새 회차 시작.
    resume?: boolean;
  }): Promise<CallToolResult<{
    artifact_dir?: string | null;
    error_code?: string;
    feedback?: string;
    goal?: string;
    loop_no?: Integer;
    message?: string;
    // 이미 선택·시작한 Step. 완료 회차를 재개하면 null.
    next_step_id?: string | null;
    current_step?: LoopStep | null;
    step_id?: string;
    next_step_guide?: string;
    plan_artifact_dir?: string;
    plan_id?: string;
    // 회차를 시작해도 Plan 상태는 유지.
    plan_status?: PlanningStatus;
    // 첫 회차에는 실행 전 0번 기록을 포함할 수 있음.
    previous_loop?: {
      loop_no?: Integer;
      steps?: LoopStep[];
    } | null;
    revision?: Integer;
    status?: string;
    steps?: LoopStep[];
    title?: string;
  }>>;
};
```

### plan_05-get

Phase·Plan·Step 작업 기록 조회. `include_details=true`로 상세를 포함. 다음 작업에 필요한 파일은 반환된 프로젝트 상대경로로 열어 확인.

Plan·Step 조회에 `revision`을 지정하면 현재 번호여도 읽기 전용 스냅샷 반환.

```ts
declare const tools: {
  mcp__rhino__plan_05_get(args: {
    connection_id: string;
    request: {
      target: "phase";
      phase_id: string;
      include_details?: boolean;
    } | {
      target: "plan";
      plan_id: string;
      include_details?: boolean;
      // 0 이상. 생략·`null`은 최신 회차, 0은 실행 전 기록.
      loop_no?: Integer | null;
      // 생략·`null`은 선택한 회차의 최신 상태.
      revision?: Integer | null;
    } | {
      target: "step";
      plan_id: string;
      // 같은 요청의 `plan_id`에 속한 Step만 조회 가능.
      step_id: string;
      include_details?: boolean;
      // 0 이상. 생략·`null`은 최신 회차, 0은 실행 전 기록.
      loop_no?: Integer | null;
      // 생략·`null`은 선택한 회차의 최신 상태.
      revision?: Integer | null;
    };
  }): Promise<JsonResult<{
    error_code?: string;
    // Plan의 순서 있는 프로젝트 파일명. 기록에 없는 과거 리비전에서는 생략.
    file_name?: string[];
    phase_id?: string;
    step_id?: string;
    // 0은 회차 시작 전 기록.
    loop_no?: Integer;
    message?: string;
    name?: string;
    phase?: {
      depends_on?: string[];
      description?: string;
      // 이관 전에 Phase에 연결된 파일 후보. Plan의 작업 내용을 확인한 뒤 plan_12-update tool로 필요한 파일을 지정.
      legacy_file_candidates?: string[];
      plan_titles?: string[];
      previous_id?: string | null;
    };
    plan?: {
      // 회차별 산출물 폴더를 담는 Plan 루트.
      artifact_dir?: string;
      artifact_refs?: string[];
      child_plan?: string[];
      // 한국 시간 `YYYY-MM-DD-HH:MM`.
      created_at?: string;
      depends_on?: string[];
      feedback?: string;
      goal?: string;
      holon_ids?: string[];
      loop_artifact_dir?: string;
      parent_plan?: string[];
      phase?: {
        name?: string;
        phase_id?: string;
      } | null;
      previous_id?: string | null;
      scene_ids?: string[];
      // Step 템플릿 키.
      scope?: string;
      steps?: PlanningStep[];
      // 한국 시간 `YYYY-MM-DD-HH:MM`.
      updated_at?: string;
    };
    plan_id?: string;
    // 과거 회차 또는 명시적으로 지정한 리비전이면 `true`. 수정 전 최신 기록 재조회.
    read_only?: boolean;
    revision?: Integer;
    status?: PlanningStatus | "error";
    step?: {
      design_rationale?: string;
      input_refs?: string[];
      output_refs?: string[];
      step_type?: string;
      // 다음 작업에 넘길 주요 발견과 교훈.
      takeaways?: string;
    };
    type?: "phase" | "plan" | "step";
  }>>;
};
```

### plan_07-list_revisions

Plan 리비전 목록을 최신 회차·리비전 순으로 조회. Step 필터는 해당 Step의 직접 변경만 포함. `offset` 미지원.

과거 기록은 plan_05-get tool에 같은 `loop_no`와 `revision`을 넣어 조회.

```ts
declare const tools: {
  mcp__rhino__plan_07_list_revisions(args: {
    connection_id: string;
    // plan_08-list tool의 request.target=plan 응답에 있는 plans[].plan_id 또는 plan_05-get tool의 plan_id
    plan_id: string;
    // `audit` 또는 `all`은 생성 시각 포함. 생략하거나 비우면 기본 필드만 반환.
    field_groups?: string[] | null;
    // 1~500. · 기본값 50
    limit?: Integer;
    // 생략·`null`은 모든 회차, 0은 실행 전 기록.
    loop_no?: Integer | null;
    // 생략하거나 비우면 Step으로 필터링하지 않음.
    step_id?: string;
  }): Promise<JsonResult<{
    error_code?: string;
    limit?: Integer;
    message?: string;
    // 행의 `loop_no`·`revision`과 함께 plan_05-get tool의 `request`에 사용.
    plan_id?: string;
    revisions?: Array<{
      // `audit` 또는 `all` 그룹에서 반환.
      created_at?: string;
      loop_no?: Integer;
      operation?: string;
      revision?: Integer;
      step_id?: string | null;
    }>;
    status?: string;
    total?: Integer;
    truncated?: boolean;
  }>>;
};
```

### plan_08-list

Phase·Plan 목록 또는 한 Plan의 순서 있는 Step 목록 조회. `offset` 미지원. Step 목록과 리비전 정보는 같은 스냅샷을 기준으로 반환.

```ts
declare const tools: {
  mcp__rhino__plan_08_list(args: {
    connection_id: string;
    request: {
      target: "phase";
      // `description`은 설명, `audit`는 생성·수정 시각, `all`은 전체. 기존 `scope`는 추가 필드 없이 허용. 생략하거나 비우면 요약 반환.
      field_groups?: string[] | null;
      // 1~500. · 기본값 50
      limit?: Integer;
    } | {
      target: "plan";
      // 1~500. · 기본값 50
      limit?: Integer;
      // 생략하거나 비우면 Phase 소속 여부와 관계없이 조회.
      phase_id?: string;
      // 생략하거나 비우면 Scene 연결 여부와 관계없이 조회.
      scene_id?: string;
      // 생략하거나 비우면 상태 필터를 적용하지 않음.
      status?: "" | PlanningStatus;
    } | {
      target: "step";
      plan_id: string;
      // 1~500. 정의된 순서의 앞부분을 반환. · 값 1~500 · 기본값 50
      limit?: Integer;
      // 0 이상. 생략·`null`은 최신 회차, 0은 실행 전 기록.
      loop_no?: Integer | null;
      // 생략·`null`은 선택한 회차의 최신 상태. 지정하면 읽기 전용 스냅샷.
      revision?: Integer | null;
    };
  }): Promise<JsonResult<{
    error_code?: string;
    limit?: Integer;
    loop_no?: Integer;
    message?: string;
    phases?: Array<{
      depends_on?: string[];
      // `description` 또는 `all` 그룹에서 반환.
      description?: string;
      name?: string;
      phase_id?: string;
      plan_count?: Integer;
      previous_id?: string | null;
      status?: string;
      // `audit` 또는 `all` 그룹에서 반환.
      created_at?: string;
      updated_at?: string;
    }>;
    plan_id?: string;
    plans?: Array<{
      // Plan의 순서 있는 프로젝트 파일명.
      file_name?: string[];
      loop_no?: Integer;
      plan_id?: string;
      revision?: Integer;
      // Step 템플릿 키.
      scope?: string;
      status?: string;
      title?: string;
    }>;
    // 과거 회차 또는 명시적으로 지정한 리비전이면 `true`.
    read_only?: boolean;
    revision?: Integer;
    status?: string;
    steps?: PlanningStep[];
    total?: Integer;
    truncated?: boolean;
  }>>;
};
```

**입력 제약**

```json
{
  "/request/anyOf/2/properties/limit": {"minimum": 1, "maximum": 500}
}
```

### plan_09-rename_artifact_folder

첫 Loop 전에 이미 산출물 폴더를 소유한 Plan의 폴더명을 바꾼다. 새 Plan은 첫 plan_03-execute_looping tool에서 `artifact_name`으로 이름을 정한다.

```ts
declare const tools: {
  mcp__rhino__plan_09_rename_artifact_folder(args: {
    connection_id: string;
    // 경로 대신 폴더명 하나. `YYMMDD_` 접두사가 없으면 현재 날짜를 붙임. Windows 금지 문자 사용 불가.
    name: string;
    // 생략하거나 비우면 현재 선택된 Plan 사용.
    plan_id?: string;
  }): Promise<CallToolResult<{
    artifact_dir?: string | null;
    error_code?: string;
    message?: string;
    // 폴더 이름이 실제로 변경된 경우에만 반환.
    previous_artifact_dir?: string;
    status?: string;
  }>>;
};
```

### plan_11-next_step

현재 Step을 완료하고 Temp 정리 확인 후 다음 Step을 시작한다. 앞에 미완료 Step이 있으면 변경 없이 거절하고, 모든 Step이 완료되어야 회차를 닫고 `artifact_dir`을 반환한다. 실제 결과를 한 번 보고하고 멈춘다. 도면이 있으면 반환 경로를 사용한다. Plan은 사용자 확인 후 plan_12-update tool로 별도 완료한다. 결과가 불명확하면 재호출하지 말고 context_04-get_project_info tool 및 plan_05-get tool로 확인한다.

같은 연결에서 이미 전환 중이면 겹친 호출은 `step_transition_in_progress`로 거절하며 아무것도 바꾸지 않는다. 첫 요청의 결과를 기다린다.

`step_temp_cleanup_failed`이면 Step 완료는 저장됐으나 Temp 정리가 확인되지 않아 전환을 멈춘 상태다. 요청을 반복하거나 바로 다른 연결로 넘어가지 않는다. 같은 연결에서 Rhino의 Temp와 Plan·Step을 확인하고 정리 문제를 해결한다. 남은 Step이 있을 때만 해결 후 새 연결에서 plan_03-execute_looping tool에 `resume=true`를 명시한다.

`step_selection_unconfirmed`(`cleanup_state=confirmed`)이면 Step 완료와 Temp 정리는 확인됐으나 선택 전환은 확인되지 않았다. Temp 정리를 반복하지 않는다. 선택이 복구되지 않으면 모델과 Plan 기록을 확인한 뒤 해당 회차가 최신이고 미완료 Step이 남은 경우에만 새 연결에서 `resume=true`로 이어간다. 모두 완료됐다면 새 회차를 시작하지 말고 plan_05-get tool의 Plan 상세에 `loop_no`를 지정해 `plan.loop_artifact_dir`을 확인한다.

```ts
declare const tools: {
  mcp__rhino__plan_11_next_step(args: { connection_id: string }): Promise<CallToolResult<{
    artifact_dir?: string | null;
    cleanup_state?: string;
    completed_step?: LoopStep;
    current_step?: LoopStep | null;
    error_code?: string;
    loop_finished?: boolean;
    loop_no?: Integer;
    message?: string;
    next_step_guide?: string;
    changed?: boolean;
    issues?: unknown[];
    plan?: Record<string, unknown>;
    step?: Record<string, unknown>;
    plan_artifact_dir?: string;
    plan_id?: string;
    requires_reconciliation?: boolean;
    revision?: Integer;
    status?: string;
    step_id?: string;
  }>>;
};
```

### plan_12-update

Phase·Plan 작업 정보 또는 Step 상태·입출력 참조·판단 기록 수정. Plan·Step은 현재 회차만 수정 가능.

현재 연결의 활성 Plan·Loop·Step을 `completed`로 바꾸려 하면 `active_step_requires_next_step`으로 거절한다. 함께 보낸 필드와 Rhino Temp는 바꾸지 않는다. 활성 Step의 기록은 `status`를 빼고 수정하고, 완료·전환에는 plan_11-next_step tool을 쓴다.

첫 Step을 제외하면 같은 Plan·최신 Loop의 직전 Step이 `completed`여야 이 Step을 `running` 또는 `completed`로 지정할 수 있다.

`depends_on`, `input_refs`, `output_refs`는 `add`/`remove` 패치. 나머지 대상·산출물·상하위 관계 배열은 전체 교체. 생략·`null`은 기존 값 유지, 교체 배열의 `[]`는 전체 삭제.

응답 `status`는 모두 반영해 값이 바뀌면 `updated`, 바뀐 값이 없으면 `no_change`, 변경과 건너뛴 항목이 함께 있으면 `partial_success`. 이미 추가된 값, 없어서 지울 수 없는 값, 중복·잘못된 값과 두 목록에 동시에 넣은 값은 issues에서 확인. Step을 `completed`로 지정하면 함께 전달한 필드와 한 번에 저장.

Plan 완료는 사용자 확인 후 지정. 최종 관리 출력은 모든 Step을 완료하고 정상 종료한 최신 회차의 기존 폴더에, 같은 연결에서만 가능하다. 이미 완료된 Plan의 새 회차는 정상 종료한 같은 연결에서 `target="plan"`, `status="completed"`, 해당 `loop_no`를 지정해 다른 수정과 별도로 승인한다. 이 승인은 `no_change`를 유지하며 첫 유효 승인에만 출력 안내를 반환한다. 종료가 미확정이거나 연결이 바뀌면 plan_05-get tool로 기존 파일 위치만 확인한다.

```ts
type StringListPatch = { add?: string[]; remove?: string[] };

declare const tools: {
  mcp__rhino__plan_12_update(args: {
    connection_id: string;
    request: {
      target: "phase";
      // plan_08-list tool의 `request.target="phase"` 결과에 있는 `phases[].phase_id` 또는 plan_05-get tool의 phase_id.
      phase_id: string;
      // 같은 종류의 Phase ID만 사용. 대상 존재·순환·완료 여부는 검사하지 않음.
      depends_on?: StringListPatch | null;
      // 빈 문자열은 설명 삭제.
      description?: string | null;
      // 빈 이름은 거부.
      name?: string | null;
      // 빈 문자열은 연결 해제.
      previous_id?: string | null;
      status?: PlanningStatus | null;
    } | {
      target: "plan";
      // plan_08-list tool의 request.target=plan 응답에 있는 plans[].plan_id 또는 plan_05-get tool의 plan_id
      plan_id: string;
      artifact_refs?: string[] | null;
      // 상대 Plan을 자동 수정하거나 참조 대상의 존재를 검사하지 않음.
      child_plan?: string[] | null;
      // 결과나 결정에 의존하는 관련 Plan. Plan ID 형식만 검사. 대상 존재·자기 참조·순환은 확인하지 않으며 순서나 완료도 강제하지 않음.
      depends_on?: StringListPatch | null;
      // 현재 리비전과 다르면 수정 거부. Loop 시작 후에는 `loop_no`도 함께 지정.
      expected_revision?: Integer | null;
      // context_04-get_project_info tool의 `project.files`에 등록된 파일명 배열로 교체. 입력 순서를 유지. 생략·`null`은 유지, `[]`는 연결 해제.
      file_name?: string[] | null;
      // 이 Plan에서 무엇이 어디까지 성립하거나 확인되면 끝낼 수 있는지 적는다. 합의한 범위·완료 기준·고정 조건은 사용자 확인 후에만 변경한다.
      goal?: string | null;
      holon_ids?: string[] | null;
      // 현재 회차만 허용. 생략하면 현재 회차 적용.
      loop_no?: Integer | null;
      // 상대 Plan을 자동 수정하거나 참조 대상의 존재를 검사하지 않음.
      parent_plan?: string[] | null;
      // 빈 문자열은 Phase 소속 해제.
      phase_id?: string | null;
      // 작업 순서상 직전 Plan. 빈 문자열은 연결 해제.
      previous_id?: string | null;
      scene_ids?: string[] | null;
      // `completed`는 사용자의 완료 결정 후 지정.
      status?: PlanningStatus | null;
      // 빈 제목은 거부.
      title?: string | null;
    } | {
      target: "step";
      // plan_08-list tool의 request.target=plan 응답에 있는 plans[].plan_id 또는 plan_05-get tool의 plan_id
      plan_id: string;
      // plan_05-get tool의 Plan 상세에서 확인한 Step ID.
      step_id: string;
      // 설계 결정의 이유와 근거. 빈 문자열은 내용 삭제.
      design_rationale?: string | null;
      // 현재 리비전과 다르면 수정 거부. Loop 시작 후에는 `loop_no`도 함께 지정.
      expected_revision?: Integer | null;
      input_refs?: StringListPatch | null;
      // 현재 회차만 허용. 생략하면 현재 회차 적용.
      loop_no?: Integer | null;
      output_refs?: StringListPatch | null;
      status?: PlanningStatus | null;
      // 다음 작업에 넘길 핵심 결론과 확인 사항. 빈 문자열은 내용 삭제.
      takeaways?: string | null;
    };
  }): Promise<JsonResult<{
    // 실제 저장 값이 바뀌었으면 true. Step 완료 후 Rhino 후속 작업이 실패해도 저장된 변경은 유지.
    changed?: boolean;
    // 실패 시 확인된 Rhino 후속 작업 상태.
    cleanup_state?: "not_started" | "rolled_back" | "unknown";
    error_code?: string;
    // 이 목록에 없는 변경은 저장되었을 수 있음.
    issues?: Array<{
      field?: string;
      // 해당 패치 배열에서의 0 기반 위치.
      index?: Integer;
      // `add` 또는 `remove`.
      operation?: string;
      reason?: string;
      value?: unknown;
    }>;
    message?: string;
    next_step_guide?: string;
    phase?: {
      phase_id?: string;
      status?: PlanningStatus;
    };
    // Step 수정 응답에도 소속 Plan의 저장 정보 포함.
    plan?: {
      // 0은 회차 시작 전 기록.
      loop_no?: Integer;
      plan_id?: string;
      // 다음 수정에서 `loop_no`와 함께 `expected_revision`으로 사용 가능.
      revision?: Integer;
      status?: PlanningStatus;
    };
    // `true`면 Rhino 또는 DB 상태를 확인해 후속 작업을 결정.
    requires_reconciliation?: boolean;
    // 수정 결과. 실제 변경은 updated, 무변경은 no_change, 변경과 건너뛴 항목이 함께 있으면 partial_success.
    status?: "updated" | "no_change" | "partial_success" | "error";
    step?: {
      status?: PlanningStatus;
      step_id?: string;
    };
  }>>;
};
```

## model

### model_01-assign_material

층·구조 역할·재료 ID를 기록하고 재료는 ByLayer, 지정 객체의 표시색은 ByMaterial로 설정한다. 직접 지정한 표시색도 교체한다. 블록 인스턴스의 실제 표시는 정의 멤버의 속성에 따라 달라진다. 출력색 설정은 유지되며 ByDisplay 출력은 새 표시색을 따른다. applied_guids는 처리 성공, changed_guids는 실제 변경 대상이다.

```ts
declare const tools: {
  mcp__rhino__model_01_assign_material(args: {
    connection_id: string;
    // 객체 속성 UserDictionary의 Floor. 문자열 또는 층 이름 배열을 기록. ""와 []는 기존 값을 보존하고 키가 없으면 빈 문자열을 기록.
    floor: string | string[];
    // 현재 Rhino 객체 GUID
    guids: string[];
    // model_04-list_materials tool의 materials[].material_id
    material_id: string;
    // 객체 속성 User Text의 부재 역할. 구법 분류와 column, beam, frame, support 중 선택. ""는 기존 값을 보존하고 키가 없으면 빈값을 기록.
    structural_role: StructuralRole | "";
    // research_01-get_construction_guidance tool에 field_groups: ["rules"]를 요청하고 선택한 구법 행의 systems[].construction_detail(라이브러리 등록명)을 그대로 전달. 생략 시 기존 값 유지, 키가 없으면 빈값 생성. ""는 기존 상세 설명을 비움.
    construction_detail?: string;
    // research_01-get_construction_guidance tool에서 선택한 같은 행의 systems[].system_id(라이브러리 ID)를 전달. 기록된 ID로 같은 도구에서 역조회. 생략 또는 ""는 기존 상태 보존.
    construction_system?: string;
    // 구법 라이브러리 분류를 객체 속성 User Text에 기록. 생략 시 기존 상태 보존.
    category?: "floor" | "wall" | "roof" | "foundation";
  }): Promise<JsonResult<{
    applied_guids?: string[];
    category?: string;
    changed_guids?: string[];
    construction_system?: string;
    error_code?: string;
    layer_action?: "created" | "reused";
    // 실제로 다른 레이어로 옮긴 객체 GUID. 같은 레이어에서 재료·표시색만 바꾼 객체는 제외.
    layer_changed_guids?: string[];
    // 자동 배정한 전체 레이어 경로.
    layer_path?: string;
    // 렌더 재료와 함께 material_id를 기록하고 확인한 대상이 있는지 표시
    material_metadata_attached?: boolean;
    message?: string;
    mutation_state?: string;
    result_error?: string;
    rhino_material_name?: string;
    status?: string;
    warnings?: string[];
  }>>;
};
```

### model_03-edit_planar_faces

일반 모델에서 서로 다른 닫힌 Brep의 평면을 한 면씩 단일 Undo 기록으로 이동한다. 한 면도 edits 배열에 넣고, 같은 객체를 다시 편집하기 전에 면과 geometry_crc를 다시 조회한다.

```ts
declare const tools: {
  mcp__rhino__model_03_edit_planar_faces(args: {
    connection_id: string;
    // 서로 다른 Brep 1..32개.
    edits: Array<{
      // 연결 문서에서 관찰한 잠기지 않은 최상위 닫힌 Brep의 GUID.
      object_id: string;
      // geometry_crc와 같은 관찰의 평면 인덱스. 0부터 시작.
      face_index: Integer;
      // 면 인덱스와 같은 관찰의 geometry_crc.
      expected_geometry_crc: Integer;
      // 문서 단위의 유한한 XYZ 값 3개. 면 법선 방향 성분의 절댓값은 문서 허용오차를 넘어야 한다.
      translation: [number, number, number];
    }>;
    // true면 준비 실패 시 교체를 시작하지 않는다. false면 준비 실패 항목을 제외하고 적용한다.
    stop_on_prepare_error: boolean;
    // 생략 시 연결의 저장 문서 경로를 사용한다. 지정 값은 연결 경로와 일치해야 한다.
    expected_model_path?: string;
  }): Promise<JsonResult<{
    status?: "success" | "error";
    // 적용을 확인한 객체 GUID.
    excuted?: string[];
    error?: {
      message: string;
      items: Array<{
        object_id: string;
        // rejected·failed는 미적용, not_attempted는 교체 미시도, unknown은 결과 미확인.
        status: "rejected" | "failed" | "not_attempted" | "unknown";
        reason: string;
      }>;
    };
    error_code?: string;
    message?: string;
    // partial 또는 unknown이면 같은 배치를 자동 재실행하지 않는다.
    mutation_state?: "not_started" | "applied" | "partial" | "unknown";
    requires_reconciliation?: boolean;
  }>>;
};
```

**입력 제약**

```json
{
  "/edits": {"minItems": 1, "maxItems": 32},
  "/edits/items/properties/face_index": {"minimum": 0, "maximum": 2147483647},
  "/edits/items/properties/expected_geometry_crc": {"minimum": 0, "maximum": 4294967295}
}
```

### model_04-list_materials

라이브러리에서 이름·ID·설명·태그나 분류로 재료를 검색한다. material_id는 model_01-assign_material tool에 전달한다.
조회 결과에는 활성 재질 라이브러리에 재질을 추가하고 새 연결에서 확인하는 안내가 포함된다.

```ts
declare const tools: {
  mcp__rhino__model_04_list_materials(args: {
    connection_id: string;
    // 분류와 정확히 일치, 대소문자 구분. 생략하면 전체 분류.
    category?: string;
    // display, physical, metadata, source, paths, audit, all. 생략·빈 배열이면 요약.
    field_groups?: string[] | null;
    // 대소문자 구분 없는 부분 일치
    query?: string;
  }): Promise<JsonResult<{
    error_code?: string;
    materials?: Array<{
      category?: string;
      name?: string;
      material_id: string;
      // display
      base_color?: number[];
      metallic?: number;
      roughness?: number;
      opacity?: number;
      emission?: unknown;
      ior?: number;
      textures?: unknown;
      ue_material_slot?: string;
      // physical
      density?: number;
      density_kg_m3?: number;
      structural_material?: unknown;
      physical?: unknown;
      // metadata, source, paths, audit
      description?: string;
      tags?: string[];
      source?: unknown;
      provenance?: unknown;
      license?: unknown;
      file?: string;
      created_at?: unknown;
      updated_at?: unknown;
    }>;
    library_dir?: string;
    message?: string;
    // 조회 건수에 관계없이 활성 manifest 경로, 파일이 없을 때의 생성 방법, 필수 값 및 새 연결에서의 확인 절차를 안내한다.
    next_step_guide?: string;
    total?: Integer;
  }>>;
};
```

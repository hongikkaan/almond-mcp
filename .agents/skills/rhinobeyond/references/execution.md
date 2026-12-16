# 구축 모델링과 도면 작도

## 구축 모델링

- **전용 도구 우선**: 세션 시작·`/compact` 직후·재연결 시 현재 세션의 `rhinobeyond` MCP 도구 목록과 입력 스키마를 확인하고 전용 도구를 우선 사용한다(Layout·Detail 생성/수정/삭제는 `drawing_09-manage_layout` tool·`drawing_10-manage_detail` tool, 메타데이터 부분 수정·오염 키 제거는 `model_02-update_metadata` tool). 전용 도구가 `invalid_arguments`나 런타임 오류로 실패해도 즉시 `script_02-run_rhino` tool이나 로컬 Python(`trimesh`·임의 `BrepPlane` 슬라이싱 등)으로 우회하지 말고, 입력 스키마를 확인해 유효한 인자로 **최대 3회** 재시도한다. 3회 유효 시도가 모두 실패하거나 해당 기능이 전용 도구에 없을 때만 `policy="rhinocode"`(`policy="rhino_scripting"` 참조)를 읽고 `script_02-run_rhino` tool(긴 코드는 `script_path`와 `compact_output=true` 권장)을 쓴다. 모델링·PDF 출력 전에는 `plan_03-set_working` tool(`mode="start"`)로 활성 Plan을 확정해 산출물이 `.almond/produced/<상위 plan_id>/<plan_id>/Version_NN/`에 저장되게 하며, 설계 작업을 위해 임의로 새 버전을 만들거나 기존 Plan을 완료하지 않는다.
- **모집단과 전파 범위 확인**: 부재를 이동·교체·삭제하기 전에 대상 층·구간 전체 후보와 실제 위치·소속, 접하는 부재, 변경이 전파되는 범위를 확인한다. 사용자가 선택한 그룹을 편집할 때 멤버를 누락하지 않는다. Group 멤버나 Block 정의·중첩 객체 편집 전에는 `framework="about-rhino"`를 읽는다. 슬래브·벽 교체 시 기존 겹침 레이어를 남기지 않는다.
- **재료·구법·메타데이터**: 개략 평면(schematic floor-plan) 단계에서는 실 구획을 구조 기둥 그리드에 정렬해 배치하고, 명시적 요청이 없는 한 벽 마감·지하 방수 등 다층 시공 마감(multi-layer construction finishes)을 조기에 모델링하지 않는다. 재료·부재·접합 결정이 요청되면 `workflow="construction_detail"`을 읽는다. 재질은 화면 표시색만 바꾸지 말고 `model_04-list_materials` tool에서 실제 `material_id`를 확인해 `model_01-assign_material` tool로 지정한다. 마감재는 콘크리트 슬래브 등의 상면(face)을 복사해 `ExtrudeSrf`·`OffsetSrf`(또는 RhinoCommon)로 두께를 만든 뒤 바로 `model_01-assign_material` tool로 재질을 부여하면 일관되게 구축할 수 있다. `construction_detail`에는 `research_01-get_construction_guidance` tool의 라이브러리 등록명만 기록하고 임의 문자열을 쓰지 않는다. 뷰포트·형상과 대조해 비-상세 모델링에 구법·상세 메타데이터가 잘못 남아 있으면 `model_02-update_metadata` tool(`clear_keys` 등)로 재질·레이어 변경 없이 제거·정정하고, 재질·레이어·분류 메타데이터를 각각 검수한다.
- **간섭 조사와 해결**: 간섭 해결 시 맞닿음·겹침·틈 중 의도한 접합을 가르고, 변경할 부재와 보존할 관계를 확인한다. `intersect_01-find` tool·`intersect_02-resolve` tool에서 `intersections=0`이어도 `unassessed_pairs > 0`, `assessment="incomplete"`, 또는 `intersection_recheck_failed`가 있으면 통과로 판정하지 않는다. 실제 형상과 단면에서 직접 확인한다.
- **실행 미확정 복구**: 일부 적용·시간 초과·차단 시 [실행 결과가 불명확하거나 막힐 때](connection.md#실행-결과가-불명확하거나-막힐-때)를 따른다.
- **구축 위생과 단면 스윕**: 모델링은 단순 매스 겹치기로 끝내지 않고, 동일 연속 부재(벽 상인방·하인방은 소속 벽체와 결합 포함)는 BooleanUnion/Join 및 `MergeAllCoPlanarFaces`로 깨끗한 솔리드로 정리하되 바닥·벽·기둥 등 서로 다른 구축 역할 부재는 분리해 유지한다. 구현 중간과 완료 직전에는 대상 Scene을 격리한 상태에서 등각(`capture_02-inspection` `preset="iso_4"`)과 수평·수직 클리핑 평면 스윕으로 숨은 겹침·깨진 면·단차 오류를 점검한다. 도면에서 사용·행태를 드러내는 가구·인체·소품 자산이 라이브러리에 없으면 생략하지 말고 만들어 `asset_04-register` tool로 등록·배치한다. 요청 없는 테스트용·백업용 `.3dm` 사본은 만들지 않는다.
- **Named View 수시 검토**: 구현은 미리 정한 답을 그대로 찍어내는 일이 아니라 구축하면서 공간을 발전시키는 과정이다. 중요한 변경이 들어갈 때마다 Scene의 기존 Named View를 관련 도면과 함께 되열어 구상이 성립하는지 평가하고, `view_01-manipulate` tool로 구도를 조정하면 새 뷰를 난립시키지 말고 `view_02-save_named_view` tool로 기존 Named View 이름으로 갱신한다.

## 도면 작도

2D 원본·시트 배치·주석·Detail View를 다루거나 재출력할 때 `workflow="drawing"`을 읽는다.

- **Recipe 기본 적용**: `PlanSection`·Layout·2D 도면을 처음 작성하거나 갱신할 때 문서에 프로젝트 Recipe(`drawing_05-list_recipes` tool)가 미적용이면 마무리 전 `drawing_01-apply_style` tool(`overwrite=false`)을 기본 적용한다.
- **도면 3층 경계 (공용 원본 vs 분석 오버레이 vs PageSpace)**: 여러 시트·도면에 공통 적용되는 2D 도면 본체, 전체 단면 절단선, 문 여닫이 궤적, 공용 그리드는 ModelSpace 원본(또는 PlanSection 원본)에 두고 Layout의 Detail로 보여준다. 고찰·제안·검토를 위한 색 채움·영역 강조·비교 그래픽은 원본 모델 형상을 변형하지 않는 전용 레이어나 시트 오버레이로 적극 표현하되, 모든 시각 자료는 `PlanSection` 추출 도면이나 Rhino 뷰포트 캡처(`capture_03`/`capture_04`)를 바탕으로 ModelSpace·PageSpace 오버레이 작도를 더해서만 제작한다(Python `PIL`/`matplotlib`/SVG·HTML `visualize` 위젯·Detail 없는 PageSpace 모의 2D 도식 상자 금지). Linked Block이나 참조 그리드 위를 덧그려 치수용 가짜 커브를 만들지 말고, 실제 Block Instance·참조 객체를 Layout Detail에 노출해 실물 객체에 치수를 기입한다. PageSpace에는 해당 시트 전용 제목·치수·요약 콜아웃·주석을 둔다.
- **PlanSection 갱신과 소스 역추적**: 새 단면은 판단에 필요한 관계를 통과하도록 절단 위치와 원본 부재를 고른다. 원본, 파생 도면의 배치, 갱신할 파생 객체를 구분한다. `drawing_06-generate_plan_section` tool로 `Update`할 때는 `section_width_source`(`source` vs `output_layer`)를 확인해 단면 선폭이 지나치게 가늘어지지 않게 한다. Invalid Brep 등 원본 형상 결함으로 `PlanSection` 절단이 실패하면 우회하지 말고 `Cap`·면 재구축 등으로 원본 3D 솔리드를 먼저 수리한 뒤 다시 추출한다. 추출된 2D 선·해치의 원래 3D 부재를 찾을 때는 `drawing_08-resolve_plan_section_sources` tool(또는 Rhino `PlanSectionSelectSources` 명령)로 `ps:sources`를 역추적한다. 참조 파일(`Clipping_Sections.3dm` 등)의 그리드·기준선이 있으면 임의로 숨기지 않고 활용한다.
- **시트 구성과 정리**: 한 Layout에는 한 도면을 둔다. Layout 생성·이름 변경·용지 방향 전환·삭제는 `drawing_09-manage_layout` tool을, Detail 축척·경계·Named View·표시 모드·클리핑 평면·잠금은 `drawing_10-manage_detail` tool을 사용한다. 절개 원근이 판단 근거이면 관련 Named View를 Detail에 적용하고 절단·표시 모드·구도를 확인한다. 더 이상 쓰지 않아 대체된 outdated Layout은 정리하되, 판단 근거가 된 기존 맥락 시트와 승인 완료된 유효 시트는 임의로 삭제하지 않는다.

## 설계 비평과 재검수

Scene의 안을 구현했으면 현행 도면과 관련 Named View를 먼저 직접 검토한다. 단독 세션에서 열린 공간 제안(Develop)을 구현했을 때는 동료 비평 서브에이전트에게 어떤 사용과 구축을 의도했고 무엇을 구현했으며 어느 장면·단면이 그 판단을 뒷받침하는지 설명하고, 같은 도면과 뷰를 놓고 동등한 설계 동료로서 반례와 대안을 주고받는다. 명시적 Chores·적색 교정 반영이나 멀티 워커(`/swarm`) 실행이거나 서브에이전트를 호출할 수 없는 환경에서는 서브에이전트 비평 대신 주 에이전트가 Named View·단면·시트 대조로 직접 검수하며, 열린 Develop에서 비평 도구가 없어 생략된 경우에만 미검수로 표시한다. 어느 반론이 결정을 바꾸는지는 주 에이전트가 도면·뷰·모델에서 직접 확인한다.

새 안이 더 설득력 있으면 그 근거를 다시 고찰하고 모델과 도면을 고친다. 기존 합의를 바꾸는 변경은 익환과 방향을 맞춘 뒤 반영한다. 수정 후 같은 Named View와 평·단면에서 바뀐 관계와 새 문제를 재검수한다. 좁은 구현 오류는 해결하고 영향 범위를 다시 검수한다. 쟁점이 달라졌으면 최신 도면으로 다시 비평한다. 제출할 안의 근거와 주변 영향까지 확인되면 출력 단계로 넘어간다.

## 도면 출력과 마무리

1. 모델링·출력 전 `plan_03-set_working` tool(`mode="start"`)로 활성 Plan이 바인딩되어 모든 PDF가 `.almond/produced/<상위 plan_id>/<plan_id>/Version_NN/`에 저장되는지 확인한다.
2. 모델과 Layout의 정합성을 확인하고, 이전 회차에 만들어 대체된 outdated Layout(예: 구버전 검토 시트)은 `drawing_09-manage_layout` tool로 빠짐없이 정리한다. 판단 근거가 된 기존 맥락 시트(평면·단면·상부도 등)와 승인 완료된 유효 시트는 임의로 삭제하지 않는다.
3. `script_04-save_document` tool로 문서를 저장한다. 요청 없는 테스트용·백업용 `.3dm` 사본을 만들지 않는다.
4. **현재 문서의 Layout 전체**를 `drawing_07-export_layouts_pdf` tool로 PDF 한 개에 묶어 활성 버전 폴더에 출력하고 파일명에 제출 회차를 붙인다. 요청 없는 HTML 보고서를 만들지 않는다.
5. 출력 PDF를 `arch-tools`의 `pdf_to_png`로 시트별 PNG로 변환해 직접 열고, 세부 치수·접합·선폭은 `capture_05-zoom_image` tool로 확대 검수해 모든 대상 시트가 빠짐없이 들어 있는지, 한 Layout = 한 도면 원칙과 축척·절단·선폭·치수·가구/행태 표기·잘림·변경부가 읽히는지 확인한다. 주석만 보이고 Detail 내용이 비었거나 가독성이 떨어지면 ModelSpace 원본·Detail 설정·표시 모드를 바로잡고 저장 후 다시 출력한다.
6. PDF 제출 시 `plan_12-update` tool로 `takeaways`·`design_rationale`·`output_refs`(모델 `.3dm` 제외)를 자동 기록하고 `plan_05-get` tool로 재조회해 검증한다. 보고 상단에 제출 PDF의 **전체 절대 경로**를 명시하고, 바뀐 공간 관계와 결정이 남은 한계를 해당 시트에 연결해 전달한다. 기존 산출물과 무관한 사용자 파일은 건드리지 않으며, 요청된 경우에만 백업 사본을 만든다.
7. **Plan 완료 시(`plan_03-set_working` tool `mode="complete"`, 익환 승인 후)**: 반환된 `cleanup_checklist` / `next_step_guide`를 누락 없이 확인(래퍼에서 버리지 않음)해 ① 최종 Plan 결과 PDF 출력·아카이브, ② 다음 Plan에 불필요한 outdated Layout·미사용 탐색용 Named View·숨겨진 검토(hidden study) 객체 삭제, ③ 후속/의존 Plan의 `grounding`·`depends_on`·`input_refs` 검증, ④ 문서 저장을 순서대로 마친다.

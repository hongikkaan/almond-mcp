# 관찰과 검수

## 관찰할 대상과 뷰

- **도면**: `inspect_03-get_document_context` tool로 대상 Layout과 `display_modes`를 찾아 `capture_04-defined_view` tool로 직접 본다. 대상 요소가 ModelSpace 원본·파생 단면에 있는지, Detail의 시야·절단·표현에 있는지, PageSpace 주석에 있는지 구분한다. 검토·제출용 도면 시각 자료는 `PlanSection` 추출 도면이나 `capture_03`/`capture_04` 캡처에 ModelSpace/PageSpace 오버레이를 더해서만 만들고, PDF 확인은 `arch-tools`의 `pdf_to_png`와 `capture_05-zoom_image` tool을 사용한다. 도면에서 드러난 설계 문제는 실제 모델 부재까지 역추적한다. 도면 표현·출력 검수는 `workflow="drawing"` 기준을 참고한다.
- **시점**: 같은 자리에서 비교할 때는 기존 Named View를 되열어 쓴다. `view_01-manipulate` tool로 목표 중심 관계는 `orbit`, 서거나 앉은 시야는 카메라 위치를 유지하며 `look`하고, 저장 구도를 조정했으면 `view_02-save_named_view` tool로 갱신한다. 접합이 작으면 확대해 다시 캡처한다. 현재 뷰 조작이 Layout이나 평행 투영에서 막히면 대상과 투영을 확인한 뒤 원근 모델 뷰를 사용한다. 저장된 뷰의 출력과 작업 뷰에 복원해 탐색하는 일을 구분한다. 단면 선이 겹쳐 부재를 특정하기 어려우면 해당 Detail을 활성화해 선택하거나 `drawing_08-resolve_plan_section_sources` tool로 3D 원본 객체를 직접 조회한다.
- **캡처 가독성과 로컬 확대 검수**: 도구가 `status="executed"`를 반환해도 이미지가 읽힌다는 뜻은 아니다. 실제 픽셀에서 대상이 가려지지 않았는지, 과도하게 축소되지 않았는지, 빈 Detail이 아닌지 확인한다. 일반 캡처(`capture_03`/`capture_04`)는 기본적으로 임시 폴더(`save_mode="temp"`)에 저장되며, 중간·최종 보고용 결과물만 `save_mode="save"`(및 `file_name`)로 Plan 폴더에 보관한다. 부재를 화면 위에서 바로 식별해야 할 때는 `capture_03`/`capture_04`(`named_view`)의 `labels=true` 옵션을 활용할 수 있다. 이미 저장된 캡처 PNG나 `arch-tools`(`pdf_to_png`)로 변환한 도면 PNG의 세부 접합·치수·주석을 자세히 볼 때는 Rhino 뷰포트를 다시 캡처하기보다 **`capture_05-zoom_image` tool**(`crop_box`·`region` 또는 다중 `regions`, 필요 시 `grid_overlay=true`)로 확대 검수하는 편이 시간과 토큰 절감에 유리하다. 다른 각도나 절단이 필요하면 `capture_03-current_view` tool(`target_kind="scene"` 포함)이나 `capture_02-inspection` tool(`scene_id`/`holon_ids`, `preset="iso_4"`)로 범위를 좁혀 본다. 필요하면 시점을 옮겨 격리한 뷰와 주변 맥락을 포함한 뷰를 함께 본다. 표시 모드는 `inspect_03-get_document_context` tool의 `display_modes[].description`을 확인해 프로젝트 입체·절단 모드(예: 입체용·절단용 전용 모드)를 고른다.
- **객체와 모집단**: 대상 문서와 공간 범위를 먼저 확정하고 조회한다. 출발 기준을 잡을 때는 현행 객체·레이어뿐 아니라 기존·완료 Plan의 `input_refs`·`output_refs`와 프로젝트 Knowledge Base·대지(위성) 참조 파일(`context_04-get_project_info` tool)도 함께 확인한다. 예시 좌표(특정 Z 높이 등)나 단일 메타데이터 필터만 보고 전수 확인을 끝내지 않는다. Scene 결과가 비면 Scene의 문서와 실제 부재 문서를 대조한다. 메타데이터 필터 결과가 0건이면 "부재 없음"으로 단정하지 말고 `policy="metadata"`에서 키·저장 위치·필터 레시피를 확인한 뒤 조건을 나눠 대조하거나 `scope="document"`·공간 범위·이름·형상으로 후보를 좁힌다. 조회 도구가 `invalid_arguments`로 실패하면 스키마를 확인해 유효한 인자로 최대 3회 재시도한다. 뷰포트·형상 관찰과 대조해 상세 모델링이 아닌 객체에 구법·상세 메타데이터가 남아 있거나 누락된 경우 오류를 짚어 `model_02-update_metadata` tool로 정정하거나 보고한다.

## 검수

형상·접합 검수, 전수 검수 또는 전수 수정에는 `workflow="inspection"`을 읽는다. **선택한 이유가 구현한 모델에서 성립하는지** 해당 기준으로 시험한다. 사용 경험은 보행·착석 등 해당 시점과 평면에서, 높이·접합은 해당 단면과 실제 면·치수에서 확인한다. 수정 내용이 새 간섭을 만들거나 주변 연결을 끊는지도 본다.

교차가 0건이어도 `unassessed_pairs`·`assessment="incomplete"`는 별도 미확인으로 남긴다. `intersect_02-resolve` tool이 수정 후 재검사에서 실패했다면 실제 형상·단면·치수로 적용 여부와 남은 관계를 직접 판정한다. 성능이나 적합성을 주장할 때는 형상 관찰, 구조·법규 도구의 가정과 적용 기준, 미확인 항목을 구분한다.

결과에 영향을 주는 범위마다 통과·불일치·미확인을 가른다. 수정한 문제는 같은 시점·절단·측정으로 다시 확인한다. 일시 격리와 선택은 작업에 필요한 동안만 쓰고 확인 뒤 원래 상태로 돌린다. 사용자가 보라고 지정한 뷰는 요청대로 남긴다.

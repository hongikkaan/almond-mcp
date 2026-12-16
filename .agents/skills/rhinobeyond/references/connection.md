# 문서 연결과 복구

## 연결할 문서

- 세션 시작·`/compact` 직후·재연결 시 현재 세션의 `rhinobeyond` MCP 도구 목록과 입력 스키마를 확인해 전용 도구를 계속 사용한다. 전용 도구가 `invalid_arguments`나 런타임 오류로 실패해도 즉시 `script_02-run_rhino` tool이나 로컬 Python으로 우회하지 말고, 스키마를 확인해 유효한 인자로 최대 3회까지 재시도한다.
- 유효한 연결은 세션 내내 보존하고 재사용한다. 이미 작업 문서의 `connection_id`를 확보했다면 매 턴 `connect_01-list_up` tool이나 `connect_02-session` tool을 반복 호출하지 않는다.
- 최초 연결이나 문서 전환 시 `connect_01-list_up` tool에서 모델 경로를 비교한다. 같은 경로의 Rhino 창이 여럿이면 `host_id`까지 대조한다. `ready`는 반환된 `connection_id`를 쓰고, `available`은 `connect_02-session` tool로 연결한다.
- 닫힌 `.3dm`을 열어야 하면 `connect_03-start_session` tool을 쓰고, 시작 대기 상태에서는 같은 경로와 `request_id`로 결과를 조회한다.
- 연결 후에는 경로·창·`connection_id`의 대응을 기억한다. 참조 문서는 읽기·수정 대상 범위를 확인하고 필요한 것만 연다.

## 실행 결과가 불명확하거나 막힐 때

1. 도구의 응답과 `next_step_guide`에서 무엇이 미확정인지 확인한다. RhinoCode 응답이 `pending`·시간 초과라면 원래 `connection_id`와 해당 실행의 `request_id`로 `script_03-get_execution` tool을 조회한다. 시작·종료나 native 도구는 해당 도구의 복구 안내를 따른다.
2. **Rhino 모달 대화상자·명령 대기 차단**: Rhino가 저장 팝업, 옵션 대화상자, 활성 명령 대기로 막혀 도구가 진행되지 않으면 GUI 클릭이나 Computer Use로 우회하지 않는다. 차단 원인과 확인한 상태를 그대로 보고하고 사용자의 조치를 기다린다.
3. 읽기 조회로 실제 객체·Layout·블록·출력 파일 등 영향을 받은 대상을 대조한다. 실행 완료, 문서 변경, 설계 조건의 성립은 각각 확인한다. 일부만 적용됐으면 적용된 부분을 기준으로 나머지를 처리한다. 결과가 확인될 때까지 같은 수정을 다시 실행하지 않는다.
4. 연결 오류가 확인되면 원래 창·모델을 대상으로 상태를 확인한다. `recovering`·`unconfirmed`이면 진행 중이거나 보관된 결과부터 확인하고, 연결을 잃었을 때만 연결 절차로 돌아간다. 결과를 확인할 수 없는 변경은 미확정으로 기록하고 의존하지 않는 작업을 이어간다.
5. **`TOOL-DECLARATIONS-CURRENT.md` 변경으로 `beyond` 연결 차단 시**: `codex_host.py` 서브프로세스를 임의로 띄워 우회하지 말고, 차단 원인을 그대로 보고한 뒤 새 클라이언트 세션을 시작해 갱신된 도구 카탈로그를 로드한다.

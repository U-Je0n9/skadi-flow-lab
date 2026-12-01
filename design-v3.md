# SKADI v3 · PR #111 구현 스냅샷

기준 커밋: `dc84a520087e72a14c826cba7db1acdca5bab0ec` · 2026-12-01

실제 등록 그래프·함수·모델 스키마에서 추출. 합성 모델/도구로 12턴 실행한 기록이며 실제 LLM·DB 검증 아님. 이전 제안은 proposal/에 보존.


## 공통 오케스트레이션

```mermaid
flowchart TD
  __start__["__start__ · START"]
  load_context["load_context · 대화·권한·조회 시각 복원"]
  classify["classify · 이번 요청의 작업 계획"]
  select_task["select_task · 작업 하나 선택"]
  recover_context["recover_context · 이전 대화·목록 참조 복원"]
  resolve_targets["resolve_targets · 실제 설비·범위 확정"]
  prepare_input["prepare_input · 관측·정정 선반영"]
  POST["POST · 필요한 진행 상태 갱신"]
  collect_task_result["collect_task_result · 작업 결과·목록·사건 저장"]
  compose_answer["compose_answer · 답변·카드·출처 합성"]
  S1["S1 · S1 · 알람 확인"]
  S2["S2 · S2 · 상태·추이·수행 보고"]
  S3["S3 · S3 · 원인 후보"]
  S4["S4 · S4 · 점검·조치 체크리스트"]
  S5["S5 · S5 · 설비 질의응답"]
  S6["S6 · S6 · 보고서 초안"]
  __end__["__end__ · END"]
  POST --> collect_task_result
  S1 --> POST
  S2 --> POST
  S3 --> POST
  S4 --> POST
  S5 --> POST
  S6 --> POST
  __start__ --> load_context
  classify --> select_task
  collect_task_result -.->|"모든 작업 완료"| compose_answer
  collect_task_result -.->|"남은 작업 있음"| select_task
  load_context --> classify
  prepare_input -.->|"alarms"| S1
  prepare_input -.->|"status / trend / progress"| S2
  prepare_input -.->|"diagnose"| S3
  prepare_input -.->|"checklist"| S4
  prepare_input -.->|"qa / action / recall / pause / resume / clarify"| S5
  prepare_input -.->|"report"| S6
  prepare_input -.->|"task_error 있음"| collect_task_result
  recover_context --> resolve_targets
  resolve_targets --> prepare_input
  select_task --> recover_context
  compose_answer --> __end__
```

### `load_context` · 대화·권한·조회 시각 복원

기존 상태를 복원하고 알람 집계 시각을 조회 기준으로 삼음. 집계가 없으면 실제 시각 사용.

입력: 저장 State, 인증된 사용자 범위

출력: cases, workflow, unit_context, snapshot_at, read_cache

위치: `ai/src/skadi_ai/graph.py:39` · `load_context`

도구(내부 helper 포함): get_user_scope, summarize_unresolved_alarms

내부 조건 — `load_context`:

- L41: `scope_loader`

- L46: `exc.status in (401, 403)`

- L51: `poll.get('status') == 'SUCCESS'`

내부 조건 — `restore`:

- L33: `state.get('schema_version') != 3 and state.get('selected_equipment')`

- L54: `active in cases`

### `classify` · 이번 요청의 작업 계획

LLM이 의도·대상·기간·관측을 구조화. 스키마, 앞 작업 의존성, 사용자 원문 관측을 코드가 검증.

입력: 질문, 사건별 기록, 최근 8턴, 최근 표시 목록 16개, 대화 검색 결과, 화면 선택

출력: plan.tasks: 1–4개 작업

위치: `ai/src/skadi_ai/graph.py:61` · `classify`

도구(내부 helper 포함): 없음

내부 조건 — `plan_turn`:

- L82: `any((j >= i or j < 0 for j in task.depends_on))`

- L85: `observation.text not in state['question']`

### `select_task` · 작업 하나 선택

최대 4개 작업을 순차 처리. 대상·기간·결과는 각 작업에 귀속.

입력: plan, task_index

출력: task, intent, 작업별 임시 상태 초기화

위치: `ai/src/skadi_ai/graph.py:65` · `select_task`

도구(내부 helper 포함): 없음

내부 조건 — `select_task`:

- L87: `task['target_query']`

### `recover_context` · 이전 대화·목록 참조 복원

첫 번째는 다시 조회한 순위가 아니라 저장된 표시 순서로 해석. 오래된 메시지·목록은 동일 대화 기록에서 읽음.

입력: task.reference, cases, displayed_lists, memory_turns, history reader

출력: resolved_reference, 복원된 task / task_error

위치: `ai/src/skadi_ai/graph.py:91` · `recover_context`

도구(내부 helper 포함): 없음

내부 조건 — `recover_context`:

- L95: `task.get('case_id') and task['case_id'] not in cases`

- L97: `not ref`

- L99: `ref['kind'] == 'turn'`

- L117: `ref.get('list_id')`

- L119: `ref.get('message_id')`

- L129: `not lists`

- L139: `position is None and ref['kind'] in ('checklist', 'cause')`

- L143: `not position or position > len(listing['items'])`

- L146: `ref['kind'] in ('equipment', 'alarm')`

- L151: `listing.get('case_id') in cases`

- L153: `ref['kind'] == 'sensor'`

- L101: `ref.get('message_id') and history_reader`

- L111: `turn`

- L121: `not lists and history_reader`

- L137: `ref['occurrence'] == 'first'`

- L140: `listing.get('case_id') in cases`

- L103: `ref.get('position') and history_selector`

- L105: `ref['occurrence'] == 'first' and history_selector`

- L109: `turns`

- L110: `ref['occurrence'] == 'first'`

### `resolve_targets` · 실제 설비·범위 확정

권한 범위의 실제 카탈로그 조회. 정보 부족은 카탈로그를 준 LLM 보완 후 1회 재조회. 명시된 새 대상은 기존 사건보다 우선.

입력: task의 ID·조건·범위, 현재 사건, 화면 selection

출력: selected_equipment, task_subjects, workflow / 후보 목록·오류

위치: `ai/src/skadi_ai/graph.py:285` · `resolve_task`

도구(내부 helper 포함): resolve_equipment

내부 조건 — `resolve_task`:

- L289: `exc.status in (401, 403)`

내부 조건 — `resolve_targets`:

- L159: `s.get('task_error')`

- L163: `op in ('recall', 'clarify')`

- L165: `any((s['task_results'][j]['output'].get('kind') in ('error', 'clarify') for j in task['depends_on']))`

- L176: `cid in s['cases']`

- L179: `not target and s.get('selection') and (not task.get('reference')) and (not task.get('case_id'))`

- L187: `task.get('train_id')`

- L199: `op == 'alarms' and (not scoped)`

- L201: `scoped`

- L272: `op == 'alarms'`

- L279: `activated['active_case_id'] != s.get('active_case_id')`

- L204: `conditions`

- L215: `data.get('status') == 'missing_information'`

- L226: `data.get('status') not in (None, 'resolved') or not matches`

- L251: `selected`

- L239: `candidates`

- L256: `not matches`

- L263: `op == 'qa'`

- L228: `candidates`

- L230: `candidates`

- L233: `data.get('status') == 'not_found'`

내부 조건 — `activate`:

- L81: `state['task']['operation'] == 'progress' and current in cases`

- L83: `explicit in cases and cases[explicit]['equipment']['equip_id'] == equipment['equip_id']`

내부 조건 — `repair_target`:

- L119: `not result.query and (not predicates) and (not (task.get('unit_id') or task.get('unit_group_id') or task.get('train_id')))`

- L116: `condition.source not in source`

- L127: `conditions`

### `prepare_input` · 관측·정정 선반영

사용자 보고를 센서값과 구분해 저장. 보고서 요청에 관측 변경이 있으면 기존 후보를 먼저 재검토.

입력: 사용자 원문 관측, 기존 workflow

출력: workflow, diagnostic_events

위치: `ai/src/skadi_ai/graph.py:301` · `prepare_input`

도구(내부 helper 포함): get_document_evidence, get_equipment_status, get_related_assets, search_knowledge

내부 조건 — `prepare_input`:

- L302: `s.get('task_error') or not s.get('workflow') or (not s.get('selected_equipment'))`

- L305: `s['task']['operation'] == 'report' and patch['diagnostic_events'] and s['workflow'].get('candidates')`

내부 조건 — `apply_observations`:

- L120: `obs['text'] not in state['question']`

- L129: `obs.get('subject_query')`

- L140: `oid in ids`

- L142: `old and old.get('subject_id') != subject`

- L145: `not old and any((o.get('active') and o.get('subject_id') == subject and (o.get('text') == obs['text']) and (o.get('certainty') == obs['certainty']) and (o.get('action_at') == obs.get('action_at')) for o in rows))`

- L154: `old`

- L135: `len(matches) != 1`

- L161: `old['observation_id'] in claim.get('observation_ids', [])`

내부 조건 — `assess`:

- L177: `result.additional_search`

- L184: `not candidates and previous`

- L248: `not candidates`

- L155: `force or not cached`

- L193: `not old`

- L195: `old.get('assessment') != c['assessment']`

- L240: `source`

- L208: `old_position != position or evidence_signature(old) != evidence_signature(c)`

내부 조건 — `ground_candidates`:

- L80: `candidate.subject_id not in subjects`

- L106: `not claims`

- L86: `not chunk or ''.join(claim.quote.split()) not in ''.join(chunk['content'].split())`

- L88: `any((i not in known for i in claim.observation_ids))`

- L91: `not item['observation_ids'] or any((known[i].get('certainty') == 'uncertain' or known[i].get('subject_id') != candidate.subject_id for i in item['observation_ids']))`

- L102: `key in seen`

- L118: `prior`

내부 조건 — `retrieve`:

- L42: `expand and chunks and equipment`

- L39: `equipment`

내부 조건 — `source_link`:

- L31: `page`

- L32: `page`

### `POST` · 필요한 진행 상태 갱신

사건과 관측이 있을 때만 update_progress 호출. 사용자 체크, 수행 보고, 센서 검증을 구분. 이 노드 자체는 별도 서브그래프가 아님.

입력: 오류 여부, workflow, task.observations

출력: workflow, checklist, task_output.next_step 등

위치: `ai/src/skadi_ai/graph.py:335` · `post`

도구(내부 helper 포함): get_action_checklist, update_action_checklist

내부 조건 — `post`:

- L336: `s.get('task_error')`

- L338: `s.get('workflow') and s['task'].get('observations')`

- L342: `exc.status in (401, 403)`

내부 조건 — `update_progress`:

- L18: `listing.get('kind') == 'checklist'`

- L33: `not check`

- L38: `latest.get('equip_id') == case['equipment']['equip_id']`

- L116: `history_index is None`

- L120: `patches and history_index is None`

- L135: `patches`

- L146: `unknown`

- L152: `blocked`

- L156: `held`

- L158: `pending and case.get('phase') != 'paused' and (patches or not observations)`

- L20: `not check or wanted != {i['item_id'] for i in check['items']}`

- L81: `not item or not obs`

- L83: `match.outcome == 'reported_done' and obs['certainty'] != 'reported'`

- L85: `match.outcome == 'held'`

- L109: `item.get('proof_ids') and (not all((p in active for p in item['proof_ids'])))`

- L136: `history_index is not None`

- L141: `observations`

- L41: `old and item.get('case_id') == s['active_case_id']`

- L87: `match.outcome == 'retracted'`

- L22: `wanted == {i['item_id'] for i in previous['items']}`

- L42: `old.get('done') != item['done']`

- L93: `item.get('verification_kind') == 'user'`

- L47: `item['done']`

- L47: `old.get('verification_kind') == 'user'`

내부 조건 — `dependency_status`:

- L190: `len(by_id) != len(rows)`

- L196: `key not in by_id`

- L198: `key in visiting`

- L200: `key in visited`

- L214: `row.get('status') != 'held'`

- L215: `blocked`

- L215: `row.get('done')`

내부 조건 — `source_link`:

- L31: `page`

- L32: `page`

### `collect_task_result` · 작업 결과·목록·사건 저장

오류도 해당 작업 결과로 보존. 남은 작업이면 select_task로 돌아가고, 모두 끝나면 답변 합성.

입력: task_output, workflow, links, citations, charts

출력: task_results, cases, displayed_lists, 다음 task_index

위치: `ai/src/skadi_ai/graph.py:362` · `collect`

도구(내부 helper 포함): 없음

내부 조건 — `collect`:

- L364: `s.get('task_error') and (not out.get('text'))`

- L368: `case and s.get('active_case_id') in cases and (s['task']['operation'] != 'alarms')`

- L378: `out.get('listing')`

- L369: `out.get('kind') == 'telemetry'`

### `compose_answer` · 답변·카드·출처 합성

코드가 만든 사실 카드와 LLM 설명을 합침. 출처 ID를 검증하고 생성 실패 시 확인된 결과 보존. 최근 30턴을 State에 유지.

입력: 모든 task_results, 질문, snapshot_at

출력: answer, links, citations, charts, memory_turns

위치: `ai/src/skadi_ai/graph.py:398` · `answer`

도구(내부 helper 포함): 없음

내부 조건 — `compose`:

- L55: `any((r['output'].get('kind') not in ('recall', 'pause', 'resume', 'clarify', 'error', 'checklist') for r in results))`

- L79: `prose and prose.introduction`

- L88: `prose`

- L93: `not pieces`

- L84: `text`

- L86: `output.get('next_step')`

- L89: `prose.explanation`

- L91: `prose.next_action`

- L74: `set(prose.chunk_ids) - known`

- L97: `not error`

### `S1` · S1 · 알람 확인

guarded() 래퍼에서 해당 compiled graph를 호출. 인증 실패는 전파하고, 업무 오류는 작업 결과로 보존.

입력: 확정된 작업·대상·사건 State

출력: 하위 그래프 State patch / task_error

위치: `ai/src/skadi_ai/graph.py:315` · `run`

도구(내부 helper 포함): summarize_unresolved_alarms

내부 조건 — `run`:

- L316: `s.get('task_error')`

- L321: `exc.status in (401, 403)`

### `S2` · S2 · 상태·추이·수행 보고

guarded() 래퍼에서 해당 compiled graph를 호출. 인증 실패는 전파하고, 업무 오류는 작업 결과로 보존.

입력: 확정된 작업·대상·사건 State

출력: 하위 그래프 State patch / task_error

위치: `ai/src/skadi_ai/graph.py:315` · `run`

도구(내부 helper 포함): analyze_sensor_trend, get_equipment_status

내부 조건 — `run`:

- L316: `s.get('task_error')`

- L321: `exc.status in (401, 403)`

### `S3` · S3 · 원인 후보

guarded() 래퍼에서 해당 compiled graph를 호출. 인증 실패는 전파하고, 업무 오류는 작업 결과로 보존.

입력: 확정된 작업·대상·사건 State

출력: 하위 그래프 State patch / task_error

위치: `ai/src/skadi_ai/graph.py:315` · `run`

도구(내부 helper 포함): get_document_evidence, get_equipment_status, get_related_assets, search_knowledge

내부 조건 — `run`:

- L316: `s.get('task_error')`

- L321: `exc.status in (401, 403)`

### `S4` · S4 · 점검·조치 체크리스트

guarded() 래퍼에서 해당 compiled graph를 호출. 인증 실패는 전파하고, 업무 오류는 작업 결과로 보존.

입력: 확정된 작업·대상·사건 State

출력: 하위 그래프 State patch / task_error

위치: `ai/src/skadi_ai/graph.py:315` · `run`

도구(내부 helper 포함): get_action_checklist, get_document_evidence, get_equipment_status, save_action_checklist, search_knowledge

내부 조건 — `run`:

- L316: `s.get('task_error')`

- L321: `exc.status in (401, 403)`

### `S5` · S5 · 설비 질의응답

guarded() 래퍼에서 해당 compiled graph를 호출. 인증 실패는 전파하고, 업무 오류는 작업 결과로 보존.

입력: 확정된 작업·대상·사건 State

출력: 하위 그래프 State patch / task_error

위치: `ai/src/skadi_ai/graph.py:315` · `run`

도구(내부 helper 포함): get_document_evidence, get_equipment_status, get_related_assets, search_knowledge

내부 조건 — `run`:

- L316: `s.get('task_error')`

- L321: `exc.status in (401, 403)`

### `S6` · S6 · 보고서 초안

guarded() 래퍼에서 해당 compiled graph를 호출. 인증 실패는 전파하고, 업무 오류는 작업 결과로 보존.

입력: 확정된 작업·대상·사건 State

출력: 하위 그래프 State patch / task_error

위치: `ai/src/skadi_ai/graph.py:315` · `run`

도구(내부 helper 포함): get_report_draft, save_report_draft

내부 조건 — `run`:

- L316: `s.get('task_error')`

- L321: `exc.status in (401, 403)`


## S1 · 알람 확인

```mermaid
flowchart TD
  __start__["__start__ · START"]
  read_ranked_alarms["read_ranked_alarms · 알람 순위·요청 개수 적용"]
  __end__["__end__ · END"]
  __start__ --> read_ranked_alarms
  read_ranked_alarms --> __end__
```

### `read_ranked_alarms` · 알람 순위·요청 개수 적용

백엔드 순위를 사용. 기본 최대 5대, 명시한 개수 반영. 총 개수는 개별 알람 건수가 아닌 알람 설비 대수.

입력: task_subjects, unit/group, limit, offset

출력: 설비 대수·목록·첫 추천, displayed list, 설비 링크

위치: `ai/src/skadi_ai/subgraphs/alarms.py:11` · `read`

도구(내부 helper 포함): summarize_unresolved_alarms

내부 조건 — `read`:

- L35: `shown`

- L37: `not rows`

- L18: `state.get('target_resolution', {}).get('filtered')`


## S2 · 상태·추이·수행 보고

```mermaid
flowchart TD
  __start__["__start__ · START"]
  select_tags["select_tags · 조회할 센서 선택"]
  read_and_analyze_series["read_and_analyze_series · 현재·요청 기간·7일 비교"]
  __end__["__end__ · END"]
  __start__ --> select_tags
  select_tags --> read_and_analyze_series
  read_and_analyze_series --> __end__
```

### `select_tags` · 조회할 센서 선택

문제·전부·특정·문맥 센서를 구분. 수행 보고만 있고 센서 요청이 없으면 조회를 생략하는 경로가 있음.

입력: 설비 목록, sensor_scope, sensor_queries, 관측

출력: status_context, selected_tags / task_output

위치: `ai/src/skadi_ai/subgraphs/telemetry.py:44` · `select_tags`

도구(내부 helper 포함): get_equipment_status

내부 조건 — `select_tags`:

- L46: `task['operation'] == 'progress' and task['sensor_scope'] == 'context' and (not task['sensor_queries'])`

- L61: `requested`

- L77: `ids - {t['tag_id'] for t in tags}`

- L81: `task['sensor_scope'] == 'all' or task['operation'] == 'progress'`

- L84: `task['sensor_scope'] == 'abnormal'`

- L100: `len(selected) == 1`

- L101: `details`

### `read_and_analyze_series` · 현재·요청 기간·7일 비교

기본은 알람 1시간 전부터 조회 기준까지, 알람 시각 없으면 최근 1시간. 사용자 기간은 별도 추이. 현재 진행과 7일 대비를 섞지 않음. 태그 하나 실패해도 나머지 유지.

입력: selected_tags, snapshot_at, 알람 시작, 명시 기간

출력: 고정 센서 카드, charts, 오류 목록

위치: `ai/src/skadi_ai/subgraphs/telemetry.py:110` · `read_series`

도구(내부 helper 포함): analyze_sensor_trend

내부 조건 — `read_series`:

- L111: `s['task_output'].get('kind') == 'progress'`

- L119: `onset`

- L122: `task.get('before_alarm_minutes') is not None and onset`

- L126: `task.get('end')`

- L128: `task.get('period_hours')`

- L130: `task.get('start')`

- L241: `missing`

- L243: `not cards and (not missing) and (not errors)`

- L247: `len(cards) > 1`

- L145: `timestamp(end) != timestamp(s['snapshot_at']) or start != current_start`

- L163: `baseline['adequate'] and current is not None and (mean is not None)`

- L208: `value is not None`

- L209: `value is not None`

- L290: `task['operation'] == 'trend'`

- L154: `exc.status in (401, 403)`

- L172: `difference is not None and mean`

- L175: `difference is not None and mean`

- L229: `c['difference'] is not None`

- L250: `same`

- L222: `'first' in m`

- L270: `comparable and 'delta' in lm and ('delta' in rm)`

- L273: `li and ri`

내부 조건 — `timestamp`:

- L18: `dt.tzinfo is None`

내부 조건 — `trend_metrics`:

- L22: `len(valid) < 3`

- L31: `delta > 0`

- L31: `delta < 0`


## S3 · 원인 후보

```mermaid
flowchart TD
  __start__["__start__ · START"]
  retrieve_and_compare_causes["retrieve_and_compare_causes · 원인 검색·비교·후보 갱신"]
  __end__["__end__ · END"]
  __start__ --> retrieve_and_compare_causes
  retrieve_and_compare_causes --> __end__
```

### `retrieve_and_compare_causes` · 원인 검색·비교·후보 갱신

문서 검색과 후보 비교 후 인용·관측 연결 검증. 최대 5개. additional_search 요청이 있을 때만 추가 검색·재평가 1회.

입력: 현재 센서, 관련 부품, 관측, 기존 후보

출력: workflow.candidates, candidate_history, 근거·변경 이유

위치: `ai/src/skadi_ai/subgraphs/diagnosis.py:275` · `run`

도구(내부 helper 포함): get_document_evidence, get_equipment_status, get_related_assets, search_knowledge

내부 조건 — `assess`:

- L177: `result.additional_search`

- L184: `not candidates and previous`

- L248: `not candidates`

- L155: `force or not cached`

- L193: `not old`

- L195: `old.get('assessment') != c['assessment']`

- L240: `source`

- L208: `old_position != position or evidence_signature(old) != evidence_signature(c)`

내부 조건 — `ground_candidates`:

- L80: `candidate.subject_id not in subjects`

- L106: `not claims`

- L86: `not chunk or ''.join(claim.quote.split()) not in ''.join(chunk['content'].split())`

- L88: `any((i not in known for i in claim.observation_ids))`

- L91: `not item['observation_ids'] or any((known[i].get('certainty') == 'uncertain' or known[i].get('subject_id') != candidate.subject_id for i in item['observation_ids']))`

- L102: `key in seen`

- L118: `prior`

내부 조건 — `retrieve`:

- L42: `expand and chunks and equipment`

- L39: `equipment`

내부 조건 — `source_link`:

- L31: `page`

- L32: `page`


## S4 · 점검·조치 체크리스트

```mermaid
flowchart TD
  __start__["__start__ · START"]
  retrieve_action_sources["retrieve_action_sources · 수행 절차 근거 수집"]
  generate_review_repair["generate_review_repair · 행동 생성·검토·부분 재시도"]
  arrange_prerequisites["arrange_prerequisites · 항목 이유·순서·필수 선행 조건"]
  save_checklist["save_checklist · 체크리스트 저장·답변 구성"]
  __end__["__end__ · END"]
  __start__ --> retrieve_action_sources
  arrange_prerequisites --> save_checklist
  generate_review_repair --> arrange_prerequisites
  retrieve_action_sources --> generate_review_repair
  save_checklist --> __end__
```

### `retrieve_action_sources` · 수행 절차 근거 수집

원인 설명만 복사하지 않고 수행 방법·조건을 검색. 선택 문서의 추가 청크도 조회.

입력: 질문, 선택한 원인, 현재 설비

출력: status_context, evidence, diagnosis_context

위치: `ai/src/skadi_ai/subgraphs/checklist.py:16` · `sources`

도구(내부 helper 포함): get_document_evidence, get_equipment_status, search_knowledge

내부 조건 — `sources`:

- L25: `selected_cause.get('candidate_id')`

내부 조건 — `retrieve`:

- L42: `expand and chunks and equipment`

- L39: `equipment`

### `generate_review_repair` · 행동 생성·검토·부분 재시도

기존 compat.s4_ground 재사용. 출처·의미 검토에서 탈락한 항목만 1회 보완. 통과 항목은 재생성하지 않음.

입력: 근거 청크, 질문, 진단 문맥, 현재 상태

출력: stage_result.checklist_items, checklist_validation

위치: `ai/src/skadi_ai/subgraphs/checklist.py:46` · `generate`

도구(내부 helper 포함): get_document_evidence

내부 조건 — `s4_ground`:

- L853: `s['intent']['operation'] == 'checklist'`

- L914: `s['intent']['operation'] == 'reassess'`

- L916: `s['intent']['operation'] in RANKING_OPERATIONS`

- L951: `not s['evidence']`

- L968: `not candidates`

- L855: `context.get('equip_id') != s['selected_equipment']['equip_id']`

- L877: `issues`

- L890: `not items`

- L917: `s['answer']`

- L980: `c['chunk_id'] in used`

- L895: `not final_items`

- L884: `n in repaired and n not in retry_issues`

내부 조건 — `rank_candidates`:

- L304: `len(rows) == 1`

- L306: `rows[0]['key'] == rows[1]['key']`

- L238: `cond['expect'] == 'ABNORMAL' and (cond['sensor_type'], cond['refutes'], cond['exclusive']) in directed`

- L244: `key in placed`

- L247: `verdict == 'neutral'`

- L308: `not rows[0]['support']`

- L315: `verdict == 'ranked'`

- L265: `part is None or (obs['id'], m['relation']) in counted`

- L268: `m['relation'] == 'supports'`

내부 조건 — `evidence_parts`:

- L162: `row['source_type'] == 'case'`

- L164: `AFTER_ACTION in part['content'].split('\n', 1)[0]`

- L166: `part['chunk_id'] not in seen`

내부 조건 — `judge`:

- L129: `not same`

- L133: `expected in {'HIGH', 'LOW'}`

- L140: `matches and condition.get('exclusive') and (expected != 'NORMAL')`

- L143: `condition.get('refutes')`

- L145: `matches`

- L146: `matches`

내부 조건 — `extract_conditions`:

- L77: `not sentence`

- L80: `any((i != equip_id for i in EQUIPMENT_ID.findall(sentence)))`

- L90: `NEGATED.search(window)`

- L85: `not SUB_POINT.search(sentence[:m.start()][-8:])`

- L92: `ABNORMAL.search(window)`

- L105: `len(directions) == 1`

- L107: `NORMAL.search(window)`

- L89: `i + 1 < len(hits)`

- L97: `(bound == '상한' or bound.endswith('high')) and crossing['relation'] == '초과'`

- L101: `(bound == '하한' or bound.endswith('low')) and crossing['relation'] == '미만'`

내부 조건 — `reassess_ground`:

- L630: `s['answer']`

- L636: `stage.get('fresh')`

- L749: `set(all_ids) != set(context['chunk_ids'])`

- L638: `base.get('answer') or not base.get('diagnosis_context')`

- L668: `text in known or any((o['text'] == text for o in new_obs))`

- L682: `decided`

- L710: `m['relation'] != 'supports' or m['chunk_id'] in covered or (not row)`

- L715: `heading and keyword and (keyword not in label)`

- L718: `not label or len(used_ids | {m['chunk_id']}) > 8`

- L733: `same and len(same['chunk_ids']) < 5`

- L684: `conflict`

- L685: `conflict`

- L713: `heading`

- L735: `not same and len(candidates) < 5`

내부 조건 — `excerpt_pool`:

- L174: `pool is not None`

- L177: `'\n' in part['content']`

- L180: `text and (part['chunk_id'], text) not in known`

내부 조건 — `compare_rankings`:

- L459: `r['cause'] not in old`

- L475: `r['key'] != prev['key']`

내부 조건 — `evidence_parts`:

- L162: `row['source_type'] == 'case'`

- L164: `AFTER_ACTION in part['content'].split('\n', 1)[0]`

- L166: `part['chunk_id'] not in seen`

내부 조건 — `judge`:

- L129: `not same`

- L133: `expected in {'HIGH', 'LOW'}`

- L140: `matches and condition.get('exclusive') and (expected != 'NORMAL')`

- L143: `condition.get('refutes')`

- L145: `matches`

- L146: `matches`

내부 조건 — `excerpt_pool`:

- L174: `pool is not None`

- L177: `'\n' in part['content']`

- L180: `text and (part['chunk_id'], text) not in known`

내부 조건 — `extract_conditions`:

- L77: `not sentence`

- L80: `any((i != equip_id for i in EQUIPMENT_ID.findall(sentence)))`

- L90: `NEGATED.search(window)`

- L85: `not SUB_POINT.search(sentence[:m.start()][-8:])`

- L92: `ABNORMAL.search(window)`

- L105: `len(directions) == 1`

- L107: `NORMAL.search(window)`

- L89: `i + 1 < len(hits)`

- L97: `(bound == '상한' or bound.endswith('high')) and crossing['relation'] == '초과'`

- L101: `(bound == '하한' or bound.endswith('low')) and crossing['relation'] == '미만'`

내부 조건 — `checklist_exclusions`:

- L36: `not excluded`

### `arrange_prerequisites` · 항목 이유·순서·필수 선행 조건

원문에 명시된 필수 선행 조건만 연결. 추천 순서를 필수 조건으로 만들지 않음. 조치가 불완전하면 보류 안내.

입력: 검증된 행동 항목, 근거, 제외 항목

출력: task_output.items, checklist_id

위치: `ai/src/skadi_ai/subgraphs/checklist.py:49` · `arrange`

도구(내부 helper 포함): 없음

내부 조건 — `arrange`:

- L51: `not items`

- L91: `len(meta) != len(items) or set(meta) != set(range(1, len(items) + 1))`

- L132: `excluded and s['task']['checklist_kind'] == 'action'`

- L101: `duplicate and duplicate < n`

- L112: `canonical[n] != n`

- L103: `(a['chunk_id'], a['source_quote']) == (b['chunk_id'], b['source_quote'])`

- L104: `(meta[n].verification, meta[n].requires_shutdown) == (meta[duplicate].verification, meta[duplicate].requires_shutdown) and set(meta[n].prerequisites) == set(meta[duplicate].prerequisites)`

- L123: `m.verification == 'sensor'`

내부 조건 — `dependency_status`:

- L190: `len(by_id) != len(rows)`

- L196: `key not in by_id`

- L198: `key in visiting`

- L200: `key in visited`

- L214: `row.get('status') != 'held'`

- L215: `blocked`

- L215: `row.get('done')`

### `save_checklist` · 체크리스트 저장·답변 구성

검증된 항목이 있을 때만 저장. 이전 사건별 체크리스트 이력 유지. 보류 안내가 화면의 체크박스를 비활성화하지 않음.

입력: 구조화된 항목, 사건 ID, 현재 저장본 revision

출력: workflow.checklist, checklist, 이유·출처·목록

위치: `ai/src/skadi_ai/subgraphs/checklist.py:147` · `save`

도구(내부 helper 포함): get_action_checklist, save_action_checklist

내부 조건 — `save`:

- L149: `not output.get('items')`

- L170: `case.get('checklist')`

- L179: `output.get('excluded')`

- L207: `output.get('excluded')`

- L209: `s['task']['checklist_kind'] == 'action' and (not output.get('excluded'))`

- L173: `s['task']['checklist_kind'] == 'action'`

- L190: `item.get('group') != group`

- L175: `s['task']['checklist_kind'] == 'action'`

- L183: `s['task']['checklist_kind'] == 'action'`

- L195: `item.get('status') in ('held', 'blocked')`

- L194: `item['done']`

내부 조건 — `source_link`:

- L31: `page`

- L32: `page`


## S5 · 설비 질의응답

```mermaid
flowchart TD
  __start__["__start__ · START"]
  retrieve_or_reassess["retrieve_or_reassess · 질의응답·회상·조치·사건 제어"]
  __end__["__end__ · END"]
  __start__ --> retrieve_or_reassess
  retrieve_or_reassess --> __end__
```

### `retrieve_or_reassess` · 질의응답·회상·조치·사건 제어

recall·pause·resume·clarify는 직접 처리. 새 관측+원인 검토 중+기존 후보가 있을 때만 후보 재검토. action이면 절차 근거와 관련 설비 조회.

입력: operation, workflow, 새 관측, 선택 원인

출력: 문서 답변 자료 / 후보 변화 / 회상 / 사건 상태

위치: `ai/src/skadi_ai/subgraphs/equipment_qa.py:14` · `answer`

도구(내부 helper 포함): get_document_evidence, get_equipment_status, get_related_assets, search_knowledge

내부 조건 — `answer`:

- L18: `operation == 'recall'`

- L33: `operation in ('pause', 'resume')`

- L59: `operation == 'clarify'`

- L72: `new_observation and case.get('phase') == 'investigating' and case.get('candidates')`

- L86: `operation == 'action'`

- L90: `changes`

- L34: `not case`

- L46: `operation == 'pause'`

- L82: `operation == 'action' and s.get('selected_equipment')`

- L42: `operation == 'pause'`

- L77: `selected_cause`

- L100: `operation == 'action'`

- L23: `turn.get('question')`

- L53: `operation == 'pause'`

내부 조건 — `assess`:

- L177: `result.additional_search`

- L184: `not candidates and previous`

- L248: `not candidates`

- L155: `force or not cached`

- L193: `not old`

- L195: `old.get('assessment') != c['assessment']`

- L240: `source`

- L208: `old_position != position or evidence_signature(old) != evidence_signature(c)`

내부 조건 — `ground_candidates`:

- L80: `candidate.subject_id not in subjects`

- L106: `not claims`

- L86: `not chunk or ''.join(claim.quote.split()) not in ''.join(chunk['content'].split())`

- L88: `any((i not in known for i in claim.observation_ids))`

- L91: `not item['observation_ids'] or any((known[i].get('certainty') == 'uncertain' or known[i].get('subject_id') != candidate.subject_id for i in item['observation_ids']))`

- L102: `key in seen`

- L118: `prior`

내부 조건 — `retrieve`:

- L42: `expand and chunks and equipment`

- L39: `equipment`

내부 조건 — `source_link`:

- L31: `page`

- L32: `page`


## S6 · 보고서 초안

```mermaid
flowchart TD
  __start__["__start__ · START"]
  validate_and_save_draft["validate_and_save_draft · 보고서 조회 또는 초안 저장"]
  __end__["__end__ · END"]
  __start__ --> validate_and_save_draft
  validate_and_save_draft --> __end__
```

### `validate_and_save_draft` · 보고서 조회 또는 초안 저장

read는 기존 보고서 조회. create는 실제 수행 보고가 있어야 초안 저장. 최종 제출·알람 해제는 하지 않음.

입력: report_mode, 실제 수행 관측, 후보·근거·체크리스트

출력: report_context, 초안 링크 / 추가 정보 요청

위치: `ai/src/skadi_ai/subgraphs/report.py:13` · `draft`

도구(내부 helper 포함): get_report_draft, save_report_draft

내부 조건 — `draft`:

- L15: `s['task'].get('report_mode') == 'read'`

- L33: `not actions`

- L17: `not rid`


## 기억과 범위

- **사건별 기억**: cases[case_id]에 설비·phase·관측·후보·체크리스트·보고서를 유지. 현재 사건은 active_case_id와 workflow로 선택.

- **순번은 표시 목록 기준**: displayed_lists에 list_id, message_id, kind, items를 보존. 첫 번째라는 표현은 LLM이 Reference로 해석하고 코드가 실제 항목을 찾음.

- **최근 대화와 오래된 기록**: State의 memory_turns는 최근 30턴, 계획 모델에는 최근 8턴·목록 16개를 전달. conversation_context와 history_reader/selector로 같은 대화의 이전 기록을 보충.

- **관측 정정**: 원문 부분 문자열, 대상, 확실성, 시각을 저장. replaces_id로 이전 보고를 비활성화하고 그 보고를 사용한 판단을 재검토.

- **의도와 단계 분리**: operation은 이번 요청, workflow.phase는 사건 진행. 보류 중에도 질문에는 답하며, 매 턴 원인 재검색을 강제하지 않음.

- **기억의 한계**: 아무리 오래된 모든 발화를 매번 모델에 넣는 구조는 아님. 과거 대화 검색과 참조 해석이 실패하면 정확한 대상을 되물어야 함.

- **체크 조작은 사용자에게**: AI의 held/blocked와 필수 선행 조건은 안내·판단 정보. 체크박스 강제 비활성화와 보고서 버튼 추가 잠금은 제거한 상태.

- **최종 validate 노드는 없음**: 계획·검색 대상·인용·행동·진행 상태를 해당 함수에서 검증. 그래프 끝에 별도 검수 노드가 있는 것처럼 그리지 않음.

- **완료와 정상 확인은 다름**: 사용자 수행 보고와 센서 검증을 구분. 정책·시각·행동 이후 데이터가 부족하면 sensor_verified로 단정하지 않음.

- **차트는 현재 응답 이벤트**: 차트 이벤트를 기존 패널에 전달. 화면 새로고침 뒤 동일 차트를 복원하는 영속화까지 완료했다고 표시하지 않음.

- **API와 DB의 경계**: selection 전달, 체크 메타데이터, 출처 페이지 nullable, 차트 표시 등 AI 연동만 변경. DB 스키마·시드·인프라 변경 없음.

- **재생의 검증 범위**: 실제 PR 그래프를 실행한 합성 테스트 12턴. 모델·도구는 대역이므로 실모델 품질이나 운영 DB·검색 품질을 입증하는 결과는 아님.


## 실제 State 선언 · 일부는 호환 경로 전용

| 필드 | 타입 | 분류 |

|---|---|---|

| `schema_version` | int | 같은 대화의 사건 기억 |

| `plan` | Json | 작업별 임시 상태 |

| `task` | Json | 작업별 임시 상태 |

| `task_index` | int | 작업별 임시 상태 |

| `task_results` | list[Json] | 작업별 임시 상태 |

| `cases` | Json | 같은 대화의 사건 기억 |

| `active_case_id` | str  /  None | 같은 대화의 사건 기억 |

| `workflow` | Json | 같은 대화의 사건 기억 |

| `displayed_lists` | list[Json] | 같은 대화의 사건 기억 |

| `pending_requests` | list[Json] | 같은 대화의 사건 기억 |

| `observations` | list[Json] | 같은 대화의 사건 기억 |

| `selected_tags` | list[Json] | 이번 입력·대상 |

| `charts` | list[Json] | 근거·응답·UI |

| `selection` | Json  /  None | 이번 입력·대상 |

| `snapshot_at` | str | 이번 입력·대상 |

| `wall_clock_at` | str | 이번 입력·대상 |

| `task_input` | Json | 작업별 임시 상태 |

| `task_output` | Json | 작업별 임시 상태 |

| `task_error` | Json  /  None | 작업별 임시 상태 |

| `facts` | Json | 작업별 임시 상태 |

| `diagnostic_events` | list[Json] | 작업별 임시 상태 |

| `memory_turns` | list[Json] | 같은 대화의 사건 기억 |

| `task_subjects` | list[Json] | 작업별 임시 상태 |

| `related_assets` | Json | 작업별 임시 상태 |

| `resolved_reference` | Json  /  None | 작업별 임시 상태 |

| `evidence_cache` | Json | 작업별 임시 상태 |

| `read_cache` | Json | 작업별 임시 상태 |

| `unit_context` | Json | 이번 입력·대상 |

| `session_id` | str | 같은 대화의 사건 기억 |

| `message_id` | str | 이번 입력·대상 |

| `question` | str | 이번 입력·대상 |

| `intent` | Json | 작업별 임시 상태 |

| `selected_equipment` | Json  /  None | 이번 입력·대상 |

| `selected_tag` | Json  /  None | 이번 입력·대상 |

| `pending` | Json  /  None | 호환 경로의 선언 필드 |

| `status_context` | Json  /  None | 근거·응답·UI |

| `trend_context` | Json  /  None | 근거·응답·UI |

| `diagnosis_context` | Json  /  None | 근거·응답·UI |

| `action_completion` | Json  /  None | 근거·응답·UI |

| `report_context` | Json  /  None | 근거·응답·UI |

| `evidence` | list[Json] | 근거·응답·UI |

| `checklist` | Json  /  None | 근거·응답·UI |

| `answer` | str | 근거·응답·UI |

| `links` | list[Json] | 근거·응답·UI |

| `citations` | list[Json] | 근거·응답·UI |

| `followups` | list[str] | 근거·응답·UI |

| `stage_result` | Json | 근거·응답·UI |

| `trace` | list[str] | 근거·응답·UI |

| `conversation_context` | Json | 같은 대화의 사건 기억 |

| `conversation_summary` | list[Json] | 같은 대화의 사건 기억 |

| `displayed_candidates` | Json  /  None | 호환 경로의 선언 필드 |

| `reference_error` | str  /  None | 호환 경로의 선언 필드 |

| `recalled_turn` | Json  /  None | 호환 경로의 선언 필드 |

| `task_executed` | bool | 호환 경로의 선언 필드 |

| `comparison_context` | Json  /  None | 호환 경로의 선언 필드 |

| `response_context` | Json | 근거·응답·UI |

| `answer_generation` | Json | 근거·응답·UI |

| `target_resolution` | Json | 작업별 임시 상태 |

| `rank_reference` | Json  /  None | 호환 경로의 선언 필드 |

| `previous_intent` | Json  /  None | 호환 경로의 선언 필드 |

| `correction_context` | Json  /  None | 호환 경로의 선언 필드 |


## MCP 도구

### `get_user_scope` · 사용자 담당 범위

```json
[]
```

unit_groups 안에 실제 그룹·유닛 ID/이름. 전체 설비 목록을 프롬프트에 넣지 않음.

위치: `ai/src/skadi_ai/mcp_server.py:46`

### `resolve_equipment` · 설비 이름·별명·조건 검색

```json
[
  {
    "name": "query",
    "type": "str",
    "default": null
  },
  {
    "name": "conditions",
    "type": "list[dict] | None",
    "default": "None"
  },
  {
    "name": "many",
    "type": "bool",
    "default": "False"
  },
  {
    "name": "unit_id",
    "type": "str | None",
    "default": "None"
  },
  {
    "name": "unit_group_id",
    "type": "str | None",
    "default": "None"
  },
  {
    "name": "include_metadata",
    "type": "bool",
    "default": "False"
  }
]
```

실제 설비 후보, 확정 결과 또는 부족·충돌 정보. include_metadata 옵션에 따라 모양이 달라짐.

위치: `ai/src/skadi_ai/mcp_server.py:51`

### `list_equipment_tags` · 설비 센서 목록

```json
[
  {
    "name": "equip_id",
    "type": "str",
    "default": null
  },
  {
    "name": "include_metadata",
    "type": "bool",
    "default": "False"
  }
]
```

등록된 태그 목록. 등록 도구지만 v3 주요 경로는 get_equipment_status의 태그를 사용.

위치: `ai/src/skadi_ai/mcp_server.py:66`

### `get_equipment_status` · 설비 현재 센서 조회

```json
[
  {
    "name": "equip_id",
    "type": "str",
    "default": null
  },
  {
    "name": "include_metadata",
    "type": "bool",
    "default": "False"
  }
]
```

설비 정보, tags의 측정값·단위·시각·판정. include_metadata이면 위치·검증 정책 등 추가.

위치: `ai/src/skadi_ai/mcp_server.py:72`

### `summarize_unresolved_alarms` · 미해결 알람 우선순위

```json
[
  {
    "name": "unit_id",
    "type": "str | None",
    "default": "None"
  },
  {
    "name": "unit_group_id",
    "type": "str | None",
    "default": "None"
  },
  {
    "name": "equip_ids",
    "type": "list[str] | None",
    "default": "None"
  },
  {
    "name": "conditions",
    "type": "list[dict] | None",
    "default": "None"
  }
]
```

rows: 설비별 순위·점수·센서, last_poll: 집계 상태·기간. LLM이 점수를 계산하지 않음.

위치: `ai/src/skadi_ai/mcp_server.py:78`

### `analyze_sensor_trend` · 센서 기간 조회·통계

```json
[
  {
    "name": "tag_id",
    "type": "str",
    "default": null
  },
  {
    "name": "end",
    "type": "str",
    "default": null
  },
  {
    "name": "hours",
    "type": "float",
    "default": "12"
  },
  {
    "name": "start",
    "type": "str | None",
    "default": "None"
  },
  {
    "name": "with_statistics",
    "type": "bool",
    "default": "False"
  }
]
```

from/to/points와 선택적 통계. with_statistics이면 진행·7일 평균·샘플 충족 여부 계산에 필요한 값.

위치: `ai/src/skadi_ai/mcp_server.py:91`

### `get_abnormal_interval_detail` · 이상 구간 상세

```json
[
  {
    "name": "tag_id",
    "type": "str",
    "default": null
  },
  {
    "name": "interval_id",
    "type": "str",
    "default": null
  }
]
```

태그·구간 상세. 등록 도구이며 현재 S2에서는 analyze_sensor_trend 중심으로 처리.

위치: `ai/src/skadi_ai/mcp_server.py:102`

### `search_knowledge` · 적용 문서 검색

```json
[
  {
    "name": "equip_id",
    "type": "str | None",
    "default": null
  },
  {
    "name": "query",
    "type": "str",
    "default": null
  }
]
```

chunks: 검색된 근거 텍스트와 문서·청크 ID, 출처 유형, 페이지. 검색 품질은 별도 RAG 구현 담당.

위치: `ai/src/skadi_ai/mcp_server.py:106`

### `get_document_evidence` · 선택 근거·같은 문서 재조회

```json
[
  {
    "name": "equip_id",
    "type": "str",
    "default": null
  },
  {
    "name": "chunk_ids",
    "type": "list[str]",
    "default": null
  },
  {
    "name": "expand_documents",
    "type": "bool",
    "default": "False"
  }
]
```

선택 청크와 document_chunks. expand_documents=True일 때 문서 내 근거 확장.

위치: `ai/src/skadi_ai/mcp_server.py:110`

### `get_related_assets` · 트레인·부품·예비 관계

```json
[
  {
    "name": "equip_id",
    "type": "str",
    "default": null
  }
]
```

실제 관련 설비와 예비 관계. 존재하는 예비기와 지금 사용 가능한 예비기는 다름.

위치: `ai/src/skadi_ai/mcp_server.py:116`

### `get_action_checklist` · 저장된 체크리스트 조회

```json
[
  {
    "name": "session_id",
    "type": "str",
    "default": null
  }
]
```

items와 저장된 체크 상태. AI 사건 기록과 DB 표시본을 대조.

위치: `ai/src/skadi_ai/mcp_server.py:120`

### `update_action_checklist` · 항목 진행 상태 갱신

```json
[
  {
    "name": "session_id",
    "type": "str",
    "default": null
  },
  {
    "name": "message_id",
    "type": "str",
    "default": null
  },
  {
    "name": "case_id",
    "type": "str",
    "default": null
  },
  {
    "name": "expected_revision",
    "type": "str",
    "default": null
  },
  {
    "name": "patches",
    "type": "list[dict]",
    "default": null
  }
]
```

case_id·expected_revision으로 충돌 확인 후 patches 적용. 실제 제어 명령 아님.

위치: `ai/src/skadi_ai/mcp_server.py:124`

### `get_report_draft` · 기존 보고서 조회

```json
[
  {
    "name": "report_id",
    "type": "str",
    "default": null
  }
]
```

report_id에 해당하는 보고서 내용·상태.

위치: `ai/src/skadi_ai/mcp_server.py:137`

### `save_action_checklist` · 체크리스트 저장

```json
[
  {
    "name": "session_id",
    "type": "str",
    "default": null
  },
  {
    "name": "message_id",
    "type": "str",
    "default": null
  },
  {
    "name": "equip_id",
    "type": "str",
    "default": null
  },
  {
    "name": "items",
    "type": "list[ChecklistDraftItem | ChecklistStoredItem]",
    "default": null
  },
  {
    "name": "case_id",
    "type": "str | None",
    "default": "None"
  },
  {
    "name": "expected_revision",
    "type": "str | None",
    "default": "None"
  }
]
```

저장 항목과 출처. 새 생성/갱신 시 사건과 기존 revision 연결.

위치: `ai/src/skadi_ai/mcp_server.py:141`

### `save_report_draft` · 보고서 초안 저장

```json
[
  {
    "name": "session_id",
    "type": "str",
    "default": null
  },
  {
    "name": "message_id",
    "type": "str",
    "default": null
  },
  {
    "name": "equip_id",
    "type": "str",
    "default": null
  },
  {
    "name": "completion_message_id",
    "type": "str",
    "default": null
  },
  {
    "name": "symptom",
    "type": "str",
    "default": null
  },
  {
    "name": "chunk_ids",
    "type": "list[str]",
    "default": null
  },
  {
    "name": "case_summary",
    "type": "Json | None",
    "default": "None"
  }
]
```

report_id·DRAFT 등 저장 결과. 사례·관측·수행 조치 요약을 전달.

위치: `ai/src/skadi_ai/mcp_server.py:160`


## 요구사항 대조 · 코드 경로 확인은 E2E 완료 표시가 아님

- **A01 설비·유닛·트레인과 별명으로 알람 조회** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **A02 상위 N, 기본 5, 전체 개수와 첫 추천** — 조건·한계 있음. 현재 총 개수는 알람 발생 건수가 아니라 미해결 알람 설비 대수.

- **A03 선택한 알람/첫번째를 다음 턴에 유지** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **T01 문제·전부·특정 센서 N개 선택** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **T02 현재 상태·진행·7일 대비 고정 카드** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **T03 요청 기간과 현재 진행·7일 기준 분리** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **T04 기본 알람 1시간 전, 명시 기간 우선** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **T05 동일 시간축 실제 차트와 N센서 비교** — 조건·한계 있음. 차트 이벤트와 동일 기간 전달 경로 있음. 새로고침 후 차트 복원은 미구현.

- **C01 현재 상태+사례·내부·외부 근거 검색** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **C02 증상 적합도 순 최대 5, 각 원인 출처** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **C03 내부 고장 단정 대신 현장 확인 안내** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **I01 운전 중 비분해 점검 방법 생성** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **I02 항목은 짧게, 이유·출처는 별도** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **Q01 용어 질의도 같은 설비 Q&A 흐름** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **Q02 정상 윤활 보고로 관련 후보 재평가** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **Q03 불확실한 소음 + 일반 증상 + 실제 온도** — 조건·한계 있음. 문서의 일반 증상과 실제 측정값을 연결하려면 모델의 작업 계획이 적절해야 함. 모든 변형 발화 성공 보장 아님.

- **Q04 새 관측으로 새 원인 추가/재정렬** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **Q05 남은 점검을 제안, 미수행 항목 표시** — 조건·한계 있음. 남은 항목·다음 단계 안내. 새로운 항목 자동 추가와 구분.

- **Q06 손상 가설과 실제 확인을 구별** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **D01 조치 추천 시 정지·격리 절차 근거** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **D02 예비 트레인 자동 조회와 준비 확인** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **D03 조치 그룹 순서·의존 조건·첫 행동** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **D04 예비기 기동 보고 후 센서로 재확인** — 조건·한계 있음. 예비 관계만으로 기동 가능·정상 운전을 확정하지 않음. 검증 정책과 행동 이후 측정값 필요.

- **D05 주 트레인 정지 보고 후 상태 확인** — 조건·한계 있음. 정지 플래그·사용자 보고·센서 검증 구분. 속도값 하나만으로 물리적 격리 확정 안 함.

- **D06 격리 뒤 점검 문의와 문서 제공** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **D07 완료 진술을 최종 보고 자료로 연결** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **D08 선행 단계 건너뛴 조치 보고** — 조건·한계 있음. 선행 조건 미충족은 보류 안내로 남김. 사용자의 체크 조작은 차단하지 않음.

- **D09 관리자 시뮬레이션은 AI 밖에서** — 후속·외부 범위. AI 외부의 관리자 시뮬레이션 범위. 이번 PR의 구현 완료 항목 아님.

- **R01 대화 기반 초안과 링크, 사람이 제출** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X01 phase와 이번 요청 의도 독립** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X02 대상·대화·사건 사이 기억 분리** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X03 증거 재사용·제한 재시도로 비용 제어** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X04 실패·불충분을 정상·없음과 구분** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X05 실제 API와 예시의 ID/필드 차이 추적** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X06 한 턴의 복합 요청과 결과 의존** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X07 조치 중 새 이상과 완료 동시 반영** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X08 관측 정정과 의존 판단 재계산** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X09 사건별 체크리스트와 DB 표시본 분리** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X10 DB 실패 때 독립 문서 답변 유지** — 조건·한계 있음. 독립 작업의 오류 분리는 있음. load_context의 인증·공통 인프라 실패까지 항상 문서 답변을 보장하지 않음.

- **X11 정보가 적은 실제 발화의 확인 분기** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X12 사건 중지·재개와 인사** — 조건·한계 있음. pause/resume/clarify 경로 있음. 인사 전용 operation은 없음.

- **X13 v1.15 DB·API·상태 저장 한계** — 조건·한계 있음. 최신 코드의 계약을 기준으로 표시. 이 사이트는 운영 DB의 현재 값을 확인하지 않음.

- **X14 재기동 후 사건 기억 보존** — 조건·한계 있음. 저장 계층 연동은 제품 코드 경로. 이 사이트의 합성 재생은 프로세스 재시작 내구성 시험 아님.

- **X15 모델 상향·비용·품질 비교** — 조건·한계 있음. 상향 모델 설정과 구조화 호출 사용. 이 사이트에서 실모델 비교나 API 비용 평가를 새로 수행하지 않음.

- **F01 체크리스트 추가 항목 자동 생성** — 후속·외부 범위. 진행 중 체크리스트에 새 항목을 자동 추가하는 범용 흐름은 후속 범위.

- **X16 같은 대화의 오래된 발화·목록·사건 기억** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X17 작업별 대상·기간·결과 분리** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X18 증상 대상과 원인 부품·검색 적용 범위 분리** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X19 기동·정지 검증 정책과 행동 이후 관측** — 조건·한계 있음. 검증 정책·행동 시각·행동 이후 측정이 필요. 실제 기동·정지 제어를 AI가 실행하지 않음.

- **X20 필수 체크 보류 시 후속 항목 의존성 보존** — 조건·한계 있음. 필수 선행 조건을 State에 보존하되 UI 체크박스 비활성화와 추가 버튼 잠금은 없음.

- **X21 정정·신규 보고를 의존 작업 전에 반영** — 코드 경로 확인. 관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.

- **X22 메인 시나리오 산출물 양식** — 조건·한계 있음. 각 단계의 고정 사실·LLM 설명 분리 구현. 모든 실제 발화의 산출물 형식 통과를 뜻하지 않음.

## 1. 이번 설계의 범위와 기준

2026-12-01에 확인한 Notion 대표 시나리오와 최종 DB v1.15(0011·0013·0014 확인)를 기준으로 S1~S6를 재구성하는 **구현 계획**이다. 서비스 코드를 이미 바꿨다는 설명이 아니다. 현재 코드 기준은 `2d0bf311a0e20d4b98234b0c901f9275623f227d`이며, 기존 코드에서 가져올 함수와 새 계약을 구분했다. 사이트의 수치·문서·모델 결과는 합성 예시다. 실제 DB·LLM·MCP를 호출한 테스트가 아니다.

핵심 결정은 **사용자의 이번 요청으로 S1~S6를 선택하고, 업무 단계에 따른 변경은 공통 후처리에서 처리**하는 것이다. 기존 인증·대화 기억·MCP·근거 검증·저장은 유지한다. 처음부터 다시 구현하지 않는다.

| v3 서브그래프 | 주 작업 | 현재 코드에서 가져올 부분 |
|---|---|---|
| S1 알람 확인 | 담당 범위의 미해결 알람·우선 확인 목록 | 기존 S1 `s1_read`, `s1_render`, `memory.alarm_listing` |
| S2 센서·추이·진행 확인 | 현재 상태, N센서 추이·비교, 조치 중 관측·진행 확인 | 기존 S2와 S3의 조회·기간 계산·구간 처리 |
| S3 원인 후보 도출 | 현재 관측 갱신 → 문서 검색 → 근거 있는 후보 제안 | 기존 S4 `s4_search`, `s4_ground`, 원인 검증·정렬 |
| S4 체크리스트 생성 | 점검/조치 모드, 실행 항목·이유·순서·근거·저장 | 기존 체크리스트 생성·검토·실패 항목 보완·저장 |
| S5 설비 질의응답 | 용어, 현장 보고, 원인 토론, 조치 추천, 회상 | 기존 대화 참조·회상 + S4 검색/설명 + 관측 평가 |
| S6 보고서 초안 | 확인된 사실 수집·필드 작성·초안 저장 | 기존 S5 `s5_gate`, `s5_persist`, `s5_render` |

현재 서비스의 `S3=추이, S4=진단/체크리스트, S5=보고서`와 v3 번호가 다르다. **이전 State의 S 번호를 그대로 새 번호로 해석하면 안 된다.** 아래 마이그레이션 절차로 옮긴다.

## 2. 오케스트레이션 규칙

### 2.1 공통 처리

`접수·소유권 확인(기존 app/repository)` → `권한/대화 복원` → `요청+관측 해석` → `필요 원문·목록 조회` → `입력 관측/정정 대상 확인·POST 선반영` → `실행 가능한 task 선택` → `대상·참조 확정` → `S1~S6 작업` → `결과 수집` → `새 변경 후처리` → `다음 task 또는 종료` → `사실 검증` → `최종 설명 생성` → `출력 검증` → `완료 State 저장·SSE(기존 app/repository)`.

의도 해석은 LLM, 공식 ID·권한·도구 인자와 계산은 코드가 맡는다. 노드는 책임 경계이며 노드 하나마다 LLM을 별도로 호출한다는 뜻은 아니다. 조건 판단은 이미 받은 구조화 결과로 수행한다. 필요하면 같은 모델 호출에서 요청 해석과 근거 필요 계획을 함께 받는다.

| 이번 요청 | 주 경로 | 필요한 보조 조회 | 후처리 |
|---|---|---|---|
| 유닛/설비/트레인 미해결 알람 | S1 | 공식 범위·알람 DB | 선택 목록 보존 |
| 현재 상태, 특정 센서, N센서 추이 | S2 | DB·구간 조회 | 새 관측이 있고 원인 검토 중이면 관련 후보 검토 |
| 처음 가능한 원인 또는 명시적인 원인 재탐색 | S3 | 현재 상태 + RAG | 검증된 후보 병합 |
| 점검/조치 체크리스트 생성 | S4 | 절차 근거 + 기존 목록 | 다음 실행 가능 항목 결정 |
| 용어 설명·일반 현장 질문·현장 관측 보고 | S5 | 필요 시 RAG/DB | 원인 검토 중이며 새 사실이 있으면 후보 검토 |
| 어떻게 조치할지 추천 | S5 | 절차 + 공식 예비 관계/상태 | action_planning 전환, 필요한 확인 제시 |
| 조치 중 기동/정지/격리/교체 진행 보고·질문 | S2 | 필요한 DB, 절차 질문이면 RAG 보조 | 최신 체크리스트와 진행 상태 검토 |
| 이전에 무엇을 물었는지 | S5 recall | 기존 세션 기록 | 과거 답변을 현재 재조회처럼 말하지 않음 |
| 보고서 생성/조회 | S6 | 대화 사실·최신 목록·문서 | 초안 반환; 제출/종결은 사용자 |

업무 발화는 `tasks` 1–4개와 `observations`로 해석한다. 순수 pause/resume 제어는 작업 없이 별도 경로로 처리한다. 단순 조회는 1개, 독립적인 결과가 필요한 복합 요청만 분리한다. 각 작업은 `input.request/case_id/targets/time_ranges/conditions/observation_refs/required_context_refs`를 갖는다. `turn.targets`는 현재 task 입력의 호환 투영일 뿐이다. task 전환 시 evidence/result/proposals/missing_fields 임시 버퍼를 비우고 결과는 task_results에 남긴다. 각 작업의 `depends_on`과 `target_ref`를 코드가 검증한다. 순환 의존은 실행하지 않으며, 4개를 넘으면 조용히 자르지 않고 나머지 범위를 확인한다. 필요한 보조 도구 호출은 해당 S 내부에서 처리한다.

`select_task → resolve_targets → route_request → S → collect_task_result → POST → select_task`를 반복한다. 알람 첫 항목의 원인 분석은 S1의 실제 결과를 받은 뒤 S3의 대상을 확정한다. 기본 목록은 설비별이므로 첫 항목은 실제 equip_id에 연결한다. 트레인은 검색 범위이며 자동 묶음 표시하지 않는다. 선행 작업 실패는 해당 의존 작업만 blocked로 남기고 독립 요청은 계속한다. clarification도 task 단위로 보존한다.

**공통 POST는 작업 전 사용자 입력과 작업 후 조회 결과에 재사용하되 새 효과만 처리한다.** 사용자 관측·정정은 먼저 공식 대상/원문 refs를 확인하고 POST에 반영한다. 관측을 사용하는 원인 분석·체크리스트·보고서는 갱신된 사건 revision 이후 실행한다. 대상이 모호한 정정은 관련 판단/저장만 보류한다. 정정 전 사실을 그대로 저장한 뒤 고치겠다고 응답하지 않는다. 한 턴 끝에만 반영하면 S3→S4가 새 후보를, S2 진행 확인→S6가 새 완료 기록을 읽지 못한다. 각 작업의 검증된 delta를 반영하고 다음 작업으로 넘긴다. effect ID로 같은 관측·완료 보고를 중복 반영하지 않으며 빈 delta는 코드로 통과하므로 LLM 추가 호출이 없다. 답변 생성은 모든 작업 뒤 한 번이다. 어떤 실패 뒤에도 성공한 조회·저장 receipt는 유지한다.

{{TURN_CONTRACT}}

### 2.1.1 정정·새 이상·중지 처리

- 조치 완료와 새 이상이 함께 오면 수행 사실을 기록한 후 원인도 재검토한다. `acting`은 원인 검토를 막는 조건이 아니다. 새 악화가 확인되면 `cause_review`로 돌아가고 다음 조치 권고를 보류한다.
- 정정은 `supersedes`로 이전 관측을 가리킨다. 후보 claim과 체크 proof에 관측 ID를 연결하여 영향받는 판단만 다시 계산한다. 정정 대상이 불명확하면 정정 적용만 보류한다. 이전 관측은 삭제하지 않고 `active=false`로 보존한다. performed 이력은 그대로 두고 verification/다음 행동만 다시 평가한다.
- `workflow.activity=active|paused|closed`를 phase와 분리한다. “그만하자”는 사건 pause인지 응답 생성 취소인지 맥락으로 해석하고 불명확할 때만 묻는다. paused에서도 질문·현장 사실 기록은 가능하지만 `next_step=null`이다. 재개 시 최신 관측과 선행 조건을 다시 확인한다.
- 일반 용어·회상·인사는 설비 대상 없이 S5로 처리한다. 일반 RAG는 사용자에게 허용된 문서만 검색하고 특정 설비 적용 주장에는 다시 적용성을 확인한다. 인사·회상만으로 후보나 체크 상태를 바꾸지 않는다.

### 2.2 대상과 대화 유지

- 공식 ID → 정확 조회. 없는 ID를 이전 설비나 비슷한 이름으로 바꾸지 않는다.
- 명시한 새 설비·유닛·트레인이 이전 `pending`보다 우선한다. 부족한 정보를 물었다고 다음 턴을 후보 선택으로 가두지 않는다.
- `displayed_lists`에 실제 표시 순서, list_id, item_id, source_message_id를 보존한다. “첫번째”는 LLM이 지칭 목록을 해석한 뒤 코드가 실제 항목에 연결한다. 해석에 필요한 목록이 둘 이상이면 그 차이만 질문한다.
- UI에서 선택한 ID는 서버가 소유권/목록 일치 여부를 재확인한다. 선택 이벤트가 대화 요청 없이 들어오면 검증 후 context만 저장하고 LLM은 호출하지 않는다. 다음 질문에 선택 ID가 반드시 전달되어야 한다.
- 새 문제를 검토할 primary 설비는 다른 `case_id`에 연결한다. 단순한 다른 설비 조회는 browse로 처리하여 사건을 임의 생성/교체하지 않는다. 현재 사건의 예비기/관련 부품 조회는 secondary target이며 primary를 덮어쓰지 않는다.
- 최근 턴 + 관련 과거 턴 + 구조화된 현재 사건을 사용한다. 기존 `memory.py`, `repository.conversation_context`를 재사용한다. 오래된 문장 요약이 구조화된 후보/완료 기록을 덮어쓰지 않게 한다.
- `pending`은 부족한 필드와 이어갈 요청만 저장한다. 대화 기록 전체나 원인 후보의 저장 장소가 아니다.

### 2.2.1 같은 대화의 장기 기억 계약

기억은 세 층으로 분리한다. (1) repository의 세션 전체 메시지 원문은 사실 출처, (2) 사건별 후보·관측·완료 증거·revision은 현재 업무 상태, (3) 실제 출력 목록의 session/case/list/revision/item/position은 지시어 연결 근거다. 최근 턴·요약은 검색 힌트이며 원문이나 상태를 덮어쓰지 않는다. 모든 과거 발화를 매번 모델에 넣지는 않는다.

`load_context`는 현재 선택/사건과 최근 턴을 읽고, `interpret_turn`은 지칭 대상과 필요한 기억을 구조화한다. `recover_context`는 세션 권한을 확인한 원문 조회·기존 memory 관련 턴 검색으로 부족한 자료를 보강한다. `resolve_targets`는 이 자료에 근거한 ID만 확정한다. 첫 질문은 세션 시간순 첫 사용자 메시지, 이전 목록 번호는 당시 표시 순서, 과거 설비는 그 발화의 공식 대상, 원인/체크 번호는 해당 목록 버전으로 각각 해석한다. 최신 설비를 모든 지시어의 기본값으로 덮어씌우지 않는다.

- 여러 확인 대기를 동시에 유지할 수 있도록 `pending_requests`에 source_message_id+task_id별 입력 snapshot과 부족 필드를 영속 보관한다. `pending`은 현재 재개 대상으로 선택한 한 요청의 기존 호환 필드다. 새 턴의 turn 초기화로 미완 요청을 지우지 않는다.
- `pending`에는 task_id·원래 요청·확인된 조건·부족 필드·후보 list ref를 보관한다. 새로운 명시 대상은 pending보다 우선하며, 기존 요청을 취소하지 않고 다른 요청을 처리할 수 있다.
- 목록은 새 목록으로 덮어쓰지 않고 버전별로 보관한다. 현재 체크 수정은 최신 revision으로 대조하고 과거 체크 수행 보고는 올바른 archived checklist에 연결한다. 그룹 번호와 항목 번호가 모두 가능하면 그 차이만 묻는다.
- 다른 설비 단순 조회는 browse, 예비기/부품은 related/standby로 처리한다. 사건 전환은 명시한 문제 대상과 연결하며 후보·관측·체크를 다른 사건에 복사하지 않는다. 회상은 당시 기록으로 답하고 현재 조회와 구분한다.
- 세션 전체 원문을 저장해도 모델이 항상 완벽히 회상한다고 보장하지 않는다. 검색 실패/원문 삭제/모호한 참조는 status와 missing_refs로 드러내고 필요한 정보만 질문한다. 사용 가능한 과거 기록을 조회하지 않고 일반 가이드로 보내지 않는다.
- 완료 시 실제 답변·표시한 목록·출처 메시지·사건 revision·저장 receipt를 보존한다. 요약 압축 후에도 원문/목록 인덱스를 유지한다. 재시작은 영속 저장과 세션 anchor 일치가 전제이며 다른 세션의 기억은 사용하지 않는다.

### 2.3 단계 전환

| phase | 진입 조건 | 이 단계에서 가능한 다른 요청 |
|---|---|---|
| problem_check | 새 사건, 알람·상태 확인 | 모든 S1~S6 요청 |
| cause_review | 근거 있는 초기 후보가 반영됨 | 알람·추이·용어·현장 보고·체크리스트 |
| action_planning | 사용자가 조치 준비/추천을 요청함 | 원인 추가 확인, 문서/예비기 문의 |
| acting | 명시적 조치 시작 또는 실제 수행 보고 | 진행 보고, 관측 확인, 절차 문의 |
| report_ready | 사용자가 해당 조치 완료를 보고하고 보고 사실 정리 가능 | 미확인 조건은 보고서에 유지. 정상 복구를 의미하지 않음 |

종결은 `activity=closed`로 별도 관리한다. 초안 생성만으로 종결하지 않는다. 체크리스트 생성은 action_planning에 머물고 실제 수행 보고 때 acting으로 바뀐다.

S3의 검증된 신규 제안은 아직 problem_check 단계라도 후보 병합으로 연결한다. 동일 관측이 원인 평가와 점검 항목 확인을 함께 제공하면 후보 반영 후 체크 갱신을 연속 수행한다. 조치 체크리스트 직접 요청은 S5를 거치지 않아도 준비 정보를 조회한다.

현재 단계는 요청 경로를 잠그지 않는다. phase를 단순히 마지막 S 번호로 저장하지 않는다. 보고서를 쓰겠다고 해도 확인 안 된 조치를 완료시키지 않는다.

## 3. State와 값의 계약

기존 flat State를 당장 전부 삭제하지 않는다. 신규 의미를 가진 typed task input/표시 목록/후보 대상 계약을 우선 적용한다. `schema_version=3`, `workflow`, `turn`, `selected_tags`, `displayed_lists`를 추가하고 기존 `selected_equipment`, `intent`, `answer`, `links`, `citations`, `followups`, `report_context`는 어댑터로 유지한다. 영구 원인 후보의 원본은 `workflow.candidates` 한 곳이다.

아래 값은 타입/도메인을 설명하는 예시이며 그대로 저장하는 고정 문자열이 아니다. 새 대화의 일반 질의처럼 활성 사건이 없으면 workflow=null을 허용한다. 원인·진행 후처리는 사건이 있을 때만 동작한다. 일시중지/재개만 요청한 턴은 tasks=[]와 control을 사용하고, interpret_turn에서 apply_control로 바로 간다. 복합 발화에 control과 작업이 함께 있으면 control을 먼저 적용하고 조회 작업을 계속하되 paused 상태에서는 다음 행동을 권고하지 않는다.

```json
{
  "schema_version": 3,
  "session_id": "현재 대화 ID",
  "message_id": "현재 메시지 ID",
  "unit_context": {"unit_group_ids": ["허용 ID"], "units": [{"unit_id": "ID", "unit_name": "유닛명"}]},
  "selected_equipment": {"equip_id": "공식 ID", "equip_name": "공식 설비명", "unit_id": "ID", "train_id": "ID 또는 null", "equip_category": "회전기계 | 보조계통", "redundancy_group_id": "공식 그룹 ID 또는 null"},
  "selected_tags": [{"tag_id": "공식 태그 ID", "sensor_type": "VIBRATION | TEMPERATURE | PRESSURE | SPEED", "tag_name": "공식 센서명 또는 null", "location": "설치 위치 또는 null", "measure_code": "공식 측정 코드 또는 null", "unit": "태그의 실제 단위"}],
  "displayed_lists": [{"list_id": "목록 ID", "source_message_id": "메시지 ID", "session_id": "현재 대화 ID", "case_id": "소속 사건 또는 null", "revision": 1, "kind": "equipment | alarm_equipment | cause | document | checklist | checklist_group", "items": [{"item_id": "안정 ID", "position": 1, "target_id": "실제 대상 ID"}]}],
  "pending": {"request": "이전 TurnPlan", "missing_fields": ["부족한 필드"], "candidate_list_id": "ID 또는 null"},
  "workflow": {
    "case_id": "사건 ID",
    "primary_equip_id": "공식 설비 ID",
    "primary_train_id": "공식 트레인 ID 또는 null",
    "phase": "problem_check | cause_review | action_planning | acting | report_ready",
    "activity": "active | paused | closed",
    "candidates": [{
      "id": "사건 안의 안정 후보 ID", "subject_id": "원인이 의심되는 공식 설비/부품 ID 또는 null", "cause_code": "제공되는 공식 코드 또는 null", "name": "원인명",
      "status": "active | less_likely | on_hold | excluded | user_confirmed",
      "rank": "1 이상의 정수 또는 null(동률/평가 불가)",
      "evidence_refs": ["실제 청크 ID"],
      "claims": [{"id": "claim ID", "subject_id": "비교 대상 ID", "property": "비교하는 단일 물리량/현상", "condition": "원문의 조건", "observation_refs": ["관측 ID"], "evidence_refs": ["청크 ID"], "verdict": "support | contradict | unknown", "reason": "비교 근거"}],
      "supports": ["검증된 claim ID"], "contradicts": ["검증된 claim ID"], "unknown": ["미확인 조건 ID"],
      "history": [{"message_id": "변경 근거 메시지", "before": "이전 상태", "after": "이후 상태", "reason": "근거 있는 변경 이유"}]
    }],
    "observations": [{
      "id": "관측 ID", "subject_id": "공식 설비/부품 ID", "property": "관측 물리량/현상", "value": "수치/관측 내용/null",
      "unit": "단위 또는 null", "observed_at": "ISO8601 또는 null", "reported_at": "ISO8601",
      "certainty": "reported | uncertain | measured", "source": "user_report | sensor",
      "message_id": "출처 메시지 ID", "measurement_ref": "원천 관측 ID 또는 null", "supersedes": "정정하는 관측 ID 또는 null", "active": true
    }],
    "confirmed_cause": {"candidate_id": "후보 ID", "source": "user_report", "message_id": "명시 확인 진술 ID"},
    "checklist": {
      "id": "논리 목록 ID", "case_id": "소속 사건 ID", "kind": "inspection | action", "revision": "1 이상의 정수",
      "groups": [{"id": "그룹 ID", "order": 1, "title": "그룹명"}],
      "items": [{
        "item_id": "안정 ID", "group_id": "그룹 ID", "order": 1,
        "text": "짧은 실행 항목", "rationale": "필요 이유", "evidence_refs": ["청크 ID"],
        "prerequisites": ["먼저 충족할 item_id"],
        "verification_kind": "user_report | sensor | sensor_and_user",
        "status": "ready | held", "blocked_by": ["미충족 선행 item_id"],
        "verification_policy_ref": "적용 절차/정책 ID 또는 null(판정 보류)",
        "done": false, "verification": "pending | verified | unknown | conflict",
        "proof": [{"source": "user_report | sensor", "ref": "관측 ID", "message_id": "메시지 ID 또는 null", "at": "ISO8601", "active": true}]
      }]
    },
    "checklist_history": ["이전 점검/조치 목록의 ID·revision·항목·증거 snapshot"],
    "retrieval_ledger": [{"fingerprint": "대상·질문·새 관측·자료버전 지문", "evidence_refs": ["청크 ID"], "result": "found | empty | failed"}]
  },
  "turn": {
    "tasks": [{"id": "t1", "stage": "S1", "operation": "list_alarms", "input": {"request": "해당 작업 질문", "case_id": "사건 ID 또는 null", "targets": {"scope_kind": "unit", "unit_id": "UNIT-A", "role": "browse"}, "time_ranges": {}, "conditions": [], "observation_refs": [], "required_context_refs": []}, "depends_on": [], "target_ref": null}],
    "current_task_id": "task ID 또는 null",
    "task_results": {"t1": {"status": "ok | partial | failed | blocked | clarification", "facts": {}, "evidence_refs": [], "missing_fields": [], "error_codes": []}},
    "control": "pause | resume | null",
    "processed_effect_ids": ["이번 턴 처리 ID; 재시도 중복 방지 원본은 영속 case별 effect ledger"],
    "input_effect_status": "applied | none | needs_clarification",
    "memory_context": {"source_message_ids": [], "list_refs": [], "case_refs": [], "status": "complete | partial | unavailable"},
    "needs": {"telemetry": false, "documents": false, "relations": false, "candidate_review": false},
    "snapshot_at": "BE 마지막 poll 성공 end / 미성공 start / 이력 없으면 현재 시각",
    "wall_clock_at": "실제 요청 시각",
    "targets": {"scope_kind": "none | equipment | unit | train", "equip_ids": ["ID"], "tag_ids": ["ID"], "role": "primary | related | standby | browse"},
    "new_observations": [], "evidence": [], "result": {}, "candidate_proposals": [],
    "checklist_patches": [], "missing_fields": [], "errors": [],
    "expansion_count": "0 | 1", "repair_count": "0 | 1",
    "task_evidence_refresh_count": {"t1": "0 | 1(새 관련 대상 발견 후 문서 보강)"}
  }
}
```

`pending`, `confirmed_cause`, `checklist`는 없으면 null이다. 숫자가 필요한 필드에서 위 설명 문자열을 실제 값으로 저장하지 않는다. `schema_version`은 API/State 마이그레이션용이고 DB 테이블 버전을 바꾸는 기능이 아니다.

`turn`은 매 턴 초기화한다. 워크플로·사건별 후보·명시 관측·완료 증거는 유지한다. UI가 다른 사건으로 전환하면 `case_id`에 맞는 snapshot을 복원한다. 병렬 tool 결과는 task ID로 모아 한 노드가 State patch를 만든다. 여러 노드가 후보 리스트를 동시에 통째로 덮어쓰지 않도록 한다. 목록은 ID 기반 upsert, 관측 정정은 `supersedes`로 연결하며 이력은 삭제하지 않는다.

## 4. 수치·관측·원인 판단의 규칙

### 4.1 시간과 센서

- 사용자 결정: **기본 추이는 알람 발생 1시간 전부터 현재까지**. 알람 상세의 `first_abnormal_at`을 우선 사용한다. 집계창 끝을 발생 시각처럼 쓰지 않는다. 시각이 없으면 이를 명시하고 설정된 최근 범위(초기 12시간)로 대체한다. 사용자 지정 시간 범위가 있으면 그것이 우선이다.
- 한 턴의 조회 기준 T는 BE SensorService.dataTime()과 맞춘다. 마지막 poll SUCCESS면 window_end, RUNNING/FAILED면 window_start, 기록이 없으면 서버 현재 시각이다. wall_clock_at은 별도로 보존해 지연을 숨기지 않는다. 명시 데모 재생 설정은 실행 모드로 구분한다. 임의 날짜 하드코딩이나 센서마다 다른 end를 사용하지 않는다. 실제 `measured_at`과 오래된 관측 여부를 함께 반환한다.
- 현재 진행 판단 범위와 질문에서 요청한 범위와 `[T-7일, T]` 기준 범위를 각각 보존한다. “지난 3일” 요청이 7일 기준을 바꾸지 않는다.
- 7일 평균은 실제 표본의 `sum/count`로 계산한다. 서로 다른 표본 수의 평균을 그냥 평균내지 않는다. 현재 집계 테이블에도 count가 없다. 보존된 원시 ts_1min에서 SQL SUM/COUNT를 계산해 읽기 전용 통계 API로 반환하는 최소 연결을 제안한다. DB 스키마 변경 없이 가능하다. 실제 원시 기간이 7일 미만이면 전체 7일 평균 대신 실제 관측 기간/평균/coverage와 부족 사유를 반환한다. 누락 비율/실제 관측 구간을 보여준다. 0인 평균에서 퍼센트 나눗셈을 하지 않는다.
- 센서 카드: 이름·값·단위·판정·측정 시각·현재 진행·7일 기준 비교·품질 정보·링크. 데이터가 부족해도 카드 항목은 남기고 `unknown`과 이유를 표시한다.
- 상승/하강/안정 판단은 유효 구간, 최소 관측 수, 허용 오차를 도구의 버전된 계산 정책으로 관리한다. 현장 기준이 없는 경우 “지속 상승”을 확정하지 않는다. 분석 모델이 수치를 직접 만들어내지 않는다.
- 알람의 표기 `총 2건`은 현재 DB의 **미해결 집계창** 기준인지, 별도 이벤트인지 명시한다. 기존 설비별 대표 순위 수를 총 알람 건수라고 부르지 않는다. 기본 표시 5개, 사용자가 3개 요청하면 3개, 10개 요청하면 10개(서버 페이지로 나누어도 총 요청 수 유지).

### 4.2 원인 갱신과 검색 비용

1. `interpret_turn`/주 작업의 추론에서 새 관측과 질문을 구조화한다. 단순 용어 질문이면 갱신할 관측 없음.
2. 같은 대상·같은 조건의 중복 관측은 재사용한다. 시간 변화·사용자 정정은 별개 관측으로 보존한다.
3. 관련 후보와 현재 보관한 근거만으로 지지/반박/미확인을 판단한다.
4. 새 증거를 기존 후보가 설명하지 못하거나 사용자가 새 원인 탐색을 요청하면 검색 확장을 검토한다. 같은 조건으로 S3/S5가 이미 검색했으면 그 결과를 재사용한다.
5. 확장 검색은 **턴당 최대 1회**, 새 증상/관측 자체로 검색한다. 검색 지문은 case/subject/query/자료 버전별이며 한도 소진은 deferred(미검토)로 남긴다. 미검색을 근거 없음으로 말하지 않는다. 검색 결과 상한은 초기 8청크로 두되 RAG 담당자와 조절한다. 추가 후보는 출처·적용성 검증 후 병합한다.
6. 후보를 단순 삭제하지 않는다. `less_likely`, `on_hold`, `excluded`와 근거를 남긴다. 새 증거가 나오면 다시 활성화할 수 있다. 정상이라는 사용자 보고 하나만으로 원인을 확정적으로 배제하지 않는다.
7. 표시 상위 5개와 내부 이력 보관은 다르다. 이미 후보가 5개 있다고 더 나은 신규 후보를 막지 않는다. 정확한 고장 확률은 출력하지 않는다.

현재 `rank_candidates`의 단순 지지 개수/과거 CONFIRMED 우선순위를 그대로 가져오면 같은 문제가 남는다. 원인 후보에는 symptom case와 별개로 subject_id를 둔다. C-2100 증상에서 CPL-2100 후보가 나와도 primary를 바꾸지 않는다. 검색 전 공식 관련 대상과 문서 적용성을 확인하고, 별도 예비기 조회 후 적용 대상이 바뀌면 부족한 문서만 한 번 보강한다. 같은 트레인이 물리적 인접/문서 적용성을 보장하지 않는다.

후보별로 **같은 물리량·같은 대상·같은 시간·같은 조건**인지 비교한 claim을 사용한다. `진동 크기 상승`으로 `2X 피크`나 `순간 상승 뒤 복귀`까지 지지했다고 세지 않는다. 복합 조건은 분리하되 동일한 증거를 중복 점수로 세지 않는다. 검증된 지지·반박·미확인과 비교 이유로 순서를 설명하고, 우열 근거가 없으면 동률/판단 보류를 허용한다. 과거 사례 원인 상태는 출처 신뢰도 정보이지 이번 설비의 확정 사실이 아니다.

LLM은 해석과 근거 비교를 맡고, 코드는 존재하는 ID/출처·스키마·대상 범위·검색 횟수·단위·수치 계산을 검증한다. 정규식으로 뜻을 재분류하거나 특정 테스트 문장을 prompt에 넣지 않는다. 별도 품질검토 호출은 조건 비교/행동 항목처럼 오류 영향이 큰 결과에 제한하고, 일반 설명은 사실 참조 기반으로 한 번 생성한다.

### 4.3 체크리스트와 실제 수행

`done`은 수행 기록, `verification`은 검증 상태다. 주 트레인을 먼저 정지했다고 말하면 **정지한 사실을 기록**하되, 예비기 기동/부하 전환 선행 조건이 충족됐다고 자동 표시하지 않는다. `next_step`은 의존 조건을 충족한 미완 항목에서만 고른다. 수행 여부 done과 검증 verification을 둘 다 확인하며, 필수 선행 항목이 held/unknown이면 후속 행동도 blocked다. 보완 실패한 필수 항목을 삭제해 의존성을 우회하지 않는다. 누락 ID/중복 ID/순환 의존은 저장 전에 검출한다. 독립 유효 항목과 이미 수행한 사실은 보존한다.

각 sensor 검증 항목은 문서/현장 승인 정책의 ID, 적용 대상, 필수 tag/measure_code/unit, 판정 조건, 필요한 관측 기간·안정성, 신선도, action_at을 참조한다. 확인한 행동 시각 이후의 관측이 있어야 한다. action_at이 불명확하면 이전 정상값만으로 새 행동을 확인하지 않는다. 데모 행동과 센서 시각은 같은 재생 시계를 사용하고 wall clock과 섞지 않는다. 정책이 미제공이면 LLM이 수치·필수 센서를 만들어내지 않고 unknown이다. 운전 알람 기준을 정지 판정 기준으로 재사용하지 않는다.

운전 플래그와 센서값은 관측 가능한 조건만 확인한다. 공정 부하 전환, 가드 점검, 감압, 에너지 격리, LOTO는 센서 정상/정지값만으로 완료 처리할 수 없다. 사용자 확인이나 해당 시스템의 명시적 완료 증거가 필요하다. 체크리스트의 각 증거 출처를 기록한다. “기동했어” 이후 관련 필수 센서가 누락됐으면 기동 보고는 남기고 정상 여부는 미확인으로 둔다.

진행 보고 시 저장소의 최신 체크리스트를 읽어 UI 변경을 합친다. 갱신은 stable item_id와 revision(또는 합의된 items hash)로 조건부 patch한다. 충돌은 최신본 재조회 후 해당 항목만 1회 재검토한다. 전부 덮어쓰지 않는다. 실패한 항목을 재시도할 때 문서 검색·정상 생성 항목·이미 성공한 저장은 반복하지 않는다.

운전 중 비분해 점검은 해당 절차가 허용하는 관찰 수단만 제시한다. 도면·과거 사례의 파손 설명만으로 실행 방법을 만들지 않는다. 매뉴얼에 방법/상태 제약이 부족하면 무엇이 부족한지 알려준다. 사이트 예시의 절차는 합성 계약이며 실제 작업 지시서가 아니다.

### 4.4 메인 시나리오의 에이전트 산출물 계약

{{OUTPUT_CONTRACTS}}

문장 예시를 고정 정답으로 넣지 않는다. `compose_answer`는 task별 응답 profile과 검증된 사실을 받아 설명을 생성하고, 숫자·카드·리스트·출처·딥링크는 코드가 구성한다. 복합 요청은 작업별 섹션으로 출력하며 후보 변화와 다음 행동은 최신 사건 기준으로 한 번 보여준다. `validate_output`은 필수 필드·배열·인용/링크·저장 receipt를 검사한다. 부족한 정보는 누락시키지 않고 unknown/이유로 표시하며, 설명 실패에도 정상 조회 결과를 보존한다.

노션의 메인 표는 출력 구조와 업무 목적을 따른다. 실제 공식 ID/물리량/값/문서와 어긋나는 예시 문구를 재현하지 않는다. 과거 표의 T-2100은 터빈, TR-2100은 공식 TR-C2100, 예비 윤활계통은 LOU-2110이며 축진동 µm pk-pk를 mm/s RMS로 표시하지 않는다. 노션의 원인 변화 예시는 근거가 있을 때만 성립한다. 보고서 차트 캡처/원인 설비 별도 산출물은 사용자 제외 범위를 유지한다. 사용자/관리자의 실제 기동·정지 시뮬레이션은 AI 제어가 아니라 외부 입력 계약이다.

## 5. 프론트·백엔드·RAG 연결 계약

### 5.1 현재 코드에서 확인한 간극

| 항목 | 현재 확인한 사실 | v3에 필요한 결정 |
|---|---|---|
| 트레인 | `master.train`, `equipment.train_id/name` 존재. API summary에는 없음 | 실제 필드 노출 및 권한 내 구성원 조회 |
| 공식 ID | migration 0008: TR-C2100 / TR-C2110, 예비 윤활계통 LOU-2110 | 표의 TR-2100/TR-2110/LOU-2100을 공식 데이터와 맞춤. 승인 별칭 아니면 자동 매핑 금지 |
| 별명 | EquipmentSummaryResponse.alias는 항상 null | 별명 카탈로그를 제공하거나 승인한 AI 설정 파일로 관리. 관리 주체 합의 |
| 예비 관계 | v1.15 redundancy_group 테이블/참조 존재. EquipmentDetail.related는 아직 null | 해당 DB를 읽는 API 연결. group_type으로 트레인/단독 설비 교체 단위 구분. N 점수로 상대 ID 추정 금지 |
| 센서 구분 | DB 0013에 tag_name/location/measure_code, 181태그. TagRow/JdbcTagRepository는 아직 미노출 | 기존 DB 필드를 API/MCP로 전달. 독립 axis DB 필드는 만들지 않음. 측정 코드·단위가 다른 진동끼리 수치 비교 금지 |
| 대기 관측 | seed/07_standby.sql에서 C-2110 current_value=null | null NORMAL 응답도 AI에서는 미확인. 데모 기동 후 실제 관측 생성 필요 |
| UI 선택 | AskRequest는 message_id/content만 허용 | 아래 선택 context 필드 또는 별도 context endpoint 계약 |
| 차트 | 현재 result_events는 link/context 등, chart 이벤트 없음 | 여러 태그·공통 기간의 chart 이벤트 및 패널 렌더링 |
| 체크리스트 | session_id UNIQUE, items JSONB 배열, API는 text/done/doc만 보존 | AI 사건별 원본 + DB 현재 표시본. case/목록 ID·그룹·proof 메타데이터를 항목에 보존, ETag 조건부 patch |
| 상태 영속성 | infra/k8s/app/ai.yaml: replicas=1, /state=emptyDir | 기존 AI SQLite를 PVC에 두어 사건/효과 ledger를 보존. replica 확대는 별도 저장소 결정 |
| 외부 RAG | 파싱 결과와 현재 Corpus BM25는 별도 | metadata·청킹·색인 팀의 검색 계약/우선순위/문서 링크 연결 |

DB 구조/프론트/백엔드는 이번 작업에서 변경하지 않는다. 위 계약을 구현하지 않고서는 AI 코드만으로 표의 모든 화면/데이터 동작을 완료했다고 할 수 없다.

### 5.2 요청·응답 제안

기존 요청에 선택 context를 선택적으로 추가한다. legacy 메시지는 그대로 허용한다. pure selection은 별도 context 갱신으로 처리하고, 이 필드는 다음 질문과 함께 보낼 수도 있다.

```json
{
  "message_id": "m-02",
  "content": "지금 이 설비에서 뭐가 문제야?",
  "selection": {"list_id": "alarms-01", "item_id": "alarm-c", "equip_id": "C-2100", "alarm_id": "알람 ID", "tag_ids": ["공식 태그 ID"]}
}
```

제안 SSE: 기존 accepted/delta/link/citations/followups/context/checklist/done 유지, 아래 `charts`를 추가한다. 자동 표시 chart는 설비 제어가 아니라 조회 패널이다.

```json
{
  "type": "charts",
  "group_id": "compare-01",
  "from": "2026-11-30T09:00:00+09:00",
  "to": "2026-11-30T10:30:00+09:00",
  "panels": [{"equip_id": "C-2100", "tag_id": "공식 태그 ID", "unit": "태그 단위", "resolution": "auto"}]
}
```

프론트는 이 태그/기간으로 기존 센서 API를 조회해 패널을 열고 같은 X축을 공유한다. 단위가 다르면 Y축을 별도로 표시한다. 거대한 시계열 전체를 LLM·SSE에 중복 전달하지 않는다. LLM에는 코드 집계·구간·제한된 관측을 준다. 차트 요청에도 사용자 권한을 재확인한다.

체크리스트는 기존 text/done/doc를 유지하며 `item_id`, `group_id`, `prerequisites`, `rationale`, `verification`, `proof`를 추가한다. 기존 UI는 flat 투영으로 읽을 수 있게 하고 새 UI는 그룹/진행을 표시한다. JSONB에 저장할 수 있다는 사실만으로 API 호환성이 자동 보장되지는 않는다. BE 검증·DTO·PATCH 동시성, FE 모델·렌더러, `docs/api/openapi.yaml`을 같이 합의해야 한다.

보고서 fields는 기존 `ReportFields`의 report_title, occurred_at, symptom, incident_type, incident_grade, cause_subcategory, cause_description, performed_action, action_result, chart_url, remaining_risk에 연결한다. 확인 못한 required 필드를 만드는 대신 빈 초안 허용 규칙 또는 해당 필드 질문을 사용한다.

{{DB_CONTRACT}}

{{MODEL_PLAN}}

## 6. 실제 코드 배치와 최소 변경 순서

아래는 **다음 구현 때 손댈 파일 계획**이다. 이번에 runtime 파일을 생성/수정하지 않는다.

```text
ai/src/skadi_ai/
  graph.py                 # 부모 그래프와 S1~S6 등록·조건부 연결만
  models.py                # 기존 타입 유지 + TurnPlan, Workflow, 증거/체크 item 타입
  workflow.py              # 신규: case/phase/후보 병합/진행 선행 조건/공통 후처리
  subgraphs/               # 기존 graph.py의 함수를 먼저 이동; 임의 전면 재작성 금지
    alarms.py              # 기존 S1
    telemetry.py           # 기존 S2 + S3
    diagnosis.py           # 기존 S4 진단
    checklist.py           # 기존 S4 체크리스트
    equipment_qa.py        # 기존 검색·관측 해석 재사용
    report.py              # 기존 S5
  language.py              # 구조화 요청/근거 비교/설명 prompt, 공통 API 호출 유지
  memory.py                # 실제 표시 목록 및 case 연결, 기존 관련 턴 선택 유지
  equipment_resolver.py    # 기존 조건 교집합 검증 + train/alias 어댑터
  tools.py / mcp_server.py # 기존 MCP 이름 유지, 확장 인자와 필요한 신규 도구만
  tools.py의 BusinessTools.get # 기존 HTTP 어댑터에 합의된 API만 추가
  rag.py                   # RAG 담당 코드 경계; 검색 정책 중복 구현 안 함
  language.py / ranking.py / answers.py
                           # 출처/물리량 검증, 후보 비교 이유, 사실 카드+설명
  repository.py / local_store.py / app.py
                           # case 저장, revision, 요청 selection, chart 이벤트, 호환 어댑터
```

| 순서 | 변경 내용 | 완료 기준 |
|---|---|---|
| 1 | 모델·계약·이전 State 읽기 어댑터 추가 | 기존 테스트 그대로 통과, 구 S 번호 의미 보존 |
| 2 | 기존 graph.py 함수들을 S1~S6 모듈로 이동 | 동작 변화 없는 기존 fixture 회귀. 모듈 이동과 기능 변경을 분리 |
| 3 | 부모 라우팅/참조/phase 공통 후처리 | 오래된 목록 선택, 새 요청 전환, case 분리 테스트 |
| 4 | S1 범위/개수, S2 다중 태그/세 시간 범위 | 계약 fake와 실제 read-only API 양쪽 테스트; 데이터 없음 분기 포함 |
| 5 | S3/S5 후보·관측·조건부 확장 | 기존 후보 변경+새 후보 추가+불확실 관측+중복 검색 방지 |
| 6 | S4 생성·부분 보완·단계형 진행 | 기존 체크 보존, 사용자 UI 동시 수정, 잘못된 순서 처리 |
| 7 | S6 초안, FE/BE 최종 계약 연결 | UI 선택→차트→체크→보고서 E2E, 제출은 사용자 |

기존 타입의 개수 제한도 함께 고친다. `EvidenceSelections.candidates`와 `CauseVerdicts.verdicts`의 3개 상한은 5개 후보 검증을 허용하도록 확장한다. 이 상한은 한 번의 생성/검증 묶음이며 사건에 누적 보존하는 후보 이력의 상한이 아니다. `ChecklistDraft`, `ChecklistReview`, `ChecklistRepairs`의 전체 8개 제한은 표의 9개 조치 항목을 담지 못한다. 새 그룹/안정 ID 계약에서는 전체 항목 상한을 설정으로 분리(초기 24개)하고, `item_number <= 8` 대신 실제 `item_id` 존재를 검증한다. 오래된 인덱스 입력은 호환 어댑터에서 ID로 변환한다. 초과 목록을 조용히 잘라내지 않는다.

State 마이그레이션: `schema_version`이 없는 기록은 기존 의미로 읽는다. old S2/S3→v3 S2, old S4는 operation별 S3/S4/S5, old S5→v3 S6. old `diagnosis_context`에서 후보/근거를 옮기되 자동으로 원인 확정/acting 상태를 만들지 않는다. 기존 단일 `selected_tag`는 `selected_tags` 한 원소로 읽는다. 쓰기는 v3를 원본으로 하되 기존 FE에 필요한 context만 투영한다. 오래된 중단 checkpoint를 새 그래프 노드로 이어 실행하지 않고, 기존처럼 완료된 State만 복원한다.

각 노드는 `dict` patch만 반환한다. 도구/LLM 예외는 구조화 오류로 바꿔 성공 결과를 보존한다. 인증/권한 실패는 조회를 중단한다. 선택적 검색 실패는 기존 후보·사실을 지우지 않는다. write 도구는 소유권·expected revision·session_id+message_id+task_id+operation idempotency를 검증한다. 답변 생성 실패와 이미 성공한 저장은 별개이므로 effect ledger에 저장 ID를 남기고 재시도 시 재사용한다. 기존 취소/stop 처리도 유지한다.

```python
# 설계 형태 예시. 아래 함수들을 지금 서비스에 구현했다는 뜻이 아니다.
parent.add_node("S2", build_telemetry_graph(deps).compile())
parent.add_node("S5", build_equipment_qa_graph(deps).compile())
parent.add_conditional_edges("route_request", choose_request_path, route_map)
for stage in ("S1", "S2", "S3", "S4", "S5", "S6"):
    parent.add_edge(stage, "collect_task_result")
parent.add_edge("collect_task_result", "POST")
parent.add_node("POST", build_workflow_update_graph(deps).compile())
parent.add_edge("POST", "select_task")
parent.add_conditional_edges(
    "select_task",
    select_ready_task,
    {"next": "resolve_targets", "done": "verify_result"},
)
parent.add_edge("verify_result", "compose_answer")
# route 함수는 TurnPlan/검증 결과만 읽음. 문장별 regex 라우터를 추가하지 않음.
```

## 7. 확인 방법과 완료 판정

요구사항 표를 원자 항목으로 쪼개 `요구사항 → 노드/분기 → 입력·출력 계약 → 수용 조건 → 담당 의존성`으로 연결했다. 아래 자동 생성 표와 시나리오가 같은 데이터에서 나온다.

이번 확인은 두 종류다. (1) 그래프/도구 참조·조건 연결·MD/site 일치·모든 요구사항 연결 검사. (2) 합성 입력으로 제안 그래프 경로와 State patch를 재생하여 목록 참조·후보 변경·체크 진행·보고 흐름을 검토. **자연어 분류 정확도나 실제 서버 연동 성공을 검증한 것은 아니다.** 구현 후에는 다음 검증이 별도로 필요하다.

- 계약 테스트: 권한 교집합, topN/빈 결과/조회 실패, 시간 범위, 정확한 수치 집계, null 처리, 후보 병합, 선행 조건 DAG, revision 충돌, 중복 저장.
- 표현 변형 테스트: 운영 prompt에는 사용자 예시를 넣지 않는다. 동일 요청의 어순/생략/별명/지시어 변형을 별도 fixture에 보관하고, 예상 route/target/증거/출력을 확인한다.
- 다중 턴 회귀: 표의 정상 흐름 + out-of-order + 다른 설비로 전환 + 이전 질문 recall + 같은 관측 반복 + 관측 정정 + 일부 도구 실패.
- 실제 API 통합: 등록 태그/트레인/예비 관계/데이터 기간을 먼저 확인. 실제 값에 따라 예시의 숫자/판정이 바뀌는 것이 정상이다. 고정 답변과 예시 숫자를 prompt에 넣어서 통과시키지 않는다.
- UI E2E: 알람 클릭 context, 같은 기간의 N개 실제 차트, 그룹 체크리스트와 사용자 체크 동시 반영, 최종 DRAFT 링크.
- LLM 평가: 동일 사례의 표현 변형을 반복하여 target/route/누락/허위 근거 비율을 기록. 계산·저장·권한 테스트와 구분한다. 실제 유료 호출은 별도 실행 승인 범위 안에서만 한다.

표의 원인 변경 예시는 관측/문서가 실제로 해당 조건을 지지할 때만 만족한다. 정상 온도만으로 베어링 원인을 무조건 제거하거나, 휜 Shimpack만으로 볼트 파손을 확정하는 문장을 강제하지 않는다. 표의 목적(정보 반영·후보 재검토·다음 확인)은 살리고 단정은 근거에 맞춘다.

### 남아 있는 계약 결정

기본 추이 1시간은 사용자 결정으로 확정했다. 아래는 구현 전에 담당자와 합의해야 한다.

1. 기본 알람 표시 단위는 설비로 확정 제안. 집계창 수를 별도로 반환하며 backend 설비 순위를 유지한다. 대량 요청의 cursor/중복 제거 계약은 연결 시 확인한다.
2. 확정된 v1.15 트레인/이중화 그룹의 API 노출, 별명 및 센서명/위치/측정 코드 노출, 준비/정지 기준 공급.
3. 현수님 검색 정책 버전과 외부 TPS 색인/적용성/문서 링크 계약.
4. checklist 현재 표시본 binding/ETag·items 메타데이터 보존, AI 사건 snapshot의 PVC 영속화.
5. 보고서 필수 미확인 필드의 초안 허용 규칙 및 초안 수정 API.

### 반복 대조에서 보완한 경로

| 점검 | 발견한 간극 | 반영 |
|---|---|---|
| 현재 코드와 표 비교 | 기존 S 번호/단일 태그/3개 후보·8개 체크 상한 | 번호 마이그레이션, 다중 태그, 타입 제한 확장 계획 |
| 표의 대화 전체 연결 | S5 추천을 건너뛰고 S4 조치 목록만 요청하면 예비 정보 없음 | S4 preparation_gate → read_standby 분기 |
| 원인 검토와 현장 점검 연결 | 윤활 정상 보고가 후보만 바꾸고 수행한 점검에는 미반영 | 후보 병합 → 최신 점검 목록 조회 → 항목별 갱신 경로 |
| 조치 항목 단위 대조 | 기동/정상 센서, 격리/LOTO, 볼트/Shimpack을 합치면 각각 체크 불가 | 표처럼 3개 그룹·9개 안정 ID 항목으로 분리 |
| 후보 이력 대조 | 구체화한 볼트 손상과 기존 커플링 손상을 별도 중복 후보로 셈 | 같은 후보 ID로 구체화; 별도 근거의 축정렬 불량은 신규 후보로 추가 |
| 데이터/예시 대조 | 공식 트레인·윤활계통 ID, null NORMAL, 실제와 다른 예시 판정 | 공식 카탈로그 확인, unknown 처리, 합성 수치 표시 |

보고서 이미지 캡처·첨부와 원인 설비 별도 산출물 보완은 사용자 요청에 따라 이번 수정에서 제외한다. 기존 보고서 필드 작성은 유지하되 해당 누락을 충족했다고 표시하지 않는다.

다음 섹션의 모든 노드/도구는 **등록·구현 예정 이름**이며, 재사용 열이 현재 실제 함수다. 이 이름을 현재 코드에 이미 존재하는 함수라고 해석하지 않는다.

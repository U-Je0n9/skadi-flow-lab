# SKADI AI · LangGraph / MCP v3 설계


기준일: 2026-11-30 · 기준 코드: `3bec69cdacb6dae5ad9881cc8deb956fafb17c1f`


> 설계 및 구현 계획. 서비스 구현/실제 연동 완료와 구분한다. 노드·도구·대조표는 사이트와 같은 model.py에서 생성한다.


## 1. 이번 설계의 범위와 기준

첨부한 2026-11-30 업무 표를 기준으로 S1~S6를 재구성하는 **구현 계획**이다. 서비스 코드를 이미 바꿨다는 설명이 아니다. 현재 코드 기준은 `3bec69cdacb6dae5ad9881cc8deb956fafb17c1f`이며, 기존 코드에서 가져올 함수와 새 계약을 구분했다. 사이트의 수치·문서·모델 결과는 합성 예시다. 실제 DB·LLM·MCP를 호출한 테스트가 아니다.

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

`접수·소유권 확인(기존 app/repository)` → `권한/대화 복원` → `요청+관측 해석` → `대상·참조 확정` → `S1~S6 중 주 작업` → `업무 단계 후처리` → `사실 검증` → `최종 설명 생성` → `출력 검증` → `완료 State 저장·SSE(기존 app/repository)`.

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

한 발화에 보고와 질문이 섞여도 **주 요청 하나 + observations 여러 개**로 받는다. 예: 소음을 잘 모르겠다는 보고와 관련 센서 질문을 모두 보존한다. S2가 절차 근거를 읽거나 S5가 현재 센서를 읽을 수 있다. 도구 사용 여부만으로 사용자를 다른 대화로 강제 전환하지 않는다.

### 2.2 대상과 대화 유지

- 공식 ID → 정확 조회. 없는 ID를 이전 설비나 비슷한 이름으로 바꾸지 않는다.
- 명시한 새 설비·유닛·트레인이 이전 `pending`보다 우선한다. 부족한 정보를 물었다고 다음 턴을 후보 선택으로 가두지 않는다.
- `displayed_lists`에 실제 표시 순서, list_id, item_id, source_message_id를 보존한다. “첫번째”는 LLM이 지칭 목록을 해석한 뒤 코드가 실제 항목에 연결한다. 해석에 필요한 목록이 둘 이상이면 그 차이만 질문한다.
- UI에서 선택한 ID는 서버가 소유권/목록 일치 여부를 재확인한다. 선택 이벤트가 대화 요청 없이 들어오면 검증 후 context만 저장하고 LLM은 호출하지 않는다. 다음 질문에 선택 ID가 반드시 전달되어야 한다.
- 새 primary 설비는 다른 `case_id`에 연결한다. 현재 사건의 예비기/관련 부품 조회는 secondary target이며 primary를 덮어쓰지 않는다.
- 최근 턴 + 관련 과거 턴 + 구조화된 현재 사건을 사용한다. 기존 `memory.py`, `repository.conversation_context`를 재사용한다. 오래된 문장 요약이 구조화된 후보/완료 기록을 덮어쓰지 않게 한다.
- `pending`은 부족한 필드와 이어갈 요청만 저장한다. 대화 기록 전체나 원인 후보의 저장 장소가 아니다.

### 2.3 단계 전환

| phase | 진입 조건 | 이 단계에서 가능한 다른 요청 |
|---|---|---|
| problem_check | 새 사건, 알람·상태 확인 | 모든 S1~S6 요청 |
| cause_review | 근거 있는 초기 후보가 반영됨 | 알람·추이·용어·현장 보고·체크리스트 |
| action_planning | 사용자가 조치 준비/추천을 요청함 | 원인 추가 확인, 문서/예비기 문의 |
| acting | 유효한 조치 체크리스트 생성 또는 명시적 조치 시작 | 진행 보고, 관측 확인, 절차 문의 |
| report_ready | 사용자가 해당 조치 완료를 보고하고 보고 사실 정리 가능 | 미확인 조건은 보고서에 유지. 정상 복구를 의미하지 않음 |
| closed | 사용자/백엔드의 사건 종결 또는 제출 완료 이벤트 | 조회·새 사건 시작 |

S3의 검증된 신규 제안은 아직 problem_check 단계라도 후보 병합으로 연결한다. 동일 관측이 원인 평가와 점검 항목 확인을 함께 제공하면 후보 반영 후 체크 갱신을 연속 수행한다. 조치 체크리스트 직접 요청은 S5를 거치지 않아도 준비 정보를 조회한다.

현재 단계는 요청 경로를 잠그지 않는다. phase를 단순히 마지막 S 번호로 저장하지 않는다. 보고서를 쓰겠다고 해도 확인 안 된 조치를 완료시키지 않는다.

## 3. State와 값의 계약

기존 flat State를 당장 전부 삭제하지 않는다. `schema_version=3`, `workflow`, `turn`, `selected_tags`, `displayed_lists`를 추가하고 기존 `selected_equipment`, `intent`, `answer`, `links`, `citations`, `followups`, `report_context`는 어댑터로 유지한다. 영구 원인 후보의 원본은 `workflow.candidates` 한 곳이다.

아래 값은 타입/도메인을 설명하는 예시이며 그대로 저장하는 고정 문자열이 아니다.

```json
{
  "schema_version": 3,
  "session_id": "현재 대화 ID",
  "message_id": "현재 메시지 ID",
  "unit_context": {"unit_group_ids": ["허용 ID"], "units": [{"unit_id": "ID", "unit_name": "유닛명"}]},
  "selected_equipment": {"equip_id": "공식 ID", "equip_name": "공식 설비명", "unit_id": "ID", "train_id": "ID 또는 null"},
  "selected_tags": [{"tag_id": "공식 태그 ID", "sensor_type": "VIBRATION | TEMPERATURE | PRESSURE | SPEED", "position": "공식 위치 또는 null", "axis": "공식 축 또는 null"}],
  "displayed_lists": [{"list_id": "목록 ID", "source_message_id": "메시지 ID", "kind": "equipment | alarm_equipment | cause | document", "items": [{"item_id": "안정 ID", "position": 1, "target_id": "실제 대상 ID"}]}],
  "pending": {"request": "이전 TurnPlan", "missing_fields": ["부족한 필드"], "candidate_list_id": "ID 또는 null"},
  "workflow": {
    "case_id": "사건 ID",
    "primary_equip_id": "공식 설비 ID",
    "primary_train_id": "공식 트레인 ID 또는 null",
    "phase": "problem_check | cause_review | action_planning | acting | report_ready | closed",
    "candidates": [{
      "id": "사건 안의 안정 후보 ID", "cause_code": "제공되는 공식 코드 또는 null", "name": "원인명",
      "status": "active | less_likely | on_hold | excluded | user_confirmed",
      "rank": "1 이상의 정수 또는 null(동률/평가 불가)",
      "evidence_refs": ["실제 청크 ID"],
      "supports": ["검증된 claim ID"], "contradicts": ["검증된 claim ID"], "unknown": ["미확인 조건 ID"],
      "history": [{"message_id": "변경 근거 메시지", "before": "이전 상태", "after": "이후 상태", "reason": "근거 있는 변경 이유"}]
    }],
    "observations": [{
      "id": "관측 ID", "subject_id": "공식 설비/부품 ID", "property": "관측 물리량/현상", "value": "수치/관측 내용/null",
      "unit": "단위 또는 null", "observed_at": "ISO8601 또는 null", "reported_at": "ISO8601",
      "certainty": "reported | uncertain | measured", "source": "user_report | sensor",
      "message_id": "출처 메시지 ID", "measurement_ref": "원천 관측 ID 또는 null", "supersedes": "정정하는 관측 ID 또는 null"
    }],
    "confirmed_cause": {"candidate_id": "후보 ID", "source": "user_report", "message_id": "명시 확인 진술 ID"},
    "checklist": {
      "id": "저장 ID", "kind": "inspection | action", "revision": "1 이상의 정수",
      "groups": [{"id": "그룹 ID", "order": 1, "title": "그룹명"}],
      "items": [{
        "item_id": "안정 ID", "group_id": "그룹 ID", "order": 1,
        "text": "짧은 실행 항목", "rationale": "필요 이유", "evidence_refs": ["청크 ID"],
        "prerequisites": ["먼저 충족할 item_id"],
        "verification_kind": "user_report | sensor | sensor_and_user",
        "done": false, "verification": "pending | verified | unknown | conflict",
        "proof": [{"source": "user_report | sensor", "ref": "메시지/관측 ID", "at": "ISO8601"}]
      }]
    },
    "checklist_history": ["이전 점검/조치 목록의 ID·revision·항목·증거 snapshot"],
    "retrieval_ledger": [{"fingerprint": "대상·질문·새 관측·자료버전 지문", "evidence_refs": ["청크 ID"], "result": "found | empty | failed"}]
  },
  "turn": {
    "request": {"stage": "S1 | S2 | S3 | S4 | S5 | S6", "operation": "작업별 enum"},
    "needs": {"telemetry": false, "documents": false, "relations": false, "candidate_review": false},
    "snapshot_at": "모든 현재 조회가 공유하는 기준 시각",
    "targets": {"scope_kind": "equipment | unit | train", "equip_ids": ["ID"], "tag_ids": ["ID"], "role": "primary | related | standby"},
    "new_observations": [], "evidence": [], "result": {}, "candidate_proposals": [],
    "checklist_patches": [], "missing_fields": [], "errors": [],
    "expansion_count": "0 | 1", "repair_count": "0 | 1"
  }
}
```

`pending`, `confirmed_cause`, `checklist`는 없으면 null이다. 숫자가 필요한 필드에서 위 설명 문자열을 실제 값으로 저장하지 않는다. `schema_version`은 API/State 마이그레이션용이고 DB 테이블 버전을 바꾸는 기능이 아니다.

`turn`은 매 턴 초기화한다. 워크플로·사건별 후보·명시 관측·완료 증거는 유지한다. UI가 다른 사건으로 전환하면 `case_id`에 맞는 snapshot을 복원한다. 병렬 tool 결과는 task ID로 모아 한 노드가 State patch를 만든다. 여러 노드가 후보 리스트를 동시에 통째로 덮어쓰지 않도록 한다. 목록은 ID 기반 upsert, 관측 정정은 `supersedes`로 연결하며 이력은 삭제하지 않는다.

## 4. 수치·관측·원인 판단의 규칙

### 4.1 시간과 센서

- 사용자 결정: **기본 추이는 알람 발생 1시간 전부터 현재까지**. 알람 상세의 `first_abnormal_at`을 우선 사용한다. 집계창 끝을 발생 시각처럼 쓰지 않는다. 시각이 없으면 이를 명시하고 설정된 최근 범위(초기 12시간)로 대체한다. 사용자 지정 시간 범위가 있으면 그것이 우선이다.
- 한 턴의 기준 시각 T는 실행 환경의 시간 공급자가 정한다. 운영은 현재 시각, 데모 재생은 명시한 설정 시각이다. 임의 날짜 하드코딩이나 센서마다 다른 end를 사용하지 않는다. 실제 `measured_at`과 오래된 관측 여부를 함께 반환한다.
- 현재 진행 판단 범위와 질문에서 요청한 범위와 `[T-7일, T]` 기준 범위를 각각 보존한다. “지난 3일” 요청이 7일 기준을 바꾸지 않는다.
- 7일 평균은 실제 표본의 `sum/count`로 계산한다. 서로 다른 표본 수의 평균을 그냥 평균내지 않는다. 현재 API에서 정확한 count를 얻지 못하면 평균 확정 대신 “비교 정보 부족”을 반환한다. 누락 비율/실제 관측 구간을 보여준다. 0인 평균에서 퍼센트 나눗셈을 하지 않는다.
- 센서 카드: 이름·값·단위·판정·측정 시각·현재 진행·7일 기준 비교·품질 정보·링크. 데이터가 부족해도 카드 항목은 남기고 `unknown`과 이유를 표시한다.
- 상승/하강/안정 판단은 유효 구간, 최소 관측 수, 허용 오차를 도구의 버전된 계산 정책으로 관리한다. 현장 기준이 없는 경우 “지속 상승”을 확정하지 않는다. 분석 모델이 수치를 직접 만들어내지 않는다.
- 알람의 표기 `총 2건`은 현재 DB의 **미해결 집계창** 기준인지, 별도 이벤트인지 명시한다. 기존 설비별 대표 순위 수를 총 알람 건수라고 부르지 않는다. 기본 표시 5개, 사용자가 3개 요청하면 3개, 10개 요청하면 10개(서버 페이지로 나누어도 총 요청 수 유지).

### 4.2 원인 갱신과 검색 비용

1. `interpret_turn`/주 작업의 추론에서 새 관측과 질문을 구조화한다. 단순 용어 질문이면 갱신할 관측 없음.
2. 같은 대상·같은 조건의 중복 관측은 재사용한다. 시간 변화·사용자 정정은 별개 관측으로 보존한다.
3. 관련 후보와 현재 보관한 근거만으로 지지/반박/미확인을 판단한다.
4. 새 증거를 기존 후보가 설명하지 못하거나 사용자가 새 원인 탐색을 요청하면 검색 확장을 검토한다. 같은 조건으로 S3/S5가 이미 검색했으면 그 결과를 재사용한다.
5. 확장 검색은 **턴당 최대 1회**, 새 증상/관측 자체로 검색한다. 검색 결과 상한은 초기 8청크로 두되 RAG 담당자와 조절한다. 추가 후보는 출처·적용성 검증 후 병합한다.
6. 후보를 단순 삭제하지 않는다. `less_likely`, `on_hold`, `excluded`와 근거를 남긴다. 새 증거가 나오면 다시 활성화할 수 있다. 정상이라는 사용자 보고 하나만으로 원인을 확정적으로 배제하지 않는다.
7. 표시 상위 5개와 내부 이력 보관은 다르다. 이미 후보가 5개 있다고 더 나은 신규 후보를 막지 않는다. 정확한 고장 확률은 출력하지 않는다.

현재 `rank_candidates`의 단순 지지 개수/과거 CONFIRMED 우선순위를 그대로 가져오면 같은 문제가 남는다. 후보별로 **같은 물리량·같은 대상·같은 시간·같은 조건**인지 비교한 claim을 사용한다. `진동 크기 상승`으로 `2X 피크`나 `순간 상승 뒤 복귀`까지 지지했다고 세지 않는다. 복합 조건은 분리하되 동일한 증거를 중복 점수로 세지 않는다. 검증된 지지·반박·미확인과 비교 이유로 순서를 설명하고, 우열 근거가 없으면 동률/판단 보류를 허용한다. 과거 사례 원인 상태는 출처 신뢰도 정보이지 이번 설비의 확정 사실이 아니다.

LLM은 해석과 근거 비교를 맡고, 코드는 존재하는 ID/출처·스키마·대상 범위·검색 횟수·단위·수치 계산을 검증한다. 정규식으로 뜻을 재분류하거나 특정 테스트 문장을 prompt에 넣지 않는다. 별도 품질검토 호출은 조건 비교/행동 항목처럼 오류 영향이 큰 결과에 제한하고, 일반 설명은 사실 참조 기반으로 한 번 생성한다.

### 4.3 체크리스트와 실제 수행

`done`은 수행 기록, `verification`은 검증 상태다. 주 트레인을 먼저 정지했다고 말하면 **정지한 사실을 기록**하되, 예비기 기동/부하 전환 선행 조건이 충족됐다고 자동 표시하지 않는다. `next_step`은 의존 조건을 충족한 미완 항목에서만 고른다.

운전 플래그와 센서값은 관측 가능한 조건만 확인한다. 공정 부하 전환, 가드 점검, 감압, 에너지 격리, LOTO는 센서 정상/정지값만으로 완료 처리할 수 없다. 사용자 확인이나 해당 시스템의 명시적 완료 증거가 필요하다. 체크리스트의 각 증거 출처를 기록한다. “기동했어” 이후 관련 필수 센서가 누락됐으면 기동 보고는 남기고 정상 여부는 미확인으로 둔다.

진행 보고 시 저장소의 최신 체크리스트를 읽어 UI 변경을 합친다. 갱신은 stable item_id와 revision(또는 합의된 items hash)로 조건부 patch한다. 충돌은 최신본 재조회 후 해당 항목만 1회 재검토한다. 전부 덮어쓰지 않는다. 실패한 항목을 재시도할 때 문서 검색·정상 생성 항목·이미 성공한 저장은 반복하지 않는다.

운전 중 비분해 점검은 해당 절차가 허용하는 관찰 수단만 제시한다. 도면·과거 사례의 파손 설명만으로 실행 방법을 만들지 않는다. 매뉴얼에 방법/상태 제약이 부족하면 무엇이 부족한지 알려준다. 사이트 예시의 절차는 합성 계약이며 실제 작업 지시서가 아니다.

## 5. 프론트·백엔드·RAG 연결 계약

### 5.1 현재 코드에서 확인한 간극

| 항목 | 현재 확인한 사실 | v3에 필요한 결정 |
|---|---|---|
| 트레인 | `master.train`, `equipment.train_id/name` 존재. API summary에는 없음 | 실제 필드 노출 및 권한 내 구성원 조회 |
| 공식 ID | migration 0008: TR-C2100 / TR-C2110, 예비 윤활계통 LOU-2110 | 표의 TR-2100/TR-2110/LOU-2100을 공식 데이터와 맞춤. 승인 별칭 아니면 자동 매핑 금지 |
| 별명 | EquipmentSummaryResponse.alias는 항상 null | 별명 카탈로그를 제공하거나 승인한 AI 설정 파일로 관리. 관리 주체 합의 |
| 예비 관계 | EquipmentDetail.related는 null, 공식 관계 API 없음 | 데이터 담당이 승인한 standby 관계와 적용 범위 제공. no_spare_score=0만으로 상대 ID 추정 금지 |
| DE/X/Y | TagRow에는 tag_id/type/unit/limits/value/time만 있음 | 태그 이름·위치·축·설비 연결 정보 제공. 이름 추측 금지 |
| 대기 관측 | seed/07_standby.sql에서 C-2110 current_value=null | null NORMAL 응답도 AI에서는 미확인. 데모 기동 후 실제 관측 생성 필요 |
| UI 선택 | AskRequest는 message_id/content만 허용 | 아래 선택 context 필드 또는 별도 context endpoint 계약 |
| 차트 | 현재 result_events는 link/context 등, chart 이벤트 없음 | 여러 태그·공통 기간의 chart 이벤트 및 패널 렌더링 |
| 체크리스트 | text/done/doc flat items, session당 한 목록 | JSONB item schema 확장, 그룹/ID/리비전/증거, 이전 점검 목록 snapshot 보존 |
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

각 노드는 `dict` patch만 반환한다. 도구/LLM 예외는 구조화 오류로 바꿔 성공 결과를 보존한다. 인증/권한 실패는 조회를 중단한다. 선택적 검색 실패는 기존 후보·사실을 지우지 않는다. write 도구는 소유권·expected revision·message_id idempotency를 검증한다. 답변 생성 실패와 이미 성공한 저장은 별개이므로 effect ledger에 저장 ID를 남기고 재시도 시 재사용한다. 기존 취소/stop 처리도 유지한다.

```python
# 설계 형태 예시. 아래 함수들을 지금 서비스에 구현했다는 뜻이 아니다.
parent.add_node("S2", build_telemetry_graph(deps).compile())
parent.add_node("S5", build_equipment_qa_graph(deps).compile())
parent.add_conditional_edges("route_request", choose_request_path, route_map)
for stage in ("S1", "S2", "S3", "S4", "S5", "S6"):
    parent.add_edge(stage, "POST")
parent.add_node("POST", build_workflow_update_graph(deps).compile())
parent.add_edge("POST", "verify_result")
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

1. 알람 개수 단위(집계창/이벤트/설비), 표시 순위 유지 방식과 대량 요청 페이지 정책.
2. 트레인/예비 관계·별명·태그 위치/축 및 필수 준비/정지 기준의 데이터 공급.
3. 현수님 검색 정책 버전과 외부 TPS 색인/적용성/문서 링크 계약.
4. checklist groups/item ID/revision/증거를 기존 JSONB·API·UI에 확장하는 방식과 과거 점검 목록 보존.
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

다음 섹션의 모든 노드/도구는 **등록·구현 예정 이름**이며, 재사용 열이 현재 실제 함수다. 이 이름을 현재 코드에 이미 존재하는 함수라고 해석하지 않는다.



## 8. 전체 오케스트레이션

요청 목적은 경로를, 업무 단계는 공통 후처리를 결정. S1~S6는 서로 직접 호출하지 않음.


```mermaid
flowchart TD
    load_context["load_context · 권한·대화 복원"]
    interpret_turn["interpret_turn · 요청·관측 함께 해석"]
    resolve_targets["resolve_targets · 지시 대상·센서 확정"]
    route_request["route_request · 요청 경로 선택"]
    clarify["clarify · 부족한 항목만 질문"]
    S1["S1 · S1 · 알람"]
    S2["S2 · S2 · 센서·진행"]
    S3["S3 · S3 · 원인 도출"]
    S4["S4 · S4 · 체크리스트"]
    S5["S5 · S5 · 설비 질의"]
    S6["S6 · S6 · 보고서"]
    POST["POST · 업무 단계별 후처리"]
    verify_result["verify_result · 사실·권한·출처 검증"]
    compose_answer["compose_answer · 한 번만 최종 응답"]
    validate_output["validate_output · 출력 계약 확인"]
    repair_answer["repair_answer · 문제 부분만 보완"]
    finish["finish · 결과 반환"]
    load_context --> interpret_turn
    interpret_turn --> resolve_targets
    resolve_targets --> route_request
    route_request -->|"S1"| S1
    route_request -->|"S2"| S2
    route_request -->|"S3"| S3
    route_request -->|"S4"| S4
    route_request -->|"S5"| S5
    route_request -->|"S6"| S6
    route_request -->|"대상/조건 부족"| clarify
    S1 --> POST
    S2 --> POST
    S3 --> POST
    S4 --> POST
    S5 --> POST
    S6 --> POST
    clarify -->|"업무 변경 없음"| verify_result
    POST --> verify_result
    verify_result --> compose_answer
    compose_answer --> validate_output
    validate_output -->|"정상 또는 1회 보완 후 사실만"| finish
    validate_output -->|"오류 + 보완 0회"| repair_answer
    repair_answer -->|"재검사"| validate_output
```


| 등록 예정 노드 | 실행 주체/위치 | 입력 | 출력/State | MCP | 현재 재사용 위치 / 조건 |

|---|---|---|---|---|---|

| `load_context` · 권한·대화 복원 | Python + MCP · AI API / `graph.py` | session_id, message_id, JWT 실행 컨텍스트 | unit_context, committed workflow, recent/relevant turns | get_user_scope | app.py / repository.py / memory.py — JWT와 비밀값은 State에 저장하지 않음. UI 선택도 권한 재검증 |

| `interpret_turn` · 요청·관측 함께 해석 | LLM + 구조 검증 · AI API / `graph.py` | question + 권한 내 유닛 이름 + 대화/선택/단계 | TurnPlan: request, target, references, observations, needs | 없음 | language.py.classify + Intent — S1~S6 중 주 작업 하나; 보고·질문·가설이 한 발화에 공존 가능. 예제 문장 하드코딩 없음 |

| `resolve_targets` · 지시 대상·센서 확정 | Python + MCP · AI API / `graph.py` | TurnPlan + displayed lists + active case | resolved targets / missing_fields / recalled result | resolve_equipment, list_equipment_tags | memory.py.resolve_reference / graph.py.resolve — 첫번째는 list_id+item_id로 연결. 새 명시 대상은 pending보다 우선. 명시 ID 불일치는 이전 대상으로 폴백 금지 |

| `route_request` · 요청 경로 선택 | 조건 함수 · AI API / `graph.py` | target resolution + request.kind + tool needs | S1  /  S2  /  S3  /  S4  /  S5  /  S6  /  clarify | 없음 | scope/resolve 조건부 라우팅 — 한 대상이 필요한 작업만 되묻기. 유닛·트레인 알람은 집합 허용. recall은 S5에서 기록으로 처리 |

| `clarify` · 부족한 항목만 질문 | LLM + 구조 검증 · AI API / `graph.py` | missing_fields, 후보, 확실히 확인된 조건 | turn.result=clarification, pending | 없음 | answers.py / language.py — 새 업무로 전환 가능. 조회 실패를 알람 없음이라고 말하지 않음 |

| `S1` · S1 · 알람 | 하위 StateGraph · AI API / `graph.py` | 확정 대상 + TurnPlan + workflow | turn.result / 근거 / 제안 변경 | 없음 | 기존 기능의 재배치 — 내부 그래프를 선택하면 실제 등록 예정 노드와 분기를 확인 |

| `S2` · S2 · 센서·진행 | 하위 StateGraph · AI API / `graph.py` | 확정 대상 + TurnPlan + workflow | turn.result / 근거 / 제안 변경 | 없음 | 기존 기능의 재배치 — 내부 그래프를 선택하면 실제 등록 예정 노드와 분기를 확인 |

| `S3` · S3 · 원인 도출 | 하위 StateGraph · AI API / `graph.py` | 확정 대상 + TurnPlan + workflow | turn.result / 근거 / 제안 변경 | 없음 | 기존 기능의 재배치 — 내부 그래프를 선택하면 실제 등록 예정 노드와 분기를 확인 |

| `S4` · S4 · 체크리스트 | 하위 StateGraph · AI API / `graph.py` | 확정 대상 + TurnPlan + workflow | turn.result / 근거 / 제안 변경 | 없음 | 기존 기능의 재배치 — 내부 그래프를 선택하면 실제 등록 예정 노드와 분기를 확인 |

| `S5` · S5 · 설비 질의 | 하위 StateGraph · AI API / `graph.py` | 확정 대상 + TurnPlan + workflow | turn.result / 근거 / 제안 변경 | 없음 | 기존 기능의 재배치 — 내부 그래프를 선택하면 실제 등록 예정 노드와 분기를 확인 |

| `S6` · S6 · 보고서 | 하위 StateGraph · AI API / `graph.py` | 확정 대상 + TurnPlan + workflow | turn.result / 근거 / 제안 변경 | 없음 | 기존 기능의 재배치 — 내부 그래프를 선택하면 실제 등록 예정 노드와 분기를 확인 |

| `POST` · 업무 단계별 후처리 | 하위 StateGraph · AI API / `graph.py` | turn.result + 관측 + workflow | 검증된 후보/체크리스트 변경 + phase | 없음 | 신규 workflow.py, 기존 reassess 재사용 — 단순 용어 질의는 통과. 원인 검토·조치 중인 경우만 필요한 변경 수행 |

| `verify_result` · 사실·권한·출처 검증 | Python 코드 · AI API / `graph.py` | typed result, proposals, evidence | verified facts / 제외 사유 / 부족한 정보 | 없음 | 현재 verify_result/language.py — 숫자·단위·시각·ID·인용 연결 검사. 문장 표현을 정규식으로 과도하게 제한하지 않음 |

| `compose_answer` · 한 번만 최종 응답 | LLM + 구조 검증 · AI API / `graph.py` | verified facts + 질문 + 변경 요약 | 설명 + facts/cards + citations + followups | 없음 | answers.py/language.py — 표·수치·링크는 코드 렌더링. LLM은 이유·비교·질문에 맞는 설명; 같은 안내 두 번 출력 금지 |

| `validate_output` · 출력 계약 확인 | 조건 함수 · AI API / `graph.py` | answer + typed cards + citations | valid  /  repair  /  facts_only | 없음 | graph.py.validate/answers.py — 사실 참조 오류만 1회 보완. 정상 표현/166점 등을 단순 숫자 존재 때문에 거부하지 않음 |

| `repair_answer` · 문제 부분만 보완 | LLM + 구조 검증 · AI API / `graph.py` | 오류 필드와 확인된 사실 | 수정 설명, repair_count+1 | 없음 | language.py의 제한 재시도 재사용 — 최대 1회. 계속 실패해도 확인된 카드·근거 유지 |

| `finish` · 결과 반환 | Python 코드 · AI API / `graph.py` | 검증된 응답·State patch | app.py에 결과 반환 → 완료 저장·SSE | 없음 | app.py.result_events / repo.finish — 그래프 밖 기존 accept/stop/finish·시도별 체크포인트 유지. 실패 턴의 임시 State를 다음 턴에 섞지 않음 |


## 9. S1 · 알람 확인

권한·설비 집합을 먼저 고정하고, 조회 결과에서 정렬·개수·선택 목록을 만든다.


```mermaid
flowchart TD
    read_alarms["read_alarms · 범위 내 미해결 알람"]
    alarm_gate["alarm_gate · 조회 상태 확인"]
    rank_alarms["rank_alarms · 정렬·개수·추천 구성"]
    remember_list["remember_list · 선택 가능한 목록 보존"]
    no_alarms["no_alarms · 빈 범위 결과"]
    unavailable["unavailable · 부분 실패 표시"]
    result["result · 알람 결과 반환"]
    read_alarms --> alarm_gate
    alarm_gate -->|"성공·결과 있음"| rank_alarms
    alarm_gate -->|"성공·0건"| no_alarms
    alarm_gate -->|"실패"| unavailable
    rank_alarms --> remember_list
    remember_list --> result
    no_alarms --> result
    unavailable --> result
```


| 등록 예정 노드 | 실행 주체/위치 | 입력 | 출력/State | MCP | 현재 재사용 위치 / 조건 |

|---|---|---|---|---|---|

| `read_alarms` · 범위 내 미해결 알람 | Python + MCP · AI API / `subgraphs/alarms.py` | resolved equip_ids, requested limit/cursor | alarm rows, count, timestamps | summarize_unresolved_alarms | s1_read — 설비/유닛/트레인 공통. 오류는 unavailable |

| `alarm_gate` · 조회 상태 확인 | 조건 함수 · AI API / `subgraphs/alarms.py` | tool result | ok  /  empty  /  unavailable | 없음 | 기존 도구 오류 처리 — 빈 결과는 조회가 성공했을 때만 |

| `rank_alarms` · 정렬·개수·추천 구성 | Python 코드 · AI API / `subgraphs/alarms.py` | alarm rows, requested N | items, total counts, first recommendation | 없음 | s1_render의 수치/링크 구성 — 명시 N개 우선, 미지정 5개; 많은 결과는 다음 페이지. 점수 임의 재계산 없음 |

| `remember_list` · 선택 가능한 목록 보존 | Python 코드 · AI API / `subgraphs/alarms.py` | 표시 순서 + alarm/equipment/tag IDs | displayed_lists에 list_id/item_id 저장 | 없음 | memory.py.alarm_listing — 첫번째→그 목록의 첫 항목. 과거 다른 목록과 구분하고 동일 session만 |

| `no_alarms` · 빈 범위 결과 | Python 코드 · AI API / `subgraphs/alarms.py` | 성공 조회 + total=0 | 범위/시각/0건 명시 | 없음 | 기존 빈 결과 처리 — 등록 안 됨·권한 없음·연결 실패와 구분 |

| `unavailable` · 부분 실패 표시 | Python 코드 · AI API / `subgraphs/alarms.py` | tool error + 성공한 결과 | unavailable + 재시도 정보 | 없음 | errors.py — 검색 범위를 넓혀 다른 설비로 대체하지 않음 |

| `result` · 알람 결과 반환 | Python 코드 · AI API / `subgraphs/alarms.py` | 위 결과 | turn.result kind=alarms | 없음 | 기존 S1 재사용 — 전체 답변은 MAIN에서 생성 |


## 10. S2 · 센서·추이·진행 확인

기존 현재 상태(S2)와 추이(S3)를 합친다. 조치 중 절차 질문에는 필요한 근거만 추가 조회.


```mermaid
flowchart TD
    plan_telemetry["plan_telemetry · 센서·기간 계획"]
    read_telemetry["read_telemetry · 관측·시계열 읽기"]
    telemetry_gate["telemetry_gate · 데이터 충분한가"]
    analyze_telemetry["analyze_telemetry · 수치·비교 계산"]
    procedure_gate["procedure_gate · 절차 근거가 필요한가"]
    read_procedure["read_procedure · 필요한 절차 보강"]
    unavailable["unavailable · 조회 불가 결과"]
    result["result · 센서·차트 결과 반환"]
    plan_telemetry --> read_telemetry
    read_telemetry --> telemetry_gate
    telemetry_gate -->|"전체 또는 일부 유효"| analyze_telemetry
    telemetry_gate -->|"전부 실패/없음"| unavailable
    analyze_telemetry --> procedure_gate
    procedure_gate -->|"기존 근거 충분/불필요"| result
    procedure_gate -->|"절차 근거 부족"| read_procedure
    read_procedure -->|"근거 또는 부족 사유"| result
    unavailable --> result
```


| 등록 예정 노드 | 실행 주체/위치 | 입력 | 출력/State | MCP | 현재 재사용 위치 / 조건 |

|---|---|---|---|---|---|

| `plan_telemetry` · 센서·기간 계획 | Python 코드 · AI API / `subgraphs/telemetry.py` | TurnPlan + 실제 태그/알람 + T | N개 태그; now/requested/baseline 세 범위 | 없음 | resolve + s3_read 재구성 — 문제=실제 알람 태그, 전부=전체, 특정=지정 태그. 기본 시작=first_abnormal_at-1h; 사용자 기간 우선 |

| `read_telemetry` · 관측·시계열 읽기 | Python + MCP · AI API / `subgraphs/telemetry.py` | 계획된 태그/시간 범위 | snapshots, series, interval, coverage | get_equipment_status, analyze_sensor_trend, get_abnormal_interval_detail | s2_read/s3_read/s3_interval — 같은 요청에서 공통 end=T. 중복 범위 재사용; 독립 센서 조회만 제한 병렬. 계획에 없는 도구는 생략 |

| `telemetry_gate` · 데이터 충분한가 | 조건 함수 · AI API / `subgraphs/telemetry.py` | 각 조회 결과/시각/유효 표본 | complete  /  partial  /  unavailable | 없음 | 기존 결과 검사 확장 — null NORMAL은 관측 없음. 7일 부족은 7일 평균이라고 표시하지 않음 |

| `analyze_telemetry` · 수치·비교 계산 | Python 코드 · AI API / `subgraphs/telemetry.py` | 유효한 snapshots/series | current/progression/baseline7d, chart panels | 없음 | tools.py / backend SensorService / s3_render — 평균 가중·단위 검증, 상승 시점은 관측 범위. 시간 선후와 인과는 분리 |

| `procedure_gate` · 절차 근거가 필요한가 | 조건 함수 · AI API / `subgraphs/telemetry.py` | TurnPlan.needs.procedure, 현재 근거 | reuse  /  retrieve | 없음 | 공통 근거 계획 — 순수 센서 질의는 RAG 없음. 격리 후 점검/조치 중 질문은 근거 필요 |

| `read_procedure` · 필요한 절차 보강 | Python + MCP · AI API / `subgraphs/telemetry.py` | 절차 질문 + 적용 설비/상태 | procedure evidence / 부족 정보 | get_document_evidence, search_knowledge | 기존 s4_search의 retrieval 경계 — 재사용→부족할 때 검색. 운전·정지·격리 조건 보존 |

| `unavailable` · 조회 불가 결과 | Python 코드 · AI API / `subgraphs/telemetry.py` | tool errors | 확인 못한 센서/기간과 재시도 안내 | 없음 | errors.py — unknown을 정상/정지로 바꾸지 않음 |

| `result` · 센서·차트 결과 반환 | Python 코드 · AI API / `subgraphs/telemetry.py` | fixed facts + 요청 범위 설명 근거 | turn.result kind=telemetry; charts[] | 없음 | s2_render/s3_render — POST가 업무 단계에 따라 체크리스트를 검토. S2 자체가 실제 장치를 제어하지 않음 |


## 11. S3 · 원인 후보 도출

새로운 원인 분석 요청을 담당. 현재 관측을 다시 읽고 적용 가능한 문서에서 최대 5개를 제시.


```mermaid
flowchart TD
    read_observations["read_observations · 현재 관측 갱신"]
    search_causes["search_causes · 증상으로 근거 검색"]
    reason_causes["reason_causes · 근거와 후보 연결"]
    ground_causes["ground_causes · 적용성·인용 검증"]
    propose_candidates["propose_candidates · 우선순위·변경 제안"]
    insufficient["insufficient · 근거 부족 정리"]
    result["result · 진단 제안 반환"]
    read_observations -->|"현재값 부족도 명시"| search_causes
    search_causes -->|"검색 실패면 빈 근거와 오류"| reason_causes
    reason_causes --> ground_causes
    ground_causes -->|"유효 후보 있음"| propose_candidates
    ground_causes -->|"근거 없음/부적용"| insufficient
    propose_candidates --> result
    insufficient --> result
```


| 등록 예정 노드 | 실행 주체/위치 | 입력 | 출력/State | MCP | 현재 재사용 위치 / 조건 |

|---|---|---|---|---|---|

| `read_observations` · 현재 관측 갱신 | Python + MCP · AI API / `subgraphs/diagnosis.py` | primary equipment + related symptom tags | 관측값·시각·판정, 누락 | get_equipment_status | 기존 S4.s2_read — 과거 사례의 확정 상태와 현재 원인 확정을 분리 |

| `search_causes` · 증상으로 근거 검색 | Python + MCP · AI API / `subgraphs/diagnosis.py` | 현재 증상 + 대상 + 사용자 관측 | 적용 가능한 ranked chunks | search_knowledge | s4_search / Corpus 경계 — RAG 공급자 우선순위 유지. 후보 이름만 검색해서 새 원인을 막지 않음 |

| `reason_causes` · 근거와 후보 연결 | LLM + 구조 검증 · AI API / `subgraphs/diagnosis.py` | observations + chunks | candidate proposals + supports/contradicts/unknown | 없음 | s4_ground / language.py — 주파수 패턴을 진동 크기와 같은 것으로 판정하지 않음. 증거 없는 정확한 확률 생성 금지 |

| `ground_causes` · 적용성·인용 검증 | 조건 함수 · AI API / `subgraphs/diagnosis.py` | candidate proposals | valid candidates  /  none | 없음 | language.py.verify_causes / ranking.py — 각 원인 최소 1개 실제 청크/페이지. case CONFIRMED는 과거 사례 메타데이터 |

| `propose_candidates` · 우선순위·변경 제안 | Python 코드 · AI API / `subgraphs/diagnosis.py` | 검증한 후보와 비교 이유 | candidate_update_proposal, visible top5 | 없음 | rank_candidates 개선 — 동률은 동률. 기존 후보 이력 보존, 5개는 표시 한도. 증상 적합도 우선, 과거 확정 여부로 현재 최유력 만들지 않음 |

| `insufficient` · 근거 부족 정리 | Python 코드 · AI API / `subgraphs/diagnosis.py` | 누락 관측/근거, 실패 원인 | 추가 확인 질문, 원인 미정 | 없음 | 기존 근거 부족 분기 — 3개/5개 채우려고 근거 없는 원인을 생성하지 않음 |

| `result` · 진단 제안 반환 | Python 코드 · AI API / `subgraphs/diagnosis.py` | 제안 + 문서 링크 | turn.result kind=causes | 없음 | s4_render 일부 재사용 — 후보의 영구 반영은 POST 한 곳에서. 현장 확인 항목 함께 제안 |


## 12. S4 · 점검·조치 체크리스트

점검/조치 모드는 같게 흘리고, 절차 제약·그룹·선행 조건만 다르게 구성.


```mermaid
flowchart TD
    checklist_context["checklist_context · 기존 목록·현장 제약"]
    preparation_gate["preparation_gate · 조치 준비 정보가 필요한가"]
    read_standby["read_standby · 예비 관계·준비 조건 확인"]
    read_instructions["read_instructions · 방법과 선행 조건 조회"]
    draft_checklist["draft_checklist · 실행 항목·이유 생성"]
    validate_checklist["validate_checklist · 항목별 검증"]
    repair_items["repair_items · 실패 항목만 보완"]
    save_checklist["save_checklist · 검증한 목록 저장"]
    hold["hold · 생성/저장 불가 보류"]
    result["result · 체크리스트·이유 반환"]
    checklist_context --> preparation_gate
    preparation_gate -->|"점검 / 준비 정보 유효"| read_instructions
    preparation_gate -->|"조치 + 준비 정보 부족"| read_standby
    read_standby -->|"미확인 조건도 보존"| read_instructions
    read_instructions --> draft_checklist
    draft_checklist --> validate_checklist
    validate_checklist -->|"유효 항목 있음·오류 없음/보완 완료"| save_checklist
    validate_checklist -->|"오류 + 보완 0회"| repair_items
    repair_items --> validate_checklist
    validate_checklist -->|"실행 가능한 항목 없음"| hold
    save_checklist -->|"저장 성공"| result
    save_checklist -->|"저장 실패"| hold
    hold --> result
```


| 등록 예정 노드 | 실행 주체/위치 | 입력 | 출력/State | MCP | 현재 재사용 위치 / 조건 |

|---|---|---|---|---|---|

| `checklist_context` · 기존 목록·현장 제약 | Python + MCP · AI API / `subgraphs/checklist.py` | kind, case, operating mode | 기존 checklist/revision + 생성 조건 | get_action_checklist | s4_render / checklist_exclusions — 점검=비분해·운전 중 제약, 조치=정지·격리 등의 절차 조건. 기존 체크 기록 보존 |

| `preparation_gate` · 조치 준비 정보가 필요한가 | 조건 함수 · AI API / `subgraphs/checklist.py` | checklist.kind + 적용 절차 + 관계/상태 캐시 | read_standby  /  read_instructions | 없음 | 신규 조건 함수 — S5를 거치지 않고 조치 체크리스트를 바로 요청해도 누락 없이 준비 정보를 확인 |

| `read_standby` · 예비 관계·준비 조건 확인 | Python + MCP · AI API / `subgraphs/checklist.py` | 주 트레인 + 조치 목적 | 공식 예비 관계·현재 상태·미확인 준비 조건 | get_related_assets, get_equipment_status | 신규 공통 helper · v3 S5와 공유 — 존재/현재 운전/기동 준비는 구분. 운전 전 준비 조건은 절차에 근거; 아직 정지한 예비기라는 이유만으로 목록 생성 자체를 금지하지 않음 |

| `read_instructions` · 방법과 선행 조건 조회 | Python + MCP · AI API / `subgraphs/checklist.py` | 원인/목적 + 운전 상태 + existing evidence | manual procedure + source links | get_document_evidence, search_knowledge | 체크리스트용 근거 보강 로직 — 원인 설명/판단 근거만 있는 청크를 실행 항목으로 저장하지 않음. 기존 근거가 충분하면 새 검색 생략 |

| `draft_checklist` · 실행 항목·이유 생성 | LLM + 구조 검증 · AI API / `subgraphs/checklist.py` | 절차 근거 + 제약 + 기존 목록 | groups, short actions, rationale, prerequisites | 없음 | Language checklist 생성 재사용 — 반드시 수단/행동. 운전 중 가드 개방 등은 절차가 허용하지 않으면 제외 |

| `validate_checklist` · 항목별 검증 | 조건 함수 · AI API / `subgraphs/checklist.py` | draft + references + operating mode | valid / repair / no_safe_items | 없음 | 기존 checklist review 검증 — 동작·적용성·인용·선행 조건 확인. 정상 항목은 유지하고 잘못된 항목만 수정 |

| `repair_items` · 실패 항목만 보완 | LLM + 구조 검증 · AI API / `subgraphs/checklist.py` | invalid item IDs + reasons | 수정 항목, repair_count+1 | 없음 | 기존 부분 재시도 재사용 — 생성 전체를 다시 돌리지 않음. 1회 후도 실패면 해당 항목만 제외/보류 |

| `save_checklist` · 검증한 목록 저장 | Python + MCP · AI API / `subgraphs/checklist.py` | validated items/groups + idempotency key | checklist ID, revision | save_action_checklist | repository.save_checklist — 동일 요청 재시도 중복 방지. 생성 자체는 작업 수행 완료가 아님 |

| `hold` · 생성/저장 불가 보류 | Python 코드 · AI API / `subgraphs/checklist.py` | 근거 부족/저장 실패 | 빠진 절차와 저장 여부 | 없음 | 기존 오류 결과 — 저장 실패인데 저장했다고 말하지 않음. 유효한 초안은 별도로 보여줄 수 있음 |

| `result` · 체크리스트·이유 반환 | Python 코드 · AI API / `subgraphs/checklist.py` | 저장 목록 + rationale/citations | turn.result kind=checklist | 없음 | s4_render의 카드 출력 — UI에는 짧은 행동, 본문에는 항목별 이유/출처. POST에서 다음 실행 항목 결정 |


## 13. S5 · 설비 질의응답

용어·현장 관측·원인 토론·조치 추천·과거 대화를 공통 근거 흐름으로 처리.


```mermaid
flowchart TD
    plan_evidence["plan_evidence · 기존 정보로 충분한가"]
    retrieve_evidence["retrieve_evidence · 부족한 근거 보강"]
    relation_gate["relation_gate · 예비기 조회가 필요한가"]
    read_relations["read_relations · 예비 관계·상태 읽기"]
    reason_answer["reason_answer · 질문 답과 근거 정리"]
    result["result · 질의 결과 반환"]
    plan_evidence -->|"필요한 근거 부족"| retrieve_evidence
    plan_evidence -->|"기존 근거/기록 충분"| relation_gate
    retrieve_evidence -->|"부분 실패도 명시"| relation_gate
    relation_gate -->|"조치에 예비 관계 필요"| read_relations
    relation_gate -->|"불필요/검증된 캐시"| reason_answer
    read_relations --> reason_answer
    reason_answer --> result
```


| 등록 예정 노드 | 실행 주체/위치 | 입력 | 출력/State | MCP | 현재 재사용 위치 / 조건 |

|---|---|---|---|---|---|

| `plan_evidence` · 기존 정보로 충분한가 | 조건 함수 · AI API / `subgraphs/equipment_qa.py` | TurnPlan + 현재 근거/관측/회상 결과 | reuse  /  retrieve  /  related | 없음 | classify/resolve_reference + s4_search — 단순 현장 보고도 여기로. 매번 RAG 호출하지 않음; 회상은 실제 기록을 그대로 참조 |

| `retrieve_evidence` · 부족한 근거 보강 | Python + MCP · AI API / `subgraphs/equipment_qa.py` | 질문 + 적용 대상 + 필요한 센서 | documents + optional observations | search_knowledge, get_document_evidence, get_equipment_status | s4_search + s2_read — 베어링 일반 증상 질문이면 문서 확인 후 실제 온도 조회. 문서 질문도 필요하면 DB 보조 가능 |

| `relation_gate` · 예비기 조회가 필요한가 | 조건 함수 · AI API / `subgraphs/equipment_qa.py` | action intent + 절차 요구 + 관계 캐시 | related  /  reason | 없음 | 신규 조건 함수 — 조치 추천/예비 전환 필요시에만. 모든 용어 질문에서 조회하지 않음 |

| `read_relations` · 예비 관계·상태 읽기 | Python + MCP · AI API / `subgraphs/equipment_qa.py` | 공식 train/equip ID | standby candidates + observed state | get_related_assets, get_equipment_status | 기존 상태 조회 + 관계 도구 추가 — 예비기 존재와 기동 가능은 별개. 태그 누락/null이면 준비 완료로 판정하지 않음 |

| `reason_answer` · 질문 답과 근거 정리 | LLM + 구조 검증 · AI API / `subgraphs/equipment_qa.py` | 기존+추가 근거, 사용자 보고 | answer facts, observations, candidate/action proposals | 없음 | language.py / s4_ground 일부 — 잘 모르겠다는 관측은 uncertain. bolt hypothesis는 실제 확인 진술과 구분. 최종 문장은 MAIN에서 1회 |

| `result` · 질의 결과 반환 | Python 코드 · AI API / `subgraphs/equipment_qa.py` | 질문에 대한 근거/제안 | turn.result kind=qa/recall/action_advice | 없음 | 기존 S4 응답 context 재사용 — 원인 검토 단계라면 POST가 관련 후보를 갱신. 일반 Q&A면 그대로 통과 |


## 14. S6 · 보고서 초안

현재 case의 사실·현장 보고·조치 기록을 구분해 초안 작성. 제출/확정은 사용자.


```mermaid
flowchart TD
    report_gate["report_gate · 조회인가 생성인가"]
    read_report["read_report · 기존 초안 조회"]
    collect_facts["collect_facts · 보고 사실 모으기"]
    draft_report["draft_report · 필드별 초안 작성"]
    validate_report["validate_report · 필수값·근거 검사"]
    save_report["save_report · 초안 저장"]
    missing["missing · 필요한 사실만 확인"]
    result["result · 보고서 링크 반환"]
    report_gate -->|"조회"| read_report
    report_gate -->|"생성"| collect_facts
    read_report --> result
    collect_facts --> draft_report
    draft_report --> validate_report
    validate_report -->|"필드/근거 충족"| save_report
    validate_report -->|"필수 사실 부족"| missing
    save_report -->|"성공"| result
    save_report -->|"실패"| missing
    missing --> result
```


| 등록 예정 노드 | 실행 주체/위치 | 입력 | 출력/State | MCP | 현재 재사용 위치 / 조건 |

|---|---|---|---|---|---|

| `report_gate` · 조회인가 생성인가 | 조건 함수 · AI API / `subgraphs/report.py` | request + report_id + case | read  /  collect | 없음 | 기존 S5.s5_gate — 예상 원인을 최종 확정 원인으로 승격하지 않음 |

| `read_report` · 기존 초안 조회 | Python + MCP · AI API / `subgraphs/report.py` | report_id | draft | get_report_draft | s5_persist — 다른 사용자/대화의 보고서 접근 금지 |

| `collect_facts` · 보고 사실 모으기 | Python + MCP · AI API / `subgraphs/report.py` | case + 완료 진술 + 센서/문서 references | report facts, latest checklist, missing fields | get_action_checklist, get_document_evidence | s5_gate + memory/repository — 작업 전후 관측은 시각 포함. 실제 완료와 확인 못한 항목 분리 |

| `draft_report` · 필드별 초안 작성 | LLM + 구조 검증 · AI API / `subgraphs/report.py` | 확인된 facts + 질문 | report fields + source refs | 없음 | 기존 보고서 작성 로직 확장 — 원인/조치/결과/잔여 위험/발생 시각. 없는 사실은 미확인 |

| `validate_report` · 필수값·근거 검사 | 조건 함수 · AI API / `subgraphs/report.py` | report fields + completion proof | save  /  missing | 없음 | 기존 완료/evidence gate — 필수 값 미확인인데 API 저장 불가면 그 값만 질문. 허용되는 빈 초안은 저장 |

| `save_report` · 초안 저장 | Python + MCP · AI API / `subgraphs/report.py` | verified fields + message_id | report_id, DRAFT | save_report_draft | s5_persist / repository.save_report — 같은 요청 중복 저장 금지. 수정 요청은 기존 초안 처리 계약 필요 |

| `missing` · 필요한 사실만 확인 | Python 코드 · AI API / `subgraphs/report.py` | missing fields / write failure | 부족 항목, 미저장 초안 | 없음 | 기존 부족 정보 분기 — 원인·결과 자동 날조로 제출하지 않음 |

| `result` · 보고서 링크 반환 | Python 코드 · AI API / `subgraphs/report.py` | draft or missing fields | turn.result kind=report | 없음 | s5_render — 사람 검토 후 최종 제출; 보고서 생성이 설비 안전 판정은 아님 |


## 15. 공통 · 업무 단계 후처리

요청 목적과 별도로 원인 검토/조치 진행 상태에 적용. 실제 변경이 없으면 비용 없이 통과.


```mermaid
flowchart TD
    phase_gate["phase_gate · 어떤 갱신이 필요한가"]
    review_candidates["review_candidates · 기존 후보 재검토"]
    expansion_gate["expansion_gate · 새 후보 검색 조건"]
    expand_causes["expand_causes · 새 관측으로 한 번 검색"]
    ground_expansion["ground_expansion · 추가 후보 검증"]
    merge_candidates["merge_candidates · 원인 상태 반영"]
    read_progress["read_progress · 최신 체크·관측 모으기"]
    verify_progress["verify_progress · 완료 증거·선행 조건 검사"]
    save_progress["save_progress · 검증한 항목만 갱신"]
    apply_transition["apply_transition · 진행 단계·다음 행동"]
    result["result · 후처리 결과 반환"]
    phase_gate -->|"검증된 원인 제안 / 검토 중 새 근거"| review_candidates
    phase_gate -->|"조치 추천·진행 / 조치 목록 생성"| read_progress
    phase_gate -->|"변경 없음"| result
    review_candidates --> expansion_gate
    expansion_gate -->|"추가 탐색 필요·한도 내"| expand_causes
    expansion_gate -->|"기존 근거 충분/이미 검색"| merge_candidates
    expand_causes --> ground_expansion
    ground_expansion --> merge_candidates
    merge_candidates -->|"체크 항목 변경 없음"| apply_transition
    merge_candidates -->|"같은 관측으로 점검 항목 확인 가능"| read_progress
    read_progress --> verify_progress
    verify_progress -->|"검증된 변경 있음"| save_progress
    verify_progress -->|"변경 없음/부족 정보"| apply_transition
    save_progress -->|"충돌 + 재시도 0회"| read_progress
    save_progress -->|"성공/재시도 소진"| apply_transition
    apply_transition --> result
```


| 등록 예정 노드 | 실행 주체/위치 | 입력 | 출력/State | MCP | 현재 재사용 위치 / 조건 |

|---|---|---|---|---|---|

| `phase_gate` · 어떤 갱신이 필요한가 | 조건 함수 · AI API / `workflow.py` | phase + 새 관측 + proposals + completed task | cause  /  action  /  pass | 없음 | 신규 workflow.py — phase만으로 매 턴 검색하지 않음. 의미 있는 새 사실/후보 제안/진행 보고가 있을 때만 |

| `review_candidates` · 기존 후보 재검토 | LLM + 구조 검증 · AI API / `workflow.py` | 새 관측 + 현재 후보/근거 + task proposals | support/contradict/unknown + expansion_needed | 없음 | reassess_ground / judge_observation 재사용 — S3가 이미 검증한 제안은 모델 재호출 없이 전달. 현재 자료로 관련 후보만 대조. 새 증언의 대상·시각·물리량 불일치면 센서와 모순이라 단정하지 않음 |

| `expansion_gate` · 새 후보 검색 조건 | 조건 함수 · AI API / `workflow.py` | review result + retrieval ledger | expand  /  merge | 없음 | 신규 코드 정책 — 새 설명 필요/기존 후보 설명 불가/명시 추가 요청 + 동일 조건 미검색 + 이번 턴 확장 0회일 때만 |

| `expand_causes` · 새 관측으로 한 번 검색 | Python + MCP · AI API / `workflow.py` | unexplained observation + scope | 추가 문서 근거 | search_knowledge | reassess_search 재사용 — 기존 후보명에 제한하지 않음. 이번 턴 S3/S5에서 같은 검색했으면 생략 |

| `ground_expansion` · 추가 후보 검증 | LLM + 구조 검증 · AI API / `workflow.py` | 추가 근거 + 관측 | 검증 가능한 new candidate proposals | 없음 | language.py.verify_causes / tools.checklist_source_issues — 근거 없는 후보 추가 금지. 검색 실패 시 기존 후보 보존 |

| `merge_candidates` · 원인 상태 반영 | Python 코드 · AI API / `workflow.py` | 검증된 proposals + 기존 후보 | candidates upsert + delta + phase | 없음 | ranking.py 개선 + workflow.py — 추가/낮춤/보류/제외 이력 보존. 사용자 확인은 user_confirmed; historical confirmed와 다름. top5 표시 |

| `read_progress` · 최신 체크·관측 모으기 | Python + MCP · AI API / `workflow.py` | action report + checklist ID + cached observations | latest checklist/revision, required measurements | get_action_checklist, get_equipment_status | 기존 repo 소유권/상태 조회 — S2가 방금 같은 센서 읽었으면 재호출 없음. 사용자 UI 체크도 반영 |

| `verify_progress` · 완료 증거·선행 조건 검사 | Python 코드 · AI API / `workflow.py` | 사용자 보고/센서/절차 dependency DAG | item patches, missing prerequisites, next allowed step | 없음 | 신규 workflow.py + 기존 검증 — 현장 수행 사실은 순서가 틀려도 기록. 정지값으로 격리/LOTO/부하전환 완료 추정 금지 |

| `save_progress` · 검증한 항목만 갱신 | Python + MCP · AI API / `workflow.py` | patches + expected revision | updated checklist or conflict | update_action_checklist | repository.py 원자 갱신 확장 — 충돌은 1회 재조회 후 항목별 재검토; 계속 충돌하면 보류. 실패 항목만 재시도 |

| `apply_transition` · 진행 단계·다음 행동 | Python 코드 · AI API / `workflow.py` | candidate/checklist changes + missing prerequisites | phase, next_step, final cause if explicit | 없음 | 신규 workflow.py — 유력 원인은 confirmed 아님. 실제 완료 진술만 보관, 필수 확인 미완이면 보고서에 남김 |

| `result` · 후처리 결과 반환 | Python 코드 · AI API / `workflow.py` | delta + next step or no change | workflow patch + answer context | 없음 | 신규 공통 결과 — 최종 답변이 이전 후보/이전 체크 상태를 설명하지 않도록 compose보다 앞에 배치 |


## 16. MCP 도구 계약

현재 12개 도구의 경계를 유지하고, 필요한 3개를 추가하는 제안이다. 아래 출력은 핵심 계약의 예이며 전체 JSON Schema 구현은 다음 단계다. 공통 반환은 `{data, error, meta}`로 통일하고 실패/빈 결과를 구분한다. 인증은 런타임 컨텍스트로만 전달한다.


### `get_user_scope` · 재사용

JWT의 사용자에게 허용된 유닛 그룹·유닛만 반환

입력:
```json
{}
```

출력 핵심:
```json
{
  "unit_groups": [
    {
      "unit_group_id": "UG-01",
      "units": [
        {
          "unit_id": "UNIT-A",
          "unit_name": "분해가스 압축"
        }
      ]
    }
  ]
}
```

구현: mcp_server.py → tools.py / get_user_scope. 인증 정보는 실행 컨텍스트에만 주입

의존성: AI 내부


### `resolve_equipment` · 확장

설비·유닛·트레인 조건을 교집합으로 확인. 명시 ID는 정확 조회

입력:
```json
{
  "query": "사용자 원문",
  "conditions": [],
  "scope_kind": "equipment | unit | train",
  "many": true
}
```

출력 핵심:
```json
{
  "status": "resolved | ambiguous | not_found | missing_information | conflict | unavailable",
  "scope": {
    "unit_id": "UNIT-A",
    "train_id": null
  },
  "equipment": [],
  "missing_fields": [],
  "matched_by": "id | official_name | approved_alias | attributes"
}
```

구현: equipment_resolver.py의 카탈로그 검증 재사용. process_name은 unit_name 어댑터로 호환. 별명은 승인 목록/유일한 속성 조합으로 확인; LLM의 추측을 확정하지 않음

의존성: BE: train_id/name 노출. 별명 사전의 관리 주체·제공 방식 합의 필요


### `list_equipment_tags` · 확장

태그의 실제 위치·축·이름으로 N개 센서 선택

입력:
```json
{
  "equip_id": "C-2100"
}
```

출력 핵심:
```json
{
  "tags": [
    {
      "tag_id": "태그 ID",
      "sensor_type": "VIBRATION",
      "display_name": "DE X축 진동",
      "position": "DE",
      "axis": "X",
      "unit": "µm",
      "limits": {}
    }
  ]
}
```

구현: tools.py의 기존 tags 반환 재사용. 위치/축은 새 계약이며 태그 문자열만으로 추측 금지

의존성: BE/DB 담당: 현재 TagRow는 위치·축·표시 이름 없음. 제공할 실제 필드 합의


### `get_equipment_status` · 재사용

운전 플래그·현재값·판정·시각 읽기

입력:
```json
{
  "equip_id": "C-2100"
}
```

출력 핵심:
```json
{
  "equip_id": "C-2100",
  "is_running": true,
  "tags": [],
  "recent_alarms": []
}
```

구현: tools.py의 BusinessTools.get → EquipmentDetail. current_value=null은 NORMAL 응답이어도 확인 불가로 처리

의존성: AI 내부


### `summarize_unresolved_alarms` · 확장

해결하지 않은 알람 및 설비별 우선 확인 목록

입력:
```json
{
  "equip_ids": [
    "C-2100",
    "T-2100"
  ],
  "limit": 5,
  "cursor": null
}
```

출력 핵심:
```json
{
  "total_alarm_windows": 2,
  "total_equipment": 2,
  "items": [
    {
      "equip_id": "C-2100",
      "rank": 1,
      "priority_score": 166,
      "tag_ids": [
        "VI-C2100-01"
      ]
    }
  ],
  "next_cursor": null,
  "as_of": "ISO8601"
}
```

구현: 기존 backend 우선순위 유지, 코드가 필터·개수 적용. 명시 N은 존중, 미지정 5. 알람 집계창 개수와 설비 수 분리

의존성: BE: 알람 전체 건수/페이지 및 first_abnormal_at 노출 범위 확인. 현재 대표 설비 집계를 이벤트 수로 표시하지 않음


### `analyze_sensor_trend` · 확장

임의 기간의 센서 시계열과 집계 품질

입력:
```json
{
  "tag_id": "센서 ID",
  "start": "ISO8601",
  "end": "ISO8601",
  "resolution": "auto"
}
```

출력 핵심:
```json
{
  "start": "ISO8601",
  "end": "ISO8601",
  "points": [],
  "stats": {
    "mean": null,
    "count": 0
  },
  "coverage": {
    "expected": 0,
    "valid": 0,
    "fraction": 0
  },
  "direction": "rising | falling | stable | unknown"
}
```

구현: tools.py 기존 hours/end를 from/to로 확장; backend SensorController의 from/to 조회 재사용. 평균은 원시 count 가중 집계; 빈 값은 0으로 보간하지 않음

의존성: BE: 집계 sum/count 또는 정확한 7일 평균/유효 표본 수 계약. 현재 응답만으로 가중 평균 불가능하면 비교 보류


### `get_abnormal_interval_detail` · 재사용

특정 이상 구간의 원시값·기준·시작 시각

입력:
```json
{
  "tag_id": "센서 ID",
  "interval_id": "구간 ID"
}
```

출력 핵심:
```json
{
  "interval": {},
  "points": []
}
```

구현: 기존 tools.py/Backend API 재사용. first_abnormal_at을 알람 기준 시각으로 사용

의존성: AI 내부


### `search_knowledge` · 확장

해당 설비에 적용되는 사례·매뉴얼·외부 TPS 검색

입력:
```json
{
  "equip_id": "C-2100",
  "query": "증상·새 관측·질문",
  "purpose": "cause | inspection | action | qa",
  "source_types": [
    "case",
    "manual",
    "external"
  ],
  "limit": 8
}
```

출력 핵심:
```json
{
  "chunks": [
    {
      "chunk_id": "문서 청크 ID",
      "text": "원문",
      "source_type": "manual",
      "page_start": 7,
      "applicability": "matched",
      "retrieval_rank": 1
    }
  ],
  "policy_version": "RAG 담당자 계약",
  "coverage": "complete | partial"
}
```

구현: tools.py/Corpus 호출 경계 유지. 현수님 검색 우선순위는 RAG 공급자에 위임; AI가 임의 재정의하지 않음. 반환 순위는 원인 확률이 아님

의존성: RAG: 파싱 handoff의 색인·설비/모델 적용성·검색 정책·원문 링크 연동. 현재 로컬 BM25와 별도


### `get_document_evidence` · 확장

기존 청크를 재사용하고 필요한 주변 절차 문맥만 보강

입력:
```json
{
  "equip_id": "C-2100",
  "chunk_ids": [
    "청크 ID"
  ],
  "purpose": "inspection",
  "expand_documents": false
}
```

출력 핵심:
```json
{
  "chunks": [],
  "missing_chunk_ids": [],
  "applicability": "matched | unknown | mismatch"
}
```

구현: 기존 근거 재조회/적용성 검사 재사용. 페이지 전체 무제한 확장 대신 절차 앞뒤 조건·순서 보강; 한도 초과는 명시적으로 분할

의존성: AI 내부


### `get_related_assets` · 신규

트레인 구성과 공식 예비 관계·용도 확인

입력:
```json
{
  "asset_id": "TR-C2100",
  "relation": "members | standby | adjacent"
}
```

출력 핵심:
```json
{
  "relations": [
    {
      "source_id": "TR-C2100",
      "target_id": "TR-C2110",
      "kind": "standby",
      "basis": "승인된 관계 카탈로그"
    }
  ],
  "members": [],
  "coverage": "complete | unknown"
}
```

구현: tools.py/Backend 어댑터. 기존 master.train와 equipment.train_id로 members 조회. standby는 별도 승인 관계가 있어야 함; 같은 모델/번호로 생성 금지

의존성: BE: members API·예비 관계 제공. 현재 related=null이며 전용 예비 관계 DB 없음


### `get_action_checklist` · 신규

사용자 체크 변경을 포함한 최신 저장본 읽기

입력:
```json
{
  "session_id": "대화 ID"
}
```

출력 핵심:
```json
{
  "id": "CHK-ID",
  "revision": 2,
  "items": []
}
```

구현: repository.py의 소유권 검사 + 기존 /sessions/{id}/checklist 조회 어댑터. POST 공통 후처리 전 재조회

의존성: BE: revision 또는 items 해시 기반 동시 변경 감지 계약


### `save_action_checklist` · 확장

출처·그룹·선행 조건이 있는 점검/조치 목록 저장

입력:
```json
{
  "session_id": "대화 ID",
  "message_id": "메시지 ID",
  "equip_id": "C-2100",
  "kind": "inspection | action",
  "groups": [],
  "items": []
}
```

출력 핵심:
```json
{
  "id": "CHK-ID",
  "revision": 1,
  "items": []
}
```

구현: 기존 저장 소유권/중복 방지 재사용. items JSONB 확장 계약을 BE와 먼저 합의; stable item_id/group_id/prerequisites/proof/done 필요

의존성: BE/FE: 현재 flat text/done/doc. 그룹 표시·item_id·revision·기존 목록 보존 정책 합의. DB 필드 임의 변경 금지


### `update_action_checklist` · 신규

검증한 진행 사항만 항목별 병합

입력:
```json
{
  "session_id": "대화 ID",
  "id": "CHK-ID",
  "expected_revision": 1,
  "updates": [
    {
      "item_id": "load-transfer",
      "done": true,
      "proof": {
        "source": "user_report",
        "message_id": "m-1"
      }
    }
  ]
}
```

출력 핵심:
```json
{
  "revision": 2,
  "applied_item_ids": [
    "load-transfer"
  ],
  "conflict": false
}
```

구현: repository.py 원자적 patch. 충돌 시 최신 읽기→충돌 항목 재검토 1회; 전체 목록 덮어쓰기 금지. idempotency는 message_id+operation

의존성: BE: 현재 인덱스/flat 항목 갱신을 안정 ID 기반으로 확장해야 함


### `get_report_draft` · 재사용

기존 보고서 초안 조회

입력:
```json
{
  "report_id": "보고서 ID"
}
```

출력 핵심:
```json
{
  "report_id": "보고서 ID",
  "status": "DRAFT",
  "symptom": "증상",
  "performed_action": "실제 수행 조치"
}
```

구현: 기존 tools.py/repository.py 재사용

의존성: AI 내부


### `save_report_draft` · 확장

대화의 확인된 사실을 보고서 필드로 저장

입력:
```json
{
  "session_id": "대화 ID",
  "message_id": "메시지 ID",
  "equip_id": "C-2100",
  "completion_message_id": "완료 진술 ID",
  "fields": {},
  "chunk_ids": []
}
```

출력 핵심:
```json
{
  "report_id": "보고서 ID",
  "status": "DRAFT",
  "missing_fields": []
}
```

구현: 현재 symptom/chunk_ids 중심 저장을 명시적인 report fields로 확장. 완료 진술·근거 검증 및 재시도 중복 방지 재사용; 최종 제출은 사용자

의존성: BE: 기존 필수 필드에 사실이 없을 때 빈 초안 허용 범위 합의; 임의 기본값으로 사실 채우지 않음


## 17. 요구사항 추적 및 수용 조건

**설계 반영은 구현 통과를 뜻하지 않는다.** 각 항목은 노드와 수용 조건까지 연결했으며, 외부 계약 필요/후속 범위를 별도로 표시한다.

| ID | 요구사항 | 연결 노드 | 확인할 테스트 | 수용 조건 | 상태/담당 |

|---|---|---|---|---|---|

| A01 | 설비·유닛·트레인과 별명으로 알람 조회 | MAIN.resolve_targets, S1.read_alarms | scope_variants | 같은 승인 대상의 여러 표현 → 같은 equip_ids; 알 수 없는 별명은 조건을 구체적으로 질문 | 외부 계약 필요 · BE 카탈로그/별명 |

| A02 | 상위 N, 기본 5, 전체 개수와 첫 추천 | S1.rank_alarms, S1.remember_list | alarm_limit | N=3이면 3개, 미지정 12개면 5개+전체/다음 페이지; 창 수와 설비 수 구별 | 설계 반영 · AI 설계 |

| A03 | 선택한 알람/첫번째를 다음 턴에 유지 | MAIN.resolve_targets, S1.remember_list | selection_memory | UI C-2100 선택/첫번째 → 같은 stable item과 alarm/tag ID 유지 | 외부 계약 필요 · FE+BE selection 계약 |

| T01 | 문제·전부·특정 센서 N개 선택 | S2.plan_telemetry | sensor_selection | alarm/all/named 선택 집합이 실제 태그와 일치; DE/X 미존재를 임의 태그로 대체 금지 | 외부 계약 필요 · BE 태그 위치/축 |

| T02 | 현재 상태·진행·7일 대비 고정 카드 | S2.analyze_telemetry, MAIN.compose_answer | fixed_sensor_card | 값·단위·판정·측정 시각/진행/7일 평균·coverage·차이를 항상 카드에 표시; 부족하면 이유 | 설계 반영 · AI 설계 |

| T03 | 요청 기간과 현재 진행·7일 기준 분리 | S2.plan_telemetry | three_windows | 요청 지난 3일이어도 현재 진행/7일 기준은 바뀌지 않음 | 설계 반영 · AI 설계 |

| T04 | 기본 알람 1시간 전, 명시 기간 우선 | S2.plan_telemetry | alarm_window | 10:00 알람→09:00 시작; 30분 요청→09:30; 알람시각 없으면 요청 범위/설명 가능한 대안 | 설계 반영 · AI 설계 |

| T05 | 동일 시간축 실제 차트와 N센서 비교 | S2.analyze_telemetry, MAIN.compose_answer | multi_chart | charts[] 공통 from/to, 각 단위; 관측 선후만 설명, 인과 확정 금지 | 외부 계약 필요 · FE chart SSE 계약 |

| C01 | 현재 상태+사례·내부·외부 근거 검색 | S3.read_observations, S3.search_causes | retrieval_scope | 새 상태 조회, 각 자료의 적용 설비/모델 확인; 현수님 policy_version 반환 | 외부 계약 필요 · RAG 우선순위/외부 색인 |

| C02 | 증상 적합도 순 최대 5, 각 원인 출처 | S3.ground_causes, S3.propose_candidates | cause_top5 | 유효 2개면 2개, 7개면 5개 표시. 각 원인 1개 이상 청크/페이지. 근거 없는 확률 없음 | 설계 반영 · AI 설계 |

| C03 | 내부 고장 단정 대신 현장 확인 안내 | S3.insufficient, S3.result | cause_uncertainty | 관측과 미확인 조건 구별. 센서 크기로 주파수/볼트 파손 확인했다고 하지 않음 | 설계 반영 · AI 설계 |

| I01 | 운전 중 비분해 점검 방법 생성 | S4.read_instructions, S4.validate_checklist | running_inspection | 원인 문구 아닌 실행 가능한 확인 수단. 운전 중 금지 절차 제외, 근거 없으면 질문 | 설계 반영 · AI 설계 |

| I02 | 항목은 짧게, 이유·출처는 별도 | S4.draft_checklist, S4.result | checklist_output | 각 item에 text/rationale/evidence_refs; 저장 목록과 답변 항목 일치 | 설계 반영 · AI 설계 |

| Q01 | 용어 질의도 같은 설비 Q&A 흐름 | S5.plan_evidence, S5.reason_answer, POST.phase_gate | general_qa | Shimpack 의미 설명만 물으면 후보 자동 제거/매번 새 검색 없음 | 설계 반영 · AI 설계 |

| Q02 | 정상 윤활 보고로 관련 후보 재평가 | S5.reason_answer, POST.review_candidates, POST.merge_candidates | oil_normal | 사용자 보고로 저장, 근거가 지지하면 가능성 낮춤. NORMAL 압력과 오일 분석을 같은 물리량 취급 금지 | 설계 반영 · AI 설계 |

| Q03 | 불확실한 소음 + 일반 증상 + 실제 온도 | S5.retrieve_evidence, POST.review_candidates | uncertain_noise | 잘 모르겠음=uncertain, 문서에서 연관 증상 찾고 해당 태그 조회; 온도 정상만으로 모든 베어링 원인 제외 금지 | 설계 반영 · AI 설계 |

| Q04 | 새 관측으로 새 원인 추가/재정렬 | POST.expansion_gate, POST.expand_causes, POST.merge_candidates | novel_observation | 금속 입자/형상 변화 등 설명 안 되는 증거면 1회 추가 검색. 반복 진술·동일 조회는 재사용 | 설계 반영 · AI 설계 |

| Q05 | 남은 점검을 제안, 미수행 항목 표시 | POST.apply_transition, S4.result | pending_checks | 남은 항목만 다음 행동 제안; 체크리스트에 새 항목 자동 추가는 후속 범위 | 설계 반영 · AI 설계 |

| Q06 | 손상 가설과 실제 확인을 구별 | S5.reason_answer, POST.merge_candidates | hypothesis_confirmation | 볼트 파손인가?=hypothesis, 파손을 확인했다=명시 user_confirmed; 원인 후보 이력 보존 | 설계 반영 · AI 설계 |

| D01 | 조치 추천 시 정지·격리 절차 근거 | S5.retrieve_evidence, S5.reason_answer | action_advice | 적용 매뉴얼이 요구하는 운전 상태/선행 조건 명시, 자료 없으면 임의 절차 생성 금지 | 설계 반영 · AI 설계 |

| D02 | 예비 트레인 자동 조회와 준비 확인 | S5.read_relations, S2.read_telemetry | standby_readiness | 공식 관계→구성원→필수 태그 상태; exists != ready, null값은 준비 미확인 | 외부 계약 필요 · BE 예비 관계+준비 기준 |

| D03 | 조치 그룹 순서·의존 조건·첫 행동 | S4.preparation_gate, S4.read_standby, S4.draft_checklist, S4.save_checklist, POST.verify_progress | action_groups | 직접 요청해도 준비 조회; 예비기/부하전환→기존 정지/격리→점검/교체; 항목별 안정 ID와 prerequisite DAG | 외부 계약 필요 · BE+FE 그룹/ID/리비전 |

| D04 | 예비기 기동 보고 후 센서로 재확인 | S2.read_telemetry, POST.verify_progress | standby_started | 실제 running+신선한 필수 센서/알람 검사. 사용자 부하전환은 별도 확인 | 설계 반영 · AI 설계 |

| D05 | 주 트레인 정지 보고 후 상태 확인 | S2.read_telemetry, POST.verify_progress | primary_stopped | running false+정지 기준 관측 확인; 정지≠격리/LOTO. 누락 시 unknown | 설계 반영 · AI 설계 |

| D06 | 격리 뒤 점검 문의와 문서 제공 | S2.read_procedure, POST.apply_transition | isolation_question | 격리 보고 출처=user_report; 문서 절차로 다음 확인, 해당 출처 재요청은 기존 인용 재사용 | 설계 반영 · AI 설계 |

| D07 | 완료 진술을 최종 보고 자료로 연결 | S2.result, POST.verify_progress, POST.apply_transition | repair_complete | 구체적으로 완료한 item만 체크. 사용자 확인 원인/교체 결과/미확인 항목 따로 기록 | 설계 반영 · AI 설계 |

| D08 | 선행 단계 건너뛴 조치 보고 | POST.verify_progress, POST.apply_transition | out_of_order | 실제 정지 사실 보존, 예비기/부하전환 미완 표시, 선행 조건 자동 완료 금지 | 설계 반영 · AI 설계 |

| D09 | 관리자 시뮬레이션은 AI 밖에서 | S2.read_telemetry | admin_fixture | 외부 fixture 변경 후 재조회; AI 도구가 is_running/센서/PLC를 쓰지 않음 | 외부 계약 필요 · 관리자/데모 환경 |

| R01 | 대화 기반 초안과 링크, 사람이 제출 | S6.collect_facts, S6.validate_report, S6.save_report | report_draft | case 사실/완료진술/전후 관측/출처/미확인을 필드에 매핑. DRAFT만 저장 | 설계 반영 · AI 설계 |

| X01 | phase와 이번 요청 의도 독립 | MAIN.route_request, POST.phase_gate | phase_routing | 원인 검토 중 알람·추이 질의 가능. 단계 고정으로 요청을 가이드에 가두지 않음 | 설계 반영 · AI 설계 |

| X02 | 대상·대화·사건 사이 기억 분리 | MAIN.load_context, MAIN.resolve_targets, POST.merge_candidates | case_isolation | 다른 설비 새 사건에 이전 원인 적용 안 함; 예비기 조회는 primary case 유지 | 설계 반영 · AI 설계 |

| X03 | 증거 재사용·제한 재시도로 비용 제어 | POST.expansion_gate, S4.repair_items, MAIN.repair_answer | bounded_retry | 원인 확장 1회/턴, 체크 항목 보완 1회, 설명 보완 1회. 실패만 재실행 | 설계 반영 · AI 설계 |

| X04 | 실패·불충분을 정상·없음과 구분 | S1.unavailable, S2.telemetry_gate, MAIN.verify_result | failure_semantics | HTTP 실패/시계열 누락/출처 부족은 unknown. 성공한 조회와 후보는 보존 | 설계 반영 · AI 설계 |

| X05 | 실제 API와 예시의 ID/필드 차이 추적 | MAIN.resolve_targets | catalog_consistency | TR-C2100/TR-C2110, LOU-2110, T-2100 터빈으로 공식 카탈로그 사용 | 외부 계약 필요 · BE/기획 예시 확인 |

| F01 | 체크리스트 추가 항목 자동 생성 | POST.apply_transition | future_items | 현재는 남은 항목 제안. 자동 추가는 항목 증거/기존 체크 보존 계약 후 별도 구현 | 후속 범위 · 기획의 추후 항목 |


## 18. 표의 전체 대화와 예외 시나리오

사이트에서는 아래 각 턴의 노드별 입력/출력/전후 State를 볼 수 있다. 합성 문서 ID `DEMO-*`, 태그 `DEMO-*`, 수치는 화면/계약 검토용이며 실제 매뉴얼 지시 또는 API 응답이 아니다. 실제 코드에서 재현하려면 위 수용 테스트를 구현해야 한다.


### 01. 분해가스 압축 유닛에서 확인할 알람이 뭐야? · S1

연결 요구사항: A01, A02, X05

서브그래프 경로: `read_alarms → alarm_gate → rank_alarms → remember_list → result`

후처리: `phase_gate → result`

기대 출력 형태:

> 분해가스 압축 유닛에서 미해결 알람 집계창 2건, 해당 설비 2대를 확인했어요.
> 우선순위가 가장 높은 확인 대상은 C-2100 원심 압축기예요.
> 1. C-2100 · DE X축 진동 · 166점
> 2. T-2100 · 온도 · 156점
> [각 설비 현황 링크]

수용 조건: 범위 밖 설비 없음 / 알람 창 수와 설비 수 구분 / T-2100은 터빈 / 별명 조회는 공식 관계 확인 후 같은 범위


### 02. 첫번째 설비에서 지금 뭐가 문제야? · S2

연결 요구사항: A03, T01, T02, T03

서브그래프 경로: `plan_telemetry → read_telemetry → telemetry_gate → analyze_telemetry → procedure_gate → result`

후처리: `phase_gate → result`

기대 출력 형태:

> C-2100의 DE X축 진동이 소프트 상한을 넘고 상승하고 있어요.
> DE X축 진동 · 7.65 mm/s RMS · SOFT_HIGH
> 진행: 현재까지 상승 · 7일 평균 4.50 대비 +3.15 (+70%)
> 측정 시각: 10:30 · [센서 상세 링크]
> 실제 서비스에서는 해당 태그 기준값으로 판정해요.

수용 조건: 선택 기억으로 C-2100 연결 / UI selection 이벤트도 동일 대상 검증 / 기준값은 합성 fixture 7/9; 실제 DB 수치가 아님


### 03. 알람 발생 30분 전부터 X축과 Y축 추이를 비교해줘 · S2

연결 요구사항: T04, T05

서브그래프 경로: `plan_telemetry → read_telemetry → telemetry_gate → analyze_telemetry → procedure_gate → result`

후처리: `phase_gate → result`

기대 출력 형태:

> 09:30부터 10:30까지 같은 시간축으로 두 센서를 표시했어요. X축 상승이 먼저, Y축 상승은 뒤에 관측돼요. 시간적 선후만으로 직접적인 인과를 확정할 수는 없어요.

수용 조건: 명시 30분은 기본 1시간보다 우선 / 차트 두 개의 시작/끝 일치 / Y축 없으면 있다고 생성하지 않음


### 04. 가능한 원인이 뭐야? · S3

연결 요구사항: C01, C02, C03, X01

서브그래프 경로: `read_observations → search_causes → reason_causes → ground_causes → propose_candidates → result`

후처리: `phase_gate → review_candidates → expansion_gate → merge_candidates → apply_transition → result`

기대 출력 형태:

> 현재 관측과 적용 문서에 근거한 예상 원인이에요.
> 1. 베어링 마모 [매뉴얼 p.6]
> 2. 윤활 상태 불량 [매뉴얼 p.7]
> 3. 인접 커플링 손상 [매뉴얼 p.8]
> 원인을 확정한 결과는 아니에요. 소음·윤활 상태·허용 범위의 외관을 현장에서 확인해야 해요.

수용 조건: 원인마다 최소 1개 출처 / 유효 후보 3개이므로 3개 표시 / 과거 CONFIRMED로 현재 원인 확정하지 않음


### 05. 운전 중 확인할 수 있는 현장 점검 체크리스트를 줘 · S4

연결 요구사항: I01, I02

서브그래프 경로: `checklist_context → preparation_gate → read_instructions → draft_checklist → validate_checklist → save_checklist → result`

후처리: `phase_gate → result`

기대 출력 형태:

> 현장 점검 항목
> □ 허용된 관찰 지점에서 윤활유 상태·공급량 확인
> □ 허용된 비접촉 방법으로 베어링 이상 소음 확인
> □ 가드를 제거하지 않고 허용 범위의 외관·소음 확인
> 
> 점검 사유와 출처
> • 윤활 상태는 마찰·온도·진동 판단에 필요해요. [매뉴얼 p.7]
> • 소음은 추가 관측으로 사용해요. [매뉴얼 p.6]
> • 상세 분해 점검은 별도 정지·격리 절차가 필요해요. [매뉴얼 p.8]

수용 조건: 원인 설명이 아닌 실행 항목 / 운전 중 조건 유지 / 저장 성공 후만 저장했다고 표시


### 06. 윤활유 상태랑 공급량은 정상이야 · S5

연결 요구사항: Q02, Q05

서브그래프 경로: `plan_evidence → relation_gate → reason_answer → result`

후처리: `phase_gate → review_candidates → expansion_gate → merge_candidates → read_progress → verify_progress → save_progress → apply_transition → result`

기대 출력 형태:

> 윤활유 상태와 공급량이 정상이라는 현장 보고를 반영했어요. 해당 조건과 관련된 윤활 이상 후보의 우선순위를 낮췄어요. 센서에서 직접 확인한 사실과는 구분해둘게요. 다음으로 남은 소음·외관 항목을 확인해 주세요.

수용 조건: 기존 문서 충분: 새 RAG 검색 0회 / 압력 NORMAL을 오일 분석 결과로 취급하지 않음 / 후보 삭제 대신 변경 이유 보존


### 07. 베어링 소음은 잘 모르겠어. 이상이면 다른 센서도 변하나? · S5

연결 요구사항: Q03

서브그래프 경로: `plan_evidence → retrieve_evidence → relation_gate → reason_answer → result`

후처리: `phase_gate → review_candidates → expansion_gate → merge_candidates → apply_transition → result`

기대 출력 형태:

> 소음 여부는 아직 미확인으로 남길게요. 이 매뉴얼은 해당 손상에서 온도 상승이 함께 나타날 수 있다고 설명해요. 조회한 온도는 정상이에요. 이 조건에 맞는 후보의 우선순위를 낮출 수 있지만, 온도 정상만으로 모든 베어링 이상을 제외할 수는 없어요. [매뉴얼 p.6]
> 이번 검색에서 반환된 연결부 반복 하중 근거에 따라 축정렬 불량도 후보로 추가했어요. 단순히 온도가 정상이라는 이유로 추가한 것은 아니에요. [연결부 점검 문서 p.1]

수용 조건: 불확실한 진술을 소음 없음으로 바꾸지 않음 / RAG 일반 증상과 실제 센서 별도 확인 / 정상 온도는 시나리오용 fixture


### 08. 커플링 가드 쪽에 주기적인 소음이 나고 Shimpack이 휘었고 바닥에 볼트 파편이 있어. 볼트 파손인가? · S5

연결 요구사항: Q04, Q06

서브그래프 경로: `plan_evidence → retrieve_evidence → relation_gate → reason_answer → result`

후처리: `phase_gate → review_candidates → expansion_gate → expand_causes → ground_expansion → merge_candidates → apply_transition → result`

기대 출력 형태:

> 형상 변화·주기적인 소음·발견한 파편에 해당하는 사례를 찾아 기존 커플링 손상 후보를 볼트 손상으로 구체화했어요. 파편이 실제 CPL-2100에서 나온 것인지는 아직 확인하지 못했어요. 적용 절차에 따른 점검이 필요해요. 조치 준비 방법을 확인할까요? [사례 p.2]

수용 조건: 새 증거로 검색·구체화; 같은 후보를 중복 추가하지 않음 / 최대 확장 검색 1회 / 파손인가?는 확인 진술이 아님


### 09. 응. 어떻게 조치하면 돼? · S5

연결 요구사항: D01, D02

서브그래프 경로: `plan_evidence → retrieve_evidence → relation_gate → read_relations → reason_answer → result`

후처리: `phase_gate → read_progress → verify_progress → apply_transition → result`

기대 출력 형태:

> 이 시나리오의 적용 절차는 점검 전에 주 트레인의 정지·격리를 요구해요. 공식 예비 관계에서 TR-C2110을 찾았어요. 예비 트레인이 있다는 사실만으로 준비가 완료된 것은 아니므로, 기동 준비 조건과 필수 센서 확인이 필요해요. [전환·격리 절차]

수용 조건: 승인 예비 관계 조회 / LOU-2110 사용 / 정지/격리 요구는 문서 근거가 있을 때만


### 10. 조치 체크리스트 생성해줘 · S4

연결 요구사항: D03

서브그래프 경로: `checklist_context → preparation_gate → read_standby → read_instructions → draft_checklist → validate_checklist → save_checklist → result`

후처리: `phase_gate → read_progress → verify_progress → apply_transition → result`

기대 출력 형태:

> 1. 예비 트레인 전환
> □ 승인 절차에 따른 기동 및 필수 관측 확인
> □ 공정 부하 전환 완료 확인
> 2. 주 트레인 정지·격리
> □ 정지 상태 확인
> □ 절차에 따른 감압·에너지 격리·LOTO 확인
> 3. 점검·교체
> □ 볼트·Shimpack 손상 확인
> □ 확인된 손상 부품 교체 및 결과 기록
> 먼저 예비 트레인 전환 단계부터 확인해 주세요. 각 항목의 실제 방법은 적용 절차 링크를 따라 확인해야 해요.

수용 조건: 그룹·항목 stable ID / DAG 선행 조건 / 점검 목록의 완료 이력은 action 목록으로 바꿀 때 보존


### 11. TR-C2110 기동했어. 정상인지 확인해줘. 공정 부하도 전환했어 · S2

연결 요구사항: D04, D09

서브그래프 경로: `plan_telemetry → read_telemetry → telemetry_gate → analyze_telemetry → procedure_gate → result`

후처리: `phase_gate → read_progress → verify_progress → save_progress → apply_transition → result`

기대 출력 형태:

> 시나리오에서 확인 대상으로 지정한 예비 트레인 구성원과 필수 센서의 현재 관측이 기준을 충족해요. 공정 부하 전환은 말씀해 주신 현장 완료 보고로 기록했어요. 다음은 적용 절차에 따른 주 트레인 정지 단계예요.

수용 조건: 관리자/제어 시스템 변경 후 재조회 / 필수 태그가 하나라도 없으면 준비 미확인 / primary case는 C-2100 유지


### 12. TR-C2100 정지했어 · S2

연결 요구사항: D05

서브그래프 경로: `plan_telemetry → read_telemetry → telemetry_gate → analyze_telemetry → procedure_gate → result`

후처리: `phase_gate → read_progress → verify_progress → save_progress → apply_transition → result`

기대 출력 형태:

> 조회한 운전 플래그와 정지 판단에 필요한 관측이 정지 조건을 충족해요. 격리와 LOTO 완료 여부는 이 값으로 알 수 없어요. 적용 절차의 격리 항목을 별도로 확인해 주세요.

수용 조건: 정지와 에너지 격리 구분 / 측정값 없으면 정지 확인 보류


### 13. C-2100 감압·에너지 격리와 LOTO를 확인했어. 이제 무엇을 확인해? · S2

연결 요구사항: D06

서브그래프 경로: `plan_telemetry → read_telemetry → telemetry_gate → analyze_telemetry → procedure_gate → read_procedure → result`

후처리: `phase_gate → read_progress → verify_progress → save_progress → apply_transition → result`

기대 출력 형태:

> 감압·에너지 격리·LOTO 확인은 현장 보고로 기록했어요. 절차의 나머지 선행 조건도 충족되는지 확인한 뒤, 볼트와 Shimpack 손상 점검 항목을 진행해 주세요. [점검 절차 p.3]

수용 조건: S2에서도 필요할 때 절차 검색 / 사용자 보고 출처 유지 / 관련 문서 재요청은 같은 인용 재사용


### 14. 볼트 파손과 Shimpack 변형을 확인했고 둘 다 교체 완료했어 · S2

연결 요구사항: D07

서브그래프 경로: `plan_telemetry → read_telemetry → telemetry_gate → analyze_telemetry → procedure_gate → result`

후처리: `phase_gate → read_progress → verify_progress → save_progress → apply_transition → result`

기대 출력 형태:

> 볼트 파손·Shimpack 변형 확인과 교체 완료를 현장 보고로 기록했어요. 해당 점검·교체 항목을 반영했어요. 교체 후 재기동 결과는 아직 확인하지 못했어요. 이 내용을 포함해 보고서 초안을 만들까요?

수용 조건: 언급한 항목만 체크 / user_confirmed와 자동 진단 구분 / 교체 완료를 복구 정상으로 확대하지 않음


### 15. 보고서 초안 만들어줘 · S6

연결 요구사항: R01

서브그래프 경로: `report_gate → collect_facts → draft_report → validate_report → save_report → result`

후처리: `phase_gate → result`

기대 출력 형태:

> 대화의 관측·현장 보고·조치 기록을 바탕으로 보고서 초안을 저장했어요. 교체 후 재기동 결과는 미확인으로 남겼어요. [보고서 초안 열기]
> 내용을 검토한 뒤 직접 제출해 주세요.

수용 조건: DRAFT만 생성 / 실제 근거의 출처/시각 보존 / 필수 미확인 값은 임의 생성하지 않음


### 16. 예비기는 아직 안 켰는데 기존 트레인은 정지했어 · S2

연결 요구사항: D08

서브그래프 경로: `plan_telemetry → read_telemetry → telemetry_gate → analyze_telemetry → procedure_gate → result`

후처리: `phase_gate → read_progress → verify_progress → save_progress → apply_transition → result`

기대 출력 형태:

> 정지했다고 보고한 사실과 조회 결과는 기록했어요. 다만 예비기 기동 확인과 부하 전환 완료가 빠져 있어요. 선행 조건을 완료했다고 처리하지 않고 미확인으로 남길게요. 다음 조치를 진행하기 전에 담당 절차와 현재 공정 상태를 확인해야 해요.

수용 조건: 사실을 무시하지 않음 / 순서 위반을 성공으로 자동 완료하지 않음 / 다음 행동 제안은 보류


### 17. Shimpack이 뭐야? · S5

연결 요구사항: Q01, X03, F01

서브그래프 경로: `plan_evidence → relation_gate → reason_answer → result`

후처리: `phase_gate → result`

기대 출력 형태:

> 현재 확인한 문서의 용어 설명을 바탕으로 부품의 역할과 위치를 설명해요. 이 질문은 새로운 현장 관측이 아니므로 기존 원인 후보와 순위를 바꾸지 않아요.

수용 조건: 기존 자료 충분하면 검색 0회 / 후보 업데이트 0회 / 자동 체크 항목 추가는 후속 범위


### 18. 오늘은 다른 설비 M-2201 상태 보여줘 · S2

연결 요구사항: X02

서브그래프 경로: `plan_telemetry → read_telemetry → telemetry_gate → analyze_telemetry → procedure_gate → result`

후처리: `phase_gate → result`

기대 출력 형태:

> M-2201의 조회 결과를 표시해요. 압축기 사건의 후보·조치 단계는 이 설비에 적용하지 않아요. 압축기 사건으로 돌아가면 저장된 해당 사건 상태를 복원할 수 있어요.

수용 조건: 명시 새 대상 우선 / 예전 pending에 갇히지 않음 / workflow는 case별 보존


### 19. 7일 평균이랑 비교하고 예비기 정상인지도 확인해줘 · S2

연결 요구사항: X04

서브그래프 경로: `plan_telemetry → read_telemetry → telemetry_gate → analyze_telemetry → procedure_gate → result`

후처리: `phase_gate → result`

기대 출력 형태:

> 7일 중 2일만 관측되어 7일 전체 평균과의 비교는 할 수 없어요. 예비기 현재값도 없어 정상 여부는 확인하지 못했어요. 확보한 관측 구간과 부족한 정보를 함께 표시해요.

수용 조건: null NORMAL을 정상으로 전달하지 않음 / 2일 평균을 7일 평균이라 부르지 않음


## 19. 이번 산출물과 다음 구현의 경계

이번 작업: 실제 소스 대조, S1~S6/후처리 설계, 제안 노드·도구·State·API 계약, 요구사항 추적표, v3 학습 사이트와 합성 경로 검증.

아직 하지 않은 작업: 서비스 AI 코드 변경, DB/BE/FE 계약 구현, 실제 모델 호출 평가, 실제 문서/센서 E2E. 학습 사이트의 공개 배포와 서비스 구현 완료는 별개다.

설계상 전 항목의 처리 경로를 마련했지만 외부 계약 필요 항목은 해당 구현과 통합 테스트를 마쳐야 완료다. 자동 체크리스트 항목 추가(F01)는 원본 표의 후속 범위로 유지한다.

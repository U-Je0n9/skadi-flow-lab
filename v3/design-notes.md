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

"""v3 proposal: one source for diagrams, node contracts and requirement coverage.

This module does not import or modify the production application. Examples are
synthetic contracts, not captured API responses or model execution results.
"""
from __future__ import annotations

BASELINE = "3bec69cdacb6dae5ad9881cc8deb956fafb17c1f"
GRAPHS = {}
TOOLS = []
REQUIREMENTS = []


def tool(name, status, purpose, inp, out, implementation, dependency="AI 내부"):
    TOOLS.append(dict(name=name, status=status, purpose=purpose, input=inp,
                      output=out, implementation=implementation, dependency=dependency))


tool("get_user_scope", "재사용", "JWT의 사용자에게 허용된 유닛 그룹·유닛만 반환",
     {}, {"unit_groups": [{"unit_group_id": "UG-01", "units": [{"unit_id": "UNIT-A", "unit_name": "분해가스 압축"}]}]},
     "mcp_server.py → tools.py / get_user_scope. 인증 정보는 실행 컨텍스트에만 주입")
tool("resolve_equipment", "확장", "설비·유닛·트레인 조건을 교집합으로 확인. 명시 ID는 정확 조회",
     {"query": "사용자 원문", "conditions": [], "scope_kind": "equipment | unit | train", "many": True},
     {"status": "resolved | ambiguous | not_found | missing_information | conflict | unavailable", "scope": {"unit_id": "UNIT-A", "train_id": None}, "equipment": [], "missing_fields": [], "matched_by": "id | official_name | approved_alias | attributes"},
     "equipment_resolver.py의 카탈로그 검증 재사용. process_name은 unit_name 어댑터로 호환. 별명은 승인 목록/유일한 속성 조합으로 확인; LLM의 추측을 확정하지 않음",
     "BE: train_id/name 노출. 별명 사전의 관리 주체·제공 방식 합의 필요")
tool("list_equipment_tags", "확장", "태그의 실제 위치·축·이름으로 N개 센서 선택",
     {"equip_id": "C-2100"}, {"tags": [{"tag_id": "태그 ID", "sensor_type": "VIBRATION", "display_name": "DE X축 진동", "position": "DE", "axis": "X", "unit": "µm", "limits": {}}]},
     "tools.py의 기존 tags 반환 재사용. 위치/축은 새 계약이며 태그 문자열만으로 추측 금지",
     "BE/DB 담당: 현재 TagRow는 위치·축·표시 이름 없음. 제공할 실제 필드 합의")
tool("get_equipment_status", "재사용", "운전 플래그·현재값·판정·시각 읽기",
     {"equip_id": "C-2100"}, {"equip_id": "C-2100", "is_running": True, "tags": [], "recent_alarms": []},
     "tools.py의 BusinessTools.get → EquipmentDetail. current_value=null은 NORMAL 응답이어도 확인 불가로 처리")
tool("summarize_unresolved_alarms", "확장", "해결하지 않은 알람 및 설비별 우선 확인 목록",
     {"equip_ids": ["C-2100", "T-2100"], "limit": 5, "cursor": None},
     {"total_alarm_windows": 2, "total_equipment": 2, "items": [{"equip_id": "C-2100", "rank": 1, "priority_score": 166, "tag_ids": ["VI-C2100-01"]}], "next_cursor": None, "as_of": "ISO8601"},
     "기존 backend 우선순위 유지, 코드가 필터·개수 적용. 명시 N은 존중, 미지정 5. 알람 집계창 개수와 설비 수 분리",
     "BE: 알람 전체 건수/페이지 및 first_abnormal_at 노출 범위 확인. 현재 대표 설비 집계를 이벤트 수로 표시하지 않음")
tool("analyze_sensor_trend", "확장", "임의 기간의 센서 시계열과 집계 품질",
     {"tag_id": "센서 ID", "start": "ISO8601", "end": "ISO8601", "resolution": "auto"},
     {"start": "ISO8601", "end": "ISO8601", "points": [], "stats": {"mean": None, "count": 0}, "coverage": {"expected": 0, "valid": 0, "fraction": 0}, "direction": "rising | falling | stable | unknown"},
     "tools.py 기존 hours/end를 from/to로 확장; backend SensorController의 from/to 조회 재사용. 평균은 원시 count 가중 집계; 빈 값은 0으로 보간하지 않음",
     "BE: 집계 sum/count 또는 정확한 7일 평균/유효 표본 수 계약. 현재 응답만으로 가중 평균 불가능하면 비교 보류")
tool("get_abnormal_interval_detail", "재사용", "특정 이상 구간의 원시값·기준·시작 시각",
     {"tag_id": "센서 ID", "interval_id": "구간 ID"}, {"interval": {}, "points": []},
     "기존 tools.py/Backend API 재사용. first_abnormal_at을 알람 기준 시각으로 사용")
tool("search_knowledge", "확장", "해당 설비에 적용되는 사례·매뉴얼·외부 TPS 검색",
     {"equip_id": "C-2100", "query": "증상·새 관측·질문", "purpose": "cause | inspection | action | qa", "source_types": ["case", "manual", "external"], "limit": 8},
     {"chunks": [{"chunk_id": "문서 청크 ID", "text": "원문", "source_type": "manual", "page_start": 7, "applicability": "matched", "retrieval_rank": 1}], "policy_version": "RAG 담당자 계약", "coverage": "complete | partial"},
     "tools.py/Corpus 호출 경계 유지. 현수님 검색 우선순위는 RAG 공급자에 위임; AI가 임의 재정의하지 않음. 반환 순위는 원인 확률이 아님",
     "RAG: 파싱 handoff의 색인·설비/모델 적용성·검색 정책·원문 링크 연동. 현재 로컬 BM25와 별도")
tool("get_document_evidence", "확장", "기존 청크를 재사용하고 필요한 주변 절차 문맥만 보강",
     {"equip_id": "C-2100", "chunk_ids": ["청크 ID"], "purpose": "inspection", "expand_documents": False},
     {"chunks": [], "missing_chunk_ids": [], "applicability": "matched | unknown | mismatch"},
     "기존 근거 재조회/적용성 검사 재사용. 페이지 전체 무제한 확장 대신 절차 앞뒤 조건·순서 보강; 한도 초과는 명시적으로 분할")
tool("get_related_assets", "신규", "트레인 구성과 공식 예비 관계·용도 확인",
     {"asset_id": "TR-C2100", "relation": "members | standby | adjacent"},
     {"relations": [{"source_id": "TR-C2100", "target_id": "TR-C2110", "kind": "standby", "basis": "승인된 관계 카탈로그"}], "members": [], "coverage": "complete | unknown"},
     "tools.py/Backend 어댑터. 기존 master.train와 equipment.train_id로 members 조회. standby는 별도 승인 관계가 있어야 함; 같은 모델/번호로 생성 금지",
     "BE: members API·예비 관계 제공. 현재 related=null이며 전용 예비 관계 DB 없음")
tool("get_action_checklist", "신규", "사용자 체크 변경을 포함한 최신 저장본 읽기",
     {"session_id": "대화 ID"}, {"id": "CHK-ID", "revision": 2, "items": []},
     "repository.py의 소유권 검사 + 기존 /sessions/{id}/checklist 조회 어댑터. POST 공통 후처리 전 재조회",
     "BE: revision 또는 items 해시 기반 동시 변경 감지 계약")
tool("save_action_checklist", "확장", "출처·그룹·선행 조건이 있는 점검/조치 목록 저장",
     {"session_id": "대화 ID", "message_id": "메시지 ID", "equip_id": "C-2100", "kind": "inspection | action", "groups": [], "items": []},
     {"id": "CHK-ID", "revision": 1, "items": []},
     "기존 저장 소유권/중복 방지 재사용. items JSONB 확장 계약을 BE와 먼저 합의; stable item_id/group_id/prerequisites/proof/done 필요",
     "BE/FE: 현재 flat text/done/doc. 그룹 표시·item_id·revision·기존 목록 보존 정책 합의. DB 필드 임의 변경 금지")
tool("update_action_checklist", "신규", "검증한 진행 사항만 항목별 병합",
     {"session_id": "대화 ID", "id": "CHK-ID", "expected_revision": 1, "updates": [{"item_id": "load-transfer", "done": True, "proof": {"source": "user_report", "message_id": "m-1"}}]},
     {"revision": 2, "applied_item_ids": ["load-transfer"], "conflict": False},
     "repository.py 원자적 patch. 충돌 시 최신 읽기→충돌 항목 재검토 1회; 전체 목록 덮어쓰기 금지. idempotency는 message_id+operation",
     "BE: 현재 인덱스/flat 항목 갱신을 안정 ID 기반으로 확장해야 함")
tool("get_report_draft", "재사용", "기존 보고서 초안 조회", {"report_id": "보고서 ID"}, {"report_id": "보고서 ID", "status": "DRAFT", "symptom": "증상", "performed_action": "실제 수행 조치"}, "기존 tools.py/repository.py 재사용")
tool("save_report_draft", "확장", "대화의 확인된 사실을 보고서 필드로 저장",
     {"session_id": "대화 ID", "message_id": "메시지 ID", "equip_id": "C-2100", "completion_message_id": "완료 진술 ID", "fields": {}, "chunk_ids": []},
     {"report_id": "보고서 ID", "status": "DRAFT", "missing_fields": []},
     "현재 symptom/chunk_ids 중심 저장을 명시적인 report fields로 확장. 완료 진술·근거 검증 및 재시도 중복 방지 재사용; 최종 제출은 사용자",
     "BE: 기존 필수 필드에 사실이 없을 때 빈 초안 허용 범위 합의; 임의 기본값으로 사실 채우지 않음")


def graph(gid, title, description, rows, edges):
    nodes = []
    for row in rows:
        ident, label, kind, inp, out, tools, reuse, note, col, level = row
        nodes.append(dict(id=ident, name=label, kind=kind, input=inp, output=out,
                          tools=tools.split() if tools else [], reuse=reuse, note=note,
                          col=col, level=level, runtime="AI API :8001 · LangGraph" + (" → MCP :8002 → BE/RAG" if tools else ""),
                          location=("workflow.py" if gid == "POST" else "graph.py" if gid == "MAIN" else "subgraphs/" + {"S1":"alarms", "S2":"telemetry", "S3":"diagnosis", "S4":"checklist", "S5":"equipment_qa", "S6":"report"}[gid] + ".py")))
    GRAPHS[gid] = dict(id=gid, title=title, description=description, nodes=nodes,
                       edges=[dict(source=a, target=b, label=c) for a,b,c in edges])


graph("MAIN", "전체 오케스트레이션", "요청 목적은 경로를, 업무 단계는 공통 후처리를 결정. S1~S6는 서로 직접 호출하지 않음.", [
 ("load_context","권한·대화 복원","tool","session_id, message_id, JWT 실행 컨텍스트","unit_context, committed workflow, recent/relevant turns","get_user_scope","app.py / repository.py / memory.py","JWT와 비밀값은 State에 저장하지 않음. UI 선택도 권한 재검증",2,0),
 ("interpret_turn","요청·관측 함께 해석","llm","question + 권한 내 유닛 이름 + 대화/선택/단계","TurnPlan: request, target, references, observations, needs","","language.py.classify + Intent","S1~S6 중 주 작업 하나; 보고·질문·가설이 한 발화에 공존 가능. 예제 문장 하드코딩 없음",2,1),
 ("resolve_targets","지시 대상·센서 확정","tool","TurnPlan + displayed lists + active case","resolved targets / missing_fields / recalled result","resolve_equipment list_equipment_tags","memory.py.resolve_reference / graph.py.resolve","첫번째는 list_id+item_id로 연결. 새 명시 대상은 pending보다 우선. 명시 ID 불일치는 이전 대상으로 폴백 금지",2,2),
 ("route_request","요청 경로 선택","branch","target resolution + request.kind + tool needs","S1 | S2 | S3 | S4 | S5 | S6 | clarify","","scope/resolve 조건부 라우팅","한 대상이 필요한 작업만 되묻기. 유닛·트레인 알람은 집합 허용. recall은 S5에서 기록으로 처리",2,3),
 ("clarify","부족한 항목만 질문","llm","missing_fields, 후보, 확실히 확인된 조건","turn.result=clarification, pending","","answers.py / language.py","새 업무로 전환 가능. 조회 실패를 알람 없음이라고 말하지 않음",6,4),
 *[(s,s+" · "+title,"subgraph","확정 대상 + TurnPlan + workflow","turn.result / 근거 / 제안 변경","","기존 기능의 재배치","내부 그래프를 선택하면 실제 등록 예정 노드와 분기를 확인",i,4) for i,(s,title) in enumerate([("S1","알람"),("S2","센서·진행"),("S3","원인 도출"),("S4","체크리스트"),("S5","설비 질의"),("S6","보고서")])],
 ("POST","업무 단계별 후처리","subgraph","turn.result + 관측 + workflow","검증된 후보/체크리스트 변경 + phase","","신규 workflow.py, 기존 reassess 재사용","단순 용어 질의는 통과. 원인 검토·조치 중인 경우만 필요한 변경 수행",2,5),
 ("verify_result","사실·권한·출처 검증","code","typed result, proposals, evidence","verified facts / 제외 사유 / 부족한 정보","","현재 verify_result/language.py","숫자·단위·시각·ID·인용 연결 검사. 문장 표현을 정규식으로 과도하게 제한하지 않음",2,6),
 ("compose_answer","한 번만 최종 응답","llm","verified facts + 질문 + 변경 요약","설명 + facts/cards + citations + followups","","answers.py/language.py","표·수치·링크는 코드 렌더링. LLM은 이유·비교·질문에 맞는 설명; 같은 안내 두 번 출력 금지",2,7),
 ("validate_output","출력 계약 확인","branch","answer + typed cards + citations","valid | repair | facts_only","","graph.py.validate/answers.py","사실 참조 오류만 1회 보완. 정상 표현/166점 등을 단순 숫자 존재 때문에 거부하지 않음",2,8),
 ("repair_answer","문제 부분만 보완","llm","오류 필드와 확인된 사실","수정 설명, repair_count+1","","language.py의 제한 재시도 재사용","최대 1회. 계속 실패해도 확인된 카드·근거 유지",4,8),
 ("finish","결과 반환","code","검증된 응답·State patch","app.py에 결과 반환 → 완료 저장·SSE","","app.py.result_events / repo.finish","그래프 밖 기존 accept/stop/finish·시도별 체크포인트 유지. 실패 턴의 임시 State를 다음 턴에 섞지 않음",2,9),
], [("load_context","interpret_turn",""),("interpret_turn","resolve_targets",""),("resolve_targets","route_request","")]+
 [("route_request",s,s) for s in ["S1","S2","S3","S4","S5","S6"]]+[("route_request","clarify","대상/조건 부족")]+
 [(s,"POST","") for s in ["S1","S2","S3","S4","S5","S6"]]+[("clarify","verify_result","업무 변경 없음"),("POST","verify_result",""),("verify_result","compose_answer",""),("compose_answer","validate_output",""),("validate_output","finish","정상 또는 1회 보완 후 사실만"),("validate_output","repair_answer","오류 + 보완 0회"),("repair_answer","validate_output","재검사")])

graph("S1", "S1 · 알람 확인", "권한·설비 집합을 먼저 고정하고, 조회 결과에서 정렬·개수·선택 목록을 만든다.", [
 ("read_alarms","범위 내 미해결 알람","tool","resolved equip_ids, requested limit/cursor","alarm rows, count, timestamps","summarize_unresolved_alarms","s1_read","설비/유닛/트레인 공통. 오류는 unavailable",0,0),
 ("alarm_gate","조회 상태 확인","branch","tool result","ok | empty | unavailable","","기존 도구 오류 처리","빈 결과는 조회가 성공했을 때만",0,1),
 ("rank_alarms","정렬·개수·추천 구성","code","alarm rows, requested N","items, total counts, first recommendation","","s1_render의 수치/링크 구성","명시 N개 우선, 미지정 5개; 많은 결과는 다음 페이지. 점수 임의 재계산 없음",0,2),
 ("remember_list","선택 가능한 목록 보존","code","표시 순서 + alarm/equipment/tag IDs","displayed_lists에 list_id/item_id 저장","","memory.py.alarm_listing","첫번째→그 목록의 첫 항목. 과거 다른 목록과 구분하고 동일 session만",0,3),
 ("no_alarms","빈 범위 결과","code","성공 조회 + total=0","범위/시각/0건 명시","","기존 빈 결과 처리","등록 안 됨·권한 없음·연결 실패와 구분",1,2),
 ("unavailable","부분 실패 표시","code","tool error + 성공한 결과","unavailable + 재시도 정보","","errors.py","검색 범위를 넓혀 다른 설비로 대체하지 않음",2,2),
 ("result","알람 결과 반환","code","위 결과","turn.result kind=alarms","","기존 S1 재사용","전체 답변은 MAIN에서 생성",0,4),
],[("read_alarms","alarm_gate",""),("alarm_gate","rank_alarms","성공·결과 있음"),("alarm_gate","no_alarms","성공·0건"),("alarm_gate","unavailable","실패"),("rank_alarms","remember_list",""),("remember_list","result",""),("no_alarms","result",""),("unavailable","result","")])

graph("S2", "S2 · 센서·추이·진행 확인", "기존 현재 상태(S2)와 추이(S3)를 합친다. 조치 중 절차 질문에는 필요한 근거만 추가 조회.", [
 ("plan_telemetry","센서·기간 계획","code","TurnPlan + 실제 태그/알람 + T","N개 태그; now/requested/baseline 세 범위","","resolve + s3_read 재구성","문제=실제 알람 태그, 전부=전체, 특정=지정 태그. 기본 시작=first_abnormal_at-1h; 사용자 기간 우선",0,0),
 ("read_telemetry","관측·시계열 읽기","tool","계획된 태그/시간 범위","snapshots, series, interval, coverage","get_equipment_status analyze_sensor_trend get_abnormal_interval_detail","s2_read/s3_read/s3_interval","같은 요청에서 공통 end=T. 중복 범위 재사용; 독립 센서 조회만 제한 병렬. 계획에 없는 도구는 생략",0,1),
 ("telemetry_gate","데이터 충분한가","branch","각 조회 결과/시각/유효 표본","complete | partial | unavailable","","기존 결과 검사 확장","null NORMAL은 관측 없음. 7일 부족은 7일 평균이라고 표시하지 않음",0,2),
 ("analyze_telemetry","수치·비교 계산","code","유효한 snapshots/series","current/progression/baseline7d, chart panels","","tools.py / backend SensorService / s3_render","평균 가중·단위 검증, 상승 시점은 관측 범위. 시간 선후와 인과는 분리",0,3),
 ("procedure_gate","절차 근거가 필요한가","branch","TurnPlan.needs.procedure, 현재 근거","reuse | retrieve","","공통 근거 계획","순수 센서 질의는 RAG 없음. 격리 후 점검/조치 중 질문은 근거 필요",0,4),
 ("read_procedure","필요한 절차 보강","tool","절차 질문 + 적용 설비/상태","procedure evidence / 부족 정보","get_document_evidence search_knowledge","기존 s4_search의 retrieval 경계","재사용→부족할 때 검색. 운전·정지·격리 조건 보존",1,5),
 ("unavailable","조회 불가 결과","code","tool errors","확인 못한 센서/기간과 재시도 안내","","errors.py","unknown을 정상/정지로 바꾸지 않음",2,3),
 ("result","센서·차트 결과 반환","code","fixed facts + 요청 범위 설명 근거","turn.result kind=telemetry; charts[]","","s2_render/s3_render","POST가 업무 단계에 따라 체크리스트를 검토. S2 자체가 실제 장치를 제어하지 않음",0,6),
],[("plan_telemetry","read_telemetry",""),("read_telemetry","telemetry_gate",""),("telemetry_gate","analyze_telemetry","전체 또는 일부 유효"),("telemetry_gate","unavailable","전부 실패/없음"),("analyze_telemetry","procedure_gate",""),("procedure_gate","result","기존 근거 충분/불필요"),("procedure_gate","read_procedure","절차 근거 부족"),("read_procedure","result","근거 또는 부족 사유"),("unavailable","result","")])

graph("S3", "S3 · 원인 후보 도출", "새로운 원인 분석 요청을 담당. 현재 관측을 다시 읽고 적용 가능한 문서에서 최대 5개를 제시.", [
 ("read_observations","현재 관측 갱신","tool","primary equipment + related symptom tags","관측값·시각·판정, 누락","get_equipment_status","기존 S4.s2_read","과거 사례의 확정 상태와 현재 원인 확정을 분리",0,0),
 ("search_causes","증상으로 근거 검색","tool","현재 증상 + 대상 + 사용자 관측","적용 가능한 ranked chunks","search_knowledge","s4_search / Corpus 경계","RAG 공급자 우선순위 유지. 후보 이름만 검색해서 새 원인을 막지 않음",0,1),
 ("reason_causes","근거와 후보 연결","llm","observations + chunks","candidate proposals + supports/contradicts/unknown","","s4_ground / language.py","주파수 패턴을 진동 크기와 같은 것으로 판정하지 않음. 증거 없는 정확한 확률 생성 금지",0,2),
 ("ground_causes","적용성·인용 검증","branch","candidate proposals","valid candidates | none","","language.py.verify_causes / ranking.py","각 원인 최소 1개 실제 청크/페이지. case CONFIRMED는 과거 사례 메타데이터",0,3),
 ("propose_candidates","우선순위·변경 제안","code","검증한 후보와 비교 이유","candidate_update_proposal, visible top5","","rank_candidates 개선","동률은 동률. 기존 후보 이력 보존, 5개는 표시 한도. 증상 적합도 우선, 과거 확정 여부로 현재 최유력 만들지 않음",0,4),
 ("insufficient","근거 부족 정리","code","누락 관측/근거, 실패 원인","추가 확인 질문, 원인 미정","","기존 근거 부족 분기","3개/5개 채우려고 근거 없는 원인을 생성하지 않음",1,4),
 ("result","진단 제안 반환","code","제안 + 문서 링크","turn.result kind=causes","","s4_render 일부 재사용","후보의 영구 반영은 POST 한 곳에서. 현장 확인 항목 함께 제안",0,5),
],[("read_observations","search_causes","현재값 부족도 명시"),("search_causes","reason_causes","검색 실패면 빈 근거와 오류"),("reason_causes","ground_causes",""),("ground_causes","propose_candidates","유효 후보 있음"),("ground_causes","insufficient","근거 없음/부적용"),("propose_candidates","result",""),("insufficient","result","")])

graph("S4", "S4 · 점검·조치 체크리스트", "점검/조치 모드는 같게 흘리고, 절차 제약·그룹·선행 조건만 다르게 구성.", [
 ("checklist_context","기존 목록·현장 제약","tool","kind, case, operating mode","기존 checklist/revision + 생성 조건","get_action_checklist","s4_render / checklist_exclusions","점검=비분해·운전 중 제약, 조치=정지·격리 등의 절차 조건. 기존 체크 기록 보존",0,0),
 ("preparation_gate","조치 준비 정보가 필요한가","branch","checklist.kind + 적용 절차 + 관계/상태 캐시","read_standby | read_instructions","","신규 조건 함수","S5를 거치지 않고 조치 체크리스트를 바로 요청해도 누락 없이 준비 정보를 확인",0,1),
 ("read_standby","예비 관계·준비 조건 확인","tool","주 트레인 + 조치 목적","공식 예비 관계·현재 상태·미확인 준비 조건","get_related_assets get_equipment_status","신규 공통 helper · v3 S5와 공유","존재/현재 운전/기동 준비는 구분. 운전 전 준비 조건은 절차에 근거; 아직 정지한 예비기라는 이유만으로 목록 생성 자체를 금지하지 않음",1,2),
 ("read_instructions","방법과 선행 조건 조회","tool","원인/목적 + 운전 상태 + existing evidence","manual procedure + source links","get_document_evidence search_knowledge","체크리스트용 근거 보강 로직","원인 설명/판단 근거만 있는 청크를 실행 항목으로 저장하지 않음. 기존 근거가 충분하면 새 검색 생략",0,3),
 ("draft_checklist","실행 항목·이유 생성","llm","절차 근거 + 제약 + 기존 목록","groups, short actions, rationale, prerequisites","","Language checklist 생성 재사용","반드시 수단/행동. 운전 중 가드 개방 등은 절차가 허용하지 않으면 제외",0,2),
 ("validate_checklist","항목별 검증","branch","draft + references + operating mode","valid / repair / no_safe_items","","기존 checklist review 검증","동작·적용성·인용·선행 조건 확인. 정상 항목은 유지하고 잘못된 항목만 수정",0,3),
 ("repair_items","실패 항목만 보완","llm","invalid item IDs + reasons","수정 항목, repair_count+1","","기존 부분 재시도 재사용","생성 전체를 다시 돌리지 않음. 1회 후도 실패면 해당 항목만 제외/보류",1,3),
 ("save_checklist","검증한 목록 저장","tool","validated items/groups + idempotency key","checklist ID, revision","save_action_checklist","repository.save_checklist","동일 요청 재시도 중복 방지. 생성 자체는 작업 수행 완료가 아님",0,4),
 ("hold","생성/저장 불가 보류","code","근거 부족/저장 실패","빠진 절차와 저장 여부","","기존 오류 결과","저장 실패인데 저장했다고 말하지 않음. 유효한 초안은 별도로 보여줄 수 있음",2,4),
 ("result","체크리스트·이유 반환","code","저장 목록 + rationale/citations","turn.result kind=checklist","","s4_render의 카드 출력","UI에는 짧은 행동, 본문에는 항목별 이유/출처. POST에서 다음 실행 항목 결정",0,5),
],[("checklist_context","preparation_gate",""),("preparation_gate","read_instructions","점검 / 준비 정보 유효"),("preparation_gate","read_standby","조치 + 준비 정보 부족"),("read_standby","read_instructions","미확인 조건도 보존"),("read_instructions","draft_checklist",""),("draft_checklist","validate_checklist",""),("validate_checklist","save_checklist","유효 항목 있음·오류 없음/보완 완료"),("validate_checklist","repair_items","오류 + 보완 0회"),("repair_items","validate_checklist",""),("validate_checklist","hold","실행 가능한 항목 없음"),("save_checklist","result","저장 성공"),("save_checklist","hold","저장 실패"),("hold","result","")])

# Make the newly explicit preparation branch occupy its own graph rows.
for _node in GRAPHS["S4"]["nodes"]:
    if _node["id"] in {"draft_checklist", "validate_checklist", "repair_items", "save_checklist", "hold", "result"}:
        _node["level"] += 2

graph("S5", "S5 · 설비 질의응답", "용어·현장 관측·원인 토론·조치 추천·과거 대화를 공통 근거 흐름으로 처리.", [
 ("plan_evidence","기존 정보로 충분한가","branch","TurnPlan + 현재 근거/관측/회상 결과","reuse | retrieve | related","","classify/resolve_reference + s4_search","단순 현장 보고도 여기로. 매번 RAG 호출하지 않음; 회상은 실제 기록을 그대로 참조",0,0),
 ("retrieve_evidence","부족한 근거 보강","tool","질문 + 적용 대상 + 필요한 센서","documents + optional observations","search_knowledge get_document_evidence get_equipment_status","s4_search + s2_read","베어링 일반 증상 질문이면 문서 확인 후 실제 온도 조회. 문서 질문도 필요하면 DB 보조 가능",0,1),
 ("relation_gate","예비기 조회가 필요한가","branch","action intent + 절차 요구 + 관계 캐시","related | reason","","신규 조건 함수","조치 추천/예비 전환 필요시에만. 모든 용어 질문에서 조회하지 않음",0,2),
 ("read_relations","예비 관계·상태 읽기","tool","공식 train/equip ID","standby candidates + observed state","get_related_assets get_equipment_status","기존 상태 조회 + 관계 도구 추가","예비기 존재와 기동 가능은 별개. 태그 누락/null이면 준비 완료로 판정하지 않음",1,3),
 ("reason_answer","질문 답과 근거 정리","llm","기존+추가 근거, 사용자 보고","answer facts, observations, candidate/action proposals","","language.py / s4_ground 일부","잘 모르겠다는 관측은 uncertain. bolt hypothesis는 실제 확인 진술과 구분. 최종 문장은 MAIN에서 1회",0,4),
 ("result","질의 결과 반환","code","질문에 대한 근거/제안","turn.result kind=qa/recall/action_advice","","기존 S4 응답 context 재사용","원인 검토 단계라면 POST가 관련 후보를 갱신. 일반 Q&A면 그대로 통과",0,5),
],[("plan_evidence","retrieve_evidence","필요한 근거 부족"),("plan_evidence","relation_gate","기존 근거/기록 충분"),("retrieve_evidence","relation_gate","부분 실패도 명시"),("relation_gate","read_relations","조치에 예비 관계 필요"),("relation_gate","reason_answer","불필요/검증된 캐시"),("read_relations","reason_answer",""),("reason_answer","result","")])

graph("S6", "S6 · 보고서 초안", "현재 case의 사실·현장 보고·조치 기록을 구분해 초안 작성. 제출/확정은 사용자.", [
 ("report_gate","조회인가 생성인가","branch","request + report_id + case","read | collect","","기존 S5.s5_gate","예상 원인을 최종 확정 원인으로 승격하지 않음",0,0),
 ("read_report","기존 초안 조회","tool","report_id","draft","get_report_draft","s5_persist","다른 사용자/대화의 보고서 접근 금지",1,1),
 ("collect_facts","보고 사실 모으기","tool","case + 완료 진술 + 센서/문서 references","report facts, latest checklist, missing fields","get_action_checklist get_document_evidence","s5_gate + memory/repository","작업 전후 관측은 시각 포함. 실제 완료와 확인 못한 항목 분리",0,1),
 ("draft_report","필드별 초안 작성","llm","확인된 facts + 질문","report fields + source refs","","기존 보고서 작성 로직 확장","원인/조치/결과/잔여 위험/발생 시각. 없는 사실은 미확인",0,2),
 ("validate_report","필수값·근거 검사","branch","report fields + completion proof","save | missing","","기존 완료/evidence gate","필수 값 미확인인데 API 저장 불가면 그 값만 질문. 허용되는 빈 초안은 저장",0,3),
 ("save_report","초안 저장","tool","verified fields + message_id","report_id, DRAFT","save_report_draft","s5_persist / repository.save_report","같은 요청 중복 저장 금지. 수정 요청은 기존 초안 처리 계약 필요",0,4),
 ("missing","필요한 사실만 확인","code","missing fields / write failure","부족 항목, 미저장 초안","","기존 부족 정보 분기","원인·결과 자동 날조로 제출하지 않음",2,4),
 ("result","보고서 링크 반환","code","draft or missing fields","turn.result kind=report","","s5_render","사람 검토 후 최종 제출; 보고서 생성이 설비 안전 판정은 아님",0,5),
],[("report_gate","read_report","조회"),("report_gate","collect_facts","생성"),("read_report","result",""),("collect_facts","draft_report",""),("draft_report","validate_report",""),("validate_report","save_report","필드/근거 충족"),("validate_report","missing","필수 사실 부족"),("save_report","result","성공"),("save_report","missing","실패"),("missing","result","")])

graph("POST", "공통 · 업무 단계 후처리", "요청 목적과 별도로 원인 검토/조치 진행 상태에 적용. 실제 변경이 없으면 비용 없이 통과.", [
 ("phase_gate","어떤 갱신이 필요한가","branch","phase + 새 관측 + proposals + completed task","cause | action | pass","","신규 workflow.py","phase만으로 매 턴 검색하지 않음. 의미 있는 새 사실/후보 제안/진행 보고가 있을 때만",0,0),
 ("review_candidates","기존 후보 재검토","llm","새 관측 + 현재 후보/근거 + task proposals","support/contradict/unknown + expansion_needed","","reassess_ground / judge_observation 재사용","S3가 이미 검증한 제안은 모델 재호출 없이 전달. 현재 자료로 관련 후보만 대조. 새 증언의 대상·시각·물리량 불일치면 센서와 모순이라 단정하지 않음",0,1),
 ("expansion_gate","새 후보 검색 조건","branch","review result + retrieval ledger","expand | merge","","신규 코드 정책","새 설명 필요/기존 후보 설명 불가/명시 추가 요청 + 동일 조건 미검색 + 이번 턴 확장 0회일 때만",0,2),
 ("expand_causes","새 관측으로 한 번 검색","tool","unexplained observation + scope","추가 문서 근거","search_knowledge","reassess_search 재사용","기존 후보명에 제한하지 않음. 이번 턴 S3/S5에서 같은 검색했으면 생략",1,3),
 ("ground_expansion","추가 후보 검증","llm","추가 근거 + 관측","검증 가능한 new candidate proposals","","language.py.verify_causes / tools.checklist_source_issues","근거 없는 후보 추가 금지. 검색 실패 시 기존 후보 보존",1,4),
 ("merge_candidates","원인 상태 반영","code","검증된 proposals + 기존 후보","candidates upsert + delta + phase","","ranking.py 개선 + workflow.py","추가/낮춤/보류/제외 이력 보존. 사용자 확인은 user_confirmed; historical confirmed와 다름. top5 표시",0,5),
 ("read_progress","최신 체크·관측 모으기","tool","action report + checklist ID + cached observations","latest checklist/revision, required measurements","get_action_checklist get_equipment_status","기존 repo 소유권/상태 조회","S2가 방금 같은 센서 읽었으면 재호출 없음. 사용자 UI 체크도 반영",2,1),
 ("verify_progress","완료 증거·선행 조건 검사","code","사용자 보고/센서/절차 dependency DAG","item patches, missing prerequisites, next allowed step","","신규 workflow.py + 기존 검증","현장 수행 사실은 순서가 틀려도 기록. 정지값으로 격리/LOTO/부하전환 완료 추정 금지",2,2),
 ("save_progress","검증한 항목만 갱신","tool","patches + expected revision","updated checklist or conflict","update_action_checklist","repository.py 원자 갱신 확장","충돌은 1회 재조회 후 항목별 재검토; 계속 충돌하면 보류. 실패 항목만 재시도",2,3),
 ("apply_transition","진행 단계·다음 행동","code","candidate/checklist changes + missing prerequisites","phase, next_step, final cause if explicit","","신규 workflow.py","유력 원인은 confirmed 아님. 실제 완료 진술만 보관, 필수 확인 미완이면 보고서에 남김",0,6),
 ("result","후처리 결과 반환","code","delta + next step or no change","workflow patch + answer context","","신규 공통 결과","최종 답변이 이전 후보/이전 체크 상태를 설명하지 않도록 compose보다 앞에 배치",0,7),
],[("phase_gate","review_candidates","검증된 원인 제안 / 검토 중 새 근거"),("phase_gate","read_progress","조치 추천·진행 / 조치 목록 생성"),("phase_gate","result","변경 없음"),("review_candidates","expansion_gate",""),("expansion_gate","expand_causes","추가 탐색 필요·한도 내"),("expansion_gate","merge_candidates","기존 근거 충분/이미 검색"),("expand_causes","ground_expansion",""),("ground_expansion","merge_candidates",""),("merge_candidates","apply_transition","체크 항목 변경 없음"),("merge_candidates","read_progress","같은 관측으로 점검 항목 확인 가능"),("read_progress","verify_progress",""),("verify_progress","save_progress","검증된 변경 있음"),("verify_progress","apply_transition","변경 없음/부족 정보"),("save_progress","read_progress","충돌 + 재시도 0회"),("save_progress","apply_transition","성공/재시도 소진"),("apply_transition","result","")])


def requirement(ident, text, nodes, test, acceptance, dependency="AI 설계", status="설계 반영"):
    REQUIREMENTS.append(dict(id=ident, text=text, nodes=nodes.split(), test=test,
                             acceptance=acceptance, dependency=dependency, status=status))


for args in [
 ("A01","설비·유닛·트레인과 별명으로 알람 조회","MAIN.resolve_targets S1.read_alarms","scope_variants","같은 승인 대상의 여러 표현 → 같은 equip_ids; 알 수 없는 별명은 조건을 구체적으로 질문","BE 카탈로그/별명","외부 계약 필요"),
 ("A02","상위 N, 기본 5, 전체 개수와 첫 추천","S1.rank_alarms S1.remember_list","alarm_limit","N=3이면 3개, 미지정 12개면 5개+전체/다음 페이지; 창 수와 설비 수 구별"),
 ("A03","선택한 알람/첫번째를 다음 턴에 유지","MAIN.resolve_targets S1.remember_list","selection_memory","UI C-2100 선택/첫번째 → 같은 stable item과 alarm/tag ID 유지","FE+BE selection 계약","외부 계약 필요"),
 ("T01","문제·전부·특정 센서 N개 선택","S2.plan_telemetry","sensor_selection","alarm/all/named 선택 집합이 실제 태그와 일치; DE/X 미존재를 임의 태그로 대체 금지","BE 태그 위치/축","외부 계약 필요"),
 ("T02","현재 상태·진행·7일 대비 고정 카드","S2.analyze_telemetry MAIN.compose_answer","fixed_sensor_card","값·단위·판정·측정 시각/진행/7일 평균·coverage·차이를 항상 카드에 표시; 부족하면 이유"),
 ("T03","요청 기간과 현재 진행·7일 기준 분리","S2.plan_telemetry","three_windows","요청 지난 3일이어도 현재 진행/7일 기준은 바뀌지 않음"),
 ("T04","기본 알람 1시간 전, 명시 기간 우선","S2.plan_telemetry","alarm_window","10:00 알람→09:00 시작; 30분 요청→09:30; 알람시각 없으면 요청 범위/설명 가능한 대안"),
 ("T05","동일 시간축 실제 차트와 N센서 비교","S2.analyze_telemetry MAIN.compose_answer","multi_chart","charts[] 공통 from/to, 각 단위; 관측 선후만 설명, 인과 확정 금지","FE chart SSE 계약","외부 계약 필요"),
 ("C01","현재 상태+사례·내부·외부 근거 검색","S3.read_observations S3.search_causes","retrieval_scope","새 상태 조회, 각 자료의 적용 설비/모델 확인; 현수님 policy_version 반환","RAG 우선순위/외부 색인","외부 계약 필요"),
 ("C02","증상 적합도 순 최대 5, 각 원인 출처","S3.ground_causes S3.propose_candidates","cause_top5","유효 2개면 2개, 7개면 5개 표시. 각 원인 1개 이상 청크/페이지. 근거 없는 확률 없음"),
 ("C03","내부 고장 단정 대신 현장 확인 안내","S3.insufficient S3.result","cause_uncertainty","관측과 미확인 조건 구별. 센서 크기로 주파수/볼트 파손 확인했다고 하지 않음"),
 ("I01","운전 중 비분해 점검 방법 생성","S4.read_instructions S4.validate_checklist","running_inspection","원인 문구 아닌 실행 가능한 확인 수단. 운전 중 금지 절차 제외, 근거 없으면 질문"),
 ("I02","항목은 짧게, 이유·출처는 별도","S4.draft_checklist S4.result","checklist_output","각 item에 text/rationale/evidence_refs; 저장 목록과 답변 항목 일치"),
 ("Q01","용어 질의도 같은 설비 Q&A 흐름","S5.plan_evidence S5.reason_answer POST.phase_gate","general_qa","Shimpack 의미 설명만 물으면 후보 자동 제거/매번 새 검색 없음"),
 ("Q02","정상 윤활 보고로 관련 후보 재평가","S5.reason_answer POST.review_candidates POST.merge_candidates","oil_normal","사용자 보고로 저장, 근거가 지지하면 가능성 낮춤. NORMAL 압력과 오일 분석을 같은 물리량 취급 금지"),
 ("Q03","불확실한 소음 + 일반 증상 + 실제 온도","S5.retrieve_evidence POST.review_candidates","uncertain_noise","잘 모르겠음=uncertain, 문서에서 연관 증상 찾고 해당 태그 조회; 온도 정상만으로 모든 베어링 원인 제외 금지"),
 ("Q04","새 관측으로 새 원인 추가/재정렬","POST.expansion_gate POST.expand_causes POST.merge_candidates","novel_observation","금속 입자/형상 변화 등 설명 안 되는 증거면 1회 추가 검색. 반복 진술·동일 조회는 재사용"),
 ("Q05","남은 점검을 제안, 미수행 항목 표시","POST.apply_transition S4.result","pending_checks","남은 항목만 다음 행동 제안; 체크리스트에 새 항목 자동 추가는 후속 범위"),
 ("Q06","손상 가설과 실제 확인을 구별","S5.reason_answer POST.merge_candidates","hypothesis_confirmation","볼트 파손인가?=hypothesis, 파손을 확인했다=명시 user_confirmed; 원인 후보 이력 보존"),
 ("D01","조치 추천 시 정지·격리 절차 근거","S5.retrieve_evidence S5.reason_answer","action_advice","적용 매뉴얼이 요구하는 운전 상태/선행 조건 명시, 자료 없으면 임의 절차 생성 금지"),
 ("D02","예비 트레인 자동 조회와 준비 확인","S5.read_relations S2.read_telemetry","standby_readiness","공식 관계→구성원→필수 태그 상태; exists != ready, null값은 준비 미확인","BE 예비 관계+준비 기준","외부 계약 필요"),
 ("D03","조치 그룹 순서·의존 조건·첫 행동","S4.preparation_gate S4.read_standby S4.draft_checklist S4.save_checklist POST.verify_progress","action_groups","직접 요청해도 준비 조회; 예비기/부하전환→기존 정지/격리→점검/교체; 항목별 안정 ID와 prerequisite DAG","BE+FE 그룹/ID/리비전","외부 계약 필요"),
 ("D04","예비기 기동 보고 후 센서로 재확인","S2.read_telemetry POST.verify_progress","standby_started","실제 running+신선한 필수 센서/알람 검사. 사용자 부하전환은 별도 확인"),
 ("D05","주 트레인 정지 보고 후 상태 확인","S2.read_telemetry POST.verify_progress","primary_stopped","running false+정지 기준 관측 확인; 정지≠격리/LOTO. 누락 시 unknown"),
 ("D06","격리 뒤 점검 문의와 문서 제공","S2.read_procedure POST.apply_transition","isolation_question","격리 보고 출처=user_report; 문서 절차로 다음 확인, 해당 출처 재요청은 기존 인용 재사용"),
 ("D07","완료 진술을 최종 보고 자료로 연결","S2.result POST.verify_progress POST.apply_transition","repair_complete","구체적으로 완료한 item만 체크. 사용자 확인 원인/교체 결과/미확인 항목 따로 기록"),
 ("D08","선행 단계 건너뛴 조치 보고","POST.verify_progress POST.apply_transition","out_of_order","실제 정지 사실 보존, 예비기/부하전환 미완 표시, 선행 조건 자동 완료 금지"),
 ("D09","관리자 시뮬레이션은 AI 밖에서","S2.read_telemetry","admin_fixture","외부 fixture 변경 후 재조회; AI 도구가 is_running/센서/PLC를 쓰지 않음","관리자/데모 환경","외부 계약 필요"),
 ("R01","대화 기반 초안과 링크, 사람이 제출","S6.collect_facts S6.validate_report S6.save_report","report_draft","case 사실/완료진술/전후 관측/출처/미확인을 필드에 매핑. DRAFT만 저장"),
 ("X01","phase와 이번 요청 의도 독립","MAIN.route_request POST.phase_gate","phase_routing","원인 검토 중 알람·추이 질의 가능. 단계 고정으로 요청을 가이드에 가두지 않음"),
 ("X02","대상·대화·사건 사이 기억 분리","MAIN.load_context MAIN.resolve_targets POST.merge_candidates","case_isolation","다른 설비 새 사건에 이전 원인 적용 안 함; 예비기 조회는 primary case 유지"),
 ("X03","증거 재사용·제한 재시도로 비용 제어","POST.expansion_gate S4.repair_items MAIN.repair_answer","bounded_retry","원인 확장 1회/턴, 체크 항목 보완 1회, 설명 보완 1회. 실패만 재실행"),
 ("X04","실패·불충분을 정상·없음과 구분","S1.unavailable S2.telemetry_gate MAIN.verify_result","failure_semantics","HTTP 실패/시계열 누락/출처 부족은 unknown. 성공한 조회와 후보는 보존"),
 ("X05","실제 API와 예시의 ID/필드 차이 추적","MAIN.resolve_targets","catalog_consistency","TR-C2100/TR-C2110, LOU-2110, T-2100 터빈으로 공식 카탈로그 사용","BE/기획 예시 확인","외부 계약 필요"),
 ("F01","체크리스트 추가 항목 자동 생성","POST.apply_transition","future_items","현재는 남은 항목 제안. 자동 추가는 항목 증거/기존 체크 보존 계약 후 별도 구현","기획의 추후 항목","후속 범위"),
]: requirement(*args)


DECISIONS = [
 {"title":"분류 기준은 공통 실행 흐름", "text":"S1~S6를 유지한다. S2는 센서·추이·조치 진행 확인, S5는 문서·현장 보고·설명 중심. 필요하면 서로의 조회 도구를 보조 호출하며 서브그래프 전체를 왕복하지 않는다."},
 {"title":"현재 단계와 이번 요청을 분리", "text":"workflow.phase는 problem_check / cause_review / action_planning / acting / report_ready / closed. 요청의 S 번호와 별개이며, 새 요청 때문에 이전 pending에 갇히지 않는다. closed는 AI의 초안 저장이 아니라 외부 제출/종결 이벤트로 전환한다."},
 {"title":"새 증거가 있을 때만 후보 갱신", "text":"이미 처리한 observation_id·검색 지문은 재사용한다. 관련 후보와 기존 문서로 설명되면 재평가만 한다. 설명되지 않는 새 증거/명시 추가 탐색일 때만 제한된 확장 검색을 한다. 제거 대신 제외 이력과 이유를 남긴다."},
 {"title":"고정하는 것은 사실 카드와 계약", "text":"문장 표현은 LLM에 맡긴다. 수치·단위·시각·정렬·링크·근거 연결·항목 저장은 코드가 관리한다. 테스트 문장을 프롬프트에 넣지 않고 표현을 바꾼 별도 테스트로 확인한다."},
 {"title":"예시와 실제 카탈로그의 차이", "text":"표의 TR-2100/TR-2110은 실제 TR-C2100/TR-C2110과 다르고, T-2100은 펌프가 아닌 터빈이다. 트레인 B 윤활계통은 LOU-2110이다. 예시는 공식 ID로 매핑하거나 기획 표를 고쳐야 하며 코드에 별명을 임의 하드코딩하지 않는다."},
 {"title":"관측 없음은 정상 아님", "text":"현재 backend Tag.currentJudgement()는 null 값에 NORMAL을 반환한다. AI는 값·시각·유효 범위까지 확인한다. 예비기 대기 시 센서 null, 7일 미적재, DE X/Y 미등록은 정상/추이/준비 완료라고 만들 수 없다."},
 {"title":"팀 간 연결이 필요한 부분", "text":"트레인/별명/예비 관계/태그 위치·축, 정확한 집계 품질, UI 선택 이벤트, 동기화 차트, 그룹 체크리스트·항목 revision, 외부 RAG 검색 정책을 합의해야 실제 표 전체가 동작한다. 이번 산출물은 설계와 로컬 사이트이며 서비스 구현 완료를 뜻하지 않는다."},
]

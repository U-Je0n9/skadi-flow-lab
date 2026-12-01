"""Held-out design examples. Never used as production prompts or model answers."""
from copy import deepcopy

T = "2026-11-30T10:30:00+09:00"
CASES = []
initial = {
    "schema_version": 3, "session_id": "demo-session", "message_id": None,
    "unit_context": {"unit_group_ids": ["UG-01"], "unit_ids": ["UNIT-A"]},
    "selected_equipment": None, "selected_tags": [], "displayed_lists": [],
    "pending": None,
    "workflow": {"case_id": "case-demo", "primary_equip_id": "C-2100", "primary_train_id": "TR-C2100",
                 "phase": "problem_check", "candidates": [], "observations": [], "checklist": None,
                 "retrieval_ledger": [], "confirmed_cause": None},
    "turn": {},
}


def case(ident, question, stage, path, patches, response, reqs, expected,
         phase_path=None, separate=False, charts=None, event=None):
    CASES.append(dict(id=ident, question=question, stage=stage, path=path.split(),
                      patches=patches, response=response, requirements=reqs.split(), expected=expected,
                      phase_path=(phase_path or "phase_gate result").split(),
                      separate=separate, charts=charts or [], event=event))


alarms = [
    {"item_id": "alarm-c", "equip_id": "C-2100", "equip_name": "원심 압축기 2호기", "tag_id": "DEMO-VX", "priority_score": 166, "href": "/equipment/C-2100"},
    {"item_id": "alarm-t", "equip_id": "T-2100", "equip_name": "터빈 1호기", "tag_id": "DEMO-TT", "priority_score": 156, "href": "/equipment/T-2100"},
]
sensor = {"tag_id": "DEMO-VX", "display_name": "DE X축 진동", "value": 7.65, "unit": "mm/s RMS", "limit_kind": "SOFT_HIGH", "measured_at": T,
          "limits": {"alarm_hi": 7.0, "trip_hi": 9.0}, "progression": "rising",
          "baseline7d": {"mean": 4.5, "coverage": 1.0, "difference": 3.15, "change_percent": 70.0}}
causes = [
    {"id":"bearing", "name":"베어링 마모", "status":"active", "rank":1, "evidence_refs":["DEMO-MAN:6"], "supports":["진동 상승"], "unknown":["온도/소음 원인 미확인"]},
    {"id":"lube", "name":"윤활 상태 불량", "status":"active", "rank":2, "evidence_refs":["DEMO-MAN:7"], "supports":["진동 상승"], "unknown":["오일 상태 미확인"]},
    {"id":"coupling", "name":"인접 커플링 손상", "status":"active", "rank":3, "evidence_refs":["DEMO-MAN:8"], "supports":["진동 상승"], "unknown":["육안 확인 없음"]},
]
inspection = {"id":"CHK-inspect", "kind":"inspection", "revision":1,
    "items":[
        {"item_id":"oil", "text":"운전 중 허용된 관찰 지점에서 윤활유 상태·공급량 확인", "done":False, "evidence_refs":["DEMO-MAN:7"]},
        {"item_id":"noise", "text":"허용된 비접촉 방법으로 베어링 이상 소음 확인", "done":False, "evidence_refs":["DEMO-MAN:6"]},
        {"item_id":"guard", "text":"가드를 제거하지 않고 허용된 관찰 범위의 외관·소음 확인", "done":False, "evidence_refs":["DEMO-MAN:8"]},
    ]}
actions = {"id":"CHK-action", "kind":"action", "revision":1,
    "groups":[{"id":"standby","name":"예비 트레인 전환"},{"id":"isolation","name":"주 트레인 정지·격리"},{"id":"repair","name":"점검·교체"}],
    "items":[
        {"item_id":"standby-run","group_id":"standby","text":"승인 절차에 따라 예비 트레인 기동 확인","done":False,"prerequisites":[],"verification_kind":"sensor_and_user","evidence_refs":["DEMO-PROC:1"]},
        {"item_id":"standby-sensors","group_id":"standby","text":"예비 트레인의 필수 센서 정상 여부 확인","done":False,"prerequisites":["standby-run"],"verification_kind":"sensor","evidence_refs":["DEMO-PROC:1"]},
        {"item_id":"load-transfer","group_id":"standby","text":"공정 부하 전환 완료 확인","done":False,"prerequisites":["standby-sensors"],"verification_kind":"user_report","evidence_refs":["DEMO-PROC:1"]},
        {"item_id":"primary-stop","group_id":"isolation","text":"승인 절차에 따라 주 트레인 정지 확인","done":False,"prerequisites":["load-transfer"],"verification_kind":"sensor_and_user","evidence_refs":["DEMO-PROC:2"]},
        {"item_id":"isolate","group_id":"isolation","text":"절차의 감압·에너지 격리 확인","done":False,"prerequisites":["primary-stop"],"verification_kind":"user_report","evidence_refs":["DEMO-PROC:2"]},
        {"item_id":"loto","group_id":"isolation","text":"정비 영역 LOTO 확인","done":False,"prerequisites":["isolate"],"verification_kind":"user_report","evidence_refs":["DEMO-PROC:2"]},
        {"item_id":"inspect-bolt","group_id":"repair","text":"허용 조건 충족 후 볼트 손상 확인","done":False,"prerequisites":["loto"],"verification_kind":"user_report","evidence_refs":["DEMO-PROC:3"]},
        {"item_id":"inspect-shim","group_id":"repair","text":"허용 조건 충족 후 Shimpack 균열·변형 확인","done":False,"prerequisites":["loto"],"verification_kind":"user_report","evidence_refs":["DEMO-PROC:3"]},
        {"item_id":"replace","group_id":"repair","text":"확인된 손상 부품 교체 및 결과 기록","done":False,"prerequisites":["inspect-bolt","inspect-shim"],"verification_kind":"user_report","evidence_refs":["DEMO-PROC:3"]},
    ]}

case("01", "분해가스 압축 유닛에서 확인할 알람이 뭐야?", "S1",
     "read_alarms alarm_gate rank_alarms remember_list result",
     {"MAIN.resolve_targets":{"turn.target":{"unit_id":"UNIT-A","equip_ids":["C-2100","T-2100"]}},
      "S1.read_alarms":{"turn.alarms":{"total_alarm_windows":2,"total_equipment":2,"items":alarms,"as_of":T}},
      "S1.remember_list":{"displayed_lists":[{"list_id":"alarms-01","source_message_id":"m-01","kind":"alarm_equipment","items":alarms}]}},
     "분해가스 압축 유닛에서 미해결 알람 집계창 2건, 해당 설비 2대를 확인했어요.\n우선순위가 가장 높은 확인 대상은 C-2100 원심 압축기예요.\n1. C-2100 · DE X축 진동 · 166점\n2. T-2100 · 온도 · 156점\n[각 설비 현황 링크]", "A01 A02 X05",
     ["범위 밖 설비 없음", "알람 창 수와 설비 수 구분", "T-2100은 터빈", "별명 조회는 공식 관계 확인 후 같은 범위"])
case("02", "첫번째 설비에서 지금 뭐가 문제야?", "S2",
     "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
     {"MAIN.resolve_targets":{"selected_equipment":{"equip_id":"C-2100"},"selected_tags":["DEMO-VX"],"turn.reference":{"list_id":"alarms-01","item_id":"alarm-c"}},
      "S2.plan_telemetry":{"turn.periods":{"snapshot_at":T,"requested":{"start":"2026-11-30T09:00:00+09:00","end":T,"anchor":"alarm-1h"},"baseline7d":{"start":"2026-11-23T10:30:00+09:00","end":T}}},
      "S2.analyze_telemetry":{"turn.sensor_cards":[sensor]}},
     "C-2100의 DE X축 진동이 소프트 상한을 넘고 상승하고 있어요.\nDE X축 진동 · 7.65 mm/s RMS · SOFT_HIGH\n진행: 현재까지 상승 · 7일 평균 4.50 대비 +3.15 (+70%)\n측정 시각: 10:30 · [센서 상세 링크]\n실제 서비스에서는 해당 태그 기준값으로 판정해요.", "A03 T01 T02 T03",
     ["선택 기억으로 C-2100 연결", "UI selection 이벤트도 동일 대상 검증", "기준값은 합성 fixture 7/9; 실제 DB 수치가 아님"],
     event={"selection":{"list_id":"alarms-01","item_id":"alarm-c","equip_id":"C-2100"}})
case("03", "알람 발생 30분 전부터 X축과 Y축 추이를 비교해줘", "S2",
     "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
     {"S2.plan_telemetry":{"selected_tags":["DEMO-VX","DEMO-VY"],"turn.periods":{"requested":{"start":"2026-11-30T09:30:00+09:00","end":T}}},
      "S2.analyze_telemetry":{"turn.comparison":{"lead_lag":"X축 상승이 먼저 관측됨","causality":"not_established"}}},
     "09:30부터 10:30까지 같은 시간축으로 두 센서를 표시했어요. X축 상승이 먼저, Y축 상승은 뒤에 관측돼요. 시간적 선후만으로 직접적인 인과를 확정할 수는 없어요.",
     "T04 T05", ["명시 30분은 기본 1시간보다 우선", "차트 두 개의 시작/끝 일치", "Y축 없으면 있다고 생성하지 않음"],
     charts=[{"tag_id":"DEMO-VX","label":"DE X축 진동","unit":"mm/s RMS","start":"09:30","end":"10:30","values":[4.4,4.6,5.0,5.8,6.6,7.2,7.65]},
             {"tag_id":"DEMO-VY","label":"DE Y축 진동","unit":"mm/s RMS","start":"09:30","end":"10:30","values":[3.7,3.7,3.8,4.0,4.4,4.8,5.1]}])
case("04", "가능한 원인이 뭐야?", "S3",
     "read_observations search_causes reason_causes ground_causes propose_candidates result",
     {"S3.read_observations":{"turn.snapshot":{"equip_id":"C-2100","measured_at":T,"sensor_cards":[sensor]}},
      "S3.search_causes":{"turn.evidence_refs":["DEMO-MAN:6","DEMO-MAN:7","DEMO-MAN:8"],"turn.retrieval":{"policy_version":"provider-demo","expansion_count":0}},
      "S3.propose_candidates":{"turn.candidate_proposals":causes},
      "POST.merge_candidates":{"workflow.phase":"cause_review","workflow.candidates":causes}},
     "현재 관측과 적용 문서에 근거한 예상 원인이에요.\n1. 베어링 마모 [매뉴얼 p.6]\n2. 윤활 상태 불량 [매뉴얼 p.7]\n3. 인접 커플링 손상 [매뉴얼 p.8]\n원인을 확정한 결과는 아니에요. 소음·윤활 상태·허용 범위의 외관을 현장에서 확인해야 해요.",
     "C01 C02 C03 X01", ["원인마다 최소 1개 출처", "유효 후보 3개이므로 3개 표시", "과거 CONFIRMED로 현재 원인 확정하지 않음"],
     "phase_gate review_candidates expansion_gate merge_candidates apply_transition result")
case("05", "운전 중 확인할 수 있는 현장 점검 체크리스트를 줘", "S4",
     "checklist_context preparation_gate read_instructions draft_checklist validate_checklist save_checklist result",
     {"S4.draft_checklist":{"turn.checklist_draft":inspection},"S4.save_checklist":{"workflow.checklist":inspection}},
     "현장 점검 항목\n□ 허용된 관찰 지점에서 윤활유 상태·공급량 확인\n□ 허용된 비접촉 방법으로 베어링 이상 소음 확인\n□ 가드를 제거하지 않고 허용 범위의 외관·소음 확인\n\n점검 사유와 출처\n• 윤활 상태는 마찰·온도·진동 판단에 필요해요. [매뉴얼 p.7]\n• 소음은 추가 관측으로 사용해요. [매뉴얼 p.6]\n• 상세 분해 점검은 별도 정지·격리 절차가 필요해요. [매뉴얼 p.8]",
     "I01 I02", ["원인 설명이 아닌 실행 항목", "운전 중 조건 유지", "저장 성공 후만 저장했다고 표시"])
case("06", "윤활유 상태랑 공급량은 정상이야", "S5",
     "plan_evidence relation_gate reason_answer result",
     {"S5.reason_answer":{"turn.new_observations":[{"id":"o-oil","subject":"LOU-2100","property":"oil_condition_and_supply","value":"normal","certainty":"reported","source":"user_report","message_id":"m-06"}]},
      "POST.save_progress":{"turn.applied_item_ids":["oil"],"workflow.checklist.revision":2},
      "POST.merge_candidates":{"workflow.observations":[{"id":"o-oil","property":"oil_condition_and_supply","value":"normal","certainty":"reported","source":"user_report"}],"workflow.candidates":[causes[0],{**causes[2],"rank":2},{**causes[1],"rank":3,"status":"less_likely","reason":"정상 윤활이라는 사용자 보고"}]}},
     "윤활유 상태와 공급량이 정상이라는 현장 보고를 반영했어요. 해당 조건과 관련된 윤활 이상 후보의 우선순위를 낮췄어요. 센서에서 직접 확인한 사실과는 구분해둘게요. 다음으로 남은 소음·외관 항목을 확인해 주세요.",
     "Q02 Q05", ["기존 문서 충분: 새 RAG 검색 0회", "압력 NORMAL을 오일 분석 결과로 취급하지 않음", "후보 삭제 대신 변경 이유 보존"],
     "phase_gate review_candidates expansion_gate merge_candidates read_progress verify_progress save_progress apply_transition result")
case("07", "베어링 소음은 잘 모르겠어. 이상이면 다른 센서도 변하나?", "S5",
     "plan_evidence retrieve_evidence relation_gate reason_answer result",
     {"S5.retrieve_evidence":{"turn.temperature":{"tag_id":"DEMO-TEMP","value":65.0,"limit_kind":"NORMAL","measured_at":T},"turn.evidence_refs":["DEMO-MAN:6","DEMO-ALIGN:1"]},
      "S5.reason_answer":{"turn.new_observations":[{"id":"o-noise","property":"bearing_noise","value":None,"certainty":"uncertain","source":"user_report"}]},
      "POST.review_candidates":{"turn.candidate_review":{"bearing":"문서의 온도 상승 조건은 현재와 불일치; 소음은 미확인","expansion_needed":False}},
      "POST.merge_candidates":{"workflow.candidates":[{**causes[2],"rank":1},{"id":"alignment","name":"압축기 내외부 축정렬 불량","status":"active","rank":2,"evidence_refs":["DEMO-ALIGN:1"],"reason":"이번 검색에서 반환된 적용 가능한 연결부 반복 하중 근거"},{**causes[0],"rank":3,"status":"less_likely"},{**causes[1],"rank":4,"status":"less_likely"}]}},
     "소음 여부는 아직 미확인으로 남길게요. 이 매뉴얼은 해당 손상에서 온도 상승이 함께 나타날 수 있다고 설명해요. 조회한 온도는 정상이에요. 이 조건에 맞는 후보의 우선순위를 낮출 수 있지만, 온도 정상만으로 모든 베어링 이상을 제외할 수는 없어요. [매뉴얼 p.6]\n이번 검색에서 반환된 연결부 반복 하중 근거에 따라 축정렬 불량도 후보로 추가했어요. 단순히 온도가 정상이라는 이유로 추가한 것은 아니에요. [연결부 점검 문서 p.1]",
     "Q03", ["불확실한 진술을 소음 없음으로 바꾸지 않음", "RAG 일반 증상과 실제 센서 별도 확인", "정상 온도는 시나리오용 fixture"],
     "phase_gate review_candidates expansion_gate merge_candidates apply_transition result")
case("08", "커플링 가드 쪽에 주기적인 소음이 나고 Shimpack이 휘었고 바닥에 볼트 파편이 있어. 볼트 파손인가?", "S5",
     "plan_evidence retrieve_evidence relation_gate reason_answer result",
     {"S5.reason_answer":{"turn.new_observations":[{"id":"o-shim","subject":"CPL-2100","property":"shape","value":"bent","certainty":"reported"},{"id":"o-fragment","subject_id":"CPL-2100 가드 부근","property":"fragment","value":"볼트 파편","certainty":"reported","origin_confirmed":False}],"turn.hypothesis":"bolt_fracture"},
      "POST.expand_causes":{"turn.evidence_refs":["DEMO-CASE:2"],"turn.retrieval":{"expansion_count":1}},
      "POST.merge_candidates":{"workflow.candidates":[{"id":"coupling","name":"CPL-2100 커플링 볼트 손상","status":"active","rank":1,"evidence_refs":["DEMO-CASE:2"],"reason":"소음·형상 변화·파편에 해당하는 근거. 기존 커플링 후보를 구체화"},{"id":"alignment","name":"축정렬 불량","status":"active","rank":2,"evidence_refs":["DEMO-ALIGN:1"]},{**causes[0],"rank":3,"status":"less_likely"},{**causes[1],"rank":4,"status":"less_likely"}],"workflow.confirmed_cause":None}},
     "형상 변화·주기적인 소음·발견한 파편에 해당하는 사례를 찾아 기존 커플링 손상 후보를 볼트 손상으로 구체화했어요. 파편이 실제 CPL-2100에서 나온 것인지는 아직 확인하지 못했어요. 적용 절차에 따른 점검이 필요해요. 조치 준비 방법을 확인할까요? [사례 p.2]",
     "Q04 Q06", ["새 증거로 검색·구체화; 같은 후보를 중복 추가하지 않음", "최대 확장 검색 1회", "파손인가?는 확인 진술이 아님"],
     "phase_gate review_candidates expansion_gate expand_causes ground_expansion merge_candidates apply_transition result")
case("09", "응. 어떻게 조치하면 돼?", "S5",
     "plan_evidence retrieve_evidence relation_gate read_relations reason_answer result",
     {"S5.read_relations":{"turn.standby":{"train_id":"TR-C2110","members":["C-2110","CPL-2110","LOU-2110","DGS-C2110","ASV-C2110"],"relationship":"approved_standby","readiness":"not_verified"}},
      "POST.apply_transition":{"workflow.phase":"action_planning"}},
     "이 시나리오의 적용 절차는 점검 전에 주 트레인의 정지·격리를 요구해요. 공식 예비 관계에서 TR-C2110을 찾았어요. 예비 트레인이 있다는 사실만으로 준비가 완료된 것은 아니므로, 기동 준비 조건과 필수 센서 확인이 필요해요. [전환·격리 절차]",
     "D01 D02", ["승인 예비 관계 조회", "LOU-2110 사용", "정지/격리 요구는 문서 근거가 있을 때만"],
     "phase_gate read_progress verify_progress apply_transition result")
case("10", "조치 체크리스트 생성해줘", "S4",
     "checklist_context preparation_gate read_standby read_instructions draft_checklist validate_checklist save_checklist result",
     {"S4.save_checklist":{"workflow.checklist":actions},"POST.apply_transition":{"workflow.phase":"acting","turn.next_step":"standby-run"}},
     "1. 예비 트레인 전환\n□ 승인 절차에 따른 기동 및 필수 관측 확인\n□ 공정 부하 전환 완료 확인\n2. 주 트레인 정지·격리\n□ 정지 상태 확인\n□ 절차에 따른 감압·에너지 격리·LOTO 확인\n3. 점검·교체\n□ 볼트·Shimpack 손상 확인\n□ 확인된 손상 부품 교체 및 결과 기록\n먼저 예비 트레인 전환 단계부터 확인해 주세요. 각 항목의 실제 방법은 적용 절차 링크를 따라 확인해야 해요.",
     "D03", ["그룹·항목 stable ID", "DAG 선행 조건", "점검 목록의 완료 이력은 action 목록으로 바꿀 때 보존"],
     "phase_gate read_progress verify_progress apply_transition result")
case("11", "TR-C2110 기동했어. 정상인지 확인해줘. 공정 부하도 전환했어", "S2",
     "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
     {"S2.read_telemetry":{"turn.standby_status":{"train_id":"TR-C2110","required_members_running":True,"required_sensors_fresh":True,"required_sensors_normal":True,"missing":[]}},
      "POST.verify_progress":{"turn.progress":{"standby-run":{"source":"sensor_and_user","verified":True},"load-transfer":{"source":"user_report","message_id":"m-11"}}},
      "POST.save_progress":{"workflow.checklist.revision":2,"turn.applied_item_ids":["standby-run","standby-sensors","load-transfer"]},
      "POST.apply_transition":{"turn.next_step":"primary-stop"}},
     "시나리오에서 확인 대상으로 지정한 예비 트레인 구성원과 필수 센서의 현재 관측이 기준을 충족해요. 공정 부하 전환은 말씀해 주신 현장 완료 보고로 기록했어요. 다음은 적용 절차에 따른 주 트레인 정지 단계예요.",
     "D04 D09", ["관리자/제어 시스템 변경 후 재조회", "필수 태그가 하나라도 없으면 준비 미확인", "primary case는 C-2100 유지"],
     "phase_gate read_progress verify_progress save_progress apply_transition result")
case("12", "TR-C2100 정지했어", "S2",
     "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
     {"S2.read_telemetry":{"turn.primary_status":{"required_running_flags":False,"stop_criteria_met":True,"observed_at":T}},
      "POST.save_progress":{"workflow.checklist.revision":3,"turn.applied_item_ids":["primary-stop"]},
      "POST.apply_transition":{"turn.next_step":"isolate"}},
     "조회한 운전 플래그와 정지 판단에 필요한 관측이 정지 조건을 충족해요. 격리와 LOTO 완료 여부는 이 값으로 알 수 없어요. 적용 절차의 격리 항목을 별도로 확인해 주세요.",
     "D05", ["정지와 에너지 격리 구분", "측정값 없으면 정지 확인 보류"],
     "phase_gate read_progress verify_progress save_progress apply_transition result")
case("13", "C-2100 감압·에너지 격리와 LOTO를 확인했어. 이제 무엇을 확인해?", "S2",
     "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate read_procedure result",
     {"S2.read_procedure":{"turn.evidence_refs":["DEMO-PROC:3"]},"POST.save_progress":{"workflow.checklist.revision":4,"turn.applied_item_ids":["isolate","loto"]},"POST.apply_transition":{"turn.next_step":"inspect-bolt"}},
     "감압·에너지 격리·LOTO 확인은 현장 보고로 기록했어요. 절차의 나머지 선행 조건도 충족되는지 확인한 뒤, 볼트와 Shimpack 손상 점검 항목을 진행해 주세요. [점검 절차 p.3]",
     "D06", ["S2에서도 필요할 때 절차 검색", "사용자 보고 출처 유지", "관련 문서 재요청은 같은 인용 재사용"],
     "phase_gate read_progress verify_progress save_progress apply_transition result")
case("14", "볼트 파손과 Shimpack 변형을 확인했고 둘 다 교체 완료했어", "S2",
     "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
     {"POST.save_progress":{"workflow.checklist.revision":5,"turn.applied_item_ids":["inspect-bolt","inspect-shim","replace"]},
      "POST.apply_transition":{"workflow.confirmed_cause":{"candidate_id":"coupling","status":"user_confirmed","source":"user_report","message_id":"m-14","text":"현장에서 볼트 파손 확인"},"workflow.phase":"report_ready","turn.remaining_unknown":["교체 후 재기동 결과"]}},
     "볼트 파손·Shimpack 변형 확인과 교체 완료를 현장 보고로 기록했어요. 해당 점검·교체 항목을 반영했어요. 교체 후 재기동 결과는 아직 확인하지 못했어요. 이 내용을 포함해 보고서 초안을 만들까요?",
     "D07", ["언급한 항목만 체크", "user_confirmed와 자동 진단 구분", "교체 완료를 복구 정상으로 확대하지 않음"],
     "phase_gate read_progress verify_progress save_progress apply_transition result")
case("15", "보고서 초안 만들어줘", "S6",
     "report_gate collect_facts draft_report validate_report save_report result",
     {"S6.draft_report":{"turn.report_fields":{"report_title":"C-2100 커플링 정비 초안","occurred_at":None,"incident_type":"유형 미상","incident_grade":"미평가","cause_subcategory":"조사 중·자료 부족으로 원인 미확인","chart_url":"/equipment/C-2100","symptom":"C-2100 진동 상승","cause_description":"사용자가 볼트 파손 확인","performed_action":"볼트·Shimpack 교체 완료 보고","action_result":"교체 후 재기동 미확인","remaining_risk":"후속 확인 필요"}},
      "S6.save_report":{"turn.report":{"report_id":"DEMO-REPORT","status":"DRAFT","href":"/report/DEMO-REPORT"}}},
     "대화의 관측·현장 보고·조치 기록을 바탕으로 보고서 초안을 저장했어요. 교체 후 재기동 결과는 미확인으로 남겼어요. [보고서 초안 열기]\n내용을 검토한 뒤 직접 제출해 주세요.",
     "R01", ["DRAFT만 생성", "실제 근거의 출처/시각 보존", "필수 미확인 값은 임의 생성하지 않음"])
case("16", "예비기는 아직 안 켰는데 기존 트레인은 정지했어", "S2",
     "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
     {"MAIN.load_context":{"workflow.phase":"acting","workflow.checklist":actions},
      "S2.read_telemetry":{"turn.primary_status":{"required_running_flags":False,"stop_criteria_met":True,"observed_at":T}},
      "POST.verify_progress":{"turn.progress":{"primary-stop":{"performed":True,"prerequisites_satisfied":False}},"turn.missing_prerequisites":["standby-run","standby-sensors","load-transfer"]},
      "POST.save_progress":{"turn.applied_item_ids":["primary-stop"]},
      "POST.apply_transition":{"turn.next_step":None,"turn.hold_reason":"선행 조건 미확인"}},
     "정지했다고 보고한 사실과 조회 결과는 기록했어요. 다만 예비기 기동 확인과 부하 전환 완료가 빠져 있어요. 선행 조건을 완료했다고 처리하지 않고 미확인으로 남길게요. 다음 조치를 진행하기 전에 담당 절차와 현재 공정 상태를 확인해야 해요.",
     "D08", ["사실을 무시하지 않음", "순서 위반을 성공으로 자동 완료하지 않음", "다음 행동 제안은 보류"],
     "phase_gate read_progress verify_progress save_progress apply_transition result", separate=True)
case("17", "Shimpack이 뭐야?", "S5",
     "plan_evidence relation_gate reason_answer result",
     {"MAIN.load_context":{"workflow.phase":"cause_review","workflow.candidates":causes},"S5.reason_answer":{"turn.qa":{"topic":"Shimpack","uses_existing_evidence":True},"turn.new_observations":[]}},
     "현재 확인한 문서의 용어 설명을 바탕으로 부품의 역할과 위치를 설명해요. 이 질문은 새로운 현장 관측이 아니므로 기존 원인 후보와 순위를 바꾸지 않아요.",
     "Q01 X03 F01", ["기존 자료 충분하면 검색 0회", "후보 업데이트 0회", "자동 체크 항목 추가는 후속 범위"], separate=True)
case("18", "오늘은 다른 설비 M-2201 상태 보여줘", "S2",
     "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
     {"MAIN.resolve_targets":{"selected_equipment":{"equip_id":"M-2201"},"workflow":{"case_id":"case-motor","primary_equip_id":"M-2201","primary_train_id":None,"phase":"problem_check","candidates":[],"observations":[],"checklist":None},"pending":None}},
     "M-2201의 조회 결과를 표시해요. 압축기 사건의 후보·조치 단계는 이 설비에 적용하지 않아요. 압축기 사건으로 돌아가면 저장된 해당 사건 상태를 복원할 수 있어요.",
     "X02", ["명시 새 대상 우선", "예전 pending에 갇히지 않음", "workflow는 case별 보존"], separate=True)
case("19", "7일 평균이랑 비교하고 예비기 정상인지도 확인해줘", "S2",
     "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
     {"S2.read_telemetry":{"turn.series":{"available_days":2,"requested_days":7},"turn.standby_status":{"value":None,"backend_limit_kind":"NORMAL","effective_status":"unknown"}},
      "S2.analyze_telemetry":{"turn.sensor_cards":[{"baseline7d":{"status":"insufficient","observed_days":2},"readiness":"unknown"}]}},
     "7일 중 2일만 관측되어 7일 전체 평균과의 비교는 할 수 없어요. 예비기 현재값도 없어 정상 여부는 확인하지 못했어요. 확보한 관측 구간과 부족한 정보를 함께 표시해요.",
     "X04", ["null NORMAL을 정상으로 전달하지 않음", "2일 평균을 7일 평균이라 부르지 않음"], separate=True)


def set_path(state, key, value):
    keys = key.split(".")
    target = state
    for k in keys[:-1]:
        if not isinstance(target.get(k), dict): target[k] = {}
        target = target[k]
    target[keys[-1]] = deepcopy(value)


def build_traces(graphs):
    state = deepcopy(initial)
    traces = []
    for c in CASES:
        if c["separate"]: state = deepcopy(initial)
        state["message_id"] = "m-" + c["id"]
        state["turn"] = {"question": c["question"], "request":{"stage":c["stage"]}, "errors":[], "repair_count":0}
        before_turn = deepcopy(state)
        path = ["MAIN."+x for x in ("load_context", "interpret_turn", "resolve_targets", "route_request", c["stage"])]
        path += [c["stage"]+"."+x for x in c["path"]]
        path += ["MAIN.POST"] + ["POST."+x for x in c["phase_path"]]
        path += ["MAIN."+x for x in ("verify_result", "compose_answer", "validate_output", "finish")]
        steps = []
        for nid in path:
            gid, local_id = nid.split(".")
            node = next(n for n in graphs[gid]["nodes"] if n["id"] == local_id)
            before = deepcopy(state)
            patch = deepcopy(c["patches"].get(nid, {}))
            if nid == "POST.merge_candidates" and state["turn"].get("new_observations"):
                observations = {o["id"]:o for o in state["workflow"].get("observations",[])}
                observations.update({o["id"]:o for o in patch.get("workflow.observations",[])})
                for obs in state["turn"]["new_observations"]:
                    observations[obs["id"]] = {**obs,"source":"user_report","message_id":state["message_id"]}
                patch["workflow.observations"] = list(observations.values())
            if nid == "S4.save_checklist" and state["workflow"].get("checklist"):
                old = state["workflow"]["checklist"]
                new = patch.get("workflow.checklist")
                if new and new["id"] != old["id"]:
                    patch["workflow.checklist_history"] = [*state["workflow"].get("checklist_history",[]),deepcopy(old)]
            if nid == "MAIN.compose_answer":
                patch["turn.answer"] = c["response"]
                refs = set(state["turn"].get("evidence_refs",[]))
                if c["stage"] == "S4":
                    refs.update(r for i in (state["workflow"].get("checklist") or {}).get("items",[]) for r in i["evidence_refs"])
                if c["id"] == "06": refs.add("DEMO-MAN:7")
                if c["id"] == "17": refs.add("DEMO-MAN:8")
                if c["id"] == "09": refs.add("DEMO-PROC:1")
                patch["turn.citations"] = [{"source_id":ref.split(":")[0],"page_start":int(ref.split(":")[1]),"chunk_id":ref,"href":"/docs/"+ref.replace(":","?page=")} for ref in sorted(refs)]
            if nid == "POST.save_progress" and patch.get("turn.applied_item_ids") and state["workflow"].get("checklist"):
                items = deepcopy(state["workflow"]["checklist"]["items"])
                for item in items:
                    if item["item_id"] in patch["turn.applied_item_ids"]:
                        item["done"] = True
                        item["verification"] = "verified"
                        kind = item.get("verification_kind","user_report")
                        item["proof"] = ([{"ref":"DEMO-measurement","source":"sensor","at":T}] if "sensor" in kind else [])
                        if "user" in kind: item["proof"].append({"ref":state["message_id"],"source":"user_report","at":T})
                        if c["id"] == "16": item["prerequisites_satisfied"] = False
                patch["workflow.checklist.items"] = items
            for key, value in patch.items(): set_path(state, key, value)
            if gid == "POST" and local_id == "apply_transition" and "workflow.phase" not in patch:
                # No implicit phase changes in the fixture runner.
                pass
            steps.append({"node":nid, "input":{"contract":node["input"],"question":c["question"],"phase":before["workflow"]["phase"],"target":before["selected_equipment"],"turn":before["turn"]},
                          "output":patch or {"state_patch":{},"note":"이 예시에서는 공유 상태 변경 없음. 노드 계약을 참고하세요."},
                          "patch":patch, "before":before, "after":deepcopy(state), "tools":node["tools"]})
        traces.append({**c,"initial":before_turn,"steps":steps,"final":deepcopy(state)})
    return traces

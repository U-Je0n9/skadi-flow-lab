"""Held-out design examples. Never used as production prompts or model answers."""

from copy import deepcopy

from contracts import OPERATIONS, OUTPUT_CONTRACTS, checklist_blocks

T = "2026-12-20T00:00:00+09:00"
CASES = []
initial = {
    "schema_version": 3,
    "session_id": "demo-session",
    "message_id": None,
    "unit_context": {"unit_group_ids": ["UG-01"], "unit_ids": ["UNIT-A"]},
    "selected_equipment": None,
    "selected_tags": [],
    "displayed_lists": [],
    "pending": None,
    "pending_requests": [],
    "workflow": {
        "case_id": "case-demo",
        "primary_equip_id": "C-2100",
        "primary_train_id": "TR-C2100",
        "phase": "problem_check",
        "activity": "active",
        "candidates": [],
        "observations": [],
        "checklist": None,
        "retrieval_ledger": [],
        "confirmed_cause": None,
    },
    "turn": {},
}


def case(
    ident,
    question,
    stage,
    path,
    patches,
    response,
    reqs,
    expected,
    phase_path=None,
    separate=False,
    charts=None,
    event=None,
    resume_from=None,
    input_phase=None,
    input_patches=None,
    memory_ids=None,
    profile=None,
):
    CASES.append(
        {
            "id": ident,
            "question": question,
            "stage": stage,
            "path": path.split(),
            "patches": patches,
            "response": response,
            "requirements": reqs.split(),
            "expected": expected,
            "phase_path": (phase_path or "phase_gate result").split(),
            "separate": separate,
            "charts": charts or [],
            "event": event,
            "resume_from": resume_from,
            "input_phase": (input_phase or "").split(),
            "input_patches": input_patches or {},
            "memory_ids": memory_ids or [],
            "profile": profile,
        }
    )


alarms = [
    {
        "item_id": "alarm-c",
        "equip_id": "C-2100",
        "equip_name": "원심 압축기 2호기",
        "tag_id": "VI-C2100-DE-X",
        "priority_score": 152,
        "href": "/equipment/C-2100",
    },
    {
        "item_id": "alarm-cpl",
        "equip_id": "CPL-2100",
        "equip_name": "커플링",
        "tag_id": "VI-CPL2100-R",
        "priority_score": 144,
        "href": "/equipment/CPL-2100",
    },
]
sensor = {
    "tag_id": "VI-C2100-DE-X",
    "tag_name": "DE 축진동 X",
    "measure_code": "SHAFT_VIBRATION",
    "value": 73.0,
    "unit": "µm pk-pk",
    "limit_kind": "SOFT_HIGH",
    "measured_at": "2026-12-19T23:59:00+09:00",
    "limits": {"alarm_hi": 65.0, "trip_hi": 90.0},
    "progression": "elevated_stable",
    "baseline7d": {
        "mean": 40.0,
        "coverage": 1.0,
        "difference": 33.0,
        "change_percent": 82.5,
    },
}
tags = [
    {
        "tag_id": "VI-C2100-DE-" + axis,
        "tag_name": "DE 축진동 " + axis,
        "location": "DE 베어링, 커플링 근처",
        "measure_code": "SHAFT_VIBRATION",
        "sensor_type": "VIBRATION",
        "unit": "µm pk-pk",
    }
    for axis in ("X", "Y")
]
causes = [
    {
        "id": "bearing",
        "name": "베어링 마모",
        "status": "active",
        "rank": 1,
        "evidence_refs": ["DEMO-MAN:6"],
        "supports": ["진동 상승"],
        "unknown": ["온도/소음 원인 미확인"],
    },
    {
        "id": "lube",
        "name": "윤활 상태 불량",
        "status": "active",
        "rank": 2,
        "evidence_refs": ["DEMO-MAN:7"],
        "supports": ["진동 상승"],
        "unknown": ["오일 상태 미확인"],
    },
    {
        "id": "coupling",
        "name": "인접 커플링 손상",
        "status": "active",
        "rank": 3,
        "evidence_refs": ["DEMO-MAN:8"],
        "supports": ["진동 상승"],
        "unknown": ["육안 확인 없음"],
    },
]
inspection = {
    "id": "CHK-inspect",
    "kind": "inspection",
    "case_id": "case-demo",
    "revision": 1,
    "items": [
        {
            "item_id": "oil",
            "text": "운전 중 허용된 관찰 지점에서 윤활유 상태·공급량 확인",
            "done": False,
            "evidence_refs": ["DEMO-MAN:7"],
        },
        {
            "item_id": "noise",
            "text": "허용된 비접촉 방법으로 베어링 이상 소음 확인",
            "done": False,
            "evidence_refs": ["DEMO-MAN:6"],
        },
        {
            "item_id": "guard",
            "text": "가드를 제거하지 않고 허용된 관찰 범위의 외관·소음 확인",
            "done": False,
            "evidence_refs": ["DEMO-MAN:8"],
        },
    ],
}
actions = {
    "id": "CHK-action",
    "kind": "action",
    "case_id": "case-demo",
    "revision": 1,
    "groups": [
        {"id": "standby", "order": 1, "title": "예비 트레인 전환"},
        {"id": "isolation", "order": 2, "title": "주 트레인 정지·격리"},
        {"id": "repair", "order": 3, "title": "점검·교체"},
    ],
    "items": [
        {
            "item_id": "standby-run",
            "group_id": "standby",
            "text": "승인 절차에 따라 예비 트레인 기동 확인",
            "done": False,
            "prerequisites": [],
            "verification_kind": "sensor_and_user",
            "evidence_refs": ["DEMO-PROC:1"],
        },
        {
            "item_id": "standby-sensors",
            "group_id": "standby",
            "text": "예비 트레인의 필수 센서 정상 여부 확인",
            "done": False,
            "prerequisites": ["standby-run"],
            "verification_kind": "sensor",
            "evidence_refs": ["DEMO-PROC:1"],
        },
        {
            "item_id": "load-transfer",
            "group_id": "standby",
            "text": "공정 부하 전환 완료 확인",
            "done": False,
            "prerequisites": ["standby-sensors"],
            "verification_kind": "user_report",
            "evidence_refs": ["DEMO-PROC:1"],
        },
        {
            "item_id": "primary-stop",
            "group_id": "isolation",
            "text": "승인 절차에 따라 주 트레인 정지 확인",
            "done": False,
            "prerequisites": ["load-transfer"],
            "verification_kind": "sensor_and_user",
            "evidence_refs": ["DEMO-PROC:2"],
        },
        {
            "item_id": "isolate",
            "group_id": "isolation",
            "text": "절차의 감압·에너지 격리 확인",
            "done": False,
            "prerequisites": ["primary-stop"],
            "verification_kind": "user_report",
            "evidence_refs": ["DEMO-PROC:2"],
        },
        {
            "item_id": "loto",
            "group_id": "isolation",
            "text": "정비 영역 LOTO 확인",
            "done": False,
            "prerequisites": ["isolate"],
            "verification_kind": "user_report",
            "evidence_refs": ["DEMO-PROC:2"],
        },
        {
            "item_id": "inspect-bolt",
            "group_id": "repair",
            "text": "허용 조건 충족 후 볼트 손상 확인",
            "done": False,
            "prerequisites": ["loto"],
            "verification_kind": "user_report",
            "evidence_refs": ["DEMO-PROC:3"],
        },
        {
            "item_id": "inspect-shim",
            "group_id": "repair",
            "text": "허용 조건 충족 후 Shimpack 균열·변형 확인",
            "done": False,
            "prerequisites": ["loto"],
            "verification_kind": "user_report",
            "evidence_refs": ["DEMO-PROC:3"],
        },
        {
            "item_id": "replace",
            "group_id": "repair",
            "text": "확인된 손상 부품 교체 및 결과 기록",
            "done": False,
            "prerequisites": ["inspect-bolt", "inspect-shim"],
            "verification_kind": "user_report",
            "evidence_refs": ["DEMO-PROC:3"],
        },
    ],
}

case(
    "01",
    "분해가스 압축 유닛에서 확인할 알람이 뭐야?",
    "S1",
    "read_alarms alarm_gate rank_alarms remember_list result",
    {
        "MAIN.resolve_targets": {
            "turn.targets": {
                "scope_kind": "unit",
                "unit_id": "UNIT-A",
                "equip_ids": ["C-2100", "CPL-2100"],
                "role": "browse",
            }
        },
        "S1.read_alarms": {
            "turn.alarms": {
                "total_alarm_windows": 2,
                "total_equipment": 2,
                "display_unit": "equipment",
                "items": alarms,
                "as_of": T,
            }
        },
        "S1.remember_list": {
            "displayed_lists": [
                {
                    "list_id": "alarms-01",
                    "source_message_id": "m-01",
                    "kind": "alarm_equipment",
                    "session_id": "demo-session",
                    "case_id": "case-demo",
                    "revision": 1,
                    "items": [
                        {
                            "item_id": "alarm-c",
                            "position": 1,
                            "target_id": "C-2100",
                        },
                        {
                            "item_id": "alarm-cpl",
                            "position": 2,
                            "target_id": "CPL-2100",
                        },
                    ],
                }
            ]
        },
    },
    "분해가스 압축 유닛에서 미해결 알람이 있는 설비는 2대이며 집계창은 2건이에요.\n먼저 확인할 대상은 152점으로 우선순위가 가장 높은 C-2100 원심 압축기예요.\n1. C-2100 · 원심 압축기 · DE 축진동 X · 152점\n2. CPL-2100 · 커플링 · 케이싱 진동 · 144점\n[C-2100 현황] /equipment/C-2100\n[CPL-2100 현황] /equipment/CPL-2100\n조회 기준: 2026-12-20 00:00 · 설비별 2/2개 표시",
    "A01 A02 X05",
    [
        "범위 밖 설비 없음",
        "알람 창 수와 설비 수 구분",
        "트레인 필터와 설비별 표시를 구분",
        "별명 조회는 공식 관계 확인 후 같은 범위",
    ],
)
case(
    "02",
    "C-2100 선택. 지금 이 설비에서 뭐가 문제야?",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
    {
        "MAIN.resolve_targets": {
            "selected_equipment": {"equip_id": "C-2100"},
            "selected_tags": [tags[0]],
            "turn.reference": {
                "list_id": "alarms-01",
                "item_id": "alarm-c",
                "member_equip_id": "C-2100",
            },
        },
        "S2.plan_telemetry": {
            "turn.periods": {
                "snapshot_at": T,
                "requested": {
                    "start": "2026-12-19T22:20:00+09:00",
                    "end": T,
                    "anchor": "alarm-1h",
                },
                "baseline7d": {"start": "2026-12-13T00:00:00+09:00", "end": T},
            }
        },
        "S2.analyze_telemetry": {"turn.sensor_cards": [sensor]},
    },
    "C-2100의 DE 축진동 X가 소프트 상한을 넘었어요.\nDE 축진동 X · 73 µm pk-pk · SOFT_HIGH\n진행: 상승 후 높은 수준 유지 · 합성 7일 평균 40 대비 +33 (+82.5%)\n측정 시각: 12/19 23:59 · [센서 상세 링크]\n태그/한계값은 v1.15 정의, 평균은 화면 검토용 합성값이에요.",
    "A03 T01 T02 T03",
    [
        "선택 기억으로 C-2100 연결",
        "UI selection 이벤트도 동일 대상 검증",
        "v1.15 공식 한계값 65/90; 평균 40은 합성값, 실제 SQL 조회 아님",
    ],
    event={
        "selection": {
            "list_id": "alarms-01",
            "item_id": "alarm-c",
            "equip_id": "C-2100",
        }
    },
)
case(
    "03",
    "알람 발생 30분 전부터 X축과 Y축 추이를 비교해줘",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
    {
        "S2.plan_telemetry": {
            "selected_tags": tags,
            "turn.periods": {
                "requested": {"start": "2026-12-19T22:50:00+09:00", "end": T}
            },
        },
        "S2.analyze_telemetry": {
            "turn.comparison": {
                "lead_lag": "상승 시작은 비슷하며 기준 초과는 X축이 먼저 관측됨",
                "causality": "not_established",
            }
        },
    },
    "22:50부터 00:00까지 같은 시간축으로 두 센서를 표시했어요. 두 축 모두 상승 후 높은 수준을 유지하지만 기준 초과 시점은 달라요. 시간적 선후만으로 직접적인 인과를 확정할 수는 없어요.",
    "T04 T05",
    [
        "명시 30분은 기본 1시간보다 우선",
        "차트 두 개의 시작/끝 일치",
        "Y축 없으면 있다고 생성하지 않음",
    ],
    charts=[
        {
            "tag_id": "VI-C2100-DE-X",
            "label": "DE X축 진동",
            "unit": "µm pk-pk",
            "start": "22:50",
            "end": "00:00",
            "values": [43, 50, 58, 66, 73, 73, 73],
        },
        {
            "tag_id": "VI-C2100-DE-Y",
            "label": "DE Y축 진동",
            "unit": "µm pk-pk",
            "start": "22:50",
            "end": "00:00",
            "values": [41, 46, 52, 59, 65, 69, 69],
        },
    ],
)
case(
    "04",
    "가능한 원인이 뭐야?",
    "S3",
    "read_observations search_causes reason_causes ground_causes propose_candidates result",
    {
        "S3.read_observations": {
            "turn.snapshot": {
                "equip_id": "C-2100",
                "measured_at": T,
                "sensor_cards": [sensor],
            }
        },
        "S3.search_causes": {
            "turn.evidence_refs": ["DEMO-MAN:6", "DEMO-MAN:7", "DEMO-MAN:8"],
            "turn.retrieval": {"policy_version": "provider-demo", "expansion_count": 0},
        },
        "S3.propose_candidates": {"turn.candidate_proposals": causes},
        "POST.merge_candidates": {
            "workflow.phase": "cause_review",
            "workflow.candidates": causes,
        },
    },
    "현재 관측과 적용 문서에 근거한 예상 원인이에요.\n1. 베어링 마모 [매뉴얼 p.6]\n2. 윤활 상태 불량 [매뉴얼 p.7]\n3. 인접 커플링 손상 [매뉴얼 p.8]\n원인을 확정한 결과는 아니에요. 소음·윤활 상태·허용 범위의 외관을 현장에서 확인해야 해요.",
    "C01 C02 C03 X01",
    [
        "원인마다 최소 1개 출처",
        "유효 후보 3개이므로 3개 표시",
        "과거 CONFIRMED로 현재 원인 확정하지 않음",
    ],
    "phase_gate review_candidates expansion_gate merge_candidates apply_transition result",
)
case(
    "05",
    "운전 중 확인할 수 있는 현장 점검 체크리스트를 줘",
    "S4",
    "checklist_context preparation_gate read_instructions draft_checklist validate_checklist save_checklist result",
    {
        "S4.draft_checklist": {"turn.checklist_draft": inspection},
        "S4.save_checklist": {"workflow.checklist": inspection},
    },
    "현장 점검 항목\n□ 허용된 관찰 지점에서 윤활유 상태·공급량 확인\n□ 허용된 비접촉 방법으로 베어링 이상 소음 확인\n□ 가드를 제거하지 않고 허용 범위의 외관·소음 확인\n\n점검 사유와 출처\n• 윤활 상태는 마찰·온도·진동 판단에 필요해요. [매뉴얼 p.7]\n• 소음은 추가 관측으로 사용해요. [매뉴얼 p.6]\n• 상세 분해 점검은 별도 정지·격리 절차가 필요해요. [매뉴얼 p.8]",
    "I01 I02",
    [
        "원인 설명이 아닌 실행 항목",
        "운전 중 조건 유지",
        "저장 성공 후만 저장했다고 표시",
    ],
)
case(
    "06",
    "윤활유 상태랑 공급량은 정상이야",
    "S5",
    "plan_evidence relation_gate reason_answer result",
    {
        "S5.reason_answer": {
            "turn.new_observations": [
                {
                    "id": "o-oil",
                    "subject": "LOU-2100",
                    "property": "oil_condition_and_supply",
                    "value": "normal",
                    "certainty": "reported",
                    "source": "user_report",
                    "message_id": "m-06",
                }
            ]
        },
        "POST.save_progress": {
            "turn.applied_item_ids": ["oil"],
            "workflow.checklist.revision": 2,
        },
        "POST.merge_candidates": {
            "workflow.observations": [
                {
                    "id": "o-oil",
                    "property": "oil_condition_and_supply",
                    "value": "normal",
                    "certainty": "reported",
                    "source": "user_report",
                }
            ],
            "workflow.candidates": [
                causes[0],
                {**causes[2], "rank": 2},
                {
                    **causes[1],
                    "rank": 3,
                    "status": "less_likely",
                    "reason": "정상 윤활이라는 사용자 보고",
                },
            ],
        },
    },
    "윤활유 상태와 공급량이 정상이라는 현장 보고를 반영했어요. 해당 조건과 관련된 윤활 이상 후보의 우선순위를 낮췄어요. 센서에서 직접 확인한 사실과는 구분해둘게요. 다음으로 남은 소음·외관 항목을 확인해 주세요.",
    "Q02 Q05",
    [
        "기존 문서 충분: 새 RAG 검색 0회",
        "압력 NORMAL을 오일 분석 결과로 취급하지 않음",
        "후보 삭제 대신 변경 이유 보존",
    ],
    "phase_gate review_candidates expansion_gate merge_candidates read_progress verify_progress save_progress apply_transition result",
)
case(
    "07",
    "베어링 소음은 잘 모르겠어. 이상이면 다른 센서도 변하나?",
    "S5",
    "plan_evidence retrieve_evidence relation_gate reason_answer result",
    {
        "S5.retrieve_evidence": {
            "turn.temperature": {
                "tag_id": "TI-C2100-DE-JB",
                "value": 65.0,
                "limit_kind": "NORMAL",
                "measured_at": T,
            },
            "turn.evidence_refs": ["DEMO-MAN:6", "DEMO-ALIGN:1"],
        },
        "S5.reason_answer": {
            "turn.new_observations": [
                {
                    "id": "o-noise",
                    "property": "bearing_noise",
                    "value": None,
                    "certainty": "uncertain",
                    "source": "user_report",
                }
            ]
        },
        "POST.review_candidates": {
            "turn.candidate_review": {
                "bearing": "문서의 온도 상승 조건은 현재와 불일치; 소음은 미확인",
                "expansion_needed": False,
            }
        },
        "POST.merge_candidates": {
            "workflow.candidates": [
                {**causes[2], "rank": 1},
                {
                    "id": "alignment",
                    "name": "압축기 내외부 축정렬 불량",
                    "status": "active",
                    "rank": 2,
                    "evidence_refs": ["DEMO-ALIGN:1"],
                    "reason": "이번 검색에서 반환된 적용 가능한 연결부 반복 하중 근거",
                },
                {**causes[0], "rank": 3, "status": "less_likely"},
                {**causes[1], "rank": 4, "status": "less_likely"},
            ]
        },
    },
    "소음 여부는 아직 미확인으로 남길게요. 이 매뉴얼은 해당 손상에서 온도 상승이 함께 나타날 수 있다고 설명해요. 조회한 온도는 정상이에요. 이 조건에 맞는 후보의 우선순위를 낮출 수 있지만, 온도 정상만으로 모든 베어링 이상을 제외할 수는 없어요. [매뉴얼 p.6]\n이번 검색에서 반환된 연결부 반복 하중 근거에 따라 축정렬 불량도 후보로 추가했어요. 단순히 온도가 정상이라는 이유로 추가한 것은 아니에요. [연결부 점검 문서 p.1]",
    "Q03",
    [
        "불확실한 진술을 소음 없음으로 바꾸지 않음",
        "RAG 일반 증상과 실제 센서 별도 확인",
        "정상 온도는 시나리오용 fixture",
    ],
    "phase_gate review_candidates expansion_gate merge_candidates apply_transition result",
)
case(
    "08",
    "커플링 가드 쪽에 주기적인 소음이 나고 Shimpack이 휘었고 바닥에 볼트 파편이 있어. 볼트 파손인가?",
    "S5",
    "plan_evidence retrieve_evidence relation_gate reason_answer result",
    {
        "S5.reason_answer": {
            "turn.new_observations": [
                {
                    "id": "o-shim",
                    "subject": "CPL-2100",
                    "property": "shape",
                    "value": "bent",
                    "certainty": "reported",
                },
                {
                    "id": "o-fragment",
                    "subject_id": "CPL-2100 가드 부근",
                    "property": "fragment",
                    "value": "볼트 파편",
                    "certainty": "reported",
                    "origin_confirmed": False,
                },
            ],
            "turn.hypothesis": "bolt_fracture",
        },
        "POST.expand_causes": {
            "turn.evidence_refs": ["DEMO-CASE:2"],
            "turn.retrieval": {"expansion_count": 1},
        },
        "POST.merge_candidates": {
            "workflow.candidates": [
                {
                    "id": "coupling",
                    "name": "CPL-2100 커플링 볼트 손상",
                    "status": "active",
                    "rank": 1,
                    "evidence_refs": ["DEMO-CASE:2"],
                    "reason": "소음·형상 변화·파편에 해당하는 근거. 기존 커플링 후보를 구체화",
                },
                {
                    "id": "alignment",
                    "name": "축정렬 불량",
                    "status": "active",
                    "rank": 2,
                    "evidence_refs": ["DEMO-ALIGN:1"],
                },
                {**causes[0], "rank": 3, "status": "less_likely"},
                {**causes[1], "rank": 4, "status": "less_likely"},
            ],
            "workflow.confirmed_cause": None,
        },
    },
    "형상 변화·주기적인 소음·발견한 파편에 해당하는 사례를 찾아 기존 커플링 손상 후보를 볼트 손상으로 구체화했어요. 파편이 실제 CPL-2100에서 나온 것인지는 아직 확인하지 못했어요. 적용 절차에 따른 점검이 필요해요. 조치 준비 방법을 확인할까요? [사례 p.2]",
    "Q04 Q06",
    [
        "새 증거로 검색·구체화; 같은 후보를 중복 추가하지 않음",
        "최대 확장 검색 1회",
        "파손인가?는 확인 진술이 아님",
    ],
    "phase_gate review_candidates expansion_gate expand_causes ground_expansion merge_candidates apply_transition result",
)
case(
    "09",
    "응. 어떻게 조치하면 돼?",
    "S5",
    "plan_evidence retrieve_evidence relation_gate read_relations reason_answer result",
    {
        "S5.read_relations": {
            "turn.standby": {
                "train_id": "TR-C2110",
                "members": ["C-2110", "CPL-2110", "LOU-2110", "DGS-C2110", "ASV-C2110"],
                "relationship": "approved_standby",
                "readiness": "not_verified",
            }
        },
        "POST.apply_transition": {"workflow.phase": "action_planning"},
    },
    "이 시나리오의 적용 절차는 점검 전에 주 트레인의 정지·격리를 요구해요. 공식 예비 관계에서 TR-C2110을 찾았어요. 예비 트레인이 있다는 사실만으로 준비가 완료된 것은 아니므로, 기동 준비 조건과 필수 센서 확인이 필요해요. [전환·격리 절차]",
    "D01 D02",
    ["승인 예비 관계 조회", "LOU-2110 사용", "정지/격리 요구는 문서 근거가 있을 때만"],
    "phase_gate read_progress verify_progress apply_transition result",
)
case(
    "10",
    "조치 체크리스트 생성해줘",
    "S4",
    "checklist_context preparation_gate read_standby read_instructions draft_checklist validate_checklist save_checklist result",
    {
        "S4.save_checklist": {"workflow.checklist": actions},
        "POST.apply_transition": {
            "workflow.phase": "action_planning",
            "turn.next_step": "standby-run",
        },
    },
    "1. 예비 트레인 전환\n□ 승인 절차에 따른 기동 및 필수 관측 확인\n□ 공정 부하 전환 완료 확인\n2. 주 트레인 정지·격리\n□ 정지 상태 확인\n□ 절차에 따른 감압·에너지 격리·LOTO 확인\n3. 점검·교체\n□ 볼트·Shimpack 손상 확인\n□ 확인된 손상 부품 교체 및 결과 기록\n먼저 예비 트레인 전환 단계부터 확인해 주세요. 각 항목의 실제 방법은 적용 절차 링크를 따라 확인해야 해요.",
    "D03",
    [
        "그룹·항목 stable ID",
        "DAG 선행 조건",
        "점검 목록의 완료 이력은 action 목록으로 바꿀 때 보존",
    ],
    "phase_gate read_progress verify_progress apply_transition result",
)
case(
    "11",
    "TR-C2110 기동했어. 정상인지 확인해줘. 공정 부하도 전환했어",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
    {
        "S2.read_telemetry": {
            "turn.standby_status": {
                "train_id": "TR-C2110",
                "required_members_running": True,
                "required_sensors_fresh": True,
                "required_sensors_normal": True,
                "missing": [],
            }
        },
        "POST.verify_progress": {
            "turn.progress": {
                "standby-run": {"source": "sensor_and_user", "verified": True},
                "load-transfer": {"source": "user_report", "message_id": "m-11"},
            }
        },
        "POST.save_progress": {
            "workflow.checklist.revision": 2,
            "turn.applied_item_ids": [
                "standby-run",
                "standby-sensors",
                "load-transfer",
            ],
        },
        "POST.apply_transition": {
            "workflow.phase": "acting",
            "turn.next_step": "primary-stop",
        },
    },
    "시나리오에서 확인 대상으로 지정한 예비 트레인 구성원과 필수 센서의 현재 관측이 기준을 충족해요. 공정 부하 전환은 말씀해 주신 현장 완료 보고로 기록했어요. 다음은 적용 절차에 따른 주 트레인 정지 단계예요.",
    "D04 D09",
    [
        "관리자/제어 시스템 변경 후 재조회",
        "필수 태그가 하나라도 없으면 준비 미확인",
        "primary case는 C-2100 유지",
    ],
    "phase_gate read_progress verify_progress save_progress apply_transition result",
)
case(
    "12",
    "TR-C2100 정지했어",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
    {
        "S2.read_telemetry": {
            "turn.primary_status": {
                "required_running_flags": False,
                "stop_criteria_met": True,
                "observed_at": T,
            }
        },
        "POST.save_progress": {
            "workflow.checklist.revision": 3,
            "turn.applied_item_ids": ["primary-stop"],
        },
        "POST.apply_transition": {"turn.next_step": "isolate"},
    },
    "조회한 운전 플래그와 정지 판단에 필요한 관측이 정지 조건을 충족해요. 격리와 LOTO 완료 여부는 이 값으로 알 수 없어요. 적용 절차의 격리 항목을 별도로 확인해 주세요.",
    "D05",
    ["정지와 에너지 격리 구분", "측정값 없으면 정지 확인 보류"],
    "phase_gate read_progress verify_progress save_progress apply_transition result",
)
case(
    "13",
    "C-2100 감압·에너지 격리와 LOTO를 확인했어. 이제 무엇을 확인해?",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate read_procedure result",
    {
        "S2.read_procedure": {"turn.evidence_refs": ["DEMO-PROC:3"]},
        "POST.save_progress": {
            "workflow.checklist.revision": 4,
            "turn.applied_item_ids": ["isolate", "loto"],
        },
        "POST.apply_transition": {"turn.next_step": "inspect-bolt"},
    },
    "감압·에너지 격리·LOTO 확인은 현장 보고로 기록했어요. 절차의 나머지 선행 조건도 충족되는지 확인한 뒤, 볼트와 Shimpack 손상 점검 항목을 진행해 주세요. [점검 절차 p.3]",
    "D06",
    [
        "S2에서도 필요할 때 절차 검색",
        "사용자 보고 출처 유지",
        "관련 문서 재요청은 같은 인용 재사용",
    ],
    "phase_gate read_progress verify_progress save_progress apply_transition result",
)
case(
    "14",
    "볼트 파손과 Shimpack 변형을 확인했고 둘 다 교체 완료했어",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
    {
        "POST.save_progress": {
            "workflow.checklist.revision": 5,
            "turn.applied_item_ids": ["inspect-bolt", "inspect-shim", "replace"],
        },
        "POST.apply_transition": {
            "workflow.confirmed_cause": {
                "candidate_id": "coupling",
                "status": "user_confirmed",
                "source": "user_report",
                "message_id": "m-14",
                "text": "현장에서 볼트 파손 확인",
            },
            "workflow.phase": "report_ready",
            "turn.remaining_unknown": ["교체 후 재기동 결과"],
        },
    },
    "볼트 파손·Shimpack 변형 확인과 교체 완료를 현장 보고로 기록했어요. 해당 점검·교체 항목을 반영했어요. 교체 후 재기동 결과는 아직 확인하지 못했어요. 이 내용을 포함해 보고서 초안을 만들까요?",
    "D07",
    [
        "언급한 항목만 체크",
        "user_confirmed와 자동 진단 구분",
        "교체 완료를 복구 정상으로 확대하지 않음",
    ],
    "phase_gate read_progress verify_progress save_progress apply_transition result",
)
case(
    "15",
    "보고서 초안 만들어줘",
    "S6",
    "report_gate collect_facts draft_report validate_report save_report result",
    {
        "S6.draft_report": {
            "turn.report_fields": {
                "report_title": "C-2100 커플링 정비 초안",
                "occurred_at": None,
                "incident_type": "유형 미상",
                "incident_grade": "미평가",
                "cause_subcategory": "조사 중·자료 부족으로 원인 미확인",
                "chart_url": "/equipment/C-2100",
                "symptom": "C-2100 진동 상승",
                "cause_description": "사용자가 볼트 파손 확인",
                "performed_action": "볼트·Shimpack 교체 완료 보고",
                "action_result": "교체 후 재기동 미확인",
                "remaining_risk": "후속 확인 필요",
            }
        },
        "S6.save_report": {
            "turn.report": {
                "report_id": "DEMO-REPORT",
                "status": "DRAFT",
                "href": "/report/DEMO-REPORT",
            }
        },
    },
    "대화의 관측·현장 보고·조치 기록을 바탕으로 보고서 초안을 저장했어요. 교체 후 재기동 결과는 미확인으로 남겼어요. [보고서 초안 열기]\n내용을 검토한 뒤 직접 제출해 주세요.",
    "R01",
    [
        "DRAFT만 생성",
        "실제 근거의 출처/시각 보존",
        "필수 미확인 값은 임의 생성하지 않음",
    ],
)
case(
    "16",
    "예비기는 아직 안 켰는데 기존 트레인은 정지했어",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
    {
        "MAIN.load_context": {
            "workflow.phase": "acting",
            "workflow.checklist": actions,
        },
        "S2.read_telemetry": {
            "turn.primary_status": {
                "required_running_flags": False,
                "stop_criteria_met": True,
                "observed_at": T,
            }
        },
        "POST.verify_progress": {
            "turn.progress": {
                "primary-stop": {"performed": True, "prerequisites_satisfied": False}
            },
            "turn.missing_prerequisites": [
                "standby-run",
                "standby-sensors",
                "load-transfer",
            ],
        },
        "POST.save_progress": {"turn.applied_item_ids": ["primary-stop"]},
        "POST.apply_transition": {
            "turn.next_step": None,
            "turn.hold_reason": "선행 조건 미확인",
        },
    },
    "정지했다고 보고한 사실과 조회 결과는 기록했어요. 다만 예비기 기동 확인과 부하 전환 완료가 빠져 있어요. 선행 조건을 완료했다고 처리하지 않고 미확인으로 남길게요. 다음 조치를 진행하기 전에 담당 절차와 현재 공정 상태를 확인해야 해요.",
    "D08",
    [
        "사실을 무시하지 않음",
        "순서 위반을 성공으로 자동 완료하지 않음",
        "다음 행동 제안은 보류",
    ],
    "phase_gate read_progress verify_progress save_progress apply_transition result",
    separate=True,
)
case(
    "17",
    "Shimpack이 뭐야?",
    "S5",
    "plan_evidence relation_gate reason_answer result",
    {
        "MAIN.load_context": {
            "workflow.phase": "cause_review",
            "workflow.candidates": causes,
        },
        "S5.reason_answer": {
            "turn.qa": {"topic": "Shimpack", "uses_existing_evidence": True},
            "turn.new_observations": [],
        },
    },
    "현재 확인한 문서의 용어 설명을 바탕으로 부품의 역할과 위치를 설명해요. 이 질문은 새로운 현장 관측이 아니므로 기존 원인 후보와 순위를 바꾸지 않아요.",
    "Q01 X03 F01",
    [
        "기존 자료 충분하면 검색 0회",
        "후보 업데이트 0회",
        "자동 체크 항목 추가는 후속 범위",
    ],
    separate=True,
)
case(
    "18",
    "오늘은 다른 설비 M-2201 상태 보여줘",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
    {
        "MAIN.resolve_targets": {
            "selected_equipment": {"equip_id": "M-2201"},
            "workflow": {
                "case_id": "case-motor",
                "primary_equip_id": "M-2201",
                "primary_train_id": None,
                "phase": "problem_check",
                "activity": "active",
                "candidates": [],
                "observations": [],
                "checklist": None,
            },
            "pending": None,
        }
    },
    "M-2201의 조회 결과를 표시해요. 압축기 사건의 후보·조치 단계는 이 설비에 적용하지 않아요. 압축기 사건으로 돌아가면 저장된 해당 사건 상태를 복원할 수 있어요.",
    "X02",
    ["명시 새 대상 우선", "예전 pending에 갇히지 않음", "workflow는 case별 보존"],
    separate=True,
)
case(
    "19",
    "7일 평균이랑 비교하고 예비기 정상인지도 확인해줘",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
    {
        "S2.read_telemetry": {
            "turn.series": {"available_days": 2, "requested_days": 7},
            "turn.standby_status": {
                "value": None,
                "backend_limit_kind": "NORMAL",
                "effective_status": "unknown",
            },
        },
        "S2.analyze_telemetry": {
            "turn.sensor_cards": [
                {
                    "baseline7d": {"status": "insufficient", "observed_days": 2},
                    "readiness": "unknown",
                }
            ]
        },
    },
    "7일 중 2일만 관측되어 7일 전체 평균과의 비교는 할 수 없어요. 예비기 현재값도 없어 정상 여부는 확인하지 못했어요. 확보한 관측 구간과 부족한 정보를 함께 표시해요.",
    "X04",
    ["null NORMAL을 정상으로 전달하지 않음", "2일 평균을 7일 평균이라 부르지 않음"],
    separate=True,
)


# The following fixtures describe contract expectations, not model inference.
case(
    "20",
    "알람 목록과 C-2100의 가능한 원인도 알려줘",
    "S1",
    "read_alarms alarm_gate rank_alarms remember_list result",
    {
        "MAIN.resolve_targets": {"selected_equipment": {"equip_id": "C-2100"}},
        "S1.read_alarms": {"turn.alarms": {"items": alarms}},
        "S3.propose_candidates": {"turn.candidate_proposals": causes},
        "POST.merge_candidates": {
            "workflow.candidates": causes,
            "workflow.phase": "cause_review",
        },
    },
    "요청한 알람 조회 결과와 C-2100의 문서 기반 원인 후보를 함께 보여드려요. 알람 점수는 원인 확률이 아니에요.",
    "X06",
    ["S1 결과 뒤 S3 실행", "독립 task 성공 결과 유지", "최종 설명 한 번"],
    separate=True,
)
case(
    "21",
    "원인을 찾고 그 근거로 점검 체크리스트도 만들어줘",
    "S3",
    "read_observations search_causes reason_causes ground_causes propose_candidates result",
    {
        "S3.propose_candidates": {"turn.candidate_proposals": causes},
        "POST.merge_candidates": {
            "workflow.candidates": causes,
            "workflow.phase": "cause_review",
        },
        "S4.save_checklist": {"workflow.checklist": inspection},
    },
    "후보를 먼저 반영한 뒤 그 근거에 연결된 점검 목록을 만들었어요.",
    "X06 X13",
    ["S4 진입 시 갱신 후보 존재", "selected_tags는 객체, groups는 title/order"],
    separate=True,
)
case(
    "22",
    "교체 완료했어. 수행 기록을 반영해서 보고서 초안 써줘",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
    {
        "MAIN.load_context": {
            "workflow.checklist": actions,
            "workflow.phase": "acting",
        },
        "POST.save_progress": {"turn.applied_item_ids": ["replace"]},
        "S6.collect_facts": {
            "turn.report_facts": {"performed_item_ids": ["replace"], "restored": False}
        },
        "S6.save_report": {"turn.report": {"report_id": "DEMO-22", "status": "DRAFT"}},
    },
    "교체 수행 보고를 반영한 초안이에요. 재기동 결과와 나머지 선행 조건은 미확인으로 남겼어요.",
    "X06",
    [
        "S2 POST 이후 S6 사실 수집",
        "완료 기록이 보고서에 반영",
        "복구 정상은 추정하지 않음",
    ],
    "phase_gate read_progress verify_progress save_progress apply_transition result",
    separate=True,
)
case(
    "23",
    "부품은 교체했는데 반대편에서 새 진동이 생겼어",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
    {
        "MAIN.load_context": {
            "workflow.checklist": actions,
            "workflow.phase": "acting",
            "workflow.candidates": causes,
        },
        "S2.read_telemetry": {
            "turn.new_observations": [
                {
                    "id": "new-nde",
                    "subject_id": "C-2100",
                    "property": "NDE 진동",
                    "value": "새 이상",
                    "source": "user_report",
                    "certainty": "reported",
                }
            ]
        },
        "POST.merge_candidates": {
            "workflow.candidates": [
                {
                    **causes[2],
                    "status": "on_hold",
                    "reason": "교체 후 새 관측으로 재평가 필요",
                },
                causes[0],
            ]
        },
        "POST.save_progress": {"turn.applied_item_ids": ["replace"]},
        "POST.apply_transition": {
            "workflow.phase": "cause_review",
            "turn.next_step": None,
        },
    },
    "교체한 사실은 기록했어요. 새 진동 보고 때문에 원인 검토를 다시 열었고 정상 복구로 표시하지 않았어요.",
    "X07",
    ["acting에서도 후보 평가", "교체 수행 기록 보존", "다음 조치 보류"],
    "phase_gate review_candidates expansion_gate merge_candidates read_progress verify_progress save_progress apply_transition result",
    separate=True,
)
case(
    "24",
    "아까 윤활유 정상이라는 건 다른 설비였어",
    "S5",
    "plan_evidence relation_gate reason_answer result",
    {
        "MAIN.load_context": {
            "workflow.phase": "cause_review",
            "workflow.candidates": causes,
            "workflow.observations": [
                {
                    "id": "o-oil",
                    "subject_id": "LOU-2100",
                    "value": "normal",
                    "active": True,
                }
            ],
            "workflow.checklist": inspection,
        },
        "POST.resolve_corrections": {
            "workflow.observations": [
                {
                    "id": "o-oil",
                    "subject_id": "LOU-2100",
                    "value": "normal",
                    "active": False,
                    "superseded_by": "m-24",
                }
            ],
            "turn.invalidated_claim_ids": ["lube-normal-claim"],
        },
        "POST.merge_candidates": {"workflow.candidates": causes},
        "POST.verify_progress": {
            "turn.checklist_patches": [
                {"item_id": "oil", "verification": "unknown", "reason": "근거 정정"}
            ]
        },
    },
    "이 설비의 윤활유가 정상이라는 근거를 철회했어요. 관련 후보 판단과 점검 검증만 다시 확인하고 다른 기록은 유지해요.",
    "X08",
    ["정정 관측 ID 연결", "관련 claim만 재검토", "performed 이력 보존"],
    "phase_gate resolve_corrections review_candidates expansion_gate merge_candidates read_progress verify_progress apply_transition result",
    separate=True,
)
case(
    "25",
    "격리했어. 이제 뭐 해?",
    "S2",
    "plan_telemetry procedure_gate read_procedure result",
    {
        "MAIN.load_context": {
            "workflow.phase": "acting",
            "workflow.checklist": actions,
        },
        "S2.read_procedure": {"turn.evidence_refs": ["DEMO-PROC:2"]},
        "POST.verify_progress": {
            "turn.missing_fields": ["격리 범위", "감압 확인", "LOTO 확인"],
            "turn.isolation_report": {"source": "user_report", "text": "격리했어"},
        },
        "POST.apply_transition": {"turn.next_step": None},
    },
    "격리했다는 보고는 남겼어요. 적용 절차의 감압·에너지 격리 범위와 LOTO 확인까지 끝났는지는 아직 알 수 없어요. 어떤 항목까지 확인했는지 알려주세요.",
    "X11 D06",
    [
        "짧은 원문 자체로 시험",
        "isolate/loto 자동 체크 금지",
        "이미 말한 사실 재요청 최소화",
    ],
    "phase_gate read_progress verify_progress apply_transition result",
    separate=True,
)
case(
    "26",
    "지금 상태도 보고, 조치 전 확인할 절차도 알려줘",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate unavailable procedure_gate read_procedure result",
    {
        "S2.unavailable": {
            "turn.errors": [{"tool": "get_equipment_status", "code": "unavailable"}],
            "turn.current_status": "unknown",
        },
        "S2.read_procedure": {
            "turn.evidence_refs": ["DEMO-PROC:2"],
            "turn.procedure": {"available": True, "execution_readiness": "unknown"},
        },
    },
    "현재 센서 조회는 실패했지만 문서의 준비 절차는 확인했어요. 절차 내용은 안내하되 지금 실행 조건이 갖춰졌다고 판단할 수는 없어요.",
    "X10",
    ["실패한 DB와 성공한 문서 결과 분리", "성공 문서 버리지 않음"],
    separate=True,
)
case(
    "27",
    "이 사건은 잠깐 멈춰두자",
    "S5",
    "plan_evidence relation_gate reason_answer result",
    {
        "MAIN.load_context": {
            "workflow.candidates": causes,
            "workflow.phase": "cause_review",
        },
        "MAIN.apply_control": {"workflow.activity": "paused"},
        "POST.apply_transition": {"turn.next_step": None},
    },
    "원인 후보와 기록을 남겨두고 사건 진행을 잠시 멈췄어요.",
    "X12",
    ["후보 유지", "다음 행동 없음", "LLM 업무 그래프 추가 호출 없음"],
    "phase_gate apply_transition result",
    separate=True,
)
case(
    "28",
    "아까 멈춘 사건 이어서 보자",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
    {
        "MAIN.load_context": {
            "workflow.activity": "paused",
            "workflow.phase": "cause_review",
            "workflow.candidates": causes,
        },
        "MAIN.apply_control": {
            "workflow.activity": "active",
            "turn.needs_refresh": True,
        },
        "POST.apply_transition": {"turn.next_step": None},
    },
    "사건을 다시 열었어요. 다음 행동을 정하기 전에 최신 관측과 선행 조건을 확인해야 해요.",
    "X12",
    ["phase 유지", "resume만으로 옛 정상값 재사용 금지"],
    "phase_gate apply_transition result",
    separate=True,
)
case(
    "29",
    "축진동과 케이싱 진동은 같은 값이야?",
    "S5",
    "plan_evidence retrieve_evidence relation_gate reason_answer result",
    {
        "MAIN.load_context": {"workflow": None},
        "MAIN.resolve_targets": {
            "turn.targets": {"scope_kind": "none", "role": "browse"}
        },
        "S5.reason_answer": {
            "turn.qa": {"different_quantity": True, "direct_value_comparison": False},
            "turn.new_observations": [],
        },
    },
    "이 카탈로그의 축진동은 µm pk-pk, 케이싱 진동은 mm/s RMS로 측정량과 단위가 달라요. 수치를 직접 빼거나 같은 기준으로 판정하면 안 돼요.",
    "Q01 X13 X15",
    [
        "무대상 일반 QA 가능",
        "태그 메타데이터를 근거로 판단",
        "모델 품질은 별도 실측 필요",
    ],
    separate=True,
)
case(
    "30",
    "다른 설비 점검을 보다가 원래 사건으로 돌아왔어",
    "S5",
    "plan_evidence relation_gate reason_answer result",
    {
        "MAIN.load_context": {
            "workflow": None,
            "turn.view_binding": {"case_id": "case-other", "etag": "old-view"},
            "turn.restore": {
                "source_session_match": False,
                "restored_old_state": False,
            },
        },
        "S5.reason_answer": {
            "turn.checklist_patch_status": "rejected_stale_binding",
            "turn.next_step": None,
        },
    },
    "다른 사건의 화면 체크를 이 사건에 합치지 않았어요. 세션 재적재 여부와 사건 연결을 확인한 뒤 해당 사건 목록을 다시 불러와야 해요.",
    "X09 X14",
    [
        "DB 재적재 후 동일 session ID라도 source anchor 검증",
        "stale view patch 거부",
        "PVC/BE 계약 구현 전 복원 완료라고 하지 않음",
    ],
    separate=True,
)
case(
    "31",
    "아까 알람 목록의 첫 번째 설비 상태 알려줘",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
    {
        "MAIN.resolve_targets": {
            "selected_equipment": {"equip_id": "C-2100"},
            "selected_tags": [tags[0]],
            "turn.reference": {
                "list_id": "alarms-01",
                "revision": 1,
                "item_id": "alarm-c",
                "source_message_id": "m-01",
            },
        },
        "S2.analyze_telemetry": {"turn.sensor_cards": [sensor]},
    },
    "앞서 표시한 알람 목록 첫 항목은 C-2100 원심 압축기예요. 해당 설비를 다시 조회한 결과 DE 축진동 X는 73 µm pk-pk, SOFT_HIGH예요. 현재 진행과 7일 비교는 센서 카드에서 확인할 수 있어요.",
    "A03 X06 X16 X22",
    ["트레인을 개별 설비로 오해하지 않음", "실제 목록 첫 equip_id 선택"],
    separate=True,
    resume_from="02",
    memory_ids=["01"],
)
case(
    "32",
    "압축기 진동 원인을 보고 모터는 지난 3일 온도 추이도 보여줘",
    "S3",
    "read_observations search_causes reason_causes ground_causes propose_candidates result",
    {
        "S3.propose_candidates": {"turn.candidate_proposals": causes},
        "POST.merge_candidates": {"workflow.candidates": causes},
    },
    "C-2100 원인 후보와 M-2201의 3일 온도 추이를 작업별로 구분해 표시해요. 모터 조회만으로 압축기 사건의 원인이나 대상을 바꾸지 않아요.",
    "X17 X18",
    ["t1 C-2100 / t2 M-2201", "기간·관측·근거는 task별", "primary 사건 유지"],
    separate=True,
)
case(
    "33",
    "아까 압축기에서 뭐가 문제라고 했지?",
    "S5",
    "plan_evidence relation_gate reason_answer result",
    {
        "MAIN.load_context": {"selected_equipment": {"equip_id": "M-2201"}},
        "S5.reason_answer": {
            "turn.recall": {
                "source_message_id": "m-02",
                "subject_id": "C-2100",
                "historical": True,
            }
        },
    },
    "앞서 C-2100의 DE 축진동 X가 소프트 상한을 넘었다고 안내했어요. 당시 값은 73 µm pk-pk였어요. 이전 대화의 기록이며 현재 재조회 결과는 아니에요.",
    "X16 X18",
    ["현재 선택 M-2201을 과거 압축기로 오인하지 않음", "최근 창 밖 m-02 원문 연결"],
    separate=True,
    resume_from="15",
    memory_ids=["02"],
    profile="recall",
)
case(
    "34",
    "이 대화에서 내가 맨 처음 뭐라고 물었어?",
    "S5",
    "plan_evidence relation_gate reason_answer result",
    {
        "S5.reason_answer": {
            "turn.recall": {"source_message_id": "m-01", "historical": True}
        }
    },
    "이 대화의 첫 질문은 ‘분해가스 압축 유닛에서 확인할 알람이 뭐야?’였어요. 세션의 첫 사용자 메시지 원문을 확인했어요.",
    "X16",
    ["최근 턴 요약이 아닌 첫 사용자 메시지 원문", "설비 선택 요구 없음"],
    separate=True,
    resume_from="15",
    memory_ids=["01"],
    profile="recall",
)
_archived = deepcopy(inspection)
_archived["revision"] = 3
_archived["items"][1].update(done=True, verification="unknown")
case(
    "35",
    "지금 조치표 말고 아까 현장 점검표 두 번째 항목은 확인했어",
    "S5",
    "plan_evidence relation_gate reason_answer result",
    {
        "MAIN.resolve_targets": {
            "turn.reference": {
                "list_id": "CHK-inspect",
                "revision": 1,
                "item_id": "noise",
                "source_message_id": "m-05",
            }
        },
        "S5.reason_answer": {
            "workflow.checklist_history": [_archived],
            "turn.completed_archived_item": "noise",
        },
    },
    "이전 현장 점검표의 두 번째 항목인 베어링 소음 확인을 수행한 것으로 기록했어요. 확인 결과가 정상인지 이상인지는 아직 알 수 없어요. 현재 조치표는 바꾸지 않았어요.",
    "X16 X20",
    ["과거 목록 item_id 연결", "performed와 정상 검증 분리", "현재 조치표 유지"],
    separate=True,
    resume_from="10",
    memory_ids=["05"],
    profile="field_report",
)
case(
    "36",
    "아까 윤활유 정상이라는 건 잘못 말했어. 금속 입자가 늘었어. 보고서 써줘",
    "S6",
    "report_gate collect_facts draft_report validate_report save_report result",
    {
        "S6.collect_facts": {
            "turn.report_facts": {
                "active_observation_ids": ["o-metal"],
                "corrected_before_draft": True,
            }
        },
        "S6.save_report": {"turn.report": {"report_id": "DEMO-36", "status": "DRAFT"}},
    },
    "이전 윤활유 정상 보고를 정정하고 금속 입자 증가를 새 사용자 보고로 반영한 초안이에요. 이 보고만으로 원인을 확정하지 않았어요. [보고서 초안] /reports/DEMO-36",
    "X21 X22",
    ["정정 선반영 후 S6.collect_facts", "이전 관측 비활성화", "새 원인 확정 없음"],
    separate=True,
    resume_from="15",
    memory_ids=["06"],
    input_phase="phase_gate resolve_corrections review_candidates expansion_gate merge_candidates read_progress verify_progress apply_transition result",
    input_patches={
        "MAIN.prepare_input": {"turn.input_effect_status": "applied"},
        "POST.resolve_corrections": {
            "workflow.observations": [
                {
                    "id": "o-oil",
                    "subject_id": "LOU-2100",
                    "value": "normal",
                    "active": False,
                },
                {
                    "id": "o-metal",
                    "subject_id": "LOU-2100",
                    "property": "metal_particles",
                    "value": "increased",
                    "certainty": "reported",
                    "source": "user_report",
                    "message_id": "m-36",
                    "active": True,
                },
            ],
            "workflow.confirmed_cause": None,
        },
        "POST.verify_progress": {
            "turn.invalidated_verifications": ["oil-normal"],
            "turn.next_step": None,
        },
    },
)
_held = deepcopy(actions)
_held["items"][5].update(status="held", verification="unknown")
case(
    "37",
    "조치 체크리스트에서 확인할 수 없는 항목은 보류하고 나머지를 보여줘",
    "S4",
    "checklist_context preparation_gate read_instructions draft_checklist validate_checklist repair_items validate_checklist save_checklist result",
    {
        "S4.save_checklist": {"workflow.checklist": _held},
        "POST.verify_progress": {"turn.next_step": None},
    },
    "근거 확인이 부족한 LOTO 항목은 삭제하지 않고 보류했어요. 그 항목을 선행 조건으로 요구하는 점검·교체도 보류했어요. 독립적으로 가능한 준비 항목은 목록에 남겼어요.",
    "X20",
    ["LOTO held 보존", "inspect/replace blocked", "누락 prerequisite로 우회 불가"],
    separate=True,
    profile="action_checklist",
)
case(
    "38",
    "방금 예비 트레인을 기동했어. 정상인지 확인해줘",
    "S2",
    "plan_telemetry read_telemetry telemetry_gate analyze_telemetry procedure_gate result",
    {
        "MAIN.load_context": {
            "workflow.checklist": actions,
            "workflow.phase": "acting",
        },
        "S2.read_telemetry": {
            "turn.standby_status": {
                "action_at": T,
                "measurement_at": "2026-12-19T23:59:00+09:00",
                "readiness": "unknown",
                "reason": "before_action",
            }
        },
        "POST.verify_progress": {"turn.next_step": None},
    },
    "기동했다는 보고는 기록했어요. 조회된 측정은 기동 이전 값이어서 이번 기동이 정상인지 확인하지 못했어요. 기동 이후 필수 센서 관측을 확인해야 해요.",
    "X19",
    ["행동 전 정상값으로 준비 완료 처리 금지", "다음 정지 권고 없음"],
    "phase_gate read_progress verify_progress apply_transition result",
    separate=True,
    profile="progress",
)
case(
    "39",
    "아까 첫 번째 항목 처리했어",
    "S5",
    "plan_evidence relation_gate reason_answer result",
    {
        "MAIN.resolve_targets": {
            "turn.missing_fields": ["list_id"],
            "pending": {
                "task_id": "t1",
                "request": "아까 첫 번째 항목 처리했어",
                "missing_fields": ["list_id"],
                "candidate_list_ids": ["CHK-inspect", "CHK-action"],
            },
        }
    },
    "현장 점검표의 첫 항목과 조치표의 첫 항목 중 어느 것을 처리했는지 알려 주세요. 아직 두 목록의 완료 상태는 변경하지 않았어요.",
    "X16 X20",
    ["모호한 번호는 해당 차이만 질문", "체크 상태 변경 없음"],
    separate=True,
    resume_from="10",
    memory_ids=["05", "10"],
    profile="clarification",
)

case(
    "40",
    "처음 보여준 원인 후보 중 첫 번째는 어떻게 점검해?",
    "S5",
    "plan_evidence retrieve_evidence relation_gate reason_answer result",
    {
        "MAIN.resolve_targets": {
            "turn.reference": {
                "list_id": "causes-04",
                "revision": 1,
                "item_id": "bearing",
                "source_message_id": "m-04",
            }
        },
        "S5.retrieve_evidence": {"turn.evidence_refs": ["DEMO-MAN:6"]},
        "S5.reason_answer": {"turn.referenced_candidate_id": "bearing"},
    },
    "처음 제시한 목록의 첫 후보는 베어링 마모였어요. 현재 순위의 첫 후보와 구분해서, 해당 후보의 점검 방법과 허용 조건을 매뉴얼 근거로 안내해요.",
    "X16 X18 X22",
    ["최초 목록의 bearing ID 사용", "현재 1위 coupling으로 치환하지 않음"],
    separate=True,
    resume_from="08",
    memory_ids=["04"],
    profile="qa",
)
case(
    "41",
    "지난 대화 첫 번째 것부터 이어서 해줘",
    "S5",
    "plan_evidence relation_gate reason_answer result",
    {
        "MAIN.load_context": {"session_id": "different-demo-session", "workflow": None},
        "MAIN.resolve_targets": {
            "turn.missing_fields": ["previous_target"],
            "pending": {"task_id": "t1", "missing_fields": ["previous_target"]},
        },
    },
    "이 대화에는 가리키는 이전 목록이 없어요. 이어서 확인할 설비나 항목을 알려 주세요.",
    "X16",
    ["다른 세션의 이전 목록을 사용하지 않음", "없는 기억을 생성하지 않음"],
    separate=True,
    profile="clarification",
)

TASK_RUNS = {
    "20": [
        {"stage": "S1", "operation": "list_alarms"},
        {
            "stage": "S3",
            "operation": "discover_causes",
            "depends_on": ["t1"],
            "path": CASES[3]["path"],
            "phase_path": CASES[3]["phase_path"],
        },
    ],
    "21": [
        {
            "stage": "S3",
            "operation": "discover_causes",
            "phase_path": CASES[3]["phase_path"],
        },
        {
            "stage": "S4",
            "operation": "create_inspection",
            "depends_on": ["t1"],
            "path": CASES[4]["path"],
            "phase_path": ["phase_gate", "result"],
        },
    ],
    "22": [
        {"stage": "S2", "operation": "verify_progress"},
        {
            "stage": "S6",
            "operation": "create_report",
            "depends_on": ["t1"],
            "path": CASES[14]["path"],
            "phase_path": ["phase_gate", "result"],
        },
    ],
}
TASK_RUNS["11"] = [
    {
        "stage": "S2",
        "operation": "verify_progress",
        "targets": {
            "scope_kind": "train",
            "train_id": "TR-C2110",
            "equip_ids": ["C-2110", "CPL-2110", "LOU-2110", "DGS-2110", "ASV-2110"],
            "role": "standby",
        },
    }
]
TASK_RUNS["12"] = [
    {
        "stage": "S2",
        "operation": "verify_progress",
        "targets": {
            "scope_kind": "train",
            "train_id": "TR-C2100",
            "equip_ids": ["C-2100", "CPL-2100", "LOU-2100", "DGS-2100", "ASV-2100"],
            "role": "primary",
        },
    }
]

OPERATIONS_BY_CASE = {
    "03": "compare",
    "05": "create_inspection",
    "09": "action_advice",
    "10": "create_action",
    "11": "verify_progress",
    "12": "verify_progress",
    "13": "verify_progress",
    "14": "verify_progress",
    "16": "verify_progress",
    "17": "general_qa",
    "24": "field_report",
    "25": "verify_progress",
    "26": "status",
    "29": "general_qa",
}


TASK_RUNS["32"] = [
    {
        "stage": "S3",
        "operation": "discover_causes",
        "request": "압축기 진동 원인",
        "targets": {
            "scope_kind": "equipment",
            "equip_ids": ["C-2100"],
            "role": "primary",
        },
        "phase_path": [
            "phase_gate",
            "review_candidates",
            "expansion_gate",
            "merge_candidates",
            "apply_transition",
            "result",
        ],
    },
    {
        "stage": "S2",
        "operation": "trend",
        "request": "모터 지난 3일 온도 추이",
        "targets": {
            "scope_kind": "equipment",
            "equip_ids": ["M-2201"],
            "tag_ids": ["TI-M2201-01"],
            "role": "browse",
        },
        "time_ranges": {"requested": {"start": "2026-12-17T00:00:00+09:00", "end": T}},
        "path": [
            "plan_telemetry",
            "read_telemetry",
            "telemetry_gate",
            "analyze_telemetry",
            "procedure_gate",
            "result",
        ],
        "phase_path": ["phase_gate", "result"],
    },
]
OPERATIONS_BY_CASE.update(
    {
        "33": "recall",
        "34": "recall",
        "35": "field_report",
        "37": "create_action",
        "38": "verify_progress",
        "39": "field_report",
    }
)


def normalize_demo(value):
    """Complete synthetic fixture metadata. This is not a production inference rule."""
    if isinstance(value, list):
        for item in value:
            normalize_demo(item)
    elif isinstance(value, dict):
        if "rank" in value and "name" in value and "evidence_refs" in value:
            value.setdefault(
                "subject_id",
                {
                    "lube": "LOU-2100",
                    "coupling": "CPL-2100",
                    "alignment": "CPL-2100",
                }.get(value.get("id"), "C-2100"),
            )
        if "item_id" in value and "text" in value and "evidence_refs" in value:
            value.setdefault("status", "ready")
            value.setdefault("verification", "pending")
            value.setdefault("prerequisites", [])
            value.setdefault(
                "rationale",
                {
                    "oil": "윤활 상태·공급 이상이 있는지 문서의 확인 조건과 대조하기 위해서예요.",
                    "noise": "진동과 함께 나타나는 소음 관측을 추가하기 위해서예요.",
                    "guard": "운전 중 허용된 범위에서 연결부 외관·소음의 단서를 확인하기 위해서예요.",
                }.get(
                    value["item_id"],
                    "적용 절차의 선행 조건과 실제 수행 결과를 확인하기 위한 항목이에요.",
                ),
            )
            value.setdefault(
                "verification_policy_ref",
                "DEMO-POLICY:" + value["item_id"]
                if "sensor" in value.get("verification_kind", "")
                else None,
            )
        for item in value.values():
            normalize_demo(item)


# User observations enter before dependent tasks. Fresh tool findings still enter POST afterward.
for _case in CASES:
    _reported = (
        _case["patches"].get("S5.reason_answer", {}).pop("turn.new_observations", [])
    )
    if _reported:
        for _obs in _reported:
            _obs.setdefault(
                "subject_id",
                _obs.pop(
                    "subject",
                    {"bearing_noise": "C-2100"}.get(_obs.get("property"), "CPL-2100"),
                ),
            )
            _obs.update(
                source="user_report", message_id="m-" + _case["id"], active=True
            )
        _case["input_patches"].setdefault("MAIN.prepare_input", {})[
            "turn.input_observations"
        ] = _reported
    if _case["id"] == "06":
        _case["input_phase"] = _case["phase_path"]
        for _key in list(_case["patches"]):
            if _key.startswith("POST."):
                _case["input_patches"][_key] = _case["patches"].pop(_key)
        _case["phase_path"] = ["phase_gate", "result"]
    if _case["id"] == "24":
        _case["input_phase"] = _case["phase_path"]
        for _key in list(_case["patches"]):
            if _key.startswith("POST."):
                _case["input_patches"][_key] = _case["patches"].pop(_key)
        _case["phase_path"] = ["phase_gate", "result"]
    if _case["id"] in ("11", "12"):
        _status_key = (
            "turn.standby_status" if _case["id"] == "11" else "turn.primary_status"
        )
        _case["patches"]["S2.read_telemetry"][_status_key].update(
            policy_ref="DEMO-POLICY-start"
            if _case["id"] == "11"
            else "DEMO-POLICY-stop",
            policy_source="합성 기준: 현장 승인 규격 아님",
            action_at="2026-12-19T23:57:00+09:00",
            measured_at="2026-12-19T23:59:00+09:00",
        )


for _case in CASES:
    normalize_demo(_case["patches"])
    normalize_demo(_case["input_patches"])


def output_profile(c, operation):
    if c["profile"]:
        return c["profile"]
    return {
        "S1": "alarms",
        "S2": {
            "compare": "sensor_compare",
            "trend": "sensor_compare",
            "verify_progress": "progress",
        }.get(operation, "sensor_status"),
        "S3": "causes",
        "S4": "action_checklist" if operation == "create_action" else "inspection",
        "S5": "action_advice"
        if operation == "action_advice"
        else "field_report"
        if c["id"] in ("06", "07", "08", "24")
        else "qa",
        "S6": "report",
    }[c["stage"]]


def set_path(state, key, value):
    keys = key.split(".")
    target = state
    for k in keys[:-1]:
        if not isinstance(target.get(k), dict):
            target[k] = {}
        target = target[k]
    target[keys[-1]] = deepcopy(value)


def build_traces(graphs):
    state = deepcopy(initial)
    traces = []
    for c in CASES:
        if c["resume_from"]:
            state = deepcopy(
                next(t["final"] for t in traces if t["id"] == c["resume_from"])
            )
        elif c["separate"]:
            state = deepcopy(initial)
        state["message_id"] = "m-" + c["id"]
        state["turn"] = {
            "question": c["question"],
            "request": {"stage": c["stage"]},
            "errors": [],
            "repair_count": 0,
        }
        before_turn = deepcopy(state)
        control = {"27": "pause", "28": "resume"}.get(c["id"])
        runs = deepcopy(
            TASK_RUNS.get(
                c["id"],
                [
                    {
                        "stage": c["stage"],
                        "operation": OPERATIONS_BY_CASE.get(
                            c["id"], OPERATIONS[c["stage"]][0]
                        ),
                    }
                ],
            )
        )
        tasks = (
            [
                {
                    "id": f"t{i + 1}",
                    "stage": r["stage"],
                    "operation": r["operation"],
                    "input": {
                        "request": r.get("request", c["question"]),
                        "case_id": (state["workflow"] or {}).get("case_id"),
                        "targets": deepcopy(
                            r.get(
                                "targets",
                                c["patches"]
                                .get("MAIN.resolve_targets", {})
                                .get(
                                    "turn.targets",
                                    {
                                        "scope_kind": "equipment",
                                        "equip_ids": [
                                            (state["workflow"] or {}).get(
                                                "primary_equip_id", "C-2100"
                                            )
                                        ],
                                        "role": "primary",
                                    }
                                    if state["workflow"]
                                    else {"scope_kind": "none", "role": "browse"},
                                ),
                            )
                        ),
                        "time_ranges": deepcopy(r.get("time_ranges", {})),
                        "conditions": [],
                        "observation_refs": [],
                        "required_context_refs": ["m-" + x for x in c["memory_ids"]],
                    },
                    "depends_on": r.get("depends_on", []),
                }
                for i, r in enumerate(runs)
            ]
            if not control
            else []
        )
        state["turn"].update(
            tasks=tasks,
            task_results={},
            targets={"scope_kind": "none", "role": "browse"},
            control=control,
            processed_effect_ids=[],
        )
        before_turn = deepcopy(state)
        scheduled = [("MAIN.load_context", None), ("MAIN.interpret_turn", None)]
        if control:
            scheduled += [
                ("MAIN.apply_control", None),
                ("MAIN.collect_task_result", None),
                ("MAIN.POST", None),
            ]
            scheduled += [("POST." + n, None) for n in c["phase_path"]]
        else:
            scheduled += [("MAIN.recover_context", None), ("MAIN.prepare_input", None)]
            if c["input_phase"]:
                scheduled += [("MAIN.POST", -1)] + [
                    ("POST." + n, -1) for n in c["input_phase"]
                ]
            for i, r in enumerate(runs):
                scheduled += [
                    ("MAIN." + n, i)
                    for n in ("select_task", "resolve_targets", "route_request")
                ]
                if c["profile"] == "clarification":
                    scheduled += [("MAIN.clarify", i)]
                else:
                    scheduled += [("MAIN." + r["stage"], i)]
                    scheduled += [
                        (r["stage"] + "." + n, i) for n in r.get("path", c["path"])
                    ]
                scheduled += [("MAIN.collect_task_result", i), ("MAIN.POST", i)]
                scheduled += [
                    ("POST." + n, i) for n in r.get("phase_path", c["phase_path"])
                ]
        scheduled += [
            ("MAIN." + n, None)
            for n in (
                "select_task",
                "verify_result",
                "compose_answer",
                "validate_output",
                "finish",
            )
        ]
        steps = []
        for nid, run_index in scheduled:
            gid, local_id = nid.split(".")
            node = next(n for n in graphs[gid]["nodes"] if n["id"] == local_id)
            before = deepcopy(state)
            patch = deepcopy(
                (c["input_patches"] if run_index == -1 else c["patches"]).get(nid, {})
            )
            if nid == "MAIN.prepare_input":
                patch.update(deepcopy(c["input_patches"].get(nid, {})))
                patch.setdefault("turn.input_effect_status", "none")
                observations = patch.get("turn.input_observations", [])
                if observations and state["workflow"]:
                    old = {
                        o["id"]: o for o in state["workflow"].get("observations", [])
                    }
                    old.update({o["id"]: o for o in observations})
                    patch["workflow.observations"] = list(old.values())
                    patch["turn.new_observations"] = observations
                    patch["turn.input_effect_status"] = "applied"
            if nid == "MAIN.recover_context":
                sources = []
                for ident in c["memory_ids"]:
                    source = next(t for t in traces if t["id"] == ident)
                    sources.append(
                        {
                            "message_id": "m-" + ident,
                            "session_id": source["final"]["session_id"],
                            "question": source["question"],
                            "answer": source["response"],
                            "historical": True,
                        }
                    )
                patch["turn.memory_context"] = {
                    "source_message_ids": [x["message_id"] for x in sources],
                    "sources": sources,
                    "status": "unavailable" if c["id"] == "41" else "complete",
                    "source": "session_original_messages",
                }
            if nid == "MAIN.select_task" and run_index is not None:
                patch["turn.current_task_id"] = tasks[run_index]["id"]
                patch["turn.targets"] = deepcopy(tasks[run_index]["input"]["targets"])
                incoming = state["turn"].get("input_observations", [])
                for field, empty in {
                    "evidence_refs": [],
                    "new_observations": incoming,
                    "result": {},
                    "candidate_proposals": [],
                    "missing_fields": [],
                    "errors": [],
                    "sensor_cards": [],
                    "periods": {},
                }.items():
                    patch["turn." + field] = empty
            if nid == "MAIN.resolve_targets" and run_index is not None:
                current_tasks = deepcopy(state["turn"]["tasks"])
                current_tasks[run_index]["input"]["targets"] = deepcopy(
                    patch.get("turn.targets", state["turn"]["targets"])
                )
                if "selected_equipment" in patch:
                    current_tasks[run_index]["input"]["targets"].update(
                        scope_kind="equipment",
                        equip_ids=[patch["selected_equipment"]["equip_id"]],
                    )
                patch["turn.tasks"] = current_tasks
            if (
                nid == "S2.plan_telemetry"
                and run_index is not None
                and "turn.periods" in patch
            ):
                current_tasks = deepcopy(state["turn"]["tasks"])
                current_tasks[run_index]["input"]["time_ranges"] = {
                    k: v
                    for k, v in patch["turn.periods"].items()
                    if isinstance(v, dict)
                }
                patch["turn.tasks"] = current_tasks
            if nid == "MAIN.collect_task_result" and run_index is not None:
                results = deepcopy(state["turn"]["task_results"])
                results[tasks[run_index]["id"]] = {
                    "status": "clarification"
                    if c["profile"] == "clarification"
                    else "partial"
                    if c["id"] == "26"
                    else "ok",
                    "facts": {
                        "stage": runs[run_index]["stage"],
                        "targets": deepcopy(state["turn"].get("targets")),
                        "input": deepcopy(state["turn"]["tasks"][run_index]["input"]),
                        "input_effect_status": state["turn"].get(
                            "input_effect_status", "none"
                        ),
                        "sensor_cards": deepcopy(state["turn"].get("sensor_cards", [])),
                    },
                    "evidence_refs": state["turn"].get("evidence_refs", []),
                    "missing_fields": state["turn"].get("missing_fields", []),
                    "error_codes": [e["code"] for e in state["turn"].get("errors", [])],
                }
                patch["turn.task_results"] = results
            if nid == "POST.merge_candidates" and state["turn"].get("new_observations"):
                observations = {
                    o["id"]: o for o in state["workflow"].get("observations", [])
                }
                observations.update(
                    {o["id"]: o for o in patch.get("workflow.observations", [])}
                )
                for obs in state["turn"]["new_observations"]:
                    observations[obs["id"]] = {
                        **obs,
                        "source": "user_report",
                        "message_id": state["message_id"],
                    }
                patch["workflow.observations"] = list(observations.values())
            if nid == "S4.save_checklist" and state["workflow"].get("checklist"):
                old = state["workflow"]["checklist"]
                new = patch.get("workflow.checklist")
                if new and new["id"] != old["id"]:
                    patch["workflow.checklist_history"] = [
                        *state["workflow"].get("checklist_history", []),
                        deepcopy(old),
                    ]
            if nid == "MAIN.compose_answer":
                patch["turn.answer"] = c["response"]
                profile = output_profile(c, runs[0]["operation"])
                patch["turn.output_contract"] = {
                    "profile": profile,
                    "required_sections": OUTPUT_CONTRACTS[profile]["sections"],
                    "unknown_policy": "필수 항목을 삭제하지 않고 부족 정보 표시",
                    "wording": "LLM free; facts/cards/links from code",
                }
                refs = set(state["turn"].get("evidence_refs", []))
                if c["stage"] in ("S3", "S5") and state["workflow"]:
                    refs.update(
                        r
                        for candidate in state["workflow"].get("candidates", [])
                        for r in candidate.get("evidence_refs", [])
                    )
                if c["stage"] == "S4":
                    refs.update(
                        r
                        for i in (state["workflow"].get("checklist") or {}).get(
                            "items", []
                        )
                        for r in i["evidence_refs"]
                    )
                if c["id"] == "06":
                    refs.add("DEMO-MAN:7")
                if c["id"] == "17":
                    refs.add("DEMO-MAN:8")
                if c["id"] == "09":
                    refs.add("DEMO-PROC:1")
                patch["turn.citations"] = [
                    {
                        "source_id": ref.split(":")[0],
                        "page_start": int(ref.split(":")[1]),
                        "chunk_id": ref,
                        "href": "/docs/" + ref.replace(":", "?page="),
                    }
                    for ref in sorted(refs)
                ]
            if (
                nid == "POST.save_progress"
                and patch.get("turn.applied_item_ids")
                and state["workflow"].get("checklist")
            ):
                items = deepcopy(state["workflow"]["checklist"]["items"])
                for item in items:
                    if item["item_id"] in patch["turn.applied_item_ids"]:
                        item["done"] = True
                        item["verification"] = "verified"
                        kind = item.get("verification_kind", "user_report")
                        item["proof"] = (
                            [{"ref": "DEMO-measurement", "source": "sensor", "at": T}]
                            if "sensor" in kind
                            else []
                        )
                        if "user" in kind:
                            item["proof"].append(
                                {
                                    "ref": state["message_id"],
                                    "source": "user_report",
                                    "at": T,
                                }
                            )
                        if c["id"] == "16":
                            item["prerequisites_satisfied"] = False
                patch["workflow.checklist.items"] = items
            if nid == "MAIN.finish":
                waiting = deepcopy(state.get("pending_requests", []))
                for task in state["turn"].get("tasks", []):
                    result = state["turn"]["task_results"].get(task["id"], {})
                    if result.get("status") == "clarification":
                        waiting.append(
                            {
                                "source_message_id": state["message_id"],
                                "task_id": task["id"],
                                "input": deepcopy(task["input"]),
                                "missing_fields": result["missing_fields"],
                            }
                        )
                patch["pending_requests"] = waiting
            if nid == "MAIN.finish" and state["workflow"]:
                lists = deepcopy(state["displayed_lists"])
                workflow = state["workflow"]
                kind, ident, revision, entries = None, None, 1, []
                if c["stage"] == "S3" and workflow.get("candidates"):
                    kind, ident = "cause", "causes-" + c["id"]
                    entries = [
                        (x["id"], x["id"], None) for x in workflow["candidates"][:5]
                    ]
                elif c["stage"] == "S4" and workflow.get("checklist"):
                    checklist = workflow["checklist"]
                    kind, ident, revision = (
                        "checklist",
                        checklist["id"],
                        checklist["revision"],
                    )
                    entries = [
                        (x["item_id"], x["item_id"], x.get("group_id"))
                        for x in checklist["items"]
                    ]
                if kind:
                    lists.append(
                        {
                            "list_id": ident,
                            "session_id": state["session_id"],
                            "case_id": workflow["case_id"],
                            "source_message_id": state["message_id"],
                            "kind": kind,
                            "revision": revision,
                            "items": [
                                {
                                    "item_id": ident,
                                    "position": index + 1,
                                    "target_id": target,
                                    "group_id": group,
                                }
                                for index, (ident, target, group) in enumerate(entries)
                            ],
                        }
                    )
                    patch["displayed_lists"] = lists
                if workflow.get("checklist"):
                    checklist = deepcopy(workflow["checklist"])
                    blocks = checklist_blocks(checklist["items"])
                    for item in checklist["items"]:
                        item["blocked_by"] = blocks[item["item_id"]]
                    patch["workflow.checklist"] = checklist
            for key, value in patch.items():
                set_path(state, key, value)
            if (
                gid == "POST"
                and local_id == "apply_transition"
                and "workflow.phase" not in patch
            ):
                # No implicit phase changes in the fixture runner.
                pass
            steps.append(
                {
                    "node": nid,
                    "input": {
                        "contract": node["input"],
                        "question": c["question"],
                        "phase": (before["workflow"] or {}).get("phase"),
                        "target": before["selected_equipment"],
                        "turn": before["turn"],
                    },
                    "output": patch
                    or {
                        "state_patch": {},
                        "note": "이 예시에서는 공유 상태 변경 없음. 노드 계약을 참고하세요.",
                    },
                    "patch": patch,
                    "before": before,
                    "after": deepcopy(state),
                    "tools": node["tools"],
                }
            )
        traces.append(
            {
                **c,
                "tasks": deepcopy(state["turn"]["tasks"]),
                "output_profile": output_profile(c, runs[0]["operation"]),
                "control": control,
                "initial": before_turn,
                "steps": steps,
                "final": deepcopy(state),
            }
        )
    return traces

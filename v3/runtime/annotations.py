"""Human explanations alongside automatically extracted PR metadata."""
TITLES={'MAIN':'공통 오케스트레이션','S1':'S1 · 알람 확인','S2':'S2 · 상태·추이·수행 보고','S3':'S3 · 원인 후보','S4':'S4 · 점검·조치 체크리스트','S5':'S5 · 설비 질의응답','S6':'S6 · 보고서 초안'}
# title, actor, input, output, behavior
NODES={
'load_context':('대화·권한·조회 시각 복원','tool','저장 State, 인증된 사용자 범위','cases, workflow, unit_context, snapshot_at, read_cache','기존 상태를 복원하고 알람 집계 시각을 조회 기준으로 삼음. 집계가 없으면 실제 시각 사용.'),
'classify':('이번 요청의 작업 계획','llm','질문, 사건별 기록, 최근 8턴, 최근 표시 목록 16개, 대화 검색 결과, 화면 선택','plan.tasks: 1–4개 작업','LLM이 의도·대상·기간·관측을 구조화. 스키마, 앞 작업 의존성, 사용자 원문 관측을 코드가 검증.'),
'select_task':('작업 하나 선택','code','plan, task_index','task, intent, 작업별 임시 상태 초기화','최대 4개 작업을 순차 처리. 대상·기간·결과는 각 작업에 귀속.'),
'recover_context':('이전 대화·목록 참조 복원','code','task.reference, cases, displayed_lists, memory_turns, history reader','resolved_reference, 복원된 task / task_error','첫 번째는 다시 조회한 순위가 아니라 저장된 표시 순서로 해석. 오래된 메시지·목록은 동일 대화 기록에서 읽음.'),
'resolve_targets':('실제 설비·범위 확정','tool','task의 ID·조건·범위, 현재 사건, 화면 selection','selected_equipment, task_subjects, workflow / 후보 목록·오류','권한 범위의 실제 카탈로그 조회. 정보 부족은 카탈로그를 준 LLM 보완 후 1회 재조회. 명시된 새 대상은 기존 사건보다 우선.'),
'prepare_input':('관측·정정 선반영','code','사용자 원문 관측, 기존 workflow','workflow, diagnostic_events','사용자 보고를 센서값과 구분해 저장. 보고서 요청에 관측 변경이 있으면 기존 후보를 먼저 재검토.'),
'POST':('필요한 진행 상태 갱신','code','오류 여부, workflow, task.observations','workflow, checklist, task_output.next_step 등','사건과 관측이 있을 때만 update_progress 호출. 사용자 체크, 수행 보고, 센서 검증을 구분. 이 노드 자체는 별도 서브그래프가 아님.'),
'collect_task_result':('작업 결과·목록·사건 저장','code','task_output, workflow, links, citations, charts','task_results, cases, displayed_lists, 다음 task_index','오류도 해당 작업 결과로 보존. 남은 작업이면 select_task로 돌아가고, 모두 끝나면 답변 합성.'),
'compose_answer':('답변·카드·출처 합성','llm','모든 task_results, 질문, snapshot_at','answer, links, citations, charts, memory_turns','코드가 만든 사실 카드와 LLM 설명을 합침. 출처 ID를 검증하고 생성 실패 시 확인된 결과 보존. 최근 30턴을 State에 유지.'),
'read_ranked_alarms':('알람 순위·요청 개수 적용','tool','task_subjects, unit/group, limit, offset','설비 대수·목록·첫 추천, displayed list, 설비 링크','백엔드 순위를 사용. 기본 최대 5대, 명시한 개수 반영. 총 개수는 개별 알람 건수가 아닌 알람 설비 대수.'),
'select_tags':('조회할 센서 선택','llm','설비 목록, sensor_scope, sensor_queries, 관측','status_context, selected_tags / task_output','문제·전부·특정·문맥 센서를 구분. 수행 보고만 있고 센서 요청이 없으면 조회를 생략하는 경로가 있음.'),
'read_and_analyze_series':('현재·요청 기간·7일 비교','tool','selected_tags, snapshot_at, 알람 시작, 명시 기간','고정 센서 카드, charts, 오류 목록','기본은 알람 1시간 전부터 조회 기준까지, 알람 시각 없으면 최근 1시간. 사용자 기간은 별도 추이. 현재 진행과 7일 대비를 섞지 않음. 태그 하나 실패해도 나머지 유지.'),
'retrieve_and_compare_causes':('원인 검색·비교·후보 갱신','llm','현재 센서, 관련 부품, 관측, 기존 후보','workflow.candidates, candidate_history, 근거·변경 이유','문서 검색과 후보 비교 후 인용·관측 연결 검증. 최대 5개. additional_search 요청이 있을 때만 추가 검색·재평가 1회.'),
'retrieve_action_sources':('수행 절차 근거 수집','tool','질문, 선택한 원인, 현재 설비','status_context, evidence, diagnosis_context','원인 설명만 복사하지 않고 수행 방법·조건을 검색. 선택 문서의 추가 청크도 조회.'),
'generate_review_repair':('행동 생성·검토·부분 재시도','llm','근거 청크, 질문, 진단 문맥, 현재 상태','stage_result.checklist_items, checklist_validation','기존 compat.s4_ground 재사용. 출처·의미 검토에서 탈락한 항목만 1회 보완. 통과 항목은 재생성하지 않음.'),
'arrange_prerequisites':('항목 이유·순서·필수 선행 조건','llm','검증된 행동 항목, 근거, 제외 항목','task_output.items, checklist_id','원문에 명시된 필수 선행 조건만 연결. 추천 순서를 필수 조건으로 만들지 않음. 조치가 불완전하면 보류 안내.'),
'save_checklist':('체크리스트 저장·답변 구성','tool','구조화된 항목, 사건 ID, 현재 저장본 revision','workflow.checklist, checklist, 이유·출처·목록','검증된 항목이 있을 때만 저장. 이전 사건별 체크리스트 이력 유지. 보류 안내가 화면의 체크박스를 비활성화하지 않음.'),
'retrieve_or_reassess':('질의응답·회상·조치·사건 제어','llm','operation, workflow, 새 관측, 선택 원인','문서 답변 자료 / 후보 변화 / 회상 / 사건 상태','recall·pause·resume·clarify는 직접 처리. 새 관측+원인 검토 중+기존 후보가 있을 때만 후보 재검토. action이면 절차 근거와 관련 설비 조회.'),
'validate_and_save_draft':('보고서 조회 또는 초안 저장','tool','report_mode, 실제 수행 관측, 후보·근거·체크리스트','report_context, 초안 링크 / 추가 정보 요청','read는 기존 보고서 조회. create는 실제 수행 보고가 있어야 초안 저장. 최종 제출·알람 해제는 하지 않음.'),
}
for stage in ('S1','S2','S3','S4','S5','S6'):
 NODES[stage]=(TITLES[stage],'subgraph','확정된 작업·대상·사건 State','하위 그래프 State patch / task_error','guarded() 래퍼에서 해당 compiled graph를 호출. 인증 실패는 전파하고, 업무 오류는 작업 결과로 보존.')
TOOLS={
'get_user_scope':('사용자 담당 범위','unit_groups 안에 실제 그룹·유닛 ID/이름. 전체 설비 목록을 프롬프트에 넣지 않음.'),
'resolve_equipment':('설비 이름·별명·조건 검색','실제 설비 후보, 확정 결과 또는 부족·충돌 정보. include_metadata 옵션에 따라 모양이 달라짐.'),
'list_equipment_tags':('설비 센서 목록','등록된 태그 목록. 등록 도구지만 v3 주요 경로는 get_equipment_status의 태그를 사용.'),
'get_equipment_status':('설비 현재 센서 조회','설비 정보, tags의 측정값·단위·시각·판정. include_metadata이면 위치·검증 정책 등 추가.'),
'summarize_unresolved_alarms':('미해결 알람 우선순위','rows: 설비별 순위·점수·센서, last_poll: 집계 상태·기간. LLM이 점수를 계산하지 않음.'),
'analyze_sensor_trend':('센서 기간 조회·통계','from/to/points와 선택적 통계. with_statistics이면 진행·7일 평균·샘플 충족 여부 계산에 필요한 값.'),
'get_abnormal_interval_detail':('이상 구간 상세','태그·구간 상세. 등록 도구이며 현재 S2에서는 analyze_sensor_trend 중심으로 처리.'),
'search_knowledge':('적용 문서 검색','chunks: 검색된 근거 텍스트와 문서·청크 ID, 출처 유형, 페이지. 검색 품질은 별도 RAG 구현 담당.'),
'get_document_evidence':('선택 근거·같은 문서 재조회','선택 청크와 document_chunks. expand_documents=True일 때 문서 내 근거 확장.'),
'get_related_assets':('트레인·부품·예비 관계','실제 관련 설비와 예비 관계. 존재하는 예비기와 지금 사용 가능한 예비기는 다름.'),
'get_action_checklist':('저장된 체크리스트 조회','items와 저장된 체크 상태. AI 사건 기록과 DB 표시본을 대조.'),
'update_action_checklist':('항목 진행 상태 갱신','case_id·expected_revision으로 충돌 확인 후 patches 적용. 실제 제어 명령 아님.'),
'save_action_checklist':('체크리스트 저장','저장 항목과 출처. 새 생성/갱신 시 사건과 기존 revision 연결.'),
'get_report_draft':('기존 보고서 조회','report_id에 해당하는 보고서 내용·상태.'),
'save_report_draft':('보고서 초안 저장','report_id·DRAFT 등 저장 결과. 사례·관측·수행 조치 요약을 전달.'),
}
STATE_GROUPS={
'작업별 임시 상태':'plan task task_index task_results task_input task_output task_error task_subjects intent facts diagnostic_events read_cache evidence_cache related_assets resolved_reference target_resolution',
'같은 대화의 사건 기억':'schema_version session_id cases active_case_id workflow displayed_lists pending_requests observations memory_turns conversation_context conversation_summary',
'이번 입력·대상':'question message_id selection unit_context selected_equipment selected_tags selected_tag snapshot_at wall_clock_at',
'근거·응답·UI':'status_context trend_context diagnosis_context action_completion report_context evidence checklist answer links citations followups charts stage_result trace response_context answer_generation',
}
MEMORY=[
('사건별 기억','cases[case_id]에 설비·phase·관측·후보·체크리스트·보고서를 유지. 현재 사건은 active_case_id와 workflow로 선택.'),
('순번은 표시 목록 기준','displayed_lists에 list_id, message_id, kind, items를 보존. 첫 번째라는 표현은 LLM이 Reference로 해석하고 코드가 실제 항목을 찾음.'),
('최근 대화와 오래된 기록','State의 memory_turns는 최근 30턴, 계획 모델에는 최근 8턴·목록 16개를 전달. conversation_context와 history_reader/selector로 같은 대화의 이전 기록을 보충.'),
('관측 정정','원문 부분 문자열, 대상, 확실성, 시각을 저장. replaces_id로 이전 보고를 비활성화하고 그 보고를 사용한 판단을 재검토.'),
('의도와 단계 분리','operation은 이번 요청, workflow.phase는 사건 진행. 보류 중에도 질문에는 답하며, 매 턴 원인 재검색을 강제하지 않음.'),
('기억의 한계','아무리 오래된 모든 발화를 매번 모델에 넣는 구조는 아님. 과거 대화 검색과 참조 해석이 실패하면 정확한 대상을 되물어야 함.'),
]
LIMITS=[
('체크 조작은 사용자에게','AI의 held/blocked와 필수 선행 조건은 안내·판단 정보. 체크박스 강제 비활성화와 보고서 버튼 추가 잠금은 제거한 상태.'),
('최종 validate 노드는 없음','계획·검색 대상·인용·행동·진행 상태를 해당 함수에서 검증. 그래프 끝에 별도 검수 노드가 있는 것처럼 그리지 않음.'),
('완료와 정상 확인은 다름','사용자 수행 보고와 센서 검증을 구분. 정책·시각·행동 이후 데이터가 부족하면 sensor_verified로 단정하지 않음.'),
('차트는 현재 응답 이벤트','차트 이벤트를 기존 패널에 전달. 화면 새로고침 뒤 동일 차트를 복원하는 영속화까지 완료했다고 표시하지 않음.'),
('API와 DB의 경계','selection 전달, 체크 메타데이터, 출처 페이지 nullable, 차트 표시 등 AI 연동만 변경. DB 스키마·시드·인프라 변경 없음.'),
('재생의 검증 범위','실제 PR 그래프를 실행한 합성 테스트 12턴. 모델·도구는 대역이므로 실모델 품질이나 운영 DB·검색 품질을 입증하는 결과는 아님.'),
]
# Requirements are mapped to implementation paths, not marked as E2E pass.
GROUP_MAP={
'A':['S1.read_ranked_alarms','MAIN.resolve_targets'],
'T':['S2.select_tags','S2.read_and_analyze_series'],
'C':['S3.retrieve_and_compare_causes'],
'I':['S4.retrieve_action_sources','S4.generate_review_repair','S4.save_checklist'],
'Q':['S5.retrieve_or_reassess','MAIN.POST'],
'D':['S5.retrieve_or_reassess','S4.arrange_prerequisites','MAIN.POST'],
'R':['S6.validate_and_save_draft'],
'X':['MAIN.classify','MAIN.recover_context','MAIN.prepare_input','MAIN.collect_task_result'],
'F':['S4.generate_review_repair'],
}
CAVEATS={
'A02':'현재 총 개수는 알람 발생 건수가 아니라 미해결 알람 설비 대수.',
'T05':'차트 이벤트와 동일 기간 전달 경로 있음. 새로고침 후 차트 복원은 미구현.',
'Q03':'문서의 일반 증상과 실제 측정값을 연결하려면 모델의 작업 계획이 적절해야 함. 모든 변형 발화 성공 보장 아님.',
'Q05':'남은 항목·다음 단계 안내. 새로운 항목 자동 추가와 구분.',
'D04':'예비 관계만으로 기동 가능·정상 운전을 확정하지 않음. 검증 정책과 행동 이후 측정값 필요.',
'D05':'정지 플래그·사용자 보고·센서 검증 구분. 속도값 하나만으로 물리적 격리 확정 안 함.',
'D08':'선행 조건 미충족은 보류 안내로 남김. 사용자의 체크 조작은 차단하지 않음.',
'D09':'AI 외부의 관리자 시뮬레이션 범위. 이번 PR의 구현 완료 항목 아님.',
'X10':'독립 작업의 오류 분리는 있음. load_context의 인증·공통 인프라 실패까지 항상 문서 답변을 보장하지 않음.',
'X12':'pause/resume/clarify 경로 있음. 인사 전용 operation은 없음.',
'X13':'최신 코드의 계약을 기준으로 표시. 이 사이트는 운영 DB의 현재 값을 확인하지 않음.',
'X14':'저장 계층 연동은 제품 코드 경로. 이 사이트의 합성 재생은 프로세스 재시작 내구성 시험 아님.',
'X15':'상향 모델 설정과 구조화 호출 사용. 이 사이트에서 실모델 비교나 API 비용 평가를 새로 수행하지 않음.',
'F01':'진행 중 체크리스트에 새 항목을 자동 추가하는 범용 흐름은 후속 범위.',
'X19':'검증 정책·행동 시각·행동 이후 측정이 필요. 실제 기동·정지 제어를 AI가 실행하지 않음.',
'X20':'필수 선행 조건을 State에 보존하되 UI 체크박스 비활성화와 추가 버튼 잠금은 없음.',
'X22':'각 단계의 고정 사실·LLM 설명 분리 구현. 모든 실제 발화의 산출물 형식 통과를 뜻하지 않음.',
}
OUTPUTS=[
('S1','알람','총 설비 대수 → 표시 목록 → 가장 먼저 볼 대상 → 설비 링크','기본 5대, limit/offset 반영. 백엔드 점수·순위 유지.'),
('S2','상태·추이','LLM 설명 + 태그별 현재 상태·측정 시각·진행·7일 대비 + 차트','요청 기간과 현재 진행용 기간을 분리. 미조회·부족·실패를 구분.'),
('S3','원인','설비·증상 → 근거 있는 후보 최대 5개 → 후보 변경 이유 → 현장 확인 → 출처','과거 사례의 CONFIRMED를 현재 원인 확정으로 옮기지 않음.'),
('S4','체크리스트','그룹별 행동 항목 → 항목별 이유·근거 → 문서 링크 → 필요한 보류 안내','실제 저장된 항목을 출력. 검증에서 탈락한 항목만 재시도.'),
('S5','설비 질의·조치','질문에 대한 설명 → 필요 시 후보 변화·예비 관계 → 출처·다음 행동','회상·보류·재개는 직접 응답. 새 관측 없으면 후보를 매번 재검토하지 않음.'),
('S6','보고서','기존 보고서 또는 초안 생성 결과 → 보고서 링크','실제 수행한 조치가 없으면 요청. 최종 제출은 엔지니어가 수행.'),
]

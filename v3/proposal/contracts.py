"""Design-only types shared by fixtures, checks and the generated contract section.

These types do not change or import the service's models.py.
"""

from __future__ import annotations

from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

OPERATIONS = {
    "S1": ("list_alarms",),
    "S2": ("status", "trend", "compare", "verify_progress"),
    "S3": ("discover_causes", "reassess_causes"),
    "S4": ("create_inspection", "create_action"),
    "S5": (
        "general_qa",
        "asset_qa",
        "field_report",
        "action_advice",
        "recall",
        "social",
    ),
    "S6": ("create_report", "read_report"),
}


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TargetRef(Contract):
    task_id: str
    position: int = Field(ge=1)
    member_equip_id: str | None = None


class Task(Contract):
    id: str
    stage: Literal["S1", "S2", "S3", "S4", "S5", "S6"]
    operation: str
    input: TaskInput
    depends_on: list[str] = Field(default_factory=list)
    target_ref: TargetRef | None = None

    @model_validator(mode="after")
    def valid_operation(self):
        if self.operation not in OPERATIONS[self.stage]:
            raise ValueError("operation does not belong to stage")
        if self.target_ref and self.target_ref.task_id not in self.depends_on:
            raise ValueError("target_ref must declare its dependency")
        return self


class TaskResult(Contract):
    status: Literal["ok", "partial", "failed", "blocked", "clarification"]
    facts: dict = Field(default_factory=dict)
    evidence_refs: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    error_codes: list[str] = Field(default_factory=list)


class Targets(Contract):
    scope_kind: Literal["none", "equipment", "unit", "train"] = "none"
    unit_id: str | None = None
    train_id: str | None = None
    equip_ids: list[str] = Field(default_factory=list)
    tag_ids: list[str] = Field(default_factory=list)
    role: Literal["primary", "related", "standby", "browse"] = "browse"


class Period(Contract):
    start: AwareDatetime | None = None
    end: AwareDatetime | None = None
    anchor: str | None = None

    @model_validator(mode="after")
    def ordered_period(self):
        if self.start and self.end and self.start >= self.end:
            raise ValueError("period must have start < end")
        return self


class TaskInput(Contract):
    request: str = Field(min_length=1)
    case_id: str | None = None
    targets: Targets
    time_ranges: dict[str, Period] = Field(default_factory=dict)
    conditions: list[str] = Field(default_factory=list)
    observation_refs: list[str] = Field(default_factory=list)
    required_context_refs: list[str] = Field(default_factory=list)


Task.model_rebuild()


class DisplayedItem(Contract):
    item_id: str
    position: int = Field(ge=1)
    target_id: str
    group_id: str | None = None


class DisplayedList(Contract):
    list_id: str
    session_id: str
    case_id: str | None = None
    source_message_id: str
    kind: Literal[
        "equipment",
        "alarm_equipment",
        "cause",
        "document",
        "checklist",
        "checklist_group",
    ]
    revision: int = Field(ge=1)
    items: list[DisplayedItem]

    @model_validator(mode="after")
    def unique_order(self):
        assert [i.position for i in self.items] == list(range(1, len(self.items) + 1))
        assert len({i.item_id for i in self.items}) == len(self.items)
        return self


def checklist_blocks(items: list[dict]) -> dict[str, list[str]]:
    """Executable design invariant; not the service's progress evaluator."""
    by_id = {i["item_id"]: i for i in items}
    assert len(by_id) == len(items), "duplicate checklist ID"
    resolved: dict[str, bool] = {}
    blocked: dict[str, list[str]] = {}
    while len(resolved) < len(items):
        ready = [
            i
            for i in items
            if i["item_id"] not in resolved
            and set(i.get("prerequisites", [])) <= resolved.keys()
        ]
        assert ready, "missing prerequisite or dependency cycle"
        for item in ready:
            ident = item["item_id"]
            blocked[ident] = [
                p for p in item.get("prerequisites", []) if not resolved[p]
            ]
            resolved[ident] = (
                not blocked[ident]
                and item.get("status", "ready") != "held"
                and item.get("done", False)
                and item.get("verification") == "verified"
            )
    return blocked


# These are output requirements, not canned answers or production prompts.
OUTPUT_CONTRACTS = {
    "alarms": {
        "title": "S1 · 알람 확인",
        "sections": [
            "범위·설비 수·집계창 수",
            "가장 먼저 확인할 설비와 근거",
            "순위·설비명·이상 태그·딥링크",
            "표시 개수·전체 개수·기준 시각",
        ],
        "rule": "기본 설비별 5개, 요청 N 우선. 트레인은 검색 범위. 빈 결과와 조회 실패를 구분.",
    },
    "sensor_status": {
        "title": "S2 · 현재 상태",
        "sections": [
            "질문에 맞춘 설명",
            "센서별 딥링크·현재값·단위·판정·측정 시각",
            "현재 진행 상태",
            "고정 7일 평균·차이·관측 부족 여부",
        ],
        "rule": "수치는 코드 카드, 설명은 LLM. 요청 기간은 별도 설명에 사용. 부족한 필드도 unknown과 이유로 남김.",
    },
    "sensor_compare": {
        "title": "S2 · 추이·비교",
        "sections": [
            "요청 센서와 기간",
            "같은 시간축의 실제 차트 패널",
            "변화 구간·시간적 선후",
            "비교 결과와 확인 한계",
        ],
        "rule": "명시 기간 우선, 기본 알람 발생 1시간 전. N센서 알람 시각이 다르면 요청 기준 태그, 없으면 선택 태그의 가장 이른 관련 발생 시각. 다른 물리량 수치 직접 비교·인과 확정 금지.",
    },
    "causes": {
        "title": "S3 · 원인 후보",
        "sections": [
            "증상 설비·태그",
            "증상 적합도 순 최대 5개 후보",
            "후보별 대상·비교 이유·최소 1개 근거 링크",
            "현장에서 추가 확인할 정보",
        ],
        "rule": "동률/판단 보류 허용. 과거 CONFIRMED는 현재 확정이 아님. 후보가 적으면 근거 없는 수 채우기 금지.",
    },
    "inspection": {
        "title": "S4 · 현장 점검표",
        "sections": [
            "짧은 수행 항목 체크리스트",
            "항목별 점검 필요 사유",
            "각 항목의 근거 제목·페이지·딥링크",
            "운전 상태 제약·저장 여부",
        ],
        "rule": "운전 중 비분해 조건 유지. 원인 설명을 행동으로 저장하지 않음. 필요한 관찰 수단이 문서에 없으면 보류.",
    },
    "action_checklist": {
        "title": "S4 · 조치 체크리스트",
        "sections": [
            "예비 준비→정지·격리→점검·교체 그룹",
            "그룹별 짧은 수행 항목",
            "항목별 이유·출처·의존 조건",
            "다음 가능한 행동 또는 보류 이유·저장 여부",
        ],
        "rule": "표의 9개 항목을 수용. 적용 절차에 따라 구성하며 무조건 9개를 생성하지 않음. 필수 항목 실패 시 후속 항목도 보류.",
    },
    "field_report": {
        "title": "S5 · 현장 질문·보고",
        "sections": [
            "질문의 직접 답변 / 보고한 관측",
            "문서 근거와 필요한 실제 관측",
            "변경된 원인 후보와 이유",
            "남아 있는 점검 항목",
        ],
        "rule": "변경된 후보가 있을 때만 변화 설명. uncertain을 정상/이상 확정으로 바꾸지 않음. 의미 없는 후보 평가·검색 반복 금지.",
    },
    "action_advice": {
        "title": "S5 · 조치 추천",
        "sections": [
            "근거 있는 조치 방향",
            "정지 필요 여부·선행 조건",
            "공식 예비 관계와 준비 상태",
            "문서 출처·다음 확인",
        ],
        "rule": "예비기 존재와 준비 완료는 구분. 근거가 없으면 정지 불필요/사용 가능이라고 단정하지 않음.",
    },
    "progress": {
        "title": "S2 · 조치 진행 확인",
        "sections": [
            "사용자 수행 보고와 실제 관측 구분",
            "변경된 체크 항목·검증 상태",
            "미충족 선행 조건",
            "다음 가능한 행동 또는 보류 이유",
        ],
        "rule": "확인 대상 행동 시점 이후의 유효 관측 필요. 완료와 새 이상이 동시에 오면 수행 기록은 남기고 재검토. 조건 미충족이면 다음 실행 권고 없음.",
    },
    "report": {
        "title": "S6 · 보고서 초안",
        "sections": [
            "제목·대상·발생 시각·유형·영향",
            "증상·원인·수행 조치·결과",
            "미확인 항목과 근거",
            "DRAFT 링크·사용자 최종 검토",
        ],
        "rule": "정정·새 보고 반영 후 저장. 빈 사실을 채우지 않음. 제외 합의한 차트 캡처·원인 설비 별도 산출물은 후속 범위 유지.",
    },
    "qa": {
        "title": "S5 · 일반 질의",
        "sections": [
            "질문에 대한 직접 답변",
            "사용한 문서 출처·딥링크",
            "적용 대상과 확인 한계",
        ],
        "rule": "용어 질문은 설비 선택 없이 가능. 대화 유지용으로 후보/단계를 임의 변경하지 않음.",
    },
    "recall": {
        "title": "S5 · 이전 대화 확인",
        "sections": ["요청한 이전 발화/답변", "원본 메시지 참조", "현재 재조회와 구분"],
        "rule": "첫 질문은 세션 첫 사용자 메시지 원문, 관련 과거 질문은 실제 원문 조회. 원문이 없으면 기억을 만들어내지 않음.",
    },
    "clarification": {
        "title": "공통 · 필요한 정보 확인",
        "sections": [
            "이미 확인한 대상·조건",
            "정확히 부족한 정보",
            "실제 후보가 있으면 선택 목록",
        ],
        "rule": "입력 부족을 미등록/알람 없음으로 단정하지 않음. pending이 새로운 요청을 막지 않음.",
    },
}


def output_contract_markdown() -> str:
    rows = ["| 출력 종류 | 필수 출력 순서 | 규칙 |", "|---|---|---|"]
    for spec in OUTPUT_CONTRACTS.values():
        rows.append(
            f"| {spec['title']} | {' → '.join(spec['sections'])} | {spec['rule']} |"
        )
    return "\n".join(rows)


class SelectedTag(Contract):
    tag_id: str
    sensor_type: Literal["VIBRATION", "TEMPERATURE", "PRESSURE", "SPEED"]
    tag_name: str | None = None
    location: str | None = None
    measure_code: str | None = None
    unit: str


class ChecklistGroup(Contract):
    id: str
    title: str
    order: int = Field(ge=1)


def validate_plan(tasks):
    typed = [Task.model_validate(t) for t in tasks]
    assert 1 <= len(typed) <= 4
    by_id = {t.id: t for t in typed}
    assert len(by_id) == len(typed)
    resolved = set()
    while len(resolved) < len(typed):
        ready = {
            t.id
            for t in typed
            if t.id not in resolved and set(t.depends_on) <= resolved
        }
        assert ready, "unknown dependency or cycle"
        resolved.update(ready)
    return typed


def validate_fixture_state(state):
    for displayed in state["displayed_lists"]:
        typed = DisplayedList.model_validate(displayed)
        assert typed.session_id == state["session_id"]
    for tag in state["selected_tags"]:
        SelectedTag.model_validate(tag)
    turn = state["turn"]
    assert "target" not in turn, "use turn.targets"
    if turn.get("tasks"):
        validate_plan(turn["tasks"])
    if "targets" in turn:
        Targets.model_validate(turn["targets"])
    for result in turn.get("task_results", {}).values():
        TaskResult.model_validate(result)
    workflow = state["workflow"]
    if workflow is None:
        return
    for candidate in workflow.get("candidates", []):
        assert "subject_id" in candidate, (
            "candidate target required (null if unresolved)"
        )
    assert workflow["activity"] in ("active", "paused", "closed")
    assert workflow["phase"] in (
        "problem_check",
        "cause_review",
        "action_planning",
        "acting",
        "report_ready",
    )
    for checklist in [
        workflow.get("checklist"),
        *workflow.get("checklist_history", []),
    ]:
        if not checklist:
            continue
        assert checklist["case_id"] == workflow["case_id"]
        checklist_blocks(checklist["items"])
        for group in checklist.get("groups", []):
            ChecklistGroup.model_validate(group)


def contract_markdown():
    rows = ["| stage | operation enum |", "|---|---|"]
    rows += [f"| {stage} | {' / '.join(ops)} |" for stage, ops in OPERATIONS.items()]
    return (
        "\n".join(rows)
        + "\n\n"
        + (
            "`tasks`는 1–4개 DAG, `depends_on`은 실제 task ID만 허용한다. "
            "`target_ref.position`은 1부터 시작하며 선행 결과의 실제 표시 목록 범위 안에서만 해석한다. "
            "pause/resume은 `turn.control`이고 S 작업을 새로 만들지 않는다. "
            "일반 질의의 `turn.targets.scope_kind=none`을 허용한다. "
            "`task_results` 상태는 ok / partial / failed / blocked / clarification. "
            "partial은 후속 작업에 필요한 필드가 실제 검증됐을 때만 의존 성공으로 쓴다. "
            "이 계약과 학습 예시의 task/targets/selected_tags/groups는 같은 contracts.py로 검사한다. "
            "전체 서비스 State 타입 구현과 자연어 해석 검증은 별도다."
        )
    )
